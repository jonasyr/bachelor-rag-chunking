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
    EMBED_SMALL_CREATED,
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
    config.EMBED_SMALL_MODEL: EMBED_SMALL_CREATED,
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

    def __init__(
        self, created=None, usage=None, fail_at=None, fingerprints=None, dims=None, bad=None
    ):
        self.created = dict(CREATED if created is None else created)
        self.lookups: list[str] = []
        self.requests: list[dict] = []
        self.judged: list[dict] = []
        self.embedded: list[dict] = []
        self.usage = usage
        self.fail_at = fail_at
        self.fingerprints = fingerprints or {}
        self.dims = dims or config.EMBED_SMALL_DIMENSIONS
        self.bad = bad or {}  # chat request number -> "length", "empty" or "json" (unusable)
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
        finish = "stop"
        if self.bad.get(n) == "length":
            content, finish = content[:12], "length"
        elif self.bad.get(n) == "empty":
            content = ""
        elif self.bad.get(n) == "json":
            content = "I cannot rate this."
        model = f"{request['model']}-reported"
        return SimpleNamespace(
            model=model,
            system_fingerprint=self.fingerprints.get(n, "fp_a"),
            choices=[
                SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=finish)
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


# ---------------------------------------------------------------- Task 6: embedding check (E)

E = config.ROBUST_EMBED_RUN


def test_vector_files_default_to_the_large_model(tmp_path):
    import numpy as np

    from embed import load_vectors, save_vectors

    ids, texts = ["a", "b"], ["x y", "z"]
    vectors = np.eye(2, dtype=np.float32)
    large = tmp_path / "large.npz"
    save_vectors(large, ids, texts, vectors)  # defaults: the main run's model
    assert np.array_equal(load_vectors(large, ids, texts), vectors)
    with np.load(large) as data:
        assert str(data["model"]) == config.EMBEDDING_MODEL
    small = tmp_path / "small.npz"
    save_vectors(small, ids, texts, vectors, model=config.EMBED_SMALL_MODEL)
    with pytest.raises(ValueError, match=config.EMBED_SMALL_MODEL):
        load_vectors(small, ids, texts)  # never read as large-model vectors
    assert np.array_equal(load_vectors(small, ids, texts, model=config.EMBED_SMALL_MODEL), vectors)
    with pytest.raises(ValueError, match=config.EMBEDDING_MODEL):
        load_vectors(large, ids, texts, model=config.EMBED_SMALL_MODEL)


def test_embed_texts_sends_the_given_model_and_checks_its_dimensions():
    from embedding_client import embed_texts

    client = FakeAPI()
    result = embed_texts(
        ["a b", "c"], client, model=config.EMBED_SMALL_MODEL,
        dimensions=config.EMBED_SMALL_DIMENSIONS,
    )  # fmt: skip
    assert client.embedded[0]["model"] == config.EMBED_SMALL_MODEL
    assert "dimensions" not in client.embedded[0]  # the model default, as in the main run
    assert result.vectors.shape == (2, config.EMBED_SMALL_DIMENSIONS)
    with pytest.raises(ValueError, match="dimensions"):  # default: the large model's 3072
        embed_texts(["a"], FakeAPI())
    import inspect

    params = inspect.signature(embed_texts).parameters
    assert params["model"].default == config.EMBEDDING_MODEL
    assert params["dimensions"].default == config.EMBEDDING_DIMENSIONS


def test_check_vintage_names_the_given_model(tmp_path):
    import numpy as np

    from canary import check_vintage
    from embed import save_vectors
    from embedding_client import EmbeddingResult

    path = tmp_path / "v.npz"
    save_vectors(path, ["a"], ["t"], np.array([[1.0, 0.0]]), model=config.EMBED_SMALL_MODEL)

    def rotated(texts):
        return EmbeddingResult(np.array([[0.0, 1.0]] * len(texts), dtype=np.float32), 1)

    with pytest.raises(RuntimeError, match=config.EMBED_SMALL_MODEL):
        check_vintage(rotated, [path], model=config.EMBED_SMALL_MODEL)


def _vectors(path: Path, ids: list[str], model: str | None) -> None:
    import numpy as np

    arrays = {"ids": np.array(ids), "vectors": np.eye(len(ids), 2, dtype=np.float32)}
    if model is not None:
        arrays["model"] = np.array(model)
    np.savez(path, **arrays)


def test_rankings_refuse_vectors_of_different_models(tmp_path):
    import explore_retrieval

    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        "".join(json.dumps({"chunk_id": c, "text": c}) + "\n" for c in ("x", "y")),
        encoding="utf-8",
    )
    query, vectors = tmp_path / "query.npz", tmp_path / "c1.npz"
    _vectors(query, ["Q1"], config.EMBED_SMALL_MODEL)
    _vectors(vectors, ["x", "y"], config.EMBEDDING_MODEL)
    with pytest.raises(ValueError, match="different embedding models"):
        explore_retrieval.rankings({"C1": chunks}, {"C1": vectors}, query, ["Q1"], 1)
    unchecked = explore_retrieval.rankings(
        {"C1": chunks}, {"C1": vectors}, query, ["Q1"], 1, model_check=False
    )
    assert len(unchecked[("Q1", "C1")]) == 1
    _vectors(vectors, ["x", "y"], config.EMBED_SMALL_MODEL)
    assert explore_retrieval.rankings({"C1": chunks}, {"C1": vectors}, query, ["Q1"], 1)
    _vectors(vectors, ["x", "y"], None)  # a file that names no model is no proof either
    with pytest.raises(ValueError, match="different embedding models"):
        explore_retrieval.rankings({"C1": chunks}, {"C1": vectors}, query, ["Q1"], 1)


def _embed(robust_dir, root, client=None):
    client = client or FakeAPI()
    return explore_runs.embed_run(client, root, robust_dir), client


def _e_files() -> list[str]:
    names = [p.name for p in config.EMBEDDING_FILES.values()]
    names += [p.name for p in config.CONTROL_EMBEDDING_FILES.values()]
    return [*names, config.QUERY_EMBEDDINGS_FILE.name]


def test_embed_run_writes_small_vectors_and_its_record(main_root, tmp_path):  # noqa: F811
    import numpy as np

    _, robust_dir = _pre(main_root, tmp_path)
    record, client = _embed(robust_dir, main_root)
    out = robust_dir / E
    assert {r["model"] for r in client.embedded} == {config.EMBED_SMALL_MODEL}
    for name in _e_files():
        with np.load(out / name) as data:
            assert str(data["model"]) == config.EMBED_SMALL_MODEL
            assert data["vectors"].shape[1] == config.EMBED_SMALL_DIMENSIONS
    with np.load(out / config.QUERY_EMBEDDINGS_FILE.name) as data:
        assert data["ids"].tolist() == QIDS
    rec = latest_run(out / PILOT_RUNS_FILE_NAME, explore_runs.EMBED_STEP, EXPERIMENT)
    assert rec == record
    assert rec["model"] == config.EMBED_SMALL_MODEL and rec["label"] == "explorativ"
    assert rec["dimensions"] == config.EMBED_SMALL_DIMENSIONS
    tokens = sum(len(t.split()) for r in client.embedded for t in r["input"])
    assert rec["input_tokens"] == tokens
    assert rec["cost_usd"] == pytest.approx(tokens * config.EMBED_SMALL_PRICE_PER_MTOK / 1e6)
    assert set(_e_files()) <= set(rec["outputs_sha256"])
    assert config.EMBED_SMALL_JOURNAL_FILE_NAME in rec["outputs_sha256"]
    assert explore_runs.finished(robust_dir, E)
    assert [(e["run"], e["step"]) for e in _ledger(robust_dir)] == [(E, explore_runs.EMBED_STEP)]
    assert explore_runs.spent_usd(robust_dir) == pytest.approx(rec["cost_usd"])
    with pytest.raises(FileExistsError):  # a finished E is never embedded again
        _embed(robust_dir, main_root)


def test_embed_run_vectors_rank_with_the_main_relevance_rule(main_root, tmp_path):  # noqa: F811
    import explore_retrieval

    _, robust_dir = _pre(main_root, tmp_path)
    _embed(robust_dir, main_root)
    out = robust_dir / E
    chunk_files = {k: at(main_root, p) for k, p in config.CHUNK_FILES.items()}
    vectors = {k: out / p.name for k, p in config.EMBEDDING_FILES.items()}
    ranked = explore_retrieval.rankings(
        chunk_files, vectors, out / config.QUERY_EMBEDDINGS_FILE.name, QIDS, config.TOP_K
    )
    assert all(len(ranked[(q, k)]) == config.TOP_K for q in QIDS for k in KEYS)
    with pytest.raises(ValueError, match="different embedding models"):  # large chunk vectors
        explore_retrieval.rankings(
            chunk_files,
            {k: at(main_root, p) for k, p in config.EMBEDDING_FILES.items()},
            out / config.QUERY_EMBEDDINGS_FILE.name,
            QIDS,
            config.TOP_K,
        )


def test_embed_run_resumes_without_embedding_a_file_twice(main_root, tmp_path):  # noqa: F811
    _, robust_dir = _pre(main_root, tmp_path)
    first = FakeAPI(fail_at=3)  # one request per file in the miniature: the third file fails
    with pytest.raises(ConnectionError):
        _embed(robust_dir, main_root, first)
    assert len(first.embedded) == 2
    assert (
        latest_run(robust_dir / E / PILOT_RUNS_FILE_NAME, explore_runs.EMBED_STEP, EXPERIMENT)
        is None
    )
    assert explore_runs.spent_usd(robust_dir) > 0  # the journal keeps what was paid
    record, second = _embed(robust_dir, main_root)
    texts = [tuple(r["input"]) for r in first.embedded]
    assert not [r for r in second.embedded if tuple(r["input"]) in texts]  # nothing twice
    # first the canary (probes of the two stored files, ADR 0024), then the three missing files
    stored = {t for r in first.embedded for t in r["input"]}
    assert set(second.embedded[0]["input"]) <= stored
    assert len(second.embedded) == 1 + len(_e_files()) - 2
    tokens = sum(len(t.split()) for r in first.embedded + second.embedded for t in r["input"])
    assert record["input_tokens"] == tokens  # both sessions, the canary included
    assert record["sessions"] == 2 and record["aborts"] == 1


def test_embed_run_refuses_a_changed_model_on_resume(main_root, tmp_path):  # noqa: F811
    _, robust_dir = _pre(main_root, tmp_path)
    with pytest.raises(ConnectionError):
        _embed(robust_dir, main_root, FakeAPI(fail_at=2))
    changed = FakeAPI({**CREATED, config.EMBED_SMALL_MODEL: CREATED[config.EMBED_SMALL_MODEL] + 1})
    with pytest.raises(RuntimeError, match="preflight"):  # the preflight saw another snapshot
        _embed(robust_dir, main_root, changed)
    assert changed.embedded == []


def test_embed_run_refuses_over_budget_before_any_call(main_root, tmp_path, monkeypatch):  # noqa: F811
    _, robust_dir = _pre(main_root, tmp_path)
    monkeypatch.setattr(explore_runs, "ROBUST_BUDGET_USD", 1e-12)
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="Budget"):
        _embed(robust_dir, main_root, client)
    assert client.embedded == []


def test_embed_run_stops_when_its_journal_eats_the_budget(main_root, tmp_path, monkeypatch):  # noqa: F811
    _, robust_dir = _pre(main_root, tmp_path)
    estimate = explore_runs.embed_estimate(main_root, robust_dir)
    monkeypatch.setattr(
        explore_runs, "ROBUST_BUDGET_USD", estimate * config.STRESS_COST_MARGIN * 1.5
    )
    client = FakeAPI(usage=(10**12, 0))
    with pytest.raises(RuntimeError, match="Budget"):
        _embed(robust_dir, main_root, client)
    assert len(client.embedded) == 1


def test_embed_run_needs_a_clean_tree_first(main_root, tmp_path, monkeypatch):  # noqa: F811
    _, robust_dir = _pre(main_root, tmp_path)

    def dirty():
        raise RuntimeError("uncommitted changes")

    monkeypatch.setattr(run_log, "require_clean_tree", dirty)
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="uncommitted"):
        _embed(robust_dir, main_root, client)
    assert client.embedded == [] and client.lookups == []


# ---------------------------------------------------------------- review fixes (I1, M1, M2)


def _items_of(journal: Path, key: str) -> dict[str, int]:
    from collections import Counter

    return Counter(e[key] for e in _journal_items(journal))


@pytest.mark.parametrize("kind", ["length", "empty", "json"])
def test_unusable_first_judge_answer_stops_after_one_call(kind, main_root, robust):  # noqa: F811
    client = FakeAPI(bad={1: kind})
    with pytest.raises(RuntimeError) as err:
        _rate("judge2-main", robust, main_root, client)
    assert len(client.requests) == 1  # the canary: nothing else was asked
    message = str(err.value)
    assert JUDGE2_MODEL in message and "finish_reason" in message
    assert _records(robust / "judge2-main", "llm_rater", EXPERIMENT) == []


def test_rating_reasks_an_unusable_journaled_answer(main_root, robust):  # noqa: F811
    with pytest.raises(RuntimeError):
        _rate("judge2-main", robust, main_root, FakeAPI(bad={1: "length"}))
    _, second = _rate("judge2-main", robust, main_root)
    n = len(QIDS) * len(KEYS)
    assert len(second.judged) == n + len(QIDS)  # the bad one asked again, once; K0 too
    journal = (
        robust / "judge2-main" / config.LLM_RATER_DIR_NAME / config.LLM_RATER_JOURNAL_FILE_NAME
    )
    counts = _items_of(journal, "code")
    assert sorted(counts.values()) == [1] * (n - 1) + [2]  # one paid twice, nothing else
    rec = latest_run(robust / "judge2-main" / PILOT_RUNS_FILE_NAME, "llm_rater", EXPERIMENT)
    assert rec["reasked"] == 1 and rec["answers"] == n
    items = _journal_items(journal)
    assert rec["prompt_tokens"] == sum(e["prompt_tokens"] for e in items)  # both paid


def test_unusable_first_generated_answer_stops_after_one_call(main_root, robust):  # noqa: F811
    client = FakeAPI(bad={1: "length"})
    with pytest.raises(RuntimeError) as err:
        _gen("repeat-gen", robust, main_root, client)
    assert len(client.requests) == 1
    assert LLM_MODEL in str(err.value) and "length" in str(err.value)
    _, second = _gen("repeat-gen", robust, main_root)
    assert len(second.requests) == len(QIDS) * len(KEYS)  # the bad one again, the rest once
    journal = robust / "repeat-gen" / GENERATION_JOURNAL_FILE.name
    keys = [(e["question_id"], e["strategy"]) for e in _journal_items(journal)]
    assert len(keys) == len(QIDS) * len(KEYS) + 1 and len(set(keys)) == len(QIDS) * len(KEYS)
    rec = latest_run(robust / "repeat-gen" / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
    assert rec["reasked"] == 1


def test_main_paths_keep_refusing_a_journaled_unusable_answer():
    import inspect

    import llm_rater

    assert inspect.signature(llm_rater.run).parameters["reask_unusable"].default is False
    assert inspect.signature(generate.generate).parameters["reask_unusable"].default is False


def test_ledger_heals_a_stop_between_record_and_spending(main_root, robust, monkeypatch):  # noqa: F811
    real = explore_runs.record_spending

    def killed(*args, **kwargs):
        raise KeyboardInterrupt("killed after the run record")

    monkeypatch.setattr(explore_runs, "record_spending", killed)
    with pytest.raises(KeyboardInterrupt):
        _gen("c3tok-luna", robust, main_root)
    monkeypatch.setattr(explore_runs, "record_spending", real)
    assert not (robust / config.ROBUST_LEDGER_FILE_NAME).exists()
    with pytest.raises(FileExistsError):  # generated already; the ledger is healed first
        _gen("c3tok-luna", robust, main_root)
    rec = latest_run(robust / "c3tok-luna" / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
    assert [(e["run"], e["step"], e["cost_usd"]) for e in _ledger(robust)] == [
        ("c3tok-luna", "generate", rec["cost_usd"])
    ]
    explore_runs.reconcile_ledger(robust, "c3tok-luna")  # never twice
    assert len(_ledger(robust)) == 1
    assert explore_runs.spent_usd(robust) == pytest.approx(rec["cost_usd"])


def test_embed_run_checks_the_preflight_creation_time(main_root, tmp_path):  # noqa: F811
    _, robust_dir = _pre(main_root, tmp_path)
    pre = explore_runs.stored_preflight(robust_dir)
    assert pre["created"][config.EMBED_SMALL_MODEL]["now"] is not None
    changed = FakeAPI({**CREATED, config.EMBED_SMALL_MODEL: EMBED_SMALL_CREATED + 1})
    with pytest.raises(RuntimeError, match="preflight"):
        _embed(robust_dir, main_root, changed)
    assert changed.embedded == []
    assert not (robust_dir / E / config.EMBED_SMALL_JOURNAL_FILE_NAME).exists()


def test_rating_reasks_an_unusable_answer_only_once(main_root, robust):  # noqa: F811
    """Codex P1: if the one re-ask is unusable too, a further start refuses without paying."""
    with pytest.raises(RuntimeError):
        _rate("judge2-main", robust, main_root, FakeAPI(bad={1: "length"}))
    with pytest.raises(RuntimeError):  # the re-ask is unusable as well
        _rate("judge2-main", robust, main_root, FakeAPI(bad={1: "length"}))
    third = FakeAPI()
    with pytest.raises(RuntimeError, match="once"):
        _rate("judge2-main", robust, main_root, third)
    assert third.judged == [] and third.requests == []


def test_generation_reasks_an_unusable_answer_only_once(main_root, robust):  # noqa: F811
    with pytest.raises(RuntimeError):
        _gen("repeat-gen", robust, main_root, FakeAPI(bad={1: "length"}))
    with pytest.raises(RuntimeError):
        _gen("repeat-gen", robust, main_root, FakeAPI(bad={1: "length"}))
    third = FakeAPI()
    with pytest.raises(RuntimeError, match="once"):
        _gen("repeat-gen", robust, main_root, third)
    assert third.requests == []


def test_generation_estimate_counts_a_pending_reask(main_root, robust):  # noqa: F811
    """Codex P1: an unusable journaled answer still needs its one re-ask, so the estimate (and
    the guard's reserve) counts it instead of treating the job as done."""
    n = len(QIDS) * len(KEYS)
    with pytest.raises(RuntimeError):
        _gen("repeat-gen", robust, main_root, FakeAPI(bad={n: "length"}))  # last one unusable
    assert explore_runs.generation_estimate("repeat-gen", robust, main_root) > 0


def test_rater_estimate_counts_a_pending_reask(main_root, robust):  # noqa: F811
    n = len(QIDS) * len(KEYS)
    with pytest.raises(RuntimeError):
        _rate("judge2-main", robust, main_root, FakeAPI(bad={n: "length"}))
    assert explore_runs.rater_estimate("judge2-main", robust, main_root, False) > 0


def test_local_scoring_needs_no_model_lookup(main_root, robust, monkeypatch):  # noqa: F811
    """Codex P1: when every judge record exists and only the local scores are missing (a stop
    right before scores_control.csv), a retired or changed judge does not block writing them;
    no paid call remains, so no live model lookup is made."""
    import hybrid

    real = hybrid.llm_control_scores

    def stopped(*args, **kwargs):
        raise KeyboardInterrupt("stopped before the K0 scores")

    monkeypatch.setattr(hybrid, "llm_control_scores", stopped)
    with pytest.raises(KeyboardInterrupt):
        _rate("judge2-main", robust, main_root)
    monkeypatch.setattr(hybrid, "llm_control_scores", real)
    set_dir = robust / "judge2-main"
    assert not (set_dir / config.SCORES_CONTROL_FILE.name).exists()
    gone = FakeAPI(created={})  # every lookup: not found
    _rate("judge2-main", robust, main_root, gone)
    assert gone.lookups == [] and gone.requests == [] and gone.judged == []
    assert (set_dir / config.SCORES_CONTROL_FILE.name).exists()


def test_k0_phase_refuses_another_judge_snapshot(main_root, robust, monkeypatch):  # noqa: F811
    """Codex P1: C1-C3 and K0 of judge2-main must come from one judge snapshot; a remaining
    phase refuses (before any call) when an existing rating record names another one."""
    import llm_rater

    real = llm_rater.run

    def no_k0(*args, **kwargs):
        if kwargs.get("control"):
            raise KeyboardInterrupt("stopped before K0")
        return real(*args, **kwargs)

    monkeypatch.setattr(llm_rater, "run", no_k0)
    with pytest.raises(KeyboardInterrupt):
        _rate("judge2-main", robust, main_root)
    monkeypatch.setattr(llm_rater, "run", real)
    runs = robust / "judge2-main" / PILOT_RUNS_FILE_NAME
    lines = runs.read_text(encoding="utf-8").splitlines()
    patched = []
    for line in lines:
        rec = json.loads(line)
        if rec.get("step") == llm_rater.STEP:  # as if C1-C3 were rated by an older snapshot
            rec["model_created"] = "2025-01-01T00:00:00+00:00"
        patched.append(json.dumps(rec))
    runs.write_text("\n".join(patched) + "\n", encoding="utf-8")
    client = FakeAPI()
    with pytest.raises(RuntimeError, match="snapshot"):
        _rate("judge2-main", robust, main_root, client)
    assert client.judged == [] and client.requests == []


def test_k0_refuses_a_snapshot_change_in_one_run(main_root, robust, monkeypatch):  # noqa: F811
    """The judge's snapshot changes between the C1-C3 and the K0 phase of one invocation: the
    K0 phase refuses before its first call."""
    import llm_rater

    real = llm_rater.run
    client = FakeAPI()

    def then_change(*args, **kwargs):
        out = real(*args, **kwargs)
        if not kwargs.get("control"):
            client.created[JUDGE2_MODEL] += 1  # a new snapshot appears after C1-C3
        return out

    monkeypatch.setattr(llm_rater, "run", then_change)
    with pytest.raises(RuntimeError, match="snapshot"):
        _rate("judge2-main", robust, main_root, client)
    assert len(client.judged) == len(QIDS) * len(KEYS)  # C1-C3 only, no K0 call
