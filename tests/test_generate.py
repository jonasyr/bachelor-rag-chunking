import csv
import dataclasses
import json
from pathlib import Path

import pytest

import freeze
from config import (
    CONTROL_STRATEGIES,
    LLM_MODEL,
    LLM_PRICE_INPUT_PER_MTOK,
    LLM_PRICE_OUTPUT_PER_MTOK,
    LLM_REASONING_EFFORT,
    LLM_SEED,
    LLM_TEMPERATURE,
    STRATEGY_IDS,
    TOP_K,
)
from generate import ANSWERS_HEADER, generate, pilot_paths
from llm_client import Completion
from prompt import closed_book_messages, context, messages
from retrieve import GROUND_TRUTH_HEADER, HEADER, QUESTIONS_HEADER
from run_log import sha256_of

STRATEGIES = list(STRATEGY_IDS)
EXPERIMENT = ",".join(STRATEGIES)  # strategy field of an experiment run record
QUESTIONS = {"Q001": "How do props work?", "Q002": "What is {{ msg }}?"}


class FakeCompleter:
    """Answers from the prompt it got; records every request (no network)."""

    def __init__(self, models=None, finish_reason="stop", text="Answer.", fingerprints=None):
        self.calls: list[list[dict]] = []
        self.models = models or {}  # call number -> reported model
        self.fingerprints = fingerprints or {}  # call number -> reported fingerprint
        self.finish_reason = finish_reason
        self.text = text

    def __call__(self, prompt: list[dict]) -> Completion:
        self.calls.append(prompt)
        number = len(self.calls)
        return Completion(
            text=f"{self.text} #{number}",
            model=self.models.get(number, "gpt-6-luna-2026-05-18"),
            finish_reason=self.finish_reason,
            prompt_tokens=1000 + number,
            completion_tokens=100 + number,
            system_fingerprint=self.fingerprints.get(number, "fp_a"),
        )


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    return path


class CutOffAt(FakeCompleter):
    def __init__(self, number):
        super().__init__()
        self.number = number

    def __call__(self, prompt):
        answer = super().__call__(prompt)
        if len(self.calls) == self.number:
            return dataclasses.replace(answer, finish_reason="length")
        return answer


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def chunk_id(key, number):
    return f"{key}_D001_{number:04d}"


def result_rows(strategies=STRATEGIES, qids=("Q002", "Q001")):
    """Top-k per question and strategy; rank r holds chunk number TOP_K + 1 - r (reverse order)."""
    return [
        [q, s, rank, chunk_id(s, TOP_K + 1 - rank), "0.500000", 0]
        for q in qids
        for s in strategies
        for rank in range(1, TOP_K + 1)
    ]


def make_files(tmp_path):
    """The inputs of one generation run below `tmp_path` (also used by other test modules)."""

    def empty(name):
        (tmp_path / name).write_text("", encoding="utf-8")
        return tmp_path / name

    chunk_files = {}
    for key in [*STRATEGY_IDS, *CONTROL_STRATEGIES]:
        strategy = STRATEGY_IDS.get(key) or CONTROL_STRATEGIES[key]
        chunk_files[key] = tmp_path / f"chunks_{key.lower()}.jsonl"
        chunk_files[key].write_text(
            "".join(
                json.dumps(
                    {"chunk_id": chunk_id(key, n), "strategy": strategy, "text": f"{key} text {n}"}
                )
                + "\n"
                for n in range(1, TOP_K + 1)
            ),
            encoding="utf-8",
        )
    return {
        "results_file": write_csv(tmp_path / "retrieved_results.csv", HEADER, result_rows()),
        "questions_file": write_csv(
            tmp_path / "questions.csv",
            QUESTIONS_HEADER,
            [[q, text, "factual", "single", ""] for q, text in QUESTIONS.items()],
        ),
        "ground_truth_file": write_csv(
            tmp_path / "ground_truth.csv",
            GROUND_TRUTH_HEADER,
            [[q, "Ref.", "D001", "D001#a"] for q in QUESTIONS],
        ),
        "sections_file": empty("sections.jsonl"),
        "documents_file": empty("documents.jsonl"),
        "freeze_file": tmp_path / "catalogue_freeze.json",
        "chunk_files": {key: chunk_files[key] for key in STRATEGY_IDS},
        "out_file": tmp_path / "generated_answers.csv",
        "control_file": tmp_path / "generated_answers_control.csv",
        "runs_file": tmp_path / "runs.jsonl",
        "retrieval_runs_file": tmp_path / "retrieval_runs.jsonl",
        "control_chunk_file": chunk_files["K1"],
    }


@pytest.fixture
def files(tmp_path):
    return make_files(tmp_path)


def record_retrieval(files, strategy=EXPERIMENT, outputs=True, **changed):
    """A retrieve record as retrieve.py writes it, over the current files unless `changed`."""
    inputs = [files["questions_file"], files["ground_truth_file"], *files["chunk_files"].values()]
    record = {
        "step": "retrieve",
        "strategy": strategy,
        "inputs_sha256": {f.name: sha256_of(f) for f in inputs} | changed,
    }
    if outputs:
        record["outputs_sha256"] = {
            files["results_file"].name: sha256_of(files["results_file"])
        } | changed
    with files["retrieval_runs_file"].open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


CREATED = 1789406102  # 2026-09-14T17:15:02Z, the creation time the API reported for gpt-6-luna


class FakeCreated:
    """Creation times of the pinned model, one per lookup (no network)."""

    def __init__(self, *values):
        self.values = list(values) or [CREATED, CREATED]
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return self.values[min(self.calls, len(self.values)) - 1]


def run(files, completer=None, record=True, created=None, **overrides):
    """Generate; first log a retrieval run over the current files unless `record` is False.
    Never reaches the API: completer and model lookup are always fakes."""
    if record:
        record_retrieval(files)
    args = {k: v for k, v in files.items() if k != "control_chunk_file"} | overrides
    return generate(completer or FakeCompleter(), model_created=created or FakeCreated(), **args)


def journal(files):
    return files["out_file"].with_name("generation_journal.jsonl")


def journal_entries(files):
    return [json.loads(line) for line in journal(files).read_text().splitlines()]


def runs(files):
    return [json.loads(line) for line in files["runs_file"].read_text().splitlines()]


def test_writes_one_answer_per_question_and_strategy(files):
    assert run(files) == len(QUESTIONS) * len(STRATEGIES)
    rows = read(files["out_file"])
    assert list(rows[0]) == ANSWERS_HEADER
    assert [(r["question_id"], r["strategy"]) for r in rows] == [
        (q, s) for q in sorted(QUESTIONS) for s in STRATEGIES
    ]


def test_prompt_holds_the_top_k_in_rank_order(files):
    completer = FakeCompleter()
    run(files, completer)
    chunks = {
        chunk_id(s, n): {"text": f"{s} text {n}"} for s in STRATEGIES for n in range(1, TOP_K + 1)
    }
    ranked = [chunk_id("C1", TOP_K + 1 - rank) for rank in range(1, TOP_K + 1)]
    assert completer.calls[0] == messages(QUESTIONS["Q001"], context(ranked, chunks))


def test_sources_and_tokens_come_from_retrieval_and_api(files):
    run(files)
    first = read(files["out_file"])[0]
    assert first["sources"] == ";".join(
        chunk_id("C1", TOP_K + 1 - rank) for rank in range(1, TOP_K + 1)
    )
    assert first["answer"] == "Answer. #1"
    assert (first["prompt_tokens"], first["completion_tokens"]) == ("1001", "101")


def test_answer_text_is_stored_verbatim(files):
    run(files, FakeCompleter(text='  Line one,\n"quoted"\n'))
    assert read(files["out_file"])[0]["answer"] == '  Line one,\n"quoted"\n #1'


def test_run_log_records_versions_inputs_and_cost(files):
    run(files)
    (record,) = runs(files)
    count = len(QUESTIONS) * len(STRATEGIES)
    calls = count + len(QUESTIONS)  # C1-C3, then K0 (ADR 0041)
    prompt_tokens = sum(1000 + n for n in range(1, calls + 1))
    completion_tokens = sum(100 + n for n in range(1, calls + 1))
    assert record["step"] == "generate"
    assert record["model"] == LLM_MODEL
    assert record["model_reported"] == "gpt-6-luna-2026-05-18"
    assert record["system_fingerprint"] == "fp_a"
    assert record["temperature"] == LLM_TEMPERATURE
    assert record["reasoning_effort"] == LLM_REASONING_EFFORT
    assert record["seed"] == LLM_SEED
    assert record["strategy"] == ",".join(STRATEGIES)
    assert record["answers"] == count
    assert record["openai_sdk"]
    assert set(record["inputs_sha256"]) == {
        "retrieved_results.csv",
        "questions.csv",
        "ground_truth.csv",
        *(f"chunks_{s.lower()}.jsonl" for s in STRATEGIES),
    }
    assert (record["prompt_tokens"], record["completion_tokens"]) == (
        prompt_tokens,
        completion_tokens,
    )
    expected = (
        prompt_tokens * LLM_PRICE_INPUT_PER_MTOK + completion_tokens * LLM_PRICE_OUTPUT_PER_MTOK
    ) / 1_000_000
    assert record["cost_usd"] == pytest.approx(expected)
    assert sum(s["cost_usd"] for s in record["by_strategy"].values()) == pytest.approx(expected)
    assert record["by_strategy"]["C1"]["prompt_tokens"] == 1001 + 1004


def test_existing_answers_are_never_overwritten(files):
    files["out_file"].write_text("kept", encoding="utf-8")
    completer = FakeCompleter()
    with pytest.raises(FileExistsError, match="delete both answer files"):
        run(files, completer)
    assert completer.calls == []
    assert files["out_file"].read_text(encoding="utf-8") == "kept"


@pytest.mark.parametrize("reason", ["length", "content_filter"])
def test_answer_not_ended_by_stop_writes_nothing(files, reason):
    with pytest.raises(RuntimeError, match=reason):
        run(files, FakeCompleter(finish_reason=reason))
    assert not files["out_file"].exists()
    assert not files["runs_file"].exists()


def test_empty_answer_writes_nothing(files):
    class Empty(FakeCompleter):
        def __call__(self, prompt):
            result = super().__call__(prompt)
            return dataclasses.replace(result, text="  ")

    with pytest.raises(RuntimeError, match="empty"):
        run(files, Empty())
    assert not files["out_file"].exists()


def test_changed_model_behind_the_alias_writes_nothing(files):
    with pytest.raises(RuntimeError, match="gpt-6-luna-2026-07-01"):
        run(files, FakeCompleter(models={4: "gpt-6-luna-2026-07-01"}))
    assert not files["out_file"].exists()


def test_control_strategy_is_refused(files):
    rows = result_rows() + result_rows(strategies=["K1"])
    write_csv(files["results_file"], HEADER, rows)
    completer = FakeCompleter()
    with pytest.raises(ValueError, match="K1"):
        run(files, completer)
    assert completer.calls == []


def test_chunk_files_must_be_exactly_the_experiment(files):
    with pytest.raises(ValueError, match="chunk_files"):
        run(files, chunk_files={k: files["chunk_files"][k] for k in ("C1", "C2")})


def test_chunk_of_another_strategy_is_refused(files):
    rows = result_rows()
    rows[0][3] = chunk_id("C2", 1)  # C2 chunk in a C1 row
    write_csv(files["results_file"], HEADER, rows)
    completer = FakeCompleter()
    with pytest.raises(ValueError, match="unknown chunk"):
        run(files, completer)
    assert completer.calls == []


def test_missing_retrieval_rows_are_refused_before_any_call(files):
    write_csv(files["results_file"], HEADER, result_rows()[:-1])
    completer = FakeCompleter()
    with pytest.raises(ValueError, match="ranks"):
        run(files, completer)
    assert completer.calls == []


def test_main_catalogue_must_be_frozen(files, monkeypatch):
    monkeypatch.setattr(freeze, "QUESTIONS_FILE", files["questions_file"])
    monkeypatch.setattr(freeze, "GROUND_TRUTH_FILE", files["ground_truth_file"])
    completer = FakeCompleter()
    with pytest.raises(RuntimeError, match="not frozen"):
        run(files, completer)
    assert completer.calls == []


def test_run_log_records_the_checksum_of_the_answers(files):
    run(files)
    (record,) = runs(files)
    assert record["outputs_sha256"] == {
        "generated_answers.csv": sha256_of(files["out_file"]),
        "generated_answers_control.csv": sha256_of(files["control_file"]),
        "generation_journal.jsonl": sha256_of(journal(files)),
    }


def test_retrieval_without_a_run_record_is_refused(files):
    completer = FakeCompleter()
    with pytest.raises(RuntimeError, match="no retrieve run"):
        run(files, completer, record=False)
    assert completer.calls == []


@pytest.mark.parametrize("changed", ["chunks_c2.jsonl", "questions.csv", "ground_truth.csv"])
def test_retrieval_over_other_inputs_is_refused(files, changed):
    """The results were retrieved for other questions or chunk files than the current ones."""
    record_retrieval(files, **{changed: "0" * 64})
    completer = FakeCompleter()
    with pytest.raises(RuntimeError, match=changed):
        run(files, completer, record=False)
    assert completer.calls == []


def test_results_changed_after_their_retrieval_run_are_refused(files):
    record_retrieval(files)
    write_csv(files["results_file"], HEADER, result_rows(qids=("Q001", "Q002")))
    completer = FakeCompleter()
    with pytest.raises(RuntimeError, match="retrieved_results.csv"):
        run(files, completer, record=False)
    assert completer.calls == []


def test_only_the_latest_retrieval_run_counts(files):
    record_retrieval(files)
    record_retrieval(files, **{"chunks_c1.jsonl": "0" * 64})  # a later run over other chunks
    with pytest.raises(RuntimeError, match="chunks_c1.jsonl"):
        run(files, record=False)


def test_a_control_retrieval_run_is_not_the_experiment_run(files):
    record_retrieval(files)
    record_retrieval(files, strategy="K1", **{"chunks_c1.jsonl": "0" * 64})
    assert run(files, record=False) == len(QUESTIONS) * len(STRATEGIES)


def test_main_generation_needs_the_checksum_of_the_results(files):
    record_retrieval(files, outputs=False)
    completer = FakeCompleter()
    with pytest.raises(RuntimeError, match="retrieved_results.csv"):
        run(files, completer, record=False)
    assert completer.calls == []


def test_pilot_retrieval_from_before_output_checksums_is_checked_on_its_inputs(files):
    """Pilot records written before 17.10.2026 have no outputs_sha256."""
    record_retrieval(files, outputs=False)
    assert run(files, record=False, legacy_retrieval=True) == len(QUESTIONS) * len(STRATEGIES)
    record_retrieval(files, outputs=False, **{"questions.csv": "0" * 64})
    files["out_file"].unlink()
    files["control_file"].unlink()
    with pytest.raises(RuntimeError, match="questions.csv"):
        run(files, record=False, legacy_retrieval=True)


def test_pilot_paths_accept_legacy_retrieval_records(tmp_path):
    assert pilot_paths(tmp_path)["legacy_retrieval"] is True


def test_changed_backend_fingerprint_writes_nothing(files):
    with pytest.raises(RuntimeError, match="fp_b"):
        run(files, FakeCompleter(fingerprints={3: "fp_b"}))
    assert not files["out_file"].exists()
    assert not files["runs_file"].exists()


def test_missing_fingerprints_do_not_stop_the_run(files):
    """The API may omit the fingerprint; only two different reported values count as a change."""
    count = len(QUESTIONS) * len(STRATEGIES)
    calls = count + len(QUESTIONS)  # C1-C3, then K0
    completer = FakeCompleter(fingerprints=dict.fromkeys(range(1, calls + 1), None))
    assert run(files, completer) == count
    assert runs(files)[0]["system_fingerprint"] is None


def test_run_log_records_when_the_model_was_created(files):
    run(files)
    assert runs(files)[0]["model_created"] == "2026-09-14T17:15:02+00:00"


def test_model_changed_during_the_run_writes_nothing(files):
    """The alias pointed to a newer model object at the end of the run than at its start."""
    with pytest.raises(RuntimeError, match="2026-09-14T17:15:02.*2026-10-17"):
        run(files, created=FakeCreated(CREATED, 1792195200))
    assert not files["out_file"].exists()
    assert not files["runs_file"].exists()


def test_model_is_looked_up_only_after_the_local_checks(files):
    files["out_file"].write_text("kept", encoding="utf-8")
    created = FakeCreated()
    with pytest.raises(FileExistsError):
        run(files, created=created)
    assert created.calls == 0


def test_model_is_looked_up_before_the_first_answer_and_after_the_last(files):
    created = FakeCreated()
    run(files, created=created)
    assert created.calls == 2


def test_k0_answers_come_without_excerpts_in_the_same_run(files):
    completer = FakeCompleter()
    run(files, completer)
    n = len(QUESTIONS) * len(STRATEGIES)
    assert completer.calls[n:] == [closed_book_messages(QUESTIONS[q]) for q in sorted(QUESTIONS)]
    rows = read(files["control_file"])
    assert list(rows[0]) == ANSWERS_HEADER
    assert [(r["question_id"], r["strategy"], r["sources"]) for r in rows] == [
        (q, "K0", "") for q in sorted(QUESTIONS)
    ]
    assert len(read(files["out_file"])) == n  # the experiment file holds C1-C3 only


def test_the_run_record_has_k0_tokens_and_both_hashes(files):
    run(files)
    (record,) = runs(files)
    assert record["strategy"] == EXPERIMENT and record["control_answers"] == len(QUESTIONS)
    assert set(record["by_strategy"]) == {*STRATEGIES, "K0"}
    assert record["outputs_sha256"] == {
        files["out_file"].name: sha256_of(files["out_file"]),
        files["control_file"].name: sha256_of(files["control_file"]),
        "generation_journal.jsonl": sha256_of(journal(files)),
    }
    k0 = record["by_strategy"]["K0"]
    n = len(QUESTIONS) * len(STRATEGIES)
    assert k0["prompt_tokens"] == sum(1000 + i for i in range(n + 1, n + len(QUESTIONS) + 1))


def test_a_cut_off_k0_answer_writes_neither_file(files):
    last = len(QUESTIONS) * (len(STRATEGIES) + 1)
    with pytest.raises(RuntimeError, match="K0"):
        run(files, CutOffAt(last))
    assert not files["out_file"].exists() and not files["control_file"].exists()


def test_an_existing_control_file_is_never_overwritten(files):
    files["control_file"].write_text("kept\n", encoding="utf-8")
    with pytest.raises(FileExistsError, match="generated_answers_control.csv"):
        run(files)
    assert files["control_file"].read_text(encoding="utf-8") == "kept\n"
    assert not files["out_file"].exists()


def test_pilot_paths_include_the_control_file(tmp_path):
    assert pilot_paths(tmp_path)["control_file"] == tmp_path / "generated_answers_control.csv"


class FailAt(FakeCompleter):
    """Raises at call `number`, as a network error after the SDK retries would."""

    def __init__(self, number):
        super().__init__()
        self.number = number

    def __call__(self, prompt):
        if len(self.calls) + 1 == self.number:
            self.calls.append(prompt)
            raise ConnectionError("network down")
        return super().__call__(prompt)


def test_every_answer_is_journaled_with_the_whole_response(files):
    run(files)
    entries = journal_entries(files)
    assert entries[0]["kind"] == "start" and entries[1]["kind"] == "session"
    items = [e for e in entries if e["kind"] == "item"]
    assert len(items) == len(QUESTIONS) * (len(STRATEGIES) + 1)
    assert items[0]["question_id"] == "Q001" and items[0]["strategy"] == "C1"
    assert items[0]["text"] == "Answer. #1" and "response" in items[0]


def test_a_stopped_run_writes_no_answers_and_journals_the_abort(files):
    with pytest.raises(ConnectionError):
        run(files, FailAt(4))
    assert not files["out_file"].exists() and not files["control_file"].exists()
    entries = journal_entries(files)
    assert [e["kind"] for e in entries][-1] == "abort"
    assert entries[-1]["answers_received"] == 3 and "network down" in entries[-1]["error"]
    assert not files["runs_file"].exists() or "generate" not in files["runs_file"].read_text()


def test_a_restart_continues_from_the_journal_without_asking_again(files):
    with pytest.raises(ConnectionError):
        run(files, FailAt(4))
    second = FakeCompleter()
    run(files, second, record=False)
    total = len(QUESTIONS) * (len(STRATEGIES) + 1)
    assert len(second.calls) == total - 3  # the three paid answers are reused
    rows = read(files["out_file"])
    assert [r["answer"] for r in rows[:3]] == ["Answer. #1", "Answer. #2", "Answer. #3"]
    (record,) = (r for r in runs(files) if r["step"] == "generate")
    assert record["sessions"] == 2 and record["aborts"] == 1
    assert record["answers"] == len(QUESTIONS) * len(STRATEGIES)
    sessions = [e for e in journal_entries(files) if e["kind"] == "session"]
    assert all("git_commit" in s and "python" in s for s in sessions)
    assert record["session_commits"] == [sessions[0]["git_commit"]]


def test_record_lists_every_commit_a_continued_run_ran_on(files, monkeypatch):
    import generate as generate_module

    monkeypatch.setattr(generate_module, "environment", lambda: {"git_commit": "aaa"})
    with pytest.raises(ConnectionError):
        run(files, FailAt(2))
    monkeypatch.setattr(generate_module, "environment", lambda: {"git_commit": "bbb"})
    run(files, FakeCompleter(), record=False)
    record = next(r for r in runs(files) if r["step"] == "generate")
    assert record["session_commits"] == ["aaa", "bbb"]


def test_answers_lost_after_writing_come_back_from_the_journal_without_api(files):
    run(files)
    first = read(files["out_file"])
    files["out_file"].unlink()
    files["control_file"].unlink()
    again = FakeCompleter(text="Other")
    run(files, again, record=False)
    assert again.calls == [] and read(files["out_file"]) == first


def test_a_journal_of_other_inputs_is_never_continued(files):
    with pytest.raises(ConnectionError):
        run(files, FailAt(2))
    rows = read(files["questions_file"])
    rows[0]["question"] = "Changed?"
    write_csv(files["questions_file"], list(rows[0]), [list(r.values()) for r in rows])
    with pytest.raises(RuntimeError, match="move it aside deliberately"):
        run(files, FakeCompleter())


def test_a_cut_off_answer_stays_journaled_and_stops_every_restart(files):
    with pytest.raises(RuntimeError, match="finish_reason"):
        run(files, CutOffAt(2))
    again = FakeCompleter()
    with pytest.raises(RuntimeError, match="finish_reason"):
        run(files, again, record=False)
    assert len(again.calls) == 0  # the journaled cut-off answer is checked again, not re-asked


def test_record_holds_code_environment_and_prompt_checksum(files):
    run(files)
    (record,) = runs(files)
    for key in ("git_commit", "git_dirty", "python", "uv_lock_sha256", "prompts_sha256"):
        assert key in record
    assert record["by_strategy"]["C1"]["reasoning_tokens"] == 0


DEFAULTS_FIXTURE = Path(__file__).parent / "fixtures" / "generate_defaults.json"
VOLATILE = ("time", "date", "openai_sdk")  # clock and installed SDK, not settings


def default_run_snapshot(files, monkeypatch) -> dict:
    """Journal start header, first journal item and run record of a default run, with the clock,
    the SDK version and the environment masked (they vary by machine, never by settings)."""
    import generate as generate_module
    import run_log

    env = {"git_commit": "c0ffee", "git_dirty": False, "python": "3.x", "uv_lock_sha256": "u"}
    monkeypatch.setattr(generate_module, "environment", lambda: env)
    monkeypatch.setattr(run_log, "environment", lambda: env)
    run(files)

    def mask(entry):
        return {k: ("<masked>" if k in VOLATILE else v) for k, v in entry.items()}

    entries = journal_entries(files)
    record = mask(runs(files)[0])
    # the journal's checksum covers its timestamps; its entries are compared one by one instead
    record["outputs_sha256"] = record["outputs_sha256"] | {journal(files).name: "<masked>"}
    return {
        "journal_start": mask(entries[0]),
        "journal": [mask(e) for e in entries],
        "run_record": record,
        "answers_sha256": sha256_of(files["out_file"]),
        "control_sha256": sha256_of(files["control_file"]),
    }


def test_defaults_unchanged(files, monkeypatch):
    """A run with default arguments writes exactly the journal header, journal items and run
    record recorded before the exploratory parameters were added (key order included)."""
    expected = json.loads(DEFAULTS_FIXTURE.read_text(encoding="utf-8"))
    actual = json.loads(json.dumps(default_run_snapshot(files, monkeypatch)))
    assert actual == expected
    for part in ("journal_start", "run_record"):
        assert list(actual[part]) == list(expected[part])


# ---------------------------------------------------------------------------
# Exploratory parameters (ADR 0052): additive, defaults above unchanged
# ---------------------------------------------------------------------------


WEAK = {"model": "weak-model", "reasoning_effort": None, "strict_fingerprint": False}


class KwargsCompleter(FakeCompleter):
    """Also records the keyword arguments of every call (the settings generate passes)."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.kwargs: list[dict] = []

    def __call__(self, prompt, **kwargs):
        self.kwargs.append(kwargs)
        return super().__call__(prompt)


def prefix_results(files, k):
    """Keep only the rows of rank 1..k in the results file (an exploratory prefix set)."""
    rows = [r for r in read(files["results_file"]) if int(r["rank"]) <= k]
    write_csv(files["results_file"], HEADER, [list(r.values()) for r in rows])


def test_default_run_passes_no_settings_to_the_completer(files):
    completer = KwargsCompleter()
    run(files, completer)
    assert completer.kwargs and all(kw == {} for kw in completer.kwargs)


def test_chosen_model_is_sent_and_recorded(files):
    completer = KwargsCompleter()
    run(
        files,
        completer,
        model="weak-model",
        reasoning_effort=None,
        seed=7,
        price=(1.0, 2.0),
        strict_fingerprint=False,
    )
    assert all(
        kw == {"model": "weak-model", "reasoning_effort": None, "seed": 7}
        for kw in completer.kwargs
    )
    start = journal_entries(files)[0]
    (record,) = runs(files)
    for entry in (start, record):
        assert (entry["model"], entry["reasoning_effort"], entry["seed"]) == ("weak-model", None, 7)
        assert entry["temperature"] == LLM_TEMPERATURE
    expected = (record["prompt_tokens"] * 1.0 + record["completion_tokens"] * 2.0) / 1_000_000
    assert record["cost_usd"] == pytest.approx(expected)
    assert record["price_per_mtok"] == [1.0, 2.0]
    assert sum(s["cost_usd"] for s in record["by_strategy"].values()) == pytest.approx(expected)


def test_fingerprint_change_recorded_when_not_strict(files):
    run(files, KwargsCompleter(fingerprints={3: "fp_b"}), **WEAK)
    calls = len(QUESTIONS) * (len(STRATEGIES) + 1)
    assert len(read(files["out_file"])) == len(QUESTIONS) * len(STRATEGIES)
    (record,) = runs(files)
    assert record["system_fingerprints"] == {"fp_a": calls - 1, "fp_b": 1}
    assert record["system_fingerprint"] is None  # no single backend configuration
    assert record["strict_fingerprint"] is False


def test_fingerprint_change_stops_when_strict(files):
    with pytest.raises(RuntimeError, match="system_fingerprint"):
        run(files, FakeCompleter(fingerprints={3: "fp_b"}))
    assert not files["out_file"].exists() and not files["control_file"].exists()


def test_not_strict_still_stops_on_another_model(files):
    with pytest.raises(RuntimeError, match="models"):
        run(files, KwargsCompleter(models={2: "other"}), **WEAK)


def test_not_strict_is_refused_for_the_answer_model(files):
    """Only the weak model may change its fingerprint; LLM_MODEL always stops (ADR 0033)."""
    completer = FakeCompleter()
    with pytest.raises(ValueError, match="strict_fingerprint"):
        run(files, completer, strict_fingerprint=False)
    assert completer.calls == []


@pytest.mark.parametrize("log", ["runs_file", "retrieval_runs_file"])
def test_exploratory_run_never_logs_into_the_main_run_logs(files, log):
    import config

    main = {
        "runs_file": config.GENERATION_RUNS_FILE,
        "retrieval_runs_file": config.EMBEDDING_RUNS_FILE,
    }
    completer = FakeCompleter()
    with pytest.raises(ValueError, match="main run log"):
        run(files, completer, k=1, **{log: main[log]})
    assert completer.calls == []


def test_prefix_set_needs_its_k(files):
    prefix_results(files, 1)
    with pytest.raises(ValueError, match=f"ranks 1-{TOP_K}"):
        run(files)  # the default k stays TOP_K: a prefix set never passes by accident
    files["runs_file"].unlink(missing_ok=True)
    completer = FakeCompleter()
    run(files, completer, record=False, k=1)
    assert all(len(r["sources"].split(";")) == 1 for r in read(files["out_file"]))
    chunks = {chunk_id("C1", TOP_K): {"text": f"C1 text {TOP_K}"}}
    assert completer.calls[0] == messages(
        QUESTIONS["Q001"], context([chunk_id("C1", TOP_K)], chunks)
    )
    assert runs(files)[0]["top_k"] == 1


def test_ranked_results_k_parameter(files):
    from evaluate_retrieval import ranked_results

    prefix_results(files, 3)
    chunks = {
        c["chunk_id"]: c
        for f in files["chunk_files"].values()
        for c in map(json.loads, f.read_text().splitlines())
    }
    grouped = ranked_results(files["results_file"], list(QUESTIONS), STRATEGIES, chunks, k=3)
    assert all(len(g) == 3 for g in grouped.values())
    with pytest.raises(ValueError, match=f"ranks 1-{TOP_K}"):
        ranked_results(files["results_file"], list(QUESTIONS), STRATEGIES, chunks)


def test_retrieval_step_names_the_record_to_check(files):
    record_retrieval(files)
    lines = files["retrieval_runs_file"].read_text().replace('"retrieve"', '"explore_prefix"')
    files["retrieval_runs_file"].write_text(lines)
    with pytest.raises(RuntimeError, match="has no retrieve run"):
        run(files, record=False)
    run(files, record=False, retrieval_step="explore_prefix")
    assert runs(files)[0]["retrieval_step"] == "explore_prefix"


def test_without_control_no_k0(files):
    completer = FakeCompleter()
    run(files, completer, with_control=False)
    assert len(completer.calls) == len(QUESTIONS) * len(STRATEGIES)
    assert not files["control_file"].exists()
    (record,) = runs(files)
    assert record["control_answers"] == 0
    assert set(record["by_strategy"]) == set(STRATEGIES)
    assert set(record["outputs_sha256"]) == {"generated_answers.csv", "generation_journal.jsonl"}


def test_model_change_message_names_the_chosen_model(files):
    with pytest.raises(RuntimeError, match="the model behind weak-model changed"):
        run(
            files,
            KwargsCompleter(),
            created=FakeCreated(CREATED, CREATED + 1),
            model="weak-model",
            reasoning_effort=None,
        )


@pytest.mark.parametrize(
    "changed",
    [
        {"k": 1},
        {"model": "weak-model"},
        {"reasoning_effort": None},
        {"seed": 1},
        {"price": (1.0, 2.0)},
        {"retrieval_step": "explore_prefix"},
        {"with_control": False},
        {"strict_fingerprint": False},
    ],
)
def test_main_answers_only_with_the_pinned_settings(files, changed):
    """The main answer file is written only with the defaults (TOP_K, LLM_MODEL, ... ADR 0033)."""
    import config

    completer = FakeCompleter()
    with pytest.raises(ValueError, match="main answer file"):
        run(files, completer, out_file=config.GENERATED_ANSWERS_FILE, **changed)
    assert completer.calls == []
