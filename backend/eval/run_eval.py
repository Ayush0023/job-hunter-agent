"""Evaluate match-score quality on the hand-labelled set in eval/dataset.json.

Run from backend/:  python -m eval.run_eval
Metrics (per resume, then averaged):
- pairwise accuracy: for every two jobs with different labels, does the better-labelled one score higher?
- precision@k: share of the top k scored jobs that are labelled good (2), k = min(3, number of good jobs)
- band accuracy: good jobs score >= 55 and poor jobs score < 45
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from app.embeddings import Embedder, HashingEmbedder  # noqa: E402
from app.matching import score_match  # noqa: E402
from app.resume_parser import parse_resume_rules  # noqa: E402

GOOD_MIN, POOR_MAX = 55.0, 45.0


def evaluate(embedder: Embedder | None = None, dataset_path: Path = ROOT / "dataset.json") -> dict:
    embedder = embedder or HashingEmbedder()
    data = json.loads(dataset_path.read_text())
    per_resume = {}
    for rid, labels in data["labels"].items():
        resume = parse_resume_rules(data["resumes"][rid])
        resume_vec = embedder.embed([resume.text])[0]
        scores = {}
        for jid in labels:
            job = data["jobs"][jid]
            scores[jid] = score_match(resume.text, resume.skills, resume.years_experience, job["title"],
                                      job["description"], embedder, resume_vector=resume_vec).score
        pairs = [(a, b) for a, b in combinations(labels, 2) if labels[a] != labels[b]]
        correct = sum(1 for a, b in pairs if (scores[a] > scores[b]) == (labels[a] > labels[b]))
        k = max(1, min(3, sum(1 for v in labels.values() if v == 2)))
        topk = sorted(scores, key=scores.get, reverse=True)[:k]
        banded = [j for j in labels if labels[j] in (0, 2)]
        band_ok = sum(1 for j in banded if (scores[j] >= GOOD_MIN if labels[j] == 2 else scores[j] < POOR_MAX))
        per_resume[rid] = {
            "pairwise_accuracy": round(correct / len(pairs), 3) if pairs else 1.0,
            "precision_at_3": round(sum(labels[j] == 2 for j in topk) / k, 3),
            "band_accuracy": round(band_ok / len(banded), 3) if banded else 1.0,
            "scores": dict(sorted(scores.items(), key=lambda kv: -kv[1])),
        }
    avg = {m: round(sum(r[m] for r in per_resume.values()) / len(per_resume), 3)
           for m in ("pairwise_accuracy", "precision_at_3", "band_accuracy")}
    return {"embedder": embedder.id, "average": avg, "per_resume": per_resume}


def main() -> None:
    report = evaluate()
    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
        return
    print(f"Embedder: {report['embedder']}\n")
    for rid, r in report["per_resume"].items():
        print(f"{rid}: pairwise={r['pairwise_accuracy']:.2f}  p@3={r['precision_at_3']:.2f}  bands={r['band_accuracy']:.2f}")
        for jid, s in r["scores"].items():
            print(f"    {s:5.1f}  {jid}")
    a = report["average"]
    print(f"\nAVERAGE  pairwise={a['pairwise_accuracy']:.2f}  p@3={a['precision_at_3']:.2f}  bands={a['band_accuracy']:.2f}")


if __name__ == "__main__":
    main()
