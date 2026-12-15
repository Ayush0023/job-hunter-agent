from eval.run_eval import evaluate


def test_match_scores_rank_jobs_like_humans():
    report = evaluate()
    avg = report["average"]
    assert avg["pairwise_accuracy"] >= 0.9, report
    assert avg["precision_at_3"] >= 0.8, report
    assert avg["band_accuracy"] >= 0.85, report
