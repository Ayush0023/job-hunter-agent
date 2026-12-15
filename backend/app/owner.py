"""Per-visitor data without a login.

The web app makes a random id once per browser (kept in localStorage) and sends it as
the X-Visitor-Id header. Resumes, applications and hand-added jobs belong to that id, so
one visitor never sees another's data. Requests without the header (local use, scripts,
tests) share the owner "".
"""
import re

from fastapi import Header, HTTPException
from sqlalchemy import or_

from .models import Job

_VALID = re.compile(r"[A-Za-z0-9_-]{8,64}")


def get_owner(x_visitor_id: str | None = Header(default=None)) -> str:
    value = (x_visitor_id or "").strip()
    if value and not _VALID.fullmatch(value):
        raise HTTPException(400, "Invalid visitor id.")
    return value


def visible_jobs(owner: str):
    """Shared jobs (sample and fetched, owner "") plus the jobs this visitor added."""
    return or_(Job.owner == "", Job.owner == owner)
