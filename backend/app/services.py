"""Database + index helpers shared by the API routes."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .embeddings import get_embedder
from .job_sources import JobPosting
from .matching import MatchResult, score_match
from .models import Application, Job, Resume
from .owner import visible_jobs
from .skills import extract_job_skills
from .vector_store import get_index


def job_index_payload(job: Job) -> dict:
    return {"id": job.id, "title": job.title, "company": job.company, "description": job.description, "skills": job.skills}


def create_job(db: Session, *, source: str, external_id: str, title: str, company: str, description: str,
               **extra) -> Job:
    required, preferred = extract_job_skills(description, title)
    job = Job(source=source, external_id=external_id, title=title, company=company, description=description,
              skills=required + preferred, **extra)
    db.add(job)
    db.commit()
    db.refresh(job)
    get_index().upsert([job_index_payload(job)])
    return job


def import_postings(db: Session, postings: list[JobPosting]) -> tuple[list[Job], int]:
    added: list[Job] = []
    skipped = 0
    for p in postings:
        exists = db.scalar(select(Job.id).where(Job.source == p.source, Job.external_id == p.external_id))
        if exists:
            skipped += 1
            continue
        required, preferred = extract_job_skills(p.description, p.title)
        job = Job(source=p.source, external_id=p.external_id, title=p.title[:500], company=p.company[:255],
                  description=p.description, url=p.url[:1000], location=p.location[:255], job_type=p.job_type[:100],
                  remote=p.remote, salary=p.salary[:255], tags=p.tags, posted_at=p.posted_at,
                  skills=required + preferred)
        db.add(job)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            skipped += 1
            continue
        db.refresh(job)
        added.append(job)
    get_index().upsert([job_index_payload(j) for j in added])
    return added, skipped


def sync_index(db: Session) -> int:
    """Add any jobs missing from Chroma (e.g. after a restart on free hosting)."""
    index = get_index()
    have = index.ids()
    missing = [j for j in db.scalars(select(Job)) if j.id not in have]
    index.upsert([job_index_payload(j) for j in missing])
    return len(missing)


def match_one(resume: Resume, job: Job, similarity: float | None = None, resume_vector=None) -> MatchResult:
    return score_match(resume.text, resume.skills, resume.years_experience, job.title, job.description,
                       get_embedder(), similarity=similarity, resume_vector=resume_vector)


def rank_jobs(db: Session, resume: Resume, limit: int = 50, owner: str = "") -> list[tuple[Job, MatchResult]]:
    """Vector search in Chroma for the closest jobs, then full scoring, best first."""
    sync_index(db)
    index = get_index()
    embedder = get_embedder()
    vec = embedder.embed([resume.text])[0]
    hits = index.search(resume.text, n=max(limit * 3, 100), query_vector=vec)
    jobs = {j.id: j for j in db.scalars(select(Job).where(Job.id.in_([h[0] for h in hits]), visible_jobs(owner)))}
    results = [(jobs[jid], match_one(resume, jobs[jid], similarity=sim)) for jid, sim in hits if jid in jobs]
    results.sort(key=lambda r: r[1].score, reverse=True)
    return results[:limit]


def application_statuses(db: Session, resume_id: int) -> dict[int, str]:
    return {a.job_id: a.status for a in db.scalars(select(Application).where(Application.resume_id == resume_id))}
