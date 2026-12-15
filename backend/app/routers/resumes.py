from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..llm import get_llm
from ..models import Resume
from ..owner import get_owner
from ..resume_parser import ResumeReadError, parse_resume, pdf_to_text
from ..schemas import JobMatch, ResumeDetail, ResumeOut, ResumeTextIn, ResumeUpdate
from ..services import application_statuses, rank_jobs
from ..skills import group_by_category, normalize_skill

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


def _detail(resume: Resume, warnings: list[str] | None = None) -> ResumeDetail:
    out = ResumeDetail.model_validate(resume)
    out.skill_groups = group_by_category(resume.skills)
    out.warnings = warnings or []
    return out


SAMPLE_RESUME = Path(__file__).resolve().parent.parent / "samples" / "sample_resume.txt"


def _save(db: Session, text: str, filename: str, owner: str = "") -> ResumeDetail:
    parsed = parse_resume(text, get_llm())
    resume = Resume(owner=owner, filename=filename[:255], name=parsed.name, headline=parsed.headline, text=parsed.text,
                    skills=parsed.skills, experience=parsed.experience, projects=parsed.projects,
                    education=parsed.education, years_experience=parsed.years_experience,
                    extracted_by=parsed.extracted_by)
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _detail(resume, parsed.warnings)


@router.post("", response_model=ResumeDetail, status_code=201)
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"File is larger than {get_settings().max_upload_mb} MB.")
    name = (file.filename or "resume").lower()
    try:
        if name.endswith(".pdf") or data[:4] == b"%PDF":
            text = pdf_to_text(data)
        elif name.endswith((".txt", ".md")):
            text = data.decode("utf-8", errors="ignore")
        else:
            raise HTTPException(415, "Please upload a PDF (or .txt) resume.")
    except ResumeReadError as exc:
        raise HTTPException(422, str(exc)) from exc
    if len(text.strip()) < 50:
        raise HTTPException(422, "The resume looks empty.")
    return _save(db, text, file.filename or "resume.pdf", owner)


@router.post("/text", response_model=ResumeDetail, status_code=201)
def paste_resume(body: ResumeTextIn, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    return _save(db, body.text, body.filename, owner)


@router.post("/sample", response_model=ResumeDetail, status_code=201)
def sample_resume(db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    """Give this visitor their own copy of the sample resume, to try the app quickly."""
    return _save(db, SAMPLE_RESUME.read_text(encoding="utf-8"), "sample-resume.txt", owner)


@router.get("", response_model=list[ResumeOut])
def list_resumes(db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    return db.scalars(select(Resume).where(Resume.owner == owner).order_by(Resume.created_at.desc(), Resume.id.desc())).all()


def _get(db: Session, resume_id: int, owner: str) -> Resume:
    resume = db.get(Resume, resume_id)
    if not resume or resume.owner != owner:
        raise HTTPException(404, "Resume not found.")
    return resume


@router.get("/{resume_id}", response_model=ResumeDetail)
def get_resume(resume_id: int, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    return _detail(_get(db, resume_id, owner))


@router.patch("/{resume_id}", response_model=ResumeDetail)
def update_resume(resume_id: int, body: ResumeUpdate, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    resume = _get(db, resume_id, owner)
    if body.skills is not None:
        seen: list[str] = []
        for s in (normalize_skill(x) for x in body.skills):
            if s and s not in seen:
                seen.append(s)
        resume.skills = seen
    for field in ("name", "headline", "years_experience"):
        value = getattr(body, field)
        if value is not None:
            setattr(resume, field, value)
    db.commit()
    db.refresh(resume)
    return _detail(resume)


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: int, db: Session = Depends(get_db), owner: str = Depends(get_owner)):
    db.delete(_get(db, resume_id, owner))
    db.commit()


@router.get("/{resume_id}/matches", response_model=list[JobMatch])
def resume_matches(resume_id: int, limit: int = 30, min_score: float = 0, db: Session = Depends(get_db),
                   owner: str = Depends(get_owner)):
    resume = _get(db, resume_id, owner)
    statuses = application_statuses(db, resume_id)
    out = []
    for job, match in rank_jobs(db, resume, limit=max(1, min(limit, 200)), owner=owner):
        if match.score >= min_score:
            out.append(JobMatch(job=job, match=match.to_dict(), application_status=statuses.get(job.id)))
    return out
