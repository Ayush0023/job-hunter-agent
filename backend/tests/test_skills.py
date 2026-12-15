from app.skills import extract_job_skills, extract_skills, normalize_skill, required_years


def test_word_boundaries():
    found = extract_skills("Java and JavaScript, C++ and C#, React.js, Node.js")
    assert {"Java", "JavaScript", "C++", "C#", "React", "Node.js"} <= set(found)
    assert extract_skills("JavaScript only") == ["JavaScript"]  # 'java' must not match inside 'javascript'


def test_ambiguous_words_are_not_skills():
    text = "We'd love to express interest; the rest of the team works in spring and summer at a node of the office."
    assert extract_skills(text) == []


def test_case_sensitive_short_names():
    assert "REST APIs" in extract_skills("Built REST APIs")
    assert "Go" in extract_skills("Backend in Go and Python")


def test_required_vs_preferred():
    desc = "Requirements:\n- Python\n- SQL\n\nNice to have:\n- Docker\n- Kubernetes\n"
    required, preferred = extract_job_skills(desc, "Backend Developer")
    assert required == ["Python", "SQL"]
    assert preferred == ["Docker", "Kubernetes"]


def test_years():
    assert required_years("Need 3+ years of experience") == 3
    assert required_years("2-4 yrs") == 2
    assert required_years("Freshers welcome") == 0
    assert required_years("No experience mentioned") == 0


def test_normalize():
    assert normalize_skill("reactjs") == "React"
    assert normalize_skill("postgres") == "PostgreSQL"
    assert normalize_skill("Figma") == "Figma"
