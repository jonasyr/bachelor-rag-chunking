"""Tests of the exploratory statistics (ADR 0052): TOST, sensitivity, win/loss, spread."""

import math

import numpy as np
import pytest

import explore_stats as es


def test_tost_equivalent_when_ci_inside_margin():
    a = [0.0, 1.0, 2.0, 1.0, 2.0, 0.0]
    result = es.tost(a, list(a), margins=(0.2, 0.25), level=0.90)
    assert result["mean_diff"] == 0
    assert result["low"] == 0 and result["high"] == 0
    assert result["n"] == len(a)
    assert result["equivalent"] == {0.2: True, 0.25: True}


def test_tost_not_equivalent_for_shift():
    a = [0.0, 1.0, 2.0, 1.0, 2.0, 0.0]
    b = [x + 0.5 for x in a]
    result = es.tost(a, b, margins=(0.2, 0.25), level=0.90)
    assert result["mean_diff"] == pytest.approx(-0.5)
    assert result["equivalent"][0.25] is False
    assert result["equivalent"][0.2] is False


def test_tost_is_deterministic():
    rng = np.random.default_rng(1)
    a = list(rng.integers(0, 3, 30).astype(float))
    b = list(rng.integers(0, 3, 30).astype(float))
    assert es.tost(a, b, (0.2,), 0.9) == es.tost(a, b, (0.2,), 0.9)


def test_min_detectable_diff_formula():
    n, sd = 48, 0.383
    c = sd * math.sqrt((n - 1) / n)  # alternating +c/-c has sample sd exactly `sd`
    diffs = [c if i % 2 else -c for i in range(n)]
    assert np.std(diffs, ddof=1) == pytest.approx(sd)
    assert es.min_detectable_diff(diffs, power=0.8, alpha=0.05) == pytest.approx(0.155, abs=0.003)
    assert es.min_detectable_diff(diffs, power=0.8, alpha=0.05, tests=3) == pytest.approx(
        0.179, abs=0.003
    )


def test_min_detectable_diff_needs_two_values():
    with pytest.raises(ValueError):
        es.min_detectable_diff([0.5], power=0.8, alpha=0.05)


def test_win_loss_counts():
    assert es.win_loss([2, 1, 1], [1, 1, 2]) == {"wins": 1, "losses": 1, "ties": 1}


def test_win_loss_rejects_unequal_lengths():
    with pytest.raises(ValueError):
        es.win_loss([1, 2], [1])


def test_spread_orders_by_range_then_id():
    scores = {
        "C1": {"q03": 2.0, "q01": 0.0, "q02": 1.0, "q04": 1.0},
        "C2": {"q03": 0.0, "q01": 2.0, "q02": 1.0, "q04": 2.0},
        "C3": {"q03": 1.0, "q01": 1.0, "q02": 1.0, "q04": 1.5},
    }
    recall = {
        "C1": {"q01": 0.0, "q03": 1.0},
        "C2": {"q01": 1.0, "q03": 0.5},
        "C3": {"q01": 0.5, "q03": 0.0},
    }
    rows = es.spread(scores, recall, n=3)
    assert [r["question_id"] for r in rows] == ["q01", "q03", "q04"]
    assert [r["range"] for r in rows] == [2.0, 2.0, 1.0]
    assert rows[0]["scores"] == {"C1": 0.0, "C2": 2.0, "C3": 1.0}
    assert rows[0]["recall"] == {"C1": 0.0, "C2": 1.0, "C3": 0.5}
    assert rows[2]["recall"] == {"C1": None, "C2": None, "C3": None}


def test_spread_skips_questions_missing_in_a_strategy():
    scores = {"C1": {"q01": 0.0, "q02": 0.0}, "C2": {"q01": 2.0}}
    rows = es.spread(scores, {}, n=5)
    assert [r["question_id"] for r in rows] == ["q01"]


def test_pairs_drop_missing():
    a = {"q01": 2.0, "q02": 1.0, "q03": 0.0}
    b = {"q03": 1.0, "q01": 2.0, "q04": 2.0}
    xs, ys = es.paired(a, b)
    assert (xs, ys) == ([2.0, 0.0], [2.0, 1.0])  # q01, q03 in question order
    result = es.tost(xs, ys, margins=(0.2,), level=0.90)
    assert result["n"] == 2
    assert result["mean_diff"] == pytest.approx(-0.5)


def test_smallest_margin_is_the_larger_bound():
    assert es.smallest_margin({"low": -0.07, "high": 0.01}) == pytest.approx(0.07)
    assert es.smallest_margin({"low": 0.02, "high": 0.15}) == pytest.approx(0.15)
    assert es.smallest_margin({"low": None, "high": None}) is None


def test_tost_carries_smallest_margin():
    a = [0.0, 1.0, 2.0, 1.0, 2.0, 0.0]
    b = [x + 0.5 for x in a]
    result = es.tost(a, b, margins=(0.2, 0.25), level=0.90)
    assert result["smallest_margin"] == es.smallest_margin(result)
    # equivalent exactly at the margins above it
    for m, flag in result["equivalent"].items():
        assert flag is (m > result["smallest_margin"])


def test_tost_tie_on_the_grid_is_not_equivalent():
    # totals are multiples of 0.2: 1.2 - 1.0 is 0.2 exactly, in floats 0.19999999999999996
    a, b = [1.2] * 6, [1.0] * 6
    result = es.tost(a, b, margins=(0.2, 0.25), level=0.90)
    assert result["high"] < 0.2  # the float noise the rule must not depend on
    assert result["equivalent"] == {0.2: False, 0.25: True}
    assert result["smallest_margin"] == 0.2
    assert es.margin_from(result["smallest_margin"], 2) == pytest.approx(0.21)


def test_margin_from_is_the_smallest_grid_step_above():
    assert es.margin_from(0.2, 2) == pytest.approx(0.21)
    assert es.margin_from(0.199999, 2) == pytest.approx(0.2)
    assert es.margin_from(0.07, 2) == pytest.approx(0.08)
    assert es.margin_from(0.0, 2) == pytest.approx(0.01)
    assert es.margin_from(None, 2) is None


def test_smallest_margin_uses_rounded_bounds():
    assert es.smallest_margin({"low": -0.1, "high": 0.19999999999999996}) == 0.2


def test_inner_margin_is_one_rubric_step():
    """The +-0.2 justification: one step in one of the criteria, the total is their mean."""
    from config import EXPLORE_TOST_MARGINS, RUBRIC_CRITERIA

    assert min(EXPLORE_TOST_MARGINS) == pytest.approx(1 / len(RUBRIC_CRITERIA))
