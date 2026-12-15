"""Deploy settings: Neon/Render style DATABASE_URL and the Render host in CORS."""
from app.config import Settings


def test_plain_postgres_urls_use_psycopg_driver():
    neon = "postgresql://user:pw@ep-x-123.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    assert Settings(database_url=neon).database_url == (
        "postgresql+psycopg://user:pw@ep-x-123.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require")
    assert Settings(database_url="postgres://u:p@h:5432/db").database_url == "postgresql+psycopg://u:p@h:5432/db"


def test_other_database_urls_are_unchanged():
    for url in ("sqlite:///./data/jobhunter.db", "postgresql+psycopg://u:p@localhost/jobhunter"):
        assert Settings(database_url=url).database_url == url


def test_render_host_is_allowed_for_cors(monkeypatch):
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "job-hunter.onrender.com")
    origins = Settings(cors_origins="http://localhost:5173").cors_origin_list
    assert origins == ["http://localhost:5173", "https://job-hunter.onrender.com"]
    monkeypatch.delenv("RENDER_EXTERNAL_HOSTNAME")
    assert Settings(cors_origins="http://localhost:5173").cors_origin_list == ["http://localhost:5173"]
