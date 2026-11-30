from app.evals.metrics import (
    EvalResult,
    aggregate_metrics,
    calculate_mrr,
    calculate_precision_at_k,
    calculate_recall_at_k,
    hit_at_k,
    precision_from_flags,
    relevance_flags,
    reciprocal_rank,
)


def test_id_based_metrics():
    retrieved, truth = ["a", "b", "c"], ["b", "z"]
    assert calculate_recall_at_k(retrieved, truth, 3) == 0.5
    assert calculate_precision_at_k(retrieved, truth, 3) == 1 / 3
    assert calculate_mrr(retrieved, truth) == 0.5
    assert calculate_recall_at_k(retrieved, [], 3) == 0.0


def test_phrase_relevance_is_case_insensitive():
    assert relevance_flags(["Uses BGE-M3 here", "nothing"], ["bge-m3"]) == [True, False]
    assert relevance_flags(["x"], [" "]) == [False]  # blank phrases never match


def test_flag_metrics():
    flags = [False, True, False]
    assert hit_at_k(flags, 1) == 0.0
    assert hit_at_k(flags, 2) == 1.0
    assert reciprocal_rank(flags) == 0.5
    assert precision_from_flags(flags, 2) == 0.5
    assert precision_from_flags([], 5) == 0.0


def test_unlabelled_queries_are_skipped_not_scored():
    scored = EvalResult("q1", "q", "", [], [], relevance_flags=[True])
    unlabelled = EvalResult("q2", "q", "", [], [])
    summary = aggregate_metrics([scored, unlabelled], 5)
    assert summary["scored_queries"] == 1
    assert summary["skipped_queries"] == 1
    assert summary["mrr"] == 1.0


def test_no_labels_gives_none_not_zero():
    summary = aggregate_metrics([EvalResult("q", "q", "", [], [])], 5)
    assert summary["hit_rate_at_k"] is None and summary["mrr"] is None
