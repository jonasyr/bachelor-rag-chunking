"""Exploratory H3 analysis by question type and construction class (ADR 0052 addendum); no API."""

import json
import re
from pathlib import Path

import pytest
from test_explore_report import KEYS, MAX_TITLE, STRESS_QIDS, ranked_fixture, stress_fixture
from test_explore_retrieval import WANTED, chunks_for

import explore
import stats
from config import (
    ANALYSIS_BOOTSTRAP_REPS,
    ANALYSIS_SEED,
    EXPLORE_CLASS_PERMUTATIONS,
    EXPLORE_CLASS_RECALL_KS,
    EXPLORE_CLASS_SEED,
    EXPLORE_CLASS_TOKEN_KS,
    EXPLORE_TOST_LEVEL,
    RUBRIC_CRITERIA,
    STRATEGY_IDS,
)
from explore_classes import (
    COMPARISON_KEYS,
    build_classes,
    criteria_by_group,
    group_differences,
    holm_four,
    interaction_test,
    judge_effect,
    level_ci,
    retrieval_by_group,
    route,
    totals,
)
from explore_classes_report import CLASSES_TABLE_NAMES, write_classes_tables
from explore_report import EXPLORATIVE, build_stress
from explore_retrieval import curves
from report_tables import DASH

CELLS = ["luna-k1", "luna-k3", "luna-k5", "mini-k1", "mini-k3", "mini-k5"]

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


def test_interaction_float_noise_keeps_ties():
    # 1.6 - 1.4 is 0.2 only up to float rounding: it must tie with 0.2 in the ranks
    clean = {"Q1": 0.2, "Q2": 0.2, "Q3": 0.0, "Q4": 0.4, "Q5": 0.0, "Q6": 0.2}
    noisy = clean | {"Q1": 1.6 - 1.4, "Q4": 1.8 - 1.4}
    assert noisy != clean
    labels = {"Q1": "a", "Q2": "b", "Q3": "a", "Q4": "b", "Q5": "a", "Q6": "b"}
    assert interaction_test(noisy, labels, 200, 2) == interaction_test(clean, labels, 200, 2)
    assert type(interaction_test(clean, labels, 200, 2)["p"]) is float


def test_holm_four_adjusts_only_testable():
    res = {"x": {"p": 0.01, "testable": True}, "y": {"p": 0.04, "testable": True},
           "z": {"p": None, "testable": False}}  # fmt: skip
    out = holm_four(res)
    assert out["x"]["p_holm"] == pytest.approx(0.02) and out["y"]["p_holm"] == pytest.approx(0.04)
    assert out["z"]["p_holm"] is None


# ---------------------------------------------------------------- differences per group and cell

TWO_LEVELS = {"type": {"Q1": "x", "Q2": "x", "Q3": "y", "Q4": "y"}}


def _cell(c3_shift: dict[str, float], base: float = 1.0) -> dict:
    """strategy -> question -> {total_score}; C1 and C2 at ``base``, C3 shifted per question."""
    return {
        s: {q: {"total_score": base + (c3_shift[q] if s == "C3" else 0.0)} for q in c3_shift}
        for s in STRATEGY_IDS
    }


def _shifted_answers() -> dict:
    """C3 - C1 (and C3 - C2) is +0.5 on level x and -0.5 on level y in every cell."""
    return {c: _cell({"Q1": 0.5, "Q2": 0.5, "Q3": -0.5, "Q4": -0.5}) for c in CELLS}


def test_comparison_keys():
    assert COMPARISON_KEYS == ["C3-C1", "C3-C2"]


def test_group_differences_per_cell_and_sign_counts():
    out = group_differences(_shifted_answers(), TWO_LEVELS, CELLS)
    assert list(out["type"]) == ["x", "y"]
    x, y = out["type"]["x"], out["type"]["y"]
    assert x["n"] == 2 and y["n"] == 2
    for key in COMPARISON_KEYS:
        assert x["comparisons"][key]["cells"] == dict.fromkeys(CELLS, pytest.approx(0.5))
        assert x["comparisons"][key]["ahead"] == 6 and x["comparisons"][key]["behind"] == 0
        assert y["comparisons"][key]["behind"] == 6 and y["comparisons"][key]["ahead"] == 0
        assert x["comparisons"][key]["available"] == 6


def test_group_differences_missing_cell_is_none_and_not_counted():
    answers = _shifted_answers() | {"mini-k3": None}
    x = group_differences(answers, TWO_LEVELS, CELLS)["type"]["x"]["comparisons"]["C3-C1"]
    assert x["cells"]["mini-k3"] is None
    assert x["available"] == 5 and x["ahead"] == 5 and x["behind"] == 0


def test_group_differences_zero_counts_neither_ahead_nor_behind():
    answers = {c: _cell(dict.fromkeys(["Q1", "Q2", "Q3", "Q4"], 0.0)) for c in CELLS}
    y = group_differences(answers, TWO_LEVELS, CELLS)["type"]["y"]["comparisons"]["C3-C2"]
    assert y["cells"] == dict.fromkeys(CELLS, 0.0)
    assert (y["ahead"], y["behind"], y["available"]) == (0, 0, 6)


def test_totals_reduces_a_cell():
    cell = {"C1": {"Q1": {"correctness": 2, "total_score": 1.4}}}
    assert totals(cell) == {"C1": {"Q1": 1.4}}


def test_level_ci_all_zero_is_zero():
    scores = totals(_cell(dict.fromkeys(["Q1", "Q2", "Q3", "Q4"], 0.0)))
    ci = level_ci(scores, TWO_LEVELS, "type", "x", "C3", "C1")
    assert ci["mean_diff"] == ci["low"] == ci["high"] == 0 and ci["n"] == 2


def test_level_ci_equals_direct_mean_diff_ci():
    scores = {
        "C1": {"Q1": 1.2, "Q2": 1.8, "Q3": 0.4, "Q4": 2.0},
        "C3": {"Q1": 1.6, "Q2": 1.0, "Q3": 1.4, "Q4": 1.8},
    }
    ci = level_ci(scores, TWO_LEVELS, "type", "y", "C3", "C1")
    expected = stats.mean_diff_ci(
        [1.4, 1.8], [0.4, 2.0], ANALYSIS_BOOTSTRAP_REPS, EXPLORE_TOST_LEVEL, ANALYSIS_SEED
    )
    assert ci == expected


def test_group_differences_float_noise_counts_as_zero():
    # 1.6 - 1.4 and 1.2 - 1.4 do not cancel exactly in floating point
    cell = {
        "C1": {"Q1": {"total_score": 1.4}, "Q2": {"total_score": 1.4}},
        "C2": {"Q1": {"total_score": 1.4}, "Q2": {"total_score": 1.4}},
        "C3": {"Q1": {"total_score": 1.6}, "Q2": {"total_score": 1.2}},
    }
    assert (1.6 - 1.4) + (1.2 - 1.4) != 0
    groups = {"type": {"Q1": "x", "Q2": "x"}}
    x = group_differences(dict.fromkeys(CELLS, cell), groups, CELLS)["type"]["x"]
    assert (x["comparisons"]["C3-C1"]["ahead"], x["comparisons"]["C3-C1"]["behind"]) == (0, 0)


# ---------------------------------------------------------------- mechanism

ONE_LEVEL = {"type": dict.fromkeys(sorted(WANTED), "all")}


def test_retrieval_recall_is_the_mean_of_the_curves():
    ranked = ranked_fixture()
    out = retrieval_by_group(ranked, WANTED, ONE_LEVEL, (1, 3, 5), (1, 5))
    level = out["type"]["all"]
    assert sorted(level) == sorted(STRATEGY_IDS)  # no control K1
    c = curves(ranked, WANTED, (1, 3, 5))
    for s in STRATEGY_IDS:
        for k in (1, 3, 5):
            values = c[s][k]["recall"]
            assert level[s][f"recall@{k}"] == pytest.approx(sum(values) / len(values))
        assert set(level[s]) == {"recall@1", "recall@3", "recall@5", "tokens@1", "tokens@5"}


def test_retrieval_tokens_of_the_first_chunks():
    groups = {"type": {"Q1": "a", "Q2": "b", "Q3": "b"}}
    out = retrieval_by_group(ranked_fixture(), WANTED, groups, (1,), (1, 5))
    # C3/Q1 ranks the D002 chunk 0-200 first; all five chunks span 50+150+10+200+200 tokens
    assert out["type"]["a"]["C3"]["tokens@1"] == 200
    assert out["type"]["a"]["C3"]["tokens@5"] == 610
    # C1: Q2 starts with the D001 chunk 290-300, Q3 with the D002 chunk 0-200
    assert out["type"]["b"]["C1"]["tokens@1"] == pytest.approx((10 + 200) / 2)


def _criteria_cell(c3: float, c1: float) -> dict:
    """Every criterion of C3 at ``c3``, of C1 at ``c1``, of C2 at 1, for Q1-Q4."""
    value = {"C1": c1, "C2": 1.0, "C3": c3}
    return {
        s: {
            q: dict.fromkeys([*RUBRIC_CRITERIA, "total_score"], value[s])
            for q in TWO_LEVELS["type"]
        }
        for s in STRATEGY_IDS
    }


def test_criteria_by_group_means_over_the_available_cells():
    answers = dict.fromkeys(CELLS, _criteria_cell(2.0, 0.0)) | {"luna-k3": None}
    out = criteria_by_group(answers, TWO_LEVELS, CELLS)
    x = out["type"]["x"]
    assert x["cells_used"] == 5
    assert x["C3"]["completeness"] == 2.0 and x["C1"]["completeness"] == 0.0
    assert set(x["C2"]) == {*RUBRIC_CRITERIA, "total_score"}


def test_criteria_by_group_averages_cells_not_questions():
    answers = {c: _criteria_cell(2.0 if c == "luna-k1" else 1.0, 0.0) for c in CELLS}
    y = criteria_by_group(answers, TWO_LEVELS, CELLS)["type"]["y"]
    assert y["C3"]["correctness"] == pytest.approx((2.0 + 5 * 1.0) / 6)


# ---------------------------------------------------------------- adaptive strategy (router)


def _scores(rows: dict[str, tuple[float, float, float]]) -> dict[str, dict[str, float]]:
    """question -> (C1, C2, C3) as strategy -> question -> total."""
    return {s: {q: v[i] for q, v in rows.items()} for i, s in enumerate(STRATEGY_IDS)}


def test_router_never_uses_the_held_out_question():
    # Q1 alone favours C2, Q2 alone C3: each must get the other's winner, worth 0 on itself
    scores = _scores({"Q1": (0.0, 2.0, 0.0), "Q2": (0.0, 0.0, 2.0)})
    r = route(scores, {"Q1": "a", "Q2": "a"})
    assert r["choices"] == {"C1": 0, "C2": 1, "C3": 1}
    assert r["router"] == 0.0 and r["oracle"] == 2.0 and r["n"] == 2


def test_router_singleton_label_falls_back_to_all_others():
    scores = _scores({"Q1": (0.0, 0.0, 2.0), "Q2": (0.0, 0.0, 2.0), "Q3": (2.0, 0.0, 1.0)})
    r = route(scores, {"Q1": "a", "Q2": "a", "Q3": "b"})
    # Q3 is alone in b: C3 wins on Q1 and Q2, not C1 (its own winner)
    assert r["choices"] == {"C1": 0, "C2": 0, "C3": 3}
    assert r["router"] == pytest.approx((2.0 + 2.0 + 1.0) / 3)


def test_router_single_question_does_not_raise():
    r = route(_scores({"Q1": (1.0, 2.0, 0.0)}), {"Q1": "a"})
    assert r["n"] == 1 and r["choices"]["C1"] == 1 and r["best_single"] == "C2"


def test_router_ties_take_strategy_order():
    scores = _scores({q: (1.4, 1.4, 1.4) for q in ("Q1", "Q2", "Q3", "Q4")})
    r = route(scores, {"Q1": "a", "Q2": "a", "Q3": "b", "Q4": "b"})
    assert r["best_single"] == "C1" and r["choices"] == {"C1": 4, "C2": 0, "C3": 0}
    assert r["router"] == r["means"]["C1"]
    assert r["router_minus_best"]["mean_diff"] == 0


def test_router_ties_survive_float_rounding():
    # equal means in exact arithmetic, summed in a different order: still a tie, so C1
    scores = _scores({"Q1": (1.4, 0.2, 1.4), "Q2": (1.4, 2.0, 1.4), "Q3": (1.4, 2.0, 1.4)})
    assert (0.2 + 2.0 + 2.0) / 3 > (1.4 + 1.4 + 1.4) / 3
    r = route(scores, dict.fromkeys(["Q1", "Q2", "Q3"], "a"))
    assert r["best_single"] == "C1"


def test_oracle_at_least_best_single_and_router():
    rows = {f"Q{i}": ((i % 3) * 0.6, ((i + 1) % 4) * 0.4, ((i * 7) % 5) * 0.4) for i in range(12)}
    labels = {f"Q{i}": "abc"[i % 3] for i in range(12)}
    r = route(_scores(rows), labels)
    best = r["means"][r["best_single"]]
    assert r["best_single"] == max(STRATEGY_IDS, key=lambda s: r["means"][s])
    assert r["oracle"] >= best and r["oracle"] >= r["router"]
    assert r["oracle"] == pytest.approx(sum(max(v) for v in rows.values()) / 12)
    assert r["router_minus_best"]["mean_diff"] == pytest.approx(r["router"] - best)
    assert r["oracle_minus_best"]["mean_diff"] == pytest.approx(r["oracle"] - best)
    assert r["oracle_minus_best"]["low"] >= 0 and sum(r["choices"].values()) == 12


# ---------------------------------------------------------------- the classes block

CLASS_GROUPS = {
    "type": {"Q1": "conceptual", "Q2": "factual", "Q3": "conceptual", "Q4": "factual",
             "Q5": "detail"},
    "difficulty": {"Q1": "single", "Q2": "multi-section", "Q3": "single", "Q4": "single",
                   "Q5": "multi-section"},
}  # fmt: skip


HUMAN_QIDS = ("Q1", "Q2", "Q3")
JUDGE_SHIFT = 0.2


def classes_inputs(tmp_path: Path) -> tuple[dict, dict]:
    """The ``inputs`` of `build_classes` on the stress fixture (cells as `explore.load_stress`
    resolves them), synthetic groups over its questions, rankings in the style of
    `ranked_fixture` and a mixed map; also returns the stress inputs."""
    root, sets, _ = stress_fixture(tmp_path)
    stress = explore.load_stress(sets_dir=sets, root=root)
    ranked, wanted = {}, {}
    for qi, q in enumerate(STRESS_QIDS):
        wanted[q] = WANTED[sorted(WANTED)[qi % len(WANTED)]]
        for ki, key in enumerate(KEYS):
            chunks = chunks_for(key)
            shift = (qi + ki) % len(chunks)
            ranked[(q, key)] = chunks[shift:] + chunks[:shift]
    mixed = {
        s: {q: ((si + 1) * (qi + 2) % 11) / 5 for qi, q in enumerate(STRESS_QIDS)}
        for si, s in enumerate(STRATEGY_IDS)
    }
    # the author rated Q1-Q3; the LLM rates C3 exactly JUDGE_SHIFT more favourably on every one
    human = {s: {q: v for q, v in by_q.items() if q in HUMAN_QIDS} for s, by_q in mixed.items()}
    llm = {
        s: {q: v + (JUDGE_SHIFT if s == "C3" else 0.0) for q, v in by_q.items()}
        for s, by_q in mixed.items()
    }
    inputs = {
        "answers": stress["answers"],
        "cells": CELLS,
        "generators": stress["generators"],
        "groups": CLASS_GROUPS,
        "mixed": mixed,
        "human": human,
        "llm": llm,
        "ranked": ranked,
        "wanted": wanted,
        "sources": stress["sources"],
        "notes": stress["notes"],
        "main_cell": "luna-k5",
    }
    return inputs, stress


def test_block_label_and_keys(tmp_path):
    inputs, _ = classes_inputs(tmp_path)
    block = build_classes(inputs)
    assert block["label"] == "explorativ"
    assert block["p_values"] == "unkorrigiert; Holm über die vier globalen Tests"
    assert block["ci_level"] == EXPLORE_TOST_LEVEL
    assert set(block) == {
        "label", "p_values", "ci_level", "cells", "generators", "groups", "differences",
        "main_ci", "mixed_ci", "interaction", "retrieval", "criteria", "router",
        "router_by_class", "judge_effect", "sources", "notes",
    }  # fmt: skip
    assert block["cells"] == CELLS
    assert block["groups"] == {
        "type": {"conceptual": 2, "detail": 1, "factual": 2},
        "difficulty": {"multi-section": 2, "single": 3},
    }
    assert list(block["differences"]) == ["type", "difficulty"]
    assert sorted(block["interaction"]) == [
        "difficulty/C3-C1", "difficulty/C3-C2", "type/C3-C1", "type/C3-C2"
    ]  # fmt: skip
    assert all("p_holm" in r for r in block["interaction"].values())
    assert sorted(block["router"]) == sorted([*CELLS, "mixed"])
    assert sorted(block["router_by_class"]) == sorted([*CELLS, "mixed"])
    assert set(block["retrieval"]["type"]["detail"]["C3"]) == {
        *(f"recall@{k}" for k in EXPLORE_CLASS_RECALL_KS),
        *(f"tokens@{k}" for k in EXPLORE_CLASS_TOKEN_KS),
    }
    assert block["criteria"]["difficulty"]["single"]["cells_used"] == len(CELLS)
    assert block["notes"] == inputs["notes"]


def test_block_is_deterministic(tmp_path):
    inputs, _ = classes_inputs(tmp_path)
    assert build_classes(inputs) == build_classes(inputs)


def test_cell_mean_over_levels_matches_stress_pairs(tmp_path):
    inputs, stress = classes_inputs(tmp_path)
    block = build_classes(inputs)
    pairs = build_stress(stress)["conditions"]
    for dimension, levels_n in block["groups"].items():
        for cell in CELLS:
            for a, b in (("C3", "C1"), ("C3", "C2")):
                rows = block["differences"][dimension]
                weighted = sum(
                    n * rows[lv]["comparisons"][f"{a}-{b}"]["cells"][cell]
                    for lv, n in levels_n.items()
                ) / sum(levels_n.values())
                expected = -pairs[cell]["pairs"][f"{b}-{a}"]["mean_diff"]
                assert weighted == pytest.approx(expected)


def test_main_ci_is_the_main_cell(tmp_path):
    inputs, _ = classes_inputs(tmp_path)
    block = build_classes(inputs)
    main = block["differences"]["type"]["factual"]["comparisons"]["C3-C2"]["cells"]["luna-k5"]
    assert block["main_ci"]["type"]["factual"]["C3-C2"]["mean_diff"] == pytest.approx(main)


def test_mixed_reference_matches_breakdown_means(tmp_path):
    inputs, _ = classes_inputs(tmp_path)
    block = build_classes(inputs)
    mixed = inputs["mixed"]
    for dimension, labels in CLASS_GROUPS.items():
        for level in set(labels.values()):
            qids = [q for q in labels if labels[q] == level]
            for b in ("C1", "C2"):
                expected = sum(mixed["C3"][q] for q in qids) / len(qids) - sum(
                    mixed[b][q] for q in qids
                ) / len(qids)
                ci = block["mixed_ci"][dimension][level][f"C3-{b}"]
                assert ci["mean_diff"] == pytest.approx(expected)


def test_interaction_values_are_question_means_over_cells(tmp_path):
    inputs, _ = classes_inputs(tmp_path)
    block = build_classes(inputs)
    values = {
        q: sum(
            inputs["answers"][c]["C3"][q]["total_score"]
            - inputs["answers"][c]["C1"][q]["total_score"]
            for c in CELLS
        )
        / len(CELLS)
        for q in STRESS_QIDS
    }
    expected = interaction_test(
        values, CLASS_GROUPS["type"], EXPLORE_CLASS_PERMUTATIONS, EXPLORE_CLASS_SEED
    )
    got = block["interaction"]["type/C3-C1"]
    assert {k: got[k] for k in expected} == expected


def test_missing_cell_noted_and_counted(tmp_path):
    inputs, _ = classes_inputs(tmp_path)
    inputs["answers"] = inputs["answers"] | {"mini-k3": None}
    block = build_classes(inputs)
    assert "mini-k3: fehlt, in der Klassenanalyse leer" in block["notes"]
    for comparison in block["differences"]["type"]["conceptual"]["comparisons"].values():
        assert comparison["cells"]["mini-k3"] is None and comparison["available"] == 5
    assert block["router"]["mini-k3"] is None and block["router_by_class"]["mini-k3"] is None
    assert block["criteria"]["type"]["factual"]["cells_used"] == 5
    assert block["router"]["luna-k5"] is not None


def test_missing_main_cell_leaves_main_ci_empty(tmp_path):
    inputs, _ = classes_inputs(tmp_path)
    inputs["answers"] = inputs["answers"] | {"luna-k5": None}
    block = build_classes(inputs)
    assert block["main_ci"]["type"]["detail"] == {"C3-C1": None, "C3-C2": None}
    assert block["mixed_ci"]["type"]["detail"]["C3-C1"] is not None


# ---------------------------------------------------------------- tables (Task 6)

MISSING_CELLS = {"mini-k3": None, "luna-k5": None}


@pytest.fixture(scope="module")
def class_block(tmp_path_factory):
    """One realistic block per module (each build runs the bootstraps)."""
    inputs, _ = classes_inputs(tmp_path_factory.mktemp("classes"))
    return build_classes(inputs)


@pytest.fixture(scope="module")
def gap_block(tmp_path_factory):
    """The same block with a dropped cell (mini-k3) and a missing main cell (luna-k5)."""
    inputs, _ = classes_inputs(tmp_path_factory.mktemp("classes-gap"))
    inputs["answers"] = inputs["answers"] | MISSING_CELLS
    return build_classes(inputs)


def _caption(text: str) -> str:
    return re.search(r"\\caption\{([^}]*)\}", text).group(1)


def test_classes_tables_written(class_block, tmp_path):
    paths = write_classes_tables(class_block, tmp_path)
    assert [p.name for p in paths] == CLASSES_TABLE_NAMES == [
        "explore_classes.tex", "explore_classes_retrieval.tex", "explore_classes_criteria.tex",
        "explore_router.tex",
    ]  # fmt: skip
    for p in paths:
        text = p.read_text(encoding="utf-8")
        assert text.startswith(r"\begin{table}"), p.name
        title = _caption(text)
        assert len(title) <= MAX_TITLE and title.endswith("(explorativ)"), p.name
        assert not set(title) & set("ÄÖÜ"), p.name
        assert r"\source{Eigene Darstellung.}" in text, p.name
        note = re.search(r"\\anmerkung\{(.*)\}", text).group(1)
        assert EXPLORATIVE in note and "nach Sicht der Daten" in note, p.name


def test_classes_table_has_both_groupings_and_the_global_tests(class_block, tmp_path):
    write_classes_tables(class_block, tmp_path)
    text = (tmp_path / "explore_classes.tex").read_text(encoding="utf-8")
    assert "Fragetyp" in text and "Konstruktionsklasse" in text
    assert text.index("Fragetyp") < text.index("Konstruktionsklasse")
    assert "(von 6)" in text and "Holm" in text and "ε²" in text
    for label in ("konzeptuell", "faktisch", "mehrere Abschnitte", "ein Abschnitt"):
        assert label in text
    assert "multi-section" not in text
    assert r">{\raggedright\arraybackslash}p{" in text  # long group names wrap, not overflow


def test_classes_tables_missing_cells_print_dashes(gap_block, tmp_path):
    write_classes_tables(gap_block, tmp_path)
    classes = (tmp_path / "explore_classes.tex").read_text(encoding="utf-8")
    assert "(von 5)" not in classes  # two cells are missing: counts read "von 4"
    assert "(von 4)" in classes and DASH in classes
    router = (tmp_path / "explore_router.tex").read_text(encoding="utf-8")
    # the dropped cell and the missing main cell: a row of dashes each, nothing estimated
    empty = [r for r in router.splitlines() if r.startswith("k = ") and r.count(DASH) == 7]
    assert len(empty) == 2


def test_classes_tables_byte_identical_on_rerun(class_block, tmp_path):
    outs = [
        {p.name: p.read_bytes() for p in write_classes_tables(class_block, tmp_path / run)}
        for run in ("a", "b")
    ]
    assert outs[0] == outs[1]


# ---------------------------------------------------------------- figures (Task 7)


def _width_pt(pdf: bytes) -> float:
    return float(pdf.split(b"/MediaBox [ 0 0 ")[1].split(b" ")[0])


def test_classes_figures_written_in_final_width(class_block, tmp_path):
    from config import FIGURE_WIDTH_CM
    from explore_classes_report import CLASSES_FIGURE_NAMES, write_classes_figures

    paths = write_classes_figures(class_block, tmp_path, [])
    assert [p.name for p in paths] == CLASSES_FIGURE_NAMES == [
        "explore_classes.pdf", "explore_classes_mechanism.pdf"
    ]  # fmt: skip
    for p in paths:
        data = p.read_bytes()
        assert data.startswith(b"%PDF") and len(data) > 1000, p.name
        assert abs(_width_pt(data) - FIGURE_WIDTH_CM / 2.54 * 72) < 0.5, p.name


def test_classes_figures_byte_identical_on_rerun(class_block, tmp_path):
    from explore_classes_report import write_classes_figures

    outs = [
        {p.name: p.read_bytes() for p in write_classes_figures(class_block, tmp_path / run, [])}
        for run in ("a", "b")
    ]
    assert outs[0] == outs[1]


def test_classes_figures_with_missing_cells(gap_block, tmp_path):
    from explore_classes_report import write_classes_figures

    paths = write_classes_figures(gap_block, tmp_path, [])
    assert all(p.read_bytes().startswith(b"%PDF") for p in paths)


def test_heat_digits_keep_their_contrast():
    """The digit colour of a heatmap cell is the one of ink and white that contrasts more; on
    every colour of both scales that stays at about 4.4:1 or more (where both contrast equally)."""
    import numpy as np

    from explore_classes_report import _contrast, _digit_color, _heat_cmap

    for b in ("C1", "C2"):
        cmap = _heat_cmap(b)
        for t in np.linspace(0, 1, 101):
            rgba = cmap(t)
            assert _contrast(_digit_color(rgba), rgba) >= 4.4


# ---------------------------------------------------------------- the classes mode


def test_load_classes_composes_the_checked_loaders(tmp_path, monkeypatch):
    _, stress = classes_inputs(tmp_path)
    root = tmp_path / "root"
    main = {
        "ranked": {("Q1", "C1"): ["c"]},
        "wanted": {"Q1": {"s"}},
        "total": {"C1": 1},
        "groups": CLASS_GROUPS,
        "scores": {"hybrid": {"C1": {"Q1": 1.0}}, "llm": {"C1": {"Q1": 2.0}}},
        "human": {"C1": {"Q1": 1.0}},
        "files": {
            "questions": root / "data" / "questions.csv",
            "chunks": {"C1": root / "data" / "chunks.jsonl"},
            "llm_scores": None,
        },
        "notes": [],
    }
    seen = {}

    def fake_stress(sets_dir, root):
        seen["stress"] = (sets_dir, root)
        return stress

    def fake_inputs(root):
        seen["main"] = root
        return main

    monkeypatch.setattr(explore, "load_stress", fake_stress)
    monkeypatch.setattr(explore, "load_inputs", fake_inputs)
    sets = tmp_path / "sets"
    inputs = explore.load_classes(sets, root)
    assert seen == {"stress": (sets, root), "main": root}
    assert inputs == {
        "answers": stress["answers"],
        "cells": CELLS,
        "generators": stress["generators"],
        "groups": CLASS_GROUPS,
        "mixed": main["scores"]["hybrid"],
        "human": main["human"],
        "llm": main["scores"]["llm"],
        "ranked": main["ranked"],
        "wanted": main["wanted"],
        "sources": stress["sources"]
        | {
            "main": {
                "questions": "data/questions.csv",
                "chunks": {"C1": "data/chunks.jsonl"},
                "llm_scores": None,
            }
        },
        "notes": stress["notes"],
        "main_cell": "luna-k5",
    }


@pytest.fixture
def classes_loaded(tmp_path, monkeypatch):
    inputs, _ = classes_inputs(tmp_path / "fixture")
    monkeypatch.setattr(explore, "load_classes", lambda sets_dir, root: inputs)
    return inputs


def test_cli_classes_writes_only_into_explore_dir(classes_loaded, tmp_path, capsys):
    from test_explore_cli import _snapshot

    from config import OUTPUT_DIR
    from explore_classes_report import CLASSES_FIGURE_NAMES

    before = _snapshot(OUTPUT_DIR)
    out = tmp_path / "explore"
    assert explore.main(["--mode", "classes", "--out", str(out)]) == 0
    assert _snapshot(OUTPUT_DIR) == before
    assert {p.relative_to(tmp_path).parts[0] for p in tmp_path.rglob("*")} == {"fixture", "explore"}
    written = sorted(p.relative_to(out) for p in out.rglob("*") if p.is_file())
    assert written == sorted(
        [
            Path("explore.json"),
            *(Path("tables") / n for n in CLASSES_TABLE_NAMES),
            *(Path("figures") / n for n in CLASSES_FIGURE_NAMES),
        ]
    )
    data = json.loads((out / "explore.json").read_text(encoding="utf-8"))
    assert list(data) == ["classes"] and data["classes"]["label"] == "explorativ"
    printed = capsys.readouterr().out
    assert f"exploratory question-class tables, figures and explore.json -> {out}" in printed
    assert all(f"note: {n}" in printed for n in data["classes"]["notes"])


def test_classes_keeps_other_json_blocks(classes_loaded, tmp_path):
    out = tmp_path / "explore"
    out.mkdir()
    other = {
        "reanalysis": {"label": "explorativ", "x": [1, 2]},
        "stress": {"label": "explorativ", "y": {"a": 1}},
    }
    (out / "explore.json").write_text(json.dumps(other), encoding="utf-8")
    block = explore.analyse_classes(out)
    data = json.loads((out / "explore.json").read_text(encoding="utf-8"))
    assert data["reanalysis"] == other["reanalysis"] and data["stress"] == other["stress"]
    assert data["classes"]["label"] == block["label"] == "explorativ"
    assert data["classes"]["notes"] == block["notes"]


# ---------------------------------------------------------------- judge effect


def test_judge_effect_known_answer():
    human = {
        "C1": {"Q1": 2.0, "Q2": 2.0, "Q3": 1.0},
        "C2": {"Q1": 1.0, "Q2": 2.0, "Q3": 3.0},
        "C3": {"Q1": 2.0, "Q2": 1.0, "Q3": 3.0},
    }
    llm = {  # Q4: the LLM only, never paired
        "C1": {"Q1": 2.0, "Q2": 2.0, "Q3": 1.0, "Q4": 0.0},
        "C2": {"Q1": 2.0, "Q2": 1.0, "Q3": 3.0, "Q4": 0.0},
        "C3": {"Q1": 3.0, "Q2": 1.0, "Q3": 3.0, "Q4": 4.0},
    }
    effect = judge_effect(human, llm, (("C3", "C1"), ("C3", "C2")))
    assert list(effect) == ["C3-C1", "C3-C2"]
    for key, (a, b) in zip(effect, (("C3", "C1"), ("C3", "C2")), strict=True):
        assert effect[key]["n"] == 3
        assert effect[key]["mean_diff"] == pytest.approx(1 / 3)
        qs = ["Q1", "Q2", "Q3"]
        expected = stats.mean_diff_ci(
            [llm[a][q] - llm[b][q] for q in qs],
            [human[a][q] - human[b][q] for q in qs],
            ANALYSIS_BOOTSTRAP_REPS,
            EXPLORE_TOST_LEVEL,
            ANALYSIS_SEED,
        )
        assert effect[key] == expected


def test_judge_effect_without_a_rater_is_none():
    llm = {s: {"Q1": 1.0} for s in STRATEGY_IDS}
    assert judge_effect(None, llm, (("C3", "C1"),)) is None
    assert judge_effect(llm, None, (("C3", "C1"),)) is None
    assert judge_effect({s: {} for s in STRATEGY_IDS}, llm, (("C3", "C1"),)) is None


def test_block_carries_the_judge_effect(class_block):
    for key in COMPARISON_KEYS:
        e = class_block["judge_effect"][key]
        assert e["n"] == len(HUMAN_QIDS)
        assert e["mean_diff"] == pytest.approx(JUDGE_SHIFT)
        assert e["low"] == pytest.approx(JUDGE_SHIFT) and e["high"] == pytest.approx(JUDGE_SHIFT)


def _classes_source(block: dict, folder: Path) -> str:
    write_classes_tables(block, folder)
    text = (folder / "explore_classes.tex").read_text(encoding="utf-8")
    return re.search(r"\\anmerkung\{(.*)\}", text).group(1)


def test_classes_source_line_shows_the_computed_judge_effect(class_block, tmp_path):
    source = _classes_source(class_block, tmp_path)
    assert "manuell bewerteten Fragen" in source
    assert source.count("+0,200 Punkte") == 2 and "[0,200; 0,200]" in source
    assert f"n = {len(HUMAN_QIDS)}" in source
    assert "Bootstrap-Intervall" in source and "KI" not in source


def test_missing_human_set_drops_the_judge_effect(tmp_path):
    inputs, _ = classes_inputs(tmp_path / "fixture")
    inputs["human"] = None
    block = build_classes(inputs)
    assert block["judge_effect"] is None
    assert any(n.startswith("Richter-Abgleich") for n in block["notes"])
    assert "manuell bewerteten Fragen" not in _classes_source(block, tmp_path / "tables")


def test_mechanism_answer_panel_is_the_total_at_each_k(class_block):
    """The answer panel shows C3 - C1 of the total score at each FIGURE_CLASSES_MECH_KS: the
    mean over the generators' cells with that k (the heatmap's values), None without any."""
    from config import FIGURE_CLASSES_MECH_KS
    from explore_classes_report import answer_delta

    key = "C3-C1"
    for dimension, levels in class_block["differences"].items():
        for level, entry in levels.items():
            cells = entry["comparisons"][key]["cells"]
            for k in FIGURE_CLASSES_MECH_KS:
                values = [v for c, v in cells.items() if c.endswith(f"-k{k}") and v is not None]
                want = sum(values) / len(values) if values else None
                got = answer_delta(class_block, dimension, level, k)
                assert got == pytest.approx(want) if want is not None else got is None
