"""The AI chain: Groq (if keyed) -> Pollinations (free) -> offline, per request, never crashing."""
import httpx
import pytest

from app.agent.graph import run_agent
from app.config import Settings
from app.embeddings import HashingEmbedder
from app.llm import ChainProvider, FakeLLM, LLMError, build_llm, resolve_chain
from app.llm import _http
from app.llm.pollinations import KEYED_URL, PUBLIC_URL, PollinationsProvider


def _resp(status, payload, url="https://x.test/"):
    return httpx.Response(status, json=payload, request=httpx.Request("POST", url))


def _ok(text):
    return _resp(200, {"choices": [{"message": {"content": text}}]})


@pytest.fixture
def calls(monkeypatch):
    queue: list = []
    seen: list = []

    def fake(url, **kw):
        seen.append({"url": url, **kw})
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(_http.httpx, "post", fake)
    monkeypatch.setattr(_http.time, "sleep", lambda s: None)
    return queue, seen


def test_auto_chain_order():
    assert resolve_chain(Settings(llm_provider="auto")) == ["pollinations"]
    assert resolve_chain(Settings(llm_provider="auto", groq_api_key="g")) == ["groq", "pollinations"]
    assert resolve_chain(Settings(llm_provider="auto", groq_api_key="g", pollinations_enabled=False)) == ["groq"]
    assert resolve_chain(Settings(llm_provider="auto", pollinations_enabled=False)) == []
    assert build_llm(Settings(llm_provider="auto", pollinations_enabled=False)).available is False
    assert build_llm(Settings(llm_provider="offline")).available is False
    chain = build_llm(Settings(llm_provider="auto", groq_api_key="g"))
    assert isinstance(chain, ChainProvider) and [p.name for p in chain.providers] == ["groq", "pollinations"]


def test_default_is_auto_with_pollinations(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    s = Settings(_env_file=None)
    assert s.llm_provider == "auto" and resolve_chain(s) == ["pollinations"]


def test_pollinations_public_endpoint_without_key(calls):
    queue, seen = calls
    queue.append(_ok("pong"))
    assert PollinationsProvider().generate("hi", system="sys") == "pong"
    assert seen[0]["url"] == PUBLIC_URL and "Authorization" not in seen[0]["headers"]
    queue.append(_ok("pong"))
    PollinationsProvider("pk").generate("hi")
    assert seen[1]["url"] == KEYED_URL and seen[1]["headers"]["Authorization"] == "Bearer pk"


@pytest.mark.parametrize("item", [
    _resp(429, {"error": "Too many requests"}),
    _resp(500, {"error": "boom"}),
    _ok(""),
    httpx.ReadTimeout("slow"),
    httpx.ConnectError("down"),
    httpx.RemoteProtocolError("cut"),
])
def test_pollinations_errors_become_llm_errors(calls, item):
    queue, _ = calls
    queue.append(item)
    with pytest.raises(LLMError):
        PollinationsProvider().generate("hi")


def test_groq_failure_falls_to_pollinations(calls):
    queue, seen = calls
    queue += [_resp(401, {"error": {"message": "Invalid API Key"}}), _ok("from pollinations")]
    chain = build_llm(Settings(llm_provider="auto", groq_api_key="bad"))
    assert chain.generate("hi") == "from pollinations"
    assert "groq" in seen[0]["url"] and seen[1]["url"] == PUBLIC_URL
    assert chain.last_used == "pollinations"
    # Groq is now cooling down, so the next request goes straight to Pollinations.
    queue.append(_ok("again"))
    assert chain.generate("hi") == "again" and len(seen) == 3


def test_groq_rate_limit_then_bad_json_falls_through(calls):
    queue, _ = calls
    queue += [_resp(429, {"error": {"message": "slow down"}})] * 3  # Groq retries twice, then gives up
    queue.append(_ok('{"answers": []}'))
    chain = build_llm(Settings(llm_provider="auto", groq_api_key="g"))
    assert chain.generate_json("hi") == {"answers": []}


def test_all_fail_raises_llm_error_and_cools_down(calls):
    queue, seen = calls
    queue += [httpx.ReadTimeout("slow")]
    now = [0.0]
    chain = ChainProvider([PollinationsProvider()], cooldown_seconds=60, clock=lambda: now[0])
    with pytest.raises(LLMError) as exc:
        chain.generate("hi")
    assert exc.value.code == "all_failed"
    with pytest.raises(LLMError) as exc:  # during cooldown: no network call, instant offline
        chain.generate("hi")
    assert exc.value.code == "cooldown" and len(seen) == 1
    now[0] = 61
    queue.append(_ok("back"))
    assert chain.generate("hi") == "back"


def test_unexpected_exception_is_contained():
    class Broken(FakeLLM):
        name = "broken"

        def generate(self, *a, **k):
            raise RuntimeError("bug")

    chain = ChainProvider([Broken(), FakeLLM()])
    assert chain.generate("TASK: cover_note\nx") == FakeLLM().generate("TASK: cover_note\nx")


def test_bad_json_does_not_pause_provider(calls):
    queue, _ = calls
    queue += [_ok("not json at all"), _ok('{"x": 1}')]
    chain = ChainProvider([PollinationsProvider()])
    with pytest.raises(LLMError):
        chain.generate_json("hi")
    assert chain.generate_json("hi") == {"x": 1}


def test_agent_still_answers_when_every_provider_fails(calls, resume_text):
    from tests.test_agent import JOB, _resume
    queue, _ = calls
    queue += [httpx.ConnectError("down")] * 10
    chain = build_llm(Settings(llm_provider="auto"))
    out = run_agent(chain, HashingEmbedder(), _resume(resume_text), JOB)
    assert out["cover_note"].startswith("Dear Hiring Team")
    assert len(out["answers"]) >= 4 and out["warnings"]
