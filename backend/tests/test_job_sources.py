import httpx
import pytest

from app.job_sources import JobSourceError, fetch_jobs, html_to_text


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_html_to_text():
    text = html_to_text("<p>We need:</p><ul><li>Python &amp; SQL</li><li>Docker</li></ul>")
    assert "We need:" in text and "- Python & SQL" in text and "- Docker" in text


def test_remotive():
    payload = {"jobs": [{"id": 1, "url": "https://remotive.com/1", "title": "Python Developer", "company_name": "Acme",
                         "tags": ["python"], "job_type": "full_time", "publication_date": "2026-12-01T10:00:00",
                         "candidate_required_location": "Worldwide", "salary": "", "description": "<p>Python, FastAPI</p>"}]}

    def handler(req):
        assert req.url.params["search"] == "python"
        return httpx.Response(200, json=payload)
    jobs = fetch_jobs("remotive", "python", 5, client=_client(handler))
    assert jobs[0].title == "Python Developer" and jobs[0].remote and jobs[0].job_type == "full time"
    assert jobs[0].description == "Python, FastAPI" and jobs[0].posted_at.year == 2026


def test_arbeitnow_filters_by_query():
    payload = {"data": [
        {"slug": "a", "company_name": "A", "title": "React Developer", "description": "<p>React</p>", "remote": True,
         "url": "u", "tags": ["react"], "job_types": ["full time"], "location": "Berlin", "created_at": 1765000000},
        {"slug": "b", "company_name": "B", "title": "Sales Manager", "description": "sales", "remote": False,
         "url": "u", "tags": [], "job_types": [], "location": "Munich", "created_at": 1765000000},
    ], "links": {"next": None}}
    jobs = fetch_jobs("arbeitnow", "react", 10, client=_client(lambda r: httpx.Response(200, json=payload)))
    assert [j.external_id for j in jobs] == ["a"]


def test_jobicy():
    payload = {"jobs": [{"id": 9, "url": "u", "jobTitle": "ML Engineer", "companyName": "C", "jobIndustry": ["AI"],
                         "jobType": ["full-time"], "jobGeo": "Anywhere", "jobDescription": "<p>PyTorch</p>",
                         "pubDate": "2026-12-10 08:00:00", "annualSalaryMin": 50000, "annualSalaryMax": 70000,
                         "salaryCurrency": "USD"}]}
    jobs = fetch_jobs("jobicy", "", 5, client=_client(lambda r: httpx.Response(200, json=payload)))
    assert jobs[0].salary == "USD 50000-70000/yr" and jobs[0].job_type == "full-time"


def test_source_errors():
    with pytest.raises(JobSourceError, match="HTTP 500"):
        fetch_jobs("remotive", client=_client(lambda r: httpx.Response(500)))
    with pytest.raises(JobSourceError, match="too many requests"):
        fetch_jobs("remotive", client=_client(lambda r: httpx.Response(429)))

    def boom(req):
        raise httpx.ConnectError("no network")
    with pytest.raises(JobSourceError, match="could not connect"):
        fetch_jobs("jobicy", client=_client(boom))
    with pytest.raises(JobSourceError, match="unknown source"):
        fetch_jobs("linkedin")
