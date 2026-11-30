"""Exploratory retrieval curves over k and fixed token budgets (explorativ, ADR 0052).

No API: the chunk and query vectors of the main run are ranked again by exact cosine search
(``vector_index.exact_top_k``, the reference of ``retrieve.py``), and every metric at a given k
is the one of ``evaluate_retrieval.question_scores``, so k = ``TOP_K`` reproduces
``output/analysis.json`` ``retrieval.main``. Rankings are keyed by (question_id, strategy) like
``evaluate_retrieval.ranked_results``; per-question lists are in sorted question order.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

import tokens
from config import (
    EXPLORE_BUDGET_RULES,
    EXPLORE_KS,
    EXPLORE_TOKEN_BUDGETS,
    JSON_DECIMALS,
    RELEVANCE_MIN_OVERLAP,
    STRATEGY_IDS,
)
from embed import load_jsonl
from evaluate_retrieval import question_scores
from relevance import is_relevant
from retrieve import (
    GROUND_TRUTH_HEADER,
    QUESTIONS_HEADER,
    QUESTIONS_REQUIRED,
    read_rows,
    relevant_sections,
)
from stats import friedman
from vector_index import exact_top_k

METRICS = ("recall", "hit", "reciprocal_rank", "ndcg")
LABEL = "explorativ"

Rankings = dict[tuple[str, str], list[dict]]


def load_wanted(
    questions_file: Path, ground_truth_file: Path, sections_file: Path
) -> tuple[list[str], dict[str, list[dict]]]:
    """Sorted question IDs and the annotated sections per question (rules of ``retrieve.py``)."""
    questions = read_rows(questions_file, "questions", QUESTIONS_HEADER, QUESTIONS_REQUIRED)
    truth = read_rows(ground_truth_file, "ground truth", GROUND_TRUTH_HEADER, GROUND_TRUTH_HEADER)
    wanted = relevant_sections(questions, truth, load_jsonl(sections_file, "run src/preprocess.py"))
    return sorted(wanted), wanted


def _model(data) -> str | None:
    """The embedding model a vector file names (array ``model``), None if it names none."""
    return str(data["model"]) if "model" in data.files else None


def rankings(
    strategies: dict[str, Path],
    vector_files: dict[str, Path],
    query_file: Path,
    qids: list[str],
    depth: int,
    model_check: bool = True,
) -> Rankings:
    """The first ``depth`` chunks per (question, strategy) by exact cosine similarity.

    ``strategies`` maps a strategy key to its chunk file, ``vector_files`` to its ``.npz``
    (arrays ``ids``, ``vectors``); the vector IDs must be exactly the chunk IDs. With
    ``model_check`` the query and chunk vectors must name the same embedding model (array
    ``model``; a file without it names none): vectors of two models are refused (ADR 0053).
    """
    with np.load(query_file) as data:
        queries = {str(i): v for i, v in zip(data["ids"], data["vectors"], strict=True)}
        query_model = _model(data)
    missing = [q for q in qids if q not in queries]
    if missing:
        raise ValueError(f"{query_file}: no query vector for {missing}; run src/retrieve.py")
    result: Rankings = {}
    for key, chunk_file in strategies.items():
        chunks = {c["chunk_id"]: c for c in load_jsonl(chunk_file, "run src/chunking.py")}
        with np.load(vector_files[key]) as data:
            ids = [str(i) for i in data["ids"]]
            vectors = data["vectors"]
            chunk_model = _model(data)
        if model_check and chunk_model != query_model:
            raise ValueError(
                f"different embedding models: {query_file} holds query vectors of {query_model}, "
                f"{vector_files[key]} chunk vectors of {chunk_model}; refused (ADR 0053)"
            )
        if sorted(ids) != sorted(chunks):
            raise ValueError(f"{vector_files[key]}: vector IDs do not match {chunk_file}")
        for qid in qids:
            hits = exact_top_k(ids, vectors, queries[qid], depth)
            result[(qid, key)] = [chunks[cid] for cid, _ in hits]
    return result


def _grid(ranked: Rankings) -> tuple[list[str], list[str]]:
    """Sorted question IDs and strategies; raise unless every pair has a ranking."""
    qids = sorted({q for q, _ in ranked})
    keys = sorted({s for _, s in ranked})
    missing = [f"{q}/{s}" for q in qids for s in keys if (q, s) not in ranked]
    if missing:
        raise ValueError(f"rankings missing for {missing}")
    return qids, keys


def ndcg(flags: list[bool], k: int, n_relevant: int) -> float:
    """Binary-gain nDCG@k; the ideal ranking puts ``n_relevant`` relevant chunks first."""
    dcg = sum(1 / math.log2(rank + 1) for rank, f in enumerate(flags[:k], start=1) if f)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(n_relevant, k) + 1))
    return dcg / ideal if ideal else 0.0


def curves(
    ranked: Rankings, wanted: dict[str, list[dict]], ks: tuple[int, ...]
) -> dict[str, dict[int, dict[str, list[float]]]]:
    """Strategy -> k -> metric (``METRICS``) -> per-question values in sorted question order.

    Recall, hit and reciprocal rank come from ``question_scores``; the ideal of nDCG counts the
    relevant chunks within the whole ranking depth.
    """
    qids, keys = _grid(ranked)
    result: dict[str, dict[int, dict[str, list[float]]]] = {
        s: {k: {m: [] for m in METRICS} for k in ks} for s in keys
    }
    for s in keys:
        for qid in qids:
            chunks = ranked[(qid, s)]
            flags = [is_relevant(c, wanted[qid], RELEVANCE_MIN_OVERLAP) for c in chunks]
            for k in ks:
                scores = question_scores(chunks, wanted[qid], k, RELEVANCE_MIN_OVERLAP)
                values = result[s][k]
                values["recall"].append(scores["recall"])
                values["hit"].append(scores["hit"])
                values["reciprocal_rank"].append(scores["reciprocal_rank"])
                values["ndcg"].append(ndcg(flags, k, sum(flags)))
    return result


def within_budget(chunks: list[dict], budget: int, rule: str = "whole") -> tuple[list[dict], bool]:
    """Chunks in rank order while the summed length stays <= budget; stop at the first that
    would exceed it. The flag tells whether such a chunk was reached (False: list exhausted).

    ``rule`` (``config.EXPLORE_BUDGET_RULES``): ``"whole"`` drops that chunk; ``"truncate"``
    appends a copy of it cut to the remaining budget (``end_token = start_token + remaining``,
    only if something remains), so a first chunk longer than the budget is cut, never dropped.
    The copy carries no ``text``: relevance reads only the token span, and a re-tokenised prefix
    could differ from the document slice of the span (ADR 0019/0021); the original stays.
    """
    if rule not in EXPLORE_BUDGET_RULES:
        raise ValueError(f"unknown budget rule {rule!r}; expected one of {EXPLORE_BUDGET_RULES}")
    taken, used = [], 0
    for c in chunks:
        n = c["end_token"] - c["start_token"]
        if used + n > budget:
            remaining = budget - used
            if rule == "truncate" and remaining > 0:
                cut = {k: v for k, v in c.items() if k != "text"}
                taken.append(cut | {"end_token": c["start_token"] + remaining})
            return taken, True
        taken.append(c)
        used += n
    return taken, False


def budget_recall(
    ranked: Rankings,
    wanted: dict[str, list[dict]],
    budgets: tuple[int, ...],
    total: dict[str, int] | None = None,
    rule: str = "whole",
) -> dict[str, dict[int, list[float]]]:
    """Strategy -> budget -> per-question recall of the chunks within the token budget
    (``within_budget`` with ``rule``).

    ``total`` (chunks per strategy) guards the ranking depth: a ranking shorter than its
    strategy's chunk count that ends before the budget is exceeded is too shallow and raises.
    """
    qids, keys = _grid(ranked)
    result: dict[str, dict[int, list[float]]] = {s: {b: [] for b in budgets} for s in keys}
    for s in keys:
        for qid in qids:
            chunks = ranked[(qid, s)]
            for b in budgets:
                top, stopped = within_budget(chunks, b, rule)
                if not stopped and total is not None and len(chunks) < total[s]:
                    raise ValueError(
                        f"{qid}/{s}: ranking depth {len(chunks)} ends below budget {b}"
                    )
                scores = question_scores(top, wanted[qid], max(len(top), 1), RELEVANCE_MIN_OVERLAP)
                result[s][b].append(scores["recall"])
    return result


def first_over_budget(ranked: Rankings, budgets: tuple[int, ...]) -> dict[str, dict[int, int]]:
    """Strategy -> budget -> number of questions whose rank-1 chunk is longer than the budget
    (under ``"whole"`` their context is empty)."""
    qids, keys = _grid(ranked)
    lengths = {
        s: [ranked[(q, s)][0]["end_token"] - ranked[(q, s)][0]["start_token"] for q in qids]
        for s in keys
    }
    return {s: {b: sum(n > b for n in lengths[s]) for b in budgets} for s in keys}


def _mean(values: list[float]) -> float:
    return round(float(np.mean(values)), JSON_DECIMALS)


def _test(values: dict[str, list[float]]) -> dict:
    res = friedman({s: values[s] for s in STRATEGY_IDS})
    return {
        "kendalls_w": res["kendalls_w"],
        "p": res.get("p"),
        "n": res["n"],
        "testable": res["testable"],
    }


def budget_block(
    ranked: Rankings,
    wanted: dict[str, list[dict]],
    budgets: tuple[int, ...],
    total: dict[str, int] | None = None,
    rule: str = "whole",
) -> dict:
    """Means per strategy/budget and Friedman over C1-C3 per budget under one budget rule."""
    values = budget_recall(ranked, wanted, budgets, total, rule)
    return {
        "means": {s: {b: _mean(v) for b, v in per_b.items()} for s, per_b in values.items()},
        "friedman": {b: _test({s: values[s][b] for s in values}) for b in budgets},
    }


def retrieval_block(
    ranked: Rankings,
    wanted: dict[str, list[dict]],
    ks: tuple[int, ...] = EXPLORE_KS,
    budgets: tuple[int, ...] = EXPLORE_TOKEN_BUDGETS,
    total: dict[str, int] | None = None,
) -> dict:
    """Means per strategy/k/metric and per strategy/budget, Friedman over C1-C3 on recall.

    ``friedman`` is keyed by k, ``friedman_budget`` by budget; Kendall's W and p unrounded
    (``None`` when untestable). ``per_question`` keeps the raw lists for later tests.
    """
    qids, _ = _grid(ranked)
    values = curves(ranked, wanted, ks)
    budget = budget_recall(ranked, wanted, budgets, total)
    return {
        "label": LABEL,
        "n_questions": len(qids),
        "question_ids": qids,
        "ks": list(ks),
        "budgets": list(budgets),
        "means": {
            s: {k: {m: _mean(v) for m, v in by_k.items()} for k, by_k in per_k.items()}
            for s, per_k in values.items()
        },
        "budget": {s: {b: _mean(v) for b, v in per_b.items()} for s, per_b in budget.items()},
        "friedman": {k: _test({s: values[s][k]["recall"] for s in values}) for k in ks},
        "friedman_budget": {b: _test({s: budget[s][b] for s in budget}) for b in budgets},
        "per_question": {"curves": values, "budget": budget},
    }
