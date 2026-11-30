"""Loader and CLI mode `runs-analyse` of the exploratory robustness runs (ADR 0053); no API."""

import json
import types
from pathlib import Path

import pandas as pd
import pytest
from test_explore_cli import _snapshot
from test_explore_report import ranked_fixture
from test_explore_retrieval import WANTED

import explore
import explore_runs
import llm_rater
from atomic_csv import write_csv
from config import (
    C3TOK_CONTEXT_FILE_NAME,
    CONTROL_CRITERIA,
    GENERATION_RUNS_FILE,
    JUDGE2_MODEL,
    KEY_POINTS_FILE,
    LLM_MODEL,
    LLM_RATER_DIR,
    LLM_RATER_MODEL,
    OUTPUT_DIR,
    PILOT_RUNS_FILE_NAME,
    ROBUST_PREFLIGHT_FILE,
    ROBUST_RUNS,
    ROOT,
    RUBRIC_CRITERIA,
    SCORES_CONTROL_FILE,
    SCORES_FILE,
    SCORING_CHECKS_FILE,
    SCORING_ITEMS_FILE,
    SCORING_SHEET_FILE,
    STRATEGY_IDS,
    TOP_K,
)
from control_k0 import CONTROL_SCORES_HEADER
from evaluate_answers import SCORES_HEADER, SHEET_HEADER
from explore_runs_report import RUNS_FIGURE_NAMES, RUNS_TABLE_NAMES
from run_log import append_record, append_step_run
from scoring_rules import CHECKS, CHECKS_HEADER, KEY_POINTS_HEADER

QIDS = sorted(WANTED)  # Q1, Q2, Q3
HUMAN_QIDS = ["Q1", "Q2"]
JUDGE_CREATED = "2026-09-14T17:12:17+00:00"
LUNA_CREATED = "2026-08-01T00:00:00+00:00"
EXPERIMENT = ",".join(STRATEGY_IDS)
LETTERS = "ABC"


def _score_rows(strategies, offset: int = 0) -> list[dict]:
    rows = []
    for i, q in enumerate(QIDS):
        for j, s in enumerate(strategies):
            values = {c: str((i + j + offset + n) % 3) for n, c in enumerate(RUBRIC_CRITERIA)}
            total = sum(int(v) for v in values.values()) / len(RUBRIC_CRITERIA)
            rows.append({"question_id": q, "strategy": s, **values, "total_score": f"{total:.1f}"})
    return rows


def _control_rows() -> list[dict]:
    return [
        {"question_id": q, "strategy": "K0", **dict.fromkeys(CONTROL_CRITERIA, "1"),
         "total_score": "1.00"}
        for q in QIDS
    ]  # fmt: skip


def _checks(qids, flip: bool = False) -> list[dict]:
    rows = []
    for q in qids:
        for letter in LETTERS:
            values = {c: ("yes" if (letter == "A") != flip else "no") for c in CHECKS}
            values |= {"grounded": "all", "hallucination": "none"}
            rows.append({"code": f"{q}-{letter}", "rules_version": "2026-10-20",
                         "points": "covered;missing", **values})  # fmt: skip
    return rows


def _sheet(qids, shift: int = 0) -> list[dict]:
    return [
        {"code": f"{q}-{letter}", "question_id": q,
         **{c: str((i + shift) % 3) for i, c in enumerate(RUBRIC_CRITERIA)}, "notes": ""}
        for q in qids
        for letter in LETTERS
    ]  # fmt: skip


def _items(qids) -> list[dict]:
    return [{"code": f"{q}-{letter}", "question_id": q, "answer": f"a {q}{letter}"}
            for q in qids for letter in LETTERS]  # fmt: skip


def _points(qids) -> list[dict]:
    return [{"question_id": q, "point": str(p), "text": f"{q} point {p}"} for q in qids
            for p in (1, 2)]  # fmt: skip


def _jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _at(path: Path, root: Path) -> Path:
    return root / path.relative_to(ROOT)


def _record(runs: Path, step: str, strategy: str, **extra) -> None:
    append_record({"step": step, "strategy": strategy, **extra}, runs)


def _scores_set(set_dir: Path, strategies, offset: int) -> Path:
    set_dir.mkdir(parents=True, exist_ok=True)
    runs = set_dir / PILOT_RUNS_FILE_NAME
    scores = set_dir / SCORES_FILE.name
    write_csv(scores, SCORES_HEADER, _score_rows(strategies, offset))
    append_step_run(explore.SCORES_STEP, EXPERIMENT, [], [scores], runs)
    return runs


def runs_fixture(tmp_path: Path) -> dict:
    """A main run below root (records, the human's and judge 1's checks and sheets, items and
    key points) and below robust/: repeat-rate, c3tok-luna and judge2-main finished, repeat-gen
    started only, c3tok-mini dropped by the preflight; no stress test below sets/."""
    root, robust, sets = tmp_path / "root", tmp_path / "sets" / "robust", tmp_path / "sets"
    main_runs = _at(GENERATION_RUNS_FILE, root)
    main_runs.parent.mkdir(parents=True, exist_ok=True)
    _record(main_runs, "generate", EXPERIMENT, model=LLM_MODEL, model_created=LUNA_CREATED)
    _record(main_runs, llm_rater.STEP, EXPERIMENT, model=LLM_RATER_MODEL,
            model_created=JUDGE_CREATED)  # fmt: skip
    write_csv(_at(SCORING_CHECKS_FILE, root), CHECKS_HEADER, _checks(HUMAN_QIDS))
    write_csv(_at(SCORING_SHEET_FILE, root), SHEET_HEADER, _sheet(HUMAN_QIDS))
    llm_dir = _at(LLM_RATER_DIR, root)
    write_csv(llm_dir / SCORING_CHECKS_FILE.name, CHECKS_HEADER, _checks(QIDS))
    write_csv(llm_dir / SCORING_SHEET_FILE.name, SHEET_HEADER, _sheet(QIDS, 1))
    _jsonl(_at(SCORING_ITEMS_FILE, root), _items(QIDS))
    write_csv(_at(KEY_POINTS_FILE, root), KEY_POINTS_HEADER, _points(QIDS))
    robust.mkdir(parents=True)
    (robust / ROBUST_PREFLIGHT_FILE.name).write_text(
        json.dumps({"runs": [n for n in ROBUST_RUNS if n != "c3tok-mini"],
                    "dropped": ["c3tok-mini"]}), encoding="utf-8")  # fmt: skip
    judge = {"model": LLM_RATER_MODEL, "model_created": JUDGE_CREATED}
    runs = _scores_set(robust / "repeat-rate", STRATEGY_IDS, 1)
    _record(runs, llm_rater.STEP, EXPERIMENT, **judge)
    runs = _scores_set(robust / "c3tok-luna", ["C3"], 2)
    _record(runs, "generate", "C3", model=LLM_MODEL, model_created=LUNA_CREATED)
    _record(runs, llm_rater.STEP, EXPERIMENT, **judge)
    context = robust / "c3tok-luna" / C3TOK_CONTEXT_FILE_NAME
    write_csv(context, explore_runs.C3TOK_HEADER,
              [{"question_id": q, "k": "6", "c3_tokens": "120", "c1_tokens": "125"}
               for q in QIDS])  # fmt: skip
    append_step_run(explore_runs.CONTEXT_STEP, EXPERIMENT, [], [context], runs)
    gen = robust / "repeat-gen"
    gen.mkdir()
    _record(gen / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT, model=LLM_MODEL,
            model_created=LUNA_CREATED)  # fmt: skip
    j2 = robust / "judge2-main"
    runs = _scores_set(j2, STRATEGY_IDS, 0)
    control = j2 / SCORES_CONTROL_FILE.name
    write_csv(control, CONTROL_SCORES_HEADER, _control_rows())
    checks, sheet = (
        j2 / "llm_rater" / SCORING_CHECKS_FILE.name,
        j2 / "llm_rater" / SCORING_SHEET_FILE.name,
    )
    write_csv(checks, CHECKS_HEADER, _checks(QIDS, flip=True))
    write_csv(sheet, SHEET_HEADER, _sheet(QIDS, 2))
    _jsonl(j2 / SCORING_ITEMS_FILE.name, _items(QIDS))
    write_csv(j2 / KEY_POINTS_FILE.name, KEY_POINTS_HEADER, _points(QIDS))
    append_step_run(
        llm_rater.STEP,
        EXPERIMENT,
        [],
        [checks, sheet],
        runs,
        extra={"model": JUDGE2_MODEL, "model_created": "2025-04-10T00:00:00+00:00"},
    )
    append_step_run(llm_rater.CONTROL_STEP, "K0", [], [], runs, extra={"model": JUDGE2_MODEL})
    append_step_run(explore.CONTROL_STEP, "K0", [], [control], runs)  # fmt: skip
    return {"root": root, "robust": robust, "sets": sets}


def _frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    f = runs_fixture(tmp_path)
    ranked = ranked_fixture()
    main = {
        "ranked": ranked, "wanted": WANTED, "total": dict.fromkeys([*STRATEGY_IDS, "K1"], 5),
        "groups": {"type": dict.fromkeys(QIDS, "factual"),
                   "difficulty": {"Q1": "detail", "Q2": "single", "Q3": "detail"}},
        "files": {"scores": f["root"] / "data" / "evaluation" / "scores.csv"},
    }  # fmt: skip
    llm = _score_rows(STRATEGY_IDS)
    human = [r | {"rater": "human"} for r in _score_rows(STRATEGY_IDS, 2)
             if r["question_id"] in HUMAN_QIDS]  # fmt: skip
    data = types.SimpleNamespace(
        scores=_frame(human + [r | {"rater": "llm"} for r in llm if r["question_id"] == "Q3"]),
        scores_llm=_frame(llm),
        scores_control=_frame(_control_rows()),
        llm_rating={"paired": ["judge1-human"]},
        human_questions=HUMAN_QIDS,
    )
    monkeypatch.setattr(explore, "load_inputs", lambda root: main)
    monkeypatch.setattr(explore.analysis_data, "load", lambda paths, main: data)
    return f | {"main": main, "data": data}


def _load(f):
    return explore.load_runs(f["robust"], f["sets"], f["root"])


def test_load_runs_reads_the_finished_sets(loaded):
    inputs = _load(loaded)
    runs = inputs["runs"]
    assert set(runs) == set(ROBUST_RUNS)
    assert runs["repeat-gen"] is None  # started, not finished
    assert runs["c3tok-mini"] is None
    assert any("c3tok-mini" in n and "Vorabprüfung" in n for n in inputs["notes"])
    rate = runs["repeat-rate"]["scores"]
    assert set(rate) == set(STRATEGY_IDS) and set(rate["C1"]) == set(QIDS)
    assert rate["C1"]["Q1"]["total_score"] == pytest.approx(
        float(_score_rows(STRATEGY_IDS, 1)[0]["total_score"])
    )
    luna = runs["c3tok-luna"]
    assert set(luna["scores"]) == {"C3"} and luna["reference"] is inputs["main"]["llm"]
    assert luna["generator"] == LLM_MODEL and len(luna["context"]) == len(QIDS)
    j2 = runs["judge2-main"]
    assert j2["model"] == JUDGE2_MODEL and set(j2["control"]) == set(QIDS)
    assert inputs["main"]["k0"]["Q1"]["total_score"] == 1.0
    assert set(inputs["main"]["human"]["C1"]) == set(HUMAN_QIDS)
    assert set(inputs["main"]["llm"]["C1"]) == set(QIDS)


def test_load_runs_pairs_judge2_with_judge1_and_the_human(loaded):
    inputs = _load(loaded)
    paired = inputs["paired"]
    assert len(paired["judge2_judge1"]) == len(QIDS) * len(LETTERS)
    assert {p["question_id"] for p in paired["judge2_human"]} == set(HUMAN_QIDS)
    assert paired["judge1_human"] == ["judge1-human"]
    first = paired["judge2_judge1"][0]
    assert first["criteria"]["correctness"] == (1, 2)  # judge 1 sheet shift 1, judge 2 shift 2


def test_load_runs_passes_ranking_tokens_and_embedding(loaded):
    inputs = _load(loaded)
    ranked = loaded["main"]["ranked"]
    q = QIDS[0]
    top = ranked[(q, "C1")][:TOP_K]
    assert inputs["tokens"]["C1"][q] == sum(c["end_token"] - c["start_token"] for c in top)
    assert inputs["embedding"]["small"] is None  # wired once the E run's loader exists
    assert inputs["embedding"]["large"] is ranked
    assert inputs["groups"] is loaded["main"]["groups"]
    assert any("mini-k5" in n for n in inputs["notes"])  # no stress test: no mini reference


def test_load_runs_refuses_a_changed_scores_file(loaded):
    scores = loaded["robust"] / "repeat-rate" / SCORES_FILE.name
    scores.write_text(scores.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="scores.csv"):
        _load(loaded)


def test_load_runs_refuses_another_judge_snapshot(loaded):
    runs = loaded["robust"] / "repeat-rate" / PILOT_RUNS_FILE_NAME
    _record(runs, llm_rater.STEP, EXPERIMENT, model=LLM_RATER_MODEL,
            model_created="2026-12-01T00:00:00+00:00")  # fmt: skip
    with pytest.raises(RuntimeError, match="snapshot"):
        _load(loaded)


def test_load_runs_refuses_another_generator_snapshot(loaded):
    runs = loaded["robust"] / "c3tok-luna" / PILOT_RUNS_FILE_NAME
    _record(runs, "generate", "C3", model=LLM_MODEL, model_created="2026-12-01T00:00:00+00:00")
    with pytest.raises(RuntimeError, match="snapshot"):
        _load(loaded)


def test_load_runs_refuses_judge2_on_other_answers(loaded):
    items = loaded["robust"] / "judge2-main" / SCORING_ITEMS_FILE.name
    _jsonl(items, [i | {"answer": "other"} for i in _items(QIDS)])
    with pytest.raises(ValueError, match="differs"):
        _load(loaded)


def test_load_runs_without_any_run(tmp_path, loaded):
    empty = tmp_path / "empty"
    empty.mkdir()
    inputs = explore.load_runs(empty, loaded["sets"], loaded["root"])
    assert all(v is None for v in inputs["runs"].values())
    assert all(v is None for v in inputs["paired"].values() if v != ["judge1-human"])


# ---------------------------------------------------------------- the CLI mode


@pytest.fixture
def runs_loaded(monkeypatch):
    from test_explore_runs_report import inputs

    fixture = inputs()
    seen = {}

    def fake(robust_dir, sets_dir, root):
        seen["args"] = (robust_dir, sets_dir, root)
        return fixture

    monkeypatch.setattr(explore, "load_runs", fake)
    return seen


def test_cli_runs_analyse_writes_only_into_its_out_dir(runs_loaded, tmp_path, capsys):
    before = _snapshot(OUTPUT_DIR)
    out = tmp_path / "explore"
    robust = tmp_path / "robust"
    assert explore.main(["--mode", "runs-analyse", "--out", str(out), "--robust", str(robust)]) == 0
    assert runs_loaded["args"][0] == robust
    assert _snapshot(OUTPUT_DIR) == before
    written = sorted(p.relative_to(out) for p in out.rglob("*") if p.is_file())
    assert written == sorted(
        [
            Path("explore.json"),
            *(Path("tables") / n for n in RUNS_TABLE_NAMES),
            *(Path("figures") / n for n in RUNS_FIGURE_NAMES),
        ]
    )
    data = json.loads((out / "explore.json").read_text(encoding="utf-8"))
    assert list(data) == ["robust_runs"] and data["robust_runs"]["label"] == "explorativ"
    printed = capsys.readouterr().out
    assert f"exploratory robustness-run figures, tables and explore.json -> {out}" in printed
    assert all(f"note: {n}" in printed for n in data["robust_runs"]["notes"])


def test_runs_analyse_keeps_other_json_blocks(runs_loaded, tmp_path):
    out = tmp_path / "explore"
    out.mkdir()
    other = {"reanalysis": {"label": "explorativ"}, "robustness": {"label": "explorativ"}}
    (out / "explore.json").write_text(json.dumps(other), encoding="utf-8")
    block = explore.analyse_runs(out)
    data = json.loads((out / "explore.json").read_text(encoding="utf-8"))
    assert {k: data[k] for k in other} == other
    assert data["robust_runs"]["notes"] == block["notes"]
    assert "SECRETCODE" not in json.dumps(data)


def test_runs_analyse_is_a_mode_with_its_options():
    assert "runs-analyse" in explore.MODES
    assert "--mode runs-analyse" in explore.__doc__
    with pytest.raises(SystemExit):
        explore.main(["--mode", "runs-analyse", "--run", "no-such-run"])
    with pytest.raises(SystemExit):
        explore.main(["--mode", "runs-analyse", "--drop", "1"])
