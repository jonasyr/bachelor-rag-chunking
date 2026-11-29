import csv
import json

import pytest

import freeze
import run_log
from config import (
    RAGAS_METRICS,
    RAGAS_REPEAT_FILE_NAME,
    STRATEGY_IDS,
)
from ragas_client import ApiRecorder
from ragas_eval import (
    RAGAS_HEADER,
    Sample,
    build_samples,
    main_paths,
    run,
    set_paths,
    validated,
)
from retrieve import GROUND_TRUTH_HEADER, QUESTIONS_HEADER
from run_log import latest_run, sha256_of

STRATEGIES = list(STRATEGY_IDS)
EXPERIMENT = ",".join(STRATEGIES)
QUESTIONS = {"Q001": "How do props work?", "Q002": "What is {{ msg }}?"}
ANSWER_HEADER = [
    "question_id",
    "strategy",
    "answer",
    "sources",
    "prompt_tokens",
    "completion_tokens",
]


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    return path


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def chunk_id(key, number):
    return f"{key}_D001_{number:04d}"


class FakeScorer:
    def __init__(self, override=None, fail=False):
        self.calls: list[list[Sample]] = []
        self.override = override or {}  # (qid, strategy) -> {metric: (value, reason)}
        self.fail = fail

    def __call__(self, samples):
        self.calls.append(samples)
        if self.fail:
            raise RuntimeError("judge unavailable")
        out = []
        for s in samples:
            values = {m: (0.5, "") for m in RAGAS_METRICS}
            values |= self.override.get((s.question_id, s.strategy), {})
            out.append(values)
        return out


class FakeCreated:
    def __init__(self, *values):
        self.values = list(values) or [7, 7]
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return self.values[min(self.calls, len(self.values)) - 1]


@pytest.fixture
def files(tmp_path):
    chunk_files = {}
    for key in STRATEGIES:
        chunk_files[key] = tmp_path / f"chunks_{key.lower()}.jsonl"
        chunk_files[key].write_text(
            "".join(
                json.dumps({"chunk_id": chunk_id(key, n), "text": f"{key} text {n}"}) + "\n"
                for n in (1, 2)
            ),
            encoding="utf-8",
        )
    answers = [
        [q, s, f"Answer {q} {s}", f"{chunk_id(s, 2)};{chunk_id(s, 1)}", 10, 5]
        for q in sorted(QUESTIONS)
        for s in STRATEGIES
    ]
    answers.append(["Q001", "K0", "closed", "", 10, 5])
    (tmp_path / "sections.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "documents.jsonl").write_text("", encoding="utf-8")
    return {
        "answers_file": write_csv(tmp_path / "generated_answers.csv", ANSWER_HEADER, answers),
        "results_file": write_csv(tmp_path / "retrieved_results.csv", ["a"], [["1"]]),
        "questions_file": write_csv(
            tmp_path / "questions.csv",
            QUESTIONS_HEADER,
            [[q, t, "factual", "single", ""] for q, t in QUESTIONS.items()],
        ),
        "ground_truth_file": write_csv(
            tmp_path / "ground_truth.csv",
            GROUND_TRUTH_HEADER,
            [[q, f"Ref {q}", "D001", "D001#a"] for q in QUESTIONS],
        ),
        "sections_file": tmp_path / "sections.jsonl",
        "documents_file": tmp_path / "documents.jsonl",
        "freeze_file": tmp_path / "catalogue_freeze.json",
        "chunk_files": chunk_files,
        "scores_file": write_csv(tmp_path / "scores.csv", ["a"], [["1"]]),
        "runs_file": tmp_path / "runs.jsonl",
        "out_file": tmp_path / "ragas_scores.csv",
        "repeat_file": tmp_path / RAGAS_REPEAT_FILE_NAME,
    }


def log(files, step, inputs=(), outputs=(), strategy=EXPERIMENT):
    record = {
        "step": step,
        "strategy": strategy,
        "inputs_sha256": {f.name: sha256_of(f) for f in inputs},
        "outputs_sha256": {f.name: sha256_of(f) for f in outputs},
    }
    with files["runs_file"].open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def generate_inputs(files):
    """The inputs generate.py hashes: results, questions, ground truth and the chunk files."""
    return [
        files["results_file"],
        files["questions_file"],
        files["ground_truth_file"],
        *files["chunk_files"].values(),
    ]


def record_upstream(files, summarise=True):
    log(files, "generate", inputs=generate_inputs(files), outputs=[files["answers_file"]])
    if summarise:
        log(files, "summarise", outputs=[files["scores_file"]])


def reporting_recorder():
    recorder = ApiRecorder()
    recorder.models = {"gpt-6-sol-x"}
    return recorder


def freeze_catalogue(files, monkeypatch):
    monkeypatch.setattr(freeze, "QUESTIONS_FILE", files["questions_file"])
    monkeypatch.setattr(freeze, "GROUND_TRUTH_FILE", files["ground_truth_file"])
    names = [
        files[k] for k in ("questions_file", "ground_truth_file", "sections_file", "documents_file")
    ]
    files["freeze_file"].write_text(
        json.dumps({"date": "2026-10-01", "sha256": {f.name: sha256_of(f) for f in names}})
    )


def go(files, scorer=None, recorder=None, created=None, main=True, record=True, **kw):
    if record:
        record_upstream(files, summarise=main)
    return run(
        scorer or FakeScorer(),
        recorder or reporting_recorder(),
        created or FakeCreated(),
        files,
        main,
        **kw,
    )


def journal(files):
    return files["out_file"].with_name("ragas_scores_journal.jsonl")


def records(files):
    return [json.loads(x) for x in files["runs_file"].read_text().splitlines()]


def test_contexts_are_the_sources_in_order(files):
    samples = build_samples(
        files["answers_file"],
        files["questions_file"],
        files["ground_truth_file"],
        files["chunk_files"],
    )
    first = samples[0]
    assert (first.question_id, first.strategy) == ("Q001", "C1")
    assert first.retrieved_contexts == ("C1 text 2", "C1 text 1")
    assert first.user_input == QUESTIONS["Q001"]
    assert first.response == "Answer Q001 C1"
    assert first.reference == "Ref Q001"


def test_k0_and_k1_rows_are_not_scored(files):
    scorer = FakeScorer()
    assert go(files, scorer) == len(QUESTIONS) * 3
    assert {s.strategy for s in scorer.calls[0]} == set(STRATEGIES)
    assert [(r["question_id"], r["strategy"]) for r in read(files["out_file"])] == [
        (q, s) for q in sorted(QUESTIONS) for s in STRATEGIES
    ]
    assert list(read(files["out_file"])[0]) == RAGAS_HEADER


def test_other_strategy_is_refused(files):
    rows = read(files["answers_file"])
    write_csv(
        files["answers_file"],
        ANSWER_HEADER,
        [list(r.values()) for r in rows] + [["Q001", "K1", "x", "", 1, 1]],
    )
    with pytest.raises(ValueError, match="K1"):
        build_samples(
            files["answers_file"],
            files["questions_file"],
            files["ground_truth_file"],
            files["chunk_files"],
        )


def test_missing_chunk_is_refused_before_any_call(files):
    rows = read(files["answers_file"])
    rows[0]["sources"] = "C1_D001_0099"
    write_csv(files["answers_file"], ANSWER_HEADER, [list(r.values()) for r in rows])
    scorer = FakeScorer()
    with pytest.raises(ValueError, match="C1_D001_0099"):
        go(files, scorer)
    assert scorer.calls == []
    assert not files["out_file"].exists()


def test_changed_chunk_after_generate_is_refused_before_any_call(files):
    """RAGAS must judge the passages the answer model saw: a chunk text rewritten after the
    generate run (same IDs) is refused before any API call (spec, first anti-goal)."""
    record_upstream(files, summarise=False)
    c1 = files["chunk_files"]["C1"]
    c1.write_text(c1.read_text(encoding="utf-8").replace("C1 text", "C1 new"), encoding="utf-8")
    scorer, created = FakeScorer(), FakeCreated()
    with pytest.raises(RuntimeError, match=c1.name):
        run(scorer, reporting_recorder(), created, files, main=False)
    assert scorer.calls == [] and created.calls == 0
    assert not files["out_file"].exists()


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("not_frozen", "not frozen"),
        ("no_summarise", "no summarise run"),
        ("stale_answers", "latest generate run"),
    ],
)
def test_main_requires_freeze_summarise_and_current_answers(files, monkeypatch, case, message):
    if case == "not_frozen":
        monkeypatch.setattr(freeze, "QUESTIONS_FILE", files["questions_file"])
        monkeypatch.setattr(freeze, "GROUND_TRUTH_FILE", files["ground_truth_file"])
    else:
        freeze_catalogue(files, monkeypatch)
    scorer = FakeScorer()
    record_upstream(files, summarise=case != "no_summarise")
    if case == "stale_answers":
        with files["answers_file"].open("a", encoding="utf-8") as f:
            f.write("Q002,C1,late,C1_D001_0001,1,1\n")
    with pytest.raises(RuntimeError, match=message):
        run(scorer, reporting_recorder(), FakeCreated(), files, True)
    assert scorer.calls == []
    assert not files["out_file"].exists()


def test_main_accepts_the_hybrid_summarise_record(files, monkeypatch):
    """ADR 0051: in the hybrid run the scoring is done when `hybrid_summarise` wrote scores.csv."""
    freeze_catalogue(files, monkeypatch)
    record_upstream(files, summarise=False)
    log(files, "hybrid_summarise", outputs=[files["scores_file"]])
    assert run(FakeScorer(), reporting_recorder(), FakeCreated(), files, True) == len(QUESTIONS) * 3


def test_main_refuses_scores_changed_after_hybrid_summarise(files, monkeypatch):
    freeze_catalogue(files, monkeypatch)
    record_upstream(files, summarise=False)
    log(files, "hybrid_summarise", outputs=[files["scores_file"]])
    files["scores_file"].write_text("a\n2\n", encoding="utf-8")
    scorer = FakeScorer()
    with pytest.raises(RuntimeError, match="hybrid_summarise"):
        run(scorer, reporting_recorder(), FakeCreated(), files, True)
    assert scorer.calls == []


def test_pilot_without_summarise_notes_and_runs(files, capsys):
    assert go(files, main=False) == len(QUESTIONS) * 3
    assert "summarise" in capsys.readouterr().out


def test_existing_output_is_refused(files):
    files["out_file"].write_text("keep", encoding="utf-8")
    scorer = FakeScorer()
    with pytest.raises(FileExistsError):
        go(files, scorer)
    assert files["out_file"].read_text() == "keep"
    assert scorer.calls == []


def test_nan_with_reason_is_stored_and_counted(files):
    scorer = FakeScorer({("Q001", "C2"): {"faithfulness": (None, "no statements")}})
    go(files, scorer)
    row = next(
        r for r in read(files["out_file"]) if (r["question_id"], r["strategy"]) == ("Q001", "C2")
    )
    assert row["faithfulness"] == ""
    assert row["nan_reasons"] == "faithfulness: no statements"
    assert row["response_relevancy"] == "0.500000"
    (record,) = (r for r in records(files) if r["step"] == "ragas")
    assert record["nan_counts"] == {m: int(m == "faithfulness") for m in RAGAS_METRICS}


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        ({"faithfulness": (1.2, "")}, "outside 0-1"),
        ({"faithfulness": (None, "")}, "without a reason"),
        ({"faithfulness": (float("nan"), "")}, "without a reason"),
        ("missing", "returned the metrics"),
        ("raises", "judge unavailable"),
    ],
)
def test_invalid_value_writes_nothing(files, bad, message):
    if bad == "raises":
        scorer = FakeScorer(fail=True)
    elif bad == "missing":
        inner = FakeScorer()

        def scorer(samples):
            return [{k: v for k, v in d.items() if k != "faithfulness"} for d in inner(samples)]

    else:
        scorer = FakeScorer({("Q002", "C3"): bad})
    with pytest.raises(RuntimeError, match=message):
        go(files, scorer)
    assert not files["out_file"].exists()
    assert [r for r in records(files) if r["step"] == "ragas"] == []


def test_judge_model_change_writes_nothing(files):
    with pytest.raises(RuntimeError, match="changed during the run"):
        go(files, created=FakeCreated(1, 2))
    assert not files["out_file"].exists()
    assert json.loads(journal(files).read_text().splitlines()[-1])["kind"] == "abort"
    journal(files).unlink()  # a changed judge is never continued; start the second case anew
    recorder = ApiRecorder()
    recorder.models = {"a", "b"}
    with pytest.raises(RuntimeError, match="nothing was written"):
        go(files, recorder=recorder, record=False)
    assert not files["out_file"].exists()
    assert [r for r in records(files) if r["step"] == "ragas"] == []


def test_record_hashes_inputs_and_output(files):
    recorder = ApiRecorder()
    recorder.models = {"gpt-6-sol-x"}
    recorder.chat_prompt_tokens, recorder.chat_completion_tokens = 1000, 200
    recorder.embedding_tokens = 50
    go(files, recorder=recorder)
    (record,) = (r for r in records(files) if r["step"] == "ragas")
    expected = {
        files[k].name
        for k in (
            "answers_file",
            "results_file",
            "questions_file",
            "ground_truth_file",
            "scores_file",
        )
    } | {f.name for f in files["chunk_files"].values()}
    assert set(record["inputs_sha256"]) == expected
    assert record["outputs_sha256"] == {
        "ragas_scores.csv": sha256_of(files["out_file"]),
        "ragas_scores_journal.jsonl": sha256_of(journal(files)),
    }
    assert record["strategy"] == "C1,C2,C3"
    assert record["model_reported"] == "gpt-6-sol-x"
    assert record["judge_cost_usd"] == pytest.approx((1000 * 2.0 + 200 * 10.0) / 1e6)
    assert record["ragas_version"]
    assert record["date"]


def test_record_has_no_scores_input_on_a_set(files):
    go(files, main=False)
    (record,) = (r for r in records(files) if r["step"] == "ragas")
    assert files["scores_file"].name not in record["inputs_sha256"]


def test_repeat_only_for_pilot_sets_and_logged_apart(files):
    scorer = FakeScorer()
    with pytest.raises(RuntimeError, match="repeat"):
        go(files, scorer, repeat=True)
    assert scorer.calls == []
    files["runs_file"].unlink()
    assert go(files, main=False) == 6
    assert go(files, main=False, repeat=True, record=False) == 6
    assert files["repeat_file"].exists()
    repeat_journal = files["repeat_file"].with_name("ragas_scores_repeat_journal.jsonl")
    assert latest_run(files["runs_file"], "ragas_repeat", EXPERIMENT)["outputs_sha256"] == {
        RAGAS_REPEAT_FILE_NAME: sha256_of(files["repeat_file"]),
        repeat_journal.name: sha256_of(repeat_journal),
    }
    assert latest_run(files["runs_file"], "ragas", EXPERIMENT)["outputs_sha256"] == {
        "ragas_scores.csv": sha256_of(files["out_file"]),
        "ragas_scores_journal.jsonl": sha256_of(journal(files)),
    }


def test_set_on_main_catalogue_gets_no_pilot_exception(files, monkeypatch):
    freeze_catalogue(files, monkeypatch)
    record_upstream(files, summarise=False)  # frozen, current answers, no summarise record
    scorer = FakeScorer()
    with pytest.raises(RuntimeError, match="no summarise run"):
        run(scorer, reporting_recorder(), FakeCreated(), files, False)  # main=False
    assert scorer.calls == []
    with pytest.raises(RuntimeError, match="repeat"):
        run(scorer, reporting_recorder(), FakeCreated(), files, False, repeat=True)


def test_set_paths_of_the_main_catalogue_are_the_main_paths(files, monkeypatch, tmp_path):
    assert set_paths(tmp_path)["runs_file"] == tmp_path / "runs.jsonl"
    monkeypatch.setattr(freeze, "QUESTIONS_FILE", files["questions_file"])
    monkeypatch.setattr(freeze, "GROUND_TRUTH_FILE", files["ground_truth_file"])
    assert set_paths(tmp_path) == main_paths()


def test_source_from_another_strategy_is_refused(files):
    rows = read(files["answers_file"])
    rows[0]["sources"] = chunk_id("C2", 1)  # a C1 row naming a C2 chunk
    write_csv(files["answers_file"], ANSWER_HEADER, [list(r.values()) for r in rows])
    with pytest.raises(ValueError, match="C2_D001_0001"):
        build_samples(
            files["answers_file"],
            files["questions_file"],
            files["ground_truth_file"],
            files["chunk_files"],
        )


def test_record_failure_leaves_no_output(files, monkeypatch):
    def broken(name):
        raise RuntimeError("no version")

    monkeypatch.setattr(run_log, "version", broken)
    with pytest.raises(RuntimeError, match="no version"):
        go(files)
    assert not files["out_file"].exists()


def test_no_reported_model_writes_nothing(files):
    with pytest.raises(RuntimeError, match="no judge model reported"):
        go(files, recorder=ApiRecorder())
    assert not files["out_file"].exists()


def test_repeat_needs_the_first_run(files):
    scorer = FakeScorer()
    record_upstream(files, summarise=False)
    with pytest.raises(RuntimeError, match="no ragas run"):
        run(scorer, reporting_recorder(), FakeCreated(), files, False, repeat=True)
    assert scorer.calls == []
    assert not files["repeat_file"].exists()


def test_validated_accepts_a_clean_sample():
    s = Sample("Q1", "C1", "q", "a", ("c",), "r")
    values = {m: (0.25, "") for m in RAGAS_METRICS}
    assert validated(s, values) == values


@pytest.mark.parametrize(("raw", "kept"), [(1.0000000000000002, 1.0), (-2e-16, 0.0)])
def test_validated_clamps_float_rounding_at_the_bounds(raw, kept):
    s = Sample("Q1", "C1", "q", "a", ("c",), "r")
    values = {m: (0.25, "") for m in RAGAS_METRICS} | {"response_relevancy": (raw, "")}
    assert validated(s, values)["response_relevancy"] == (kept, "")


@pytest.mark.parametrize("raw", [1.000001, -0.000001])
def test_validated_still_refuses_values_beyond_the_tolerance(raw):
    s = Sample("Q1", "C1", "q", "a", ("c",), "r")
    values = {m: (0.25, "") for m in RAGAS_METRICS} | {"response_relevancy": (raw, "")}
    with pytest.raises(RuntimeError, match="outside 0-1"):
        validated(s, values)


def test_a_journaled_rounding_overshoot_is_written_as_one(files):
    go(files, FakeScorer({("Q001", "C1"): {"response_relevancy": (1.0000000000000002, "")}}))
    row = next(
        r for r in read(files["out_file"]) if (r["question_id"], r["strategy"]) == ("Q001", "C1")
    )
    assert row["response_relevancy"] == "1.000000"


class FailOnCall(FakeScorer):
    """Fails on scorer call `number` (one batch), as a network outage after the retries would."""

    def __init__(self, number):
        super().__init__()
        self.number = number

    def __call__(self, samples):
        if len(self.calls) + 1 == self.number:
            self.calls.append(samples)
            raise ConnectionError("network down")
        return super().__call__(samples)


def test_scores_are_journaled_per_batch_and_a_restart_continues(files, monkeypatch):
    monkeypatch.setattr("ragas_eval.RAGAS_JOURNAL_BATCH", 2)
    with pytest.raises(ConnectionError):
        go(files, FailOnCall(2))
    assert not files["out_file"].exists()
    kinds = [json.loads(x)["kind"] for x in journal(files).read_text().splitlines()]
    assert kinds == ["start", "session", "batch", "abort"]
    again = FakeScorer()
    assert go(files, again, record=False) == len(QUESTIONS) * 3
    assert sum(len(c) for c in again.calls) == len(QUESTIONS) * 3 - 2  # first batch reused
    (record,) = (r for r in records(files) if r["step"] == "ragas")
    assert record["sessions"] == 2 and record["aborts"] == 1
    assert len(record["session_commits"]) == 1


def test_scores_lost_after_writing_come_back_from_the_journal_without_api(files):
    go(files)
    first = files["out_file"].read_text()
    files["out_file"].unlink()
    again = FakeScorer()
    go(files, again, record=False)
    assert again.calls == [] and files["out_file"].read_text() == first


def test_invalid_values_stay_journaled_and_stop_every_restart(files):
    bad = FakeScorer({("Q002", "C3"): {"faithfulness": (1.2, "")}})
    with pytest.raises(RuntimeError, match="outside 0-1"):
        go(files, bad)
    again = FakeScorer()
    with pytest.raises(RuntimeError, match="outside 0-1"):
        go(files, again, record=False)
    assert again.calls == []


def test_a_journal_of_another_judge_is_never_continued(files):
    with pytest.raises(ConnectionError):
        go(files, FailOnCall(1))
    with pytest.raises(RuntimeError, match="move it aside deliberately"):
        go(files, created=FakeCreated(99), record=False)


# --- metric subset, other answer and score records (exploratory sets, ADR 0052) -------------

ANSWER_ONLY = ("faithfulness", "response_relevancy")
NOT_MEASURED = "nicht gemessen (ADR 0052)"


class SubsetScorer(FakeScorer):
    """Answers exactly the metrics it is given, as make_scorer(client, metrics=...) does."""

    def __init__(self, metrics, **kwargs):
        super().__init__(**kwargs)
        self.metrics = metrics

    def __call__(self, samples):
        return [{m: v[m] for m in self.metrics} for v in super().__call__(samples)]


def test_default_metrics_unchanged(files):
    """Without `metrics` every metric is asked and the record and journal look as before."""
    go(files)
    (record,) = (r for r in records(files) if r["step"] == "ragas")
    assert "metrics" not in record and "not_measured" not in record
    start = json.loads(journal(files).read_text().splitlines()[0])
    assert "metrics" not in start
    assert all(r[m] == "0.500000" for r in read(files["out_file"]) for m in RAGAS_METRICS)
    assert {r["nan_reasons"] for r in read(files["out_file"])} == {""}


def test_validated_by_default_refuses_a_subset():
    s = Sample("Q1", "C1", "q", "a", ("c",), "r")
    with pytest.raises(RuntimeError, match="returned the metrics"):
        validated(s, {m: (0.5, "") for m in ANSWER_ONLY})
    assert validated(s, {m: (0.5, "") for m in ANSWER_ONLY}, ANSWER_ONLY)


def test_subset_leaves_unmeasured_columns_empty_with_reason(files):
    scorer = SubsetScorer(
        ANSWER_ONLY, override={("Q001", "C2"): {"faithfulness": (None, "no statements")}}
    )
    go(files, scorer, main=False, metrics=ANSWER_ONLY)
    rows = read(files["out_file"])
    assert list(rows[0]) == RAGAS_HEADER  # the format holds: all four columns
    for row in rows:
        assert row["context_precision"] == row["context_recall"] == ""
        assert row["response_relevancy"] == "0.500000"
    q1c2 = next(r for r in rows if (r["question_id"], r["strategy"]) == ("Q001", "C2"))
    assert q1c2["nan_reasons"] == (
        f"faithfulness: no statements; context_precision: {NOT_MEASURED}; "
        f"context_recall: {NOT_MEASURED}"
    )
    other = next(r for r in rows if (r["question_id"], r["strategy"]) == ("Q002", "C1"))
    assert other["nan_reasons"] == (
        f"context_precision: {NOT_MEASURED}; context_recall: {NOT_MEASURED}"
    )
    (record,) = (r for r in records(files) if r["step"] == "ragas")
    assert record["metrics"] == list(ANSWER_ONLY)
    assert record["not_measured"] == ["context_precision", "context_recall"]
    assert record["nan_counts"] == {m: int(m == "faithfulness") for m in RAGAS_METRICS}
    start = json.loads(journal(files).read_text().splitlines()[0])
    assert start["metrics"] == list(ANSWER_ONLY)


def test_subset_refuses_a_scorer_that_measures_more(files):
    with pytest.raises(RuntimeError, match="returned the metrics"):
        go(files, FakeScorer(), main=False, metrics=ANSWER_ONLY)
    assert not files["out_file"].exists()


@pytest.mark.parametrize(
    "metrics", [(), ("faithfulness", "bleu"), ("context_recall", "faithfulness")]
)
def test_unknown_empty_or_reordered_subset_is_refused(files, metrics):
    scorer = FakeScorer()
    with pytest.raises(ValueError, match="metrics"):
        go(files, scorer, main=False, metrics=metrics)
    assert scorer.calls == []


def test_a_journal_of_another_metric_set_is_never_continued(files):
    with pytest.raises(ConnectionError):
        go(files, FailOnCall(1), main=False, metrics=ANSWER_ONLY)
    with pytest.raises(RuntimeError, match="move it aside deliberately"):
        go(files, main=False, record=False)


def main_answers_record(files, outputs=None):
    """The record of a set holding copied answers (explore_main_answers): questions, ground
    truth and chunks in, answers and ranking out."""
    log(
        files,
        "explore_main_answers",
        inputs=[
            files["questions_file"],
            files["ground_truth_file"],
            *files["chunk_files"].values(),
        ],
        outputs=outputs or [files["answers_file"], files["results_file"]],
    )


def test_answers_step_accepts_the_copied_answers_record(files):
    main_answers_record(files)
    log(files, "explore_scores", outputs=[files["scores_file"]])
    count = run(
        SubsetScorer(RAGAS_METRICS),
        reporting_recorder(),
        FakeCreated(),
        files,
        False,
        answers_step="explore_main_answers",
        scored_step="explore_scores",
    )
    assert count == len(QUESTIONS) * 3


@pytest.mark.parametrize("stale", ["answers_file", "results_file"])
def test_answers_step_refuses_files_changed_since_its_record(files, stale):
    main_answers_record(files)
    log(files, "explore_scores", outputs=[files["scores_file"]])
    with files[stale].open("a", encoding="utf-8") as f:
        f.write("Q002,C1,late,C1_D001_0001,1,1\n")
    scorer = FakeScorer()
    with pytest.raises(RuntimeError, match="explore_main_answers"):
        run(scorer, reporting_recorder(), FakeCreated(), files, False,
            answers_step="explore_main_answers", scored_step="explore_scores")  # fmt: skip
    assert scorer.calls == []


def test_answers_step_still_needs_a_generate_record_by_default(files):
    main_answers_record(files)
    scorer = FakeScorer()
    with pytest.raises(RuntimeError, match="no generate run"):
        run(scorer, reporting_recorder(), FakeCreated(), files, False)
    assert scorer.calls == []


def test_scored_step_is_required_instead_of_the_pilot_note(files, capsys):
    record_upstream(files, summarise=False)
    scorer = FakeScorer()
    with pytest.raises(RuntimeError, match="no explore_scores run"):
        run(scorer, reporting_recorder(), FakeCreated(), files, False, scored_step="explore_scores")
    log(files, "explore_scores", outputs=[files["scores_file"]])
    files["scores_file"].write_text("a\n2\n", encoding="utf-8")  # changed after the record
    with pytest.raises(RuntimeError, match="explore_scores"):
        run(scorer, reporting_recorder(), FakeCreated(), files, False, scored_step="explore_scores")
    assert scorer.calls == []
    log(files, "explore_scores", outputs=[files["scores_file"]])
    extra = {"condition": "luna-k1", "label": "explorativ"}
    run(FakeScorer(), reporting_recorder(), FakeCreated(), files, False,
        scored_step="explore_scores", extra=extra)  # fmt: skip
    assert "note" not in capsys.readouterr().out
    (record,) = (r for r in records(files) if r["step"] == "ragas")
    assert files["scores_file"].name in record["inputs_sha256"]  # checked, so hashed
    assert record["condition"] == "luna-k1" and record["label"] == "explorativ"


def test_extra_is_refused_on_the_main_run(files, monkeypatch):
    freeze_catalogue(files, monkeypatch)
    scorer = FakeScorer()
    with pytest.raises(RuntimeError, match="exploratory sets only"):
        go(files, scorer, extra={"condition": "x"})
    assert scorer.calls == []


@pytest.mark.parametrize("key", ["judge_model", "seed", "ragas_version", "git_commit", "date"])
def test_extra_may_not_shadow_settings_or_environment(files, key):
    scorer = FakeScorer()
    with pytest.raises(ValueError, match=key):
        go(files, scorer, main=False, extra={key: "other"})
    assert scorer.calls == []
