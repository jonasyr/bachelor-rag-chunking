"""H3 by question type and construction class (explorativ, ADR 0052, addendum 30.11.2026).

No API: everything comes from the stored stress-test cells (`explore.load_stress`), the
main-run ranking and ground truth and the mixed set. The groups were analysed after seeing the
data; only the direction stood in advance (H3). So there is no p-value per group (ADR 0044):
the only test is one global permutation test per grouping and comparison (four p-values,
uncorrected and Holm over the four); everything else is a difference, an interval or a count.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import kruskal, rankdata

from config import (
    ANALYSIS_BOOTSTRAP_REPS,
    ANALYSIS_SEED,
    EXPLORE_CLASS_COMPARISONS,
    EXPLORE_CLASS_DIMENSIONS,
    EXPLORE_CLASS_PERMUTATIONS,
    EXPLORE_CLASS_RECALL_KS,
    EXPLORE_CLASS_SEED,
    EXPLORE_CLASS_TOKEN_KS,
    EXPLORE_TOST_LEVEL,
    RUBRIC_CRITERIA,
    STRATEGY_IDS,
)
from explore_report import pair_key
from explore_retrieval import Rankings, curves
from stats import holm, mean_diff_ci

COMPARISON_KEYS = [pair_key(a, b) for a, b in EXPLORE_CLASS_COMPARISONS]
LABEL = "explorativ"
P_VALUES = "unkorrigiert; Holm über die vier globalen Tests"
MISSING_NOTE = "fehlt, in der Klassenanalyse leer"
JUDGE_NOTE = (
    "Richter-Abgleich: keine vom Autor und vom Sprachmodell bewerteten Fragen, der Satz zum "
    "Richtereffekt entfällt"
)

# relative slack when a permuted H equals the observed one up to float rounding (the permuted H
# comes from rank sums, the observed one from scipy): such ties count as "at least as large"
_H_TIE_TOLERANCE = 1e-9
# a mean difference (or a mean gap between strategies) within this of 0 is 0: totals are
# multiples of 0.2, so 1.6 - 1.4 and 1.2 - 1.4 cancel only up to float rounding
_ZERO = 1e-9
_DIGITS = 9  # decimals the per-question differences are rounded to before ranking (same idea)


# ---------------------------------------------------------------- global interaction test


def _untestable(n: int, groups: int) -> dict:
    return {"h": None, "epsilon_sq": None, "p": None, "n": n, "groups": groups, "testable": False}


def interaction_test(
    values: dict[str, float], labels: dict[str, str], permutations: int, seed: int
) -> dict:
    """Does the group explain the per-question difference? Kruskal-Wallis H over the groups,
    effect size epsilon^2 = H / (n - 1), p from permuting the labels over the questions (sorted
    by id): p = (1 + #{H_perm >= H_obs}) / (1 + permutations).

    Untestable (``testable: False``, no H, no p) with fewer than two groups or identical values.
    """
    qids = sorted(q for q in values if q in labels)
    # rounded so that differences equal up to float rounding tie in the ranks
    x = np.round(np.array([values[q] for q in qids], dtype=float), _DIGITS)
    names = sorted({labels[q] for q in qids})
    codes = np.array([names.index(labels[q]) for q in qids])
    n, k = len(qids), len(names)
    if k < 2 or n == 0 or np.all(x == x[0]):
        return _untestable(n, k)
    h_obs = float(kruskal(*(x[codes == g] for g in range(k))).statistic)
    if not np.isfinite(h_obs):
        return _untestable(n, k)
    # H from the rank sums: under permutation the ranks, group sizes and tie correction stay
    ranks = rankdata(x)
    sizes = np.bincount(codes, minlength=k)
    _, ties = np.unique(x, return_counts=True)
    correction = 1 - float(np.sum(ties**3 - ties)) / (n**3 - n)

    def h_of(perm: np.ndarray) -> float:
        sums = np.bincount(perm, weights=ranks, minlength=k)
        return (12 / (n * (n + 1)) * float(np.sum(sums**2 / sizes)) - 3 * (n + 1)) / correction

    rng = np.random.default_rng(seed)
    floor = h_obs - _H_TIE_TOLERANCE * max(1.0, abs(h_obs))
    hits = sum(bool(h_of(rng.permutation(codes)) >= floor) for _ in range(permutations))
    return {
        "h": h_obs,
        "epsilon_sq": h_obs / (n - 1),
        "p": (1 + hits) / (1 + permutations),
        "n": n,
        "groups": k,
        "testable": True,
    }


def holm_four(results: dict[str, dict]) -> dict[str, dict]:
    """Each result plus ``p_holm``: Holm over the testable results' p (``None`` otherwise)."""
    adjusted = holm({key: r["p"] for key, r in results.items() if r["testable"]})
    return {key: r | {"p_holm": adjusted.get(key)} for key, r in results.items()}


# ---------------------------------------------------------------- differences per group and cell


def totals(cell: dict) -> dict[str, dict[str, float]]:
    """strategy -> question -> total_score of one cell (strategy -> question -> criterion)."""
    return {s: {q: row["total_score"] for q, row in rows.items()} for s, rows in cell.items()}


def levels(groups: dict[str, dict[str, str]], dimension: str) -> dict[str, list[str]]:
    """Level -> its sorted question IDs, levels sorted alphabetically (as ``breakdown.tex``)."""
    labels = groups[dimension]
    return {lv: sorted(q for q in labels if labels[q] == lv) for lv in sorted(set(labels.values()))}


def _paired(scores: dict[str, dict]) -> set[str]:
    """The questions with a value of every strategy C1-C3 (the stress block pairs on these)."""
    return set.intersection(*(set(scores.get(s, {})) for s in STRATEGY_IDS))


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _cell_diff(
    scores: dict[str, dict[str, float]], qids: list[str], a: str, b: str
) -> float | None:
    """Mean of a - b over those of ``qids`` paired in the cell; None if none is."""
    paired = _paired(scores)
    return _mean([scores[a][q] - scores[b][q] for q in qids if q in paired])


def group_differences(
    answers: dict[str, dict | None], groups: dict[str, dict[str, str]], cells: list[str]
) -> dict:
    """dimension -> level -> ``n`` and per comparison (``COMPARISON_KEYS``) the mean total
    difference a - b per cell (``None`` for a missing cell, never estimated) and how many of the
    available cells have C3 ahead (> 0) or behind (< 0), up to float rounding."""
    cell_totals = {c: None if answers.get(c) is None else totals(answers[c]) for c in cells}
    out: dict = {}
    for dimension in groups:
        out[dimension] = {}
        for level, qids in levels(groups, dimension).items():
            comparisons = {}
            for a, b in EXPLORE_CLASS_COMPARISONS:
                values = {
                    c: None if t is None else _cell_diff(t, qids, a, b)
                    for c, t in cell_totals.items()
                }
                present = [v for v in values.values() if v is not None]
                comparisons[pair_key(a, b)] = {
                    "cells": values,
                    "ahead": sum(v > _ZERO for v in present),
                    "behind": sum(v < -_ZERO for v in present),
                    "available": len(present),
                }
            out[dimension][level] = {"n": len(qids), "comparisons": comparisons}
    return out


def level_ci(
    scores: dict[str, dict[str, float]],
    groups: dict[str, dict[str, str]],
    dimension: str,
    level: str,
    a: str,
    b: str,
) -> dict:
    """Mean difference a - b over the level's questions (sorted, those with both values) with
    the bootstrap CI of the exploratory analysis (``EXPLORE_TOST_LEVEL``, ``ANALYSIS_SEED``)."""
    qids = [q for q in levels(groups, dimension)[level] if q in scores[a] and q in scores[b]]
    return mean_diff_ci(
        [scores[a][q] for q in qids],
        [scores[b][q] for q in qids],
        ANALYSIS_BOOTSTRAP_REPS,
        EXPLORE_TOST_LEVEL,
        ANALYSIS_SEED,
    )


# ---------------------------------------------------------------- mechanism

CRITERIA = [*RUBRIC_CRITERIA, "total_score"]


def retrieval_by_group(
    ranked: Rankings,
    wanted: dict[str, list[dict]],
    groups: dict[str, dict[str, str]],
    recall_ks: tuple[int, ...],
    token_ks: tuple[int, ...],
) -> dict:
    """dimension -> level -> strategy (C1-C3) -> ``recall@k`` (``explore_retrieval.curves``, the
    relevance rule of the main run) and ``tokens@k`` (sum of ``end_token - start_token`` of the
    first k chunks, token space of ``src/tokens.py``), each the mean over the level's questions."""
    by_k = curves(ranked, wanted, recall_ks)
    qids = sorted({q for q, _ in ranked})  # the order of the curves' per-question lists
    position = {q: i for i, q in enumerate(qids)}

    def tokens(qid: str, s: str, k: int) -> int:
        return sum(c["end_token"] - c["start_token"] for c in ranked[(qid, s)][:k])

    out: dict = {}
    for dimension in groups:
        out[dimension] = {}
        for level, members in levels(groups, dimension).items():
            present = [q for q in members if q in position]
            out[dimension][level] = {
                s: {
                    f"recall@{k}": _mean([by_k[s][k]["recall"][position[q]] for q in present])
                    for k in recall_ks
                }
                | {f"tokens@{k}": _mean([tokens(q, s, k) for q in present]) for k in token_ks}
                for s in STRATEGY_IDS
            }
    return out


def criteria_by_group(
    answers: dict[str, dict | None], groups: dict[str, dict[str, str]], cells: list[str]
) -> dict:
    """dimension -> level -> strategy -> criterion (``RUBRIC_CRITERIA`` and ``total_score``):
    per cell the mean over the level's paired questions, then the mean over the cells that have
    any (their number in ``cells_used``, beside the strategies; values ``None`` without one)."""
    out: dict = {}
    for dimension in groups:
        out[dimension] = {}
        for level, members in levels(groups, dimension).items():
            per_cell = []
            for c in cells:
                cell = answers.get(c)
                paired = set() if cell is None else _paired(cell)
                present = [q for q in members if q in paired]
                if present:
                    per_cell.append(
                        {
                            s: {k: _mean([cell[s][q][k] for q in present]) for k in CRITERIA}
                            for s in STRATEGY_IDS
                        }
                    )
            out[dimension][level] = {
                s: {k: _mean([m[s][k] for m in per_cell]) for k in CRITERIA} for s in STRATEGY_IDS
            } | {"cells_used": len(per_cell)}
    return out


# ---------------------------------------------------------------- adaptive strategy (router)


def _pick(scores: dict[str, dict[str, float]], qids: list[str]) -> str:
    """The strategy with the highest mean total over ``qids``; ties (up to float rounding) and
    an empty set go to the first in ``STRATEGY_IDS`` order."""
    best, best_mean = next(iter(STRATEGY_IDS)), None
    for s in STRATEGY_IDS:
        m = _mean([scores[s][q] for q in qids])
        if m is not None and (best_mean is None or m > best_mean + _ZERO):
            best, best_mean = s, m
    return best


def route(scores: dict[str, dict[str, float]], labels: dict[str, str]) -> dict | None:
    """Adaptive strategy on one cell's totals (strategy -> question -> total).

    Router, leave-one-question-out: question q gets the strategy that was best on the *other*
    questions with q's label (on all other questions if q is alone in its label), so no question
    decides its own choice; its value is that strategy's total on q. Best single strategy: the
    highest mean over all questions; oracle: per question the best of C1-C3 (a bound only). Both
    differences to the best single strategy with the bootstrap CI, paired over sorted questions.
    ``None`` without a question of every strategy.
    """
    qids = sorted(q for q in _paired(scores) if q in labels)
    if not qids:
        return None
    best = _pick(scores, qids)
    router, choices = [], dict.fromkeys(STRATEGY_IDS, 0)
    for q in qids:
        others = [p for p in qids if p != q and labels[p] == labels[q]]
        chosen = _pick(scores, others or [p for p in qids if p != q])
        choices[chosen] += 1
        router.append(scores[chosen][q])
    oracle = [max(scores[s][q] for s in STRATEGY_IDS) for q in qids]
    best_values = [scores[best][q] for q in qids]

    def ci(values: list[float]) -> dict:
        return mean_diff_ci(
            values, best_values, ANALYSIS_BOOTSTRAP_REPS, EXPLORE_TOST_LEVEL, ANALYSIS_SEED
        )

    return {
        "best_single": best,
        "means": {s: _mean([scores[s][q] for q in qids]) for s in STRATEGY_IDS},
        "router": _mean(router),
        "oracle": _mean(oracle),
        "choices": choices,
        "router_minus_best": ci(router),
        "oracle_minus_best": ci(oracle),
        "n": len(qids),
    }


# ---------------------------------------------------------------- judge effect


def judge_effect(
    human: dict[str, dict[str, float]] | None,
    llm: dict[str, dict[str, float]] | None,
    comparisons,
) -> dict | None:
    """Per comparison a - b: how much more favourably the LLM judge rates a against b than the
    author, on the questions both rated (mean of LLM (a - b) minus author (a - b), paired over
    those questions, bootstrap CI as everywhere in this analysis, with ``n``). ``None`` without
    a human or an LLM set, or when no question was rated by both."""
    if human is None or llm is None:
        return None
    out = {}
    for a, b in comparisons:
        qids = sorted(set(human[a]) & set(human[b]) & set(llm[a]) & set(llm[b]))
        if not qids:
            return None
        out[pair_key(a, b)] = mean_diff_ci(
            [llm[a][q] - llm[b][q] for q in qids],
            [human[a][q] - human[b][q] for q in qids],
            ANALYSIS_BOOTSTRAP_REPS,
            EXPLORE_TOST_LEVEL,
            ANALYSIS_SEED,
        )
    return out


# ---------------------------------------------------------------- the classes block


def _question_diffs(
    answers: dict[str, dict | None], cells: list[str], a: str, b: str
) -> dict[str, float]:
    """Question -> mean of its total difference a - b over the available cells that pair it:
    one number per question, so the cells do not count as independent observations."""
    per_q: dict[str, list[float]] = {}
    for c in cells:
        cell = answers.get(c)
        if cell is None:
            continue
        t = totals(cell)
        for q in sorted(_paired(t)):
            per_q.setdefault(q, []).append(t[a][q] - t[b][q])
    return {q: _mean(v) for q, v in sorted(per_q.items())}


def _cis(scores: dict | None, groups: dict[str, dict[str, str]]) -> dict:
    """dimension -> level -> comparison -> `level_ci` (``None`` throughout without scores)."""
    return {
        d: {
            lv: {
                pair_key(a, b): None if scores is None else level_ci(scores, groups, d, lv, a, b)
                for a, b in EXPLORE_CLASS_COMPARISONS
            }
            for lv in levels(groups, d)
        }
        for d in groups
    }


def build_classes(inputs: dict) -> dict:
    """The ``classes`` block of ``explore.json`` (`explore.load_classes`): per question type and
    construction class the C3 differences per stress cell, their CI in the main cell and in the
    mixed set (reference), the four global interaction tests (Holm over the four), retrieval,
    context and criteria levels, the router per cell by type and by class, and the judge effect
    on the author's questions (`judge_effect`). A missing cell stays empty (``None``) and is
    noted, never estimated."""
    cells = list(inputs["cells"])
    answers = inputs["answers"]
    groups = {d: inputs["groups"][d] for d in EXPLORE_CLASS_DIMENSIONS}
    notes = list(inputs["notes"])
    notes += [f"{c}: {MISSING_NOTE}" for c in cells if answers.get(c) is None]
    judge = judge_effect(inputs["human"], inputs["llm"], EXPLORE_CLASS_COMPARISONS)
    if judge is None:
        notes.append(JUDGE_NOTE)
    cell_totals = {c: None if answers.get(c) is None else totals(answers[c]) for c in cells}
    interaction = {
        f"{d}/{pair_key(a, b)}": interaction_test(
            _question_diffs(answers, cells, a, b),
            groups[d],
            EXPLORE_CLASS_PERMUTATIONS,
            EXPLORE_CLASS_SEED,
        )
        for d in groups
        for a, b in EXPLORE_CLASS_COMPARISONS
    }

    def routers(dimension: str) -> dict:
        labels = groups[dimension]
        by_cell = {c: None if t is None else route(t, labels) for c, t in cell_totals.items()}
        return by_cell | {"mixed": route(inputs["mixed"], labels)}

    return {
        "label": LABEL,
        "p_values": P_VALUES,
        "ci_level": EXPLORE_TOST_LEVEL,
        "cells": cells,
        "generators": inputs["generators"],
        "groups": {d: {lv: len(q) for lv, q in levels(groups, d).items()} for d in groups},
        "differences": group_differences(answers, groups, cells),
        "main_ci": _cis(cell_totals.get(inputs["main_cell"]), groups),
        "mixed_ci": _cis(inputs["mixed"], groups),
        "interaction": holm_four(interaction),
        "retrieval": retrieval_by_group(
            inputs["ranked"],
            inputs["wanted"],
            groups,
            EXPLORE_CLASS_RECALL_KS,
            EXPLORE_CLASS_TOKEN_KS,
        ),  # fmt: skip
        "criteria": criteria_by_group(answers, groups, cells),
        "router": routers("type"),
        "router_by_class": routers("difficulty"),
        "judge_effect": judge,
        "sources": inputs["sources"],
        "notes": notes,
    }
