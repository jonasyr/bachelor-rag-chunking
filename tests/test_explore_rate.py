"""LLM scoring of a stress-test condition (ADR 0052): the set's answers rated by the judge with
the key points frozen on the main catalogue, LLM-only scores derived like hybrid.py derives
llm_rater/scores.csv, K0 only in mini-k5, and a cost gate from the set's own answers before
any judge spend. Never reaches the API: the client is a fake."""

import json
import math
from types import SimpleNamespace

import pytest
from test_explore_generate import CREATED, FakeOpenAI, gen, rows, sets  # noqa: F401 (fixture)
from test_explore_sets import at, main_root  # noqa: F401 (fixture)

import config
import explore
import explore_sets
import llm_rater
import scoring_rules as rules
from atomic_csv import read_csv
from config import (
    GENERATED_ANSWERS_CONTROL_FILE,
    GENERATED_ANSWERS_FILE,
    GENERATION_RUNS_FILE,
    KEY_POINTS_FILE,
    LLM_MODEL,
    LLM_RATER_DIR_NAME,
    LLM_RATER_MODEL,
    PILOT_RUNS_FILE_NAME,
    RAGAS_JUDGE_PRICE_INPUT_PER_MTOK,
    RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK,
    SCORES_CONTROL_FILE,
    SCORES_FILE,
    SCORING_ITEMS_CONTROL_FILE,
    SCORING_ITEMS_FILE,
    SCORING_KEY_FILE,
    STRATEGY_IDS,
    STRESS_COST_MARGIN,
    STRESS_MAIN_K5_CONDITION,
    STRESS_PREFLIGHT_FILE,
)
from control_k0 import CODE_SUFFIX, CONTROL_SCORES_HEADER
from evaluate_answers import KEY_HEADER, SCORES_HEADER
from run_log import append_record, latest_run, sha256_of

EXPERIMENT = ",".join(STRATEGY_IDS)
QUESTIONS = 2  # main_root has Q001, Q002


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


class FakeJudge(FakeOpenAI):
    """The generation fake of test_explore_generate, plus judge answers for requests with a
    response format (the LLM rater); every request is kept."""

    def __init__(self, completion=None, **kwargs):
        super().__init__(**kwargs)
        self.judged: list[dict] = []
        self.completion = completion  # completion tokens of each generated answer

    def create(self, **request):
        if "response_format" not in request:
            reply = super().create(**request)
            if self.completion is not None:
                reply.usage = SimpleNamespace(prompt_tokens=1000, completion_tokens=self.completion)
            return reply
        self.requests.append(request)
        self.judged.append(request)
        call = len(self.judged)
        schema = request["response_format"]["json_schema"]["schema"]
        n = schema["properties"]["points"]["minItems"]
        content = json.dumps(verdict(n, call, "grounded" not in schema["properties"]))
        return SimpleNamespace(
            model=f"{request['model']}-reported",
            system_fingerprint="fp_judge",
            choices=[
                SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")
            ],
            usage=SimpleNamespace(prompt_tokens=700, completion_tokens=80),
            model_dump=lambda mode: {"id": f"judge-{call}", "content": content},
        )


@pytest.fixture(autouse=True)
def budget(monkeypatch):
    """A budget the miniature never reaches, unless a test sets another."""
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", 1000.0)


def generated(name, sets, root, **kwargs):  # noqa: F811 (fixture)
    client = FakeJudge(**kwargs)
    explore.generate_condition(name, client=client, sets_dir=sets, root=root)
    return client


def rate(name, sets, root, client=None):  # noqa: F811 (fixture)
    client = client or FakeJudge()
    return explore.rate_condition(name, client=client, sets_dir=sets, root=root), client


def test_rate_condition_writes_llm_only_scores(sets, main_root):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    _, client = rate("luna-k1", sets, main_root)
    set_dir = sets / "luna-k1"
    assert len(client.judged) == QUESTIONS * len(STRATEGY_IDS)
    scores = read_csv(set_dir / SCORES_FILE.name, SCORES_HEADER)
    assert len(scores) == QUESTIONS * len(STRATEGY_IDS)
    # expected: every code's judge verdict through scoring_rules.derive, unblinded by the key
    key = {r["code"]: r for r in read_csv(set_dir / SCORING_KEY_FILE.name, KEY_HEADER)}
    lines = (set_dir / SCORING_ITEMS_FILE.name).read_text(encoding="utf-8").splitlines()
    codes = [json.loads(line)["code"] for line in lines]
    expected = {}
    for call, code in enumerate(codes, start=1):
        values = rules.derive({k: v for k, v in verdict(1, call, False).items() if k != "reason"})
        expected[key[code]["question_id"], key[code]["strategy"]] = values
    for row in scores:
        values = expected[row["question_id"], row["strategy"]]
        assert {c: int(row[c]) for c in values} == values
        assert float(row["total_score"]) == pytest.approx(sum(values.values()) / len(values))
    assert [(r["question_id"], r["strategy"]) for r in scores] == sorted(
        expected, key=lambda qs: (qs[0], list(STRATEGY_IDS).index(qs[1]))
    )
    record = latest_run(set_dir / PILOT_RUNS_FILE_NAME, explore.SCORES_STEP, EXPERIMENT)
    assert record["label"] == "explorativ" and record["rater"] == "llm"
    assert latest_run(set_dir / PILOT_RUNS_FILE_NAME, llm_rater.STEP, EXPERIMENT)["answers"] == 6


def test_rate_uses_frozen_key_points_of_set(sets, main_root):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    _, client = rate("luna-k1", sets, main_root)
    user = client.judged[0]["messages"][1]["content"]
    assert "core" in user  # the frozen key point of the main catalogue
    # the freeze is the main one: the set's runs carry it, the main item file is unchanged
    carried = latest_run(sets / "luna-k1" / PILOT_RUNS_FILE_NAME, "key_points", EXPERIMENT)
    main = latest_run(at(main_root, GENERATION_RUNS_FILE), "key_points", EXPERIMENT)
    assert carried == main | {"copied_from": "main"}  # marked, require_frozen_key_points passes


def test_rate_refuses_changed_key_points_of_set(sets, main_root):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    kp = sets / "luna-k1" / KEY_POINTS_FILE.name
    kp.write_text(kp.read_text(encoding="utf-8").replace("core", "other"), encoding="utf-8")
    client = FakeJudge()
    with pytest.raises(RuntimeError, match="frozen"):
        rate("luna-k1", sets, main_root, client)
    assert client.judged == []


def test_rate_refuses_items_other_than_the_main_freeze(sets, main_root):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    at(main_root, SCORING_ITEMS_FILE).write_text('{"code": "Q002-A"}\n', encoding="utf-8")
    client = FakeJudge()
    with pytest.raises(RuntimeError, match="not frozen"):
        rate("luna-k1", sets, main_root, client)
    assert client.judged == []


def test_rate_k0_only_in_mini_k5(sets, main_root):  # noqa: F811 (fixture)
    generated("mini-k5", sets, main_root)
    _, client = rate("mini-k5", sets, main_root)
    set_dir = sets / "mini-k5"
    assert len(client.judged) == QUESTIONS * len(STRATEGY_IDS) + QUESTIONS
    control = read_csv(set_dir / SCORES_CONTROL_FILE.name, CONTROL_SCORES_HEADER)
    assert [r["strategy"] for r in control] == [CODE_SUFFIX] * QUESTIONS
    runs = set_dir / PILOT_RUNS_FILE_NAME
    assert latest_run(runs, llm_rater.CONTROL_STEP, CODE_SUFFIX)["answers"] == QUESTIONS
    assert latest_run(runs, "summarise_control", CODE_SUFFIX) is not None

    generated("mini-k1", sets, main_root)
    _, client = rate("mini-k1", sets, main_root)
    assert len(client.judged) == QUESTIONS * len(STRATEGY_IDS)
    assert not (sets / "mini-k1" / SCORING_ITEMS_CONTROL_FILE.name).exists()
    assert not (sets / "mini-k1" / SCORES_CONTROL_FILE.name).exists()


def test_rate_refuses_second_run(sets, main_root):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    rate("luna-k1", sets, main_root)
    client = FakeJudge()
    with pytest.raises(FileExistsError):
        rate("luna-k1", sets, main_root, client)
    assert client.judged == []


def test_restart_pays_for_no_answer_twice(sets, main_root):  # noqa: F811 (fixture)
    generated("mini-k5", sets, main_root)
    judged = QUESTIONS * len(STRATEGY_IDS)

    class StopsAtK0(FakeJudge):
        def create(self, **request):
            if "response_format" in request and len(self.judged) == judged:
                raise ConnectionError("network down")  # the first K0 request
            return super().create(**request)

    with pytest.raises(ConnectionError):
        rate("mini-k5", sets, main_root, StopsAtK0())
    set_dir = sets / "mini-k5"
    assert (set_dir / SCORES_FILE.name).exists()
    assert not (set_dir / SCORES_CONTROL_FILE.name).exists()
    _, client = rate("mini-k5", sets, main_root)
    assert len(client.judged) == QUESTIONS  # only K0, C1-C3 came from their record
    assert len(read_csv(set_dir / SCORES_CONTROL_FILE.name, CONTROL_SCORES_HEADER)) == QUESTIONS


def test_rate_needs_the_generated_answers(sets, main_root):  # noqa: F811 (fixture)
    client = FakeJudge()
    with pytest.raises(RuntimeError, match="generate"):
        rate("luna-k1", sets, main_root, client)
    assert client.requests == []


def test_rate_refuses_unknown_or_unprepared(sets, main_root):  # noqa: F811 (fixture)
    with pytest.raises(ValueError, match="unknown"):
        rate("nope", sets, main_root)
    with pytest.raises(RuntimeError, match="preflight"):
        rate("luna-k5", sets, main_root)  # luna unchanged: not a condition


def test_rate_refuses_a_judge_snapshot_other_than_the_preflight(sets, main_root):  # noqa: F811
    generated("luna-k1", sets, main_root)
    client = FakeJudge()
    client.created[LLM_RATER_MODEL] += 1
    with pytest.raises(RuntimeError, match="preflight"):
        rate("luna-k1", sets, main_root, client)
    assert client.judged == []


# --- cost gate ---------------------------------------------------------------------------


def _judge_usd(prompt, completion):
    return (
        prompt * RAGAS_JUDGE_PRICE_INPUT_PER_MTOK + completion * RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK
    ) / 1_000_000


def test_rater_estimate_uses_the_set_answer_lengths(sets, main_root):  # noqa: F811 (fixture)
    # main_root: rater 18000/600 tokens for 6 answers of 90 completion tokens; K0 1400/200 for
    # 2 answers of 50 tokens. The set's answers: 270 tokens each (3x the main length).
    generated("mini-k5", sets, main_root, completion=270)
    got = explore_sets.rater_estimate("mini-k5", sets, main_root)
    c1_c3 = _judge_usd(6 * (3000 + 270 - 90), 6 * 100 * 3)
    k0 = _judge_usd(2 * (700 + 270 - 50), 2 * 100 * (270 / 50))
    assert got == pytest.approx(c1_c3 + k0)
    generated("luna-k1", sets, main_root, completion=45)  # shorter: no completion discount
    got = explore_sets.rater_estimate("luna-k1", sets, main_root)
    assert got == pytest.approx(_judge_usd(6 * (3000 + 45 - 90), 6 * 100))


def test_ragas_estimate_scales_answer_metrics_only(sets, main_root):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root, completion=180)  # 2x the main length
    per = explore_sets._ragas_per_answer(main_root)
    got = explore_sets.ragas_estimate("luna-k1", sets, main_root)
    want = 6 * (
        2 * per["faithfulness"]
        + 2 * per["response_relevancy"]
        + per["context_precision"] * 1 / config.TOP_K
        + per["context_recall"]
    )
    assert got == pytest.approx(want)


def test_spent_sums_the_cost_of_every_set_record(sets, main_root):  # noqa: F811 (fixture)
    assert explore_sets.spent_usd(sets) == 0
    generated("luna-k1", sets, main_root)
    generated("mini-k1", sets, main_root)
    cost = [
        latest_run(sets / n / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)["cost_usd"]
        for n in ("luna-k1", "mini-k1")
    ]
    runs = sets / "luna-k1" / PILOT_RUNS_FILE_NAME
    append_record({"step": "ragas", "strategy": EXPERIMENT, "cost_usd": 1.5}, runs)
    assert explore_sets.spent_usd(sets) == pytest.approx(sum(cost) + 1.5)


def test_rate_refuses_above_the_budget(sets, main_root, monkeypatch):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    spent = explore_sets.spent_usd(sets)
    estimate = explore_sets.rater_estimate("luna-k1", sets, main_root)
    monkeypatch.setattr(
        explore_sets, "STRESS_BUDGET_USD", spent + estimate * STRESS_COST_MARGIN * 0.99
    )
    client = FakeJudge()
    with pytest.raises(RuntimeError, match="Budget") as error:
        rate("luna-k1", sets, main_root, client)
    assert f"{estimate * STRESS_COST_MARGIN:.2f} USD" in str(error.value)
    assert client.judged == []
    assert not (sets / "luna-k1" / LLM_RATER_DIR_NAME).exists()
    monkeypatch.setattr(
        explore_sets, "STRESS_BUDGET_USD", spent + estimate * STRESS_COST_MARGIN * 1.01
    )
    rate("luna-k1", sets, main_root)  # just within the budget: runs


def test_budget_comes_from_config():
    assert isinstance(config.STRESS_BUDGET_USD, float)
    assert math.isfinite(config.STRESS_BUDGET_USD) and config.STRESS_BUDGET_USD > 0


def test_summary_does_not_call_the_judge_part_an_upper_bound(main_root):  # noqa: F811
    result = explore_sets.preflight(FakeOpenAI(), root=main_root, out=lambda _: None)
    text = explore_sets.summary(result)
    assert "Antwortlängen des Hauptlaufs" in text
    assert "STRESS_BUDGET_USD" in text


# --- defaults of the main pipeline --------------------------------------------------------


def test_llm_rater_paths_have_no_freeze_items_file(tmp_path):
    assert "freeze_items_file" not in llm_rater.paths(None)
    assert "freeze_items_file" not in llm_rater.paths(tmp_path)
    own = llm_rater._own_set(llm_rater.paths(tmp_path))
    assert own.freeze_items_file is None


# --- CLI -----------------------------------------------------------------------------------


def test_cli_rate(sets, main_root, monkeypatch, capsys):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    client = FakeJudge()
    monkeypatch.setattr(explore, "require_clean_tree", lambda: None)
    monkeypatch.setattr(explore_sets.llm_client, "_openai_client", lambda: client)
    explore.main(
        ["--mode", "rate", "--condition", "luna-k1", "--sets", str(sets), "--root", str(main_root)]
    )
    assert (sets / "luna-k1" / SCORES_FILE.name).exists()
    assert "luna-k1" in capsys.readouterr().out


def test_cli_rate_needs_a_clean_tree(sets, main_root, monkeypatch):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    client = FakeJudge()
    monkeypatch.setattr(explore_sets.llm_client, "_openai_client", lambda: client)

    def dirty():
        raise RuntimeError("uncommitted changes")

    monkeypatch.setattr(explore, "require_clean_tree", dirty)
    with pytest.raises(RuntimeError, match="uncommitted"):
        explore.main(
            ["--mode", "rate", "--condition", "luna-k1", "--sets", str(sets), "--root",
             str(main_root)]
        )  # fmt: skip
    assert client.requests == [] and client.log == []


def test_cli_rate_needs_a_condition(sets, main_root):  # noqa: F811 (fixture)
    with pytest.raises(SystemExit):
        explore.main(["--mode", "rate", "--sets", str(sets), "--root", str(main_root)])


# --- judge changed since the main run: the k = 5 cell is re-rated (main-k5) ------------------

MAIN_K5 = STRESS_MAIN_K5_CONDITION
JUDGE_CHANGED = {LLM_RATER_MODEL: CREATED[LLM_RATER_MODEL] + 1}


def changed_client(**kwargs):
    client = FakeJudge(**kwargs)
    client.created.update(JUDGE_CHANGED)
    return client


@pytest.fixture
def judge_sets(main_root, tmp_path):  # noqa: F811 (fixture)
    """The conditions prepared and a preflight that saw a judge changed since the main run."""
    out = tmp_path / "judge-sets"
    for name in explore_sets.CONDITIONS:
        explore_sets.prepare(name, main_root, out)
    explore_sets.preflight(
        changed_client(),
        root=main_root,
        out=lambda _: None,
        out_file=out / STRESS_PREFLIGHT_FILE.name,
    )
    return out


def preflight_of(sets_dir):
    return json.loads((sets_dir / STRESS_PREFLIGHT_FILE.name).read_text(encoding="utf-8"))


def test_changed_judge_adds_the_main_k5_condition(judge_sets):
    pre = preflight_of(judge_sets)
    assert pre["rerate_main_k5"] is True and MAIN_K5 in pre["conditions"]
    assert MAIN_K5 not in explore_sets.CONDITIONS
    by = {r["condition"]: r for r in pre["estimate"]["rows"]}
    assert by[MAIN_K5]["generation_usd"] == 0 and by[MAIN_K5]["rater_usd"] > 0
    assert len(pre["estimate"]["rows"]) == len(pre["conditions"])  # no second re-rate row


def test_main_k5_holds_the_main_answers(judge_sets, main_root):  # noqa: F811 (fixture)
    set_dir = explore_sets.prepare(MAIN_K5, main_root, judge_sets)
    main_answers = at(main_root, GENERATED_ANSWERS_FILE)
    copy = set_dir / GENERATED_ANSWERS_FILE.name
    assert copy.read_bytes() == main_answers.read_bytes()
    k0 = set_dir / GENERATED_ANSWERS_CONTROL_FILE.name  # K0 too: luna's K0 under the same judge
    assert k0.read_bytes() == at(main_root, GENERATED_ANSWERS_CONTROL_FILE).read_bytes()
    runs = set_dir / PILOT_RUNS_FILE_NAME
    assert latest_run(runs, "generate", EXPERIMENT) is None  # the answers were not generated
    record = latest_run(runs, explore_sets.MAIN_ANSWERS_STEP, EXPERIMENT)
    assert record["outputs_sha256"][copy.name] == sha256_of(copy)
    assert record["source_sha256"][copy.name] == sha256_of(main_answers)
    assert record["condition"] == MAIN_K5
    with pytest.raises(ValueError, match="copied"):
        explore.generate_condition(
            MAIN_K5, client=changed_client(), sets_dir=judge_sets, root=main_root
        )


def test_main_k5_only_when_the_preflight_flags_it(sets, main_root):  # noqa: F811 (fixture)
    with pytest.raises(RuntimeError, match="judge"):
        explore_sets.prepare(MAIN_K5, main_root, sets)
    assert not (sets / MAIN_K5).exists()


def test_rate_refuses_until_main_k5_is_prepared(judge_sets, main_root):  # noqa: F811 (fixture)
    explore.generate_condition(
        "luna-k1", client=changed_client(), sets_dir=judge_sets, root=main_root
    )
    client = changed_client()
    with pytest.raises(RuntimeError, match=MAIN_K5):
        explore.rate_condition("luna-k1", client=client, sets_dir=judge_sets, root=main_root)
    assert client.judged == []
    explore_sets.prepare(MAIN_K5, main_root, judge_sets)
    explore.rate_condition("luna-k1", client=changed_client(), sets_dir=judge_sets, root=main_root)
    client = changed_client()
    out = explore.rate_condition(MAIN_K5, client=client, sets_dir=judge_sets, root=main_root)
    assert out["answers"] == QUESTIONS * len(STRATEGY_IDS)
    assert out["control_answers"] == QUESTIONS  # the main K0 answers, re-rated by the same judge
    assert len(client.judged) == QUESTIONS * len(STRATEGY_IDS) + QUESTIONS


def test_k5_cell_scores_file(sets, judge_sets, main_root):  # noqa: F811 (fixture)
    same = explore_sets.k5_cell_scores_file(preflight_of(sets), sets, main_root)
    assert same == at(main_root, config.LLM_RATER_SCORES_FILE)
    changed = explore_sets.k5_cell_scores_file(preflight_of(judge_sets), judge_sets, main_root)
    assert changed == judge_sets / MAIN_K5 / SCORES_FILE.name


# --- spend of aborted runs, inconsistent records ---------------------------------------------


def test_spent_counts_an_aborted_run_once(sets, main_root):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    gen_cost = explore_sets.spent_usd(sets)

    class Stops(FakeJudge):
        def create(self, **request):
            if "response_format" in request and len(self.judged) == 2:
                raise ConnectionError("network down")
            return super().create(**request)

    with pytest.raises(ConnectionError):
        rate("luna-k1", sets, main_root, Stops())
    assert explore_sets.spent_usd(sets) == pytest.approx(gen_cost + _judge_usd(2 * 700, 2 * 80))
    rate("luna-k1", sets, main_root)  # the rerun's record covers the two journaled answers
    record = latest_run(sets / "luna-k1" / PILOT_RUNS_FILE_NAME, llm_rater.STEP, EXPERIMENT)
    assert record["cost_usd"] == pytest.approx(_judge_usd(6 * 700, 6 * 80))
    assert explore_sets.spent_usd(sets) == pytest.approx(gen_cost + record["cost_usd"])


def test_a_rater_record_of_another_scope_is_an_error(sets, main_root, monkeypatch):  # noqa: F811
    generated("luna-k1", sets, main_root)

    def stop(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as m:
        m.setattr(explore.hybrid, "llm_scores", stop)
        with pytest.raises(KeyboardInterrupt):
            rate("luna-k1", sets, main_root)
    runs = sets / "luna-k1" / PILOT_RUNS_FILE_NAME
    lines = runs.read_text(encoding="utf-8").splitlines()
    last = json.loads(lines[-1])
    assert last["step"] == llm_rater.STEP
    lines[-1] = json.dumps(last | {"scope": "sample"})
    runs.write_text("\n".join(lines) + "\n", encoding="utf-8")
    client = FakeJudge()
    with pytest.raises(RuntimeError, match="scope"):
        rate("luna-k1", sets, main_root, client)
    assert client.judged == []


def test_prepare_all_follows_the_stored_preflight(judge_sets, sets):  # noqa: F811 (fixture)
    assert MAIN_K5 in explore_sets.planned(judge_sets)
    assert explore_sets.planned(sets) == sorted(explore_sets.CONDITIONS)


def test_spent_counts_superseded_sets_kept_below_the_sets_folder(sets, main_root):  # noqa: F811
    """A stale set moved aside into config.STRESS_SUPERSEDED_DIR_NAME (below the sets folder)
    still counts toward what the stress test spent: its answers were paid."""
    generated("mini-k1", sets, main_root)
    spent = explore_sets.spent_usd(sets)
    assert spent > 0
    aside = sets / config.STRESS_SUPERSEDED_DIR_NAME / "mini-k1.20261201"
    aside.parent.mkdir()
    (sets / "mini-k1").rename(aside)
    assert explore_sets.spent_usd(sets) == pytest.approx(spent)


def test_rate_restart_budgets_only_the_unjournaled_answers(sets, main_root, monkeypatch):  # noqa: F811
    generated("luna-k1", sets, main_root)
    full = explore_sets.rater_estimate("luna-k1", sets, main_root)

    class StopsAfterTwo(FakeJudge):
        def create(self, **request):
            if "response_format" in request and len(self.judged) == 2:
                raise ConnectionError("network down")
            return super().create(**request)

    with pytest.raises(ConnectionError):
        rate("luna-k1", sets, main_root, StopsAfterTwo())
    rest = explore_sets.rater_estimate("luna-k1", sets, main_root)
    assert 0 < rest < full
    spent = explore_sets.spent_usd(sets)
    budget = spent + rest * STRESS_COST_MARGIN * 1.01
    assert budget < spent + full * STRESS_COST_MARGIN
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", budget)
    _, client = rate("luna-k1", sets, main_root)
    assert len(client.judged) == QUESTIONS * len(STRATEGY_IDS) - 2


def _refresh_luna(sets_dir):
    """A preflight rerun after the Luna alias moved: the stored snapshot of LLM_MODEL changes."""
    pre = preflight_of(sets_dir)
    pre["created"][LLM_MODEL]["now"] = "2030-01-01T00:00:00+00:00"
    (sets_dir / STRESS_PREFLIGHT_FILE.name).write_text(json.dumps(pre), encoding="utf-8")


def test_rate_refuses_answers_of_another_snapshot_than_the_preflight(sets, main_root):  # noqa: F811
    generated("luna-k1", sets, main_root)
    _refresh_luna(sets)
    client = FakeJudge()
    with pytest.raises(RuntimeError, match="luna-k1") as error:
        rate("luna-k1", sets, main_root, client)
    assert "regenerate" in str(error.value)
    assert client.judged == [] and client.log == []


def test_main_k5_refuses_copied_answers_of_another_snapshot(judge_sets, main_root):  # noqa: F811
    explore_sets.prepare(MAIN_K5, main_root, judge_sets)
    _refresh_luna(judge_sets)
    client = changed_client()
    with pytest.raises(RuntimeError, match=MAIN_K5):
        explore.rate_condition(MAIN_K5, client=client, sets_dir=judge_sets, root=main_root)
    assert client.judged == []


def _refresh_judge(sets_dir, client):
    """A preflight rerun after the judge alias moved: new snapshot stored and served."""
    pre = preflight_of(sets_dir)
    client.created[LLM_RATER_MODEL] = CREATED[LLM_RATER_MODEL] + 7
    now = explore_sets.created_iso(client.created[LLM_RATER_MODEL])
    pre["created"][LLM_RATER_MODEL]["now"] = now
    (sets_dir / STRESS_PREFLIGHT_FILE.name).write_text(json.dumps(pre), encoding="utf-8")


def test_rate_refuses_its_own_llm_rater_record_of_an_old_judge(sets, main_root, monkeypatch):  # noqa: F811
    """Stopped after llm_rater.run, before explore_scores; then the judge moved and the
    preflight was rerun: the set's own old record is not reused."""
    generated("luna-k1", sets, main_root)

    def stop(*args, **kwargs):
        raise ConnectionError("stopped before explore_scores")

    with monkeypatch.context() as m:
        m.setattr(explore.hybrid, "llm_scores", stop)
        with pytest.raises(ConnectionError):
            rate("luna-k1", sets, main_root)
    assert latest_run(sets / "luna-k1" / PILOT_RUNS_FILE_NAME, "llm_rater", EXPERIMENT)
    client = FakeJudge()
    _refresh_judge(sets, client)
    with pytest.raises(RuntimeError, match="luna-k1"):
        rate("luna-k1", sets, main_root, client)
    assert client.judged == []
    assert not (sets / "luna-k1" / SCORES_FILE.name).exists()


def test_rate_refuses_to_add_k0_to_its_own_old_judge_record(sets, main_root):  # noqa: F811
    generated("mini-k5", sets, main_root)
    judged = QUESTIONS * len(STRATEGY_IDS)

    class StopsAtK0(FakeJudge):
        def create(self, **request):
            if "response_format" in request and len(self.judged) == judged:
                raise ConnectionError("network down")
            return super().create(**request)

    with pytest.raises(ConnectionError):
        rate("mini-k5", sets, main_root, StopsAtK0())
    client = FakeJudge()
    _refresh_judge(sets, client)
    with pytest.raises(RuntimeError, match="mini-k5"):
        rate("mini-k5", sets, main_root, client)
    assert client.judged == []  # K0 is not rated by a second judge
