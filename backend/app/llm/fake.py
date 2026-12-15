"""Offline and fake providers.

- OfflineProvider: no AI. The app falls back to rule-based extraction and template drafts.
- FakeLLM: deterministic answers for tests, so tests never need a key or the internet.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable

from .base import LLMError, LLMProvider


class OfflineProvider(LLMProvider):
    name = "offline"
    available = False

    def generate(self, prompt: str, system: str = "", json_mode: bool = False) -> str:
        raise LLMError("offline", "offline", "No AI provider is configured.",
                       "Set LLM_PROVIDER=gemini (or groq/ollama) and the key in backend/.env")


class FakeLLM(LLMProvider):
    """Answers based on the 'TASK:' line in each prompt. Records every call for assertions."""

    name = "fake"

    def __init__(self, responder: Callable[[str, str], str] | None = None, **kw):
        super().__init__(model="fake-model")
        self.calls: list[dict] = []
        self.responder = responder

    def generate(self, prompt: str, system: str = "", json_mode: bool = False) -> str:
        task = (re.search(r"TASK:\s*(\w+)", prompt) or re.search(r"(\w+)", "unknown")).group(1)
        self.calls.append({"task": task, "prompt": prompt, "json": json_mode})
        if self.responder:
            return self.responder(task, prompt)
        return json.dumps(_DEFAULTS.get(task, {"text": "ok"})) if json_mode else _TEXT.get(task, "ok")


_DEFAULTS = {
    "extract_resume": {
        "name": "Test Candidate",
        "headline": "B.Tech IT graduate and Python developer",
        "skills": ["Python", "FastAPI"],
        "experience": [],
        "projects": [{"name": "Demo Project", "summary": "A demo project.", "tech": ["Python"]}],
        "education": ["B.Tech Information Technology"],
        "years_experience": 0,
    },
    "analyze_job": {"summary": "Build backend APIs.", "responsibilities": ["Build APIs"], "seniority": "entry",
                    "skills": ["Python"]},
    "form_answers": {"answers": [{"question": "Why do you want to join?", "answer": "Fake answer."}]},
    "review": {"issues": []},
}
_TEXT = {"cover_note": "Dear Hiring Team,\n\nThis is a fake cover note.\n\nRegards,\nTest Candidate"}
