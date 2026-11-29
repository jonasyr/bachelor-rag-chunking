"""RAGAS on a stress-test condition (ADR 0052): the answer metrics everywhere, the context
metrics only where the condition measures them (luna-k1, luna-k3, main-k5), unmeasured cells
empty with their reason, after the set's LLM scoring and behind the cost gate and the judge
checks. Never reaches the API: the scorer and the client are fakes."""

import json
import shutil

import pytest
from test_explore_generate import CREATED, sets  # noqa: F401 (fixture)
from test_explore_rate import (  # noqa: F401 (fixture)
    MAIN_K5,
    FakeJudge,
    changed_client,
    generated,
    judge_sets,
    preflight_of,
    rate,
)
from test_explore_sets import at, main_root  # noqa: F401 (fixture)

import explore
import explore_sets
from config import (
    GENERATED_ANSWERS_CONTROL_FILE,
    GENERATED_ANSWERS_FILE,
    GENERATION_RUNS_FILE,
    LLM_MODEL,
    LLM_RATER_MODEL,
    LLM_RATER_SCORES_FILE,
    PILOT_RUNS_FILE_NAME,
    RAGAS_JOURNAL_SUFFIX,
    RAGAS_JUDGE_MODEL,
    RAGAS_METRICS,
    RAGAS_SCORES_FILE,
    SCORES_CONTROL_FILE,
    SCORES_FILE,
    STRATEGY_IDS,
    STRESS_RAGAS_ANSWER_METRICS,
    STRESS_RAGAS_NOT_MEASURED,
)
from ragas_client import ApiRecorder
from ragas_eval import RAGAS_HEADER
from run_log import latest_run, sha256_of

EXPERIMENT = ",".join(STRATEGY_IDS)
QUESTIONS = 2
ROWS = QUESTIONS * len(STRATEGY_IDS)


@pytest.fixture(autouse=True)
def budget(monkeypatch):
    monkeypatch.setattr(explore_sets, "STRESS_BUDGET_USD", 1000.0)


class Scorers:
    """Scorer factory as explore builds it (`make_scorer(client, metrics=...)`): answers exactly
    the metrics asked; keeps which metrics were asked and every sample scored."""

    def __init__(self):
        self.metrics: list[tuple[str, ...]] = []
        self.samples: list = []

    def __call__(self, metrics):
        self.metrics.append(tuple(metrics))

        def score(samples):
            self.samples.extend(samples)
            return [{m: (0.5, "") for m in metrics} for _ in samples]

        return score


def recorder():
    r = ApiRecorder()
    r.models = {f"{RAGAS_JUDGE_MODEL}-reported"}
    return r


def ragas(name, sets_dir, root, scorers=None, client=None):
    scorers = scorers or Scorers()
    out = explore.ragas_condition(
        name,
        client=client or FakeJudge(),
        scorer_factory=scorers,
        recorder=recorder(),
        sets_dir=sets_dir,
        root=root,
    )
    return out, scorers


def scored(name, sets_dir, root):
    generated(name, sets_dir, root)
    rate(name, sets_dir, root)


def rows(path):
    import csv

    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_explore_ragas_context_only_for_luna(sets, main_root):  # noqa: F811 (fixture)
    for name in ("luna-k1", "mini-k1"):
        scored(name, sets, main_root)
    out, luna = ragas("luna-k1", sets, main_root)
    assert luna.metrics == [RAGAS_METRICS] and len(luna.samples) == ROWS == out["rows"]
    _, mini = ragas("mini-k1", sets, main_root)
    assert mini.metrics == [STRESS_RAGAS_ANSWER_METRICS]
    full = rows(sets / "luna-k1" / RAGAS_SCORES_FILE.name)
    assert all(r[m] == "0.500000" for r in full for m in RAGAS_METRICS)
    answer_only = rows(sets / "mini-k1" / RAGAS_SCORES_FILE.name)
    assert list(answer_only[0]) == RAGAS_HEADER and len(answer_only) == ROWS
    for r in answer_only:
        assert r["context_precision"] == r["context_recall"] == ""
        assert r["faithfulness"] == r["response_relevancy"] == "0.500000"
        assert r["nan_reasons"] == (
            f"context_precision: {STRESS_RAGAS_NOT_MEASURED}; "
            f"context_recall: {STRESS_RAGAS_NOT_MEASURED}"
        )
    record = latest_run(sets / "mini-k1" / PILOT_RUNS_FILE_NAME, "ragas", EXPERIMENT)
    assert record["condition"] == "mini-k1" and record["label"] == "explorativ"
    assert record["metrics"] == list(STRESS_RAGAS_ANSWER_METRICS)
    assert SCORES_FILE.name in record["inputs_sha256"]  # the set's LLM scores are done first


def test_ragas_needs_the_set_scored_first(sets, main_root):  # noqa: F811 (fixture)
    generated("luna-k1", sets, main_root)
    scorers = Scorers()
    with pytest.raises(RuntimeError, match="explore_scores"):
        ragas("luna-k1", sets, main_root, scorers)
    assert scorers.samples == []
    assert not (sets / "luna-k1" / RAGAS_SCORES_FILE.name).exists()


def test_ragas_refuses_over_budget_before_any_call(sets, main_root, monkeypatch):  # noqa: F811
    scored("luna-k1", sets, main_root)
    needed = explore_sets.ragas_estimate("luna-k1", sets, main_root) * 1.25
    monkeypatch.setattr(
        explore_sets, "STRESS_BUDGET_USD", explore_sets.spent_usd(sets) + 0.99 * needed
    )
    scorers = Scorers()
    with pytest.raises(RuntimeError, match="Budget"):
        ragas("luna-k1", sets, main_root, scorers)
    assert scorers.metrics == [] and scorers.samples == []
    monkeypatch.setattr(
        explore_sets, "STRESS_BUDGET_USD", explore_sets.spent_usd(sets) + 1.01 * needed
    )
    out, _ = ragas("luna-k1", sets, main_root)
    assert out["budget"]["estimate_usd"] == pytest.approx(needed)


def test_ragas_refuses_another_judge_snapshot(sets, main_root):  # noqa: F811 (fixture)
    scored("luna-k1", sets, main_root)
    client = FakeJudge()
    client.created[RAGAS_JUDGE_MODEL] = CREATED[RAGAS_JUDGE_MODEL] + 1
    scorers = Scorers()
    with pytest.raises(RuntimeError, match="preflight"):
        ragas("luna-k1", sets, main_root, scorers, client)
    assert scorers.metrics == [] and client.judged == []


def test_ragas_refuses_when_another_set_had_another_judge(sets, main_root):  # noqa: F811
    for name in ("luna-k1", "mini-k1"):
        scored(name, sets, main_root)
    ragas("luna-k1", sets, main_root)
    runs = sets / "luna-k1" / PILOT_RUNS_FILE_NAME
    lines = runs.read_text(encoding="utf-8").splitlines()
    last = json.loads(lines[-1])
    assert last["step"] == "ragas"
    lines[-1] = json.dumps(last | {"model_created": "2001-01-01T00:00:00+00:00"})
    runs.write_text("\n".join(lines) + "\n", encoding="utf-8")
    scorers = Scorers()
    with pytest.raises(RuntimeError, match="luna-k1"):
        ragas("mini-k1", sets, main_root, scorers)
    assert scorers.metrics == []


def test_ragas_refuses_second_run(sets, main_root):  # noqa: F811 (fixture)
    scored("luna-k1", sets, main_root)
    ragas("luna-k1", sets, main_root)
    scorers = Scorers()
    with pytest.raises(FileExistsError):
        ragas("luna-k1", sets, main_root, scorers)
    assert scorers.metrics == []


def test_restart_from_journal_without_calls(sets, main_root, monkeypatch):  # noqa: F811
    scored("luna-k1", sets, main_root)

    def stop(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as m:  # a stop after every sample was journaled
        m.setattr(explore.ragas_eval, "write_csv", stop)
        with pytest.raises(KeyboardInterrupt):
            ragas("luna-k1", sets, main_root)
    set_dir = sets / "luna-k1"
    out_file = set_dir / RAGAS_SCORES_FILE.name
    journal = out_file.with_name(out_file.stem + RAGAS_JOURNAL_SUFFIX)
    assert journal.exists() and not out_file.exists()
    out, again = ragas("luna-k1", sets, main_root)
    assert again.samples == [] and out["rows"] == ROWS
    assert out["budget"]["estimate_usd"] == 0  # nothing pending: the gate charges nothing
    record = latest_run(set_dir / PILOT_RUNS_FILE_NAME, "ragas", EXPERIMENT)
    assert record["outputs_sha256"][journal.name] == sha256_of(journal)


# --- judge changed since the main run: main-k5 -----------------------------------------------


def test_ragas_refuses_until_main_k5_is_prepared(judge_sets, main_root):  # noqa: F811
    explore.generate_condition(
        "luna-k1", client=changed_client(), sets_dir=judge_sets, root=main_root
    )
    explore_sets.prepare(MAIN_K5, main_root, judge_sets)
    explore.rate_condition("luna-k1", client=changed_client(), sets_dir=judge_sets, root=main_root)
    aside = judge_sets.parent / "aside"
    shutil.move(judge_sets / MAIN_K5, aside)
    scorers = Scorers()
    with pytest.raises(RuntimeError, match=MAIN_K5):
        ragas("luna-k1", judge_sets, main_root, scorers, changed_client())
    assert scorers.metrics == []
    shutil.move(aside, judge_sets / MAIN_K5)
    _, scorers = ragas("luna-k1", judge_sets, main_root, client=changed_client())
    assert scorers.metrics == [RAGAS_METRICS]


def with_sources(root):
    """The miniature's main answers name no sources (no test needed them); give each answer its
    strategy's first chunk, as a real generation does, and keep the main generate record true."""
    answers = at(root, GENERATED_ANSWERS_FILE)
    text = answers.read_text(encoding="utf-8")
    for key in STRATEGY_IDS:
        text = text.replace(f",{key},A.,,", f",{key},A.,{key}_D001_0001,")
    old = sha256_of(answers)
    answers.write_text(text, encoding="utf-8")
    runs = at(root, GENERATION_RUNS_FILE)
    runs.write_text(runs.read_text(encoding="utf-8").replace(old, sha256_of(answers)), "utf-8")


def test_ragas_on_main_k5_measures_all_four(judge_sets, main_root):  # noqa: F811 (fixture)
    with_sources(main_root)
    explore_sets.prepare(MAIN_K5, main_root, judge_sets)
    explore.rate_condition(MAIN_K5, client=changed_client(), sets_dir=judge_sets, root=main_root)
    out, scorers = ragas(MAIN_K5, judge_sets, main_root, client=changed_client())
    assert scorers.metrics == [RAGAS_METRICS] and out["rows"] == ROWS
    result = rows(judge_sets / MAIN_K5 / RAGAS_SCORES_FILE.name)
    assert all(r[m] == "0.500000" for r in result for m in RAGAS_METRICS)
    record = latest_run(judge_sets / MAIN_K5 / PILOT_RUNS_FILE_NAME, "ragas", EXPERIMENT)
    assert record["condition"] == MAIN_K5 and "metrics" not in record  # all four: the default


def test_main_k5_rates_the_main_k0_answers_too(judge_sets, main_root):  # noqa: F811 (fixture)
    set_dir = explore_sets.prepare(MAIN_K5, main_root, judge_sets)
    copy = set_dir / GENERATED_ANSWERS_CONTROL_FILE.name
    main_k0 = at(main_root, GENERATED_ANSWERS_CONTROL_FILE)
    assert copy.read_bytes() == main_k0.read_bytes()
    record = latest_run(set_dir / PILOT_RUNS_FILE_NAME, explore_sets.MAIN_ANSWERS_STEP, EXPERIMENT)
    assert record["outputs_sha256"][copy.name] == sha256_of(copy)
    assert record["source_sha256"][copy.name] == sha256_of(main_k0)
    client = changed_client()
    out = explore.rate_condition(MAIN_K5, client=client, sets_dir=judge_sets, root=main_root)
    assert out["control_answers"] == QUESTIONS
    assert len(client.judged) == ROWS + QUESTIONS
    assert (set_dir / SCORES_CONTROL_FILE.name).exists()
    by = {r["condition"]: r for r in preflight_of(judge_sets)["estimate"]["rows"]}
    assert by[MAIN_K5]["generation_usd"] == 0  # copied: neither C1-C3 nor K0 generated


def test_k0_cell_scores_file(sets, judge_sets, main_root):  # noqa: F811 (fixture)
    same = explore_sets.k0_cell_scores_file(preflight_of(sets), sets, main_root)
    assert same == at(main_root, SCORES_CONTROL_FILE)
    changed = explore_sets.k0_cell_scores_file(preflight_of(judge_sets), judge_sets, main_root)
    assert changed == judge_sets / MAIN_K5 / SCORES_CONTROL_FILE.name


def test_main_k5_answers_stay_the_main_ones(judge_sets, main_root):  # noqa: F811 (fixture)
    set_dir = explore_sets.prepare(MAIN_K5, main_root, judge_sets)
    assert (set_dir / GENERATED_ANSWERS_FILE.name).read_bytes() == at(
        main_root, GENERATED_ANSWERS_FILE
    ).read_bytes()


# --- CLI -------------------------------------------------------------------------------------


def test_cli_ragas(sets, main_root, monkeypatch, capsys):  # noqa: F811 (fixture)
    scored("luna-k1", sets, main_root)
    client = FakeJudge()
    scorers = Scorers()
    monkeypatch.setattr(explore, "require_clean_tree", lambda: None)
    monkeypatch.setattr(explore_sets.llm_client, "_openai_client", lambda: client)
    monkeypatch.setattr(explore, "real_scorers", lambda: (scorers, recorder()))
    explore.main(
        ["--mode", "ragas", "--condition", "luna-k1", "--sets", str(sets), "--root", str(main_root)]
    )
    assert (sets / "luna-k1" / RAGAS_SCORES_FILE.name).exists()
    assert scorers.metrics == [RAGAS_METRICS]
    assert "luna-k1" in capsys.readouterr().out


def test_cli_ragas_needs_a_clean_tree(sets, main_root, monkeypatch):  # noqa: F811 (fixture)
    scored("luna-k1", sets, main_root)
    client = FakeJudge()
    scorers = Scorers()
    monkeypatch.setattr(explore_sets.llm_client, "_openai_client", lambda: client)
    monkeypatch.setattr(explore, "real_scorers", lambda: (scorers, recorder()))

    def dirty():
        raise RuntimeError("uncommitted changes")

    monkeypatch.setattr(explore, "require_clean_tree", dirty)
    with pytest.raises(RuntimeError, match="uncommitted"):
        explore.main(
            ["--mode", "ragas", "--condition", "luna-k1", "--sets", str(sets), "--root",
             str(main_root)]
        )  # fmt: skip
    assert client.log == [] and scorers.metrics == []


def test_cli_ragas_needs_a_condition(sets, main_root):  # noqa: F811 (fixture)
    with pytest.raises(SystemExit):
        explore.main(["--mode", "ragas", "--sets", str(sets), "--root", str(main_root)])


# --- the four preflight states: conditions and the k = TOP_K cells they resolve to ----------

LUNA = "luna-k5"


def state_client(luna: bool, judge: bool):
    client = FakeJudge()
    if luna:
        client.created[LLM_MODEL] = CREATED[LLM_MODEL] + 1
    if judge:
        client.created[LLM_RATER_MODEL] = CREATED[LLM_RATER_MODEL] + 1
    return client


@pytest.fixture(params=[(False, False), (True, False), (False, True), (True, True)],
                ids=["neither", "luna", "judge", "both"])  # fmt: skip
def state(request, main_root, tmp_path):  # noqa: F811 (fixture)
    luna, judge = request.param
    out = tmp_path / "state-sets"
    explore_sets.preflight(
        state_client(luna, judge),
        root=main_root,
        out=lambda _: None,
        out_file=out / "preflight.json",
    )
    return luna, judge, out, preflight_of(out)


def test_four_states_conditions_and_resolvers(state, main_root):  # noqa: F811 (fixture)
    luna, judge, out, pre = state
    base = sorted(explore_sets.CONDITIONS)
    expected = sorted(base + ([LUNA] if luna else []) + ([MAIN_K5] if judge and not luna else []))
    assert pre["conditions"] == expected
    assert pre["rerate_main_k5"] is (judge and not luna)  # luna-k5 supersedes main-k5
    conds = explore_sets.conditions(
        pre["weak_model"], pre["luna_changed"], pre["judge_changed"], pre["rerate_main_k5"]
    )
    if luna:  # new luna answers and a new luna K0, rated by the current judge
        assert conds[LUNA]["with_control"] is True
        assert set(conds[LUNA]["ragas_metrics"]) == set(RAGAS_METRICS if judge else
                                                       STRESS_RAGAS_ANSWER_METRICS)  # fmt: skip
    if judge and not luna:
        assert conds[MAIN_K5]["with_control"] is True
    k5 = explore_sets.k5_cell_scores_file(pre, out, main_root)
    k0 = explore_sets.k0_cell_scores_file(pre, out, main_root)
    if luna:
        assert (k5, k0) == (out / LUNA / SCORES_FILE.name, out / LUNA / SCORES_CONTROL_FILE.name)
    elif judge:
        assert (k5, k0) == (
            out / MAIN_K5 / SCORES_FILE.name,
            out / MAIN_K5 / SCORES_CONTROL_FILE.name,
        )
    else:
        assert (k5, k0) == (
            at(main_root, LLM_RATER_SCORES_FILE),
            at(main_root, SCORES_CONTROL_FILE),
        )


def test_resolvers_prefer_luna_k5_over_main_k5(tmp_path, main_root):  # noqa: F811 (fixture)
    pre = {"luna_changed": True, "judge_changed": True, "rerate_main_k5": True}
    assert explore_sets.k5_cell_scores_file(pre, tmp_path, main_root).parent.name == LUNA
    assert explore_sets.k0_cell_scores_file(pre, tmp_path, main_root).parent.name == LUNA


def test_luna_k5_generates_and_rates_its_own_k0(main_root, tmp_path):  # noqa: F811 (fixture)
    out = tmp_path / "luna-sets"
    explore_sets.preflight(
        state_client(True, False), root=main_root, out=lambda _: None,
        out_file=out / "preflight.json",
    )  # fmt: skip
    explore_sets.prepare(LUNA, main_root, out)
    explore.generate_condition(LUNA, client=state_client(True, False), sets_dir=out, root=main_root)
    k0 = rows(out / LUNA / GENERATED_ANSWERS_CONTROL_FILE.name)
    assert [r["strategy"] for r in k0] == ["K0"] * QUESTIONS
    client = state_client(True, False)
    done = explore.rate_condition(LUNA, client=client, sets_dir=out, root=main_root)
    assert done["control_answers"] == QUESTIONS and len(client.judged) == ROWS + QUESTIONS
    assert (out / LUNA / SCORES_CONTROL_FILE.name).exists()


def test_ragas_refuses_answers_of_another_snapshot_than_the_preflight(sets, main_root):  # noqa: F811
    generated("luna-k1", sets, main_root)
    rate("luna-k1", sets, main_root)
    pre = preflight_of(sets)
    pre["created"][LLM_MODEL]["now"] = "2030-01-01T00:00:00+00:00"
    (sets / "preflight.json").write_text(json.dumps(pre), encoding="utf-8")
    scorers = Scorers()
    with pytest.raises(RuntimeError, match="luna-k1") as error:
        ragas("luna-k1", sets, main_root, scorers)
    assert "regenerate" in str(error.value)
    assert scorers.samples == []


def test_ragas_refuses_its_own_record_of_an_old_ragas_judge(sets, main_root):  # noqa: F811
    generated("luna-k1", sets, main_root)
    rate("luna-k1", sets, main_root)
    ragas("luna-k1", sets, main_root)
    pre = preflight_of(sets)
    client = FakeJudge()
    client.created[RAGAS_JUDGE_MODEL] = CREATED[RAGAS_JUDGE_MODEL] + 7
    pre["created"][RAGAS_JUDGE_MODEL]["now"] = explore_sets.created_iso(
        client.created[RAGAS_JUDGE_MODEL]
    )
    (sets / "preflight.json").write_text(json.dumps(pre), encoding="utf-8")
    with pytest.raises(RuntimeError, match="luna-k1 \\("):
        explore_sets.ragas_condition("luna-k1", sets, main_root, client)
