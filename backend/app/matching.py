"""Match score between a resume and a job.

score (0-100) = 60% skills + 25% meaning (embedding similarity) + 15% experience fit
- skills: required skills count fully, nice-to-have skills count half
- meaning: cosine similarity of embeddings, scaled to 0..1 (see embeddings.calibrate)
- experience: full marks if you meet the years asked, minus 25% per missing year.
  Senior titles count as about 4 years and Lead/Staff/Head as about 6 when the text names none.
If the job lists only a few known skills, the skills part weighs less (a job that only says "Git"
is not a strong match because you know Git) and meaning takes the rest. If it lists none, meaning
gets 70% and experience 30%. A job asking for more experience than you have is scaled down
(down to 60% of the score), so a 5-year role can't rank as a strong match for a fresher.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .embeddings import Embedder, calibrate, cosine
from .skills import extract_job_skills, required_years, title_years

WEIGHTS = {"skills": 0.60, "semantic": 0.25, "experience": 0.15}
PREFERRED_WEIGHT = 0.5
FULL_CONFIDENCE_SKILLS = 4  # a job naming this many known skills gets the full skills weight


@dataclass
class MatchResult:
    score: float
    label: str
    skill_score: float | None
    semantic_score: float
    experience_score: float
    matched_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    missing_preferred: list[str] = field(default_factory=list)
    required_years: float = 0.0
    explanation: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def label_for(score: float) -> str:
    if score >= 70:
        return "strong"
    if score >= 45:
        return "fair"
    return "weak"


def experience_fit(resume_years: float, needed: float) -> float:
    gap = needed - resume_years
    return 1.0 if gap <= 0.5 else max(0.0, 1.0 - 0.25 * gap)


def score_match(
    resume_text: str,
    resume_skills: list[str],
    resume_years: float,
    job_title: str,
    job_description: str,
    embedder: Embedder,
    similarity: float | None = None,
    resume_vector: list[float] | None = None,
) -> MatchResult:
    required, preferred = extract_job_skills(job_description, job_title)
    have = set(resume_skills)

    matched = [s for s in required + preferred if s in have]
    missing_req = [s for s in required if s not in have]
    missing_pref = [s for s in preferred if s not in have]

    total = len(required) + PREFERRED_WEIGHT * len(preferred)
    got = sum(1 for s in required if s in have) + PREFERRED_WEIGHT * sum(1 for s in preferred if s in have)
    skill_score = (got / total) if total else None

    if similarity is None:
        job_vec = embedder.embed([f"{job_title}\n{job_description}"])[0]
        res_vec = resume_vector or embedder.embed([resume_text])[0]
        similarity = cosine(res_vec, job_vec)
    semantic = calibrate(similarity, embedder.id)

    needed = max(required_years(f"{job_title}\n{job_description}"), title_years(job_title))
    exp = experience_fit(resume_years, needed)

    if skill_score is None:
        raw = 0.7 * semantic + 0.3 * exp
    else:
        confidence = min(1.0, (len(required) + len(preferred)) / FULL_CONFIDENCE_SKILLS)
        w_skills = WEIGHTS["skills"] * confidence
        w_semantic = WEIGHTS["semantic"] + WEIGHTS["skills"] - w_skills
        raw = w_skills * skill_score + w_semantic * semantic + WEIGHTS["experience"] * exp
    if exp < 1.0:
        raw *= 0.6 + 0.4 * exp
    score = round(100 * raw, 1)

    parts = []
    if skill_score is not None:
        parts.append(f"You have {len([s for s in required if s in have])} of {len(required)} required skills")
    if missing_req:
        parts.append("missing: " + ", ".join(missing_req[:6]))
    if needed > resume_years + 0.5:
        parts.append(f"asks for {needed:g}+ years, you have {resume_years:g}")
    return MatchResult(
        score=score,
        label=label_for(score),
        skill_score=None if skill_score is None else round(skill_score, 3),
        semantic_score=round(semantic, 3),
        experience_score=round(exp, 3),
        matched_skills=matched,
        missing_skills=missing_req,
        missing_preferred=missing_pref,
        required_years=needed,
        explanation="; ".join(parts) + "." if parts else "No specific skills listed; scored on overall similarity.",
    )
