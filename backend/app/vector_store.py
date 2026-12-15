"""Chroma vector store for jobs.

Chroma is used as a fast search index. The database is the source of truth, so if the
Chroma folder is lost (e.g. free hosting restarts) the index is rebuilt from the database.
"""
from __future__ import annotations

import re
from functools import lru_cache

import chromadb
from chromadb.config import Settings as ChromaSettings

from .config import get_settings
from .embeddings import Embedder, get_embedder


def job_document(title: str, company: str, description: str, skills: list[str]) -> str:
    return f"{title}\n{company}\nSkills: {', '.join(skills)}\n{description}"[:6000]


class JobIndex:
    def __init__(self, embedder: Embedder, chroma_dir: str):
        settings = ChromaSettings(anonymized_telemetry=False, allow_reset=True)
        if chroma_dir == ":memory:":
            self.client = chromadb.EphemeralClient(settings=settings)
        else:
            self.client = chromadb.PersistentClient(path=chroma_dir, settings=settings)
        self.embedder = embedder
        # One collection per embedder, so switching providers never mixes vector sizes.
        name = "jobs_" + re.sub(r"[^a-zA-Z0-9_-]", "_", embedder.id)[:50]
        self.collection = self.client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})

    def count(self) -> int:
        return self.collection.count()

    def ids(self) -> set[int]:
        got = self.collection.get(include=[])
        return {int(i) for i in got["ids"]}

    def upsert(self, jobs: list[dict]) -> int:
        """jobs: [{id, title, company, description, skills}]"""
        if not jobs:
            return 0
        docs = [job_document(j["title"], j.get("company", ""), j.get("description", ""), j.get("skills", [])) for j in jobs]
        vectors = self.embedder.embed(docs)
        self.collection.upsert(
            ids=[str(j["id"]) for j in jobs],
            embeddings=vectors,
            documents=docs,
            metadatas=[{"title": j["title"][:200], "company": (j.get("company") or "")[:200]} for j in jobs],
        )
        return len(jobs)

    def delete(self, job_id: int) -> None:
        self.collection.delete(ids=[str(job_id)])

    def search(self, text: str, n: int = 20, query_vector: list[float] | None = None) -> list[tuple[int, float]]:
        """Return [(job_id, cosine similarity)] best first."""
        total = self.count()
        if total == 0:
            return []
        vec = query_vector or self.embedder.embed([text])[0]
        res = self.collection.query(query_embeddings=[vec], n_results=min(n, total), include=["distances"])
        return [(int(i), 1.0 - float(d)) for i, d in zip(res["ids"][0], res["distances"][0])]

    def similarity(self, text: str, job_id: int, query_vector: list[float] | None = None) -> float | None:
        from .embeddings import cosine

        got = self.collection.get(ids=[str(job_id)], include=["embeddings"])
        if not got["ids"]:
            return None
        vec = query_vector or self.embedder.embed([text])[0]
        return cosine(vec, list(got["embeddings"][0]))

    def reset(self) -> None:
        self.client.delete_collection(self.collection.name)
        self.collection = self.client.get_or_create_collection(name=self.collection.name, metadata={"hnsw:space": "cosine"})


@lru_cache
def get_index() -> JobIndex:
    return JobIndex(get_embedder(), get_settings().chroma_dir)
