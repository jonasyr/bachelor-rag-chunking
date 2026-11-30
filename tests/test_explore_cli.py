"""CLI of the exploratory analysis (ADR 0052): `--mode reanalyse` writes only below its out dir."""

import json
from pathlib import Path

import pytest
from test_explore_report import HYBRID, KEYS, LLM, ranked_fixture
from test_explore_retrieval import QIDS as RETRIEVAL_QIDS
from test_explore_retrieval import WANTED, files  # noqa: F401 (fixture)

import config
import explore
import run_log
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


@pytest.fixture
def recorded(files, tmp_path):  # noqa: F811 (fixture)
    """The ranking inputs of `files` with a `retrieve` record that hashed them as they are."""
    strategies, vectors, query = files
    retrieved = tmp_path / "retrieved_results.csv"
    retrieved.write_text("question_id\n", encoding="utf-8")
    catalogue = [tmp_path / n for n in ("questions.csv", "ground_truth.csv", "sections.jsonl")]
    for f in catalogue:
        f.write_text(f"{f.name}\n", encoding="utf-8")
    runs = tmp_path / "embedding_runs.jsonl"
    inputs = [*catalogue, query, *strategies.values(), *vectors.values()]
    run_log.append_step_run("retrieve", "C1,C2", inputs, [retrieved], runs)
    return strategies, vectors, query, {"C1,C2": retrieved}, runs, catalogue


def test_require_retrieved_accepts_unchanged_vectors(recorded):
    strategies, vectors, query, retrieved, runs, catalogue = recorded
    explore.require_retrieved(runs, strategies, vectors, query, retrieved, catalogue)


@pytest.mark.parametrize(
    "which", ["vector", "chunk", "query", "questions", "ground_truth", "sections"]
)
def test_require_retrieved_refuses_changed_inputs(recorded, which):
    """A catalogue changed after `retrieve` (evaluate_retrieval rerun alone) is refused too: the
    rankings were made from the old questions, and the relevance comes from the new catalogue."""
    strategies, vectors, query, retrieved, runs, catalogue = recorded
    questions, ground_truth, sections = catalogue
    changed = {
        "vector": vectors["C2"],
        "chunk": strategies["C1"],
        "query": query,
        "questions": questions,
        "ground_truth": ground_truth,
        "sections": sections,
    }[which]
    changed.write_bytes(changed.read_bytes() + b"\n")
    with pytest.raises(RuntimeError, match=rf"{changed.name} differs.*src/retrieve\.py"):
        explore.require_retrieved(runs, strategies, vectors, query, retrieved, catalogue)


def test_require_retrieved_refuses_missing_record(files, tmp_path):  # noqa: F811 (fixture)
    strategies, vectors, query = files
    retrieved = {"C1,C2": tmp_path / "retrieved_results.csv"}
    with pytest.raises(RuntimeError, match="no retrieve run over C1,C2"):
        explore.require_retrieved(
            tmp_path / "runs.jsonl", strategies, vectors, query, retrieved, []
        )


def test_explore_file_comes_from_config():
    assert explore.EXPLORE_FILE == config.EXPLORE_FILE
    assert config.EXPLORE_FILE.parent == config.EXPLORE_OUTPUT_DIR


def test_load_inputs_checks_vectors_before_ranking(monkeypatch, tmp_path):
    seen = {}

    def refuse(runs, chunks, vectors, query, retrieved, catalogue):
        seen.update(
            runs=runs,
            query=query,
            retrieved=retrieved,
            catalogue=catalogue,
            keys=set(chunks) | set(vectors),
        )
        raise RuntimeError("stop")

    monkeypatch.setattr(explore.analysis_data, "load", lambda paths, main: None)
    monkeypatch.setattr(explore, "load_wanted", lambda *a: (["Q1"], {}))
    monkeypatch.setattr(explore, "require_retrieved", refuse)
    monkeypatch.setattr(explore, "rank_all", lambda *a: pytest.fail("ranked unchecked vectors"))
    with pytest.raises(RuntimeError, match="stop"):
        explore.load_inputs(tmp_path)
    assert seen["runs"] == tmp_path / config.EMBEDDING_RUNS_FILE.relative_to(ROOT)
    assert seen["query"] == tmp_path / config.QUERY_EMBEDDINGS_FILE.relative_to(ROOT)
    assert seen["keys"] == {*config.STRATEGY_IDS, *config.CONTROL_STRATEGIES}
    assert seen["retrieved"] == {
        ",".join(config.STRATEGY_IDS): tmp_path / config.RETRIEVED_RESULTS_FILE.relative_to(ROOT),
        "K1": tmp_path / config.CONTROL_RETRIEVED_FILE.relative_to(ROOT),
    }
    assert seen["catalogue"] == [
        tmp_path / f.relative_to(ROOT)
        for f in (config.QUESTIONS_FILE, config.GROUND_TRUTH_FILE, config.SECTIONS_FILE)
    ]


def test_llm_scores_come_only_from_the_checked_frame(tmp_path):
    """A stale llm_rater/scores.csv without a valid hybrid_summarise record is never read: the
    LLM-only scores come from AnalysisData.scores_llm, which load() fills only after
    hybrid.require_summarise checked them."""
    import types

    import pandas as pd

    stale = types.SimpleNamespace(scores_llm=None)
    assert explore.llm_score_map(stale) is None
    frame = pd.DataFrame([{"question_id": "Q001", "strategy": "C1", "total_score": "2"}])
    checked = types.SimpleNamespace(scores_llm=frame)
    assert explore.llm_score_map(checked) == explore._score_map(frame.to_dict("records"))


def test_load_inputs_has_groups(monkeypatch, tmp_path):
    """load_inputs gains only the question groups of the checked questions frame."""
    import types

    import pandas as pd

    questions = pd.DataFrame(
        [
            {"question_id": "Q2", "type": "factual", "difficulty": "single"},
            {"question_id": "Q1", "type": "detail", "difficulty": "multi-section"},
        ]
    )
    scores = pd.DataFrame(
        [
            {"question_id": "Q1", "strategy": "C1", "total_score": "2", "rater": "human"},
            {"question_id": "Q2", "strategy": "C1", "total_score": "1", "rater": "llm"},
        ]
    )
    data = types.SimpleNamespace(questions=questions, scores=scores, scores_llm=None)
    monkeypatch.setattr(explore.analysis_data, "load", lambda paths, main: data)
    monkeypatch.setattr(explore, "load_wanted", lambda *a: (["Q1", "Q2"], {}))
    monkeypatch.setattr(explore, "require_retrieved", lambda *a: None)
    monkeypatch.setattr(explore, "rank_all", lambda *a: ({}, {}))
    inputs = explore.load_inputs(tmp_path)
    assert list(inputs)[:5] == ["ranked", "wanted", "total", "scores", "notes"]
    assert set(inputs) == {
        "ranked",
        "wanted",
        "total",
        "scores",
        "notes",
        "groups",
        "human",
        "files",
    }
    assert inputs["scores"]["hybrid"]["C1"] == {"Q1": 2.0, "Q2": 1.0}
    assert inputs["human"] == {"C1": {"Q1": 2.0}, "C2": {}, "C3": {}}
    read = inputs["files"]
    assert read["questions"] == tmp_path / config.QUESTIONS_FILE.relative_to(ROOT)
    assert read["ground_truth"] == tmp_path / config.GROUND_TRUTH_FILE.relative_to(ROOT)
    assert read["scores"] == tmp_path / config.SCORES_FILE.relative_to(ROOT)
    assert read["llm_scores"] is None  # scores_llm absent: nothing read
    assert read["chunks"]["C1"] == tmp_path / config.CHUNK_FILES["C1"].relative_to(ROOT)
    assert inputs["groups"] == {
        "type": {"Q2": "factual", "Q1": "detail"},
        "difficulty": {"Q2": "single", "Q1": "multi-section"},
    }
