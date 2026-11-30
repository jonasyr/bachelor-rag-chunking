"""CLI of the paid robustness runs, E's small-model loader and an end-to-end flow (ADR 0053):
preflight -> prepare -> generate -> rate -> embed -> runs-analyse on a miniature main run, every
paid call answered by a fake client. No test reaches the API or the network."""

import json
import shutil
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_explore_runs import at, main_root  # noqa: F401, F811 (fixture)
from test_explore_runs_cli import _load, _record, loaded, runs_fixture  # noqa: F401 (fixture)
from test_explore_runs_paid import FakeAPI, main_requests  # noqa: F401, F811 (fixture)

import agreement
import config
import explore
import explore_runs
import llm_rater
import run_log
from atomic_csv import read_csv, write_csv
from config import (
    CONTROL_CHUNK_FILES,
    CONTROL_EMBEDDING_FILES,
    EXPLORE_DIR,
    LLM_RATER_DIR,
    PILOT_RUNS_FILE_NAME,
    ROBUST_BUDGET_USD,
    ROBUST_PREFLIGHT_FILE,
    ROBUST_RUNS,
    SCORES_CONTROL_FILE,
    SCORES_FILE,
    SCORING_CHECKS_FILE,
    SCORING_ITEMS_FILE,
    SCORING_SHEET_FILE,
    STRATEGY_IDS,
    STRESS_WEAK_MODEL,
)
from evaluate_answers import SCORES_HEADER, SHEET_HEADER
from scoring_rules import CHECKS_HEADER

EXPERIMENT = ",".join(STRATEGY_IDS)
PAID = ("runs-generate", "runs-rate", "runs-embed")


@pytest.fixture
def no_tree_check(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(explore, "require_clean_tree", lambda: calls.append("cli"))
    monkeypatch.setattr(run_log, "require_clean_tree", lambda: calls.append("step"))
    return calls


# ---------------------------------------------------------------- the paid CLI modes


def test_paid_modes_are_modes():
    for mode in ("runs-preflight", "runs-prepare", *PAID):
        assert mode in explore.MODES
        assert f"--mode {mode}" in explore.__doc__


@pytest.mark.parametrize("mode", ["runs-generate", "runs-rate"])
def test_generate_and_rate_need_a_run(mode, no_tree_check):
    with pytest.raises(SystemExit):
        explore.main(["--mode", mode])
    assert no_tree_check == []


def test_drop_belongs_to_the_preflights(monkeypatch, tmp_path):
    seen = {}

    def preflight(client, root, robust_dir, drop=0, out=print):
        seen.update(client=client, root=root, robust=robust_dir, drop=drop)
        return {"spent_usd": 0.0}

    monkeypatch.setattr(explore_runs, "runs_preflight", preflight)
    monkeypatch.setattr(explore, "robust_client", lambda: "fake-client")
    robust = tmp_path / "robust"
    argv = ["--mode", "runs-preflight", "--drop", "2", "--robust", str(robust)]
    assert explore.main(argv) == 0
    assert seen == {"client": "fake-client", "root": config.ROOT, "robust": robust, "drop": 2}
    with pytest.raises(SystemExit):
        explore.main(["--mode", "runs-rate", "--run", "repeat-rate", "--drop", "1"])


@pytest.mark.parametrize("mode", PAID)
def test_paid_modes_check_the_tree_before_anything(mode, monkeypatch):
    def dirty():
        raise RuntimeError("uncommitted changes")

    def never(*args, **kwargs):
        raise AssertionError("reached a paid step or the client")

    monkeypatch.setattr(explore, "require_clean_tree", dirty)
    monkeypatch.setattr(explore, "robust_client", never)
    for fn in ("generate_run", "rate_run", "embed_run"):
        monkeypatch.setattr(explore_runs, fn, never)
    argv = ["--mode", mode] + ([] if mode == "runs-embed" else ["--run", "repeat-gen"])
    with pytest.raises(RuntimeError, match="uncommitted"):
        explore.main(argv)


def test_paid_modes_call_their_step_and_print_the_spending(
    monkeypatch, tmp_path, capsys, no_tree_check
):
    calls = []
    monkeypatch.setattr(explore, "robust_client", lambda: "fake-client")
    monkeypatch.setattr(explore_runs, "spent_usd", lambda robust_dir: 1.25)
    monkeypatch.setattr(
        explore_runs,
        "generate_run",
        lambda name, client, robust_dir, root: calls.append(("gen", name, client)) or 6,
    )
    monkeypatch.setattr(
        explore_runs,
        "rate_run",
        lambda name, client, robust_dir, root: (
            calls.append(("rate", name, client))
            or {"run": name, "answers": 6, "control_answers": 2}
        ),
    )
    monkeypatch.setattr(
        explore_runs,
        "embed_run",
        lambda client, root, robust_dir: (
            calls.append(("embed", client)) or {"input_tokens": 100, "cost_usd": 0.002}
        ),
    )
    robust = ["--robust", str(tmp_path / "robust")]
    assert explore.main(["--mode", "runs-generate", "--run", "repeat-gen", *robust]) == 0
    assert explore.main(["--mode", "runs-rate", "--run", "judge2-main", *robust]) == 0
    assert explore.main(["--mode", "runs-embed", *robust]) == 0
    assert calls == [
        ("gen", "repeat-gen", "fake-client"),
        ("rate", "judge2-main", "fake-client"),
        ("embed", "fake-client"),
    ]
    assert no_tree_check == ["cli", "cli", "cli"]  # first, in every paid mode
    out = capsys.readouterr().out
    assert out.count(f"bisher 1.25 USD, Budget {ROBUST_BUDGET_USD:.2f} USD") == 3
    assert "repeat-gen: 6 answers" in out and "K0 2" in out


def test_prepare_without_run_prepares_the_preflight_runs(monkeypatch, tmp_path, capsys):
    robust = tmp_path / "robust"
    robust.mkdir()
    (robust / ROBUST_PREFLIGHT_FILE.name).write_text(
        json.dumps({"runs": ["judge2-main", "repeat-rate"]}), encoding="utf-8"
    )
    (robust / "repeat-rate").mkdir()  # prepared before: left as it is
    prepared = []
    monkeypatch.setattr(
        explore_runs,
        "prepare_run",
        lambda name, root, robust_dir: prepared.append(name) or robust_dir / name,
    )
    assert explore.main(["--mode", "runs-prepare", "--robust", str(robust)]) == 0
    assert prepared == ["judge2-main"]
    assert "repeat-rate" in capsys.readouterr().out
    assert (
        explore.main(["--mode", "runs-prepare", "--run", "c3tok-luna", "--robust", str(robust)])
        == 0
    )
    assert prepared == ["judge2-main", "c3tok-luna"]


# ---------------------------------------------------------------- loader fixes (review M1, M2)


def _finished_c3tok_mini(robust: Path) -> None:
    set_dir = robust / "c3tok-mini"
    shutil.copytree(robust / "c3tok-luna", set_dir)
    runs = set_dir / PILOT_RUNS_FILE_NAME
    _record(runs, "generate", "C3", model=STRESS_WEAK_MODEL,
            model_created="2024-07-18T00:00:00+00:00")  # fmt: skip
    _record(runs, llm_rater.STEP, EXPERIMENT, model=config.LLM_RATER_MODEL,
            model_created="2026-09-14T17:12:17+00:00")  # fmt: skip
    pre = robust / ROBUST_PREFLIGHT_FILE.name
    pre.write_text(json.dumps({"runs": list(ROBUST_RUNS), "dropped": []}), encoding="utf-8")


def test_finished_c3tok_mini_without_stress_test_gives_a_note(loaded):  # noqa: F811
    _finished_c3tok_mini(loaded["robust"])
    inputs = _load(loaded)
    mini = inputs["runs"]["c3tok-mini"]
    assert mini is not None and mini["reference"] is None
    assert any("mini-k5" in n for n in inputs["notes"])
    import explore_runs_report

    inputs["paired"] = dict.fromkeys(inputs["paired"])  # the fixture's pairing is a stub
    block = explore_runs_report.build_runs(inputs)
    assert block["c3tok"]["c3tok-mini"] is None


def test_judge_record_without_scores_is_incomplete_not_a_crash(loaded):  # noqa: F811
    runs = loaded["robust"] / "repeat-gen" / PILOT_RUNS_FILE_NAME
    _record(runs, llm_rater.STEP, EXPERIMENT, model=config.LLM_RATER_MODEL,
            model_created="2026-09-14T17:12:17+00:00")  # fmt: skip
    assert not explore_runs.finished(loaded["robust"], "repeat-gen")  # runs-rate may run again
    inputs = _load(loaded)
    assert inputs["runs"]["repeat-gen"] is None
    assert any("repeat-gen" in n and "runs-rate" in n for n in inputs["notes"])
    assert inputs["runs"]["repeat-rate"] is not None  # the others are analysed


def test_judge2_without_k0_scores_is_incomplete(loaded):  # noqa: F811
    j2 = loaded["robust"] / "judge2-main"
    lines = (j2 / PILOT_RUNS_FILE_NAME).read_text(encoding="utf-8").splitlines()
    kept = [x for x in lines if json.loads(x).get("step") != "summarise_control"]
    (j2 / PILOT_RUNS_FILE_NAME).write_text("\n".join(kept) + "\n", encoding="utf-8")
    assert not explore_runs.finished(loaded["robust"], "judge2-main")
    inputs = _load(loaded)
    assert inputs["runs"]["judge2-main"] is None
    assert inputs["paired"]["judge2_judge1"] is None


# ---------------------------------------------------------------- end to end


def _main_analysis_inputs(root: Path, robust: Path, monkeypatch) -> None:
    """The main run's analysis inputs the miniature lacks (hybrid scoring, judge 1's and the
    human's files), made from the fake judge's own files: judge 1 = repeat-rate's checks and
    sheet over the same codes, the human = their first question; `load_inputs` and
    `analysis_data.load` replaced by these (the robustness sets themselves are read for real)."""
    rate = robust / "repeat-rate"
    shutil.copyfile(robust / "judge2-main" / SCORING_ITEMS_FILE.name, at(root, SCORING_ITEMS_FILE))
    llm_dir = at(root, LLM_RATER_DIR)
    llm_dir.mkdir(parents=True, exist_ok=True)
    for name in (SCORING_CHECKS_FILE.name, SCORING_SHEET_FILE.name):
        shutil.copyfile(rate / "llm_rater" / name, llm_dir / name)
    human_q = ["Q001"]
    checks = [r for r in read_csv(llm_dir / SCORING_CHECKS_FILE.name, CHECKS_HEADER)
              if r["code"].rsplit("-", 1)[0] in human_q]  # fmt: skip
    sheet = [r for r in read_csv(llm_dir / SCORING_SHEET_FILE.name, SHEET_HEADER)
             if r["question_id"] in human_q]  # fmt: skip
    write_csv(at(root, SCORING_CHECKS_FILE), CHECKS_HEADER, checks)
    write_csv(at(root, SCORING_SHEET_FILE), SHEET_HEADER, sheet)
    llm = read_csv(rate / SCORES_FILE.name, SCORES_HEADER)
    from control_k0 import CONTROL_SCORES_HEADER

    k0 = read_csv(robust / "judge2-main" / SCORES_CONTROL_FILE.name, CONTROL_SCORES_HEADER)
    data = types.SimpleNamespace(
        scores=pd.DataFrame(
            [r | {"rater": "human" if r["question_id"] in human_q else "llm"} for r in llm]
        ),
        scores_llm=pd.DataFrame(llm),
        scores_control=pd.DataFrame(k0),
        llm_rating={"paired": agreement.pair(checks, sheet, checks, sheet)},
        human_questions=human_q,
    )
    chunk_files = {**{k: at(root, p) for k, p in config.CHUNK_FILES.items()},
                   **{k: at(root, p) for k, p in CONTROL_CHUNK_FILES.items()}}  # fmt: skip
    vector_files = {**{k: at(root, p) for k, p in config.EMBEDDING_FILES.items()},
                    **{k: at(root, p) for k, p in CONTROL_EMBEDDING_FILES.items()}}  # fmt: skip
    from explore_retrieval import load_wanted

    qids, wanted = load_wanted(
        at(root, config.QUESTIONS_FILE), at(root, config.GROUND_TRUTH_FILE),
        at(root, config.SECTIONS_FILE),
    )  # fmt: skip
    ranked, total = explore.rank_all(
        chunk_files, vector_files, at(root, config.QUERY_EMBEDDINGS_FILE), qids
    )
    main = {
        "ranked": ranked, "wanted": wanted, "total": total,
        "groups": {"type": dict.fromkeys(qids, "factual"),
                   "difficulty": {"Q001": "detail", "Q002": "single"}},
        "files": {"scores": at(root, config.SCORES_FILE)},
    }  # fmt: skip
    monkeypatch.setattr(explore, "load_inputs", lambda r: main)
    monkeypatch.setattr(explore.analysis_data, "load", lambda paths, main: data)


def test_end_to_end_preflight_to_analysis(
    main_root,  # noqa: F811
    main_requests,  # noqa: F811
    tmp_path,
    monkeypatch,
    capsys,
    no_tree_check,
):
    root = main_root
    # K1 as a full chunk with its large vector (the miniature has only its text)
    k1 = at(root, CONTROL_CHUNK_FILES["K1"])
    k1.write_text(json.dumps({"chunk_id": "K1_D001_0001", "doc_id": "D001", "strategy": "K1",
                              "text": "tok tok", "start_token": 0, "end_token": 2}) + "\n",
                  encoding="utf-8")  # fmt: skip
    np.savez(at(root, CONTROL_EMBEDDING_FILES["K1"]), ids=np.array(["K1_D001_0001"]),
             vectors=np.array([[1.0, 0.0]]))  # fmt: skip
    api = FakeAPI()
    monkeypatch.setattr(explore, "robust_client", lambda: api)
    robust, out = tmp_path / "robust", tmp_path / "out"
    common = ["--root", str(root), "--robust", str(robust)]
    assert explore.main(["--mode", "runs-preflight", *common]) == 0
    assert explore.main(["--mode", "runs-prepare", *common]) == 0
    for name, run in ROBUST_RUNS.items():
        if run["kind"] == "generate":
            assert explore.main(["--mode", "runs-generate", "--run", name, *common]) == 0
    for name in ROBUST_RUNS:
        assert explore.main(["--mode", "runs-rate", "--run", name, *common]) == 0
    assert explore.main(["--mode", "runs-embed", *common]) == 0
    assert all(explore_runs.finished(robust, n) for n in [*ROBUST_RUNS, config.ROBUST_EMBED_RUN])
    ledger = [
        json.loads(x) for x in (robust / config.ROBUST_LEDGER_FILE_NAME).read_text().splitlines()
    ]
    assert sum(e["cost_usd"] for e in ledger) == pytest.approx(explore_runs.spent_usd(robust))
    assert len(ledger) == 3 + 5 + 1 + 1  # 3 generations, 5 C1-C3 ratings, K0, E
    # no stress test below --sets: c3tok-mini is analysed without its reference cell (M1)
    _main_analysis_inputs(root, robust, monkeypatch)
    sets = at(root, EXPLORE_DIR)
    argv = ["--mode", "runs-analyse", "--out", str(out), "--sets", str(sets), *common]
    assert explore.main(argv) == 0
    block = json.loads((out / "explore.json").read_text(encoding="utf-8"))["robust_runs"]
    assert len(block["noise"]) == len(config.ROBUST_NOISE_COMPARISONS)
    assert all(v is not None for v in block["noise"].values())  # A: every comparison filled
    assert block["c3tok"]["c3tok-luna"] is not None
    assert block["c3tok"]["c3tok-mini"] is None
    assert block["judge2"] is not None
    assert block["judge2"]["agreement"]["judge2_judge1"] is not None  # paired by code
    assert block["embedding"]["small"] is not None and block["embedding"]["large"] is not None
    assert any("mini-k5" in n for n in block["notes"])
    assert not any(config.ROBUST_EMBED_RUN in n for n in block["notes"])
    tables = sorted(p.name for p in (out / "tables").glob("*.tex"))
    assert "explore_embedding.tex" in tables and "explore_noise.tex" in tables
    figures = sorted(p.name for p in (out / "figures").glob("*.pdf"))
    assert "explore_noise.pdf" in figures and "explore_judge2.pdf" in figures
    printed = capsys.readouterr().out
    assert "bisher" in printed and f"Budget {ROBUST_BUDGET_USD:.2f} USD" in printed


def test_small_loader_refuses_a_large_query_beside_small_vectors(
    main_root,  # noqa: F811
    main_requests,  # noqa: F811
    tmp_path,
    monkeypatch,
    no_tree_check,
):
    """E's loader ranks only with E's own vectors: a query file of another model beside the
    small chunk vectors is refused, as `explore_retrieval.rankings` refuses it."""
    from test_explore_runs import _pre

    _, robust = _pre(main_root, tmp_path)
    explore_runs.embed_run(FakeAPI(), main_root, robust)
    small = robust / config.ROBUST_EMBED_RUN
    assert explore.load_small_ranking(robust, main_root, ["Q001", "Q002"]) is not None
    query = small / config.QUERY_EMBEDDINGS_FILE.name
    with np.load(query) as data:
        arrays = {k: data[k] for k in data.files}
    np.savez(query, **(arrays | {"model": np.array(config.EMBEDDING_MODEL)}))
    with pytest.raises(RuntimeError):  # the record no longer covers the file
        explore.load_small_ranking(robust, main_root, ["Q001", "Q002"])
