import json

import pytest

import analysis_data
from analysis_data import load
from atomic_csv import read_csv, write_csv
from config import STRATEGY_IDS
from control_k0 import CONTROL_SCORES_HEADER
from evaluate_answers import SCORES_HEADER
from evaluate_retrieval import SCORES_HEADER as RETRIEVAL_HEADER
from retrieve import GROUND_TRUTH_HEADER, QUESTIONS_HEADER
from run_log import append_step_run

QIDS = ["Q001", "Q002"]
STRATEGIES = list(STRATEGY_IDS)


def retrieval_rows(strategies, qids=QIDS):
    return [
        {"question_id": q, "strategy": s, "rule": rule, "hit": "1", "reciprocal_rank": "0.5",
         "precision": "0.2", "recall": "1.0", "context_tokens": "900"}
        for q in qids for s in strategies for rule in ("main", "sensitivity")
    ]  # fmt: skip


@pytest.fixture
def paths(tmp_path):
    p = {
        "questions_file": tmp_path / "questions.csv",
        "ground_truth_file": tmp_path / "ground_truth.csv",
        "sections_file": tmp_path / "sections.jsonl",
        "documents_file": tmp_path / "documents.jsonl",
        "freeze_file": tmp_path / "catalogue_freeze.json",
        "retrieval_file": tmp_path / "retrieval_scores.csv",
        "retrieval_control_file": tmp_path / "retrieval_scores_control.csv",
        "scores_file": tmp_path / "scores.csv",
        "scores_control_file": tmp_path / "scores_control.csv",
        "retrieval_runs_file": tmp_path / "runs.jsonl",
        "generation_runs_file": tmp_path / "runs.jsonl",
        "embedding_runs_file": tmp_path / "embedding_runs.jsonl",
        "chunk_files": {},
        "closed_book_file": None,
        "retrieval_inputs": {",".join(STRATEGIES): [tmp_path / "retrieved_results.csv"],
                             "K1": [tmp_path / "retrieved_results_control.csv"]},
        "scores_inputs": [tmp_path / "scoring_sheet.csv"],
        "scores_control_inputs": [tmp_path / "scoring_sheet_control.csv"],
        "answers_files": [tmp_path / "generated_answers.csv"],
    }  # fmt: skip
    write_csv(
        p["questions_file"],
        QUESTIONS_HEADER,
        [{"question_id": q, "question": f"{q}?", "type": "factual", "difficulty": "single",
          "notes": ""} for q in QIDS],
    )  # fmt: skip
    write_csv(
        p["ground_truth_file"],
        GROUND_TRUTH_HEADER,
        [{"question_id": q, "expected_answer": "A.", "relevant_doc_ids": "D001",
          "relevant_section_ids": "D001#a"} for q in QIDS],
    )  # fmt: skip
    p["sections_file"].write_text("", encoding="utf-8")
    p["documents_file"].write_text("", encoding="utf-8")
    write_csv(p["retrieval_file"], RETRIEVAL_HEADER, retrieval_rows(STRATEGIES))
    write_csv(p["retrieval_control_file"], RETRIEVAL_HEADER, retrieval_rows(["K1"]))
    write_csv(
        p["scores_file"],
        SCORES_HEADER,
        [{"question_id": q, "strategy": s, "correctness": "2", "completeness": "2",
          "groundedness": "2", "no_hallucination": "2", "clarity": "2", "total_score": "2.0"}
         for q in QIDS for s in STRATEGIES],
    )  # fmt: skip
    write_csv(
        p["scores_control_file"],
        CONTROL_SCORES_HEADER,
        [{"question_id": q, "strategy": "K0", "correctness": "1", "completeness": "0",
          "no_hallucination": "1", "clarity": "2", "total_score": "1.00"} for q in QIDS],
    )  # fmt: skip
    runs = p["retrieval_runs_file"]
    append_step_run("evaluate_retrieval", ",".join(STRATEGIES), [], [p["retrieval_file"]], runs)
    append_step_run("evaluate_retrieval", "K1", [], [p["retrieval_control_file"]], runs)
    append_step_run("summarise", ",".join(STRATEGIES), [], [p["scores_file"]], runs)
    append_step_run("summarise_control", "K0", [], [p["scores_control_file"]], runs)
    with runs.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"step": "generate", "strategy": ",".join(STRATEGIES),
                            "by_strategy": {"C1": {"prompt_tokens": 10, "completion_tokens": 2,
                                                   "cost_usd": 0.001}}}) + "\n")  # fmt: skip
    return p


def test_loads_a_complete_set(paths):
    data = load(paths, main=False)
    assert sorted(data.questions["question_id"]) == QIDS
    assert set(data.retrieval["strategy"]) == {*STRATEGIES, "K1"}
    assert len(data.scores) == len(QIDS) * len(STRATEGIES)
    assert data.scores_control is not None and data.generation["C1"]["cost_usd"] == 0.001
    assert data.verdicts is None and data.chunks is None and data.embedding is None
    assert any("closed-book" in n for n in data.notes)


def test_main_refuses_unfrozen_catalogue(paths, monkeypatch):
    import freeze

    monkeypatch.setattr(freeze, "QUESTIONS_FILE", paths["questions_file"])
    with pytest.raises(RuntimeError, match="not frozen"):
        load(paths, main=True)


def test_main_refuses_stale_scores(paths):
    paths["scores_file"].write_text(
        paths["scores_file"].read_text(encoding="utf-8").replace("2.0", "1.8", 1),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="scores.csv"):
        load(paths, main=False)


def test_incomplete_grid_is_refused(paths):
    rows = [
        r for r in retrieval_rows(STRATEGIES) if (r["question_id"], r["strategy"]) != ("Q002", "C2")
    ]
    write_csv(paths["retrieval_file"], RETRIEVAL_HEADER, rows)
    append_step_run(
        "evaluate_retrieval", ",".join(STRATEGIES), [], [paths["retrieval_file"]],
        paths["retrieval_runs_file"],
    )  # fmt: skip
    with pytest.raises(ValueError, match="Q002/C2"):
        load(paths, main=False)


def test_set_without_summarise_record_notes_it(paths, tmp_path):
    runs = paths["retrieval_runs_file"]
    kept = [
        line for line in runs.read_text(encoding="utf-8").splitlines() if '"summarise' not in line
    ]
    runs.write_text("\n".join(kept) + "\n", encoding="utf-8")
    data = load(paths, main=False)
    assert any("ohne Laufeintrag" in n for n in data.notes)
    with pytest.raises(RuntimeError, match="summarise"):
        load(paths, main=True, frozen_check=False)


def test_set_paths_use_the_shared_corpus(tmp_path):
    p = analysis_data.set_paths(tmp_path)
    assert p["scores_file"] == tmp_path / "scores.csv"
    assert p["closed_book_file"] is None
    assert p["embedding_runs_file"].name == "embedding_runs.jsonl"
    assert "K1" in p["chunk_files"]


def test_main_refuses_stale_inputs(paths):
    """scores.csv still matches its summarise record, but the sheet it was built from changed."""
    sheet = paths["scores_inputs"][0]
    sheet.write_text("code,correctness\nA1,2\n", encoding="utf-8")
    runs = paths["generation_runs_file"]
    append_step_run("summarise", ",".join(STRATEGIES), [sheet], [paths["scores_file"]], runs)
    load(paths, main=False)
    sheet.write_text("code,correctness\nA1,1\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="scoring_sheet.csv"):
        load(paths, main=False)


def test_costs_need_the_answers_of_the_latest_generate_run(paths):
    answers = paths["answers_files"][0]
    answers.write_text("question_id,strategy,answer\n", encoding="utf-8")
    runs = paths["generation_runs_file"]
    record = json.loads(runs.read_text(encoding="utf-8").splitlines()[-1])
    record["outputs_sha256"] = {answers.name: "0" * 64}
    with runs.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    with pytest.raises(RuntimeError, match="generated_answers.csv"):
        load(paths, main=False)


def test_set_pointing_at_main_catalogue_is_refused(paths, monkeypatch):
    """--set data/evaluation must not reach the pilot exceptions: it is the main catalogue."""
    import freeze

    monkeypatch.setattr(freeze, "QUESTIONS_FILE", paths["questions_file"])
    with pytest.raises(RuntimeError, match="not frozen"):
        load(paths, main=False)


# ---------------------------------------------------------------- RAGAS (ADR 0047)


def _ragas_rows(nan=False):
    rows = []
    for q in QIDS:
        for i, s in enumerate(STRATEGIES):
            rows.append({"question_id": q, "strategy": s, "faithfulness": f"0.{i + 5}00000",
                         "response_relevancy": "0.800000", "context_precision": "0.500000",
                         "context_recall": "" if nan and (q, s) == ("Q001", "C2") else "1.000000",
                         "nan_reasons": "context_recall: no reference" if nan and
                         (q, s) == ("Q001", "C2") else ""})  # fmt: skip
    return rows


def _with_ragas(paths, tmp_path, rows=None):
    from ragas_eval import RAGAS_HEADER

    paths["ragas_file"] = tmp_path / "ragas_scores.csv"
    paths["ragas_repeat_file"] = tmp_path / "ragas_scores_repeat.csv"
    source = tmp_path / "generated_answers.csv"
    source.write_text("question_id,strategy,answer\n", encoding="utf-8")
    paths["ragas_inputs"] = [source]
    write_csv(paths["ragas_file"], RAGAS_HEADER, rows or _ragas_rows())
    append_step_run(
        "ragas", ",".join(STRATEGIES), paths["ragas_inputs"], [paths["ragas_file"]],
        paths["generation_runs_file"],
    )  # fmt: skip
    return paths


def test_ragas_loaded_and_checked(paths, tmp_path):
    assert load(paths, main=False).ragas is None  # no keys: nothing to load
    paths["ragas_file"] = tmp_path / "ragas_scores.csv"
    paths["ragas_repeat_file"] = tmp_path / "ragas_scores_repeat.csv"
    data = load(paths, main=False)
    assert data.ragas is None and data.ragas_repeat is None
    assert any("ragas_scores.csv fehlt" in n for n in data.notes)
    _with_ragas(paths, tmp_path)
    data = load(paths, main=False)
    assert len(data.ragas) == len(QIDS) * len(STRATEGIES) and data.ragas_repeat is None
    paths["ragas_file"].write_text(
        paths["ragas_file"].read_text(encoding="utf-8").replace("0.500000", "0.400000", 1),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="ragas_scores.csv"):
        load(paths, main=False)  # stale: the record hashed another file


def test_missing_repeat_drops_only_the_stability(paths, tmp_path):
    """Without a second pilot run only the stability comparison is dropped, not RAGAS."""
    _with_ragas(paths, tmp_path)
    data = load(paths, main=False)
    repeat_notes = [n for n in data.notes if "ragas_scores_repeat.csv" in n]
    assert repeat_notes == ["ragas_scores_repeat.csv fehlt: Stabilitätsvergleich entfällt"]
    assert data.ragas is not None


def test_ragas_input_change_is_refused(paths, tmp_path):
    _with_ragas(paths, tmp_path)
    paths["ragas_inputs"][0].write_text(
        "question_id,strategy,answer\nQ001,C1,x\n", encoding="utf-8"
    )
    with pytest.raises(RuntimeError, match="generated_answers.csv"):
        load(paths, main=False)


def test_ragas_incomplete_grid_is_refused(paths, tmp_path):
    _with_ragas(paths, tmp_path, _ragas_rows()[:-1])
    with pytest.raises(ValueError, match="Q002/C3"):
        load(paths, main=False)


def _blinded(paths, tmp_path, answers):
    from evaluate_answers import KEY_HEADER
    from scoring_rules import CHECKS_HEADER

    paths["scoring_checks_file"] = tmp_path / "scoring_checks.csv"
    paths["scoring_key_file"] = tmp_path / "scoring_key.csv"
    codes = {(q, s): f"A{n:02d}" for n, (q, s) in enumerate(sorted(answers), 1)}
    # the codes are shuffled against the key order on purpose
    write_csv(
        paths["scoring_key_file"], KEY_HEADER,
        [{"code": c, "question_id": q, "strategy": s} for (q, s), c in codes.items()],
    )  # fmt: skip
    rows = []
    for key, value in reversed(list(answers.items())):
        row = dict.fromkeys(CHECKS_HEADER, "no")
        rows.append(row | {"code": codes[key], "rules_version": "1", "points": "covered",
                           "answers_question": value})  # fmt: skip
    write_csv(paths["scoring_checks_file"], CHECKS_HEADER, rows)


def test_answers_question_is_unblinded(paths, tmp_path):
    answers = {(q, s): "yes" for q in QIDS for s in STRATEGIES}
    answers[("Q002", "C3")] = "no"
    _blinded(paths, tmp_path, answers)
    data = load(paths, main=False)
    assert data.answers_question[("Q002", "C3")] == 0
    assert data.answers_question[("Q001", "C3")] == 1
    assert len(data.answers_question) == 6


def test_inconsistent_scoring_files_name_the_problem(paths, tmp_path):
    """A code missing from the key, or a value other than yes/no, stops with the file and the
    code instead of a bare KeyError."""
    from evaluate_answers import KEY_HEADER

    answers = {(q, s): "yes" for q in QIDS for s in STRATEGIES}
    _blinded(paths, tmp_path, answers)
    rows = read_csv(paths["scoring_key_file"], KEY_HEADER)
    write_csv(paths["scoring_key_file"], KEY_HEADER, rows[1:])
    with pytest.raises(
        ValueError, match=rf"scoring_checks.csv: code {rows[0]['code']} .*scoring_key.csv"
    ):
        load(paths, main=False)
    _blinded(paths, tmp_path, answers | {("Q001", "C1"): "maybe"})
    with pytest.raises(ValueError, match="answers_question 'maybe'"):
        load(paths, main=False)


def test_answers_question_absent_is_noted(paths, tmp_path):
    paths["scoring_checks_file"] = tmp_path / "scoring_checks.csv"
    paths["scoring_key_file"] = tmp_path / "scoring_key.csv"
    data = load(paths, main=False)
    assert data.answers_question is None
    assert any("answers_question" in n for n in data.notes)


def test_ragas_repeat_is_loaded_with_its_own_record(paths, tmp_path):
    from ragas_eval import RAGAS_HEADER

    _with_ragas(paths, tmp_path)
    write_csv(paths["ragas_repeat_file"], RAGAS_HEADER, _ragas_rows())
    append_step_run(
        "ragas_repeat", ",".join(STRATEGIES), paths["ragas_inputs"], [paths["ragas_repeat_file"]],
        paths["generation_runs_file"],
    )  # fmt: skip
    assert len(load(paths, main=False).ragas_repeat) == 6


# ---------------------------------------------------------------- second rating (ADR 0046)

R2_CODES = ["Q001-A", "Q001-B", "Q001-C", "Q002-A", "Q002-B", "Q002-C"]
R2_STRATEGY = ",".join(STRATEGIES)


def _checks_rows(**edits):
    from config import RUBRIC_RULES_VERSION

    base = {
        "rules_version": RUBRIC_RULES_VERSION, "points": "covered;missing", "declines": "no",
        "core_wrong": "no", "other_error": "no", "grounded": "all", "hallucination": "none",
        "answers_question": "yes", "direct": "yes", "wordy": "no",
    }  # fmt: skip
    return [{"code": c} | base | edits for c in R2_CODES]


def _sheet_rows():
    from config import RUBRIC_CRITERIA

    return [
        {"code": c, "question_id": c.split("-")[0], "notes": ""}
        | dict.fromkeys(RUBRIC_CRITERIA, "2")
        for c in R2_CODES
    ]


@pytest.fixture
def second(paths, tmp_path):
    """Jonas' own files and a closed R2 folder next to the main paths of the fixture."""
    from evaluate_answers import SHEET_HEADER
    from scoring_rules import CHECKS_HEADER, KEY_POINTS_HEADER

    items = [
        {"code": c, "question_id": c.split("-")[0], "answer": f"Answer {c}."} for c in R2_CODES
    ]
    points = [
        {"question_id": q, "point": str(i), "text": f"Point {q} {i}"} for q in QIDS for i in (1, 2)
    ]
    own = tmp_path / "own"
    own.mkdir()
    (own / "scoring_items.jsonl").write_text(
        "".join(json.dumps(i) + "\n" for i in items), encoding="utf-8"
    )
    write_csv(own / "key_points.csv", KEY_POINTS_HEADER, points)
    write_csv(own / "scoring_checks.csv", CHECKS_HEADER, _checks_rows())
    write_csv(own / "scoring_sheet.csv", SHEET_HEADER, _sheet_rows())
    r2 = tmp_path / "second_rater"
    r2.mkdir()
    (r2 / "scoring_items.jsonl").write_text(
        "".join(json.dumps(i) + "\n" for i in items), encoding="utf-8"
    )
    write_csv(r2 / "key_points.csv", KEY_POINTS_HEADER, points)  # re-serialised, not copied
    write_csv(r2 / "scoring_checks.csv", CHECKS_HEADER, _checks_rows(direct="no"))
    write_csv(r2 / "scoring_sheet.csv", SHEET_HEADER, _sheet_rows())
    append_step_run(
        "second_rater_close", R2_STRATEGY, [r2 / "scoring_items.jsonl", r2 / "key_points.csv"],
        [r2 / "scoring_checks.csv", r2 / "scoring_sheet.csv"], r2 / "runs.jsonl",
        extra={"rater": "R2"},
    )  # fmt: skip
    paths |= {
        "second_rater_dir": r2,
        "scoring_items_file": own / "scoring_items.jsonl",
        "scoring_sheet_file": own / "scoring_sheet.csv",
        "scoring_checks_file": own / "scoring_checks.csv",
        "key_points_file": own / "key_points.csv",
    }
    return paths


def test_analysis_loads_closed_second_rating(second):
    data = load(second, main=False)
    assert data.second_rating is not None
    assert len(data.second_rating["checks"]) == len(R2_CODES)
    assert len(data.second_rating["sheet"]) == len(R2_CODES)
    paired = data.second_rating["paired"]
    assert [p["code"] for p in paired] == R2_CODES
    assert paired[0]["checks"]["direct"] == ("yes", "no")
    assert not any("Zweitbewertung" in n for n in data.notes)


def test_analysis_without_r2_notes_it(paths, tmp_path):
    data = load(paths, main=False)
    assert data.second_rating is None
    assert any("Zweitbewertung fehlt oder ist nicht abgeschlossen" in n for n in data.notes)


def test_analysis_with_unclosed_r2_notes_it(second):
    (second["second_rater_dir"] / "runs.jsonl").unlink()
    data = load(second, main=False)
    assert data.second_rating is None
    assert any("nicht abgeschlossen" in n for n in data.notes)


def test_analysis_refuses_r2_changed_after_close(second):
    sheet = second["second_rater_dir"] / "scoring_sheet.csv"
    sheet.write_text(sheet.read_text(encoding="utf-8").replace("2", "1", 1), encoding="utf-8")
    with pytest.raises(RuntimeError, match="scoring_sheet.csv"):
        load(second, main=False)


def test_analysis_refuses_r2_checks_changed_after_close(second):
    checks = second["second_rater_dir"] / "scoring_checks.csv"
    checks.write_text(
        checks.read_text(encoding="utf-8").replace(",no,", ",yes,", 1), encoding="utf-8"
    )
    with pytest.raises(RuntimeError, match="scoring_checks.csv"):
        load(second, main=False)


def test_analysis_refuses_r2_with_other_items(second):
    # the close record covers the changed file, so only the comparison with Jonas' items catches it
    r2 = second["second_rater_dir"]
    items = r2 / "scoring_items.jsonl"
    items.write_text(
        items.read_text(encoding="utf-8").replace("Answer Q001-A", "Other"), encoding="utf-8"
    )
    runs = r2 / "runs.jsonl"
    runs.unlink()
    append_step_run(
        "second_rater_close", R2_STRATEGY, [items, r2 / "key_points.csv"],
        [r2 / "scoring_checks.csv", r2 / "scoring_sheet.csv"], runs, extra={"rater": "R2"},
    )  # fmt: skip
    with pytest.raises(ValueError, match="Q001-A"):
        load(second, main=False)


def test_analysis_refuses_r2_with_other_key_points(second):
    r2 = second["second_rater_dir"]
    kp = r2 / "key_points.csv"
    kp.write_text(
        kp.read_text(encoding="utf-8").replace("Point Q001 1", "Changed"), encoding="utf-8"
    )
    runs = r2 / "runs.jsonl"
    runs.unlink()
    append_step_run(
        "second_rater_close", R2_STRATEGY, [r2 / "scoring_items.jsonl", kp],
        [r2 / "scoring_checks.csv", r2 / "scoring_sheet.csv"], runs, extra={"rater": "R2"},
    )  # fmt: skip
    with pytest.raises(ValueError, match="Q001"):
        load(second, main=False)


def test_key_points_are_compared_as_rows_not_hashes(second):
    # R2's file differs in bytes (line endings) but not in rows
    kp = second["second_rater_dir"] / "key_points.csv"
    kp.write_bytes(kp.read_bytes().replace(b"\n", b"\r\n"))
    r2 = second["second_rater_dir"]
    (r2 / "runs.jsonl").unlink()
    append_step_run(
        "second_rater_close", R2_STRATEGY, [r2 / "scoring_items.jsonl", kp],
        [r2 / "scoring_checks.csv", r2 / "scoring_sheet.csv"], r2 / "runs.jsonl",
        extra={"rater": "R2"},
    )  # fmt: skip
    assert load(second, main=False).second_rating is not None


def test_embedding_costs_come_from_the_run_that_paid_for_the_vectors(tmp_path):
    from analysis_data import _embedding_run
    from run_log import sha256_of

    chunks = tmp_path / "chunks_c1.jsonl"
    chunks.write_text("{}\n", encoding="utf-8")
    old = {"step": "embed", "strategy": "C1", "input_tokens": 5, "inputs_sha256": {}}
    paid = {
        "step": "embed",
        "strategy": "C1",
        "input_tokens": 100,
        "inputs_sha256": {chunks.name: sha256_of(chunks)},
    }
    reused = paid | {"input_tokens": 0, "api_called": False}  # a later rebuild from stored vectors
    runs = tmp_path / "embedding_runs.jsonl"
    runs.write_text("".join(json.dumps(r) + "\n" for r in (old, paid, reused)), encoding="utf-8")
    assert _embedding_run(runs, "C1", chunks)["input_tokens"] == 100
    assert _embedding_run(runs, "C1", None)["input_tokens"] == 100
    assert _embedding_run(runs, "C2", chunks) is None


@pytest.fixture
def repeat(second):
    """The `second` fixture plus a closed repeat folder: Jonas' items under permuted letters."""
    from evaluate_answers import SHEET_HEADER
    from scoring_rules import CHECKS_HEADER, KEY_POINTS_HEADER

    folder = second["scoring_items_file"].parent / "intra_rater"
    folder.mkdir()
    swap = {"A": "B", "B": "A", "C": "C"}
    key = [{"code": c[:-1] + swap[c[-1]], "original_code": c} for c in R2_CODES]
    new = {k["original_code"]: k["code"] for k in key}
    items = [
        json.loads(x) | {"code": new[json.loads(x)["code"]]}
        for x in second["scoring_items_file"].read_text(encoding="utf-8").splitlines()
    ]
    (folder / "scoring_items.jsonl").write_text(
        "".join(json.dumps(i) + "\n" for i in items), encoding="utf-8"
    )
    write_csv(
        folder / "key_points.csv",
        KEY_POINTS_HEADER,
        read_csv(second["key_points_file"], KEY_POINTS_HEADER),
    )
    write_csv(folder / "intra_rater_key.csv", ["code", "original_code"], key)
    # the repeat sees Q001-B (= original Q001-A) and answers it differently from the first time
    checks = [r | {"code": new[r["code"]]} for r in _checks_rows(direct="no")]
    sheet = [r | {"code": new[r["code"]]} for r in _sheet_rows()]
    write_csv(folder / "scoring_checks.csv", CHECKS_HEADER, checks)
    write_csv(folder / "scoring_sheet.csv", SHEET_HEADER, sheet)
    append_step_run(
        "intra_rater_close", R2_STRATEGY,
        [folder / "scoring_items.jsonl", folder / "key_points.csv", folder / "intra_rater_key.csv"],
        [folder / "scoring_checks.csv", folder / "scoring_sheet.csv"], folder / "runs.jsonl",
        extra={"rater": "R1W"},
    )  # fmt: skip
    return second | {"intra_rater_dir": folder}


def test_repeat_rating_paired_by_original_code(repeat):
    from scoring_rules import CHECKS_HEADER

    data = load(repeat, main=False)
    paired = data.repeat_rating["paired"]
    assert sorted(p["code"] for p in paired) == sorted(R2_CODES)
    first = {r["code"]: r for r in read_csv(repeat["scoring_checks_file"], CHECKS_HEADER)}
    p = next(p for p in paired if p["code"] == "Q001-A")
    assert p["checks"]["direct"] == (first["Q001-A"]["direct"], "no")
    assert not any("Wiederholungsbewertung" in n for n in data.notes)


def test_repeat_rating_missing_is_noted(second):
    data = load(second, main=False)
    assert data.repeat_rating is None
    assert any("Wiederholungsbewertung fehlt" in n for n in data.notes)


def test_repeat_rating_changed_after_close_aborts(repeat):
    sheet = repeat["intra_rater_dir"] / "scoring_sheet.csv"
    sheet.write_text(sheet.read_text(encoding="utf-8").replace("2", "1", 1), encoding="utf-8")
    with pytest.raises(RuntimeError, match="scoring_sheet.csv"):
        load(repeat, main=False)


def test_repeat_key_changed_after_close_aborts(repeat):
    key = repeat["intra_rater_dir"] / "intra_rater_key.csv"
    key.write_text(key.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="intra_rater_key.csv"):
        load(repeat, main=False)


@pytest.fixture
def llm(second):
    """The `second` fixture plus the LLM cross-check: its files and a run record, as
    src/llm_rater.py writes them (inputs: Jonas' items and key points, not a copy)."""
    from evaluate_answers import SHEET_HEADER
    from scoring_rules import CHECKS_HEADER

    folder = second["scoring_items_file"].parent / "llm_rater"
    folder.mkdir()
    write_csv(folder / "scoring_checks.csv", CHECKS_HEADER, _checks_rows(direct="no"))
    write_csv(folder / "scoring_sheet.csv", SHEET_HEADER, _sheet_rows())
    (folder / "llm_rater_journal.jsonl").write_text("{}\n", encoding="utf-8")
    append_step_run(
        "llm_rater", R2_STRATEGY,
        [second["scoring_items_file"], second["key_points_file"]],
        [folder / "scoring_checks.csv", folder / "scoring_sheet.csv",
         folder / "llm_rater_journal.jsonl"],
        second["generation_runs_file"], extra={"model": "judge-x", "answers": len(R2_CODES)},
    )  # fmt: skip
    return second | {"llm_rater_dir": folder}


def test_llm_rating_paired_with_jonas_codes(llm):
    data = load(llm, main=False)
    paired = data.llm_rating["paired"]
    assert [p["code"] for p in paired] == R2_CODES
    assert paired[0]["checks"]["direct"] == ("yes", "no")
    assert data.llm_rating["model"] == "judge-x" and data.llm_rating["answers"] == len(R2_CODES)
    assert not any("LLM-Gegenprobe" in n for n in data.notes)


def test_llm_rating_missing_is_noted(second):
    data = load(second, main=False)
    assert data.llm_rating is None
    assert any("LLM-Gegenprobe fehlt" in n for n in data.notes)


def test_llm_rating_requires_matching_run_record(llm):
    sheet = llm["llm_rater_dir"] / "scoring_sheet.csv"
    sheet.write_text(sheet.read_text(encoding="utf-8").replace("2", "1", 1), encoding="utf-8")
    with pytest.raises(RuntimeError, match="scoring_sheet.csv"):
        load(llm, main=False)


def test_llm_rating_refuses_changed_key_points(llm, tmp_path):
    llm["second_rater_dir"] = tmp_path / "no_r2"  # else the R2 comparison objects first
    kp = llm["key_points_file"]  # the LLM rated with these; they changed after the record
    kp.write_text(
        kp.read_text(encoding="utf-8").replace("Point Q001 1", "Changed"), encoding="utf-8"
    )
    with pytest.raises(RuntimeError, match="key_points.csv"):
        load(llm, main=False)


# ---------------------------------------------------------------- hybrid run (ADR 0051)


@pytest.fixture
def hybrid(llm, tmp_path):
    """The `llm` fixture as a hybrid run: Jonas scores Q001 only, the LLM everything; scores.csv
    mixes both (`rater`), llm_rater/scores.csv holds the LLM's values, and a `hybrid_summarise`
    record covers both sets of files (the LLM's under their own maps, same file names)."""
    from evaluate_answers import HYBRID_SCORES_HEADER, KEY_HEADER, SHEET_HEADER
    from hybrid import SUMMARISE_STEP
    from run_log import sha256_of
    from scoring_rules import CHECKS_HEADER

    own = llm["scoring_sheet_file"].parent
    folder = llm["llm_rater_dir"]
    # Jonas' files hold his question only
    write_csv(
        llm["scoring_checks_file"], CHECKS_HEADER,
        [r for r in _checks_rows() if r["code"].startswith("Q001")],
    )  # fmt: skip
    write_csv(
        llm["scoring_sheet_file"], SHEET_HEADER,
        [r for r in _sheet_rows() if r["question_id"] == "Q001"],
    )  # fmt: skip
    key_file = tmp_path / "scoring_key.csv"
    write_csv(
        key_file, KEY_HEADER,
        [{"code": c, "question_id": c[:4], "strategy": STRATEGIES["ABC".index(c[-1])]}
         for c in R2_CODES],
    )  # fmt: skip
    sample, extra = own / "second_rater_sample.csv", own / "hybrid_extra_sample.csv"
    write_csv(sample, ["question_id", "type", "difficulty"],
              [{"question_id": "Q001", "type": "factual", "difficulty": "single"}])  # fmt: skip
    write_csv(extra, ["question_id", "type", "difficulty"], [])
    llm_scores = folder / "scores.csv"
    criteria = {"correctness": "1", "completeness": "1", "groundedness": "1",
                "no_hallucination": "1", "clarity": "1", "total_score": "1.0"}  # fmt: skip
    llm_rows = [{"question_id": q, "strategy": s} | criteria for q in QIDS for s in STRATEGIES]
    # Jonas' own values are 2 on Q001, to tell the sets apart
    human = {k: "2" for k in criteria} | {"total_score": "2.0"}
    mixed = [
        r | {"rater": "llm"} if r["question_id"] == "Q002" else r | human | {"rater": "human"}
        for r in llm_rows
    ]
    write_csv(llm["scores_file"], HYBRID_SCORES_HEADER, mixed)
    write_csv(llm_scores, SCORES_HEADER, llm_rows)
    llm |= {
        "scoring_key_file": key_file,
        "second_rater_sample_file": sample,
        "hybrid_extra_file": extra,
        "llm_scores_file": llm_scores,
        "second_rater_dir": tmp_path / "no_r2",  # Jonas has no checks outside Q001
    }
    record_inputs = [llm["scoring_sheet_file"], llm["scoring_checks_file"], key_file,
                     llm["key_points_file"], sample, extra]  # fmt: skip
    runs = llm["generation_runs_file"]
    append_step_run(
        SUMMARISE_STEP, R2_STRATEGY, record_inputs, [llm["scores_file"]], runs,
        extra={"llm_inputs_sha256": {f.name: sha256_of(f) for f in
                                     (folder / "scoring_sheet.csv", folder / "scoring_checks.csv")},
               "llm_outputs_sha256": {llm_scores.name: sha256_of(llm_scores)}},
    )  # fmt: skip
    # the K0 record hashes the LLM's scores.csv under the name scores.csv
    append_step_run("summarise_control", "K0", [llm["key_points_file"], llm_scores],
                    [llm["scores_control_file"]], runs)  # fmt: skip
    return llm


def test_load_hybrid_run(hybrid):
    data = load(hybrid, main=False)
    assert "rater" in data.scores.columns
    assert set(data.scores.loc[data.scores["question_id"] == "Q001", "rater"]) == {"human"}
    assert set(data.scores.loc[data.scores["question_id"] == "Q002", "rater"]) == {"llm"}
    assert list(data.scores_llm.columns) == SCORES_HEADER
    assert set(data.scores_llm["correctness"]) == {"1"}
    assert data.human_questions == ["Q001"]
    assert data.scores_control is not None


def test_load_hybrid_refuses_edited_scores(hybrid):
    scores = hybrid["scores_file"]
    scores.write_text(scores.read_text(encoding="utf-8").replace("2.0", "1.5", 1), "utf-8")
    with pytest.raises(RuntimeError, match="scores.csv"):
        load(hybrid, main=False)


def test_load_hybrid_refuses_edited_llm_scores(hybrid):
    scores = hybrid["llm_scores_file"]
    scores.write_text(scores.read_text(encoding="utf-8").replace("1.0", "1.5", 1), "utf-8")
    with pytest.raises(RuntimeError, match="scores.csv"):
        load(hybrid, main=False)


def test_load_hybrid_pairs_llm_on_human_codes(hybrid):
    data = load(hybrid, main=False)
    paired = data.llm_rating["paired"]
    assert len(paired) == 3 * len(data.human_questions)
    assert {p["question_id"] for p in paired} == set(data.human_questions)
    assert not any("LLM-Gegenprobe" in n for n in data.notes)


def test_load_hybrid_needs_llm_rating(hybrid):
    runs = hybrid["generation_runs_file"]
    lines = runs.read_text(encoding="utf-8").splitlines()
    runs.write_text(
        "".join(line + "\n" for line in lines if json.loads(line).get("step") != "llm_rater"),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="llm_rater"):
        load(hybrid, main=False)


def test_load_hybrid_answers_question_mixes_both_raters(hybrid):
    data = load(hybrid, main=False)
    assert len(data.answers_question) == 6  # Jonas' Q001 plus the LLM's Q002


def test_load_non_hybrid_unchanged(llm):
    data = load(llm, main=False)
    assert data.scores_llm is None and data.human_questions is None
    assert "rater" not in data.scores.columns


# ---------------------------------------------------------------- check rows per answer


def _key(paths, tmp_path):
    from evaluate_answers import KEY_HEADER

    key_file = tmp_path / "scoring_key.csv"
    write_csv(
        key_file, KEY_HEADER,
        [{"code": c, "question_id": c[:4], "strategy": STRATEGIES["ABC".index(c[-1])]}
         for c in R2_CODES],
    )  # fmt: skip
    return paths | {"scoring_key_file": key_file}


def test_checks_are_unblinded_with_all_fields(paths, tmp_path):
    answers = {(q, s): "yes" for q in QIDS for s in STRATEGIES}
    answers[("Q002", "C3")] = "no"
    _blinded(paths, tmp_path, answers)
    data = load(paths, main=False)
    assert set(data.checks) == set(answers)
    row = data.checks[("Q002", "C3")]
    assert row["answers_question"] == "no" and row["points"] == ["covered"]
    assert row["direct"] == "no" and row["rules_version"] == "1"
    assert data.checks_llm is None  # no LLM rating in this set


def test_checks_keep_empty_points_empty(paths, tmp_path):
    _blinded(paths, tmp_path, {(q, s): "yes" for q in QIDS for s in STRATEGIES})
    from scoring_rules import CHECKS_HEADER

    rows = read_csv(paths["scoring_checks_file"], CHECKS_HEADER)
    write_csv(paths["scoring_checks_file"], CHECKS_HEADER, [r | {"points": ""} for r in rows])
    assert {r["points"] == [] for r in load(paths, main=False).checks.values()} == {True}


def test_checks_absent_add_no_second_note(paths, tmp_path):
    paths["scoring_checks_file"] = tmp_path / "scoring_checks.csv"
    paths["scoring_key_file"] = tmp_path / "scoring_key.csv"
    data = load(paths, main=False)
    assert data.checks is None and data.checks_llm is None
    assert len([n for n in data.notes if "scoring_checks.csv" in n]) == 1


def test_checks_of_a_hybrid_run_mix_both_raters(hybrid):
    data = load(hybrid, main=False)
    assert len(data.checks) == 6
    assert {data.checks[("Q001", s)]["direct"] for s in STRATEGIES} == {"yes"}  # Jonas
    assert {data.checks[("Q002", s)]["direct"] for s in STRATEGIES} == {"no"}  # the LLM
    assert data.checks[("Q002", "C2")]["code"] == "Q002-B"
    assert data.checks[("Q001", "C1")]["points"] == ["covered", "missing"]


def test_checks_llm_cover_every_answer_of_a_hybrid_run(hybrid):
    data = load(hybrid, main=False)
    assert set(data.checks_llm) == {(q, s) for q in QIDS for s in STRATEGIES}
    assert {r["direct"] for r in data.checks_llm.values()} == {"no"}
    assert data.checks_llm[("Q001", "C3")]["code"] == "Q001-C"


def test_answers_question_derives_from_the_mixed_checks(hybrid):
    data = load(hybrid, main=False)
    assert data.answers_question == {
        k: {"yes": 1, "no": 0}[r["answers_question"]] for k, r in data.checks.items()
    }


def test_checks_llm_of_a_cross_check_use_the_same_key(llm, tmp_path):
    data = load(_key(llm, tmp_path), main=False)
    assert len(data.checks_llm) == 6 and len(data.checks) == 6
    assert {r["direct"] for r in data.checks_llm.values()} == {"no"}
    assert {r["direct"] for r in data.checks.values()} == {"yes"}


def test_checks_llm_need_the_llm_rater_record(llm, tmp_path):
    """Unchecked LLM files are not read: without its run record checks_llm stays None."""
    runs = llm["generation_runs_file"]
    lines = runs.read_text(encoding="utf-8").splitlines()
    runs.write_text(
        "".join(line + "\n" for line in lines if json.loads(line).get("step") != "llm_rater"),
        encoding="utf-8",
    )
    data = load(_key(llm, tmp_path), main=False)
    assert data.checks is not None and data.checks_llm is None
