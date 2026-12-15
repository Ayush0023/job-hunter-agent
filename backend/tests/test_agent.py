import json

from app.agent.graph import find_unsupported_claims, run_agent
from app.embeddings import HashingEmbedder
from app.llm import FakeLLM, LLMError, OfflineProvider
from app.resume_parser import parse_resume_rules

JOB = {"title": "Python Backend Developer", "company": "Acme",
       "description": "Requirements:\n- Python\n- FastAPI\n- PostgreSQL\n- Kubernetes\nFreshers welcome."}


def _resume(text):
    r = parse_resume_rules(text)
    return {"name": r.name, "headline": r.headline, "skills": r.skills, "projects": r.projects, "experience": [],
            "education": r.education, "years_experience": r.years_experience, "text": r.text}


def test_offline_agent_uses_templates(resume_text):
    out = run_agent(OfflineProvider(), HashingEmbedder(), _resume(resume_text), JOB)
    assert out["steps"] == ["analyze_job", "score_match", "draft_cover_note", "draft_answers", "review"]
    assert out["cover_note"].startswith("Dear Hiring Team at Acme")
    assert "Priya Sharma" in out["cover_note"]
    assert "keen to learn Kubernetes" in out["cover_note"]  # honest about the missing skill
    assert out["review_issues"] == []
    assert len(out["answers"]) == 4 and out["llm_used"] is False
    assert out["match"]["missing_skills"] == ["Kubernetes"]


def test_review_catches_invented_skill_and_revises_once(resume_text):
    drafts = iter([
        "Dear Hiring Team,\nI have deep production experience with Kubernetes and Python.\nPriya Sharma",
        "Dear Hiring Team,\nI build APIs with Python and FastAPI, and I'm keen to learn Kubernetes.\nPriya Sharma",
    ])

    def responder(task, prompt):
        if task == "cover_note":
            return next(drafts)
        if task == "form_answers":
            return json.dumps({"answers": [{"question": "q", "answer": "I use Python and FastAPI."}]})
        return json.dumps({"summary": "Backend role", "responsibilities": ["APIs"], "seniority": "entry"})

    llm = FakeLLM(responder)
    out = run_agent(llm, HashingEmbedder(), _resume(resume_text), JOB, tone="concise", questions=["Why Acme?"])
    assert out["steps"][-3:] == ["revise", "draft_cover_note", "review"]
    assert out["revisions"] == 1 and out["review_issues"] == []
    assert "keen to learn Kubernetes" in out["cover_note"]
    revision_prompt = [c for c in llm.calls if c["task"] == "cover_note"][1]["prompt"]
    assert "Kubernetes" in revision_prompt and "PREVIOUS DRAFT" in revision_prompt
    assert "very concise" in revision_prompt
    assert out["answers"][0]["answer"] == "I use Python and FastAPI."
    assert len(out["answers"]) == 5  # 4 default + 1 custom; missing ones filled by templates


def test_llm_errors_fall_back_with_warnings(resume_text):
    class Flaky(FakeLLM):
        def generate(self, *a, **k):
            raise LLMError("gemini", "rate_limited", "429", "Wait a minute")
    out = run_agent(Flaky(), HashingEmbedder(), _resume(resume_text), JOB)
    assert out["cover_note"].startswith("Dear Hiring Team")
    assert len(out["warnings"]) == 3 and "rate_limited" in out["warnings"][0]


def test_unsupported_claims_allow_learning_sentences():
    assert find_unsupported_claims("I know Python and Rust.", ["Python"]) == ["Rust"]
    assert find_unsupported_claims("I'm keen to learn Rust.", ["Python"]) == []
