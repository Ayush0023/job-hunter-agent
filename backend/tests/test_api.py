from pathlib import Path

from app.job_sources import JobPosting
from tests.conftest import make_pdf

GOOD = {"title": "Python Backend Developer", "company": "Acme",
        "description": "Build REST APIs with Python, FastAPI and PostgreSQL. Docker is a plus. Freshers welcome."}
POOR = {"title": "iOS Developer", "company": "Fruit", "description": "Build iPhone apps with Swift and SwiftUI. 3+ years."}


def _upload(client, text):
    r = client.post("/api/resumes", files={"file": ("cv.pdf", make_pdf(text), "application/pdf")})
    assert r.status_code == 201, r.text
    return r.json()


def test_health_and_llm_status(client):
    assert client.get("/api/health").json()["status"] == "ok"
    s = client.get("/api/llm/status").json()
    assert s["provider"] == "fake" and s["available"] and s["embedding"].startswith("local")
    assert client.post("/api/llm/test").json()["ok"] is True


def test_full_flow(client, resume_text):
    resume = _upload(client, resume_text)
    assert resume["extracted_by"] == "rules+fake" and "FastAPI" in resume["skills"]
    assert "AI & Data" in resume["skill_groups"]

    good = client.post("/api/jobs", json=GOOD).json()
    poor = client.post("/api/jobs", json=POOR).json()
    assert "FastAPI" in good["skills"]

    matches = client.get(f"/api/resumes/{resume['id']}/matches").json()
    assert [m["job"]["id"] for m in matches] == [good["id"], poor["id"]]
    assert matches[0]["match"]["score"] > matches[1]["match"]["score"]

    run = client.post("/api/agent/run", json={"resume_id": resume["id"], "job_id": good["id"], "tone": "enthusiastic"})
    assert run.status_code == 200, run.text
    data = run.json()
    assert data["application"]["status"] == "saved" and data["application"]["cover_note"]
    assert "draft_cover_note" in data["steps"] and data["llm_used"]
    app_id = data["application"]["id"]

    upd = client.patch(f"/api/applications/{app_id}", json={"status": "applied", "notes": "Sent via careers page"}).json()
    assert upd["status"] == "applied" and upd["applied_at"]
    client.patch(f"/api/applications/{app_id}", json={"status": "interview"})
    client.post("/api/applications", json={"resume_id": resume["id"], "job_id": poor["id"], "status": "rejected"})

    stats = client.get("/api/stats").json()
    assert stats["by_status"]["interview"] == 1 and stats["by_status"]["rejected"] == 1
    assert stats["total_applications"] == 2 and stats["response_rate"] == 1.0
    assert sum(d["applied"] for d in stats["recent_activity"]) == 1

    matches = client.get(f"/api/resumes/{resume['id']}/matches").json()
    assert matches[0]["application_status"] == "interview"
    assert client.get("/api/applications?status=interview").json()[0]["job"]["title"] == GOOD["title"]


def test_edit_resume_skills(client, resume_text):
    rid = client.post("/api/resumes/text", json={"text": resume_text}).json()["id"]
    r = client.patch(f"/api/resumes/{rid}", json={"skills": ["python", "reactjs", "Figma", "Python"]}).json()
    assert r["skills"] == ["Python", "React", "Figma"]


def test_fetch_jobs_dedupes(client, monkeypatch):
    postings = [JobPosting(source="remotive", external_id="1", title="Python Dev", company="X",
                           description="Python and Django", remote=True)]
    monkeypatch.setattr("app.routers.jobs.fetch_jobs", lambda s, q, n: postings)
    first = client.post("/api/jobs/fetch", json={"source": "remotive", "query": "python"}).json()
    second = client.post("/api/jobs/fetch", json={"source": "remotive", "query": "python"}).json()
    assert first["added"] == 1 and second["added"] == 0 and second["skipped_existing"] == 1
    assert client.get("/api/jobs?source=remotive").json()[0]["skills"] == ["Python", "Django"]


def test_fetch_error_is_502(client, monkeypatch):
    from app.job_sources import JobSourceError

    def boom(*a):
        raise JobSourceError("remotive", "could not connect")
    monkeypatch.setattr("app.routers.jobs.fetch_jobs", boom)
    r = client.post("/api/jobs/fetch", json={"source": "remotive"})
    assert r.status_code == 502 and "could not connect" in r.json()["detail"]


def test_validation_and_404s(client):
    assert client.post("/api/resumes", files={"file": ("cv.docx", b"xx", "application/octet-stream")}).status_code == 415
    assert client.post("/api/resumes", files={"file": ("cv.pdf", make_pdf("tiny"), "application/pdf")}).status_code == 422
    assert client.post("/api/jobs", json={"title": "x", "description": "short"}).status_code == 422
    assert client.get("/api/jobs/999").status_code == 404
    assert client.post("/api/agent/run", json={"resume_id": 1, "job_id": 1}).status_code == 404
    assert client.patch("/api/applications/5", json={"status": "applied"}).status_code == 404
    assert client.patch("/api/applications/5", json={"status": "ghosted"}).status_code == 422


def test_delete_job_removes_from_index(client, resume_text):
    rid = client.post("/api/resumes/text", json={"text": resume_text}).json()["id"]
    jid = client.post("/api/jobs", json=GOOD).json()["id"]
    assert client.delete(f"/api/jobs/{jid}").status_code == 204
    assert client.get(f"/api/resumes/{rid}/matches").json() == []


def test_deleting_resume_removes_its_applications(client):
    text = (Path(__file__).parent / "fixtures" / "sample_resume.txt").read_text()
    rid = client.post("/api/resumes/text", json={"text": text}).json()["id"]
    jid = client.post("/api/jobs", json={"title": "Python Developer", "company": "Acme",
                                         "description": "We need Python, FastAPI and SQL skills for this backend role."}).json()["id"]
    assert client.post("/api/applications", json={"resume_id": rid, "job_id": jid}).status_code == 201
    assert client.delete(f"/api/resumes/{rid}").status_code == 204
    assert client.get("/api/applications").json() == []


A = {"X-Visitor-Id": "visitor-aaaa-1111"}
B = {"X-Visitor-Id": "visitor-bbbb-2222"}


def test_each_visitor_sees_only_their_own_data(client, resume_text):
    shared = client.post("/api/jobs", json=GOOD).json()  # no header: shared, like the sample jobs
    assert client.get("/api/resumes", headers=A).json() == []  # a new visitor starts with no resume

    ra = client.post("/api/resumes/text", json={"text": resume_text}, headers=A).json()
    rb = client.post("/api/resumes/sample", headers=B).json()
    assert "Demo User" in client.get(f"/api/resumes/{rb['id']}", headers=B).json()["text"]
    assert [r["id"] for r in client.get("/api/resumes", headers=A).json()] == [ra["id"]]
    assert [r["id"] for r in client.get("/api/resumes", headers=B).json()] == [rb["id"]]
    assert client.get("/api/resumes").json() == []  # local, header-less use sees neither
    assert client.get(f"/api/resumes/{ra['id']}", headers=B).status_code == 404
    assert client.patch(f"/api/resumes/{ra['id']}", json={"name": "x"}, headers=B).status_code == 404
    assert client.delete(f"/api/resumes/{ra['id']}", headers=B).status_code == 404

    own_job = client.post("/api/jobs", json=POOR, headers=A).json()
    assert {j["id"] for j in client.get("/api/jobs", headers=A).json()} == {shared["id"], own_job["id"]}
    assert {j["id"] for j in client.get("/api/jobs", headers=B).json()} == {shared["id"]}
    assert client.get(f"/api/jobs/{own_job['id']}", headers=B).status_code == 404
    assert client.delete(f"/api/jobs/{shared['id']}", headers=A).status_code == 403
    matches_b = client.get(f"/api/resumes/{rb['id']}/matches", headers=B).json()
    assert own_job["id"] not in {m["job"]["id"] for m in matches_b}

    app_a = client.post("/api/applications", json={"resume_id": ra["id"], "job_id": shared["id"], "status": "applied"},
                        headers=A).json()
    assert client.post("/api/applications", json={"resume_id": ra["id"], "job_id": shared["id"]},
                       headers=B).status_code == 404
    assert client.post("/api/agent/run", json={"resume_id": ra["id"], "job_id": shared["id"]},
                       headers=B).status_code == 404
    assert client.get("/api/applications", headers=B).json() == []
    assert client.patch(f"/api/applications/{app_a['id']}", json={"status": "offer"}, headers=B).status_code == 404
    assert client.delete(f"/api/applications/{app_a['id']}", headers=B).status_code == 404
    assert client.get("/api/stats", headers=A).json()["total_applications"] == 1
    sb = client.get("/api/stats", headers=B).json()
    assert sb["total_applications"] == 0 and sb["total_resumes"] == 1 and sb["total_jobs"] == 1


def test_bad_visitor_id_is_rejected(client):
    assert client.get("/api/resumes", headers={"X-Visitor-Id": "../../etc"}).status_code == 400
