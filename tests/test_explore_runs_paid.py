"""Paid steps of the exploratory robustness runs (ADR 0053): generation (A1, B), rating with the
main and a second judge (A1, A2, B, C) and the embedding check (E). Every guard of a paid step
is tested: clean tree, stored preflight, budget before and while running, model state at run
time, journal and resume, run record and spending ledger. No test calls the API: the client is
a fake that records every request."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_explore_runs import (  # noqa: F401 (fixture)
    JUDGE2_CREATED,
    LUNA_CREATED,
    QIDS,
    SOL_CREATED,
    WEAK_CREATED,
    _csv_rows,
    _pre,
    at,
    main_root,
)

import config
import explore_runs
import generate
import prompt
import run_log
from config import (
    C3TOK_CONTEXT_FILE_NAME,
    GENERATED_ANSWERS_FILE,
    GENERATION_JOURNAL_FILE,
    JUDGE2_MODEL,
    LLM_MODEL,
    LLM_RATER_MODEL,
    LLM_REASONING_EFFORT,
    LLM_SEED,
    PILOT_RUNS_FILE_NAME,
    RETRIEVED_RESULTS_FILE,
    STRATEGY_IDS,
    STRESS_SEED,
    STRESS_WEAK_MODEL,
)
from run_log import latest_run

KEYS = list(STRATEGY_IDS)
EXPERIMENT = ",".join(KEYS)
CREATED = {
    LLM_MODEL: LUNA_CREATED,
    LLM_RATER_MODEL: SOL_CREATED,
    STRESS_WEAK_MODEL: WEAK_CREATED,
    JUDGE2_MODEL: JUDGE2_CREATED,
}


def verdict(n: int, call: int, control: bool) -> dict:
    """A valid parsed judge answer; varies with the call so a wrong code mapping shows."""
    answer = {
        "declines": "no",
        "points": ["covered" if call % 2 else "missing"] * n,
        "core_wrong": "no",
        "other_error": "no",
        "grounded": "all" if call % 3 else "some",
        "hallucination": "none",
        "answers_question": "yes",
        "direct": "yes",
        "wordy": "yes" if call % 2 else "no",
        "reason": f"call {call}",
    }
    if control:
        del answer["grounded"]
    return answer


class FakeAPI:
    """models.retrieve, chat.completions.create (answers; judge verdicts for requests with a
    response format) and embeddings.create; records every request, no network.

    `usage` (prompt, completion) overrides the reported tokens; `fail_at` N raises on the N-th
    chat or embedding request; `fingerprints` maps a request number to its fingerprint."""

    def __init__(self, created=None, usage=None, fail_at=None, fingerprints=None, dims=None):
        self.created = dict(CREATED if created is None else created)
        self.lookups: list[str] = []
        self.requests: list[dict] = []
        self.judged: list[dict] = []
        self.embedded: list[dict] = []
        self.usage = usage
        self.fail_at = fail_at
        self.fingerprints = fingerprints or {}
        self.dims = dims or config.EMBED_SMALL_DIMENSIONS
        created, lookups = self.created, self.lookups

        class Models:
            def retrieve(self, model):
                lookups.append(model)
                if model not in created:
                    import httpx
                    import openai

                    request = httpx.Request("GET", f"https://api.example/models/{model}")
                    raise openai.NotFoundError(
                        "not listed", response=httpx.Response(404, request=request), body=None
                    )
                return SimpleNamespace(created=created[model])

        self.models = Models()
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.embeddings = SimpleNamespace(create=self.embed)

    def _calls(self) -> int:
        return len(self.requests) + len(self.embedded)

    def create(self, **request):
        if self._calls() + 1 == self.fail_at:
            raise ConnectionError("network down")
        self.requests.append(request)
        n = len(self.requests)
        prompt_tokens, completion_tokens = self.usage or (1000 + n, 100 + n)
        if "response_format" in request:
            self.judged.append(request)
            schema = request["response_format"]["json_schema"]["schema"]
            points = schema["properties"]["points"]["minItems"]
            control = "grounded" not in schema["properties"]
            content = json.dumps(verdict(points, len(self.judged), control))
        else:
            content = f"Answer {n}."
        model = f"{request['model']}-reported"
        return SimpleNamespace(
            model=model,
            system_fingerprint=self.fingerprints.get(n, "fp_a"),
            choices=[
                SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")
            ],
            usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
            model_dump=lambda mode: {"id": f"call-{n}", "model": model},
        )

    def embed(self, **request):
        if self._calls() + 1 == self.fail_at:
            raise ConnectionError("network down")
        self.embedded.append(request)
        import hashlib

        import numpy as np

        data = []
        for i, text in enumerate(request["input"]):
            seed = int(hashlib.sha256((request["model"] + text).encode()).hexdigest()[:8], 16)
            vector = np.random.default_rng(seed).normal(size=self.dims)
            data.append(SimpleNamespace(index=i, embedding=(vector / np.linalg.norm(vector))))
        tokens = (self.usage or (sum(len(t.split()) for t in request["input"]), 0))[0]
        return SimpleNamespace(data=data, usage=SimpleNamespace(prompt_tokens=tokens))


@pytest.fixture(autouse=True)
def clean_tree(monkeypatch):
    """The worktree of a test run is never clean; each test that checks the guard sets its own."""
    calls: list[int] = []
    monkeypatch.setattr(run_log, "require_clean_tree", lambda: calls.append(1))
    return calls


def _main_journal(root: Path, tmp_path: Path) -> Path:
    """The main run's generation journal, as generate.py writes it with its pinned settings
    (the miniature main run has none): every request of the main generation, journaled."""
    out = tmp_path / "main-generation"
    client = FakeAPI()
    import functools

    import llm_client

    generate.generate(
        functools.partial(llm_client.complete, client=client),
        lambda: llm_client.model_created(client),
        results_file=at(root, RETRIEVED_RESULTS_FILE),
        questions_file=at(root, config.QUESTIONS_FILE),
        ground_truth_file=at(root, config.GROUND_TRUTH_FILE),
        chunk_files={k: at(root, p) for k, p in config.CHUNK_FILES.items()},
        out_file=out / GENERATED_ANSWERS_FILE.name,
        control_file=out / config.GENERATED_ANSWERS_CONTROL_FILE.name,
        runs_file=out / PILOT_RUNS_FILE_NAME,
        retrieval_runs_file=at(root, config.EMBEDDING_RUNS_FILE),
        journal_file=out / GENERATION_JOURNAL_FILE.name,
    )
    journal = at(root, GENERATION_JOURNAL_FILE)
    journal.write_bytes((out / GENERATION_JOURNAL_FILE.name).read_bytes())
    return client


@pytest.fixture
def main_requests(main_root, tmp_path):  # noqa: F811 (fixture)
    """The main generation journal written into the miniature main run; its requests."""
    return _main_journal(main_root, tmp_path).requests


@pytest.fixture
def robust(main_root, main_requests, tmp_path):  # noqa: F811 (fixture)
    """The preflight with unchanged models and every set prepared."""
    _, robust_dir = _pre(main_root, tmp_path)
    for name in config.ROBUST_RUNS:
        explore_runs.prepare_run(name, main_root, robust_dir)
    return robust_dir


def _journal_items(path: Path) -> list[dict]:
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return [e for e in entries if e.get("kind") == "item"]


def _gen(name, robust_dir, root, client=None):
    client = client or FakeAPI()
    return explore_runs.generate_run(name, client, robust_dir, root), client


# ---------------------------------------------------------------- Task 4: generation (A1, B)


def test_repeat_gen_sends_the_main_requests_byte_for_byte(main_root, robust, main_requests):  # noqa: F811
    count, client = _gen("repeat-gen", robust, main_root)
    assert count == len(QIDS) * len(KEYS)
    main_items = {
        (e["question_id"], e["strategy"]): e["messages_sha256"]
        for e in _journal_items(at(main_root, GENERATION_JOURNAL_FILE))
    }
    items = _journal_items(robust / "repeat-gen" / GENERATION_JOURNAL_FILE.name)
    assert len(items) == len(QIDS) * len(KEYS)
    for e in items:
        assert e["messages_sha256"] == main_items[(e["question_id"], e["strategy"])]
    # the whole request body, not only the messages: model, effort, temperature, limit, seed
    main_rag = [json.dumps(r, sort_keys=True) for r in main_requests if "[Excerpt" in str(r)]
    assert sorted(json.dumps(r, sort_keys=True) for r in client.requests) == sorted(main_rag)
    assert all(
        (r["model"], r["reasoning_effort"], r["seed"])
        == (LLM_MODEL, LLM_REASONING_EFFORT, LLM_SEED)
        for r in client.requests
    )
    rec = latest_run(robust / "repeat-gen" / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
    assert rec["label"] == "explorativ" and rec["run"] == "repeat-gen"
    assert rec["retrieval_step"] == explore_runs.CONTEXT_STEP


def test_repeat_gen_refuses_requests_unlike_the_main_run(main_root, robust):  # noqa: F811
    journal = at(main_root, GENERATION_JOURNAL_FILE)
    lines = journal.read_text(encoding="utf-8").splitlines()
    item = json.loads(lines[2])
    item["messages_sha256"] = "0" * 64
    lines[2] = json.dumps(item)
    journal.write_text("\n".join(lines) + "\n", encoding="utf-8")
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="main run"):
        _gen("repeat-gen", robust, main_root, client)
    assert client.requests == []


def test_repeat_gen_needs_the_main_journal(main_root, robust):  # noqa: F811
    at(main_root, GENERATION_JOURNAL_FILE).unlink()
    client = FakeAPI()
    with pytest.raises(RuntimeError, match=GENERATION_JOURNAL_FILE.name):
        _gen("repeat-gen", robust, main_root, client)
    assert client.requests == []


@pytest.mark.parametrize("name", ["c3tok-luna", "c3tok-mini"])
def test_c3tok_sends_k_q_chunks_of_c3_only(name, main_root, robust):  # noqa: F811
    count, client = _gen(name, robust, main_root)
    set_dir = robust / name
    k = {r["question_id"]: int(r["k"]) for r in _csv_rows(set_dir / C3TOK_CONTEXT_FILE_NAME)}
    assert count == len(QIDS) == len(client.requests)
    chunks = {c["chunk_id"]: c for c in explore_runs._chunks(main_root, "C3")}
    context = {}
    for r in _csv_rows(set_dir / RETRIEVED_RESULTS_FILE.name):
        context.setdefault(r["question_id"], []).append((int(r["rank"]), r["chunk_id"]))
    questions = {r["question_id"]: r["question"] for r in _csv_rows(set_dir / "questions.csv")}
    by_question = {}
    for qid in QIDS:  # generate.py's prompt: the k_q chunks in rank order
        ids = [cid for _, cid in sorted(context[qid])]
        assert len(ids) == k[qid]
        by_question[qid] = prompt.messages(questions[qid], prompt.context(ids, chunks))
    assert sorted(json.dumps(r["messages"]) for r in client.requests) == sorted(
        json.dumps(m) for m in by_question.values()
    )
    answers = _csv_rows(set_dir / GENERATED_ANSWERS_FILE.name)
    assert {a["strategy"] for a in answers} == {"C3"}
    assert all(len(a["sources"].split(";")) == k[a["question_id"]] for a in answers)
    rec = latest_run(set_dir / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
    assert rec["strategies"] == ["C3"] and rec["top_k"] == k
    if name == "c3tok-mini":
        assert all(r["model"] == STRESS_WEAK_MODEL for r in client.requests)
        assert all(
            r["seed"] == STRESS_SEED and "reasoning_effort" not in r for r in client.requests
        )
    else:
        assert all(r["model"] == LLM_MODEL and r["seed"] == LLM_SEED for r in client.requests)


def test_c3tok_mini_logs_changing_fingerprints(main_root, robust):  # noqa: F811
    _gen("c3tok-mini", robust, main_root, FakeAPI(fingerprints={2: "fp_b"}))
    rec = latest_run(robust / "c3tok-mini" / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
    assert rec["system_fingerprints"] == {"fp_a": 1, "fp_b": 1}


def test_generation_resumes_without_a_second_call(main_root, robust):  # noqa: F811
    first = FakeAPI(fail_at=3)
    with pytest.raises(ConnectionError):
        _gen("repeat-gen", robust, main_root, first)
    assert len(first.requests) == 2
    assert not (robust / "repeat-gen" / GENERATED_ANSWERS_FILE.name).exists()
    _, second = _gen("repeat-gen", robust, main_root)
    # the miniature's C1 and C2 chunks share their text: count by (question, strategy)
    assert len(first.requests) + len(second.requests) == len(QIDS) * len(KEYS)
    items = _journal_items(robust / "repeat-gen" / GENERATION_JOURNAL_FILE.name)
    asked = [(e["question_id"], e["strategy"]) for e in items]
    assert len(asked) == len(set(asked)) == len(QIDS) * len(KEYS)


def test_generation_writes_record_and_ledger(main_root, robust):  # noqa: F811
    _gen("c3tok-luna", robust, main_root)
    rec = latest_run(robust / "c3tok-luna" / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
    ledger = [
        json.loads(line)
        for line in (robust / config.ROBUST_LEDGER_FILE_NAME).read_text().splitlines()
    ]
    assert [(e["run"], e["step"], e["cost_usd"]) for e in ledger] == [
        ("c3tok-luna", "generate", rec["cost_usd"])
    ]
    assert explore_runs.spent_usd(robust) == pytest.approx(rec["cost_usd"])
    with pytest.raises(FileExistsError):  # a finished set is never generated again
        _gen("c3tok-luna", robust, main_root)


def test_generation_refuses_over_budget_before_any_call(main_root, robust, monkeypatch):  # noqa: F811
    monkeypatch.setattr(explore_runs, "ROBUST_BUDGET_USD", 1e-9)
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="Budget"):
        _gen("repeat-gen", robust, main_root, client)
    assert client.requests == []


def test_generation_stops_when_its_journal_eats_the_budget(main_root, robust, monkeypatch):  # noqa: F811
    estimate = explore_runs.generation_estimate("repeat-gen", robust, main_root)
    monkeypatch.setattr(
        explore_runs, "ROBUST_BUDGET_USD", estimate * config.STRESS_COST_MARGIN * 1.5
    )
    client = FakeAPI(usage=(100_000_000, 0))  # one answer costs far more than the estimate
    with pytest.raises(RuntimeError, match="Budget"):
        _gen("repeat-gen", robust, main_root, client)
    assert len(client.requests) == 1
    assert not (robust / "repeat-gen" / GENERATED_ANSWERS_FILE.name).exists()
    journal = robust / "repeat-gen" / GENERATION_JOURNAL_FILE.name
    assert [e["kind"] for e in map(json.loads, journal.read_text().splitlines())][-1] == "abort"


@pytest.mark.parametrize(
    ("name", "model"), [("repeat-gen", LLM_MODEL), ("c3tok-mini", STRESS_WEAK_MODEL)]
)
def test_generation_refuses_a_changed_model(name, model, main_root, robust):  # noqa: F811
    client = FakeAPI({**CREATED, model: CREATED[model] + 1})
    with pytest.raises(RuntimeError, match="preflight|Vorabprüfung"):
        _gen(name, robust, main_root, client)
    assert client.requests == []


def test_generation_needs_a_clean_tree_first(main_root, robust, monkeypatch):  # noqa: F811
    def dirty():
        raise RuntimeError("uncommitted changes")

    monkeypatch.setattr(run_log, "require_clean_tree", dirty)
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="uncommitted"):
        _gen("repeat-gen", robust, main_root, client)
    assert client.requests == [] and client.lookups == []


def test_generation_refuses_without_preflight_and_rate_runs(main_root, robust):  # noqa: F811
    with pytest.raises(ValueError, match="rated"):
        _gen("repeat-rate", robust, main_root)
    (robust / "preflight.json").unlink()
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="preflight"):
        _gen("repeat-gen", robust, main_root, client)
    assert client.requests == []


def test_generate_defaults_keep_the_main_behaviour():
    import inspect

    params = inspect.signature(generate.generate).parameters
    assert params["strategies"].default is None
    assert params["expect_messages_sha256"].default is None
    assert params["k"].default == config.TOP_K


# ---------------------------------------------------------------- Task 5: rating (A1, A2, B, C)


def _rate(name, robust_dir, root, client=None):
    client = client or FakeAPI()
    return explore_runs.rate_run(name, client, robust_dir, root), client


def _records(set_dir: Path, step: str, strategy: str) -> list[dict]:
    lines = (set_dir / PILOT_RUNS_FILE_NAME).read_text(encoding="utf-8").splitlines()
    return [
        r for r in map(json.loads, lines) if (r.get("step"), r.get("strategy")) == (step, strategy)
    ]


def _ledger(robust_dir: Path) -> list[dict]:
    path = robust_dir / config.ROBUST_LEDGER_FILE_NAME
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_judge2_request_without_reasoning_effort(main_root, robust):  # noqa: F811
    _, client = _rate("judge2-main", robust, main_root)
    assert len(client.judged) == len(QIDS) * (len(KEYS) + 1)  # C1-C3 and K0
    for r in client.judged:
        assert r["model"] == JUDGE2_MODEL and "reasoning_effort" not in r
        assert r["temperature"] == 0 and r["seed"] == config.LLM_RATER_SEED
        assert r["max_completion_tokens"] == config.LLM_RATER_MAX_TOKENS


def test_judge2_cost_at_its_prices_and_both_steps_in_the_ledger(main_root, robust):  # noqa: F811
    _rate("judge2-main", robust, main_root)
    set_dir = robust / "judge2-main"
    price = (config.JUDGE2_PRICE_INPUT_PER_MTOK, config.JUDGE2_PRICE_OUTPUT_PER_MTOK)
    for step, strategy in explore_runs.final_steps("judge2-main"):
        rec = latest_run(set_dir / PILOT_RUNS_FILE_NAME, step, strategy)
        assert rec["model"] == JUDGE2_MODEL and rec["reasoning_effort"] is None
        assert rec["label"] == "explorativ" and rec["run"] == "judge2-main"
        expected = (rec["prompt_tokens"] * price[0] + rec["completion_tokens"] * price[1]) / 1e6
        assert rec["cost_usd"] == pytest.approx(expected)
    ledger = _ledger(robust)
    assert sorted((e["run"], e["step"]) for e in ledger) == [
        ("judge2-main", "llm_rater"),
        ("judge2-main", "llm_rater_control"),
    ]
    assert explore_runs.finished(robust, "judge2-main")
    total = sum(e["cost_usd"] for e in ledger)
    assert explore_runs.spent_usd(robust) == pytest.approx(total)


def test_judge2_logs_a_changing_fingerprint(main_root, robust):  # noqa: F811
    _rate("judge2-main", robust, main_root, FakeAPI(fingerprints={2: "fp_b", 7: "fp_c"}))
    set_dir = robust / "judge2-main"
    rec = latest_run(set_dir / PILOT_RUNS_FILE_NAME, "llm_rater", EXPERIMENT)
    assert rec["system_fingerprints"] == {"fp_a": len(QIDS) * len(KEYS) - 1, "fp_b": 1}
    assert rec["system_fingerprint"] is None
    k0 = latest_run(set_dir / PILOT_RUNS_FILE_NAME, "llm_rater_control", "K0")
    assert k0["system_fingerprints"] == {"fp_a": len(QIDS) - 1, "fp_c": 1}


def test_main_judge_still_stops_on_a_changing_fingerprint(main_root, robust):  # noqa: F811
    with pytest.raises(RuntimeError, match="system_fingerprint"):
        _rate("repeat-rate", robust, main_root, FakeAPI(fingerprints={2: "fp_b"}))
    assert not (robust / "repeat-rate" / config.SCORES_FILE.name).exists()


def test_judge2_rates_k0_with_the_k0_rules(main_root, robust):  # noqa: F811
    from atomic_csv import read_csv
    from control_k0 import CONTROL_SCORES_HEADER

    _, client = _rate("judge2-main", robust, main_root)
    set_dir = robust / "judge2-main"
    k0 = [
        r
        for r in client.judged
        if "grounded" not in r["response_format"]["json_schema"]["schema"]["properties"]
    ]
    assert len(k0) == len(QIDS)
    scores = read_csv(set_dir / config.SCORES_CONTROL_FILE.name, CONTROL_SCORES_HEADER)
    assert sorted(r["question_id"] for r in scores) == QIDS
    assert {r["strategy"] for r in scores} == {"K0"}


def test_repeat_rate_uses_the_main_judge_unchanged(main_root, robust):  # noqa: F811
    from atomic_csv import read_csv
    from evaluate_answers import SCORES_HEADER

    _, client = _rate("repeat-rate", robust, main_root)
    assert len(client.judged) == len(QIDS) * len(KEYS)
    for r in client.judged:
        assert r["model"] == LLM_RATER_MODEL
        assert r["reasoning_effort"] == config.LLM_RATER_REASONING_EFFORT
        assert r["seed"] == config.LLM_RATER_SEED
    set_dir = robust / "repeat-rate"
    rec = latest_run(set_dir / PILOT_RUNS_FILE_NAME, "llm_rater", EXPERIMENT)
    assert "system_fingerprints" not in rec and rec["system_fingerprint"] == "fp_a"
    expected = (
        rec["prompt_tokens"] * config.RAGAS_JUDGE_PRICE_INPUT_PER_MTOK
        + rec["completion_tokens"] * config.RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK
    ) / 1e6
    assert rec["cost_usd"] == pytest.approx(expected)
    scores = read_csv(set_dir / config.SCORES_FILE.name, SCORES_HEADER)
    assert [(r["question_id"], r["strategy"]) for r in scores] == [
        (q, k) for q in QIDS for k in KEYS
    ]
    assert not (set_dir / config.SCORES_CONTROL_FILE.name).exists()
    assert explore_runs.finished(robust, "repeat-rate")


def test_llm_rater_defaults_keep_the_main_judge():
    import inspect

    import llm_rater

    params = inspect.signature(llm_rater.run).parameters
    assert params["judge"].default == LLM_RATER_MODEL
    assert params["extra"].default is None
    assert params["control"].default is False


@pytest.mark.parametrize("name", ["repeat-gen", "c3tok-luna", "c3tok-mini"])
def test_generated_runs_are_rated_after_generation(name, main_root, robust):  # noqa: F811
    from atomic_csv import read_csv
    from evaluate_answers import SCORES_HEADER

    client = FakeAPI()
    with pytest.raises(RuntimeError, match="generate"):
        _rate(name, robust, main_root, client)
    assert client.requests == []
    _gen(name, robust, main_root)
    _, client = _rate(name, robust, main_root)
    strategies = config.ROBUST_RUNS[name]["strategies"]
    assert len(client.judged) == len(QIDS) * len(strategies)
    scores = read_csv(robust / name / config.SCORES_FILE.name, SCORES_HEADER)
    assert [(r["question_id"], r["strategy"]) for r in scores] == [
        (q, k) for q in QIDS for k in strategies
    ]
    assert explore_runs.finished(robust, name)
    assert [(e["run"], e["step"]) for e in _ledger(robust)] == [
        (name, "generate"),
        (name, "llm_rater"),
    ]


def test_c3tok_judge_sees_the_k_q_excerpts(main_root, robust):  # noqa: F811
    _gen("c3tok-luna", robust, main_root)
    _, client = _rate("c3tok-luna", robust, main_root)
    k = {
        r["question_id"]: int(r["k"])
        for r in _csv_rows(robust / "c3tok-luna" / C3TOK_CONTEXT_FILE_NAME)
    }
    assert len(client.judged) == len(QIDS)
    items = [
        json.loads(line)
        for line in (robust / "c3tok-luna" / config.SCORING_ITEMS_FILE.name)
        .read_text()
        .splitlines()
    ]
    assert sorted(len(i["excerpts"]) for i in items) == sorted(k.values())


def test_judge_estimate_from_the_actual_answers(main_root, robust):  # noqa: F811
    copied = explore_runs.rater_estimate("repeat-rate", robust, main_root)
    _gen("repeat-gen", robust, main_root, FakeAPI(usage=(1000, 500)))  # far longer answers
    longer = explore_runs.rater_estimate("repeat-gen", robust, main_root)
    assert longer > copied
    # the copied main answers: exactly the main judge's tokens per answer
    rec = latest_run(at(main_root, config.GENERATION_RUNS_FILE), "llm_rater", EXPERIMENT)
    assert copied == pytest.approx(rec["cost_usd"])
    # K0 counted only where the run rates it, at the second judge's prices
    with_k0 = explore_runs.rater_estimate("judge2-main", robust, main_root)
    k0 = explore_runs.rater_estimate("judge2-main", robust, main_root, control=True)
    assert with_k0 > k0 > 0


def test_rating_refuses_over_budget_before_any_call(main_root, robust, monkeypatch):  # noqa: F811
    monkeypatch.setattr(explore_runs, "ROBUST_BUDGET_USD", 1e-9)
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="Budget"):
        _rate("judge2-main", robust, main_root, client)
    assert client.requests == []
    assert not (robust / "judge2-main" / config.SCORING_ITEMS_FILE.name).exists()


def test_rating_stops_when_its_journal_eats_the_budget(main_root, robust, monkeypatch):  # noqa: F811
    estimate = explore_runs.rater_estimate("repeat-rate", robust, main_root)
    monkeypatch.setattr(
        explore_runs, "ROBUST_BUDGET_USD", estimate * config.STRESS_COST_MARGIN * 1.5
    )
    client = FakeAPI(usage=(100_000_000, 0))
    with pytest.raises(RuntimeError, match="Budget"):
        _rate("repeat-rate", robust, main_root, client)
    assert len(client.judged) == 1
    assert _records(robust / "repeat-rate", "llm_rater", EXPERIMENT) == []


def test_rating_resumes_without_a_second_call(main_root, robust):  # noqa: F811
    first = FakeAPI(fail_at=3)
    with pytest.raises(ConnectionError):
        _rate("judge2-main", robust, main_root, first)
    _, second = _rate("judge2-main", robust, main_root)
    assert len(first.judged) + len(second.judged) == len(QIDS) * (len(KEYS) + 1)
    journal = (
        robust / "judge2-main" / config.LLM_RATER_DIR_NAME / config.LLM_RATER_JOURNAL_FILE_NAME
    )
    codes = [e["code"] for e in _journal_items(journal)]
    assert len(codes) == len(set(codes)) == len(QIDS) * len(KEYS)
    with pytest.raises(FileExistsError):  # a rated set is never rated again
        _rate("judge2-main", robust, main_root)


@pytest.mark.parametrize(
    ("name", "model"), [("repeat-rate", LLM_RATER_MODEL), ("judge2-main", JUDGE2_MODEL)]
)
def test_rating_refuses_a_changed_judge(name, model, main_root, robust):  # noqa: F811
    client = FakeAPI({**CREATED, model: CREATED[model] + 1})
    with pytest.raises(RuntimeError, match="preflight"):
        _rate(name, robust, main_root, client)
    assert client.requests == []


def test_rating_needs_a_clean_tree_first(main_root, robust, monkeypatch):  # noqa: F811
    def dirty():
        raise RuntimeError("uncommitted changes")

    monkeypatch.setattr(run_log, "require_clean_tree", dirty)
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="uncommitted"):
        _rate("repeat-rate", robust, main_root, client)
    assert client.requests == [] and client.lookups == []
