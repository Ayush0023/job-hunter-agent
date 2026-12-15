import json
from datetime import date

import pytest

from app.llm import FakeLLM, LLMError
from app.resume_parser import ResumeReadError, estimate_years, parse_resume, parse_resume_rules, pdf_to_text
from tests.conftest import make_pdf


def test_rules_extract_profile(resume_text):
    r = parse_resume_rules(resume_text)
    assert r.name == "Priya Sharma"
    assert "Python Developer" in r.headline
    for s in ["Python", "FastAPI", "PostgreSQL", "scikit-learn", "Docker", "RAG", "Vector Databases"]:
        assert s in r.skills
    assert any(p["name"] == "Resume Screener" for p in r.projects)
    assert 0.1 < r.years_experience < 0.6  # a 3-month internship


def test_estimate_years():
    assert estimate_years("Engineer, X\nJan 2020 - Dec 2021", today=date(2026, 1, 1)) == 2.0
    assert estimate_years("Engineer\n2024 - Present", today=date(2026, 1, 1)) == 2.0
    assert estimate_years("nothing here") == 0


def test_llm_skills_must_appear_in_resume(resume_text):
    def responder(task, prompt):
        return json.dumps({"name": "Priya Sharma", "headline": "Python dev", "skills": ["Python", "Kubernetes", "Pydantic", "flask"],
                           "experience": [{"role": "Backend Intern", "company": "Acme Analytics", "duration": "3 months"}],
                           "projects": [], "education": ["B.Tech"], "years_experience": 0.25})
    r = parse_resume(resume_text, FakeLLM(responder))
    assert "Kubernetes" not in r.skills  # invented by the model, not in the resume
    assert "Flask" in r.skills
    assert r.experience[0]["company"] == "Acme Analytics"
    assert r.extracted_by == "rules+fake"


def test_llm_failure_falls_back_to_rules(resume_text):
    class Broken(FakeLLM):
        def generate(self, *a, **k):
            raise LLMError("fake", "rate_limited", "429", "wait")
    r = parse_resume(resume_text, Broken())
    assert r.extracted_by == "rules"
    assert r.warnings and "rate_limited" in r.warnings[0]
    assert "Python" in r.skills


def test_pdf_roundtrip(resume_text):
    text = pdf_to_text(make_pdf(resume_text))
    assert "Priya Sharma" in text and "FastAPI" in text


def test_empty_pdf_rejected():
    with pytest.raises(ResumeReadError):
        pdf_to_text(make_pdf("hi"))
    with pytest.raises(ResumeReadError):
        pdf_to_text(b"%PDF-1.4 garbage")
