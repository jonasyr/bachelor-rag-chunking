"""Exploratory robustness runs (ADR 0053): run definitions, budget accounting below
config.ROBUST_DIR only, preflight with the model-change drop rules and set preparation. No test
calls the API: the preflight's model lookups go to a fake client."""

import json
from pathlib import Path

import pytest

import config
import explore_runs
from config import (
    C3TOK_MAX_K,
    EXPLORE_KS,
    JUDGE2_MODEL,
    LLM_MODEL,
    LLM_RATER_MODEL,
    PILOT_RUNS_FILE_NAME,
    ROBUST_BUDGET_USD,
    ROBUST_DROP_ORDER,
    ROBUST_RUNS,
    STRATEGY_IDS,
    STRESS_COST_MARGIN,
    STRESS_WEAK_MODEL,
)

KEYS = tuple(STRATEGY_IDS)
EXPERIMENT = ",".join(KEYS)


def _jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


# ---------------------------------------------------------------- Task 1: definitions, budget


def test_run_definitions_from_config():
    assert sorted(ROBUST_RUNS) == sorted(
        ["repeat-rate", "repeat-gen", "c3tok-luna", "c3tok-mini", "judge2-main"]
    )
    assert ROBUST_DROP_ORDER == (
        "judge2-main", "c3tok-mini", "c3tok-luna", "repeat-gen", "repeat-rate",
    )  # fmt: skip
    assert set(ROBUST_DROP_ORDER) == set(ROBUST_RUNS)
    r = ROBUST_RUNS
    assert {n: v["kind"] for n, v in r.items()} == {
        "repeat-rate": "rate",
        "repeat-gen": "generate",
        "c3tok-luna": "generate",
        "c3tok-mini": "generate",
        "judge2-main": "rate",
    }
    assert r["repeat-gen"]["generator"] == LLM_MODEL
    assert r["c3tok-luna"]["generator"] == LLM_MODEL
    assert r["c3tok-mini"]["generator"] == STRESS_WEAK_MODEL
    assert r["repeat-rate"]["generator"] is None and r["judge2-main"]["generator"] is None
    assert r["judge2-main"]["judge"] == JUDGE2_MODEL
    assert all(v["judge"] == LLM_RATER_MODEL for n, v in r.items() if n != "judge2-main")
    assert [n for n, v in r.items() if v["with_control"]] == ["judge2-main"]  # only C rates K0
    assert r["repeat-gen"]["context"] == "main-top5"
    assert r["c3tok-luna"]["context"] == r["c3tok-mini"]["context"] == "c3tok"
    assert r["repeat-rate"]["context"] is None and r["judge2-main"]["context"] is None
    for name in ("repeat-rate", "repeat-gen", "judge2-main"):
        assert tuple(r[name]["strategies"]) == KEYS
    assert tuple(r["c3tok-luna"]["strategies"]) == (config.C3TOK_STRATEGY,)
    assert tuple(r["c3tok-mini"]["strategies"]) == (config.C3TOK_STRATEGY,)


def test_robust_constants():
    assert config.ROBUST_DIR == config.EXPLORE_DIR / "robust"
    assert ROBUST_BUDGET_USD == 9.0
    assert C3TOK_MAX_K == max(EXPLORE_KS)
    assert JUDGE2_MODEL == "gpt-4.1-2025-04-14" and JUDGE2_MODEL != LLM_RATER_MODEL
    assert (config.JUDGE2_PRICE_INPUT_PER_MTOK, config.JUDGE2_PRICE_OUTPUT_PER_MTOK) == (2.0, 8.0)
    assert config.EMBED_SMALL_MODEL == "text-embedding-3-small"
    assert config.EMBED_SMALL_DIMENSIONS == 1536
    assert config.EMBED_SMALL_PRICE_PER_MTOK == 0.02
    assert config.EMBED_SMALL_MODEL != config.EMBEDDING_MODEL
    assert config.ROBUST_EMBED_RUN not in ROBUST_RUNS


def test_large_file_hook_excludes_embed_small():
    import re

    text = (Path(__file__).resolve().parent.parent / ".pre-commit-config.yaml").read_text()
    hook = text[text.index("check-added-large-files") :]
    pattern = re.search(r"exclude: (\S+)", hook).group(1)
    prefix = f"data/explore/robust/{config.ROBUST_EMBED_RUN}/"
    assert re.search(pattern, prefix + "embeddings_c1.npz")
    assert re.search(pattern, prefix + "query_embeddings.npz")
    # still excluded as before: main vectors and journals of the sets
    assert re.search(pattern, "data/processed/embeddings_c1.npz")
    assert re.search(pattern, "data/explore/robust/repeat-gen/generation_journal.jsonl")
    assert not re.search(pattern, "data/explore/robust/repeat-gen/generated_answers.csv")


def _record(runs: Path, cost: float, step: str = "generate") -> None:
    with runs.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"step": step, "strategy": EXPERIMENT, "cost_usd": cost}) + "\n")


def test_spent_counts_only_runs_below_robust(tmp_path):
    explore = tmp_path / "explore"
    robust = explore / "robust"
    # a stress-test set beside robust/ with its record and an uncovered journal: never counted
    stress = explore / "mini-k5"
    stress.mkdir(parents=True)
    _record(stress / PILOT_RUNS_FILE_NAME, 17.28)
    _jsonl(
        stress / "generation_journal.jsonl",
        [
            {"kind": "start", "step": "generate", "price_per_mtok": [1.0, 1.0]},
            {"kind": "item", "prompt_tokens": 1_000_000, "completion_tokens": 0},
        ],
    )
    assert explore_runs.spent_usd(robust) == 0.0  # no robust folder yet
    (robust / "repeat-rate").mkdir(parents=True)
    _record(robust / "repeat-rate" / PILOT_RUNS_FILE_NAME, 0.9, "llm_rater")
    (robust / config.ROBUST_EMBED_RUN).mkdir(parents=True)
    _record(robust / config.ROBUST_EMBED_RUN / PILOT_RUNS_FILE_NAME, 0.03, "embed")
    assert explore_runs.spent_usd(robust) == pytest.approx(0.93)


def test_spent_charges_uncovered_journals_at_their_judge(tmp_path):
    robust = tmp_path / "robust"
    set_dir = robust / "judge2-main"
    journal = set_dir / "llm_rater" / "llm_rater_journal.jsonl"
    entries = [
        {"kind": "start", "step": "llm_rater", "model": JUDGE2_MODEL},
        {"kind": "session"},
        {"kind": "item", "code": "Q1-A", "prompt_tokens": 1_000_000, "completion_tokens": 100_000},
    ]
    _jsonl(journal, entries)
    # judge 2 at 2.0 / 8.0 USD per 1M tokens, not the main judge's prices
    assert explore_runs.spent_usd(robust) == pytest.approx(2.0 + 0.8)
    # covered by a record: its cost_usd counts, the journal no longer does
    from run_log import sha256_of

    record = {"step": "llm_rater", "strategy": EXPERIMENT, "cost_usd": 2.8,
              "outputs_sha256": {journal.name: sha256_of(journal)}}  # fmt: skip
    _jsonl(set_dir / PILOT_RUNS_FILE_NAME, [record])
    assert explore_runs.spent_usd(robust) == pytest.approx(2.8)
    # a main-judge journal at the main judge's prices
    other = robust / "repeat-rate" / "llm_rater" / "llm_rater_journal.jsonl"
    _jsonl(other, [{**entries[0], "model": LLM_RATER_MODEL}, *entries[1:]])
    main_judge = (
        1_000_000 * config.RAGAS_JUDGE_PRICE_INPUT_PER_MTOK
        + 100_000 * config.RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK
    ) / 1_000_000
    assert explore_runs.spent_usd(robust) == pytest.approx(2.8 + main_judge)


def test_require_budget_refuses_and_names_both_numbers(tmp_path):
    robust = tmp_path / "robust"
    (robust / "repeat-rate").mkdir(parents=True)
    _record(robust / "repeat-rate" / PILOT_RUNS_FILE_NAME, 8.0)
    fits = (ROBUST_BUDGET_USD - 8.0) / STRESS_COST_MARGIN
    got = explore_runs.require_budget(fits * 0.99, robust, "repeat-gen")
    assert got["spent_usd"] == pytest.approx(8.0)
    assert got["budget_usd"] == ROBUST_BUDGET_USD
    with pytest.raises(RuntimeError) as err:
        explore_runs.require_budget(fits * 1.01, robust, "repeat-gen")
    message = str(err.value)
    assert "8.00" in message  # spent
    assert f"{fits * 1.01 * STRESS_COST_MARGIN:.2f}" in message  # estimate with margin
    assert f"{ROBUST_BUDGET_USD:.2f}" in message and "repeat-gen" in message


# ---------------------------------------------------------------- fixture: a main run in miniature

QIDS = ["Q001", "Q002"]
LUNA_CREATED = 1_789_000_000
SOL_CREATED = 1_788_000_000
WEAK_CREATED = 1_721_000_000
JUDGE2_CREATED = 1_744_000_000
EMBED_SMALL_CREATED = 1_705_000_000
N_CHUNKS = 10
C1_SIZE = 100  # every C1 chunk: the C1 top-5 sums to 500 tokens
# C3 chunk sizes by chunk number; Q001 ranks chunks 1..10, Q002 10..1
C3_SIZES = [150, 200, 120, 300, 80, 60, 400, 50, 70, 90]
# data-shaped (main run 2026-11-16/27): prompt tokens per answer and the judge's tokens per answer
MAIN_PROMPT = {"C1": 2509, "C2": 2552, "C3": 2129}
RATER_PER_ANSWER = (3066, 92)
RATER_K0_PER_ANSWER = (682, 94)
# the relevant section of every question: tokens 0-300 of D001
SECTION = {"section_id": "D001#a", "doc_id": "D001", "start_token": 0, "end_token": 300}


def iso(seconds: int) -> str:
    from datetime import UTC, datetime

    return datetime.fromtimestamp(seconds, UTC).isoformat()


def at(root: Path, path: Path) -> Path:
    return root / path.relative_to(config.ROOT)


def _csv(path: Path, header: list[str], rows: list[list]) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def _judge_usd(prompt: float, completion: float, model: str = LLM_RATER_MODEL) -> float:
    return explore_runs._cost(prompt, completion, explore_runs.JUDGE_PRICES[model])


@pytest.fixture
def main_root(tmp_path):
    """A main checkout in miniature with vectors: frozen catalogue, key points, chunks with
    token ranges, vectors whose exact ranking is the top-5 file, answers, and the records of
    retrieve, generate, key points and both judge steps (data-shaped token counts), plus the
    stress test's mini-k5 generation record."""
    import numpy as np

    from generate import ANSWERS_HEADER
    from relevance import is_relevant
    from retrieve import GROUND_TRUTH_HEADER, HEADER, QUESTIONS_HEADER
    from run_log import sha256_of
    from vector_index import exact_top_k

    root = tmp_path / "main"
    q, gt = at(root, config.QUESTIONS_FILE), at(root, config.GROUND_TRUTH_FILE)
    _csv(q, QUESTIONS_HEADER, [[i, f"How does {i} work?", "factual", "single", ""] for i in QIDS])
    _csv(gt, GROUND_TRUTH_HEADER, [[i, "It works.", "D001", "D001#a"] for i in QIDS])
    freeze = at(root, config.CATALOGUE_FREEZE_FILE)
    freeze.write_text(
        json.dumps(
            {"date": "2026-11-16", "sha256": {q.name: sha256_of(q), gt.name: sha256_of(gt)}}
        ),
        encoding="utf-8",
    )
    kp = at(root, config.KEY_POINTS_FILE)
    _csv(kp, ["question_id", "point", "text"], [[i, 1, "core"] for i in QIDS])
    items = at(root, config.SCORING_ITEMS_FILE)
    items.write_text('{"code": "Q001-A"}\n', encoding="utf-8")
    angles = {n: n / 10 for n in range(1, N_CHUNKS + 1)}  # chunk n at angle n/10 rad
    chunk_paths, vector_paths, ids, by_id = {}, {}, {}, {}
    for key in KEYS:
        sizes = C3_SIZES if key == config.C3TOK_STRATEGY else [C1_SIZE] * N_CHUNKS
        start, records = 0, []
        for n, size in enumerate(sizes, start=1):
            text = " ".join(["tok"] * size)
            records.append({"chunk_id": f"{key}_D001_{n:04d}", "doc_id": "D001",
                            "strategy": STRATEGY_IDS[key], "text": text,
                            "start_token": start, "end_token": start + size})  # fmt: skip
            start += size
        chunk_paths[key] = at(root, config.CHUNK_FILES[key])
        _jsonl(chunk_paths[key], records)
        ids[key] = [r["chunk_id"] for r in records]
        by_id |= {r["chunk_id"]: r for r in records}
        vector_paths[key] = at(root, config.EMBEDDING_FILES[key])
        vectors = np.array([[np.cos(angles[n]), np.sin(angles[n])] for n in angles])
        np.savez(vector_paths[key], ids=np.array(ids[key]), vectors=vectors)
    query = at(root, config.QUERY_EMBEDDINGS_FILE)
    qvec = {"Q001": [1.0, 0.0], "Q002": [np.cos(1.1), np.sin(1.1)]}  # Q002 ranks 10..1
    np.savez(query, ids=np.array(QIDS), vectors=np.array([qvec[i] for i in QIDS]))
    sections = at(root, config.SECTIONS_FILE)
    _jsonl(sections, [SECTION])
    results = at(root, config.RETRIEVED_RESULTS_FILE)
    rows = []
    for qid in QIDS:
        for key in KEYS:
            vectors = np.array([[np.cos(angles[n]), np.sin(angles[n])] for n in angles])
            hits = exact_top_k(ids[key], vectors, np.array(qvec[qid]), config.TOP_K)
            for rank, (cid, score) in enumerate(hits, start=1):
                hit = is_relevant(by_id[cid], [SECTION], config.RELEVANCE_MIN_OVERLAP)
                rows.append([qid, key, rank, cid, f"{score:.6f}", int(hit)])
    _csv(results, HEADER, rows)
    inputs = [q, gt, sections, query, *chunk_paths.values(), *vector_paths.values()]
    _jsonl(
        at(root, config.EMBEDDING_RUNS_FILE),
        [{"step": "retrieve", "strategy": EXPERIMENT,
          "inputs_sha256": {p.name: sha256_of(p) for p in inputs},
          "outputs_sha256": {results.name: sha256_of(results)}}],
    )  # fmt: skip
    answers, control = (
        at(root, config.GENERATED_ANSWERS_FILE),
        at(root, config.GENERATED_ANSWERS_CONTROL_FILE),
    )
    _csv(
        answers, ANSWERS_HEADER, [[i, k, "A.", "", MAIN_PROMPT[k], 30] for i in QIDS for k in KEYS]
    )
    k0 = next(iter(config.CONTROL_ANSWER_STRATEGIES))
    _csv(control, ANSWERS_HEADER, [[i, k0, "A.", "", 71, 52] for i in QIDS])
    n, n0 = len(QIDS) * len(KEYS), len(QIDS)
    _jsonl(
        at(root, config.GENERATION_RUNS_FILE),
        [
            {"step": "generate", "strategy": EXPERIMENT, "model": LLM_MODEL,
             "model_created": iso(LUNA_CREATED),
             "inputs_sha256": {p.name: sha256_of(p)
                               for p in [results, q, gt, *chunk_paths.values()]},
             "outputs_sha256": {answers.name: sha256_of(answers),
                                control.name: sha256_of(control)}},
            {"step": "key_points", "strategy": EXPERIMENT, "date": "2026-11-26",
             "outputs_sha256": {kp.name: sha256_of(kp), items.name: sha256_of(items)}},
            {"step": "llm_rater", "strategy": EXPERIMENT, "model": LLM_RATER_MODEL,
             "model_created": iso(SOL_CREATED), "answers": n,
             "prompt_tokens": RATER_PER_ANSWER[0] * n,
             "completion_tokens": RATER_PER_ANSWER[1] * n,
             "cost_usd": _judge_usd(RATER_PER_ANSWER[0] * n, RATER_PER_ANSWER[1] * n)},
            {"step": "llm_rater_control", "strategy": k0, "model": LLM_RATER_MODEL,
             "model_created": iso(SOL_CREATED), "answers": n0,
             "prompt_tokens": RATER_K0_PER_ANSWER[0] * n0,
             "completion_tokens": RATER_K0_PER_ANSWER[1] * n0,
             "cost_usd": _judge_usd(RATER_K0_PER_ANSWER[0] * n0, RATER_K0_PER_ANSWER[1] * n0)},
        ],
    )  # fmt: skip
    for key, path in config.CONTROL_CHUNK_FILES.items():
        _jsonl(at(root, path), [{"chunk_id": f"{key}_D001_0001", "text": "tok tok"}])
    mini = at(root, config.EXPLORE_DIR) / explore_runs.weak_reference_condition()
    _jsonl(
        mini / PILOT_RUNS_FILE_NAME,
        [{"step": "generate", "strategy": EXPERIMENT, "model": STRESS_WEAK_MODEL,
          "model_created": iso(WEAK_CREATED), "cost_usd": 0.07}],
    )  # fmt: skip
    return root


class FakeClient:
    """Only `models.retrieve` exists; touching anything else (a paid call) fails the test."""

    def __init__(self, missing: tuple[str, ...] = (), **changed: int):
        created = {
            LLM_MODEL: LUNA_CREATED,
            LLM_RATER_MODEL: SOL_CREATED,
            STRESS_WEAK_MODEL: WEAK_CREATED,
            JUDGE2_MODEL: JUDGE2_CREATED,
            config.EMBED_SMALL_MODEL: EMBED_SMALL_CREATED,
        }
        names = {"luna": LLM_MODEL, "sol": LLM_RATER_MODEL, "weak": STRESS_WEAK_MODEL}
        created |= {names[k]: v for k, v in changed.items()}
        gone = {names[k] for k in missing}
        self.log: list = []
        log = self.log

        class Models:
            def retrieve(self, model):
                log.append(model)
                if model in gone:
                    import httpx
                    import openai

                    request = httpx.Request("GET", f"https://api.openai.com/v1/models/{model}")
                    raise openai.NotFoundError(
                        "model not found", response=httpx.Response(404, request=request), body=None
                    )
                return type("Model", (), {"created": created[model]})()

        self.models = Models()

    def __getattr__(self, name):
        raise AssertionError(f"preflight touched client.{name}: only models.retrieve is free")


def _pre(main_root, tmp_path, client=None, drop=0):
    robust = tmp_path / "robust"
    result = explore_runs.runs_preflight(
        client or FakeClient(), main_root, robust, drop=drop, out=lambda _: None
    )
    return result, robust


# ---------------------------------------------------------------- Task 2: preflight


def test_preflight_unchanged_models_plan_every_run(main_root, tmp_path):
    client = FakeClient()
    result, robust = _pre(main_root, tmp_path, client)
    assert sorted(result["runs"]) == sorted(ROBUST_RUNS)
    assert result["luna_changed"] is False and result["judge_changed"] is False
    assert result["dropped"] == [] and result["dropped_models"] == {}
    assert sorted(client.log) == sorted(
        [LLM_MODEL, LLM_RATER_MODEL, STRESS_WEAK_MODEL, JUDGE2_MODEL, config.EMBED_SMALL_MODEL]
    )
    small = {"main_run": None, "now": iso(EMBED_SMALL_CREATED)}
    assert result["created"][config.EMBED_SMALL_MODEL] == small
    stored = json.loads((robust / "preflight.json").read_text(encoding="utf-8"))
    assert stored["label"] == "explorativ" and stored["runs"] == result["runs"]
    assert stored["created"][JUDGE2_MODEL] == {"main_run": None, "now": iso(JUDGE2_CREATED)}
    assert stored["created"][LLM_MODEL] == {"main_run": iso(LUNA_CREATED), "now": iso(LUNA_CREATED)}
    rows = {r["run"] for r in result["estimate"]["rows"]}
    assert rows == set(ROBUST_RUNS) | {config.ROBUST_EMBED_RUN}
    assert result["over_budget"] is False and result["within_budget"] is True


def test_preflight_luna_changed_drops_its_generations(main_root, tmp_path):
    result, _ = _pre(main_root, tmp_path, FakeClient(luna=LUNA_CREATED + 1))
    assert result["luna_changed"] is True and result["judge_changed"] is False
    assert sorted(result["runs"]) == ["c3tok-mini", "judge2-main", "repeat-rate"]
    assert sorted(result["dropped_models"]) == ["c3tok-luna", "repeat-gen"]
    assert config.ROBUST_EMBED_RUN in {r["run"] for r in result["estimate"]["rows"]}


def test_preflight_judge_changed_keeps_only_judge2_and_embedding(main_root, tmp_path):
    result, _ = _pre(main_root, tmp_path, FakeClient(sol=SOL_CREATED + 1))
    assert result["judge_changed"] is True
    assert result["runs"] == ["judge2-main"]
    assert sorted(result["dropped_models"]) == [
        "c3tok-luna", "c3tok-mini", "repeat-gen", "repeat-rate",
    ]  # fmt: skip
    assert {r["run"] for r in result["estimate"]["rows"]} == {
        "judge2-main", config.ROBUST_EMBED_RUN,
    }  # fmt: skip


def test_preflight_weak_model_changed_drops_c3tok_mini(main_root, tmp_path):
    result, _ = _pre(main_root, tmp_path, FakeClient(weak=WEAK_CREATED + 1))
    assert "c3tok-mini" not in result["runs"] and "c3tok-mini" in result["dropped_models"]
    assert result["luna_changed"] is False and result["judge_changed"] is False


def test_preflight_drop_follows_the_order(main_root, tmp_path):
    result, _ = _pre(main_root, tmp_path, drop=2)
    assert result["dropped"] == ["judge2-main", "c3tok-mini"]
    assert sorted(result["runs"]) == ["c3tok-luna", "repeat-gen", "repeat-rate"]
    with pytest.raises(ValueError, match="--drop"):
        _pre(main_root, tmp_path, drop=len(ROBUST_DROP_ORDER) + 1)


def test_preflight_keeps_the_earlier_result(main_root, tmp_path):
    _, robust = _pre(main_root, tmp_path)
    _pre(main_root, tmp_path, drop=1)
    assert len(list(robust.glob("preflight*.json"))) == 2


def test_over_budget_refuses_every_paid_step(main_root, tmp_path, monkeypatch):
    monkeypatch.setattr(explore_runs, "ROBUST_BUDGET_USD", 0.01)
    result, robust = _pre(main_root, tmp_path)
    assert result["over_budget"] is True and result["within_budget"] is False
    pre = explore_runs.stored_preflight(robust)
    for name in [*ROBUST_RUNS, config.ROBUST_EMBED_RUN]:
        with pytest.raises(RuntimeError, match="über Budget"):
            explore_runs.require_runnable(pre, name)


def test_require_runnable_refuses_dropped_runs(main_root, tmp_path):
    _, robust = _pre(main_root, tmp_path, FakeClient(luna=LUNA_CREATED + 1), drop=1)
    pre = explore_runs.stored_preflight(robust)
    explore_runs.require_runnable(pre, "repeat-rate")
    explore_runs.require_runnable(pre, config.ROBUST_EMBED_RUN)
    with pytest.raises(RuntimeError, match="Budget"):
        explore_runs.require_runnable(pre, "judge2-main")
    with pytest.raises(RuntimeError, match="gpt-6-luna|Modell"):
        explore_runs.require_runnable(pre, "repeat-gen")
    with pytest.raises(ValueError, match="unknown"):
        explore_runs.require_runnable(pre, "repeat-k3")


def test_stored_preflight_required(tmp_path):
    with pytest.raises(RuntimeError, match="runs-preflight"):
        explore_runs.stored_preflight(tmp_path / "robust")


def _row(result, name):
    return next(r for r in result["estimate"]["rows"] if r["run"] == name)


def test_estimate_repeat_rate_matches_the_recorded_judge_cost(main_root, tmp_path):
    """The re-rating of the main answers costs what the main rating cost (same answers, same
    excerpts, same judge): within +-20 % of the record."""
    result, _ = _pre(main_root, tmp_path)
    from run_log import latest_run

    recorded = latest_run(at(main_root, config.GENERATION_RUNS_FILE), "llm_rater", EXPERIMENT)
    row = _row(result, "repeat-rate")
    assert row["generation_usd"] == 0.0
    assert row["rater_usd"] == pytest.approx(recorded["cost_usd"], rel=0.2)


def test_estimate_judge2_uses_its_prices_and_k0(main_root, tmp_path):
    result, _ = _pre(main_root, tmp_path)
    n, n0 = len(QIDS) * len(KEYS), len(QIDS)
    want = _judge_usd(RATER_PER_ANSWER[0] * n, RATER_PER_ANSWER[1] * n, JUDGE2_MODEL)
    want += _judge_usd(RATER_K0_PER_ANSWER[0] * n0, RATER_K0_PER_ANSWER[1] * n0, JUDGE2_MODEL)
    assert _row(result, "judge2-main")["rater_usd"] == pytest.approx(want)
    # judge 2 is cheaper per output token than the main judge
    assert want < _row(result, "repeat-rate")["rater_usd"] + _judge_usd(
        RATER_K0_PER_ANSWER[0] * n0, RATER_K0_PER_ANSWER[1] * n0
    )


def test_estimate_generation_scales_with_the_real_context(main_root, tmp_path):
    import prompt
    import tokens

    result, _ = _pre(main_root, tmp_path)
    gen = _row(result, "repeat-gen")
    # repeat-gen: the main prompts exactly, every completion at LLM_MAX_TOKENS
    n = len(QIDS) * len(KEYS)
    price = (config.LLM_PRICE_INPUT_PER_MTOK, config.LLM_PRICE_OUTPUT_PER_MTOK)
    want = explore_runs._cost(
        sum(MAIN_PROMPT.values()) * len(QIDS), n * config.LLM_MAX_TOKENS, price
    )
    assert gen["generation_usd"] == pytest.approx(want)
    # c3tok: the C3 prompt of the main run, its top-5 context swapped for the k_q context
    chunks = {c["chunk_id"]: c for c in explore_runs._chunks(main_root, config.C3TOK_STRATEGY)}
    ctx = explore_runs.contexts(main_root)
    prompt_tokens = 0
    for qid in QIDS:
        main_ids = ctx["main-top5"][(qid, config.C3TOK_STRATEGY)]
        new_ids = ctx["c3tok"][(qid, config.C3TOK_STRATEGY)]
        prompt_tokens += MAIN_PROMPT[config.C3TOK_STRATEGY]
        prompt_tokens += tokens.count(prompt.context(new_ids, chunks))
        prompt_tokens -= tokens.count(prompt.context(main_ids, chunks))
    want = explore_runs._cost(prompt_tokens, len(QIDS) * config.LLM_MAX_TOKENS, price)
    assert _row(result, "c3tok-luna")["generation_usd"] == pytest.approx(want)
    weak = (config.STRESS_WEAK_PRICE_INPUT_PER_MTOK, config.STRESS_WEAK_PRICE_OUTPUT_PER_MTOK)
    want_mini = explore_runs._cost(prompt_tokens, len(QIDS) * config.LLM_MAX_TOKENS, weak)
    assert _row(result, "c3tok-mini")["generation_usd"] == pytest.approx(want_mini)


def test_estimate_rater_scales_with_the_excerpts(main_root, tmp_path):
    """Q001 gets 3 C3 chunks (470 tokens) instead of 5 (850): fewer excerpt tokens to judge."""
    result, _ = _pre(main_root, tmp_path)
    c3tok = _row(result, "c3tok-luna")["rater_usd"]
    per_answer = _judge_usd(*RATER_PER_ANSWER)
    assert c3tok != pytest.approx(per_answer * len(QIDS))
    excerpts = explore_runs.excerpt_tokens(main_root)
    want = sum(
        _judge_usd(RATER_PER_ANSWER[0] + excerpts["c3tok"][q] - excerpts["main_mean"],
                   RATER_PER_ANSWER[1])
        for q in QIDS
    )  # fmt: skip
    assert c3tok == pytest.approx(want)


def test_estimate_embedding_by_token_count(main_root, tmp_path):
    import tokens

    result, _ = _pre(main_root, tmp_path)
    texts = [c["text"] for key in KEYS for c in explore_runs._chunks(main_root, key)]
    for path in config.CONTROL_CHUNK_FILES.values():
        texts += [json.loads(line)["text"] for line in at(main_root, path).read_text().splitlines()]
    texts += [f"How does {q} work?" for q in QIDS]
    want = sum(tokens.count(t) for t in texts) * config.EMBED_SMALL_PRICE_PER_MTOK / 1_000_000
    assert _row(result, config.ROBUST_EMBED_RUN)["embedding_usd"] == pytest.approx(want)


def test_estimate_totals_with_margin_and_spent(main_root, tmp_path):
    result, robust = _pre(main_root, tmp_path)
    est = result["estimate"]
    assert est["raw_usd"] == pytest.approx(sum(r["total_usd"] for r in est["rows"]))
    assert est["total_usd"] == pytest.approx(est["raw_usd"] * STRESS_COST_MARGIN)
    assert result["spent_usd"] == 0.0 and result["budget_usd"] == ROBUST_BUDGET_USD


# ---------------------------------------------------------------- C3 token-matched k


def _chunk(size: int) -> dict:
    return {"start_token": 0, "end_token": size}


def _ranked(c1: list[int], c3: list[int], qid: str = "Q1") -> dict:
    return {
        (qid, config.C3TOK_REFERENCE): [_chunk(s) for s in c1],
        (qid, config.C3TOK_STRATEGY): [_chunk(s) for s in c3],
    }


def test_c3tok_k_closest_sum():
    # C1 top-5 = 500; C3 sums 150, 350, 470, 770: 470 is closest
    assert explore_runs.c3tok_k(_ranked([100] * 5, [150, 200, 120, 300]), ["Q1"]) == {"Q1": 3}


def test_c3tok_k_tie_takes_smaller_k():
    # C1 = 500; C3 sums 450 and 550 are both 50 away
    assert explore_runs.c3tok_k(_ranked([100] * 5, [450, 100]), ["Q1"]) == {"Q1": 1}


def test_c3tok_k_first_chunk_larger_than_c1():
    # C1 = 500 below the first C3 chunk (900): k = 1, never 0
    assert explore_runs.c3tok_k(_ranked([100] * 5, [900, 50]), ["Q1"]) == {"Q1": 1}


def test_c3tok_k_capped():
    # tiny C3 chunks: the sum keeps approaching C1 but k stops at C3TOK_MAX_K
    got = explore_runs.c3tok_k(_ranked([100] * 5, [10] * (C3TOK_MAX_K + 10)), ["Q1"])
    assert got == {"Q1": C3TOK_MAX_K}


def test_c3tok_k_uses_only_the_top_k_of_c1():
    # chunks of C1 beyond TOP_K do not count
    ranked = _ranked([100] * 5 + [1000] * 3, [100] * 8)
    assert explore_runs.c3tok_k(ranked, ["Q1"]) == {"Q1": 5}


# ---------------------------------------------------------------- Task 3: preparing the sets


def _tree(path: Path) -> dict[Path, bytes]:
    return {p: p.read_bytes() for p in path.rglob("*") if p.is_file()}


def _csv_rows(path: Path) -> list[dict]:
    import csv

    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


COPIED = (
    config.QUESTIONS_FILE,
    config.GROUND_TRUTH_FILE,
    config.KEY_POINTS_FILE,
    config.CATALOGUE_FREEZE_FILE,
)


@pytest.fixture
def robust(main_root, tmp_path):
    _, robust_dir = _pre(main_root, tmp_path)
    return robust_dir


@pytest.mark.parametrize("name", sorted(ROBUST_RUNS))
def test_prepare_writes_only_its_set(name, main_root, robust, tmp_path):
    before = _tree(tmp_path)
    set_dir = explore_runs.prepare_run(name, main_root, robust)
    assert set_dir == robust / name
    after = _tree(tmp_path)
    changed = {p for p in after if before.get(p) != after[p]} | (before.keys() - after.keys())
    assert changed and all(p.is_relative_to(set_dir) for p in changed)
    assert not list(robust.glob(".*"))  # no temporary folder left
    for path in COPIED:  # byte-identical copies of the frozen main inputs
        assert sha256_of_(set_dir / path.name) == sha256_of_(at(main_root, path))


def sha256_of_(path: Path) -> str:
    from run_log import sha256_of

    return sha256_of(path)


def test_prepare_rate_runs_copy_the_main_answers(main_root, robust):
    from run_log import latest_run

    rate = explore_runs.prepare_run("repeat-rate", main_root, robust)
    judge2 = explore_runs.prepare_run("judge2-main", main_root, robust)
    for set_dir in (rate, judge2):
        for path in (config.GENERATED_ANSWERS_FILE, config.RETRIEVED_RESULTS_FILE):
            assert sha256_of_(set_dir / path.name) == sha256_of_(at(main_root, path))
    control = config.GENERATED_ANSWERS_CONTROL_FILE
    assert sha256_of_(judge2 / control.name) == sha256_of_(at(main_root, control))
    assert not (rate / control.name).exists()  # repeat-rate rates C1-C3 only
    record = latest_run(judge2 / PILOT_RUNS_FILE_NAME, explore_runs.MAIN_ANSWERS_STEP, EXPERIMENT)
    assert record["run"] == "judge2-main"
    assert record["source_sha256"][control.name] == sha256_of_(at(main_root, control))
    assert record["source_model_created"] == iso(LUNA_CREATED)
    carried = latest_run(rate / PILOT_RUNS_FILE_NAME, "key_points", EXPERIMENT)
    assert carried["copied_from"] == "main"
    assert latest_run(rate / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT) is None


def test_prepare_repeat_gen_holds_the_main_top5(main_root, robust):
    from run_log import require_run

    set_dir = explore_runs.prepare_run("repeat-gen", main_root, robust)
    results = set_dir / config.RETRIEVED_RESULTS_FILE.name
    assert sha256_of_(results) == sha256_of_(at(main_root, config.RETRIEVED_RESULTS_FILE))
    assert not (set_dir / config.GENERATED_ANSWERS_FILE.name).exists()
    record = require_run(
        set_dir / PILOT_RUNS_FILE_NAME,
        explore_runs.CONTEXT_STEP,
        EXPERIMENT,
        [set_dir / config.QUESTIONS_FILE.name, set_dir / config.GROUND_TRUTH_FILE.name],
        [results],
    )
    assert record["run"] == "repeat-gen" and record["context"] == config.ROBUST_CONTEXT_MAIN
    assert record["source_sha256"] == sha256_of_(at(main_root, config.RETRIEVED_RESULTS_FILE))


def test_prepare_c3tok_context(main_root, robust):
    from retrieve import HEADER
    from run_log import require_run

    set_dir = explore_runs.prepare_run("c3tok-luna", main_root, robust)
    table = _csv_rows(set_dir / config.C3TOK_CONTEXT_FILE_NAME)
    assert list(table[0]) == ["question_id", "k", "c3_tokens", "c1_tokens"]
    # Q001 ranks C3 chunks 1..10 (150, 200, 120, ...): 470 closest to 500 -> k = 3;
    # Q002 ranks 10..1 (90, 70, 50, 400, ...): 210 or 610 -> 610 is 110 away, 210 is 290 -> k = 4
    assert [(r["question_id"], r["k"], r["c3_tokens"], r["c1_tokens"]) for r in table] == [
        ("Q001", "3", "470", "500"),
        ("Q002", "4", "610", "500"),
    ]
    results = set_dir / config.RETRIEVED_RESULTS_FILE.name
    rows = _csv_rows(results)
    assert list(rows[0]) == HEADER
    assert {r["strategy"] for r in rows} == {config.C3TOK_STRATEGY}
    assert [r["chunk_id"] for r in rows if r["question_id"] == "Q001"] == [
        f"{config.C3TOK_STRATEGY}_D001_{n:04d}" for n in (1, 2, 3)
    ]
    assert [r["chunk_id"] for r in rows if r["question_id"] == "Q002"] == [
        f"{config.C3TOK_STRATEGY}_D001_{n:04d}" for n in (10, 9, 8, 7)
    ]
    # the ranks within the main top 5 are the main rows, byte for byte
    main = {
        (r["question_id"], r["rank"]): r
        for r in _csv_rows(at(main_root, config.RETRIEVED_RESULTS_FILE))
        if r["strategy"] == config.C3TOK_STRATEGY
    }
    assert all(r == main[(r["question_id"], r["rank"])] for r in rows)
    record = require_run(
        set_dir / PILOT_RUNS_FILE_NAME,
        explore_runs.CONTEXT_STEP,
        EXPERIMENT,
        [set_dir / config.QUESTIONS_FILE.name, set_dir / config.GROUND_TRUTH_FILE.name],
        [results, set_dir / config.C3TOK_CONTEXT_FILE_NAME],
    )
    assert record["context"] == config.ROBUST_CONTEXT_C3TOK and record["k"] == {
        "Q001": 3,
        "Q002": 4,
    }


def test_prepare_c3tok_rows_beyond_the_top5(main_root, robust, monkeypatch):
    """A k_q above TOP_K takes the further rows of the exact ranking, with the relevance rule."""
    monkeypatch.setattr(explore_runs, "c3tok_k", lambda ranked, qids: dict.fromkeys(qids, 7))
    rows_of = explore_runs.c3tok_rows
    monkeypatch.setattr(
        explore_runs,
        "c3tok_rows",
        lambda ranked, qids: [r | {"k": 7} for r in rows_of(ranked, qids)],
    )
    set_dir = explore_runs.prepare_run("c3tok-mini", main_root, robust)
    rows = [r for r in _csv_rows(set_dir / config.RETRIEVED_RESULTS_FILE.name)
            if r["question_id"] == "Q001"]  # fmt: skip
    assert [r["rank"] for r in rows] == [str(n) for n in range(1, 8)]
    # C3 chunk 7 spans tokens 910-1310, outside the relevant section 0-300
    assert rows[6]["chunk_id"].endswith("_0007") and rows[6]["is_relevant"] == "0"
    assert rows[0]["is_relevant"] == "1"


def test_prepare_refuses(main_root, robust, tmp_path):
    explore_runs.prepare_run("repeat-rate", main_root, robust)
    before = _tree(robust / "repeat-rate")
    with pytest.raises(FileExistsError):
        explore_runs.prepare_run("repeat-rate", main_root, robust)
    assert _tree(robust / "repeat-rate") == before
    with pytest.raises(ValueError, match="unknown"):
        explore_runs.prepare_run("repeat-k3", main_root, robust)
    with pytest.raises(RuntimeError, match="runs-preflight"):
        explore_runs.prepare_run("repeat-rate", main_root, tmp_path / "elsewhere")


def test_prepare_refuses_a_dropped_run(main_root, tmp_path):
    _, robust_dir = _pre(main_root, tmp_path, FakeClient(sol=SOL_CREATED + 1))
    with pytest.raises(RuntimeError, match="Richter"):
        explore_runs.prepare_run("repeat-rate", main_root, robust_dir)
    assert not (robust_dir / "repeat-rate").exists()
    explore_runs.prepare_run("judge2-main", main_root, robust_dir)


def test_prepare_refuses_a_changed_main_ranking(main_root, robust):
    results = at(main_root, config.RETRIEVED_RESULTS_FILE)
    results.write_text(results.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="retrieve"):
        explore_runs.prepare_run("repeat-gen", main_root, robust)


# ---------------------------------------------------------------- review fixes (I1, I2, M1)


def _finish(robust_dir: Path, name: str, cost: float) -> None:
    """Mark run `name` finished: the records of its last paid steps, with their cost."""
    from run_log import append_record

    runs = robust_dir / name / PILOT_RUNS_FILE_NAME
    for step, strategy in explore_runs.final_steps(name):
        append_record({"step": step, "strategy": strategy, "cost_usd": cost}, runs)
    for step, strategy in explore_runs.output_steps(name):  # the values, written locally
        append_record({"step": step, "strategy": strategy}, runs)


def test_preflight_rerun_leaves_finished_runs_out(main_root, tmp_path):
    first, robust_dir = _pre(main_root, tmp_path)
    _finish(robust_dir, "repeat-rate", 1.0)
    result, _ = _pre(main_root, tmp_path)
    assert result["done"] == ["repeat-rate"]
    assert "repeat-rate" not in {r["run"] for r in result["estimate"]["rows"]}
    assert "repeat-rate" not in result["runs"]
    assert result["spent_usd"] == pytest.approx(1.0)
    rest = sum(r["total_usd"] for r in first["estimate"]["rows"] if r["run"] != "repeat-rate")
    assert result["estimate"]["raw_usd"] == pytest.approx(rest)
    assert result["over_budget"] is (1.0 + rest * STRESS_COST_MARGIN > ROBUST_BUDGET_USD)
    stored = explore_runs.stored_preflight(robust_dir)
    assert stored["done"] == ["repeat-rate"]
    with pytest.raises(RuntimeError, match="erledigt"):
        explore_runs.require_runnable(stored, "repeat-rate")


def test_preflight_rerun_leaves_finished_embedding_out(main_root, tmp_path):
    _, robust_dir = _pre(main_root, tmp_path)
    _finish(robust_dir, config.ROBUST_EMBED_RUN, 0.02)
    result, _ = _pre(main_root, tmp_path)
    assert result["done"] == [config.ROBUST_EMBED_RUN]
    assert config.ROBUST_EMBED_RUN not in {r["run"] for r in result["estimate"]["rows"]}


def test_a_run_finished_only_when_every_final_step_is_recorded(main_root, tmp_path):
    from run_log import append_record

    _, robust_dir = _pre(main_root, tmp_path)
    steps = explore_runs.final_steps("judge2-main")
    assert len(steps) == 2  # C1-C3 and K0
    step, strategy = steps[0]
    append_record({"step": step, "strategy": strategy, "cost_usd": 0.9},
                  robust_dir / "judge2-main" / PILOT_RUNS_FILE_NAME)  # fmt: skip
    result, _ = _pre(main_root, tmp_path)
    assert result["done"] == [] and "judge2-main" in {r["run"] for r in result["estimate"]["rows"]}


def test_ledger_keeps_the_cost_of_a_deleted_set(tmp_path):
    import shutil

    from run_log import append_record, sha256_of

    robust_dir = tmp_path / "robust"
    set_dir = robust_dir / "repeat-rate"
    scores = set_dir / "scores.csv"
    scores.parent.mkdir(parents=True)
    scores.write_text("x\n", encoding="utf-8")
    record = {"step": "llm_rater", "strategy": EXPERIMENT, "cost_usd": 1.02,
              "outputs_sha256": {scores.name: sha256_of(scores)}}  # fmt: skip
    append_record(record, set_dir / PILOT_RUNS_FILE_NAME)
    explore_runs.record_spending(robust_dir, "repeat-rate", record)
    assert explore_runs.spent_usd(robust_dir) == pytest.approx(1.02)  # never twice
    shutil.rmtree(set_dir)
    assert explore_runs.spent_usd(robust_dir) == pytest.approx(1.02)


def test_ledger_is_append_only(tmp_path):
    robust_dir = tmp_path / "robust"
    ledger = robust_dir / config.ROBUST_LEDGER_FILE_NAME
    first = {"step": "embed", "strategy": EXPERIMENT, "cost_usd": 0.02, "outputs_sha256": {}}
    explore_runs.record_spending(robust_dir, config.ROBUST_EMBED_RUN, first)
    before = ledger.read_bytes()
    second = {"step": "llm_rater", "strategy": EXPERIMENT, "cost_usd": 1.0, "outputs_sha256": {}}
    explore_runs.record_spending(robust_dir, "repeat-rate", second)
    after = ledger.read_bytes()
    assert after.startswith(before) and after != before
    lines = [json.loads(line) for line in after.decode().splitlines()]
    assert [(e["run"], e["step"], e["cost_usd"]) for e in lines] == [
        (config.ROBUST_EMBED_RUN, "embed", 0.02),
        ("repeat-rate", "llm_rater", 1.0),
    ]
    assert all("time" in e and "outputs_sha256" in e for e in lines)
    explore_runs.spent_usd(robust_dir)
    assert ledger.read_bytes() == after  # reading never rewrites it
    with pytest.raises(ValueError, match="cost_usd"):
        explore_runs.record_spending(robust_dir, "repeat-rate", {"step": "llm_rater"})


def test_prepare_refusal_says_move_aside_never_delete(main_root, robust):
    explore_runs.prepare_run("repeat-rate", main_root, robust)
    with pytest.raises(FileExistsError, match="never delete"):
        explore_runs.prepare_run("repeat-rate", main_root, robust)


def _set_control_judge(root: Path, created: int) -> None:
    runs = at(root, config.GENERATION_RUNS_FILE)
    records = [json.loads(line) for line in runs.read_text(encoding="utf-8").splitlines()]
    for r in records:
        if r["step"] == "llm_rater_control":
            r["model_created"] = iso(created)
    _jsonl(runs, records)


def test_judge_rule_compares_with_the_c1_c3_rating(main_root, tmp_path):
    # the K0 rating of the main run by another snapshot: irrelevant for C1-C3 runs
    _set_control_judge(main_root, SOL_CREATED - 5)
    result, _ = _pre(main_root, tmp_path)
    assert result["judge_changed"] is False and result["dropped_models"] == {}
    # the judge now equals only the K0 record's snapshot: changed for C1-C3
    result, _ = _pre(main_root, tmp_path, FakeClient(sol=SOL_CREATED - 5))
    assert result["judge_changed"] is True and "repeat-rate" in result["dropped_models"]


def test_preflight_retired_answer_model_drops_only_its_runs(main_root, tmp_path):
    """Codex P1: a main model the Models API no longer lists counts as changed; the preflight
    drops the dependent runs instead of aborting."""
    result, _ = _pre(main_root, tmp_path, FakeClient(missing=("luna",)))
    assert result["luna_changed"] is True
    assert sorted(result["dropped_models"]) == ["c3tok-luna", "repeat-gen"]


def test_preflight_retired_judge_keeps_judge2_and_embedding(main_root, tmp_path):
    result, _ = _pre(main_root, tmp_path, FakeClient(missing=("sol",)))
    assert result["judge_changed"] is True and result["runs"] == ["judge2-main"]
    assert {r["run"] for r in result["estimate"]["rows"]} == {
        "judge2-main", config.ROBUST_EMBED_RUN,
    }  # fmt: skip
