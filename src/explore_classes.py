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
    EXPLORE_TOST_LEVEL,
    STRATEGY_IDS,
)
from explore_report import pair_key
from stats import holm, mean_diff_ci

COMPARISON_KEYS = [pair_key(a, b) for a, b in EXPLORE_CLASS_COMPARISONS]

# relative slack when a permuted H equals the observed one up to float rounding (the permuted H
# comes from rank sums, the observed one from scipy): such ties count as "at least as large"
_H_TIE_TOLERANCE = 1e-9
# a mean difference (or a mean gap between strategies) within this of 0 is 0: totals are
# multiples of 0.2, so 1.6 - 1.4 and 1.2 - 1.4 cancel only up to float rounding
_ZERO = 1e-9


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
    x = np.array([values[q] for q in qids], dtype=float)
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
    hits = sum(h_of(rng.permutation(codes)) >= floor for _ in range(permutations))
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
