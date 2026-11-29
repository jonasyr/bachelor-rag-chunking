"""CLI of the exploratory analysis (ADR 0052): `--mode reanalyse` writes only below its out dir."""

import json
from pathlib import Path

import pytest
from test_explore_report import HYBRID, KEYS, LLM, ranked_fixture
from test_explore_retrieval import QIDS as RETRIEVAL_QIDS
from test_explore_retrieval import WANTED, files  # noqa: F401 (fixture)

import explore
from config import OUTPUT_DIR, ROOT


def _snapshot(folder: Path) -> dict:
    if not folder.exists():
        return {}
    return {p: p.stat().st_mtime_ns for p in sorted(folder.rglob("*"))}


@pytest.fixture
def inputs(monkeypatch):
    fixture = {
        "ranked": ranked_fixture(),
        "wanted": WANTED,
        "total": dict.fromkeys(KEYS, 5),
        "scores": {"hybrid": HYBRID, "llm": LLM},
        "notes": ["Hinweis aus dem Laden"],
    }
    monkeypatch.setattr(explore, "load_inputs", lambda root: fixture)
    return fixture


def test_cli_reanalyse_writes_only_into_explore_dir(inputs, tmp_path):
    before = _snapshot(OUTPUT_DIR)
    out = tmp_path / "explore"
    assert explore.main(["--mode", "reanalyse", "--out", str(out)]) == 0
    assert _snapshot(OUTPUT_DIR) == before
    written = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*") if p.is_file())
    assert written and all(p.parts[0] == "explore" for p in written)
    assert (out / "explore.json").exists()
    assert (out / "tables" / "explore_cases.tex").exists()
    assert (out / "figures" / "explore_recall_k.pdf").exists()
    notes = json.loads((out / "explore.json").read_text(encoding="utf-8"))["reanalysis"]["notes"]
    assert "Hinweis aus dem Laden" in notes


def test_reanalyse_returns_block(inputs, tmp_path):
    result = explore.reanalyse(tmp_path)
    assert result["label"] == "explorativ"


@pytest.mark.parametrize("mode", ["preflight", "prepare", "generate", "rate", "ragas", "analyse"])
def test_stress_modes_not_yet_implemented(mode):
    with pytest.raises(NotImplementedError, match="PR B"):
        explore.main(["--mode", mode])


def test_rebase_moves_paths_below_root(tmp_path):
    paths = {
        "a": ROOT / "data" / "x.csv",
        "b": [ROOT / "y.txt"],
        "c": {"K1": ROOT / "z.jsonl"},
        "d": None,
        "e": Path("/elsewhere/file"),
    }
    moved = explore.rebase(paths, tmp_path)
    assert moved["a"] == tmp_path / "data" / "x.csv"
    assert moved["b"] == [tmp_path / "y.txt"]
    assert moved["c"] == {"K1": tmp_path / "z.jsonl"}
    assert moved["d"] is None
    assert moved["e"] == Path("/elsewhere/file")
    assert explore.rebase(paths, ROOT) == paths


def test_rank_all_ranks_every_chunk(files):  # noqa: F811 (fixture)
    strategies, vectors, query = files
    ranked, total = explore.rank_all(strategies, vectors, query, RETRIEVAL_QIDS)
    assert total == {"C1": 5, "C2": 5}
    assert all(len(v) == 5 for v in ranked.values())
