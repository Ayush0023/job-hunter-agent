"""Load a demo resume and a few sample jobs so you can try the app without internet.

Run from backend/:  python scripts/seed_demo.py
             python scripts/seed_demo.py --if-empty   (only when there are no resumes or jobs yet)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import SessionLocal, init_db  # noqa: E402
from app.llm import get_llm  # noqa: E402
from app.models import Job, Resume  # noqa: E402
from app.resume_parser import parse_resume  # noqa: E402
from app.services import create_job  # noqa: E402


def main(if_empty: bool = False) -> None:
    init_db()
    data = json.loads((ROOT / "eval" / "dataset.json").read_text())
    with SessionLocal() as db:
        if if_empty and (db.query(Resume).first() or db.query(Job).first()):
            print("Demo data skipped: the database already has data.")
            return
        parsed = parse_resume((ROOT / "tests" / "fixtures" / "sample_resume.txt").read_text(), get_llm())
        db.add(Resume(filename="demo-resume.txt", name=parsed.name, headline=parsed.headline, text=parsed.text,
                      skills=parsed.skills, experience=parsed.experience, projects=parsed.projects,
                      education=parsed.education, years_experience=parsed.years_experience,
                      extracted_by=parsed.extracted_by))
        db.commit()
        companies = ["Nexora Labs", "Quanta AI", "Finlytics", "Brightcart", "Pixelforge", "Cartwheel", "Stackline",
                     "Ironbank Tech", "Ledgerly", "Cloudnest", "Fruitworks", "Tally & Co"]
        for (jid, job), company in zip(data["jobs"].items(), companies):
            create_job(db, source="demo", external_id=jid, title=job["title"], company=company,
                       description=job["description"], remote=jid in {"ai_engineer_fresher", "react_frontend"})
    print("Demo data added: 1 resume, 12 jobs.")


if __name__ == "__main__":
    main(if_empty="--if-empty" in sys.argv[1:])
