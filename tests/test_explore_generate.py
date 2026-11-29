"""Generation of a stress-test condition (ADR 0052): the set's prefix ranking, the condition's
model, seed and price, the weak model's fingerprint policy and the preflight it relies on.
Never reaches the API: the client is a fake."""

import csv
import inspect
import json
import shutil
from types import SimpleNamespace

import pytest
from test_explore_sets import (  # noqa: F401 (fixture)
    LUNA_CREATED,
    SOL_CREATED,
    WEAK_CREATED,
    FakeModels,
    at,
    main_root,
)

import evaluate_answers
import explore
import explore_sets
from config import (
    CHUNK_FILES,
    EMBEDDING_RUNS_FILE,
    GENERATED_ANSWERS_CONTROL_FILE,
    GENERATED_ANSWERS_FILE,
    LLM_MODEL,
    LLM_PRICE_INPUT_PER_MTOK,
    LLM_PRICE_OUTPUT_PER_MTOK,
    LLM_RATER_MODEL,
    LLM_REASONING_EFFORT,
    LLM_SEED,
    PILOT_RUNS_FILE_NAME,
    STRATEGY_IDS,
    STRESS_PREFLIGHT_FILE,
    STRESS_SEED,
    STRESS_WEAK_FALLBACK_PRICE_INPUT_PER_MTOK,
    STRESS_WEAK_FALLBACK_PRICE_OUTPUT_PER_MTOK,
    STRESS_WEAK_MODEL,
    STRESS_WEAK_MODEL_FALLBACK,
    STRESS_WEAK_PRICE_INPUT_PER_MTOK,
    STRESS_WEAK_PRICE_OUTPUT_PER_MTOK,
)
from run_log import latest_run, require_run

KEYS = list(STRATEGY_IDS)
EXPERIMENT = ",".join(KEYS)
QUESTIONS = 2  # main_root has Q001, Q002
CREATED = {LLM_MODEL: LUNA_CREATED, LLM_RATER_MODEL: SOL_CREATED, STRESS_WEAK_MODEL: WEAK_CREATED}


class FakeOpenAI:
    """models.retrieve and chat.completions.create; records every request (no network)."""

    def __init__(self, created=None, fingerprints=None, fail_at=None):
        self.created = dict(CREATED if created is None else created)
        self.log: list = []
        self.models = FakeModels(self.created, self.log)
        self.requests: list[dict] = []
        self.fingerprints = fingerprints or {}  # call number -> fingerprint
        self.fail_at = fail_at
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.requests.append(request)
        n = len(self.requests)
        if n == self.fail_at:
            raise ConnectionError("network down")
        model = f"{request['model']}-reported"
        return SimpleNamespace(
            model=model,
            system_fingerprint=self.fingerprints.get(n, "fp_a"),
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=f"Answer {n}."), finish_reason="stop"
                )
            ],
            usage=SimpleNamespace(prompt_tokens=1000 + n, completion_tokens=100 + n),
            model_dump=lambda mode: {"id": f"chatcmpl-{n}", "model": model},
        )


@pytest.fixture
def sets(main_root, tmp_path):  # noqa: F811 (fixture)
    """Every condition prepared from the miniature main run, and a preflight with unchanged
    models (the weak model is the primary)."""
    out = tmp_path / "sets"
    for name in explore_sets.CONDITIONS:
        explore_sets.prepare(name, main_root, out)
    explore_sets.preflight(
        FakeOpenAI(), root=main_root, out=lambda _: None, out_file=out / STRESS_PREFLIGHT_FILE.name
    )
    return out


def gen(name, sets, root, client=None):
    client = client or FakeOpenAI()
    return explore.generate_condition(name, client=client, sets_dir=sets, root=root), client


def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def record(set_dir, step="generate"):
    return latest_run(set_dir / PILOT_RUNS_FILE_NAME, step, EXPERIMENT)


def test_preflight_persists_its_result(main_root, tmp_path):  # noqa: F811 (fixture)
    out_file = tmp_path / "pre" / STRESS_PREFLIGHT_FILE.name
    result = explore_sets.preflight(
        FakeOpenAI(), root=main_root, out=lambda _: None, out_file=out_file
    )
    stored = json.loads(out_file.read_text(encoding="utf-8"))
    assert stored["label"] == "explorativ"
    assert stored["time"]
    for key in ("weak_model", "luna_changed", "judge_changed", "rerate_main_k5", "estimate_usd"):
        assert stored[key] == result[key]
    assert (
        stored["created"][STRESS_WEAK_MODEL]["now"] == result["created"][STRESS_WEAK_MODEL]["now"]
    )


def test_explore_generate_uses_prefix_and_condition_model(sets, main_root):  # noqa: F811
    count, client = gen("luna-k1", sets, main_root)
    set_dir = sets / "luna-k1"
    answers = rows(set_dir / GENERATED_ANSWERS_FILE.name)
    assert count == len(answers) == QUESTIONS * len(KEYS)
    assert all(len(a["sources"].split(";")) == 1 for a in answers)
    assert not (set_dir / GENERATED_ANSWERS_CONTROL_FILE.name).exists()  # K0 only in mini-k5
    assert all(
        (r["model"], r["reasoning_effort"], r["seed"])
        == (LLM_MODEL, LLM_REASONING_EFFORT, LLM_SEED)
        for r in client.requests
    )
    rec = record(set_dir)
    assert (rec["model"], rec["reasoning_effort"], rec["seed"]) == (
        LLM_MODEL,
        LLM_REASONING_EFFORT,
        LLM_SEED,
    )
    assert rec["top_k"] == 1 and rec["retrieval_step"] == "explore_prefix"
    assert rec["price_per_mtok"] == [LLM_PRICE_INPUT_PER_MTOK, LLM_PRICE_OUTPUT_PER_MTOK]
    assert rec["condition"] == "luna-k1"


def test_weak_model_condition(sets, main_root):  # noqa: F811 (fixture)
    calls = QUESTIONS * (len(KEYS) + 1)
    client = FakeOpenAI(fingerprints={2: "fp_b", 5: "fp_c"})
    gen("mini-k5", sets, main_root, client)
    set_dir = sets / "mini-k5"
    assert len(client.requests) == calls
    for r in client.requests:
        assert r["model"] == STRESS_WEAK_MODEL and r["seed"] == STRESS_SEED
        assert "reasoning_effort" not in r
    assert len(rows(set_dir / GENERATED_ANSWERS_CONTROL_FILE.name)) == QUESTIONS
    rec = record(set_dir)
    assert (rec["model"], rec["reasoning_effort"], rec["seed"]) == (
        STRESS_WEAK_MODEL,
        None,
        STRESS_SEED,
    )
    assert rec["system_fingerprints"] == {"fp_a": calls - 2, "fp_b": 1, "fp_c": 1}
    expected = (
        rec["prompt_tokens"] * STRESS_WEAK_PRICE_INPUT_PER_MTOK
        + rec["completion_tokens"] * STRESS_WEAK_PRICE_OUTPUT_PER_MTOK
    ) / 1_000_000
    assert rec["cost_usd"] == pytest.approx(expected)
    assert client.models.log.count(("models.retrieve", STRESS_WEAK_MODEL)) >= 2


def test_luna_fingerprint_change_stops(sets, main_root):  # noqa: F811 (fixture)
    with pytest.raises(RuntimeError, match="system_fingerprint"):
        gen("luna-k3", sets, main_root, FakeOpenAI(fingerprints={3: "fp_b"}))
    assert not (sets / "luna-k3" / GENERATED_ANSWERS_FILE.name).exists()


def test_refuses_without_preflight(sets, main_root):  # noqa: F811 (fixture)
    (sets / STRESS_PREFLIGHT_FILE.name).unlink()
    client = FakeOpenAI()
    with pytest.raises(RuntimeError, match="preflight"):
        gen("mini-k1", sets, main_root, client)
    assert client.requests == [] and client.log == []


def test_takes_weak_model_from_preflight(main_root, tmp_path):  # noqa: F811 (fixture)
    out = tmp_path / "sets"
    explore_sets.prepare("mini-k1", main_root, out)
    fallback = {**CREATED, STRESS_WEAK_MODEL_FALLBACK: WEAK_CREATED}
    del fallback[STRESS_WEAK_MODEL]  # the API does not list the primary
    explore_sets.preflight(
        FakeOpenAI(fallback),
        root=main_root,
        out=lambda _: None,
        out_file=out / STRESS_PREFLIGHT_FILE.name,
    )
    _, client = gen("mini-k1", out, main_root, FakeOpenAI(fallback))
    assert {r["model"] for r in client.requests} == {STRESS_WEAK_MODEL_FALLBACK}
    rec = record(out / "mini-k1")
    assert rec["price_per_mtok"] == [
        STRESS_WEAK_FALLBACK_PRICE_INPUT_PER_MTOK,
        STRESS_WEAK_FALLBACK_PRICE_OUTPUT_PER_MTOK,
    ]


def test_refuses_weak_model_other_than_earlier_sets(sets, main_root):  # noqa: F811 (fixture)
    gen("mini-k1", sets, main_root)
    pre = sets / STRESS_PREFLIGHT_FILE.name
    stored = json.loads(pre.read_text(encoding="utf-8"))
    stored["weak_model"] = STRESS_WEAK_MODEL_FALLBACK
    stored["created"][STRESS_WEAK_MODEL_FALLBACK] = stored["created"].pop(STRESS_WEAK_MODEL)
    pre.write_text(json.dumps(stored), encoding="utf-8")
    created = {**CREATED, STRESS_WEAK_MODEL_FALLBACK: WEAK_CREATED}
    client = FakeOpenAI(created)
    with pytest.raises(RuntimeError, match="mini-k1"):
        gen("mini-k3", sets, main_root, client)
    assert client.requests == []


def test_refuses_stale_preflight(sets, main_root):  # noqa: F811 (fixture)
    client = FakeOpenAI({**CREATED, LLM_MODEL: LUNA_CREATED + 60})
    with pytest.raises(RuntimeError, match="preflight"):
        gen("luna-k1", sets, main_root, client)
    assert client.requests == []


def test_refuses_prefix_of_another_main_retrieval(sets, main_root):  # noqa: F811 (fixture)
    runs = at(main_root, EMBEDDING_RUNS_FILE)
    latest = json.loads(runs.read_text(encoding="utf-8").splitlines()[-1])
    latest["outputs_sha256"] = {k: "0" * 64 for k in latest["outputs_sha256"]}
    with runs.open("a", encoding="utf-8") as f:
        f.write(json.dumps(latest) + "\n")
    client = FakeOpenAI()
    with pytest.raises(RuntimeError, match="source_sha256"):
        gen("luna-k1", sets, main_root, client)
    assert client.requests == []


def test_refuses_unprepared_or_unknown_condition(sets, main_root):  # noqa: F811 (fixture)
    with pytest.raises(ValueError, match="unknown condition"):
        gen("luna-k9", sets, main_root)
    with pytest.raises(RuntimeError, match="preflight"):
        gen("luna-k5", sets, main_root)  # luna_changed is False: not a condition of this run
    shutil.rmtree(sets / "mini-k1")
    with pytest.raises(FileNotFoundError, match="prepare"):
        gen("mini-k1", sets, main_root)


def test_restart_continues_from_journal(sets, main_root):  # noqa: F811 (fixture)
    with pytest.raises(ConnectionError):
        gen("mini-k3", sets, main_root, FakeOpenAI(fail_at=3))
    count, second = gen("mini-k3", sets, main_root)
    assert len(second.requests) == QUESTIONS * len(KEYS) - 2  # two answers were paid for
    rec = record(sets / "mini-k3")
    assert rec["sessions"] == 2 and rec["aborts"] == 1 and count == QUESTIONS * len(KEYS)


def test_scaffold_accepts_the_set(sets, main_root):  # noqa: F811 (fixture)
    gen("mini-k1", sets, main_root)
    set_dir = sets / "mini-k1"
    chunk_files = {k: at(main_root, p) for k, p in CHUNK_FILES.items()}
    # the record scaffold checks: the latest generate run over these inputs and answers
    require_run(
        set_dir / PILOT_RUNS_FILE_NAME,
        "generate",
        EXPERIMENT,
        [set_dir / "questions.csv", set_dir / "ground_truth.csv", *chunk_files.values()],
        [set_dir / GENERATED_ANSWERS_FILE.name],
    )
    accepted = inspect.signature(evaluate_answers.scaffold).parameters
    paths = {k: v for k, v in evaluate_answers.pilot_paths(set_dir).items() if k in accepted}
    assert evaluate_answers.scaffold(**paths, chunk_files=chunk_files) == QUESTIONS * len(KEYS)


def test_cli_generate(sets, main_root, monkeypatch, capsys):  # noqa: F811 (fixture)
    monkeypatch.setattr(explore, "require_clean_tree", lambda: None)
    monkeypatch.setattr(explore_sets.llm_client, "_openai_client", lambda: FakeOpenAI())
    monkeypatch.setattr("llm_client._openai_client", lambda: FakeOpenAI())
    argv = ["--mode", "generate", "--condition", "luna-k1", "--sets", str(sets)]
    assert explore.main([*argv, "--root", str(main_root)]) == 0
    assert "luna-k1" in capsys.readouterr().out
    assert (sets / "luna-k1" / GENERATED_ANSWERS_FILE.name).exists()


def test_cli_generate_needs_a_condition(sets, main_root):  # noqa: F811 (fixture)
    with pytest.raises(SystemExit):
        explore.main(["--mode", "generate", "--sets", str(sets), "--root", str(main_root)])


def test_cli_generate_needs_a_clean_tree(sets, main_root, monkeypatch):  # noqa: F811
    """The record names the exact code that ran (ADR 0050): a dirty tree stops before any call."""
    client = FakeOpenAI()
    monkeypatch.setattr("llm_client._openai_client", lambda: client)

    def dirty():
        raise RuntimeError("uncommitted changes")

    monkeypatch.setattr(explore, "require_clean_tree", dirty)
    argv = ["--mode", "generate", "--condition", "luna-k1", "--sets", str(sets)]
    with pytest.raises(RuntimeError, match="uncommitted"):
        explore.main([*argv, "--root", str(main_root)])
    assert client.requests == [] and client.log == []


def test_refuses_another_snapshot_of_a_model_used_before(sets, main_root):  # noqa: F811
    """luna-k1 generated against creation time A; the API now reports B (preflight rerun): luna-k3
    must not mix snapshots, it names the set to regenerate."""
    gen("luna-k1", sets, main_root)
    changed = {**CREATED, LLM_MODEL: LUNA_CREATED + 3600}
    explore_sets.preflight(
        FakeOpenAI(changed),
        root=main_root,
        out=lambda _: None,
        out_file=sets / STRESS_PREFLIGHT_FILE.name,
    )
    client = FakeOpenAI(changed)
    with pytest.raises(RuntimeError, match="luna-k1"):
        gen("luna-k3", sets, main_root, client)
    assert client.requests == []


def test_refuses_a_missing_main_retrieval_hash(sets, main_root):  # noqa: F811 (fixture)
    """No None == None pass: a main retrieve record without the output hash stops."""
    runs = sets / "luna-k1" / PILOT_RUNS_FILE_NAME
    records = [json.loads(line) for line in runs.read_text(encoding="utf-8").splitlines()]
    for r in records:
        r.pop("source_sha256", None)
    runs.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    main_runs = at(main_root, EMBEDDING_RUNS_FILE)
    latest = json.loads(main_runs.read_text(encoding="utf-8").splitlines()[-1])
    del latest["outputs_sha256"]
    with main_runs.open("a", encoding="utf-8") as f:
        f.write(json.dumps(latest) + "\n")
    client = FakeOpenAI()
    with pytest.raises(RuntimeError, match="source_sha256"):
        gen("luna-k1", sets, main_root, client)
    assert client.requests == []


def test_preflight_keeps_the_previous_result(main_root, tmp_path):  # noqa: F811 (fixture)
    out_file = tmp_path / STRESS_PREFLIGHT_FILE.name
    for _ in range(2):
        explore_sets.preflight(FakeOpenAI(), root=main_root, out=lambda _: None, out_file=out_file)
    kept = sorted(tmp_path.glob("preflight.*.json"))
    assert len(kept) == 1 and json.loads(kept[0].read_text(encoding="utf-8"))["weak_model"]
    assert out_file.exists()


def _preflight(sets, main_root, **kwargs):  # noqa: F811 (fixture)
    return explore_sets.preflight(
        FakeOpenAI(),
        root=main_root,
        out=lambda _: None,
        out_file=sets / STRESS_PREFLIGHT_FILE.name,
        **kwargs,
    )


def test_generate_refuses_while_the_preflight_is_over_budget(sets, main_root, monkeypatch):  # noqa: F811
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", 1e-9)
    assert _preflight(sets, main_root)["over_budget"] is True
    client = FakeOpenAI()
    with pytest.raises(RuntimeError, match="STRESS_BUDGET_USD") as error:
        gen("luna-k1", sets, main_root, client)
    assert "--drop" in str(error.value)
    assert client.requests == [] and client.log == []


def test_prepare_refuses_while_the_preflight_is_over_budget(main_root, tmp_path, monkeypatch):  # noqa: F811
    out = tmp_path / "sets"
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", 1e-9)
    _preflight(out, main_root)
    with pytest.raises(RuntimeError, match="--drop"):
        explore_sets.prepare("luna-k1", main_root, out)
    assert not (out / "luna-k1").exists()


def test_dropped_condition_is_refused_everywhere(main_root, tmp_path):  # noqa: F811 (fixture)
    out = tmp_path / "sets"
    explore_sets.prepare("mini-k3", main_root, out)  # prepared before the drop was decided
    pre = _preflight(out, main_root, drop=1)
    assert pre["dropped"] == ["mini-k3"] and pre["over_budget"] is False
    _preflight(tmp_path / "other", main_root, drop=1)
    with pytest.raises(RuntimeError, match=r"nicht durchgeführt \(Budget\)"):
        explore_sets.prepare("mini-k3", main_root, tmp_path / "other")
    client = FakeOpenAI()
    with pytest.raises(RuntimeError, match=r"nicht durchgeführt \(Budget\)"):
        gen("mini-k3", out, main_root, client)
    for check in (explore_sets.rating_condition, explore_sets.ragas_condition):
        with pytest.raises(RuntimeError, match=r"nicht durchgeführt \(Budget\)"):
            check("mini-k3", out, main_root, client)
    assert client.requests == [] and client.log == []
    explore_sets.prepare("luna-k1", main_root, out)  # a kept condition still prepares


def test_generate_checks_the_budget_before_the_paid_call(sets, main_root, monkeypatch):  # noqa: F811
    cond = explore_sets.CONDITIONS["mini-k5"]
    needed = explore_sets.generation_estimate(cond, main_root) * explore_sets.STRESS_COST_MARGIN
    spent = explore_sets.spent_usd(sets)
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", spent + needed * 0.99)
    client = FakeOpenAI()
    with pytest.raises(RuntimeError, match="Generierung") as error:
        gen("mini-k5", sets, main_root, client)
    assert f"{needed:.2f} USD" in str(error.value)
    assert client.requests == []
    assert not (sets / "mini-k5" / GENERATED_ANSWERS_FILE.name).exists()
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", spent + needed * 1.01)
    gen("mini-k5", sets, main_root)  # just within the budget: runs


def test_restart_budgets_only_the_unjournaled_answers(sets, main_root, monkeypatch):  # noqa: F811
    """After a stop, spent_usd charges the journaled answers; the gate of the restart plans
    only the rest, so a budget that covers just the remainder lets it finish."""
    cond = explore_sets.CONDITIONS["mini-k5"]
    full = explore_sets.generation_estimate(cond, main_root)
    with pytest.raises(ConnectionError):
        gen("mini-k5", sets, main_root, FakeOpenAI(fail_at=4))  # three answers journaled
    done = explore_sets.generation_done(sets / "mini-k5")
    assert len(done) == 3
    rest = explore_sets.generation_estimate(cond, main_root, done=done)
    assert 0 < rest < full
    assert explore_sets.generation_estimate(cond, main_root, done=set()) == pytest.approx(full)
    spent = explore_sets.spent_usd(sets)
    assert spent > 0  # the journaled answers are charged as spent
    margin = explore_sets.STRESS_COST_MARGIN
    budget = spent + rest * margin * 1.01
    assert budget < spent + full * margin  # the whole condition again would not fit
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", budget)
    _, client = gen("mini-k5", sets, main_root)
    assert len(client.requests) == QUESTIONS * (len(KEYS) + 1) - 3  # C1-C3 and K0, minus paid


def test_generate_refuses_its_own_record_of_another_snapshot(sets, main_root):  # noqa: F811
    gen("mini-k1", sets, main_root)
    pre = sets / STRESS_PREFLIGHT_FILE.name
    stored = json.loads(pre.read_text(encoding="utf-8"))
    stored["created"][STRESS_WEAK_MODEL]["now"] = explore_sets.created_iso(WEAK_CREATED + 9)
    pre.write_text(json.dumps(stored), encoding="utf-8")
    client = FakeOpenAI({**CREATED, STRESS_WEAK_MODEL: WEAK_CREATED + 9})
    with pytest.raises(RuntimeError, match="mini-k1 \\("):
        gen("mini-k1", sets, main_root, client)
    assert client.requests == []
