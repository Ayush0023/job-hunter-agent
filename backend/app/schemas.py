"""Request and response shapes for the API."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

Status = Literal["saved", "applied", "interview", "offer", "rejected"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ResumeOut(ORM):
    id: int
    filename: str
    name: str
    headline: str
    skills: list[str]
    experience: list[dict]
    projects: list[dict]
    education: list[str]
    years_experience: float
    extracted_by: str
    created_at: datetime


class ResumeDetail(ResumeOut):
    text: str
    skill_groups: dict[str, list[str]] = {}
    warnings: list[str] = []


class ResumeTextIn(BaseModel):
    text: str = Field(min_length=50, max_length=60000)
    filename: str = "pasted-resume.txt"


class ResumeUpdate(BaseModel):
    name: str | None = None
    headline: str | None = None
    skills: list[str] | None = None
    years_experience: float | None = Field(default=None, ge=0, le=40)


class JobIn(BaseModel):
    title: str = Field(min_length=2, max_length=500)
    company: str = Field(default="", max_length=255)
    description: str = Field(min_length=30, max_length=60000)
    location: str = ""
    url: HttpUrl | None = None
    salary: str = ""
    remote: bool = False


class JobOut(ORM):
    id: int
    source: str
    title: str
    company: str
    location: str
    job_type: str
    remote: bool
    url: str
    salary: str
    skills: list[str]
    tags: list[str]
    posted_at: datetime | None
    created_at: datetime


class JobDetail(JobOut):
    description: str
    preferred_skills: list[str] = []


class FetchJobsIn(BaseModel):
    source: Literal["remotive", "arbeitnow", "jobicy"] = "remotive"
    query: str = Field(default="", max_length=100)
    limit: int = Field(default=20, ge=1, le=50)


class FetchJobsOut(BaseModel):
    source: str
    fetched: int
    added: int
    skipped_existing: int
    jobs: list[JobOut]


class MatchOut(BaseModel):
    score: float
    label: str
    skill_score: float | None
    semantic_score: float
    experience_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    missing_preferred: list[str]
    required_years: float
    explanation: str


class JobMatch(BaseModel):
    job: JobOut
    match: MatchOut
    application_status: Status | None = None


class MatchIn(BaseModel):
    resume_id: int
    job_id: int


class AgentRunIn(BaseModel):
    resume_id: int
    job_id: int
    tone: Literal["professional", "enthusiastic", "concise"] = "professional"
    questions: list[str] = Field(default_factory=list, max_length=10)


class ApplicationOut(ORM):
    id: int
    job_id: int
    resume_id: int
    status: Status
    match_score: float | None
    matched_skills: list[str]
    missing_skills: list[str]
    cover_note: str
    answers: list[dict]
    review_notes: list[str]
    notes: str
    applied_at: datetime | None
    created_at: datetime
    updated_at: datetime
    job: JobOut


class AgentRunOut(BaseModel):
    application: ApplicationOut
    match: MatchOut
    job_analysis: dict
    steps: list[str]
    llm_used: bool
    warnings: list[str]


class ApplicationIn(BaseModel):
    resume_id: int
    job_id: int
    status: Status = "saved"
    notes: str = ""


class ApplicationUpdate(BaseModel):
    status: Status | None = None
    notes: str | None = Field(default=None, max_length=10000)
    cover_note: str | None = Field(default=None, max_length=20000)
    answers: list[dict] | None = None


class Stats(BaseModel):
    total_jobs: int
    total_resumes: int
    total_applications: int
    by_status: dict[str, int]
    average_match: float | None
    response_rate: float | None
    recent_activity: list[dict]


class LLMStatus(BaseModel):
    provider: str
    model: str
    available: bool
    embedding: str
    error: dict | None = None
