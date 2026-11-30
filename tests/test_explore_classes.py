"""Exploratory H3 analysis by question type and construction class (ADR 0052 addendum); no API."""

import pytest

from explore_classes import holm_four, interaction_test

# ---------------------------------------------------------------- global interaction test


def test_interaction_separated_groups_small_p():
    values = {f"Q{i}": (1.0 if i < 6 else -1.0) + i * 0.001 for i in range(12)}
    labels = {f"Q{i}": ("a" if i < 6 else "b") for i in range(12)}
    r = interaction_test(values, labels, 2000, 7)
    assert r["testable"] and r["groups"] == 2 and r["n"] == 12
    assert r["p"] < 0.01 and r["epsilon_sq"] == pytest.approx(r["h"] / 11)


def test_interaction_identical_values_not_testable():
    r = interaction_test(
        {f"Q{i}": 0.0 for i in range(6)}, {f"Q{i}": "ab"[i % 2] for i in range(6)}, 100, 1
    )
    assert r == {"h": None, "epsilon_sq": None, "p": None, "n": 6, "groups": 2, "testable": False}


def test_interaction_single_group_not_testable():
    r = interaction_test(
        {f"Q{i}": float(i) for i in range(4)}, dict.fromkeys(["Q0", "Q1", "Q2", "Q3"], "a"), 100, 1
    )
    assert not r["testable"] and r["groups"] == 1 and r["p"] is None


def test_interaction_is_deterministic_and_p_in_range():
    values = {f"Q{i}": (i % 5) / 5 for i in range(15)}
    labels = {f"Q{i}": "abc"[i % 3] for i in range(15)}
    a, b = (interaction_test(values, labels, 500, 3) for _ in range(2))
    assert a == b and 1 / 501 <= a["p"] <= 1.0


def test_interaction_h_is_kruskal_and_p_counts_the_observed_order():
    from scipy.stats import kruskal

    values = {"Q1": 0.2, "Q2": 0.2, "Q3": -0.1, "Q4": 0.0, "Q5": 0.4, "Q6": -0.3}
    labels = {"Q1": "a", "Q2": "a", "Q3": "b", "Q4": "b", "Q5": "a", "Q6": "b"}
    r = interaction_test(values, labels, 999, 5)
    expected = kruskal([0.2, 0.2, 0.4], [-0.1, 0.0, -0.3]).statistic
    assert r["h"] == pytest.approx(expected)
    # the most extreme split of six values into 3 + 3: 2 of the 20 label sets reach it
    assert r["p"] == pytest.approx(0.1, abs=0.04)


def test_holm_four_adjusts_only_testable():
    res = {"x": {"p": 0.01, "testable": True}, "y": {"p": 0.04, "testable": True},
           "z": {"p": None, "testable": False}}  # fmt: skip
    out = holm_four(res)
    assert out["x"]["p_holm"] == pytest.approx(0.02) and out["y"]["p_holm"] == pytest.approx(0.04)
    assert out["z"]["p_holm"] is None
