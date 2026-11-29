"""Exploratory tables, figures and explore.json of the re-analysis (ADR 0052); no API."""

import ast
import json
import re
from pathlib import Path

import pytest
from test_explore_retrieval import WANTED, chunks_for

from config import EXPLORE_TOST_LEVEL, EXPLORE_TOST_MARGINS, STRATEGY_IDS
from explore_report import (
    FIGURE_NAMES,
    TABLE_NAMES,
    build_reanalysis,
    first_relevant_rank,
    write_figures,
    write_json,
    write_tables,
)
from explore_stats import paired, tost, win_loss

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


@pytest.fixture
def block():
    total = dict.fromkeys(KEYS, 5)
    return build_reanalysis(ranked_fixture(), WANTED, total, {"hybrid": HYBRID, "llm": LLM})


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
    assert any("Sprachmodell" in n for n in block["notes"])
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
    assert "Gemischter Satz" in text and "Nur Sprachmodell" in text
    assert "gleichwertig" in text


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
    "explore_report.py",
    "explore_retrieval.py",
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
