"""Preflight and condition sets of the exploratory stress test (ADR 0052): free lookups only,
sets laid out like a pilot set with byte-identical copies and honest run records."""

import csv
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import openai
import pytest

import control_k0
import explore
import explore_sets
from config import (
    CATALOGUE_FREEZE_FILE,
    CHUNK_FILES,
    EMBEDDING_RUNS_FILE,
    GENERATED_ANSWERS_CONTROL_FILE,
    GENERATED_ANSWERS_FILE,
    GENERATION_RUNS_FILE,
    GROUND_TRUTH_FILE,
    KEY_POINTS_FILE,
    LLM_MODEL,
    LLM_RATER_MODEL,
    PILOT_RUNS_FILE_NAME,
    QUESTIONS_FILE,
    RAGAS_JOURNAL_SUFFIX,
    RAGAS_SCORES_FILE,
    RETRIEVED_RESULTS_FILE,
    ROOT,
    SCORING_ITEMS_FILE,
    STRATEGY_IDS,
    STRESS_WEAK_MODEL,
    STRESS_WEAK_MODEL_FALLBACK,
    TOP_K,
)
from retrieve import GROUND_TRUTH_HEADER, HEADER, QUESTIONS_HEADER
from run_log import latest_run, require_run, sha256_of

KEYS = list(STRATEGY_IDS)
EXPERIMENT = ",".join(KEYS)
QIDS = ["Q001", "Q002"]
LUNA_CREATED = 1_789_000_000
SOL_CREATED = 1_788_000_000
WEAK_CREATED = 1_721_000_000


def iso(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, UTC).isoformat()


def at(root: Path, path: Path) -> Path:
    return root / path.relative_to(ROOT)


def _csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def _jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


@pytest.fixture
def main_root(tmp_path):
    """A main checkout in miniature: frozen catalogue, key points, top-5 retrieval, answers and
    the records of generate, LLM rater, RAGAS (with its journal)."""
    root = tmp_path / "main"
    q, gt = at(root, QUESTIONS_FILE), at(root, GROUND_TRUTH_FILE)
    _csv(
        q,
        QUESTIONS_HEADER,
        [[qid, f"How does {qid} work?", "factual", "single", ""] for qid in QIDS],
    )
    _csv(gt, GROUND_TRUTH_HEADER, [[qid, "It works.", "D001", "D001#a"] for qid in QIDS])
    freeze = at(root, CATALOGUE_FREEZE_FILE)
    freeze.write_text(
        json.dumps(
            {"date": "2026-11-16", "sha256": {q.name: sha256_of(q), gt.name: sha256_of(gt)}}
        ),
        encoding="utf-8",
    )
    kp = at(root, KEY_POINTS_FILE)
    _csv(kp, ["question_id", "point", "text"], [[qid, 1, "core"] for qid in QIDS])
    items = at(root, SCORING_ITEMS_FILE)
    items.write_text('{"code": "Q001-A"}\n', encoding="utf-8")
    chunks = {}
    for key, path in CHUNK_FILES.items():
        f = at(root, path)
        ids = [f"{key}_D001_{n:04d}" for n in range(1, 8)]
        _jsonl(f, [{"chunk_id": c, "strategy": STRATEGY_IDS[key], "text": "x"} for c in ids])
        chunks[key] = ids
    results = at(root, RETRIEVED_RESULTS_FILE)
    rows = []
    for qid in QIDS:
        for key in KEYS:
            # ranks deliberately not in chunk order, so a prefix must go by rank
            order = list(reversed(chunks[key][:TOP_K])) if qid == "Q002" else chunks[key][:TOP_K]
            for rank, cid in enumerate(order, start=1):
                rows.append([qid, key, rank, cid, f"{0.9 - rank / 100:.6f}", rank % 2])
    _csv(results, HEADER, rows)
    chunk_paths = [at(root, CHUNK_FILES[k]) for k in KEYS]
    _jsonl(
        at(root, EMBEDDING_RUNS_FILE),
        [
            {
                "step": "retrieve",
                "strategy": EXPERIMENT,
                "inputs_sha256": {p.name: sha256_of(p) for p in [q, gt, *chunk_paths]},
                "outputs_sha256": {results.name: sha256_of(results)},
            }
        ],
    )
    answers_header = [
        "question_id",
        "strategy",
        "answer",
        "sources",
        "prompt_tokens",
        "completion_tokens",
    ]
    _csv(
        at(root, GENERATED_ANSWERS_FILE),
        answers_header,
        [[qid, key, "A.", "", 2600, 90] for qid in QIDS for key in KEYS],
    )
    _csv(
        at(root, GENERATED_ANSWERS_CONTROL_FILE),
        answers_header,
        [[qid, "K0", "A.", "", 70, 50] for qid in QIDS],
    )
    _jsonl(
        at(root, GENERATION_RUNS_FILE),
        [
            {
                "step": "generate",
                "strategy": EXPERIMENT,
                "model": LLM_MODEL,
                "model_created": iso(LUNA_CREATED),
                "inputs_sha256": {p.name: sha256_of(p) for p in [results, q, gt, *chunk_paths]},
                "outputs_sha256": {
                    p.name: sha256_of(p)
                    for p in [
                        at(root, GENERATED_ANSWERS_FILE),
                        at(root, GENERATED_ANSWERS_CONTROL_FILE),
                    ]
                },
            },
            {
                "step": "key_points",
                "strategy": EXPERIMENT,
                "date": "2026-11-26",
                "outputs_sha256": {kp.name: sha256_of(kp), items.name: sha256_of(items)},
            },
            {
                "step": "llm_rater",
                "strategy": EXPERIMENT,
                "model": LLM_RATER_MODEL,
                "model_created": iso(SOL_CREATED),
                "answers": 6,
                "prompt_tokens": 18000,
                "completion_tokens": 600,
            },
            {
                "step": "llm_rater_control",
                "strategy": "K0",
                "model": LLM_RATER_MODEL,
                "model_created": iso(SOL_CREATED),
                "answers": 2,
                "prompt_tokens": 1400,
                "completion_tokens": 200,
            },
            {
                "step": "ragas",
                "strategy": EXPERIMENT,
                "judge_model": LLM_RATER_MODEL,
                "model_created": iso(SOL_CREATED),
                "rows": 6,
                "judge_prompt_tokens": 100000,
                "judge_completion_tokens": 6000,
                "embedding_tokens": 200,
            },
        ],
    )
    calls = [
        {"job": f"Q001/C1/{m}", "path": "/v1/chat/completions", "status": 200, "request": {},
         "response": {"usage": {"prompt_tokens": p, "completion_tokens": c}}}
        for m, p, c in [
            ("faithfulness", 300, 40),
            ("response_relevancy", 100, 10),
            ("context_precision", 450, 30),
            ("context_recall", 150, 20),
        ]
    ]  # fmt: skip
    journal = at(root, RAGAS_SCORES_FILE)
    _jsonl(
        journal.with_name(journal.stem + RAGAS_JOURNAL_SUFFIX),
        [{"kind": "start"}, {"kind": "batch", "items": [], "calls": calls}],
    )
    return root


class FakeModels:
    def __init__(self, created: dict[str, int], log: list):
        self.created, self.log = created, log

    def retrieve(self, model: str):
        self.log.append(("models.retrieve", model))
        if model not in self.created:
            request = httpx.Request("GET", f"https://api.example/v1/models/{model}")
            raise openai.NotFoundError(
                "model not found", response=httpx.Response(404, request=request), body=None
            )
        return type("Model", (), {"created": self.created[model]})()


class FakeClient:
    """Only `models.retrieve` exists; touching anything else (a paid call) fails the test."""

    def __init__(self, created: dict[str, int] | None = None):
        self.log: list = []
        self.models = FakeModels(
            created
            if created is not None
            else {
                LLM_MODEL: LUNA_CREATED,
                LLM_RATER_MODEL: SOL_CREATED,
                STRESS_WEAK_MODEL: WEAK_CREATED,
            },
            self.log,
        )

    def __getattr__(self, name):
        raise AssertionError(f"preflight touched client.{name}: only models.retrieve is free")


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_conditions_from_config():
    c = explore_sets.CONDITIONS
    assert sorted(c) == ["luna-k1", "luna-k3", "mini-k1", "mini-k3", "mini-k5"]
    assert {n: (v["model"], v["k"]) for n, v in c.items()} == {
        "luna-k1": (LLM_MODEL, 1),
        "luna-k3": (LLM_MODEL, 3),
        "mini-k1": (STRESS_WEAK_MODEL, 1),
        "mini-k3": (STRESS_WEAK_MODEL, 3),
        "mini-k5": (STRESS_WEAK_MODEL, 5),
    }
    assert [n for n, v in c.items() if v["with_control"]] == ["mini-k5"]
    assert all(v["reasoning_effort"] is None for n, v in c.items() if n.startswith("mini"))
    assert all(not v["strict_fingerprint"] for n, v in c.items() if n.startswith("mini"))
    context = [n for n, v in c.items() if "context_recall" in v["ragas_metrics"]]
    assert context == ["luna-k1", "luna-k3"]


def test_prefix_keeps_first_k_by_rank(main_root, tmp_path):
    set_dir = explore_sets.prepare("luna-k1", root=main_root, out_dir=tmp_path / "explore")
    main = _rows(at(main_root, RETRIEVED_RESULTS_FILE))
    rows = _rows(set_dir / RETRIEVED_RESULTS_FILE.name)
    assert {r["rank"] for r in rows} == {"1"}
    assert sorted((r["question_id"], r["strategy"]) for r in rows) == sorted(
        (q, k) for q in QIDS for k in KEYS
    )
    assert rows == [r for r in main if r["rank"] == "1"]  # same rows, same order, by rank
    k3 = _rows(
        explore_sets.prepare("mini-k3", root=main_root, out_dir=tmp_path / "explore")
        / RETRIEVED_RESULTS_FILE.name
    )
    assert k3 == [r for r in main if int(r["rank"]) <= 3]
    assert explore_sets.prefix_rows(main, 1)[1]["chunk_id"] == main[5]["chunk_id"]


def test_prepare_refuses_existing_dir(main_root, tmp_path):
    out = tmp_path / "explore"
    explore_sets.prepare("luna-k1", root=main_root, out_dir=out)
    before = {p: p.read_bytes() for p in (out / "luna-k1").iterdir()}
    with pytest.raises(FileExistsError):
        explore_sets.prepare("luna-k1", root=main_root, out_dir=out)
    assert {p: p.read_bytes() for p in (out / "luna-k1").iterdir()} == before


def test_prepare_refuses_unknown_condition(main_root, tmp_path):
    with pytest.raises(ValueError, match="unknown condition"):
        explore_sets.prepare("luna-k2", root=main_root, out_dir=tmp_path)


def test_prepare_copies_are_byte_identical(main_root, tmp_path):
    set_dir = explore_sets.prepare("mini-k5", root=main_root, out_dir=tmp_path / "explore")
    for path in (QUESTIONS_FILE, GROUND_TRUTH_FILE, KEY_POINTS_FILE, CATALOGUE_FREEZE_FILE):
        assert sha256_of(set_dir / path.name) == sha256_of(at(main_root, path))
    # k = 5: the prefix is the whole main ranking
    assert sha256_of(set_dir / RETRIEVED_RESULTS_FILE.name) == sha256_of(
        at(main_root, RETRIEVED_RESULTS_FILE)
    )
    assert not list(tmp_path.glob("explore/.*"))  # no temporary folder left


def test_prepare_records(main_root, tmp_path):
    set_dir = explore_sets.prepare("luna-k3", root=main_root, out_dir=tmp_path / "explore")
    runs = set_dir / PILOT_RUNS_FILE_NAME
    # the main key-point freeze is carried verbatim; the copy step is logged with both hashes
    main_kp = latest_run(at(main_root, GENERATION_RUNS_FILE), "key_points", EXPERIMENT)
    carried = latest_run(runs, "key_points", EXPERIMENT)
    assert {k: v for k, v in carried.items() if k != "copied_from"} == main_kp
    copy = latest_run(runs, "explore_copy", EXPERIMENT)
    assert copy["inputs_sha256"] == copy["outputs_sha256"]
    # the prefix record is what generate(retrieval_step="explore_prefix") will check (Task 6)
    chunk_paths = [at(main_root, CHUNK_FILES[k]) for k in KEYS]
    record = require_run(
        runs,
        "explore_prefix",
        EXPERIMENT,
        [set_dir / QUESTIONS_FILE.name, set_dir / GROUND_TRUTH_FILE.name, *chunk_paths],
        [set_dir / RETRIEVED_RESULTS_FILE.name],
    )
    assert record["k"] == 3 and record["condition"] == "luna-k3"
    assert record["source_sha256"] == sha256_of(at(main_root, RETRIEVED_RESULTS_FILE))
    assert latest_run(runs, "retrieve", EXPERIMENT) is None  # no record of a step that never ran
    assert latest_run(runs, "generate", EXPERIMENT) is None
    # K0 scaffold reads the frozen key points through the carried record
    points = control_k0.frozen_key_points(set_dir / KEY_POINTS_FILE.name, runs)
    assert sorted(points) == QIDS


def test_prepare_refuses_changed_main_catalogue(main_root, tmp_path):
    q = at(main_root, QUESTIONS_FILE)
    q.write_text(q.read_text(encoding="utf-8") + "Q003,New?,factual,single,\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="freeze"):
        explore_sets.prepare("luna-k1", root=main_root, out_dir=tmp_path / "explore")
    assert not (tmp_path / "explore" / "luna-k1").exists()


def test_prepare_refuses_results_of_another_retrieval(main_root, tmp_path):
    r = at(main_root, RETRIEVED_RESULTS_FILE)
    r.write_text(r.read_text(encoding="utf-8").replace("0.890000", "0.880000"), encoding="utf-8")
    with pytest.raises(RuntimeError, match="retrieve"):
        explore_sets.prepare("luna-k1", root=main_root, out_dir=tmp_path / "explore")


def test_preflight_unchanged_models(main_root, capsys):
    client = FakeClient()
    result = explore_sets.preflight(client, root=main_root)
    assert result["luna_changed"] is False and result["judge_changed"] is False
    assert result["weak_model"] == STRESS_WEAK_MODEL
    assert result["conditions"] == sorted(explore_sets.CONDITIONS)
    assert result["estimate_usd"] > 0
    out = capsys.readouterr().out
    assert "Vorabprüfung" in out and "USD" in out


def test_preflight_flags_changed_luna(main_root):
    client = FakeClient(
        {
            LLM_MODEL: LUNA_CREATED + 60,
            LLM_RATER_MODEL: SOL_CREATED,
            STRESS_WEAK_MODEL: WEAK_CREATED,
        }
    )
    unchanged = explore_sets.preflight(FakeClient(), root=main_root)
    result = explore_sets.preflight(client, root=main_root)
    assert result["luna_changed"] is True and result["judge_changed"] is False
    assert "luna-k5" in result["conditions"]
    assert result["estimate_usd"] > unchanged["estimate_usd"]


def test_preflight_flags_changed_judge(main_root):
    client = FakeClient(
        {LLM_MODEL: LUNA_CREATED, LLM_RATER_MODEL: SOL_CREATED + 1, STRESS_WEAK_MODEL: WEAK_CREATED}
    )
    unchanged = explore_sets.preflight(FakeClient(), root=main_root)
    result = explore_sets.preflight(client, root=main_root)
    assert result["judge_changed"] is True and result["luna_changed"] is False
    assert result["rerate_main_k5"] is True and "luna-k5" not in result["conditions"]
    assert result["estimate_usd"] > unchanged["estimate_usd"]


def test_preflight_uses_fallback_only_when_primary_missing(main_root):
    present = FakeClient(
        {
            LLM_MODEL: LUNA_CREATED,
            LLM_RATER_MODEL: SOL_CREATED,
            STRESS_WEAK_MODEL: WEAK_CREATED,
            STRESS_WEAK_MODEL_FALLBACK: WEAK_CREATED + 5,
        }
    )
    assert explore_sets.preflight(present, root=main_root)["weak_model"] == STRESS_WEAK_MODEL
    assert ("models.retrieve", STRESS_WEAK_MODEL_FALLBACK) not in present.log
    missing = FakeClient(
        {LLM_MODEL: LUNA_CREATED, LLM_RATER_MODEL: SOL_CREATED, STRESS_WEAK_MODEL_FALLBACK: 1}
    )
    assert (
        explore_sets.preflight(missing, root=main_root)["weak_model"] == STRESS_WEAK_MODEL_FALLBACK
    )
    neither = FakeClient({LLM_MODEL: LUNA_CREATED, LLM_RATER_MODEL: SOL_CREATED})
    with pytest.raises(RuntimeError, match="neither"):
        explore_sets.preflight(neither, root=main_root)


def test_preflight_other_errors_do_not_fall_back(main_root):
    client = FakeClient()

    def fail(model):
        raise openai.APIConnectionError(request=httpx.Request("GET", "https://api.example"))

    client.models.retrieve = fail
    with pytest.raises(openai.APIConnectionError):
        explore_sets.preflight(client, root=main_root)


def test_preflight_makes_no_paid_call(main_root, tmp_path):
    client = FakeClient()
    before = sorted(p for p in main_root.rglob("*"))
    explore_sets.preflight(client, root=main_root)
    assert client.log and all(call == "models.retrieve" for call, _ in client.log)
    assert sorted(p for p in main_root.rglob("*")) == before  # writes nothing


def test_estimate_formula(main_root):
    """Generation: fixed part (K0 prompt + extra template tokens) plus context x k / TOP_K,
    completions at LLM_MAX_TOKENS; rater and RAGAS at the main run's per-answer tokens."""
    est = explore_sets.estimate(explore_sets.CONDITIONS, root=main_root)
    by = {r["condition"]: r for r in est["rows"]}
    assert by["luna-k1"]["generation_usd"] < by["luna-k3"]["generation_usd"]
    assert by["mini-k5"]["generation_usd"] > by["mini-k3"]["generation_usd"]  # k and K0
    assert by["luna-k1"]["ragas_usd"] > by["mini-k1"]["ragas_usd"]  # context metrics once per k
    assert by["luna-k1"]["ragas_usd"] < by["luna-k3"]["ragas_usd"]  # one precision call per chunk
    assert by["mini-k1"]["ragas_usd"] == pytest.approx(by["mini-k5"]["ragas_usd"])
    assert by["mini-k5"]["rater_usd"] > by["mini-k3"]["rater_usd"]  # K0 rated too
    assert est["total_usd"] == pytest.approx(est["raw_usd"] * explore_sets.STRESS_COST_MARGIN)


def test_cli_prepare_and_preflight(main_root, tmp_path, monkeypatch, capsys):
    out = tmp_path / "sets"
    assert (
        explore.main(
            [
                "--mode",
                "prepare",
                "--condition",
                "luna-k1",
                "--root",
                str(main_root),
                "--sets",
                str(out),
            ]
        )
        == 0
    )
    assert (out / "luna-k1" / RETRIEVED_RESULTS_FILE.name).exists()
    monkeypatch.setattr(explore_sets.llm_client, "_openai_client", lambda: FakeClient())
    argv = ["--mode", "preflight", "--root", str(main_root), "--sets", str(out)]
    assert explore.main(argv) == 0
    assert "Vorabprüfung" in capsys.readouterr().out
    assert json.loads((out / "preflight.json").read_text(encoding="utf-8"))["weak_model"]


def test_preflight_under_budget_says_so_and_stores_the_verdict(main_root, tmp_path, capsys):
    out_file = tmp_path / "sets" / "preflight.json"
    result = explore_sets.preflight(FakeClient(), root=main_root, out_file=out_file)
    assert result["over_budget"] is False and result["dropped"] == []
    assert result["budget_usd"] == explore_sets.STRESS_BUDGET_USD
    stored = json.loads(out_file.read_text(encoding="utf-8"))
    for key in ("over_budget", "estimate_usd", "budget_usd", "dropped"):
        assert stored[key] == result[key]
    assert "Schätzung im Budget:" in capsys.readouterr().out


def test_preflight_over_budget_prints_the_verdict(main_root, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", 1e-9)
    out_file = tmp_path / "sets" / "preflight.json"
    result = explore_sets.preflight(FakeClient(), root=main_root, out_file=out_file)
    assert result["over_budget"] is True
    assert json.loads(out_file.read_text(encoding="utf-8"))["over_budget"] is True
    out = capsys.readouterr().out
    line = next(x for x in out.splitlines() if "Schätzung über Budget:" in x)
    assert f"{result['estimate_usd']:.2f} USD > {1e-9:.2f} USD" in line
    assert "STRESS_BUDGET_USD" in out and "--drop" in out


def test_preflight_drop_removes_the_first_conditions_of_the_order(main_root, tmp_path):
    full = explore_sets.preflight(FakeClient(), root=main_root, out=lambda _: None)
    out_file = tmp_path / "sets" / "preflight.json"
    result = explore_sets.preflight(
        FakeClient(), root=main_root, out=lambda _: None, out_file=out_file, drop=2
    )
    order = explore_sets.STRESS_DROP_ORDER
    assert result["dropped"] == list(order[:2])
    assert set(result["conditions"]) == set(full["conditions"]) - set(order[:2])
    assert {r["condition"] for r in result["estimate"]["rows"]} == set(result["conditions"])
    assert result["estimate_usd"] < full["estimate_usd"]
    assert json.loads(out_file.read_text(encoding="utf-8"))["dropped"] == list(order[:2])
    assert explore_sets.planned(tmp_path / "sets") == sorted(result["conditions"])


def test_preflight_drop_can_bring_the_estimate_within_budget(main_root, monkeypatch):
    full = explore_sets.preflight(FakeClient(), root=main_root, out=lambda _: None)
    by = {r["condition"]: r["total_usd"] for r in full["estimate"]["rows"]}
    first = explore_sets.STRESS_DROP_ORDER[0]
    budget = full["estimate_usd"] - by[first] * explore_sets.STRESS_COST_MARGIN / 2
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", budget)
    assert explore_sets.preflight(FakeClient(), root=main_root, out=lambda _: None)["over_budget"]
    dropped = explore_sets.preflight(FakeClient(), root=main_root, out=lambda _: None, drop=1)
    assert dropped["over_budget"] is False


@pytest.mark.parametrize("drop", [-1, 4])  # the order has three conditions
def test_preflight_refuses_a_drop_outside_the_order(main_root, drop):
    with pytest.raises(ValueError, match="STRESS_DROP_ORDER"):
        explore_sets.preflight(FakeClient(), root=main_root, out=lambda _: None, drop=drop)


def test_cli_preflight_drop(main_root, tmp_path, monkeypatch, capsys):
    out = tmp_path / "sets"
    monkeypatch.setattr(explore_sets.llm_client, "_openai_client", lambda: FakeClient())
    argv = ["--mode", "preflight", "--root", str(main_root), "--sets", str(out), "--drop", "1"]
    assert explore.main(argv) == 0
    stored = json.loads((out / "preflight.json").read_text(encoding="utf-8"))
    assert stored["dropped"] == [explore_sets.STRESS_DROP_ORDER[0]]
    assert "nicht durchgeführt (Budget)" in capsys.readouterr().out


def test_estimate_has_no_extra_rerate_row(main_root):
    import inspect

    assert "rerate_main_k5" not in inspect.signature(explore_sets.estimate).parameters
    est = explore_sets.estimate(explore_sets.CONDITIONS, root=main_root)
    assert [r["condition"] for r in est["rows"]] == list(explore_sets.CONDITIONS)


def test_generation_estimate_is_the_generation_row(main_root):
    est = explore_sets.estimate(explore_sets.CONDITIONS, root=main_root)
    for row in est["rows"]:
        cond = explore_sets.CONDITIONS[row["condition"]]
        got = explore_sets.generation_estimate(cond, main_root)
        assert got == pytest.approx(row["generation_usd"])


def test_prepare_marks_the_key_point_freeze_as_copied(main_root, tmp_path):
    set_dir = explore_sets.prepare("luna-k1", root=main_root, out_dir=tmp_path / "explore")
    carried = latest_run(set_dir / PILOT_RUNS_FILE_NAME, "key_points", EXPERIMENT)
    main_kp = latest_run(at(main_root, GENERATION_RUNS_FILE), "key_points", EXPERIMENT)
    assert carried == main_kp | {"copied_from": "main"}
