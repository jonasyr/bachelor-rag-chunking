"""Exploratory tables, figures and explore.json of the re-analysis (ADR 0052); no API."""

import ast
import hashlib
import json
import re
from pathlib import Path

import pytest
from test_explore_retrieval import WANTED, chunks_for

import explore
import explore_report
import explore_sets
import hybrid
import run_log
import stats
from atomic_csv import read_csv, write_csv
from config import (
    ANALYSIS_BOOTSTRAP_REPS,
    ANALYSIS_CI_LEVEL,
    ANALYSIS_SEED,
    CONTROL_CRITERIA,
    EXPLORE_BUDGET_RULES,
    EXPLORE_TOST_LEVEL,
    EXPLORE_TOST_MARGINS,
    GENERATION_RUNS_FILE,
    LLM_MODEL,
    LLM_RATER_MODEL,
    LLM_RATER_SCORES_FILE,
    PILOT_RUNS_FILE_NAME,
    RAGAS_JUDGE_MODEL,
    RAGAS_METRICS,
    RAGAS_SCORES_FILE,
    ROOT,
    RUBRIC_CRITERIA,
    SCORES_CONTROL_FILE,
    SCORES_FILE,
    STRATEGY_IDS,
    STRESS_PREFLIGHT_FILE,
    STRESS_TOP_KS,
    STRESS_WEAK_MODEL,
    TOP_K,
)
from control_k0 import CONTROL_SCORES_HEADER
from evaluate_answers import HYBRID_SCORES_HEADER, SCORES_HEADER
from explore_report import (
    BUDGET_RULE_LABELS,
    FIGURE_NAMES,
    P_VALUES,
    STRESS_FIGURE_NAMES,
    STRESS_TABLE_NAMES,
    TABLE_NAMES,
    build_reanalysis,
    first_relevant_rank,
    holm_family,
    write_figures,
    write_json,
    write_stress_figures,
    write_tables,
)
from explore_stats import paired, tost, win_loss
from ragas_eval import RAGAS_HEADER
from report_tables import DASH
from run_log import append_step_run

QIDS = sorted(WANTED)  # Q1, Q2, Q3
KEYS = [*STRATEGY_IDS, "K1"]
# a fixed permutation of the five chunks per (question, strategy): every ranking is complete
ORDERS = {
    "C1": {"Q1": [0, 1, 2, 3, 4], "Q2": [2, 3, 4, 1, 0], "Q3": [3, 4, 0, 1, 2]},
    "C2": {"Q1": [1, 0, 2, 3, 4], "Q2": [3, 2, 4, 0, 1], "Q3": [0, 3, 4, 1, 2]},
    "C3": {"Q1": [3, 0, 1, 2, 4], "Q2": [0, 2, 1, 3, 4], "Q3": [0, 1, 2, 3, 4]},
    "K1": {"Q1": [4, 3, 0, 1, 2], "Q2": [1, 2, 0, 3, 4], "Q3": [4, 0, 1, 2, 3]},
}
HYBRID = {
    "C1": {"Q1": 2.0, "Q2": 1.6, "Q3": 1.8},
    "C2": {"Q1": 2.0, "Q2": 1.8, "Q3": 1.4},
    "C3": {"Q1": 1.2, "Q2": 1.6, "Q3": 2.0},
}
LLM = {
    "C1": {"Q1": 2.0, "Q2": 1.8, "Q3": 1.8},
    "C2": {"Q1": 1.8, "Q2": 1.8, "Q3": 1.6},
    "C3": {"Q1": 1.4, "Q2": 1.6, "Q3": 2.0},
}


def ranked_fixture():
    ranked = {}
    for key in KEYS:
        chunks = chunks_for(key)
        for q in QIDS:
            ranked[(q, key)] = [chunks[i] for i in ORDERS[key][q]]
    return ranked


# context tokens of the top-5 per question (main rule): C3 a fifth shorter than C1
TOKENS = {
    "C1": {"Q1": 1000, "Q2": 1200, "Q3": 800},
    "C2": {"Q1": 1100, "Q2": 1100, "Q3": 900},
    "C3": {"Q1": 800, "Q2": 960, "Q3": 640},
}


@pytest.fixture
def block():
    total = dict.fromkeys(KEYS, 5)
    return build_reanalysis(
        ranked_fixture(), WANTED, total, {"hybrid": HYBRID, "llm": LLM}, tokens=TOKENS,
        similarity=SIMILARITY, threshold=THRESHOLD,
    )  # fmt: skip


# the threshold table's input as explore_retrieval.threshold_block shapes it (C3 missing)
THRESHOLD = {
    "label": "explorativ", "k": 5, "many": 10,
    "strategies": {
        s: {
            "auc": {"per_question": {}, "mean": 0.9, "median": 0.95, "n": 3, "pooled": 0.8},
            "best_relevant": {"min": 0.31, "median": 0.5, "max": 0.66},
            "at_k": {"min": 0.34, "median": 0.46, "max": 0.58},
            "threshold": 0.46,
            "chunks_at_threshold": {"per_question": {}, "zero": 4, "many": 11, "min": 0, "max": 73},
        }
        for s in ("C1", "C2")
    },
}  # fmt: skip


# the similarity figure's input as explore_retrieval.similarity_block shapes it (one example each)
SIMILARITY = {
    "label": "explorativ", "pair": ["C1", "C3"], "depth": 4, "k": 2,
    "examples": [
        {"question_id": "Q1", "lead": "C1", "curves": {
            "C1": {"scores": [0.6, 0.5, 0.45, 0.4], "relevant": [True, False, False, False],
                   "first_relevant": 1},
            "C3": {"scores": [0.55, 0.5, 0.48, 0.41], "relevant": [False, False, True, False],
                   "first_relevant": 3},
        }},
        {"question_id": "Q3", "lead": "C3", "curves": {
            "C1": {"scores": [0.4, 0.38, 0.37, 0.36], "relevant": [False, False, False, False],
                   "first_relevant": None},
            "C3": {"scores": [0.5, 0.45, 0.4, 0.39], "relevant": [True, True, False, False],
                   "first_relevant": 1},
        }},
    ],
}  # fmt: skip


def test_first_relevant_rank():
    ranks = first_relevant_rank(ranked_fixture(), WANTED)
    # C1/Q3: a D002 chunk first, relevant for D002#c at rank 1
    assert ranks["C1"]["Q3"] == 1
    # C3/Q1: a D002 chunk first, then the D001 chunk 0-50 -> rank 2
    assert ranks["C3"]["Q1"] == 2
    # K1/Q1: both D002 chunks first -> the D001 chunk 0-50 at rank 3
    assert ranks["K1"]["Q1"] == 3


def test_first_relevant_rank_none_without_relevant_chunk():
    ranked = {("Q3", "C1"): chunks_for("C1")[:3]}  # D001 only
    assert first_relevant_rank(ranked, WANTED) == {"C1": {"Q3": None}}


def test_block_equivalence_and_winloss_use_paired_values(block):
    for name, scores in (("hybrid", HYBRID), ("llm", LLM)):
        pair = block["answers"][name]["pairs"]["C1-C3"]
        a, b = paired(scores["C1"], scores["C3"])
        expected = tost(a, b, EXPLORE_TOST_MARGINS, EXPLORE_TOST_LEVEL)
        assert pair["tost"] == expected
        assert pair["win_loss"] == win_loss(a, b)
        assert pair["min_detectable"]["single"] > 0
        assert pair["min_detectable"]["bonferroni"] > pair["min_detectable"]["single"]
    assert set(block["answers"]["hybrid"]["pairs"]) == {"C1-C2", "C1-C3", "C2-C3"}


def test_cases_carry_rank_and_recall(block):
    cases = block["cases"]
    assert cases[0]["question_id"] == "Q1"  # range 0,8 (C3 1,2), then Q3 with 0,6
    assert cases[0]["first_rank"] == {"C1": 1, "C2": 1, "C3": 2}
    assert set(cases[0]["recall"]) == set(STRATEGY_IDS)


def test_missing_llm_set_is_noted():
    total = dict.fromkeys(KEYS, 5)
    block = build_reanalysis(ranked_fixture(), WANTED, total, {"hybrid": HYBRID, "llm": None})
    assert "llm" not in block["answers"]
    assert any("Nur LLM" in n for n in block["notes"])
    assert block["label"] == "explorativ"


def test_tables_written_and_labelled_explorativ(block, tmp_path):
    paths = write_tables(block, tmp_path)
    assert sorted(p.name for p in paths) == sorted(TABLE_NAMES)
    for p in paths:
        text = p.read_text(encoding="utf-8")
        assert "explorativ" in text, p.name
        assert text.startswith(r"\begin{table}")


# The longest title that still fits one line of the thesis' list of tables is about 87
# characters; a wrapped entry fails PaperLab's `links` check (its last word lands on no page).
MAX_TITLE = 80


def test_table_titles_fit_one_line_of_the_list(block, tmp_path):
    for p in write_tables(block, tmp_path):
        title = re.search(r"\\caption\{([^}]*)\}", p.read_text(encoding="utf-8")).group(1)
        assert len(title) <= MAX_TITLE, (p.name, len(title))
        assert title.endswith("(explorativ)"), p.name
        # the dots of a capital umlaut lift the caption's ink above the cap height, which
        # PaperLab's `gleitumfeld` reads as a float-to-float gap 1.5 bp too small
        assert not set(title) & set("ÄÖÜ"), p.name


def test_equivalence_table_has_both_score_sets(block, tmp_path):
    write_tables(block, tmp_path)
    text = (tmp_path / "explore_equivalence.tex").read_text(encoding="utf-8")
    assert "Gemischter Satz" in text and "Nur LLM" in text
    assert "gleichwertig" in text
    assert "kleinste Grenze" in text and "Rubrikstufe" in text and "abgerundet" in text
    assert "genau auf der Grenze" in text


def test_shown_margin_agrees_with_the_equivalence_columns(block, tmp_path):
    """In every row: the pair is equivalent at m exactly when the shown smallest margin is
    strictly below m, and the shown value is the one in the table row."""
    write_tables(block, tmp_path)
    lines = (tmp_path / "explore_equivalence.tex").read_text(encoding="utf-8").splitlines()
    for name, answers in block["answers"].items():
        for pair, values in answers["pairs"].items():
            t = values["tost"]
            text = explore_report._from(t["smallest_margin"])
            shown = float(text.lstrip("±").replace(",", "."))
            for m in EXPLORE_TOST_MARGINS:
                assert (shown < m) == t["equivalent"][m], (name, pair, m)
            a, b = pair.split("-")
            cells = [
                c.strip()
                for line in lines
                if line.startswith(f"{a} − {b} ")
                for c in line.split("&")
            ]
            assert text in cells
    # the fixture's tie: LLM C1-C2 has an upper bound of exactly 0.2 (3/15)
    t = block["answers"]["llm"]["pairs"]["C1-C2"]["tost"]
    assert t["smallest_margin"] == 0.2
    assert t["equivalent"][min(EXPLORE_TOST_MARGINS)] is False


def test_block_has_both_budget_rules(block):
    r = block["retrieval"]
    assert list(r["budget_rules"]) == list(EXPLORE_BUDGET_RULES)
    # the old keys keep the "whole" values
    assert r["budget_rules"]["whole"]["means"] == r["budget"]
    for b in r["budgets"]:
        whole = r["budget_rules"]["whole"]["friedman"][b]
        assert {k: whole[k] for k in r["friedman_budget"][b]} == r["friedman_budget"][b]
        # cutting the last chunk only adds tokens: recall never drops
        for s in KEYS:
            assert r["budget_rules"]["truncate"]["means"][s][b] >= r["budget"][s][b]
    assert set(r["first_over_budget"]) == set(KEYS)
    assert set(r["first_over_budget"]["C1"]) == set(r["budgets"])


def test_budget_table_shows_both_rules(block, tmp_path):
    write_tables(block, tmp_path)
    text = (tmp_path / "explore_budget.tex").read_text(encoding="utf-8")
    for label in BUDGET_RULE_LABELS.values():
        assert label in text
    assert "erste Chunk" in text and "über dem Budget" in text


def test_holm_family_adjusts_testable_entries_only():
    entries = [{"p": 0.01}, {"p": None}, {"p": 0.04}, {"kendalls_w": None}, {"p": 0.03}]
    assert holm_family(entries) == 3
    assert [e["p_holm"] for e in entries] == pytest.approx([0.03, None, 0.06, None, 0.06])
    assert holm_family([{"p": None}]) == 0


def _check_family(entries: list[dict], size: int) -> None:
    """p_holm is Holm over the testable entries (input order kept), >= p, <= 1, monotone in
    the order of p, None for the untestable."""
    testable = [e for e in entries if e.get("p") is not None]
    assert len(testable) == size
    expected = stats.holm({str(i): e["p"] for i, e in enumerate(testable)})
    assert [e["p_holm"] for e in testable] == [expected[str(i)] for i in range(len(testable))]
    for e in entries:
        if e.get("p") is None:
            assert e["p_holm"] is None
        else:
            assert e["p"] <= e["p_holm"] <= 1
    ordered = [e["p_holm"] for e in sorted(testable, key=lambda e: e["p"])]
    assert ordered == sorted(ordered)


def test_reanalysis_holm_families(block):
    r = block["retrieval"]
    assert block["p_values"] == P_VALUES == "unkorrigiert; Holm je Familie in p_holm"
    tests = [r["tests"][m][k] for m in r["tests"] for k in r["ks"]]
    assert len(tests) == 4 * len(r["ks"])
    _check_family(tests, r["holm"]["retrieval"])
    for k in r["ks"]:
        assert r["friedman"][k]["p_holm"] == r["tests"]["recall"][k]["p_holm"]
    for rule, values in r["budget_rules"].items():
        _check_family([values["friedman"][b] for b in r["budgets"]], r["holm"]["budget"][rule])
    for b in r["budgets"]:
        assert (
            r["friedman_budget"][b]["p_holm"] == r["budget_rules"]["whole"]["friedman"][b]["p_holm"]
        )


def test_reanalysis_tables_show_holm(block, tmp_path):
    write_tables(block, tmp_path)
    for name in ("explore_retrieval_k.tex", "explore_budget.tex"):
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert "p (Holm)" in text and "Familie" in text, name


def test_figures_written(block, tmp_path):
    notes: list[str] = []
    paths = write_figures(block, tmp_path, notes)
    assert sorted(p.name for p in paths) == sorted(FIGURE_NAMES)
    for p in paths:
        data = p.read_bytes()
        assert data.startswith(b"%PDF") and len(data) > 1000


def test_figures_byte_identical_on_rerun(block, tmp_path):
    outs = []
    for run in ("a", "b"):
        paths = write_figures(block, tmp_path / run, [])
        outs.append({p.name: p.read_bytes() for p in paths})
    assert outs[0] == outs[1]


def test_json_has_reanalysis_block(block, tmp_path):
    path = tmp_path / "explore.json"
    write_json(block, path)
    data = json.loads(path.read_text(encoding="utf-8"))
    re = data["reanalysis"]
    assert re["label"] == "explorativ"
    assert {"retrieval", "answers", "cases", "first_rank", "notes"} <= set(re)
    assert "per_question" not in re["retrieval"]
    assert re["retrieval"]["means"]["C1"]["5"]["recall"] == pytest.approx(
        block["retrieval"]["means"]["C1"][5]["recall"]
    )


def test_json_keeps_other_blocks(block, tmp_path):
    path = tmp_path / "explore.json"
    path.write_text(json.dumps({"stress": {"label": "explorativ"}}), encoding="utf-8")
    write_json(block, path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["stress"] == {"label": "explorativ"} and "reanalysis" in data


# keyword arguments that set an output parameter: their value must come from config.py
LAYOUT_KEYWORDS = {
    "figsize", "height", "width", "linewidth", "markersize", "markeredgewidth", "fontsize",
    "alpha", "xytext", "borderaxespad", "borderpad", "pad", "ncols", "loc", "linestyle",
    "marker", "edgecolor", "markeredgecolor", "reps", "seed", "decimals",
}  # fmt: skip
# calls whose positional numbers are output parameters (tick steps, decimals)
LAYOUT_CALLS = {"MultipleLocator", "fmt_de", "_de_axis"}
EXPLORE_SOURCES = [
    "explore.py",
    "explore_classes.py",
    "explore_classes_report.py",
    "explore_report.py",
    "explore_retrieval.py",
    "explore_robust.py",
    "explore_robust_report.py",
    "explore_runs.py",
    "explore_runs_report.py",
    "explore_sets.py",
    "explore_stats.py",
]


def _literals(node: ast.AST) -> list:
    """Number and string constants inside ``node``; 0 stays allowed (no edge, no padding), and
    so do subscript keys (``plt.rcParams["font.size"]`` reads the configured size)."""
    keys = {id(n.slice) for n in ast.walk(node) if isinstance(n, ast.Subscript)}
    return [
        n.value
        for n in ast.walk(node)
        if isinstance(n, ast.Constant)
        and id(n) not in keys
        and not isinstance(n.value, bool)
        and isinstance(n.value, int | float | str)
        and n.value != 0
    ]


def _name(func: ast.AST) -> str:
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


@pytest.mark.parametrize("source", EXPLORE_SOURCES)
def test_output_parameters_come_from_config(source):
    """No literal sets a figure size, width, padding, offset, legend place or number of decimals
    in the exploratory code (AGENTS.md: parameters live only in src/config.py)."""
    tree = ast.parse((Path(__file__).resolve().parent.parent / "src" / source).read_text())
    found = []
    for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
        for kw in call.keywords:
            if kw.arg == "loc" and _name(call.func) == "set_title":
                continue  # title alignment (left/right), like ha= and va=
            if kw.arg in LAYOUT_KEYWORDS and _literals(kw.value):
                found.append(f"{call.lineno}: {kw.arg}={_literals(kw.value)}")
        if _name(call.func) in LAYOUT_CALLS:
            args = call.args[1:] if _name(call.func) != "MultipleLocator" else call.args
            found += [
                f"{call.lineno}: {_name(call.func)}({v!r})" for a in args for v in _literals(a)
            ]
    assert not found, f"{source}: literal output parameters {found}"


# ---------------------------------------------------------------- stress test (Task 9)

STRESS_QIDS = ["Q1", "Q2", "Q3", "Q4", "Q5"]
JUDGE = "2026-10-01T00:00:00+00:00"
STATES = {  # preflight state -> (luna_changed, judge_changed)
    "neither": (False, False),
    "luna": (True, False),
    "judge": (False, True),
    "both": (True, True),
}
MAIN_LLM_SEED, MAIN_HYBRID_SEED = 100, 200


def _value(seed: int, s: int, q: int, c: int) -> int:
    """A fixed, well-mixed 0-2 value per file (seed), strategy, question and criterion."""
    return int(hashlib.sha256(f"{seed}/{s}/{q}/{c}".encode()).hexdigest(), 16) % 3


def _score_rows(seed: int, strategies: list[str], criteria: list[str]) -> list[dict]:
    rows = []
    for si, s in enumerate(strategies):
        for qi, q in enumerate(STRESS_QIDS):
            values = [_value(seed, si, qi, ci) for ci in range(len(criteria))]
            rows.append(
                {"question_id": q, "strategy": s}
                | dict(zip(criteria, (str(v) for v in values), strict=True))
                | {"total_score": f"{sum(values) / len(values):.2f}"}
            )
    return rows


def _ragas_rows(seed: int, measured: tuple[str, ...]) -> list[dict]:
    rows = []
    for si, s in enumerate(STRATEGY_IDS):
        for qi, q in enumerate(STRESS_QIDS):
            cells = {
                m: (f"{((seed + si * 3 + qi * 2 + mi) % 10) / 10:.6f}" if m in measured else "")
                for mi, m in enumerate(RAGAS_METRICS)
            }
            rows.append({"question_id": q, "strategy": s, **cells, "nan_reasons": ""})
    return rows


def _at(path: Path, root: Path) -> Path:
    return root / path.relative_to(ROOT)


def _write_set(set_dir: Path, seed: int, cond: dict, judge: str = JUDGE) -> None:
    runs = set_dir / PILOT_RUNS_FILE_NAME
    set_dir.mkdir(parents=True, exist_ok=True)
    scores = set_dir / SCORES_FILE.name
    write_csv(scores, SCORES_HEADER, _score_rows(seed, list(STRATEGY_IDS), RUBRIC_CRITERIA))
    append_step_run("llm_rater", "C1,C2,C3", [], [], runs, extra={"model_created": judge})
    append_step_run(explore.SCORES_STEP, "C1,C2,C3", [], [scores], runs)
    if cond["with_control"]:
        control = set_dir / SCORES_CONTROL_FILE.name
        write_csv(control, CONTROL_SCORES_HEADER, _score_rows(seed + 1, ["K0"], CONTROL_CRITERIA))
        append_step_run("summarise_control", "K0", [], [control], runs)
        append_step_run("llm_rater_control", "K0", [], [], runs, extra={"model_created": judge})
    ragas = set_dir / RAGAS_SCORES_FILE.name
    write_csv(ragas, RAGAS_HEADER, _ragas_rows(seed, tuple(cond["ragas_metrics"])))
    append_step_run("ragas", "C1,C2,C3", [], [ragas], runs, extra={"model_created": judge})


def stress_fixture(tmp_path: Path, state: str = "neither") -> tuple[Path, Path, dict]:
    """A main run below root (LLM-only and mixed scores, K0, RAGAS, their records) and every set
    the preflight state names, each with LLM-only scores, K0 where the condition has it and
    RAGAS on its metrics; returns (root, sets_dir, conditions)."""
    root, sets = tmp_path / "root", tmp_path / "sets"
    luna, judge = STATES[state]
    rerate = judge and not luna
    conds = explore_sets.conditions(STRESS_WEAK_MODEL, luna, judge, rerate)
    runs = _at(GENERATION_RUNS_FILE, root)
    llm = _at(LLM_RATER_SCORES_FILE, root)
    mixed = _at(SCORES_FILE, root)
    llm.parent.mkdir(parents=True, exist_ok=True)
    write_csv(llm, SCORES_HEADER, _score_rows(MAIN_LLM_SEED, list(STRATEGY_IDS), RUBRIC_CRITERIA))
    rows = _score_rows(MAIN_HYBRID_SEED, list(STRATEGY_IDS), RUBRIC_CRITERIA)
    write_csv(mixed, HYBRID_SCORES_HEADER, [r | {"rater": "jonas"} for r in rows])
    append_step_run(
        hybrid.SUMMARISE_STEP, hybrid.STRATEGY, [], [mixed], runs,
        extra={"llm_outputs_sha256": {llm.name: run_log.sha256_of(llm)}},
    )  # fmt: skip
    control = _at(SCORES_CONTROL_FILE, root)
    write_csv(
        control, CONTROL_SCORES_HEADER, _score_rows(MAIN_LLM_SEED + 1, ["K0"], CONTROL_CRITERIA)
    )
    append_step_run("summarise_control", "K0", [], [control], runs)
    ragas = _at(RAGAS_SCORES_FILE, root)
    write_csv(ragas, RAGAS_HEADER, _ragas_rows(MAIN_LLM_SEED, RAGAS_METRICS))
    append_step_run("ragas", "C1,C2,C3", [], [ragas], runs, extra={"model_created": JUDGE})
    for i, (name, cond) in enumerate(sorted(conds.items())):
        _write_set(sets / name, i, cond)
    pre = {
        "label": "explorativ", "time": "2026-11-29T10:00:00+00:00", "luna_changed": luna,
        "judge_changed": judge, "rerate_main_k5": rerate, "weak_model": STRESS_WEAK_MODEL,
        "conditions": sorted(conds),
        "created": {LLM_RATER_MODEL: {"now": JUDGE}, RAGAS_JUDGE_MODEL: {"now": JUDGE}},
    }  # fmt: skip
    (sets / STRESS_PREFLIGHT_FILE.name).write_text(json.dumps(pre), encoding="utf-8")
    return root, sets, conds


def _means(rows: list[dict], strategy: str, column: str) -> float:
    values = [float(r[column]) for r in rows if r["strategy"] == strategy]
    return sum(values) / len(values)


def _analyse(tmp_path: Path, state: str = "neither") -> tuple[dict, Path, Path, Path]:
    root, sets, _ = stress_fixture(tmp_path, state)
    out = tmp_path / "out"
    return explore.analyse_stress(out, sets_dir=sets, root=root), root, sets, out


CELLS = [f"{g}-k{k}" for g in ("luna", "mini") for k in (*STRESS_TOP_KS, TOP_K)]


def test_stress_block_has_all_conditions(tmp_path):
    block, root, sets, _ = _analyse(tmp_path)
    assert block["label"] == "explorativ"
    assert sorted(block["conditions"]) == sorted(CELLS)
    rows = read_csv(sets / "luna-k1" / SCORES_FILE.name, SCORES_HEADER)
    cell = block["conditions"]["luna-k1"]
    assert cell["k"] == 1 and cell["generator"] == "luna" and cell["n"] == len(STRESS_QIDS)
    for s in STRATEGY_IDS:
        assert cell["means"][s]["total_score"] == pytest.approx(_means(rows, s, "total_score"))
        assert set(cell["means"][s]) >= {*RUBRIC_CRITERIA, "total_score", "total_four"}
    assert {"kendalls_w", "p", "n"} <= set(cell["friedman"])
    a = [float(r["total_score"]) for r in rows if r["strategy"] == "C1"]
    b = [float(r["total_score"]) for r in rows if r["strategy"] == "C3"]
    expected = stats.mean_diff_ci(a, b, ANALYSIS_BOOTSTRAP_REPS, ANALYSIS_CI_LEVEL, ANALYSIS_SEED)
    assert cell["pairs"]["C1-C3"] == expected
    assert set(cell["pairs"]) == {"C1-C2", "C1-C3", "C2-C3"}
    # RAGAS: answer metrics per condition, context metrics once per k
    assert set(block["conditions"]["mini-k1"]["ragas"]) == {"faithfulness", "response_relevancy"}
    assert sorted(block["context"]) == sorted((*STRESS_TOP_KS, TOP_K))
    assert set(block["context"][1]) == {"context_precision", "context_recall"}
    assert "kendalls_w" in block["context"][1]["context_recall"]["friedman"]
    # RAG minus K0 per generator, at every k
    for g in ("luna", "mini"):
        k0 = block["k0"][g]
        assert sorted(k0["rag_minus_k0"]) == sorted((*STRESS_TOP_KS, TOP_K))
        assert set(k0["rag_minus_k0"][1]) == set(STRATEGY_IDS)
    # the effect over k: Kendall's W per generator and k
    assert block["effect"]["mini"][1] == block["conditions"]["mini-k1"]["friedman"]["kendalls_w"]
    assert block["p_values"] == "unkorrigiert; Holm je Familie in p_holm"


def test_stress_holm_families(tmp_path):
    block, *_ = _analyse(tmp_path)
    cells = [c for c in block["conditions"].values() if not c["missing"]]
    assert len(cells) == 6
    _check_family([c["friedman"] for c in cells], block["holm"]["answers"])
    for metric, size in block["holm"]["ragas"].items():
        _check_family([c["ragas"][metric]["friedman"] for c in cells if metric in c["ragas"]], size)
    assert set(block["holm"]["ragas"]) == {"faithfulness", "response_relevancy"}
    for metric, size in block["holm"]["context"].items():
        entries = [v[metric]["friedman"] for v in block["context"].values() if metric in v]
        _check_family(entries, size)


def test_stress_effect_figure_ignores_holm(tmp_path):
    """The effect figure fills its markers by the uncorrected p: p_holm changes no byte."""
    block, *_ = _analyse(tmp_path)
    before = write_stress_figures(block, tmp_path / "a", [])[1].read_bytes()
    for c in block["conditions"].values():
        if not c["missing"]:
            c["friedman"]["p_holm"] = 1.0
    after = write_stress_figures(block, tmp_path / "b", [])[1].read_bytes()
    assert before == after


def test_rag_minus_k0_on_the_four_shared_criteria(tmp_path):
    block, root, sets, _ = _analyse(tmp_path)
    rag = read_csv(sets / "mini-k3" / SCORES_FILE.name, SCORES_HEADER)
    k0 = read_csv(sets / "mini-k5" / SCORES_CONTROL_FILE.name, CONTROL_SCORES_HEADER)

    def four(rows, s):
        return [sum(float(r[c]) for c in CONTROL_CRITERIA) / 4 for r in rows if r["strategy"] == s]

    expected = stats.mean_diff_ci(
        four(rag, "C2"), four(k0, "K0"), ANALYSIS_BOOTSTRAP_REPS, ANALYSIS_CI_LEVEL, ANALYSIS_SEED
    )
    assert block["k0"]["mini"]["rag_minus_k0"][3]["C2"] == expected


@pytest.mark.parametrize("state", sorted(STATES))
def test_reused_cell_reads_llm_only_scores(tmp_path, state):
    """The k = TOP_K cell of the answer model and its K0 come from the resolvers, in every
    preflight state, and never from the mixed scores.csv."""
    block, root, sets, _ = _analyse(tmp_path, state)
    pre = json.loads((sets / STRESS_PREFLIGHT_FILE.name).read_text(encoding="utf-8"))
    scores_file = explore_sets.k5_cell_scores_file(pre, sets, root)
    k0_file = explore_sets.k0_cell_scores_file(pre, sets, root)
    rows = read_csv(scores_file, SCORES_HEADER)
    cell = block["conditions"][f"luna-k{TOP_K}"]
    for s in STRATEGY_IDS:
        assert cell["means"][s]["total_score"] == pytest.approx(_means(rows, s, "total_score"))
    mixed = read_csv(_at(SCORES_FILE, root), HYBRID_SCORES_HEADER)
    assert any(
        cell["means"][s]["total_score"] != pytest.approx(_means(mixed, s, "total_score"))
        for s in STRATEGY_IDS
    )
    assert cell["source"]["scores"].endswith(
        {"neither": "llm_rater/scores.csv", "luna": "luna-k5/scores.csv",
         "judge": "main-k5/scores.csv", "both": "luna-k5/scores.csv"}[state]
    )  # fmt: skip
    k0_rows = read_csv(k0_file, CONTROL_SCORES_HEADER)
    assert block["k0"]["luna"]["means"]["total_score"] == pytest.approx(
        _means(k0_rows, "K0", "total_score")
    )
    # RAGAS of the cell: the re-rated set measures what it measures, the rest is the main run's
    sources = explore_sets.k5_cell_ragas_files(pre, sets, root)
    assert set(sources) == set(RAGAS_METRICS)
    expected_main = {
        "neither": set(RAGAS_METRICS),
        "luna": {"context_precision", "context_recall"},
        "judge": set(),
        "both": set(),
    }[state]
    assert {m for m, p in sources.items() if p == _at(RAGAS_SCORES_FILE, root)} == expected_main


def test_missing_condition_is_reported_not_crashing(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    (sets / "mini-k3" / SCORES_FILE.name).unlink()
    (sets / "luna-k3" / RAGAS_SCORES_FILE.name).unlink()
    out = tmp_path / "out"
    block = explore.analyse_stress(out, sets_dir=sets, root=root)
    assert block["conditions"]["mini-k3"]["missing"] is True
    assert "means" in block["conditions"]["mini-k1"]
    assert any("mini-k3" in n for n in block["notes"])
    assert any("luna-k3" in n and "RAGAS" in n for n in block["notes"])
    assert 3 not in block["k0"]["mini"]["rag_minus_k0"]
    assert block["effect"]["mini"][3] is None
    for name in STRESS_TABLE_NAMES:
        assert (out / "tables" / name).exists()
    for name in STRESS_FIGURE_NAMES:
        assert (out / "figures" / name).exists()


def test_missing_preflight_is_refused(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    (sets / STRESS_PREFLIGHT_FILE.name).unlink()
    with pytest.raises(RuntimeError, match="preflight"):
        explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)


def test_stale_set_scores_are_refused(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    path = sets / "luna-k1" / SCORES_FILE.name
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="scores.csv"):
        explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)


def test_stale_main_llm_scores_are_refused(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    path = _at(LLM_RATER_SCORES_FILE, root)
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="scores.csv"):
        explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)


def test_set_of_another_judge_is_refused(tmp_path):
    root, sets, conds = stress_fixture(tmp_path)
    runs = sets / "mini-k1" / PILOT_RUNS_FILE_NAME
    append_step_run("llm_rater", "C1,C2,C3", [], [], runs, extra={"model_created": "other"})
    with pytest.raises(RuntimeError, match="judge"):
        explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)


def test_stress_outputs_labelled_explorativ(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    out = tmp_path / "out"
    (out).mkdir()
    (out / "explore.json").write_text(json.dumps({"reanalysis": {"label": "explorativ"}}))
    explore.analyse_stress(out, sets_dir=sets, root=root)
    data = json.loads((out / "explore.json").read_text(encoding="utf-8"))
    assert data["reanalysis"] == {"label": "explorativ"}  # the other block stays
    assert data["stress"]["label"] == "explorativ"
    assert data["stress"]["p_values"] == "unkorrigiert; Holm je Familie in p_holm"
    for name in STRESS_TABLE_NAMES:
        text = (out / "tables" / name).read_text(encoding="utf-8")
        title = re.search(r"\\caption\{([^}]*)\}", text).group(1)
        assert title.endswith("(explorativ)") and len(title) <= MAX_TITLE, name
        assert not set(title) & set("ÄÖÜ"), name
        assert "Explorativ, nicht vorab festgelegt" in text, name
    answers = (out / "tables" / "explore_stress_answers.tex").read_text(encoding="utf-8")
    assert "unkorrigiert" in answers and "p (Holm)" in answers
    for name in STRESS_FIGURE_NAMES:
        assert (out / "figures" / name).read_bytes().startswith(b"%PDF")
    # no absolute path of this machine in the public JSON
    assert str(tmp_path) not in (out / "explore.json").read_text(encoding="utf-8")


def test_stress_figures_byte_identical_on_rerun(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    outs = []
    for run in ("a", "b"):
        explore.analyse_stress(tmp_path / run, sets_dir=sets, root=root)
        outs.append({n: (tmp_path / run / "figures" / n).read_bytes() for n in STRESS_FIGURE_NAMES})
    assert outs[0] == outs[1]


def test_cli_analyse(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    out = tmp_path / "out"
    argv = ["--mode", "analyse", "--out", str(out), "--sets", str(sets), "--root", str(root)]
    assert explore.main(argv) == 0
    assert (out / "tables" / "explore_stress_answers.tex").exists()


def test_dropped_condition_is_reported_as_not_run(tmp_path):
    """A condition the preflight dropped for the budget (`--drop N`) is noted as not run, never
    as missing; its cell and, for luna-k3, the context metrics at k = 3 stay empty."""
    root, sets, _ = stress_fixture(tmp_path)
    pre_file = sets / STRESS_PREFLIGHT_FILE.name
    pre = json.loads(pre_file.read_text(encoding="utf-8"))
    pre["dropped"] = ["mini-k3", "luna-k3"]
    pre["conditions"] = [c for c in pre["conditions"] if c not in pre["dropped"]]
    pre_file.write_text(json.dumps(pre), encoding="utf-8")
    for name in pre["dropped"]:
        for f in (sets / name).iterdir():
            f.unlink()
        (sets / name).rmdir()
    block = explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)
    assert block["conditions"]["mini-k3"]["missing"] is True
    assert "mini-k3: nicht durchgeführt (Budget)" in block["notes"]
    assert "luna-k3: nicht durchgeführt (Budget)" in block["notes"]
    assert any(n.startswith("Kontext k = 3") and "nicht durchgeführt (Budget)" in n
               for n in block["notes"])  # fmt: skip
    assert not any("fehlt" in n and ("mini-k3" in n or "luna-k3" in n) for n in block["notes"])
    assert block["preflight"]["dropped"] == ["mini-k3", "luna-k3"]


def test_generation_snapshots_are_checked_again_at_analysis(tmp_path):
    """Two sets of one model generated against two creation times are refused (one snapshot
    per model across the cells), also when the preflight does not name the model's time."""
    root, sets, _ = stress_fixture(tmp_path)
    for name, created in (("mini-k1", "2024-07-18T00:00:00+00:00"),
                          ("mini-k3", "2024-07-18T00:00:00+00:00")):  # fmt: skip
        extra = {"model": STRESS_WEAK_MODEL, "model_created": created}
        append_step_run(
            "generate", "C1,C2,C3", [], [], sets / name / PILOT_RUNS_FILE_NAME, extra=extra
        )
    explore.analyse_stress(tmp_path / "ok", sets_dir=sets, root=root)  # one snapshot: fine
    extra = {"model": STRESS_WEAK_MODEL, "model_created": "2025-01-01T00:00:00+00:00"}
    append_step_run(
        "generate", "C1,C2,C3", [], [], sets / "mini-k5" / PILOT_RUNS_FILE_NAME, extra=extra
    )
    with pytest.raises(RuntimeError, match="snapshot") as error:
        explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)
    assert "mini-k5" in str(error.value)


def test_generation_snapshot_must_match_the_preflight(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    pre_file = sets / STRESS_PREFLIGHT_FILE.name
    pre = json.loads(pre_file.read_text(encoding="utf-8"))
    pre["created"][STRESS_WEAK_MODEL] = {"main_run": None, "now": "2024-07-18T00:00:00+00:00"}
    pre_file.write_text(json.dumps(pre), encoding="utf-8")
    extra = {"model": STRESS_WEAK_MODEL, "model_created": "2025-01-01T00:00:00+00:00"}
    append_step_run(
        "generate", "C1,C2,C3", [], [], sets / "mini-k1" / PILOT_RUNS_FILE_NAME, extra=extra
    )
    with pytest.raises(RuntimeError, match="snapshot"):
        explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)


def test_rag_minus_k0_pairs_over_the_questions_of_all_three_strategies(tmp_path):
    """RAG minus K0 at a k is paired over the questions with values of C1, C2, C3 and K0, so
    the table's single n holds for every strategy."""
    root, sets, _ = stress_fixture(tmp_path)
    path = sets / "mini-k3" / SCORES_FILE.name
    rows = [r for r in read_csv(path, SCORES_HEADER)
            if not (r["strategy"] == "C2" and r["question_id"] == "Q5")]  # fmt: skip
    write_csv(path, SCORES_HEADER, rows)
    runs = sets / "mini-k3" / PILOT_RUNS_FILE_NAME
    append_step_run(explore.SCORES_STEP, "C1,C2,C3", [], [path], runs)
    block = explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)
    diffs = block["k0"]["mini"]["rag_minus_k0"][3]
    assert {diffs[s]["n"] for s in STRATEGY_IDS} == {len(STRESS_QIDS) - 1}
    k0 = read_csv(sets / "mini-k5" / SCORES_CONTROL_FILE.name, CONTROL_SCORES_HEADER)
    four_k0 = {r["question_id"]: sum(float(r[c]) for c in CONTROL_CRITERIA) / 4 for r in k0}
    common = STRESS_QIDS[:-1]
    c1 = {r["question_id"]: sum(float(r[c]) for c in CONTROL_CRITERIA) / 4
          for r in rows if r["strategy"] == "C1"}  # fmt: skip
    expected = stats.mean_diff_ci(
        [c1[q] for q in common], [four_k0[q] for q in common],
        ANALYSIS_BOOTSTRAP_REPS, ANALYSIS_CI_LEVEL, ANALYSIS_SEED,
    )  # fmt: skip
    assert diffs["C1"] == expected
    table = (tmp_path / "out" / "tables" / "explore_stress_k0.tex").read_text(encoding="utf-8")
    assert "Fragen mit Werten aller drei Strategien und K0" in table


def _set_preflight(sets: Path, **changes) -> dict:
    pre_file = sets / STRESS_PREFLIGHT_FILE.name
    pre = json.loads(pre_file.read_text(encoding="utf-8")) | changes
    pre_file.write_text(json.dumps(pre), encoding="utf-8")
    return pre


def test_dropped_condition_with_leftover_outputs_is_neither_loaded_nor_validated(tmp_path):
    """A preflight rerun with --drop after mini-k3 and luna-k3 had produced outputs: their
    files (even stale ones) are ignored, the cells stay empty, only the note remains."""
    root, sets, _ = stress_fixture(tmp_path)
    pre = json.loads((sets / STRESS_PREFLIGHT_FILE.name).read_text(encoding="utf-8"))
    dropped = ["mini-k3", "luna-k3"]
    _set_preflight(
        sets, dropped=dropped, conditions=[c for c in pre["conditions"] if c not in dropped]
    )
    stale = sets / "mini-k3" / SCORES_FILE.name  # would fail its hash check if read
    stale.write_text(stale.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    block = explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)
    for name in dropped:
        cell = block["conditions"][name]
        assert cell["missing"] is True and "means" not in cell and cell["ragas"] == {}
        assert f"{name}: nicht durchgeführt (Budget)" in block["notes"]
    assert block["context"][3] == {}
    assert block["effect"]["mini"][3] is None and block["effect"]["luna"][3] is None
    assert 3 not in block["k0"]["mini"]["rag_minus_k0"]
    assert 3 not in block["k0"]["luna"]["rag_minus_k0"]


def test_analysis_refuses_an_over_budget_preflight(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    _set_preflight(sets, over_budget=True, estimate_usd=40.0, budget_usd=30.0)
    with pytest.raises(RuntimeError, match="Budget"):
        explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)


def test_leftover_set_outside_the_preflight_is_not_checked(tmp_path):
    """A luna-k5 set left from an earlier preflight (Luna changed then, not now) is no input:
    its generation snapshot does not stop the analysis."""
    root, sets, _ = stress_fixture(tmp_path)
    extra = {"model": LLM_MODEL, "model_created": "2031-01-01T00:00:00+00:00"}
    runs = sets / f"luna-k{TOP_K}" / PILOT_RUNS_FILE_NAME
    runs.parent.mkdir()
    append_step_run("generate", "C1,C2,C3", [], [], runs, extra=extra)
    extra = {"model": LLM_MODEL, "model_created": "2030-01-01T00:00:00+00:00"}
    append_step_run(
        "generate", "C1,C2,C3", [], [], sets / "luna-k1" / PILOT_RUNS_FILE_NAME, extra=extra
    )
    explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)


def test_set_generated_by_another_model_than_the_preflight_is_refused(tmp_path):
    root, sets, _ = stress_fixture(tmp_path)
    extra = {"model": "gpt-4.1-mini-2025-04-14", "model_created": "2025-04-14T00:00:00+00:00"}
    append_step_run(
        "generate", "C1,C2,C3", [], [], sets / "mini-k1" / PILOT_RUNS_FILE_NAME, extra=extra
    )
    with pytest.raises(RuntimeError, match="mini-k1"):
        explore.analyse_stress(tmp_path / "out", sets_dir=sets, root=root)


def test_equivalence_from_column_keeps_its_decimals():
    """The "gleichwertig ab" column is a value on the 0,01 grid: always two decimals, so ±0,10
    never reads as ±0,1 next to ±0,08 (the header margins ±0,2/±0,25 stay short)."""
    import explore_report

    assert explore_report._margin(0.2) == "±0,2"


@pytest.mark.parametrize("smallest", [0.108333, 0.175, 0.07, 0.1999996, 0.2, 0.0])
def test_smallest_margin_shown_agrees_with_every_verdict(smallest):
    """The shown smallest margin read as a number decides every margin exactly like the
    verdict (equivalent iff the margin is strictly larger), and it agrees with an interval
    printed with two decimals (0.108333 is shown as 0,108, not as a step above 0,11)."""
    import explore_report

    shown = explore_report._from(smallest)
    value = float(shown.lstrip("±").replace(",", "."))
    for m in (0.2, 0.25, 0.11, 0.18):
        assert (value < m) == (smallest < m), (smallest, shown, m)
    assert abs(value - smallest) < 0.001


def test_stress_effect_rows_are_the_stored_pair_differences(tmp_path):
    """The stress effect figure draws, per generator, each pair at every k (ascending) with the
    interval stored in the condition; a missing cell is a row without a value."""
    block, *_ = _analyse(tmp_path)
    block["conditions"]["mini-k3"] = {"missing": True}
    rows = explore_report.stress_effect_rows(block)
    assert list(rows) == list(block["generators"])
    expected_keys = [(f"{a}-{b}", k) for a, b in explore_report.PAIRS for k in block["ks"]]
    for g, entries in rows.items():
        assert [(p, k) for p, k, _ in entries] == expected_keys
        for pair, k, value in entries:
            if g == "mini" and k == 3:
                assert value is None
            else:
                assert value == block["conditions"][f"{g}-k{k}"]["pairs"][pair]
    write_stress_figures(block, tmp_path / "fig", [])  # a missing cell never crashes the figure


def test_diff_row_marks_an_interval_beyond_the_axis():
    """A value outside the shared x range is never cut off silently: the clipped end gets an
    arrowhead at the axis edge (forest-plot convention), a mean outside is drawn at the edge."""
    import matplotlib.pyplot as plt

    from config import FIGURE_DIFF_LIMIT

    fig, ax = plt.subplots()
    explore_report.diff_frame(ax, -0.5, 1.5, "90")
    lim = FIGURE_DIFF_LIMIT
    explore_report.diff_row(ax, 0, {"mean_diff": 0.0, "low": -lim - 0.2, "high": lim + 0.1})
    explore_report.diff_row(ax, 1, {"mean_diff": lim + 0.05, "low": 0.1, "high": lim + 0.2})
    arrows = [line for line in ax.lines if line.get_marker() in ("<", ">")]
    assert sorted(line.get_marker() for line in arrows) == ["<", ">", ">"]
    assert all(abs(abs(line.get_xdata()[0]) - lim) < 1e-9 for line in arrows)
    plt.close(fig)


# ---------------------------------------------------------------- efficiency (ADR 0054 add.)


def test_efficiency_pairs_the_context_tokens_with_the_quality(block):
    """Per pair a - b: the context-token difference (absolute, and relative as the ratio of the
    means minus one, each with its interval), the share of questions where a needs fewer, and
    the quality difference of the mixed set oriented the same way (the TOST of b - a negated)."""
    from config import EXPLORE_EFFICIENCY_PAIRS, EXPLORE_EFFICIENCY_SET

    e = block["efficiency"]
    assert [tuple(p.split("-")) for p in e["pairs"]] == list(EXPLORE_EFFICIENCY_PAIRS)
    c3c1 = e["pairs"]["C3-C1"]
    assert c3c1["tokens"]["mean_diff"] == pytest.approx(-200)  # 800 vs 1000 on average
    assert c3c1["relative"]["mean"] == pytest.approx(-0.2)
    assert c3c1["relative"]["low"] - 1e-9 <= -0.2 <= c3c1["relative"]["high"] + 1e-9
    assert c3c1["fewer"] == pytest.approx(1.0)
    tost = block["answers"][EXPLORE_EFFICIENCY_SET]["pairs"]["C1-C3"]["tost"]
    assert c3c1["quality"]["mean_diff"] == pytest.approx(-tost["mean_diff"])
    assert c3c1["quality"]["low"] == pytest.approx(-tost["high"])
    assert e["pairs"]["C1-C2"]["fewer"] == pytest.approx(2 / 3)  # Q1 and Q3


def test_efficiency_without_tokens_is_skipped_with_a_note(tmp_path):
    total = dict.fromkeys(KEYS, 5)
    b = build_reanalysis(ranked_fixture(), WANTED, total, {"hybrid": HYBRID, "llm": LLM})
    assert b["efficiency"] is None
    notes: list[str] = []
    names = {p.name for p in write_figures(b, tmp_path, notes)}
    assert "explore_efficiency.pdf" not in names
    assert any("explore_efficiency" in n for n in notes)
    tables = {p.name: p for p in write_tables(b, tmp_path)}
    assert DASH in tables["explore_efficiency.tex"].read_text(encoding="utf-8")


def test_similarity_passes_through_and_is_skipped_without_examples(block, tmp_path):
    assert block["similarity"] == SIMILARITY
    empty = build_reanalysis(
        ranked_fixture(), WANTED, dict.fromkeys(KEYS, 5), {"hybrid": HYBRID, "llm": LLM},
        tokens=TOKENS, similarity={**SIMILARITY, "examples": []},
    )  # fmt: skip
    notes: list[str] = []
    (tmp_path / "explore_similarity.pdf").write_bytes(b"stale")
    names = {p.name for p in write_figures(empty, tmp_path, notes)}
    assert "explore_similarity.pdf" not in names
    assert not (tmp_path / "explore_similarity.pdf").exists()  # no stale PDF left behind
    assert any("explore_similarity" in n for n in notes)


def test_threshold_table_shows_values_and_dashes(block, tmp_path):
    tables = {p.name: p for p in write_tables(block, tmp_path)}
    text = tables["explore_threshold.tex"].read_text(encoding="utf-8")
    assert "0,90" in text and "0,80" in text and "0,31–0,66" in text and "0,34–0,58" in text
    c3 = next(line for line in text.splitlines() if line.startswith("C3"))
    assert c3.count(DASH) == 7
    empty = build_reanalysis(
        ranked_fixture(), WANTED, dict.fromkeys(KEYS, 5), {"hybrid": HYBRID, "llm": LLM},
        tokens=TOKENS,
    )  # fmt: skip
    assert empty["threshold"] is None
    text = {p.name: p for p in write_tables(empty, tmp_path / "e")}["explore_threshold.tex"]
    assert text.read_text(encoding="utf-8").count(DASH) >= 21
