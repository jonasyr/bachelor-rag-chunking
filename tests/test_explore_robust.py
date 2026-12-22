"""Robustness of the exploratory analysis (ADR 0052 addendum 30.11.2026): H2 within the
questions, the judge's validity per check and per strategy, a finer answer measure; no API."""

import json
import re

import pytest
from scipy.stats import binomtest
from test_explore_report import MAX_TITLE, ranked_fixture
from test_explore_retrieval import WANTED

import stats
from config import (
    ANALYSIS_BOOTSTRAP_REPS,
    ANALYSIS_SEED,
    EXPLORE_TOST_LEVEL,
    REPORT_DECIMALS,
    STRATEGY_IDS,
    TOP_K,
)
from explore_classes import judge_effect
from explore_report import EXPLORATIVE, PAIRS
from explore_retrieval import curves
from explore_robust import (
    build_robustness,
    finer,
    h2_within,
    judge_checks,
    judge_strategy,
)
from explore_robust_report import ROBUST_TABLE_NAMES, write_robust_tables
from report_tables import DASH, fmt_de
from scoring_rules import CHECKS

QIDS = sorted(WANTED)  # Q1, Q2, Q3
CELLS = ["luna-k1", "luna-k3", "luna-k5", "mini-k1", "mini-k3", "mini-k5"]


def _keys(obj) -> set:
    """Every dict key inside ``obj``."""
    if isinstance(obj, dict):
        return set(obj).union(*(_keys(v) for v in obj.values()))
    if isinstance(obj, list):
        return set().union(*(_keys(v) for v in obj))
    return set()


# ---------------------------------------------------------------- H2 within the questions


def test_h2_within_sign_table_and_shares():
    retrieval = {
        "C1": {"Q1": 1.0, "Q2": 0.5, "Q3": 0.0},
        "C2": {"Q1": 0.5, "Q2": 0.5, "Q3": 1.0},
        "C3": {"Q1": 0.0, "Q2": 1.0, "Q3": 1.0},
    }
    answers = {
        "C1": {"Q1": 2.0, "Q2": 1.6, "Q3": 1.0},
        "C2": {"Q1": 1.8, "Q2": 1.4, "Q3": 1.0},
        "C3": {"Q1": 2.0, "Q2": 1.8, "Q3": 1.6},
    }
    h = h2_within(retrieval, answers)
    # C1-C2: Q1 (+0.5, +0.2) follows, Q2 (0, +0.2), Q3 (-1, 0) same answer
    # C1-C3: Q1 (+1, 0) same, Q2 (-0.5, -0.2) follows, Q3 (-1, -0.6) follows
    # C2-C3: Q1 (+0.5, -0.2) opposite, Q2 (-0.5, -0.4) follows, Q3 (0, -0.6)
    c12 = h["pairs"]["C1-C2"]
    assert c12["differences"]["Q1"] == {"recall": pytest.approx(0.5), "total": pytest.approx(0.2)}
    assert c12["signs"]["+"]["+"] == 1 and c12["signs"]["0"]["+"] == 1
    assert c12["signs"]["-"]["0"] == 1
    assert (c12["follows"], c12["same_answer"], c12["opposite"], c12["differing"]) == (1, 1, 0, 2)
    assert h["n_pairs"] == 9
    assert h["differing"] == 7
    assert (h["follows"], h["same_answer"], h["opposite"]) == (4, 2, 1)
    assert h["shares"] == {
        "follows": pytest.approx(4 / 7),
        "same_answer": pytest.approx(2 / 7),
        "opposite": pytest.approx(1 / 7),
    }
    total = sum(n for row in h["signs"].values() for n in row.values())
    assert total == 9 and list(h["signs"]) == ["-", "0", "+"]
    assert list(h["signs"]["-"]) == ["-", "0", "+"]
    # rho: Spearman of the nine pooled differences, descriptive: no p anywhere
    dr = [retrieval[a][q] - retrieval[b][q] for a, b in PAIRS for q in QIDS]
    dt = [answers[a][q] - answers[b][q] for a, b in PAIRS for q in QIDS]
    assert h["rho"] == pytest.approx(stats.spearman(dr, dt)["rho"])
    assert "p" not in _keys(h)


def test_h2_within_float_noise_is_a_tie():
    retrieval = {s: {"Q1": 0.1 + 0.2, "Q2": 0.3} for s in STRATEGY_IDS}
    retrieval["C3"] = {"Q1": 0.3, "Q2": 1.0}
    answers = {s: {"Q1": 1.6 - 1.4, "Q2": 0.2} for s in STRATEGY_IDS}
    h = h2_within(retrieval, answers)
    assert h["pairs"]["C1-C2"]["signs"]["0"]["0"] == 2
    assert h["pairs"]["C1-C3"]["signs"]["0"]["0"] == 1


def test_h2_within_no_retrieval_difference_shares_none():
    retrieval = {s: dict.fromkeys(QIDS, 0.5) for s in STRATEGY_IDS}
    answers = {"C1": dict.fromkeys(QIDS, 1.0), "C2": dict.fromkeys(QIDS, 2.0),
               "C3": dict.fromkeys(QIDS, 1.5)}  # fmt: skip
    h = h2_within(retrieval, answers)
    assert h["differing"] == 0
    assert h["shares"] == {"follows": None, "same_answer": None, "opposite": None}
    assert h["rho"] is None  # constant retrieval differences: undefined, not 0
    assert h["pairs"]["C1-C2"]["shares"]["follows"] is None


def test_h2_within_uses_only_questions_with_both_values():
    retrieval = {s: {"Q1": 1.0, "Q2": 0.0} for s in STRATEGY_IDS}
    answers = {s: {"Q1": 1.0} for s in STRATEGY_IDS}
    h = h2_within(retrieval, answers)
    assert list(h["pairs"]["C1-C2"]["differences"]) == ["Q1"]
    assert h["n_pairs"] == len(PAIRS)


# ---------------------------------------------------------------- judge validity per check


def _pair(qid: str, human: dict, llm: dict, points: list[tuple[str, str]]) -> dict:
    base = {"declines": "no", "core_wrong": "no", "other_error": "no", "grounded": "all",
            "hallucination": "none", "answers_question": "yes", "direct": "yes",
            "wordy": "no"}  # fmt: skip
    h, m = base | human, base | llm
    return {
        "code": f"SECRET-{qid}",
        "question_id": qid,
        "checks": {c: (h[c], m[c]) for c in CHECKS},
        "points": points,
        "criteria": {},
    }


PAIRED = [
    _pair("Q1", {"core_wrong": "yes", "grounded": "some"}, {"core_wrong": "yes"},
          [("covered", "covered"), ("missing", "missing")]),
    _pair("Q2", {"grounded": "none"}, {"grounded": "some", "hallucination": "minor"},
          [("missing", "covered")]),
    _pair("Q3", {"hallucination": "substantive"}, {"core_wrong": "yes", "wordy": "yes"},
          [("covered", "missing"), ("covered", "covered")]),
]  # fmt: skip


def test_judge_checks_two_by_two_on_the_critical_event():
    j = judge_checks(PAIRED)
    assert j["n_answers"] == 3
    assert list(j["checks"]) == list(CHECKS)
    core = j["checks"]["core_wrong"]
    assert (core["both"], core["human_only"], core["llm_only"], core["neither"]) == (1, 0, 1, 1)
    assert core["positive_agreement"] == pytest.approx(2 * 1 / (1 + 2))
    # grounded: event "not all" (some and none count); Q1 human some/LLM all, Q2 none/some
    grounded = j["checks"]["grounded"]
    assert (grounded["both"], grounded["human_only"], grounded["llm_only"]) == (1, 1, 0)
    assert grounded["neither"] == 1
    # hallucination: event "not none"; Q2 LLM minor only, Q3 human substantive only
    hall = j["checks"]["hallucination"]
    assert (hall["both"], hall["human_only"], hall["llm_only"], hall["neither"]) == (0, 1, 1, 1)
    assert hall["positive_agreement"] == 0.0  # both rated it, never together: 0, defined
    # key points pooled, event "missing": (c,c) (m,m) (m,c) (c,m) (c,c)
    pts = j["points"]
    assert (pts["both"], pts["human_only"], pts["llm_only"], pts["neither"]) == (1, 1, 1, 2)
    assert pts["n"] == 5
    assert pts["positive_agreement"] == pytest.approx(2 / 4)


def test_judge_checks_never_yes_is_none_not_zero():
    j = judge_checks(PAIRED)
    declines = j["checks"]["declines"]
    assert (declines["both"], declines["neither"]) == (0, 3)
    assert declines["positive_agreement"] is None


def test_judge_checks_carries_no_code():
    assert "SECRET" not in json.dumps(judge_checks(PAIRED))


# ---------------------------------------------------------------- judge validity per strategy

HUMAN = {
    "C1": {"Q1": 2.0, "Q2": 1.0},
    "C2": {"Q1": 1.4, "Q2": 1.6},
    "C3": {"Q1": 1.0, "Q2": 1.2},
}
LLM_ALL = {
    "C1": {"Q1": 2.0, "Q2": 1.2, "Q3": 1.8},
    "C2": {"Q1": 1.6, "Q2": 1.6, "Q3": 1.8},
    "C3": {"Q1": 1.4, "Q2": 1.6, "Q3": 2.0},
}


def test_judge_strategy_per_strategy_and_pair():
    j = judge_strategy(HUMAN, LLM_ALL)
    assert j["n_questions"] == 2
    for s in STRATEGY_IDS:
        expected = stats.mean_diff_ci(
            [LLM_ALL[s][q] for q in ("Q1", "Q2")], [HUMAN[s][q] for q in ("Q1", "Q2")],
            ANALYSIS_BOOTSTRAP_REPS, EXPLORE_TOST_LEVEL, ANALYSIS_SEED,
        )  # fmt: skip
        assert j["strategies"][s] == expected
    assert j["pairs"] == judge_effect(HUMAN, LLM_ALL, PAIRS)
    assert list(j["pairs"]) == ["C1-C2", "C1-C3", "C2-C3"]
    # C3 rated 0.4 more favourably by the LLM on both questions, C1 0.1 on average
    assert j["strategies"]["C3"]["mean_diff"] == pytest.approx(0.4)
    assert j["pairs"]["C1-C3"]["mean_diff"] == pytest.approx(0.1 - 0.4)


def test_judge_strategy_none_without_a_set():
    assert judge_strategy(None, LLM_ALL) is None
    assert judge_strategy(HUMAN, None) is None


# ---------------------------------------------------------------- finer answer measure


def _row(points: list[str], declines: str = "no") -> dict:
    return {"code": "SECRET", "points": points, "declines": declines}


def test_finer_coverage_declines_and_sign_test():
    checks = {
        ("Q1", "C1"): _row(["covered", "covered"]),
        ("Q2", "C1"): _row(["covered", "missing", "missing", "missing"]),
        ("Q3", "C1"): _row(["missing"], declines="yes"),
        ("Q1", "C2"): _row(["covered", "missing"]),
        ("Q2", "C2"): _row(["covered", "covered", "covered", "covered"]),
        ("Q3", "C2"): _row(["covered"]),
        ("Q1", "C3"): _row(["missing", "missing"], declines="yes"),
        ("Q2", "C3"): _row(["missing", "missing", "missing", "missing"], declines="yes"),
        ("Q3", "C3"): _row(["missing"]),
    }
    scores = {
        "C1": {"Q1": 2.0, "Q2": 1.0, "Q3": 1.0},
        "C2": {"Q1": 1.0, "Q2": 1.0, "Q3": 2.0},
        "C3": {"Q1": 0.8, "Q2": 0.6, "Q3": 0.4},
    }
    f = finer(checks, scores)
    c1 = f["strategies"]["C1"]
    assert c1["coverage"] == pytest.approx((1.0 + 0.25 + 0.0) / 3)
    assert c1["declines"] == 1 and c1["decline_rate"] == pytest.approx(1 / 3) and c1["n"] == 3
    assert f["strategies"]["C3"]["coverage"] == pytest.approx(0.0)
    assert f["strategies"]["C3"]["decline_rate"] == pytest.approx(2 / 3)
    # C1-C2: Q1 win, Q2 tie (left out), Q3 loss
    s12 = f["pairs"]["C1-C2"]
    assert (s12["wins"], s12["losses"], s12["ties"], s12["n"]) == (1, 1, 1, 2)
    assert s12["p"] == pytest.approx(binomtest(1, 2, 0.5, alternative="two-sided").pvalue)
    s13 = f["pairs"]["C1-C3"]
    assert (s13["wins"], s13["losses"]) == (3, 0)
    assert s13["p"] == pytest.approx(0.25)


def test_finer_declined_answer_counts_zero_even_with_covered_marks():
    """A declined answer covers nothing: it counts 0, whatever its marks say."""
    checks = {(q, s): _row(["covered"]) for q in ("Q1",) for s in STRATEGY_IDS}
    checks[("Q1", "C1")] = _row(["covered"], declines="yes")
    scores = {s: {"Q1": 1.0} for s in STRATEGY_IDS}
    f = finer(checks, scores)
    assert f["strategies"]["C1"]["coverage"] == 0.0
    assert f["strategies"]["C2"]["coverage"] == 1.0


def test_finer_all_tied_has_no_p():
    checks = {(q, s): _row(["covered"]) for q in QIDS for s in STRATEGY_IDS}
    scores = {s: dict.fromkeys(QIDS, 1.4) for s in STRATEGY_IDS}
    f = finer(checks, scores)
    assert f["pairs"]["C1-C2"] == {"wins": 0, "losses": 0, "ties": 3, "n": 0, "p": None}


# ---------------------------------------------------------------- the robustness block


def _checks_all(qids, code_prefix: str) -> dict:
    return {
        (q, s): {"code": f"{code_prefix}{q}{s}", "points": ["covered", "missing"],
                 "declines": "no"}
        for q in qids for s in STRATEGY_IDS
    }  # fmt: skip


def _cell(shift: float) -> dict:
    return {
        s: {q: {"total_score": round(1.0 + shift * i + 0.2 * j, 1)} for j, q in enumerate(QIDS)}
        for i, s in enumerate(STRATEGY_IDS)
    }


def robust_inputs(**changes) -> dict:
    mixed = {
        "C1": {"Q1": 2.0, "Q2": 1.6, "Q3": 1.8},
        "C2": {"Q1": 2.0, "Q2": 1.8, "Q3": 1.4},
        "C3": {"Q1": 1.2, "Q2": 1.6, "Q3": 2.0},
    }
    llm = {s: {q: v + 0.2 * (s == "C3") for q, v in by_q.items()} for s, by_q in mixed.items()}
    inputs = {
        "ranked": ranked_fixture(),
        "wanted": WANTED,
        "scores": {"hybrid": mixed, "llm": llm},
        "human": {s: {q: v for q, v in by_q.items() if q != "Q3"} for s, by_q in mixed.items()},
        "checks": _checks_all(QIDS, "MIXEDCODE"),
        "checks_llm": _checks_all(QIDS, "LLMCODE"),
        "paired": PAIRED,
        "answers": {c: _cell(0.2 * (i % 3)) for i, c in enumerate(CELLS)},
        "generators": {"luna": "gpt-luna", "mini": "gpt-mini"},
        "sources": {"main": {"scores": "data/evaluation/scores.csv"}},
        "notes": ["Hinweis aus dem Laden"],
    }
    return inputs | changes


@pytest.fixture(scope="module")
def robust_block():
    return build_robustness(robust_inputs())


def test_block_label_keys_and_sources(robust_block):
    b = robust_block
    assert b["label"] == "explorativ"
    assert {"h2_within", "judge_checks", "judge_strategy", "finer", "sources", "notes"} <= set(b)
    assert b["notes"][0] == "Hinweis aus dem Laden"
    assert b["sources"] == {"main": {"scores": "data/evaluation/scores.csv"}}
    assert list(b["finer"]) == ["hybrid", "llm"]
    assert b["finer"]["llm"]["strategies"]["C1"]["coverage"] == pytest.approx(0.5)


def test_block_h2_mixed_at_main_k_and_cells_at_their_k(robust_block):
    h2 = robust_block["h2_within"]
    by_k = curves(ranked_fixture(), WANTED, (1, 3, TOP_K))
    recall = {
        k: {s: dict(zip(QIDS, by_k[s][k]["recall"], strict=True)) for s in STRATEGY_IDS}
        for k in (1, 3, TOP_K)
    }
    mixed = robust_inputs()["scores"]["hybrid"]
    assert h2["mixed"] == h2_within(recall[TOP_K], mixed) | {"k": TOP_K}
    assert list(h2["cells"]) == CELLS
    cell = robust_inputs()["answers"]["mini-k3"]
    totals = {s: {q: r["total_score"] for q, r in rows.items()} for s, rows in cell.items()}
    assert h2["cells"]["mini-k3"] == h2_within(recall[3], totals) | {"k": 3}


def test_block_missing_cell_is_none_and_noted():
    answers = robust_inputs()["answers"] | {"mini-k3": None}
    b = build_robustness(robust_inputs(answers=answers))
    assert b["h2_within"]["cells"]["mini-k3"] is None
    assert any(n.startswith("mini-k3") for n in b["notes"])
    assert b["h2_within"]["cells"]["luna-k1"] is not None


def test_block_without_llm_checks_leaves_llm_parts_empty():
    b = build_robustness(robust_inputs(checks_llm=None))
    assert b["finer"]["llm"] is None
    assert any("Sprachmodell" in n and "Kernpunkte" in n for n in b["notes"])
    assert b["finer"]["hybrid"] is not None


def test_block_with_incomplete_llm_checks_leaves_llm_parts_empty():
    partial = dict(list(_checks_all(QIDS, "LLMCODE").items())[:-1])
    b = build_robustness(robust_inputs(checks_llm=partial))
    assert b["finer"]["llm"] is None
    assert any("unvollständig" in n for n in b["notes"])


def test_block_without_llm_scores_or_rating():
    scores = {"hybrid": robust_inputs()["scores"]["hybrid"], "llm": None}
    b = build_robustness(robust_inputs(scores=scores, paired=None, human=None))
    assert b["finer"]["llm"] is None
    assert b["judge_checks"] is None and b["judge_strategy"] is None
    assert len(b["notes"]) >= 3


def test_block_never_carries_a_code(robust_block):
    text = json.dumps(robust_block)
    for code in ("SECRET", "MIXEDCODE", "LLMCODE"):
        assert code not in text


def test_block_is_deterministic():
    assert json.dumps(build_robustness(robust_inputs())) == json.dumps(
        build_robustness(robust_inputs())
    )


# ---------------------------------------------------------------- tables (Task 6)


def _caption(text: str) -> str:
    return re.search(r"\\caption\{([^}]*)\}", text).group(1)


def _source(text: str) -> str:
    """The source line and the note after it, as one text."""
    source = re.search(r"\\source\{(.*)\}", text).group(1)
    note = re.search(r"\\anmerkung\{(.*)\}", text)
    return source + (f" {note.group(1)}" if note else "")


def test_robust_tables_written_with_title_rules(robust_block, tmp_path):
    paths = write_robust_tables(robust_block, tmp_path)
    assert [p.name for p in paths] == ROBUST_TABLE_NAMES == [
        "explore_h2_within.tex", "explore_judge_checks.tex", "explore_judge_strategy.tex",
        "explore_finer.tex",
    ]  # fmt: skip
    titles = []
    for p in paths:
        text = p.read_text(encoding="utf-8")
        assert text.startswith(r"\begin{table}"), p.name
        title = _caption(text)
        titles.append(title)
        assert len(title) <= MAX_TITLE and title.endswith("(explorativ)"), p.name
        assert not set(title) & set("ÄÖÜ"), p.name
        assert _source(text).startswith(f"Eigene Darstellung. {EXPLORATIVE}"), p.name
        assert "Jonas" not in text and "Autor" not in text, p.name
        for code in ("SECRET", "MIXEDCODE", "LLMCODE"):
            assert code not in text, p.name
    assert titles == [
        "Retrieval und Antwort innerhalb der Fragen (explorativ)",
        "Prüffragen: manuelle Bewertung und LLM (explorativ)",
        "Bewerter und Strategie (explorativ)",
        "Kernpunkte, Ablehnungen und Vorzeichentest (explorativ)",
    ]


def test_robust_tables_state_their_rules(robust_block, tmp_path):
    write_robust_tables(robust_block, tmp_path)
    h2 = _source((tmp_path / "explore_h2_within.tex").read_text(encoding="utf-8"))
    assert "Nenner" in h2 and "ohne p" in h2
    checks = (tmp_path / "explore_judge_checks.tex").read_text(encoding="utf-8")
    assert "manuell" in checks and "LLM" in checks
    assert "verdichtet" in _source(checks) and "Positivübereinstimmung" in _source(checks)
    finer_text = _source((tmp_path / "explore_finer.tex").read_text(encoding="utf-8"))
    assert "Ablehnung" in finer_text and "Vorzeichentest" in finer_text


def test_robust_tables_show_the_numbers(robust_block, tmp_path):
    write_robust_tables(robust_block, tmp_path)
    checks = (tmp_path / "explore_judge_checks.tex").read_text(encoding="utf-8")
    core = robust_block["judge_checks"]["checks"]["core_wrong"]
    assert fmt_de(core["positive_agreement"], REPORT_DECIMALS) in checks
    strategy = (tmp_path / "explore_judge_strategy.tex").read_text(encoding="utf-8")
    c3 = robust_block["judge_strategy"]["strategies"]["C3"]
    assert fmt_de(c3["mean_diff"], REPORT_DECIMALS) in strategy
    finer_tex = (tmp_path / "explore_finer.tex").read_text(encoding="utf-8")
    assert "Gemischter Satz" in finer_tex and "Nur LLM" in finer_tex


def test_robust_tables_byte_identical_on_rerun(robust_block, tmp_path):
    outs = [
        {p.name: p.read_bytes() for p in write_robust_tables(robust_block, tmp_path / run)}
        for run in ("a", "b")
    ]
    assert outs[0] == outs[1]


def test_robust_tables_missing_parts_print_dashes(tmp_path):
    answers = robust_inputs()["answers"] | {"mini-k3": None}
    scores = {"hybrid": robust_inputs()["scores"]["hybrid"], "llm": None}
    block = build_robustness(
        robust_inputs(answers=answers, scores=scores, checks_llm=None, paired=None, human=None)
    )
    write_robust_tables(block, tmp_path)
    h2 = (tmp_path / "explore_h2_within.tex").read_text(encoding="utf-8").splitlines()
    empty = [r for r in h2 if r.startswith("k = 3") and r.count(DASH) == 14]
    assert len(empty) == 1  # mini-k3 only
    checks = (tmp_path / "explore_judge_checks.tex").read_text(encoding="utf-8")
    assert sum(r.count(DASH) >= 6 for r in checks.splitlines()) == len(CHECKS) + 1
    strategy = (tmp_path / "explore_judge_strategy.tex").read_text(encoding="utf-8")
    assert sum(r.count(DASH) == 3 for r in strategy.splitlines()) == len(STRATEGY_IDS) + 3
    finer_tex = (tmp_path / "explore_finer.tex").read_text(encoding="utf-8")
    llm_part = finer_tex.split("Nur LLM")[1]
    assert llm_part.count(DASH) >= 6 and "Gemischter Satz" in finer_tex


# ---------------------------------------------------------------- review fixes (width, wording)

# headers of explore_judge_checks.tex that fit the 17 cm text width of iupaper.cls (compiled with
# lualatex: no overfull hbox); the earlier long forms with "Sprachmodell" ran 49 pt into the margin
JUDGE_CHECK_HEADER = r"Prüffrage & Ereignis & beide & nur manuell & nur LLM & keiner & PÜ & n \\"


def test_judge_check_table_uses_the_short_headers(robust_block, tmp_path):
    write_robust_tables(robust_block, tmp_path)
    text = (tmp_path / "explore_judge_checks.tex").read_text(encoding="utf-8")
    assert JUDGE_CHECK_HEADER in text.splitlines()
    source = _source(text)
    for short in ("PÜ: Positivübereinstimmung", "laut manueller Bewertung"):
        assert short in source


def test_judge_check_events_are_german():
    j = judge_checks(PAIRED)
    events = {c: j["checks"][c]["event"] for c in CHECKS}
    assert events["grounded"] == "nicht voll belegt"
    assert events["hallucination"] == "vorhanden"
    assert events["declines"] == "ja"
    assert j["points"]["event"] == "fehlt"


def test_notes_name_the_raters_as_the_tables_do():
    scores = {"hybrid": robust_inputs()["scores"]["hybrid"], "llm": None}
    b = build_robustness(robust_inputs(scores=scores, paired=None, human=None))
    assert not any("Autor" in n for n in b["notes"])
    assert any("Mensch" in n for n in b["notes"])
