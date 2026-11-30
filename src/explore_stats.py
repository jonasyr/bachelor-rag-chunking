"""Exploratory statistics of the main run (ADR 0052): equivalence, sensitivity, per-question views.

Everything here is exploratory and outside the pre-registered tests of D44. Pure functions:
``tost`` checks whether the bootstrap CI of the paired mean difference lies inside an equivalence
margin (``smallest_margin``: the smallest margin the CI still allows), ``min_detectable_diff``
gives the smallest paired difference the sample could detect, ``win_loss`` counts per-question
wins, and ``spread`` lists the questions where the strategies differ most.
``paired`` aligns two per-question mappings on their common questions.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.stats import norm

from config import ANALYSIS_BOOTSTRAP_REPS, ANALYSIS_DIFF_DECIMALS, ANALYSIS_SEED, JSON_DECIMALS
from stats import mean_diff_ci


def paired(a: dict[str, float], b: dict[str, float]) -> tuple[list[float], list[float]]:
    """Values of the questions present in both mappings, sorted by question ID.

    A question missing in either mapping is dropped, so the length of the result is the paired n.
    """
    common = sorted(set(a) & set(b))
    return [float(a[q]) for q in common], [float(b[q]) for q in common]


def tost(
    a: list[float],
    b: list[float],
    margins: tuple[float, ...],
    level: float,
    reps: int = ANALYSIS_BOOTSTRAP_REPS,
    seed: int = ANALYSIS_SEED,
) -> dict:
    """Equivalence test of the paired differences a - b via the percentile bootstrap CI.

    Two one-sided tests at alpha correspond to a ``1 - 2 alpha`` CI (level 0.90 for alpha 0.05);
    the pair counts as equivalent for a margin m iff the CI lies strictly inside (-m, m). The
    bounds are compared rounded to ``JSON_DECIMALS``, so float noise never decides a tie: totals
    are multiples of 0.2 and a bound can lie exactly on a margin, which is not equivalent. The
    bootstrap is the one of the main analysis (``stats.mean_diff_ci``, same reps and seed).
    """
    ci = mean_diff_ci(a, b, reps, level, seed)
    low, high = ci["low"], ci["high"]
    smallest = smallest_margin(ci)
    equivalent = {m: bool(smallest is not None and smallest < m) for m in margins}
    return {
        "mean_diff": ci["mean_diff"],
        "low": low,
        "high": high,
        "n": ci["n"],
        "equivalent": equivalent,
        "smallest_margin": smallest,
    }


def smallest_margin(ci: dict) -> float | None:
    """The smallest equivalence margin the CI supports: ``max(|low|, |high|)`` of the bounds
    rounded to ``JSON_DECIMALS``; the pair is equivalent (``tost``) for every margin strictly
    above it. ``None`` when the CI is undefined."""
    if ci["low"] is None or ci["high"] is None:
        return None
    return max(abs(round(ci["low"], JSON_DECIMALS)), abs(round(ci["high"], JSON_DECIMALS)))


def margin_from(smallest: float | None, decimals: int) -> float | None:
    """The smallest margin on the grid of ``decimals`` places strictly above ``smallest``: the
    pair is equivalent at a margin m of that grid exactly when this value is <= m."""
    if smallest is None:
        return None
    step = 10**-decimals
    return (math.floor(round(smallest / step, JSON_DECIMALS)) + 1) * step


def min_detectable_diff(diffs: list[float], power: float, alpha: float, tests: int = 1) -> float:
    """Smallest true mean of the paired differences detectable with ``power`` (two-sided).

    Normal approximation of the paired t test, Bonferroni over ``tests`` comparisons:
    ``(z_{1 - alpha / (2 tests)} + z_power) * sd(diffs) / sqrt(n)``, sd with ddof = 1.
    """
    n = len(diffs)
    if n < 2:
        raise ValueError(f"need at least two differences, got {n}")
    sd = float(np.std(np.asarray(diffs, dtype=float), ddof=1))
    z = float(norm.ppf(1 - alpha / (2 * tests)) + norm.ppf(power))
    return z * sd / math.sqrt(n)


def win_loss(a: list[float], b: list[float]) -> dict:
    """Per-question count of a > b (wins), a < b (losses) and a == b (ties), paired by position."""
    if len(a) != len(b):
        raise ValueError(f"lists differ in length: {len(a)} vs {len(b)}")
    wins = sum(x > y for x, y in zip(a, b, strict=True))
    losses = sum(x < y for x, y in zip(a, b, strict=True))
    return {"wins": wins, "losses": losses, "ties": len(a) - wins - losses}


def spread(
    scores: dict[str, dict[str, float]], recall: dict[str, dict[str, float]], n: int
) -> list[dict]:
    """Top-n questions by the range (max - min) of total_score across the strategies.

    ``scores`` and ``recall`` map strategy -> question ID -> value. Only questions scored in every
    strategy count; the range is rounded to ``config.ANALYSIS_DIFF_DECIMALS`` places so float
    noise cannot reorder equal ranges, and ties are broken by question ID. Each row holds
    ``question_id``, ``range``, ``scores`` and ``recall`` per strategy (``None`` where recall is
    missing).
    """
    strategies = sorted(scores)
    if not strategies:
        return []
    common = set.intersection(*(set(scores[s]) for s in strategies))
    rows = []
    for qid in common:
        values = {s: float(scores[s][qid]) for s in strategies}
        rows.append(
            {
                "question_id": qid,
                "range": round(max(values.values()) - min(values.values()), ANALYSIS_DIFF_DECIMALS),
                "scores": values,
                "recall": {
                    s: (float(recall[s][qid]) if qid in recall.get(s, {}) else None)
                    for s in strategies
                },
            }
        )
    rows.sort(key=lambda r: (-r["range"], r["question_id"]))
    return rows[:n]
