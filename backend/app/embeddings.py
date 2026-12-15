"""Text embeddings.

Default is a free, offline 'hashing' embedder: no key, no download, same output every run.
It mixes words, word pairs and detected skills into a fixed-size vector. Set
EMBEDDING_PROVIDER=gemini to use Gemini's semantic embeddings instead.
"""
from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache
from typing import Protocol

from .config import get_settings
from .skills import extract_skills

_TOKEN = re.compile(r"[a-z0-9][a-z0-9+#.]*")
_STOP = set("""a an and are as at be by for from has have in is it its of on or that the this to was were will with
you your we our they their i me my he she them us not but if then so than too very can could should would may
about into over under also more most such only other some any all each per via using use used work working etc
job role team company candidate candidates experience years year strong good great ability skills skill knowledge""".split())


class Embedder(Protocol):
    @property
    def id(self) -> str: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _bucket(token: str, dim: int) -> tuple[int, float]:
    h = int.from_bytes(hashlib.md5(token.encode()).digest()[:8], "little")
    return h % dim, (1.0 if (h >> 40) & 1 else -1.0)


class HashingEmbedder:
    """Deterministic feature-hashing embedder (free and offline)."""

    def __init__(self, dim: int = 768, skill_weight: float = 3.0):
        self.dim = dim
        self.skill_weight = skill_weight

    @property
    def id(self) -> str:
        return f"local-hash-{self.dim}"

    def _features(self, text: str) -> dict[str, float]:
        words = [w.rstrip(".") for w in _TOKEN.findall(text.lower())]
        words = [w for w in words if w and w not in _STOP and len(w) > 1]
        feats: dict[str, float] = {}
        for w in words:
            feats[f"w:{w}"] = feats.get(f"w:{w}", 0) + 1
        for a, b in zip(words, words[1:]):
            feats[f"b:{a}_{b}"] = feats.get(f"b:{a}_{b}", 0) + 0.5
        for s in extract_skills(text):
            feats[f"s:{s.lower()}"] = self.skill_weight
        return {k: (1 + math.log(v)) if v >= 1 else v for k, v in feats.items()}

    def embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for feat, weight in self._features(text).items():
            idx, sign = _bucket(feat, self.dim)
            vec[idx] += sign * weight
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_one(t) for t in texts]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


# Typical similarity range per embedder, used to turn raw cosine into a 0..1 score.
CALIBRATION = {"local": (0.02, 0.45), "gemini": (0.55, 0.85)}


def calibrate(similarity: float, embedder_id: str) -> float:
    low, high = CALIBRATION["gemini" if embedder_id.startswith("gemini") else "local"]
    return max(0.0, min(1.0, (similarity - low) / (high - low)))


_override: Embedder | None = None


def set_embedder_override(e: Embedder | None) -> None:
    global _override
    _override = e
    get_embedder.cache_clear()


@lru_cache
def get_embedder() -> Embedder:
    if _override is not None:
        return _override
    s = get_settings()
    if s.embedding_provider == "gemini":
        from .llm.gemini import GeminiEmbedder
        return GeminiEmbedder(s.gemini_api_key, s.embedding_model, timeout=s.llm_timeout_seconds)
    return HashingEmbedder()
