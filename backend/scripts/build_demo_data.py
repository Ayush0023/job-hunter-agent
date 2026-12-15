"""Rebuild frontend/src/demo/demo-data.json (sample data for the click-through demo build).

Run from backend/:  python scripts/build_demo_data.py   then in frontend/:  npm run build:demo
Uses a throwaway database in your temp folder; your real data is not touched.
"""
import json, os, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB = Path(tempfile.gettempdir()) / "jha-demo.db"
os.environ.update(DATABASE_URL=f"sqlite:///{DB.as_posix()}", CHROMA_DIR=":memory:", LLM_PROVIDER="offline", EMBEDDING_PROVIDER="local")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
if DB.exists():
    DB.unlink()
from fastapi.testclient import TestClient
from app.main import app
from app.db import SessionLocal
from app.models import Application
import importlib.util
spec = importlib.util.spec_from_file_location("seed", ROOT / "scripts" / "seed_demo.py"); seed = importlib.util.module_from_spec(spec); spec.loader.exec_module(seed)
with TestClient(app) as c:
    seed.main()
    resumes = c.get("/api/resumes").json(); rid = resumes[0]["id"]
    matches = c.get(f"/api/resumes/{rid}/matches?limit=50").json()
    jobs = {m["job"]["id"]: c.get(f"/api/jobs/{m['job']['id']}").json() for m in matches}
    runs = {}
    plan = [("applied", 2), ("interview", 5), ("applied", 6), ("saved", None), ("rejected", 9), ("applied", 1), ("offer", 3)]
    now = datetime.now(timezone.utc)
    for m, (status, ago) in zip(matches[:7], plan):
        jid = m["job"]["id"]
        runs[jid] = c.post("/api/agent/run", json={"resume_id": rid, "job_id": jid}).json()
        if status != "saved":
            c.patch(f"/api/applications/{runs[jid]['application']['id']}", json={"status": "applied"})
            if status != "applied":
                c.patch(f"/api/applications/{runs[jid]['application']['id']}", json={"status": status})
        with SessionLocal() as db:
            a = db.get(Application, runs[jid]["application"]["id"])
            if ago is not None:
                a.applied_at = now - timedelta(days=ago)
            db.commit()
    for m in matches[7:]:
        runs[m["job"]["id"]] = c.post("/api/agent/run", json={"resume_id": rid, "job_id": m["job"]["id"]}).json()
    # agent runs created applications for the rest too; drop those so they stay untracked
    for m in matches[7:]:
        c.delete(f"/api/applications/{runs[m['job']['id']]['application']['id']}")
    out = {
        "resumes": resumes, "resume": c.get(f"/api/resumes/{rid}").json(),
        "matches": c.get(f"/api/resumes/{rid}/matches?limit=50").json(),
        "jobs": jobs, "runs": runs, "applications": c.get("/api/applications").json(),
        "stats": c.get("/api/stats").json(),
    }
OUT = ROOT.parent / "frontend" / "src" / "demo" / "demo-data.json"
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(json.dumps(out, indent=1, default=str))
print(len(out["matches"]), "matches;", len(out["applications"]), "apps;", out["stats"]["by_status"])
