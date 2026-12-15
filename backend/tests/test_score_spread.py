"""Scores must follow the fit: a resume scores high on a job in its own field and low elsewhere."""
from app.embeddings import get_embedder
from app.matching import score_match
from app.resume_parser import parse_resume_rules

RESUMES = {
    "python": """Demo User
Python Developer
Projects
Chat with PDF | Python, LangChain, RAG
Technical Skills
Python, FastAPI, REST APIs, Machine Learning, scikit-learn, pandas, Git, Docker""",
    "java": """Ravi Kumar
Java Backend Developer
Experience
Software Engineer, Infosys
Jul 2023 - Dec 2025
- Built REST APIs with Java, Spring Boot, Hibernate and MySQL; JUnit, Maven, Docker, Jenkins
Technical Skills
Java, Spring Boot, Hibernate, Kafka, MySQL, JUnit, Maven""",
    "marketing": """Neha Gupta
Marketing Executive
Experience
Marketing Executive, BrightAds
Jan 2024 - Dec 2025
- Ran social media marketing and Google Ads campaigns, SEO and content writing
Skills
Social media marketing, SEO, Content writing, Canva, Google Ads, Communication""",
    "empty": "Sam\nLooking for a job. Hard working person, ready to learn anything. Please give me a chance.",
}
JOBS = {
    "python": ("Junior AI Engineer (Python)", "Fresher Python developer for LLM features: Python, FastAPI, REST APIs, "
               "machine learning, scikit-learn, pandas, RAG with LangChain. Git and Docker a plus. 0-1 years."),
    "java": ("Java Backend Developer", "Microservices with Java, Spring Boot, Hibernate, MySQL and Kafka. JUnit, Maven, "
             "Docker, Jenkins. 2+ years of Java experience required."),
    "marketing": ("Digital Marketing Associate", "Social media marketing campaigns, SEO, Google Ads and content writing. "
                  "Canva and good communication. 1+ year in marketing."),
}


def _score(resume_key: str, job_key: str) -> float:
    r = parse_resume_rules(RESUMES[resume_key])
    title, desc = JOBS[job_key]
    return score_match(r.text, r.skills, r.years_experience, title, desc, get_embedder()).score


def test_scores_follow_the_fit():
    for field in JOBS:
        own = _score(field, field)
        assert own >= 70, (field, own)
        for other in JOBS:
            if other != field:
                assert _score(field, other) <= 45, (field, other)
                assert own - _score(field, other) >= 35


def test_near_empty_resume_scores_low_everywhere():
    assert all(_score("empty", job) <= 35 for job in JOBS)
