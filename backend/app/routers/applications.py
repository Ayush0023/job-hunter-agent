from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..embeddings import get_embedder
from ..llm import get_llm
from ..agent.graph import run_agent
from ..models import APPLICATION_STATUSES, Application, Job, Resume
from ..owner import get_owner, visible_jobs
from ..schemas import (AgentRunIn, AgentRunOut, ApplicationIn, ApplicationOut, ApplicationUpdate, MatchIn, MatchOut,
                       Stats)
from ..services import match_one

router = APIRouter(prefix="/api", tags=["applications"])


def _pair(db: Session, resume_id: int, job_id: int, owner: str) -> tuple[Resume, Job]:
    resume, job = db.get(Resume, resume_id), db.get(Job, job_id)
    if not resume or resume.owner != owner:
        raise HTTPException(404, "Resume not found.")
    if not job or job.owner not in ("", owner):
        raise HTTPException(404, "Job not found.")
    return resume, job


def _get_or_create(db: Session, resume: Resume, job: Job) -> Application:
    app = db.scalar(select(Application).where(Application.resume_id == resume.id, Application.job_id == job.id))
    if not app:
        app = Application(resume_id=resume.id, job_id=job.id, status="saved")
        db.add(app)
    return app


@router.post("/match", response_model=MatchOut)
def match(body: MatchIn, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    resume, job = _pair(db, body.resume_id, body.job_id, owner)
    return match_one(resume, job).to_dict()


@router.post("/agent/run", response_model=AgentRunOut)
def agent_run(body: AgentRunIn, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    resume, job = _pair(db, body.resume_id, body.job_id, owner)
    result = run_agent(
        get_llm(), get_embedder(),
        resume={"name": resume.name, "headline": resume.headline, "skills": resume.skills, "projects": resume.projects,
                "experience": resume.experience, "education": resume.education,
                "years_experience": resume.years_experience, "text": resume.text},
        job={"title": job.title, "company": job.company, "description": job.description},
        tone=body.tone, questions=[q.strip() for q in body.questions if q.strip()],
    )
    app = _get_or_create(db, resume, job)
    m = result["match"]
    app.match_score = m["score"]
    app.matched_skills = m["matched_skills"]
    app.missing_skills = m["missing_skills"]
    app.cover_note = result["cover_note"]
    app.answers = result["answers"]
    app.review_notes = result.get("review_issues", [])
    db.commit()
    db.refresh(app)
    return AgentRunOut(application=app, match=m, job_analysis=result.get("job_analysis", {}),
                       steps=result.get("steps", []), llm_used=result.get("llm_used", False),
                       warnings=result.get("warnings", []))


@router.get("/applications", response_model=list[ApplicationOut])
def list_applications(status: str = "", resume_id: int | None = None, db: Session = Depends(get_db),
                      owner: str = Depends(get_owner)):
    stmt = select(Application).join(Resume).where(Resume.owner == owner)
    if status:
        stmt = stmt.where(Application.status == status)
    if resume_id:
        stmt = stmt.where(Application.resume_id == resume_id)
    return db.scalars(stmt.order_by(Application.updated_at.desc(), Application.id.desc())).all()


@router.post("/applications", response_model=ApplicationOut, status_code=201)
def track(body: ApplicationIn, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    resume, job = _pair(db, body.resume_id, body.job_id, owner)
    app = _get_or_create(db, resume, job)
    if app.match_score is None:
        m = match_one(resume, job)
        app.match_score, app.matched_skills, app.missing_skills = m.score, m.matched_skills, m.missing_skills
    _set_status(app, body.status)
    if body.notes:
        app.notes = body.notes
    db.commit()
    db.refresh(app)
    return app


def _set_status(app: Application, status: str) -> None:
    if status == "applied" and app.applied_at is None:
        app.applied_at = datetime.now(timezone.utc)
    app.status = status


def _own_app(db: Session, app_id: int, owner: str) -> Application:
    app = db.get(Application, app_id)
    if not app or app.resume.owner != owner:
        raise HTTPException(404, "Application not found.")
    return app


@router.patch("/applications/{app_id}", response_model=ApplicationOut)
def update_application(app_id: int, body: ApplicationUpdate, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    app = _own_app(db, app_id, owner)
    if not app:
        raise HTTPException(404, "Application not found.")
    if body.status:
        _set_status(app, body.status)
    if body.notes is not None:
        app.notes = body.notes
    if body.cover_note is not None:
        app.cover_note = body.cover_note
    if body.answers is not None:
        app.answers = [{"question": str(a.get("question", "")), "answer": str(a.get("answer", ""))} for a in body.answers]
    app.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(app)
    return app


@router.delete("/applications/{app_id}", status_code=204)
def delete_application(app_id: int, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    app = _own_app(db, app_id, owner)
    if not app:
        raise HTTPException(404, "Application not found.")
    db.delete(app)
    db.commit()


@router.get("/stats", response_model=Stats)
def stats(db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    mine = Application.resume_id.in_(select(Resume.id).where(Resume.owner == owner))
    by_status = {s: 0 for s in APPLICATION_STATUSES}
    for status, n in db.execute(select(Application.status, func.count(Application.id)).where(mine).group_by(Application.status)):
        by_status[status] = n
    sent = by_status["applied"] + by_status["interview"] + by_status["offer"] + by_status["rejected"]
    responded = by_status["interview"] + by_status["offer"] + by_status["rejected"]
    avg = db.scalar(select(func.avg(Application.match_score)).where(mine))
    since = datetime.now(timezone.utc) - timedelta(days=13)
    days: dict[str, int] = {(since + timedelta(days=i)).date().isoformat(): 0 for i in range(14)}
    for (applied_at,) in db.execute(select(Application.applied_at).where(mine, Application.applied_at.is_not(None))):
        key = applied_at.date().isoformat()
        if key in days:
            days[key] += 1
    return Stats(
        total_jobs=db.scalar(select(func.count(Job.id)).where(visible_jobs(owner))) or 0,
        total_resumes=db.scalar(select(func.count(Resume.id)).where(Resume.owner == owner)) or 0,
        total_applications=sum(by_status.values()),
        by_status=by_status,
        average_match=round(float(avg), 1) if avg is not None else None,
        response_rate=round(responded / sent, 3) if sent else None,
        recent_activity=[{"date": d, "applied": n} for d, n in days.items()],
    )
