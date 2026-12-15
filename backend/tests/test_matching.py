from app.embeddings import HashingEmbedder, cosine
from app.matching import experience_fit, label_for, score_match
from app.resume_parser import parse_resume_rules

EMB = HashingEmbedder()


def _score(resume_text, title, desc):
    r = parse_resume_rules(resume_text)
    return score_match(r.text, r.skills, r.years_experience, title, desc, EMB)


def test_good_beats_partial_beats_poor(resume_text):
    good = _score(resume_text, "Python Backend Developer", "Python, FastAPI, PostgreSQL, Docker, REST APIs. Freshers.")
    partial = _score(resume_text, "Data Analyst", "SQL, Power BI, Tableau, Excel. Python preferred.")
    poor = _score(resume_text, "iOS Developer", "Swift, SwiftUI, Xcode. 3+ years.")
    assert good.score > partial.score > poor.score
    assert good.label == "strong" and poor.label == "weak"


def test_missing_skills_split(resume_text):
    m = _score(resume_text, "AI Engineer", "Requirements:\n- Python\n- PyTorch\n- LangGraph\nNice to have:\n- Kubernetes")
    assert set(m.missing_skills) == {"PyTorch", "LangGraph"}
    assert m.missing_preferred == ["Kubernetes"]
    assert "Python" in m.matched_skills
    assert "missing:" in m.explanation and "PyTorch" in m.explanation


def test_experience_penalty(resume_text):
    junior = _score(resume_text, "Python Developer", "Python, FastAPI. Freshers.")
    senior = _score(resume_text, "Python Developer", "Python, FastAPI. 5+ years of experience.")
    assert senior.score < junior.score
    assert experience_fit(0, 0) == 1 and experience_fit(0, 2) == 0.5 and experience_fit(0, 8) == 0


def test_labels():
    assert label_for(80) == "strong" and label_for(50) == "fair" and label_for(10) == "weak"


def test_embedder_is_deterministic_and_meaningful():
    a = EMB.embed_one("python fastapi backend developer")
    assert a == HashingEmbedder().embed_one("python fastapi backend developer")
    close = EMB.embed_one("backend engineer using python and fastapi")
    far = EMB.embed_one("accountant for gst filing and tally")
    assert cosine(a, close) > cosine(a, far)
    assert abs(sum(x * x for x in a) - 1) < 1e-9


def test_one_shared_skill_is_not_a_strong_match(resume_text):
    # A trainer role that only mentions Git used to score 100% on skills.
    m = _score(resume_text, "Customer Trainer", "Run onboarding workshops for enterprise clients. Git is a plus.")
    assert m.label != "strong"


def test_senior_and_lead_titles_count_as_experience(resume_text):
    plain = _score(resume_text, "Full Stack Engineer", "React, Node.js, PostgreSQL, Docker, REST APIs.")
    senior = _score(resume_text, "Senior Full Stack Engineer", "React, Node.js, PostgreSQL, Docker, REST APIs.")
    lead = _score(resume_text, "Lead Full Stack Engineer", "React, Node.js, PostgreSQL, Docker, REST APIs.")
    junior = _score(resume_text, "Junior Full Stack Engineer", "React, Node.js, PostgreSQL, Docker, REST APIs.")
    assert senior.required_years == 4 and lead.required_years == 6 and junior.required_years == 0
    assert lead.score < senior.score < plain.score
    assert junior.required_years == 0 and abs(junior.score - plain.score) < 5


def test_big_experience_gap_is_never_strong(resume_text):
    m = _score(resume_text, "Full Stack Engineer", "React, Node.js, Django, PostgreSQL. 5+ years of experience.")
    assert m.label != "strong"
