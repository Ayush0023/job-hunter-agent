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
