import os
import sys
import tempfile
from pathlib import Path

# Configure the app for tests BEFORE it is imported: temp SQLite, in-memory Chroma, fake LLM.
_TMP = tempfile.mkdtemp(prefix="jha-test-")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP}/test.db")
os.environ["CHROMA_DIR"] = ":memory:"
os.environ["LLM_PROVIDER"] = "fake"
os.environ["EMBEDDING_PROVIDER"] = "local"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.llm import reset_llm_cache, set_llm_override  # noqa: E402
from app.vector_store import get_index  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def clean_state():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    get_index().reset()
    set_llm_override(None)
    reset_llm_cache()
    yield
    set_llm_override(None)


@pytest.fixture
def resume_text() -> str:
    return (FIXTURES / "sample_resume.txt").read_text()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def make_pdf(text: str) -> bytes:
    """Build a small valid PDF containing the given text (one line per Tj)."""
    lines = text.splitlines()[:60]
    esc = [l.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", "replace") for l in lines]
    stream = b"BT /F1 9 Tf 40 800 Td 11 TL\n" + b"".join(b"(" + l + b") Tj T*\n" for l in esc) + b"ET"
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return bytes(out)
