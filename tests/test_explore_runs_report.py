"""Analysis and tables of the exploratory robustness runs (ADR 0053); no API."""

import re

import pytest
from test_explore_report import MAX_TITLE, ranked_fixture
from test_explore_retrieval import WANTED

import agreement
from config import (
    ANALYSIS_BOOTSTRAP_REPS,
    ANALYSIS_SEED,
    CONTROL_CRITERIA,
    EXPLORE_CLASS_COMPARISONS,
    EXPLORE_KS,
    EXPLORE_TOKEN_BUDGETS,
    EXPLORE_TOST_LEVEL,
    JUDGE2_MODEL,
    LLM_MODEL,
    ROBUST_EMBED_METRICS,
    ROBUST_NOISE_COMPARISONS,
    RUBRIC_CRITERIA,
    STRATEGY_IDS,
    STRESS_WEAK_MODEL,
    TOP_K,
)
from explore_classes import group_differences, totals
from explore_report import PAIRS, pair_key
from explore_retrieval import retrieval_block
from explore_robust import judge_checks, judge_strategy
from explore_runs_report import (
    C3TOK,
    EXPLORATIVE,
    RUNS_TABLE_NAMES,
    build_runs,
    c3tok,
    comparison_key,
    embedding_block,
    noise,
    retest,
    total_level,
    write_runs_tables,
)
from report_tables import DASH
from scoring_rules import CHECKS
from stats import gwet_ac, mean_diff_ci, ordinal_weights

QIDS = ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]
GROUPS = {
    "type": {"Q1": "factual", "Q2": "factual", "Q3": "factual", "Q4": "procedural",
             "Q5": "procedural", "Q6": "procedural"},
    "difficulty": {"Q1": "detail", "Q2": "single", "Q3": "detail", "Q4": "single",
                   "Q5": "detail", "Q6": "single"},
}  # fmt: skip
CODE = "SECRETCODE"  # a blinded code in the pairings: never in a table or the block


def row(level: int) -> dict[str, float]:
    """Criterion values (0-2 each) whose mean is level / 5, and that total."""
    values, left = {}, level
    for c in RUBRIC_CRITERIA:
        values[c] = float(min(2, left))
        left -= int(values[c])
    return values | {"total_score": level / len(RUBRIC_CRITERIA)}


def cell(levels: dict[str, list[int]]) -> dict:
    """strategy -> question -> row, from levels per strategy in QIDS order."""
    return {s: {q: row(v) for q, v in zip(QIDS, vs, strict=True)} for s, vs in levels.items()}


MAIN = cell({"C1": [10, 8, 9, 7, 10, 6], "C2": [9, 8, 9, 8, 10, 5], "C3": [10, 9, 7, 7, 9, 6]})
REPEAT_RATE = cell(
    {"C1": [10, 8, 9, 8, 10, 6], "C2": [9, 8, 8, 8, 10, 5], "C3": [10, 9, 7, 7, 10, 6]}
)
REPEAT_GEN = cell({"C1": [9, 8, 10, 7, 10, 7], "C2": [9, 7, 9, 8, 9, 5], "C3": [10, 9, 8, 6, 9, 6]})
HUMAN = {s: {q: v for q, v in rows.items() if q in ("Q1", "Q2", "Q4")} for s, rows in
         cell({"C1": [10, 7, 9, 6, 10, 6], "C2": [9, 8, 9, 7, 10, 5],
               "C3": [9, 9, 7, 7, 9, 6]}).items()}  # fmt: skip
JUDGE2 = cell({"C1": [9, 8, 8, 7, 10, 6], "C2": [9, 7, 9, 8, 9, 5], "C3": [10, 9, 8, 8, 9, 7]})
K0_ROW = {c: 1.0 for c in CONTROL_CRITERIA} | {"total_score": 1.0}
K0_1 = {q: K0_ROW for q in QIDS}
K0_2 = {q: K0_ROW | {"correctness": 0.0} for q in QIDS}
C3TOK_SCORES = {q: row(v) for q, v in zip(QIDS, [10, 9, 9, 8, 9, 7], strict=True)}
CONTEXT = [
    {"question_id": q, "k": str(k), "c3_tokens": str(c3), "c1_tokens": str(c1)}
    for q, k, c3, c1 in [("Q1", 6, 900, 880), ("Q2", 5, 700, 710), ("Q3", 7, 1000, 1100),
                         ("Q4", 4, 500, 520), ("Q5", 8, 1200, 1150), ("Q6", 6, 800, 790)]
]  # fmt: skip
TOKENS = {s: {q: 700 + 10 * i for i, q in enumerate(QIDS)} for s in STRATEGY_IDS}


def _paired(first: dict, second: dict, qids: list[str]) -> list[dict]:
    """agreement.pair-shaped rows of two raters' criteria (checks from the criteria's levels)."""
    out = []
    for q in qids:
        for i, s in enumerate(STRATEGY_IDS):
            a, b = first[s][q], second[s][q]
            out.append(
                {
                    "code": f"{CODE}-{q}-{i}",
                    "question_id": q,
                    "checks": {
                        c: (
                            ("all" if a["correctness"] == 2 else "some"),
                            ("all" if b["correctness"] == 2 else "some"),
                        )
                        if c == "grounded"
                        else (
                            ("none" if a["clarity"] else "minor"),
                            ("none" if b["clarity"] else "minor"),
                        )
                        if c == "hallucination"
                        else (
                            ("yes" if a["completeness"] else "no"),
                            ("yes" if b["completeness"] else "no"),
                        )
                        for c in CHECKS
                    },  # fmt: skip
                    "points": [
                        (
                            "covered" if a["correctness"] else "missing",
                            "covered" if b["correctness"] else "missing",
                        ),
                    ],  # fmt: skip
                    "criteria": {c: (int(a[c]), int(b[c])) for c in RUBRIC_CRITERIA},
                }
            )
    return out


def inputs(**over) -> dict:
    ranked = ranked_fixture()
    base = {
        "main": {"llm": MAIN, "human": HUMAN, "k0": K0_1},
        "runs": {
            "repeat-rate": {"scores": REPEAT_RATE, "control": None, "context": None,
                            "generator": None, "reference": None},
            "repeat-gen": {"scores": REPEAT_GEN, "control": None, "context": None,
                           "generator": LLM_MODEL, "reference": None},
            "c3tok-luna": {"scores": {"C3": C3TOK_SCORES}, "control": None, "context": CONTEXT,
                           "generator": LLM_MODEL, "reference": MAIN},
            "c3tok-mini": None,
            "judge2-main": {"scores": JUDGE2, "control": K0_2, "context": None,
                            "generator": None, "reference": None, "model": JUDGE2_MODEL},
        },
        "paired": {
            "judge2_judge1": _paired(MAIN, JUDGE2, QIDS),
            "judge2_human": _paired(HUMAN, JUDGE2, ["Q1", "Q2", "Q4"]),
            "judge1_human": _paired(HUMAN, MAIN, ["Q1", "Q2", "Q4"]),
        },
        "groups": GROUPS,
        "tokens": TOKENS,
        "embedding": {"small": ranked, "large": ranked, "wanted": WANTED,
                      "total": dict.fromkeys([*STRATEGY_IDS, "K1"], 5)},
        "sources": {},
        "notes": [],
    }  # fmt: skip
    return base | over


@pytest.fixture(scope="module")
def block():
    return build_runs(inputs())


def _ci(a, b):
    return mean_diff_ci(a, b, ANALYSIS_BOOTSTRAP_REPS, EXPLORE_TOST_LEVEL, ANALYSIS_SEED)


# ---------------------------------------------------------------- A: noise


def test_total_level_codes_the_rubric_grid_and_refuses_other_values():
    assert total_level(0.0) == 0 and total_level(1.4) == 7 and total_level(2.0) == 10
    with pytest.raises(ValueError):
        total_level(1.3)
    with pytest.raises(ValueError):
        total_level(2.2)


def test_noise_is_the_change_of_the_paired_strategy_difference():
    x, y = totals(REPEAT_GEN), totals(MAIN)
    n = noise(x, y)
    assert n["n"] == len(QIDS)
    for a, b in PAIRS:
        expected = _ci([x[a][q] - x[b][q] for q in QIDS], [y[a][q] - y[b][q] for q in QIDS])
        assert n["pairs"][pair_key(a, b)] == expected
        assert n["reference"][pair_key(a, b)] == _ci(
            [y[a][q] for q in QIDS], [y[b][q] for q in QIDS]
        )
    for s in STRATEGY_IDS:
        assert n["strategies"][s] == _ci([x[s][q] for q in QIDS], [y[s][q] for q in QIDS])
    # hand-computed anchor (review M3): per question (x_C1 - x_C3) - (y_C1 - y_C3) on the total's
    # levels is (-1, -1, 2, 1, 1, 1) - (0, -1, 2, 0, 1, 0), sum +1 level of 1/5 over 6 questions
    assert n["pairs"][pair_key("C1", "C3")]["mean_diff"] == pytest.approx(1 / 30)
    ends = [abs(v) for c in n["pairs"].values() for v in (c["low"], c["high"])]
    assert n["band"] == max(ends)
    assert set(n["within_margin"]) == {"0.2", "0.25"}


def test_retest_of_identical_runs_is_perfect():
    t = totals(MAIN)
    r = retest(t, t)
    assert r["n"] == len(QIDS) * len(STRATEGY_IDS) and r["n_questions"] == len(QIDS)
    assert r["equal"] == 1.0 and r["mean_abs_diff"] == 0.0 and r["ac2"] == 1.0


def test_retest_counts_equal_totals_and_uses_ordinal_ac2():
    x, y = totals(REPEAT_RATE), totals(MAIN)
    r = retest(x, y)
    pairs = [(total_level(x[s][q]), total_level(y[s][q])) for s in STRATEGY_IDS for q in QIDS]
    assert r["equal"] == pytest.approx(sum(a == b for a, b in pairs) / len(pairs))
    assert r["equal"] == pytest.approx(15 / 18)
    assert r["mean_abs_diff"] == pytest.approx(3 * 0.2 / 18)
    expected = gwet_ac(pairs, 11, ordinal_weights(11))
    assert r["ac2"] == pytest.approx(expected)
    assert r["ac2_ci"]["low"] <= r["ac2"] <= r["ac2_ci"]["high"]


def test_noise_block_compares_the_three_pairs_of_runs(block):
    keys = [comparison_key(x, y) for x, y in ROBUST_NOISE_COMPARISONS]
    assert list(block["noise"]) == keys
    assert keys == ["repeat-rate-vs-main", "repeat-gen-vs-main", "repeat-gen-vs-repeat-rate"]
    assert block["noise"]["repeat-gen-vs-repeat-rate"]["runs"] == ["repeat-gen", "repeat-rate"]
    expected = noise(totals(REPEAT_GEN), totals(REPEAT_RATE))
    assert block["noise"]["repeat-gen-vs-repeat-rate"]["pairs"] == expected["pairs"]


def test_a_missing_run_empties_its_comparisons_with_a_note():
    runs = inputs()["runs"] | {"repeat-gen": None}
    b = build_runs(inputs(runs=runs))
    assert b["noise"]["repeat-gen-vs-main"] is None
    assert b["noise"]["repeat-gen-vs-repeat-rate"] is None
    assert b["noise"]["repeat-rate-vs-main"] is not None
    assert any(n.startswith("repeat-gen:") for n in b["notes"])


# ---------------------------------------------------------------- B: C3 token-matched


def test_c3tok_against_the_cell_at_top_k():
    r = c3tok(C3TOK_SCORES, MAIN, CONTEXT, GROUPS, TOKENS)
    assert r["n"] == len(QIDS)
    assert r["means"][C3TOK]["total_score"] == pytest.approx(52 / 6 / 5)
    assert r["means"]["C1"]["total_score"] == pytest.approx(50 / 6 / 5)
    for c in RUBRIC_CRITERIA:
        assert r["means"][C3TOK][c] == pytest.approx(sum(C3TOK_SCORES[q][c] for q in QIDS) / 6)
    t = totals(MAIN)
    for s in STRATEGY_IDS:
        assert r["pairs"][pair_key(C3TOK, s)] == _ci(
            [C3TOK_SCORES[q]["total_score"] for q in QIDS], [t[s][q] for q in QIDS]
        )
    tok = r["tokens"]
    assert tok["tokens"][C3TOK] == pytest.approx(5100 / 6)
    assert tok["reference_tokens"] == pytest.approx(5150 / 6)
    assert tok["chunks"][C3TOK] == pytest.approx(36 / 6) and tok["chunks"]["C2"] == TOP_K
    assert tok["gap"] == pytest.approx((20 + 10 + 100 + 20 + 50 + 10) / 6)
    assert tok["tokens"]["C1"] == pytest.approx(sum(TOKENS["C1"].values()) / 6)


def test_c3tok_per_group_compares_top_k_with_token_matched():
    r = c3tok(C3TOK_SCORES, MAIN, CONTEXT, GROUPS, TOKENS)
    swapped = {s: MAIN[s] for s in STRATEGY_IDS} | {"C3": C3TOK_SCORES}
    expected = group_differences({f"k{TOP_K}": MAIN, C3TOK: swapped}, GROUPS, [f"k{TOP_K}", C3TOK])
    assert r["groups"] == expected
    detail = r["groups"]["difficulty"]["detail"]["comparisons"]["C3-C1"]["cells"]
    # Q1, Q3, Q5: C3 at k5 10/7/9 vs C1 10/9/10 -> -3/3 levels; token-matched 10/9/9 -> -1/3
    assert detail[f"k{TOP_K}"] == pytest.approx(-0.2) and detail[C3TOK] == pytest.approx(-0.2 / 3)


def test_c3tok_runs_in_the_block_with_generator_and_missing_run(block):
    assert block["c3tok"]["c3tok-luna"]["generator"] == LLM_MODEL
    assert block["c3tok"]["c3tok-mini"] is None  # missing run: noted, not estimated
    assert list(block["c3tok"]) == ["c3tok-luna", "c3tok-mini"]
    assert any(n.startswith("c3tok-mini:") for n in block["notes"])
    runs = inputs()["runs"] | {
        "c3tok-mini": {"scores": {"C3": C3TOK_SCORES}, "control": None, "context": CONTEXT,
                       "generator": STRESS_WEAK_MODEL, "reference": None}
    }  # fmt: skip
    b = build_runs(inputs(runs=runs))
    assert b["c3tok"]["c3tok-mini"] is None
    assert any("Vergleichszelle fehlt" in n for n in b["notes"])


# ---------------------------------------------------------------- C: second judge


def test_judge2_agreement_rows_are_those_of_agreement_llm(block):
    j = block["judge2"]
    for name in ("judge2_judge1", "judge2_human", "judge1_human"):
        paired = inputs()["paired"][name]
        assert j["agreement"][name]["rows"] == agreement.rows(paired)
        assert j["agreement"][name]["checks"] == judge_checks(paired)
    assert j["agreement"]["judge2_judge1"]["n_answers"] == 18
    assert j["agreement"]["judge2_human"]["n_answers"] == 9
    assert j["agreement"]["judge2_human"]["n_questions"] == 3


def test_judge2_strategy_views_per_rater(block):
    j = block["judge2"]
    assert set(j["strategy"]) == {"human", "judge1", "judge2"}
    assert j["strategy"]["human"]["n"] == 3 and j["strategy"]["judge2"]["n"] == 6
    t = totals(JUDGE2)
    assert j["strategy"]["judge2"]["means"]["C3"] == pytest.approx(51 / 6 / 5)
    assert j["strategy"]["judge2"]["pairs"]["C1-C3"] == _ci(
        [t["C1"][q] for q in QIDS], [t["C3"][q] for q in QIDS]
    )
    assert j["judge_vs_human"]["judge2"] == judge_strategy(totals(HUMAN), t)
    assert j["judge_vs_human"]["judge1"] == judge_strategy(totals(HUMAN), totals(MAIN))
    cells = {"human": HUMAN, "judge1": MAIN, "judge2": JUDGE2}
    assert j["groups"] == group_differences(cells, GROUPS, list(cells))


def test_judge2_rag_minus_k0_on_four_criteria(block):
    k0 = block["judge2"]["k0"]
    four = {q: sum(JUDGE2["C1"][q][c] for c in CONTROL_CRITERIA) / 4 for q in QIDS}
    k0_four = {q: sum(K0_2[q][c] for c in CONTROL_CRITERIA) / 4 for q in QIDS}
    assert k0["judge2"]["strategies"]["C1"] == _ci([four[q] for q in QIDS],
                                                   [k0_four[q] for q in QIDS])  # fmt: skip
    assert k0["judge2"]["k0_mean"] == pytest.approx(0.75)
    assert k0["judge1"]["k0_mean"] == pytest.approx(1.0)


def test_missing_judge2_run_is_none_with_a_note():
    runs = inputs()["runs"] | {"judge2-main": None}
    b = build_runs(inputs(runs=runs))
    assert b["judge2"] is None
    assert any(n.startswith("judge2-main:") for n in b["notes"])


# ---------------------------------------------------------------- E: smaller embedding


def test_embedding_block_small_against_large():
    ranked = ranked_fixture()
    total = dict.fromkeys([*STRATEGY_IDS, "K1"], 5)
    e = embedding_block(ranked, WANTED, ranked, total)
    expected = retrieval_block(ranked, WANTED, EXPLORE_KS, EXPLORE_TOKEN_BUDGETS, total)
    assert e["small"]["means"] == expected["means"] == e["large"]["means"]
    assert e["small"]["budget"] == expected["budget"]
    assert set(e["small"]["tests"]) == set(ROBUST_EMBED_METRICS)
    family = [e["small"]["tests"][m][k] for m in ROBUST_EMBED_METRICS for k in EXPLORE_KS]
    assert e["small"]["holm"]["retrieval"] == sum(t["p"] is not None for t in family)
    assert all("p_holm" in t for t in family)
    assert e["small_model"] == "text-embedding-3-small"


def test_embedding_without_the_small_ranking_keeps_the_large_and_notes_it():
    e = inputs()["embedding"] | {"small": None}
    b = build_runs(inputs(embedding=e))
    assert b["embedding"]["small"] is None and b["embedding"]["large"] is not None
    assert any("Rangliste fehlt" in n for n in b["notes"])


# ---------------------------------------------------------------- tables


def _caption(text: str) -> str:
    return re.search(r"\\caption\{([^}]*)\}", text).group(1)


def _keys(obj) -> set:
    if isinstance(obj, dict):
        return {str(k) for k in obj}.union(*(_keys(v) for v in obj.values()))
    if isinstance(obj, list | tuple):
        return set().union(*(_keys(v) for v in obj))
    return {str(obj)}


def test_runs_tables_follow_the_title_rules(block, tmp_path):
    paths = write_runs_tables(block, tmp_path)
    assert [p.name for p in paths] == RUNS_TABLE_NAMES == [
        "explore_noise.tex", "explore_c3tok.tex", "explore_judge2.tex",
        "explore_judge2_strategy.tex", "explore_embedding.tex",
    ]  # fmt: skip
    for p in paths:
        text = p.read_text(encoding="utf-8")
        assert text.startswith(r"\begin{table}"), p.name
        title = _caption(text)
        assert len(title) <= MAX_TITLE and title.endswith("(explorativ)"), p.name
        assert not set(title) & set("ÄÖÜ"), p.name
        assert f"\\source{{Eigene Darstellung.}}\n\\anmerkung{{{EXPLORATIVE}" in text, p.name
        assert "ADR" not in text, p.name
        assert CODE not in text and "Jonas" not in text and "Autor" not in text, p.name
    judge = (tmp_path / "explore_judge2.tex").read_text(encoding="utf-8")
    strategy = (tmp_path / "explore_judge2_strategy.tex").read_text(encoding="utf-8")
    for text in (judge, strategy):
        assert "manuell" in text and "Bewerter 1" in text and "Bewerter 2" in text
        assert "Richter" not in text
    assert "LLM" in strategy


def test_no_blinded_code_in_the_block(block):
    assert not any(CODE in k for k in _keys(block))


def test_tables_with_every_run_missing_show_dashes(tmp_path):
    runs = dict.fromkeys(inputs()["runs"])
    e = inputs()["embedding"] | {"small": None}
    b = build_runs(inputs(runs=runs, embedding=e, paired=dict.fromkeys(inputs()["paired"])))
    for p in write_runs_tables(b, tmp_path):
        assert DASH in p.read_text(encoding="utf-8"), p.name
    assert len([n for n in b["notes"] if "nicht abgeschlossen" in n]) == len(runs)


def test_noise_table_names_the_sources_and_the_band(block, tmp_path):
    write_runs_tables(block, tmp_path)
    text = (tmp_path / "explore_noise.tex").read_text(encoding="utf-8")
    assert "Nur Bewertung" in text and "Generierung und Bewertung" in text
    assert "Nur Generierung" in text and "Rauschband" in text and "AC2" in text
    assert "90-\\%-Intervall" in text and "KI" not in text


def test_c3tok_table_has_the_groups_and_the_token_check(block, tmp_path):
    write_runs_tables(block, tmp_path)
    text = (tmp_path / "explore_c3tok.tex").read_text(encoding="utf-8")
    assert "tokengleich" in text and "Kontext-Tokens" in text
    assert "Typ faktisch (3)" in text and "Klasse ein Abschnitt (3)" in text
    assert text.count(DASH) >= len(EXPLORE_CLASS_COMPARISONS)  # c3tok-mini missing


def test_embedding_table_lists_every_k_and_budget(block, tmp_path):
    write_runs_tables(block, tmp_path)
    text = (tmp_path / "explore_embedding.tex").read_text(encoding="utf-8")
    assert "text-embedding-3-small" in text and "text-embedding-3-large" in text
    assert f"{TOP_K} (Hauptlauf)" in text
    for b in EXPLORE_TOKEN_BUDGETS:
        assert f"{b:,}".replace(",", ".") in text


# ---------------------------------------------------------------- figures (ADR 0054)


def test_noise_reports_the_pair_differences_of_the_first_run(block):
    """`compared` is the pair difference in the first run of a comparison: the reference (second
    run) plus the change between the runs, each with its own interval."""
    for result in block["noise"].values():
        if result is None:
            continue
        for key, change in result["pairs"].items():
            compared, reference = result["compared"][key], result["reference"][key]
            assert compared["mean_diff"] == pytest.approx(
                reference["mean_diff"] + change["mean_diff"]
            )
            assert compared["low"] <= compared["mean_diff"] <= compared["high"]


def test_runs_figures_written_byte_identical(block, tmp_path):
    from explore_runs_report import RUNS_FIGURE_NAMES, write_runs_figures

    outs = []
    for run in ("a", "b"):
        paths = write_runs_figures(block, tmp_path / run, [])
        assert [p.name for p in paths] == RUNS_FIGURE_NAMES
        outs.append({p.name: p.read_bytes() for p in paths})
    assert outs[0] == outs[1]
    assert all(v.startswith(b"%PDF") for v in outs[0].values())


def test_runs_figures_with_every_run_missing_are_skipped_with_a_note(tmp_path):
    from explore_runs_report import RUNS_FIGURE_NAMES, write_runs_figures

    runs = dict.fromkeys(inputs()["runs"])
    e = inputs()["embedding"] | {"small": None}
    b = build_runs(inputs(runs=runs, embedding=e, paired=dict.fromkeys(inputs()["paired"])))
    notes: list[str] = []
    paths = write_runs_figures(b, tmp_path, notes)
    written = {p.name for p in paths}
    for name in RUNS_FIGURE_NAMES:
        assert name in written or any(name.removesuffix(".pdf") in n for n in notes), name


def test_noise_figure_takes_the_main_run_from_any_comparison(block):
    """Without the re-rating, the main-run row still comes from repeat-gen-vs-main."""
    from explore_runs_report import noise_entry

    b = block | {"noise": dict(block["noise"])}
    b["noise"][comparison_key("repeat-rate", "main")] = None
    for a, c in PAIRS:
        key = pair_key(a, c)
        main = noise_entry(b, (("repeat-rate", "main")), "reference", key)
        assert main == block["noise"][comparison_key("repeat-gen", "main")]["reference"][key]
        assert noise_entry(b, ("repeat-rate", "main"), "compared", key) is None


def test_a_skipped_runs_figure_removes_its_stale_pdf(tmp_path):
    """Rerun into an old output folder without a run's data: the figure's old PDF goes, so no
    stale result sits beside tables that report the data as missing."""
    from explore_runs_report import RUNS_FIGURE_NAMES, write_runs_figures

    for name in RUNS_FIGURE_NAMES:
        (tmp_path / name).write_bytes(b"%PDF old")
    runs = dict.fromkeys(inputs()["runs"])
    e = inputs()["embedding"] | {"small": None}
    b = build_runs(inputs(runs=runs, embedding=e, paired=dict.fromkeys(inputs()["paired"])))
    written = {p.name for p in write_runs_figures(b, tmp_path, [])}
    for name in RUNS_FIGURE_NAMES:
        assert (tmp_path / name).exists() == (name in written), name
