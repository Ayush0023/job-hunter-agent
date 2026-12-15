"""Skill dictionary and rule-based skill extraction.

Works with no AI at all, so the app is useful even without an API key.
The LLM (when configured) can add extra skills on top of these.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# canonical name -> (category, aliases). Aliases are matched case-insensitively
# unless they start with "CS:" (case-sensitive, used for short ambiguous words).
SKILLS: dict[str, tuple[str, list[str]]] = {
    # Languages
    "Python": ("Languages", ["python", "python3"]),
    "Java": ("Languages", ["java", "core java", "java 8", "java 17"]),
    "JavaScript": ("Languages", ["javascript", "js", "es6", "ecmascript"]),
    "TypeScript": ("Languages", ["typescript", "ts"]),
    "C++": ("Languages", ["c++", "cpp"]),
    "C#": ("Languages", ["c#", "csharp"]),
    "C": ("Languages", ["c programming", "c language", "CS:C/C++"]),
    "Go": ("Languages", ["golang", "go lang", "CS:Go"]),
    "Rust": ("Languages", ["rust"]),
    "Kotlin": ("Languages", ["kotlin"]),
    "Swift": ("Languages", ["CS:Swift"]),
    "PHP": ("Languages", ["php"]),
    "Ruby": ("Languages", ["ruby"]),
    "Scala": ("Languages", ["scala"]),
    "SQL": ("Languages", ["sql", "t-sql", "pl/sql", "plsql"]),
    "Bash": ("Languages", ["bash", "shell scripting", "shell script"]),
    # Frontend
    "React": ("Frontend", ["react", "react.js", "reactjs", "react js"]),
    "Next.js": ("Frontend", ["next.js", "nextjs", "next js"]),
    "Angular": ("Frontend", ["angular", "angularjs"]),
    "Vue": ("Frontend", ["vue", "vue.js", "vuejs"]),
    "Redux": ("Frontend", ["redux", "redux toolkit"]),
    "HTML": ("Frontend", ["html", "html5"]),
    "CSS": ("Frontend", ["css", "css3", "scss", "sass"]),
    "Tailwind CSS": ("Frontend", ["tailwind", "tailwindcss", "tailwind css"]),
    "Bootstrap": ("Frontend", ["bootstrap"]),
    "React Native": ("Frontend", ["react native"]),
    "Flutter": ("Frontend", ["flutter"]),
    # Backend
    "Node.js": ("Backend", ["node.js", "nodejs", "node js", "CS:Node"]),
    "Express": ("Backend", ["CS:Express", "express.js", "expressjs"]),
    "Django": ("Backend", ["django", "django rest framework", "drf"]),
    "Flask": ("Backend", ["flask"]),
    "FastAPI": ("Backend", ["fastapi", "fast api"]),
    "Spring Boot": ("Backend", ["spring boot", "springboot", "CS:Spring"]),
    "Hibernate": ("Backend", ["hibernate", "jpa"]),
    ".NET": ("Backend", [".net", "dotnet", "asp.net", ".net core"]),
    "REST APIs": ("Backend", ["rest api", "rest apis", "restful", "CS:REST"]),
    "GraphQL": ("Backend", ["graphql"]),
    "Microservices": ("Backend", ["microservices", "microservice"]),
    "gRPC": ("Backend", ["grpc"]),
    # Data / AI
    "Machine Learning": ("AI & Data", ["machine learning", "ml"]),
    "Deep Learning": ("AI & Data", ["deep learning", "neural networks", "neural network"]),
    "NLP": ("AI & Data", ["nlp", "natural language processing"]),
    "Computer Vision": ("AI & Data", ["computer vision", "opencv"]),
    "LLMs": ("AI & Data", ["llm", "llms", "large language models", "large language model", "genai", "generative ai", "gen ai"]),
    "RAG": ("AI & Data", ["rag", "retrieval augmented generation", "retrieval-augmented generation"]),
    "LangChain": ("AI & Data", ["langchain"]),
    "LangGraph": ("AI & Data", ["langgraph"]),
    "Prompt Engineering": ("AI & Data", ["prompt engineering"]),
    "Vector Databases": ("AI & Data", ["vector database", "vector databases", "vector db", "chroma", "chromadb", "pinecone", "faiss", "weaviate", "qdrant", "pgvector"]),
    "TensorFlow": ("AI & Data", ["tensorflow", "keras"]),
    "PyTorch": ("AI & Data", ["pytorch", "torch"]),
    "scikit-learn": ("AI & Data", ["scikit-learn", "sklearn", "scikit learn"]),
    "Hugging Face": ("AI & Data", ["hugging face", "huggingface", "transformers"]),
    "pandas": ("AI & Data", ["pandas"]),
    "NumPy": ("AI & Data", ["numpy"]),
    "Data Analysis": ("AI & Data", ["data analysis", "data analytics"]),
    "Power BI": ("AI & Data", ["power bi", "powerbi"]),
    "Tableau": ("AI & Data", ["tableau"]),
    "Spark": ("AI & Data", ["pyspark", "apache spark", "CS:Spark"]),
    "ETL": ("AI & Data", ["etl", "informatica", "data pipeline", "data pipelines"]),
    # Databases
    "PostgreSQL": ("Databases", ["postgresql", "postgres"]),
    "MySQL": ("Databases", ["mysql"]),
    "MongoDB": ("Databases", ["mongodb", "mongo"]),
    "Redis": ("Databases", ["redis"]),
    "SQLite": ("Databases", ["sqlite"]),
    "Oracle": ("Databases", ["oracle db", "oracle database", "oracle"]),
    "Firebase": ("Databases", ["firebase", "firestore"]),
    "DynamoDB": ("Databases", ["dynamodb"]),
    "Elasticsearch": ("Databases", ["elasticsearch", "elastic search"]),
    # Cloud / DevOps
    "AWS": ("Cloud & DevOps", ["aws", "amazon web services", "ec2", "s3", "lambda"]),
    "Azure": ("Cloud & DevOps", ["azure", "microsoft azure"]),
    "GCP": ("Cloud & DevOps", ["gcp", "google cloud", "google cloud platform"]),
    "Docker": ("Cloud & DevOps", ["docker", "containerization", "containers"]),
    "Kubernetes": ("Cloud & DevOps", ["kubernetes", "k8s"]),
    "CI/CD": ("Cloud & DevOps", ["ci/cd", "ci cd", "github actions", "jenkins", "gitlab ci"]),
    "Linux": ("Cloud & DevOps", ["linux", "unix"]),
    "Terraform": ("Cloud & DevOps", ["terraform"]),
    # Tools & practices
    "Git": ("Tools", ["git", "github", "gitlab", "version control"]),
    "Postman": ("Tools", ["postman"]),
    "Jira": ("Tools", ["jira"]),
    "Agile": ("Tools", ["agile", "scrum"]),
    "Unit Testing": ("Tools", ["unit testing", "pytest", "junit", "jest", "unit tests", "test driven development", "tdd"]),
    "DSA": ("Tools", ["data structures", "algorithms", "dsa", "data structures and algorithms"]),
    "OOP": ("Tools", ["oop", "oops", "object oriented programming", "object-oriented programming", "object oriented"]),
    "System Design": ("Tools", ["system design", "low level design", "high level design", "lld", "hld"]),
}

_SKILL_CATEGORY = {name: cat for name, (cat, _) in SKILLS.items()}

# Words that mark the "nice to have" part of a job description.
_PREFERRED_HEADINGS = re.compile(
    r"(nice[- ]to[- ]have|good[- ]to[- ]have|preferred|bonus|plus points?|a plus|desirable|optional)",
    re.IGNORECASE,
)
_SECTION_HEADING = re.compile(
    r"^\s*(?:#+\s*)?([A-Za-z][A-Za-z /&'-]{2,60}):?\s*$"
)


@dataclass(frozen=True)
class _Pattern:
    skill: str
    regex: re.Pattern


def _build_patterns() -> list[_Pattern]:
    patterns: list[_Pattern] = []
    for skill, (_, aliases) in SKILLS.items():
        for alias in aliases:
            case_sensitive = alias.startswith("CS:")
            word = alias[3:] if case_sensitive else alias
            # Custom word boundaries so "java" doesn't match "javascript" and "c++" still works.
            body = re.escape(word).replace(r"\ ", r"[\s\-]+")
            pat = rf"(?<![A-Za-z0-9+#.]){body}(?![A-Za-z0-9+#])"
            flags = 0 if case_sensitive else re.IGNORECASE
            patterns.append(_Pattern(skill, re.compile(pat, flags)))
    return patterns


_PATTERNS = _build_patterns()


def extract_skills(text: str) -> list[str]:
    """Return canonical skill names found in the text, in a stable order."""
    if not text:
        return []
    found = {p.skill for p in _PATTERNS if p.regex.search(text)}
    return sorted(found, key=lambda s: (list(SKILLS).index(s)))


def category_of(skill: str) -> str:
    return _SKILL_CATEGORY.get(skill, "Other")


def group_by_category(skills: list[str]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    for s in skills:
        groups.setdefault(category_of(s), []).append(s)
    return groups


def normalize_skill(name: str) -> str:
    """Map any alias (e.g. 'reactjs') to its canonical name, or title-case unknown skills."""
    cleaned = name.strip()
    if not cleaned:
        return ""
    hits = extract_skills(cleaned)
    if len(hits) == 1:
        return hits[0]
    for skill in SKILLS:
        if skill.lower() == cleaned.lower():
            return skill
    return cleaned


def split_required_preferred(description: str) -> tuple[str, str]:
    """Split a job description into (required part, nice-to-have part).

    Everything after a heading such as "Nice to have" or "Preferred" counts as
    preferred until the next heading that isn't one of those.
    """
    required: list[str] = []
    preferred: list[str] = []
    in_preferred = False
    for line in description.splitlines():
        stripped = line.strip()
        heading = _SECTION_HEADING.match(stripped)
        if heading or (stripped.endswith(":") and len(stripped) < 70):
            in_preferred = bool(_PREFERRED_HEADINGS.search(stripped))
            (preferred if in_preferred else required).append(line)
            continue
        if _PREFERRED_HEADINGS.match(stripped.lstrip("-*• ")):
            # A bullet like "Preferred: Docker, AWS" counts as preferred on its own.
            preferred.append(line)
            continue
        (preferred if in_preferred else required).append(line)
    return "\n".join(required), "\n".join(preferred)


def extract_job_skills(description: str, title: str = "") -> tuple[list[str], list[str]]:
    """Return (required skills, preferred skills) for a job."""
    req_text, pref_text = split_required_preferred(description)
    required = extract_skills(f"{title}\n{req_text}")
    preferred = [s for s in extract_skills(pref_text) if s not in required]
    return required, preferred


_YEARS = re.compile(
    r"(\d{1,2})(?:\.\d)?\s*\+?\s*(?:-|to|–)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)",
    re.IGNORECASE,
)


_SENIOR = re.compile(r"\b(senior|sr\.?)\b", re.I)
_LEAD = re.compile(r"\b(lead|staff|principal|head|architect|manager|director|vp)\b", re.I)


def title_years(title: str) -> float:
    """Years a job title implies when the posting doesn't say: Senior about 4, Lead/Staff/Head and above about 6."""
    if re.search(r"\b(junior|jr\.?|intern|trainee|fresher|graduate)\b", title, re.I):
        return 0.0
    if _LEAD.search(title):
        return 6.0
    if _SENIOR.search(title):
        return 4.0
    return 0.0


def required_years(description: str) -> float:
    """Smallest 'N years' requirement mentioned in a job description (0 if none or a fresher role)."""
    if re.search(r"\b(fresher|freshers|entry[- ]level|new grad|graduate trainee|0\s*-\s*1\s*years?)\b", description, re.I):
        return 0.0
    values = [float(m.group(1)) for m in _YEARS.finditer(description) if float(m.group(1)) <= 15]
    return min(values) if values else 0.0
