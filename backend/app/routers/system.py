from fastapi import APIRouter

from ..config import get_settings
from ..embeddings import get_embedder
from ..llm import LLMError, get_llm
from ..schemas import LLMStatus

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health():
    return {"status": "ok", "app": get_settings().app_name}


@router.get("/llm/status", response_model=LLMStatus)
def llm_status():
    llm = get_llm()
    err = getattr(llm, "config_error", None)
    try:
        emb = get_embedder().id
    except LLMError as exc:
        emb, err = "unavailable", err or exc
    return LLMStatus(provider=llm.name if not err else get_settings().llm_provider, model=llm.model or "auto",
                     available=llm.available, embedding=emb, error=err.to_dict() if err else None)


@router.post("/llm/test")
def llm_test():
    """Send a tiny prompt to the configured AI to check the key and model work."""
    llm = get_llm()
    err = getattr(llm, "config_error", None)
    if err:
        return {"ok": False, "error": err.to_dict()}
    if not llm.available:
        return {"ok": False, "error": {"provider": "offline", "code": "offline", "message": "No AI provider configured.",
                                       "hint": "Set LLM_PROVIDER and its key in backend/.env, then restart."}}
    try:
        answer = llm.generate("TASK: ping\nReply with the single word: pong")
    except LLMError as exc:
        return {"ok": False, "error": exc.to_dict()}
    return {"ok": True, "provider": llm.name, "model": llm.model, "answer": answer.strip()[:100]}
