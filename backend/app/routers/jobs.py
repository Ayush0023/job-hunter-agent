from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..job_sources import SOURCES, JobSourceError, fetch_jobs
from ..models import Job
from ..owner import get_owner, visible_jobs
from ..schemas import FetchJobsIn, FetchJobsOut, JobDetail, JobIn, JobOut
from ..services import create_job, import_postings
from ..skills import extract_job_skills
from ..vector_store import get_index

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("", response_model=JobDetail, status_code=201)
def add_job(body: JobIn, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    job = create_job(db, owner=owner, source="manual", external_id=f"manual-{uuid4().hex[:12]}",
                     title=body.title.strip(), company=body.company.strip(), description=body.description.strip(),
                     location=body.location, url=str(body.url or ""), salary=body.salary, remote=body.remote)
    return _detail(job)


@router.get("", response_model=list[JobOut])
def list_jobs(q: str = "", source: str = "", remote: bool | None = None, limit: int = 200, db: Session = Depends(get_db),
              owner: str = Depends(get_owner)):
    stmt = select(Job).where(visible_jobs(owner))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.company.ilike(like), Job.description.ilike(like)))
    if source:
        stmt = stmt.where(Job.source == source)
    if remote is not None:
        stmt = stmt.where(Job.remote == remote)
    return db.scalars(stmt.order_by(Job.created_at.desc(), Job.id.desc()).limit(max(1, min(limit, 500)))).all()


@router.get("/sources")
def sources():
    return {"sources": [{"id": s, "name": s.capitalize()} for s in SOURCES]}


@router.post("/fetch", response_model=FetchJobsOut)
def fetch(body: FetchJobsIn, db: Session = Depends(get_db)):
    try:
        postings = fetch_jobs(body.source, body.query, body.limit)
    except JobSourceError as exc:
        raise HTTPException(502, str(exc)) from exc
    added, skipped = import_postings(db, postings)
    return FetchJobsOut(source=body.source, fetched=len(postings), added=len(added), skipped_existing=skipped, jobs=added)


def _detail(job: Job) -> JobDetail:
    out = JobDetail.model_validate(job)
    out.preferred_skills = extract_job_skills(job.description, job.title)[1]
    return out


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: int, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    job = db.get(Job, job_id)
    if not job or job.owner not in ("", owner):
        raise HTTPException(404, "Job not found.")
    return _detail(job)


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: int, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    job = db.get(Job, job_id)
    if not job or job.owner not in ("", owner):
        raise HTTPException(404, "Job not found.")
    if job.owner != owner:
        raise HTTPException(403, "Shared jobs can't be removed. You can remove jobs you added.")
    db.delete(job)
    db.commit()
    get_index().delete(job_id)
