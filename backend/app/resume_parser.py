"""Turn a resume (PDF or text) into structured data.

Step 1 (always, free): rules find skills, sections and years of experience.
Step 2 (if an LLM is configured): the LLM fills in projects, experience and a headline.
LLM skills are kept only if the resume text actually mentions them, so nothing is invented.
"""
from __future__ import annotations

import io
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import date

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .llm import LLMError, LLMProvider
from .skills import extract_skills, normalize_skill

log = logging.getLogger(__name__)

SECTION_NAMES = {
    "experience": ["experience", "work experience", "professional experience", "internships", "internship", "employment", "training"],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "education": ["education", "academic details", "qualifications"],
    "skills": ["skills", "technical skills", "core skills", "tech stack"],
}
_MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_RANGE = re.compile(
    r"(?P<m1>[A-Za-z]{3,9})?\.?\s*(?P<y1>(?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?:(?P<m2>[A-Za-z]{3,9})\.?\s*)?(?P<y2>(?:19|20)\d{2}|present|current|now|till date)",
    re.IGNORECASE,
)


class ResumeReadError(ValueError):
    pass


@dataclass
class ParsedResume:
    text: str
    name: str = ""
    headline: str = ""
    skills: list[str] = field(default_factory=list)
    experience: list[dict] = field(default_factory=list)
    projects: list[dict] = field(default_factory=list)
    education: list[str] = field(default_factory=list)
    years_experience: float = 0.0
    extracted_by: str = "rules"
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def pdf_to_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # noqa: BLE001
                raise ResumeReadError("This PDF is password protected. Please upload an unlocked copy.") from exc
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except PdfReadError as exc:
        raise ResumeReadError("Couldn't read this PDF. Try exporting it again from Word/Google Docs.") from exc
    text = text.replace(" ", " ")
    if len(text.strip()) < 50:
        raise ResumeReadError("This PDF has almost no text (it may be a scanned image). Upload a text-based PDF.")
    return text


def split_sections(text: str) -> dict[str, str]:
    lookup = {alias: key for key, aliases in SECTION_NAMES.items() for alias in aliases}
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.splitlines():
        key = lookup.get(line.strip().lower().rstrip(":"))
        if key:
            current = key
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def _month(word: str | None, default: int) -> int:
    return _MONTHS.get((word or "")[:3].lower(), default)


def estimate_years(experience_text: str, today: date | None = None) -> float:
    """Add up date ranges in the experience section ('Jan 2024 - Present'). Training-only = 0."""
    today = today or date.today()
    months = 0
    for m in _RANGE.finditer(experience_text):
        y1, y2 = int(m.group("y1")), m.group("y2").lower()
        start = y1 * 12 + _month(m.group("m1"), 1)
        if y2.isdigit():
            end = int(y2) * 12 + _month(m.group("m2"), 12) + 1  # inclusive of the last month
        else:
            end = today.year * 12 + today.month
        if 0 < end - start < 12 * 40:
            months += end - start
    return round(months / 12, 1)


def _guess_name(header: str) -> str:
    lines = [ln.strip() for ln in header.splitlines() if ln.strip()]
    for i, line in enumerate(lines):
        words = len(line.split())
        # A one-word name (e.g. "Ayush") counts only as the very first line of the resume.
        if (2 <= words <= 4 or (words == 1 and i == 0 and line.isalpha())) and not re.search(r"[@\d|:/]", line):
            return line.title() if line.isupper() else line
    return ""


def _guess_headline(header: str, name: str) -> str:
    for line in header.splitlines():
        line = line.strip()
        if line and line != name and not re.search(r"@|\d{5}", line) and len(line) < 120:
            return line
    return ""


def _rule_projects(projects_text: str) -> list[dict]:
    projects: list[dict] = []
    for line in projects_text.splitlines():
        line = line.strip()
        if not line or line.startswith(("•", "-", "*", "–")):
            if projects and line:
                projects[-1]["summary"] = (projects[-1]["summary"] + " " + line.lstrip("•-*– ")).strip()
            continue
        if "|" in line or len(line) < 80:
            title = line.split("|")[0].strip()
            projects.append({"name": title, "summary": "", "tech": extract_skills(line)})
    return projects[:8]


def parse_resume_rules(text: str) -> ParsedResume:
    sections = split_sections(text)
    name = _guess_name(sections.get("header", ""))
    exp_text = sections.get("experience", "")
    education = [l.strip() for l in sections.get("education", "").splitlines() if l.strip()][:6]
    years = estimate_years(exp_text) if exp_text and "training" not in exp_text.lower()[:40] else 0.0
    return ParsedResume(
        text=text,
        name=name,
        headline=_guess_headline(sections.get("header", ""), name),
        skills=extract_skills(text),
        projects=_rule_projects(sections.get("projects", "")),
        education=education,
        years_experience=years,
    )


EXTRACT_PROMPT = """TASK: extract_resume
Read the resume below and return JSON with exactly these keys:
{{"name": str, "headline": str (one line, e.g. "Python developer, B.Tech IT 2026"),
 "skills": [str] (technical skills written in the resume only),
 "experience": [{{"role": str, "company": str, "duration": str, "highlights": [str]}}] (jobs and internships only, not courses),
 "projects": [{{"name": str, "summary": str (one sentence), "tech": [str]}}],
 "education": [str],
 "years_experience": number (full-time + internship years; 0 for a fresher)}}
Use only facts written in the resume. Do not guess or add skills that are not there.

RESUME:
{text}"""


def _mentioned(skill: str, text_lower: str) -> bool:
    return skill.lower() in text_lower or bool(extract_skills(skill) and set(extract_skills(skill)) & set(extract_skills(text_lower)))


def parse_resume(text: str, llm: LLMProvider | None = None) -> ParsedResume:
    parsed = parse_resume_rules(text)
    if llm is None or not llm.available:
        return parsed
    try:
        data = llm.generate_json(EXTRACT_PROMPT.format(text=text[:15000]),
                                 system="You extract facts from resumes accurately and never invent information.")
    except LLMError as exc:
        log.warning("LLM resume extraction failed: %s", exc)
        parsed.warnings.append(f"AI extraction skipped ({exc.code}): {exc.hint or exc.message}")
        return parsed

    low = text.lower()
    llm_skills = [normalize_skill(s) for s in data.get("skills", []) if isinstance(s, str)]
    extra = [s for s in llm_skills if s and s not in parsed.skills and _mentioned(s, low)]
    parsed.skills = parsed.skills + extra
    parsed.name = str(data.get("name") or parsed.name)[:255]
    parsed.headline = str(data.get("headline") or parsed.headline)[:500]
    if isinstance(data.get("experience"), list):
        parsed.experience = [e for e in data["experience"] if isinstance(e, dict)][:10]
    if isinstance(data.get("projects"), list) and data["projects"]:
        parsed.projects = [p for p in data["projects"] if isinstance(p, dict)][:10]
    if isinstance(data.get("education"), list) and data["education"]:
        parsed.education = [str(e) for e in data["education"]][:6]
    try:
        parsed.years_experience = max(0.0, min(40.0, float(data.get("years_experience", parsed.years_experience))))
    except (TypeError, ValueError):
        pass
    parsed.extracted_by = f"rules+{llm.name}"
    return parsed
