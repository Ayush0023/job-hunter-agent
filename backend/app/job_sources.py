"""Free public job APIs (no key needed). We never scrape LinkedIn/Naukri.

- Remotive  https://remotive.com/api/remote-jobs   (remote jobs)
- Arbeitnow https://www.arbeitnow.com/api/job-board-api
- Jobicy    https://jobicy.com/api/v2/remote-jobs   (remote jobs)
Please respect each site's terms: show the source and link back to the original posting.
"""
from __future__ import annotations

import html
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser

import httpx

log = logging.getLogger(__name__)
TIMEOUT = 20.0
HEADERS = {"User-Agent": "JobHunterAgent/1.0 (open-source portfolio project)"}


class JobSourceError(Exception):
    def __init__(self, source: str, message: str):
        self.source = source
        super().__init__(f"{source}: {message}")


@dataclass
class JobPosting:
    source: str
    external_id: str
    title: str
    company: str
    description: str
    url: str = ""
    location: str = ""
    job_type: str = ""
    remote: bool = False
    salary: str = ""
    tags: list[str] = field(default_factory=list)
    posted_at: datetime | None = None


class _TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag):
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(raw: str) -> str:
    if not raw:
        return ""
    parser = _TextExtractor()
    parser.feed(raw)
    text = html.unescape("".join(parser.parts))
    lines = [" ".join(l.split()) for l in text.splitlines()]
    out: list[str] = []
    for l in lines:
        if l or (out and out[-1]):
            out.append(l)
    return "\n".join(out).strip()


def _parse_date(value) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc)
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00").replace(" ", "T"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, OSError):
        return None


def _get(url: str, source: str, params: dict | None = None, client: httpx.Client | None = None) -> dict:
    try:
        c = client or httpx.Client(timeout=TIMEOUT, headers=HEADERS, follow_redirects=True)
        resp = c.get(url, params=params)
    except httpx.HTTPError as exc:
        raise JobSourceError(source, f"could not connect ({exc.__class__.__name__}). Check your internet.") from exc
    if resp.status_code == 429:
        raise JobSourceError(source, "too many requests. Wait a few minutes and try again.")
    if resp.status_code != 200:
        raise JobSourceError(source, f"returned HTTP {resp.status_code}.")
    try:
        return resp.json()
    except ValueError as exc:
        raise JobSourceError(source, "returned something that isn't JSON.") from exc


def _matches(query: str, *fields: str) -> bool:
    if not query:
        return True
    hay = " ".join(fields).lower()
    return all(word in hay for word in query.lower().split())


def fetch_remotive(query: str = "", limit: int = 20, client: httpx.Client | None = None) -> list[JobPosting]:
    params = {"limit": limit}
    if query:
        params["search"] = query
    data = _get("https://remotive.com/api/remote-jobs", "remotive", params, client)
    jobs = []
    for j in data.get("jobs", [])[:limit]:
        jobs.append(JobPosting(
            source="remotive", external_id=str(j.get("id", "")), title=j.get("title", "").strip(),
            company=j.get("company_name", ""), description=html_to_text(j.get("description", "")),
            url=j.get("url", ""), location=j.get("candidate_required_location", "") or "Remote",
            job_type=(j.get("job_type") or "").replace("_", " "), remote=True, salary=j.get("salary") or "",
            tags=list(j.get("tags") or [])[:15], posted_at=_parse_date(j.get("publication_date")),
        ))
    return jobs


def fetch_arbeitnow(query: str = "", limit: int = 20, client: httpx.Client | None = None) -> list[JobPosting]:
    jobs: list[JobPosting] = []
    for page in range(1, 4):
        data = _get("https://www.arbeitnow.com/api/job-board-api", "arbeitnow", {"page": page}, client)
        for j in data.get("data", []):
            tags = list(j.get("tags") or [])
            if not _matches(query, j.get("title", ""), " ".join(tags), j.get("description", "")):
                continue
            jobs.append(JobPosting(
                source="arbeitnow", external_id=str(j.get("slug", "")), title=j.get("title", "").strip(),
                company=j.get("company_name", ""), description=html_to_text(j.get("description", "")),
                url=j.get("url", ""), location=j.get("location", ""), job_type=", ".join(j.get("job_types") or []),
                remote=bool(j.get("remote")), tags=tags[:15], posted_at=_parse_date(j.get("created_at")),
            ))
            if len(jobs) >= limit:
                return jobs
        if not (data.get("links") or {}).get("next"):
            break
    return jobs


def fetch_jobicy(query: str = "", limit: int = 20, client: httpx.Client | None = None) -> list[JobPosting]:
    params: dict = {"count": min(max(limit, 1), 50)}
    if query:
        params["tag"] = query
    data = _get("https://jobicy.com/api/v2/remote-jobs", "jobicy", params, client)
    jobs = []
    for j in data.get("jobs", [])[:limit]:
        salary = ""
        if j.get("annualSalaryMin") and j.get("annualSalaryMax"):
            salary = f"{j.get('salaryCurrency', '')} {j['annualSalaryMin']}-{j['annualSalaryMax']}/yr".strip()
        job_type = j.get("jobType")
        jobs.append(JobPosting(
            source="jobicy", external_id=str(j.get("id", "")), title=html.unescape(j.get("jobTitle", "")).strip(),
            company=j.get("companyName", ""), description=html_to_text(j.get("jobDescription") or j.get("jobExcerpt") or ""),
            url=j.get("url", ""), location=j.get("jobGeo", "") or "Remote",
            job_type=", ".join(job_type) if isinstance(job_type, list) else (job_type or ""), remote=True, salary=salary,
            tags=list(j.get("jobIndustry") or [])[:15], posted_at=_parse_date(j.get("pubDate")),
        ))
    return jobs


SOURCES = {"remotive": fetch_remotive, "arbeitnow": fetch_arbeitnow, "jobicy": fetch_jobicy}


def fetch_jobs(source: str, query: str = "", limit: int = 20, client: httpx.Client | None = None) -> list[JobPosting]:
    if source not in SOURCES:
        raise JobSourceError(source, f"unknown source. Choose one of: {', '.join(SOURCES)}")
    limit = max(1, min(limit, 50))
    return [j for j in SOURCES[source](query, limit, client) if j.title and j.external_id]
