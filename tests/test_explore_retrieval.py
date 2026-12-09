"""Exploratory retrieval curves over k and token budgets (ADR 0052); no API, local vectors."""

import json
import math

import numpy as np
import pytest

from config import (
    ANALYSIS_FILE,
    CHUNK_FILES,
    CONTROL_CHUNK_FILES,
    CONTROL_EMBEDDING_FILES,
    CONTROL_STRATEGIES,
    EMBEDDING_FILES,
    GROUND_TRUTH_FILE,
    QUERY_EMBEDDINGS_FILE,
    QUESTIONS_FILE,
    RELEVANCE_MIN_OVERLAP,
    SECTIONS_FILE,
    STRATEGY_IDS,
    TOP_K,
)
from evaluate_retrieval import question_scores
from explore_retrieval import (
    METRICS,
    auc,
    budget_block,
    budget_recall,
    curves,
    first_over_budget,
    lead_questions,
    load_wanted,
    rankings,
    retrieval_block,
    similarity_block,
    similarity_curves,
    threshold_block,
    within_budget,
)
from stats import friedman

# Hand-made spans in one token space: D001 has two sections, D002 one.
SECTIONS = {
    "D001#a": {"section_id": "D001#a", "doc_id": "D001", "start_token": 0, "end_token": 100},
    "D001#b": {"section_id": "D001#b", "doc_id": "D001", "start_token": 100, "end_token": 300},
    "D002#c": {"section_id": "D002#c", "doc_id": "D002", "start_token": 0, "end_token": 400},
}
WANTED = {
    "Q1": [SECTIONS["D001#a"]],
    "Q2": [SECTIONS["D001#a"], SECTIONS["D001#b"]],
    "Q3": [SECTIONS["D002#c"]],
}
QIDS = sorted(WANTED)
KS = (1, 2, 3, 5)


def chunk(key, doc, number, start, end):
    return {
        "chunk_id": f"{key}_{doc}_{number:04d}",
        "doc_id": doc,
        "strategy": STRATEGY_IDS.get(key) or CONTROL_STRATEGIES[key],
        "text": "x",
        "start_token": start,
        "end_token": end,
    }


def chunks_for(key):
    """Five chunks: 1-3 in D001, 4-5 in D002."""
    return [
        chunk(key, "D001", 1, 0, 50),  # inside D001#a
        chunk(key, "D001", 2, 50, 200),  # D001#a and D001#b
        chunk(key, "D001", 3, 290, 300),  # D001#b
        chunk(key, "D002", 1, 0, 200),  # D002#c
        chunk(key, "D002", 2, 200, 400),  # D002#c
    ]


# One-hot directions per chunk; a query mixes them with distinct weights, so the cosine
# ranking is fixed by hand (largest weight first).
QUERY_WEIGHTS = {
    "Q1": [5, 4, 3, 2, 1],  # D001 chunks first
    "Q2": [1, 2, 5, 4, 3],  # 3, 4, 5, 2, 1
    "Q3": [1, 2, 3, 4, 5],  # D002 chunks first
}


@pytest.fixture
def files(tmp_path):
    strategies, vectors = {}, {}
    for key in ("C1", "C2"):
        rows = chunks_for(key)
        path = tmp_path / f"chunks_{key.lower()}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        strategies[key] = path
        vec_path = tmp_path / f"embeddings_{key.lower()}.npz"
        # reversed file order: the ranking must not depend on it
        ids = [r["chunk_id"] for r in rows][::-1]
        np.savez(vec_path, ids=np.array(ids), vectors=np.eye(5, dtype=np.float32)[::-1])
        vectors[key] = vec_path
    query = tmp_path / "query_embeddings.npz"
    np.savez(
        query,
        ids=np.array(QIDS),
        vectors=np.array([QUERY_WEIGHTS[q] for q in QIDS], dtype=np.float32),
    )
    return strategies, vectors, query


def test_rankings_order_by_cosine(files):
    strategies, vectors, query = files
    ranked = rankings(strategies, vectors, query, QIDS, depth=5)
    assert set(ranked) == {(q, s) for q in QIDS for s in ("C1", "C2")}
    assert [c["chunk_id"] for c in ranked[("Q2", "C1")]] == [
        "C1_D001_0003",
        "C1_D002_0001",
        "C1_D002_0002",
        "C1_D001_0002",
        "C1_D001_0001",
    ]
    assert len(rankings(strategies, vectors, query, QIDS, depth=2)[("Q1", "C2")]) == 2


def test_rankings_reject_vectors_of_other_chunks(files, tmp_path):
    strategies, vectors, query = files
    np.savez(tmp_path / "bad.npz", ids=np.array(["X"] * 5), vectors=np.eye(5))
    with pytest.raises(ValueError, match="do not match"):
        rankings(strategies, {**vectors, "C2": tmp_path / "bad.npz"}, query, QIDS, depth=5)


def test_rankings_reject_missing_query(files):
    strategies, vectors, query = files
    with pytest.raises(ValueError, match="Q9"):
        rankings(strategies, vectors, query, [*QIDS, "Q9"], depth=5)


def test_curve_at_k_equals_question_scores(files):
    strategies, vectors, query = files
    ranked = rankings(strategies, vectors, query, QIDS, depth=5)
    result = curves(ranked, WANTED, KS)
    for s in ("C1", "C2"):
        for k in KS:
            assert set(result[s][k]) == set(METRICS)
            for i, q in enumerate(QIDS):
                expected = question_scores(ranked[(q, s)][:k], WANTED[q], k, RELEVANCE_MIN_OVERLAP)
                for metric in ("recall", "hit", "reciprocal_rank"):
                    assert result[s][k][metric][i] == expected[metric]


def test_curves_reject_incomplete_rankings(files):
    strategies, vectors, query = files
    ranked = rankings(strategies, vectors, query, QIDS, depth=5)
    del ranked[("Q2", "C2")]
    with pytest.raises(ValueError, match="Q2/C2"):
        curves(ranked, WANTED, KS)


def test_ndcg_perfect_ranking_is_one():
    rel = [chunk("C1", "D001", 1, 0, 50), chunk("C1", "D001", 2, 50, 200)]
    other = [chunk("C1", "D002", 1, 0, 200)]
    result = curves({("Q2", "C1"): rel + other}, {"Q2": WANTED["Q2"]}, (1, 2, 3))
    assert [result["C1"][k]["ndcg"][0] for k in (1, 2, 3)] == [1.0, 1.0, 1.0]


def test_ndcg_discounts_late_relevant_chunk():
    ranked = [chunk("C1", "D002", 1, 0, 200), chunk("C1", "D001", 1, 0, 50)]
    result = curves({("Q1", "C1"): ranked}, {"Q1": WANTED["Q1"]}, (1, 2))
    # one relevant chunk within the depth: ideal DCG = 1, actual 1/log2(3)
    assert result["C1"][1]["ndcg"] == [0.0]
    assert result["C1"][2]["ndcg"][0] == pytest.approx(1 / math.log2(3))


def test_ndcg_no_relevant_is_zero():
    ranked = [chunk("C1", "D002", 1, 0, 200), chunk("C1", "D002", 2, 200, 400)]
    result = curves({("Q1", "C1"): ranked}, {"Q1": WANTED["Q1"]}, (1, 2))
    assert result["C1"][1]["ndcg"] == [0.0]
    assert result["C1"][2]["ndcg"] == [0.0]


def test_budget_skips_chunks_beyond_budget():
    big_first = [chunk("C1", "D002", 1, 0, 600), chunk("C1", "D002", 2, 600, 700)]
    wanted = {"Q3": [SECTIONS["D002#c"]]}
    assert budget_recall({("Q3", "C1"): big_first}, wanted, (500,)) == {"C1": {500: [0.0]}}
    # 400 + 500 tokens fit into 1000; both relevant sections are covered
    two = [chunk("C1", "D001", 1, 0, 400), chunk("C1", "D002", 1, 0, 500)]
    both = {"Q2": [SECTIONS["D001#a"], SECTIONS["D002#c"]]}
    assert budget_recall({("Q2", "C1"): two}, both, (1000,)) == {"C1": {1000: [1.0]}}
    # 900 tokens fit into 500 only for the first chunk
    assert budget_recall({("Q2", "C1"): two}, both, (500,)) == {"C1": {500: [0.5]}}


def test_budget_stops_at_first_chunk_that_exceeds():
    # 300 fits, 400 would exceed 500, the later 50 is not taken either
    ranked = [
        chunk("C1", "D002", 1, 0, 300),
        chunk("C1", "D001", 2, 50, 450),
        chunk("C1", "D001", 1, 0, 50),
    ]
    wanted = {"Q2": [SECTIONS["D001#a"], SECTIONS["D002#c"]]}
    assert budget_recall({("Q2", "C1"): ranked}, wanted, (500,)) == {"C1": {500: [0.5]}}


def test_truncate_cuts_first_oversized_chunk():
    big = chunk("C1", "D002", 1, 0, 300)
    taken, stopped = within_budget([big], 100, "truncate")
    assert stopped is True
    assert len(taken) == 1
    assert (taken[0]["start_token"], taken[0]["end_token"]) == (0, 100)
    assert taken[0]["chunk_id"] == big["chunk_id"]
    assert big["end_token"] == 300  # the original stays unchanged
    assert within_budget([big], 100) == ([], True)  # "whole" stays the default


def test_truncate_cuts_the_chunk_that_no_longer_fits():
    # 300 fits, 400 is cut to the remaining 200 (50-250 still meets D001#a), the 50 is not taken
    ranked = [
        chunk("C1", "D002", 1, 0, 300),
        chunk("C1", "D001", 2, 50, 450),
        chunk("C1", "D001", 1, 0, 50),
    ]
    taken, _ = within_budget(ranked, 500, "truncate")
    assert [(c["start_token"], c["end_token"]) for c in taken] == [(0, 300), (50, 250)]
    wanted = {"Q2": [SECTIONS["D001#a"], SECTIONS["D002#c"]]}
    result = budget_recall({("Q2", "C1"): ranked}, wanted, (500,), rule="truncate")
    assert result == {"C1": {500: [1.0]}}


def test_truncated_chunk_relevance_uses_remaining_span():
    # D001#b is 100-300: the first 100 tokens of the chunk miss it, 150 tokens reach it
    ranked = [chunk("C1", "D001", 1, 0, 300), chunk("C1", "D002", 1, 0, 200)]
    wanted = {"Q1": [SECTIONS["D001#b"]]}
    result = budget_recall({("Q1", "C1"): ranked}, wanted, (100, 150), rule="truncate")
    assert result == {"C1": {100: [0.0], 150: [1.0]}}


def test_budget_on_chunk_boundary_cuts_nothing():
    ranked = chunks_for("C1")  # 50 + 150 tokens end exactly at 200
    taken, stopped = within_budget(ranked, 200, "truncate")
    assert taken == ranked[:2] and stopped is True
    assert within_budget(ranked, 200, "truncate") == within_budget(ranked, 200, "whole")


def test_whole_rule_unchanged():
    two = [chunk("C1", "D001", 1, 0, 400), chunk("C1", "D002", 1, 0, 500)]
    both = {"Q2": [SECTIONS["D001#a"], SECTIONS["D002#c"]]}
    ranked = {("Q2", "C1"): two}
    assert budget_recall(ranked, both, (500, 1000), rule="whole") == budget_recall(
        ranked, both, (500, 1000)
    )


def test_budget_rule_is_checked():
    with pytest.raises(ValueError, match="rule"):
        within_budget(chunks_for("C1"), 100, "half")


def test_first_over_budget_counts():
    ranked = {
        ("Q1", "C1"): [chunk("C1", "D002", 1, 0, 600)],
        ("Q2", "C1"): [chunk("C1", "D002", 1, 0, 300)],
        ("Q1", "C2"): [chunk("C2", "D002", 1, 0, 100)],
        ("Q2", "C2"): [chunk("C2", "D002", 1, 0, 250)],
    }
    assert first_over_budget(ranked, (250, 500)) == {
        "C1": {250: 2, 500: 1},
        "C2": {250: 0, 500: 0},
    }


def test_budget_block_per_rule():
    good = [chunk("C1", "D001", 1, 0, 300), chunk("C1", "D002", 1, 0, 200)]
    qids = ["Q1", "Q4", "Q5"]
    wanted = {q: [SECTIONS["D001#a"]] for q in qids}
    ranked = {(q, s): good for q in qids for s in ("C1", "C2", "C3")}
    whole = budget_block(ranked, wanted, (100,), rule="whole")
    cut = budget_block(ranked, wanted, (100,), rule="truncate")
    assert whole["means"]["C1"][100] == 0.0 and cut["means"]["C1"][100] == 1.0
    assert set(cut["friedman"]) == {100}
    assert {"kendalls_w", "p", "n", "testable"} <= set(cut["friedman"][100])


def test_budget_rejects_ranking_exhausted_below_budget():
    ranked = [chunk("C1", "D002", 1, 0, 300)]
    with pytest.raises(ValueError, match="depth"):
        budget_recall({("Q3", "C1"): ranked}, {"Q3": [SECTIONS["D002#c"]]}, (500,), total={"C1": 2})


def test_retrieval_block_means_and_friedman():
    # three strategies, four questions: C1 always finds Q1's section at rank 1, C3 never
    good = [chunk("C1", "D001", 1, 0, 50), chunk("C1", "D002", 1, 0, 200)]
    bad = [chunk("C1", "D002", 1, 0, 200), chunk("C1", "D002", 2, 200, 400)]
    mid = [chunk("C1", "D002", 1, 0, 200), chunk("C1", "D001", 1, 0, 50)]
    qids = ["Q1", "Q4", "Q5", "Q6"]
    wanted = {q: [SECTIONS["D001#a"]] for q in qids}
    ranked = {}
    for q in qids:
        ranked[(q, "C1")] = good
        ranked[(q, "C2")] = mid
        ranked[(q, "C3")] = bad
    block = retrieval_block(ranked, wanted, ks=(1, 2), budgets=(250,))
    assert block["label"] == "explorativ"
    assert block["n_questions"] == 4
    assert block["means"]["C1"][1]["recall"] == 1.0
    assert block["means"]["C2"][1]["recall"] == 0.0
    assert block["means"]["C2"][2]["reciprocal_rank"] == 0.5
    assert block["means"]["C3"][2]["ndcg"] == 0.0
    assert block["budget"]["C2"][250] == 1.0  # 200 + 50 tokens
    assert block["budget"]["C1"][250] == 1.0
    values = curves(ranked, wanted, (1, 2))
    for k in (1, 2):
        expected = friedman({s: values[s][k]["recall"] for s in ("C1", "C2", "C3")})
        assert block["friedman"][k]["testable"] is True
        assert block["friedman"][k]["kendalls_w"] == pytest.approx(expected["kendalls_w"])
        assert block["friedman"][k]["p"] == pytest.approx(expected["p"])
    assert set(block["friedman_budget"]) == {250}


MAIN_FILES = [
    *CHUNK_FILES.values(),
    *EMBEDDING_FILES.values(),
    *CONTROL_CHUNK_FILES.values(),
    *CONTROL_EMBEDDING_FILES.values(),
    QUERY_EMBEDDINGS_FILE,
    QUESTIONS_FILE,
    GROUND_TRUTH_FILE,
    SECTIONS_FILE,
    ANALYSIS_FILE,
]


@pytest.mark.skipif(
    not all(p.exists() for p in MAIN_FILES), reason="no main run; run the pipeline up to analyse.py"
)
def test_reproduces_main_run_at_k5():
    qids, wanted = load_wanted(QUESTIONS_FILE, GROUND_TRUTH_FILE, SECTIONS_FILE)
    ranked = rankings(
        {**CHUNK_FILES, **CONTROL_CHUNK_FILES},
        {**EMBEDDING_FILES, **CONTROL_EMBEDDING_FILES},
        QUERY_EMBEDDINGS_FILE,
        qids,
        depth=TOP_K,
    )
    result = curves(ranked, wanted, (TOP_K,))
    main = json.loads(ANALYSIS_FILE.read_text(encoding="utf-8"))["retrieval"]["main"]
    for s in [*STRATEGY_IDS, *CONTROL_STRATEGIES]:
        for metric in ("recall", "reciprocal_rank", "hit"):
            assert round(float(np.mean(result[s][TOP_K][metric])), 6) == main[s][metric]


def test_truncated_copy_carries_no_text():
    """The cut copy has only its token span (relevance reads nothing else): it carries no
    ``text``, so it can never claim a text that differs from the document slice of its span
    (ADR 0019/0021). The original chunk keeps its text."""
    from explore_retrieval import within_budget

    chunk = {"chunk_id": "C3_D1_0001", "doc_id": "D1", "text": "x" * 10, "start_token": 0,
             "end_token": 300}  # fmt: skip
    taken, _ = within_budget([chunk], 50, "truncate")
    assert taken[0]["end_token"] == 50 and "text" not in taken[0]
    assert chunk["text"] == "x" * 10


# ---------------------------------------------------------------- similarity curve (4.5)


def test_similarity_curves_are_cosines_in_ranking_order(files):
    strategies, vectors, query = files
    ranked = rankings(strategies, vectors, query, QIDS, depth=5)
    out = similarity_curves(ranked, WANTED, vectors, query, ["C1"], ["Q2"], depth=3)
    curve = out["Q2"]["C1"]
    weights = np.array(QUERY_WEIGHTS["Q2"], dtype=float)
    # one-hot chunk vectors: the cosine of a chunk is its weight over the query norm
    assert curve["scores"] == pytest.approx(
        [5 / np.linalg.norm(weights), 4 / np.linalg.norm(weights), 3 / np.linalg.norm(weights)]
    )
    # ranking 3, 4, 5 (D001#b, D002, D002): only the first is relevant to Q2
    assert curve["relevant"] == [True, False, False]
    assert curve["first_relevant"] == 1


def test_similarity_curves_first_relevant_none_beyond_depth(files):
    strategies, vectors, query = files
    ranked = rankings(strategies, vectors, query, QIDS, depth=5)
    curve = similarity_curves(ranked, WANTED, vectors, query, ["C1"], ["Q3"], depth=5)["Q3"]["C1"]
    assert curve["first_relevant"] == 1
    curve = similarity_curves(ranked, WANTED, vectors, query, ["C1"], ["Q1"], depth=5)["Q1"]["C1"]
    assert curve["relevant"][:3] == [True, True, False]


def _ranked_by_flags(flags: dict[tuple[str, str], list[bool]]) -> tuple[dict, dict]:
    """Rankings with the given relevance pattern: relevant chunks in D001#a, others in D002."""
    wanted = {q: [SECTIONS["D001#a"]] for q, _ in flags}
    ranked = {
        key: [chunk(key[1], "D001" if f else "D002", i, 0, 50) for i, f in enumerate(fs, start=1)]
        for key, fs in flags.items()
    }
    return ranked, wanted


def test_lead_questions_pick_largest_lead_each_way_ties_lower_id():
    T, F = True, False
    ranked, wanted = _ranked_by_flags({
        ("Q1", "C1"): [T, F, F], ("Q1", "C3"): [F, F, T],  # C1 leads by 1 - 1/3
        ("Q2", "C1"): [T, F, F], ("Q2", "C3"): [F, F, F],  # C1 leads by 1
        ("Q3", "C1"): [T, F, F], ("Q3", "C3"): [F, F, F],  # C1 leads by 1 too: Q2 wins the tie
        ("Q4", "C1"): [F, T, F], ("Q4", "C3"): [T, F, F],  # C3 leads by 1/2
    })  # fmt: skip
    assert lead_questions(ranked, wanted, ("C1", "C3"), k=3) == {"C1": "Q2", "C3": "Q4"}


def test_lead_questions_none_without_a_lead():
    ranked, wanted = _ranked_by_flags({("Q1", "C1"): [True], ("Q1", "C3"): [True]})
    assert lead_questions(ranked, wanted, ("C1", "C3"), k=1) == {"C1": None, "C3": None}


def test_similarity_block_holds_one_example_per_leading_strategy(files):
    strategies, vectors, query = files
    ranked = rankings(strategies, vectors, query, QIDS, depth=5)
    # C1 and C2 have the same chunks and vectors: neither leads, the block has no example
    block = similarity_block(ranked, WANTED, vectors, query, ("C1", "C2"), depth=3, k=2)
    assert block["pair"] == ["C1", "C2"] and block["depth"] == 3 and block["k"] == 2
    assert block["examples"] == []


def test_similarity_block_reads_no_file_without_examples(tmp_path):
    missing = tmp_path / "absent.npz"
    block = similarity_block({}, {}, {"C1": missing, "C3": missing}, missing, ("C1", "C3"), 40, 5)
    assert block["examples"] == []


# ---------------------------------------------------------------- fixed similarity threshold


def test_auc_counts_ties_as_half():
    assert auc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert auc([0.1], [0.9]) == 0.0
    assert auc([0.5], [0.5, 0.1]) == pytest.approx(0.75)  # one tie (1/2) and one win


def test_auc_needs_both_classes():
    assert auc([], [0.1]) is None
    assert auc([0.2], []) is None


def test_threshold_block_on_hand_made_rankings(files):
    strategies, vectors, query = files
    ranked = rankings(strategies, vectors, query, QIDS, depth=5)
    out = threshold_block(ranked, WANTED, vectors, query, ["C1"], k=2, many=1)["strategies"]["C1"]
    norms = {q: np.linalg.norm(QUERY_WEIGHTS[q]) for q in QIDS}
    # rank-2 cosines: Q1 4/n, Q2 4/n, Q3 4/n (weights hold 5 and 4 in every query)
    at_k = sorted(4 / norms[q] for q in QIDS)
    assert out["at_k"]["min"] == pytest.approx(at_k[0])
    assert out["at_k"]["median"] == pytest.approx(at_k[1])
    assert out["threshold"] == pytest.approx(at_k[1])
    # within a question the relevant chunks lead in Q1 and Q3 (AUC 1) but not in Q2
    assert out["auc"]["n"] == 3
    assert out["auc"]["per_question"]["Q1"] == 1.0
    assert out["auc"]["per_question"]["Q3"] == 1.0
    assert out["auc"]["pooled"] is not None and 0 <= out["auc"]["pooled"] <= 1
    counts = out["chunks_at_threshold"]
    assert counts["min"] >= 0 and counts["max"] <= 5
    assert counts["zero"] == sum(1 for q in QIDS if counts["per_question"][q] == 0)
    assert counts["many"] == sum(1 for q in QIDS if counts["per_question"][q] > 1)
