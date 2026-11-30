"""Inputs of the analysis (ADR 0044), loaded and checked.

The analysis builds only on the result files of the latest runs: retrieval scores (step
`evaluate_retrieval`), answer scores (`summarise`) and K0 scores (`summarise_control`) must match
the input and output checksums of their run records, the generation costs come from the generate
run that wrote the answers, and the main catalogue must be frozen (ADR 0030). A pilot set may lack
the summarise records (its scores predate them, and after ADR 0043 they can no longer be
summarised again); that and every other skipped part is listed in `notes`.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

import agreement
import closed_book
import hybrid
from atomic_csv import read_csv
from config import (
    CATALOGUE_FREEZE_FILE,
    CHUNK_FILES,
    CLOSED_BOOK_FILE,
    CONTROL_ANSWER_STRATEGIES,
    CONTROL_CHUNK_FILES,
    CONTROL_RETRIEVAL_SCORES_FILE,
    CONTROL_RETRIEVED_FILE,
    CONTROL_STRATEGIES,
    DOCUMENTS_FILE,
    EMBEDDING_RUNS_FILE,
    GENERATED_ANSWERS_CONTROL_FILE,
    GENERATED_ANSWERS_FILE,
    GENERATION_RUNS_FILE,
    GROUND_TRUTH_FILE,
    HYBRID_EXTRA_SAMPLE_FILE,
    INTRA_RATER_DIR,
    INTRA_RATER_DIR_NAME,
    INTRA_RATER_KEY_FILE_NAME,
    KEY_POINTS_FILE,
    LLM_RATER_DIR,
    LLM_RATER_DIR_NAME,
    LLM_RATER_SCORES_FILE,
    PILOT_RUNS_FILE_NAME,
    QUESTIONS_FILE,
    RAGAS_REPEAT_FILE_NAME,
    RAGAS_SCORES_FILE,
    RETRIEVAL_SCORES_FILE,
    RETRIEVED_RESULTS_FILE,
    SCORES_CONTROL_FILE,
    SCORES_FILE,
    SCORING_CHECKS_CONTROL_FILE,
    SCORING_CHECKS_FILE,
    SCORING_ITEMS_FILE,
    SCORING_KEY_FILE,
    SCORING_SHEET_CONTROL_FILE,
    SCORING_SHEET_FILE,
    SECOND_RATER_DIR,
    SECOND_RATER_DIR_NAME,
    SECOND_RATER_SAMPLE_FILE,
    SECTIONS_FILE,
    STRATEGY_IDS,
)
from control_k0 import CONTROL_SCORES_HEADER
from evaluate_answers import HYBRID_SCORES_HEADER, KEY_HEADER, SCORES_HEADER, SHEET_HEADER
from evaluate_retrieval import SCORES_HEADER as RETRIEVAL_HEADER
from freeze import is_main_catalogue, require_frozen
from llm_rater import STEP as LLM_STEP
from ragas_eval import RAGAS_HEADER
from retrieve import GROUND_TRUTH_HEADER, QUESTIONS_HEADER, QUESTIONS_REQUIRED, read_rows
from run_log import latest_run, require_run, sha256_of
from scoring_rules import CHECKS_HEADER, KEY_POINTS_HEADER
from second_rater import CLOSE_STEP, REPEAT_CLOSE_STEP, REPEAT_KEY_HEADER

(K1,) = CONTROL_STRATEGIES  # "K1"
(K0,) = CONTROL_ANSWER_STRATEGIES  # "K0"

EXPERIMENT = ",".join(STRATEGY_IDS)
VERDICT_GROUPS = {"miss": "dependent", "hit": "known"}


@dataclass(frozen=True)
class AnalysisData:
    questions: pd.DataFrame
    retrieval: pd.DataFrame
    scores: pd.DataFrame
    scores_control: pd.DataFrame | None
    verdicts: dict[str, str] | None
    chunks: dict[str, list[int]] | None
    embedding: dict[str, dict] | None
    generation: dict[str, dict]
    notes: list[str]
    # RAGAS (ADR 0047): a second, automatic view; None where its file is absent
    ragas: pd.DataFrame | None = None
    ragas_repeat: pd.DataFrame | None = None
    answers_question: dict[tuple[str, str], int] | None = None  # (question, strategy) -> 1/0
    # the closed second rating (ADR 0046): R2's "checks" and "sheet" rows and "paired" with the
    # first rating (agreement.pair); None where it is absent or not closed
    second_rating: dict | None = None
    # Jonas' closed repeat rating (ADR 0046 fallback), same form; its codes are mapped back to
    # the first rating's through the key file, so `paired` holds the original codes
    repeat_rating: dict | None = None
    # the LLM cross-check (ADR 0046 fallback): its "checks" and "sheet" rows in Jonas' codes,
    # "paired" with his first rating, and the record's "model" and number of "answers"
    llm_rating: dict | None = None
    # hybrid scoring (ADR 0051): `scores` then has a `rater` column; `scores_llm` holds the LLM's
    # values of every answer (llm_rater/scores.csv); `human_questions` Jonas' questions, sorted
    scores_llm: pd.DataFrame | None = None
    human_questions: list[str] | None = None
    # every check row per (question, strategy), as in the CSV with `points` a list: `checks` the
    # set behind scores.csv (in a hybrid run Jonas' rows plus the LLM's for the codes he lacks),
    # `checks_llm` the LLM's rows of every answer (llm_rater/scoring_checks.csv); None if absent
    checks: dict[tuple[str, str], dict] | None = None
    checks_llm: dict[tuple[str, str], dict] | None = None


def main_paths() -> dict:
    return _with_inputs(
        {
            "questions_file": QUESTIONS_FILE,
            "ground_truth_file": GROUND_TRUTH_FILE,
            "sections_file": SECTIONS_FILE,
            "documents_file": DOCUMENTS_FILE,
            "freeze_file": CATALOGUE_FREEZE_FILE,
            "retrieval_file": RETRIEVAL_SCORES_FILE,
            "retrieval_control_file": CONTROL_RETRIEVAL_SCORES_FILE,
            "scores_file": SCORES_FILE,
            "scores_control_file": SCORES_CONTROL_FILE,
            "retrieval_runs_file": EMBEDDING_RUNS_FILE,
            "generation_runs_file": GENERATION_RUNS_FILE,
            "embedding_runs_file": EMBEDDING_RUNS_FILE,
            "chunk_files": {**CHUNK_FILES, **CONTROL_CHUNK_FILES},
            "closed_book_file": CLOSED_BOOK_FILE,
            "ragas_file": RAGAS_SCORES_FILE,
            "scoring_checks_file": SCORING_CHECKS_FILE,
            "scoring_key_file": SCORING_KEY_FILE,
            "scoring_items_file": SCORING_ITEMS_FILE,
            "scoring_sheet_file": SCORING_SHEET_FILE,
            "key_points_file": KEY_POINTS_FILE,
            "second_rater_dir": SECOND_RATER_DIR,
            "intra_rater_dir": INTRA_RATER_DIR,
            "llm_rater_dir": LLM_RATER_DIR,
            "llm_scores_file": LLM_RATER_SCORES_FILE,
            "hybrid_extra_file": HYBRID_EXTRA_SAMPLE_FILE,
            "second_rater_sample_file": SECOND_RATER_SAMPLE_FILE,
        },
        RETRIEVED_RESULTS_FILE.parent,
    )


def set_paths(set_dir: Path) -> dict:
    """A pilot set: its own result files and run log; chunks and embedding log are the shared
    processed corpus its retrieval used; no closed-book verdicts (main catalogue only)."""
    runs = set_dir / PILOT_RUNS_FILE_NAME
    return _with_inputs(
        main_paths()
        | {
            "questions_file": set_dir / QUESTIONS_FILE.name,
            "ground_truth_file": set_dir / GROUND_TRUTH_FILE.name,
            "retrieval_file": set_dir / RETRIEVAL_SCORES_FILE.name,
            "retrieval_control_file": set_dir / CONTROL_RETRIEVAL_SCORES_FILE.name,
            "scores_file": set_dir / SCORES_FILE.name,
            "scores_control_file": set_dir / SCORES_CONTROL_FILE.name,
            "retrieval_runs_file": runs,
            "generation_runs_file": runs,
            "closed_book_file": None,
            "ragas_file": set_dir / RAGAS_SCORES_FILE.name,
            "ragas_repeat_file": set_dir / RAGAS_REPEAT_FILE_NAME,
            "scoring_checks_file": set_dir / SCORING_CHECKS_FILE.name,
            "scoring_key_file": set_dir / SCORING_KEY_FILE.name,
            "scoring_items_file": set_dir / SCORING_ITEMS_FILE.name,
            "scoring_sheet_file": set_dir / SCORING_SHEET_FILE.name,
            "key_points_file": set_dir / KEY_POINTS_FILE.name,
            "second_rater_dir": set_dir / SECOND_RATER_DIR_NAME,
            "intra_rater_dir": set_dir / INTRA_RATER_DIR_NAME,
            "llm_rater_dir": set_dir / LLM_RATER_DIR_NAME,
            "llm_scores_file": set_dir / LLM_RATER_DIR_NAME / SCORES_FILE.name,
            "hybrid_extra_file": set_dir / HYBRID_EXTRA_SAMPLE_FILE.name,
            "second_rater_sample_file": set_dir / SECOND_RATER_SAMPLE_FILE.name,
        },
        set_dir,
    )


def _with_inputs(paths: dict, results_dir: Path) -> dict:
    """The inputs each run record hashed, so that a changed input invalidates the result file:
    evaluate_retrieval (results, catalogue, sections, chunks), summarise (sheet, key, checks, key
    points), summarise_control (sheet, checks, key points, scores.csv), generate (the answers)."""
    chunks = paths["chunk_files"]
    catalogue = [paths["questions_file"], paths["ground_truth_file"], paths["sections_file"]]
    key_points = results_dir / KEY_POINTS_FILE.name
    return paths | {
        "retrieval_inputs": {
            EXPERIMENT: [results_dir / RETRIEVED_RESULTS_FILE.name, *catalogue]
            + [chunks[k] for k in STRATEGY_IDS],
            K1: [results_dir / CONTROL_RETRIEVED_FILE.name, *catalogue, chunks[K1]],
        },
        "scores_inputs": [
            results_dir / f.name
            for f in (SCORING_SHEET_FILE, SCORING_KEY_FILE, SCORING_CHECKS_FILE)
        ]
        + [key_points],
        "scores_control_inputs": [
            results_dir / SCORING_SHEET_CONTROL_FILE.name,
            results_dir / SCORING_CHECKS_CONTROL_FILE.name,
            key_points,
            paths["scores_file"],
        ],
        "answers_files": [
            results_dir / GENERATED_ANSWERS_FILE.name,
            results_dir / GENERATED_ANSWERS_CONTROL_FILE.name,
        ],
        # ragas (both runs): answers, retrieved results, catalogue, chunks; on the main catalogue
        # also scores.csv (see ragas_eval.run)
        "ragas_inputs": [
            results_dir / GENERATED_ANSWERS_FILE.name,
            results_dir / RETRIEVED_RESULTS_FILE.name,
            paths["questions_file"],
            paths["ground_truth_file"],
            *(chunks[k] for k in STRATEGY_IDS),
        ],
    }


def _checked(
    path: Path, inputs: list[Path], runs: Path, step: str, strategy: str, main: bool, notes: list
) -> None:
    """The file must be the output of the latest `step` record, and every input that record
    hashed must be unchanged; a pilot set may lack the record. An input the step skips when it
    is absent (summarise: checks, key points) is checked only if present or recorded."""
    record = latest_run(runs, step, strategy)
    if record is None and not main:
        notes.append(f"{path.name} ohne Laufeintrag `{step}` (Pilot; Werte wie gespeichert)")
        return
    recorded = (record or {}).get("inputs_sha256", {})
    used = [p for p in inputs if p.exists() or p.name in recorded]
    require_run(runs, step, strategy, used, [path])


def _hybrid_paths(paths: dict) -> dict[str, Path]:
    """The files of hybrid.require_summarise, named as hybrid.paths names them, from the paths
    of the analysis (the LLM's files sit in `llm_rater_dir`)."""
    folder = paths["llm_rater_dir"]
    return {
        "runs_file": paths["generation_runs_file"],
        "sheet_file": paths["scoring_sheet_file"],
        "checks_file": paths["scoring_checks_file"],
        "key_file": paths["scoring_key_file"],
        "key_points_file": paths["key_points_file"],
        "sample_file": paths["second_rater_sample_file"],
        "extra_file": paths["hybrid_extra_file"],
        "scores_file": paths["scores_file"],
        "llm_sheet_file": folder / SCORING_SHEET_FILE.name,
        "llm_checks_file": folder / SCORING_CHECKS_FILE.name,
        "llm_scores_file": paths["llm_scores_file"],
    }


def _complete(frame: pd.DataFrame, qids: list[str], strategies: list[str], what: str) -> None:
    pairs = set(zip(frame["question_id"], frame["strategy"], strict=True))
    missing = [f"{q}/{s}" for q in qids for s in strategies if (q, s) not in pairs]
    if missing:
        raise ValueError(f"{what}: rows missing for {missing}")


def _load_ragas(paths: dict, runs: Path, main: bool, qids: list[str], notes: list[str]):
    """The RAGAS files that the paths name: each checked against its run record (`ragas`,
    `ragas_repeat`); an absent file is None with a note. Only the first run is required."""
    inputs = list(paths.get("ragas_inputs", []))
    if main:
        inputs.append(paths["scores_file"])
    loaded = []
    for key, step in (("ragas_file", "ragas"), ("ragas_repeat_file", "ragas_repeat")):
        file = paths.get(key)
        if file is None:
            loaded.append(None)
        elif not file.exists():
            dropped = "Stabilitätsvergleich" if step == "ragas_repeat" else "RAGAS-Auswertung"
            notes.append(f"{file.name} fehlt: {dropped} entfällt")
            loaded.append(None)
        else:
            _checked(file, inputs, runs, step, EXPERIMENT, main, notes)
            frame = pd.DataFrame(read_csv(file, RAGAS_HEADER))
            _complete(frame, qids, list(STRATEGY_IDS), file.name)
            loaded.append(frame)
    return loaded


def _load_checks(paths: dict, notes: list[str], llm_checks: Path | None = None) -> dict | None:
    """Every check row per (question, strategy): the checks are keyed by blinded code, the key
    maps the code back (it is read only here). Values stay as in the CSV, `points` split on ";".
    In a hybrid run (`llm_checks` given) Jonas' checks cover his questions only; the LLM's checks
    fill in the codes he lacks, like in scores.csv. Absent files: None with a note."""
    checks, key = paths.get("scoring_checks_file"), paths.get("scoring_key_file")
    if checks is None or key is None:
        return None
    if not (checks.exists() and key.exists()):
        notes.append("scoring_checks.csv oder scoring_key.csv fehlt: answers_question entfällt")
        return None
    rows = read_csv(checks, CHECKS_HEADER)
    if llm_checks is not None:
        own = {r["code"] for r in rows}
        rows += [r for r in read_csv(llm_checks, CHECKS_HEADER) if r["code"] not in own]
    return _unblinded(rows, checks, key)


def _unblinded(rows: list[dict], checks: Path, key: Path) -> dict[tuple[str, str], dict]:
    """The check rows of `checks` per (question, strategy) through the key file `key`."""
    by_code = {r["code"]: (r["question_id"], r["strategy"]) for r in read_csv(key, KEY_HEADER)}
    result = {}
    for r in rows:
        if r["code"] not in by_code:
            raise ValueError(f"{checks.name}: code {r['code']} is not in {key.name}")
        result[by_code[r["code"]]] = r | {"points": r["points"].split(";") if r["points"] else []}
    return result


def _load_answers_question(checks: dict | None, source: Path | None) -> dict | None:
    """`answers_question` per (question, strategy) from the check rows of _load_checks (read
    from `source`): yes = 1, no = 0."""
    if checks is None:
        return None
    values = {"yes": 1, "no": 0}
    for row in checks.values():
        if row["answers_question"] not in values:
            raise ValueError(
                f"{source.name}: code {row['code']} has answers_question "
                f"{row['answers_question']!r}"
            )
    return {pair: values[row["answers_question"]] for pair, row in checks.items()}


def _read_items(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _load_second_rating(paths: dict, notes: list[str]) -> dict | None:
    """R2's closed rating (ADR 0046), paired with Jonas' own. Its files must be those the close
    record hashed (changed after close -> RuntimeError); its items and key points must equal
    Jonas' (ValueError). Absent or not closed: None with a note."""
    return _load_rating(
        paths,
        notes,
        "second_rater_dir",
        CLOSE_STEP,
        "Zweitbewertung fehlt oder ist nicht abgeschlossen: Tabelle agreement entfällt",
        "the second rating",
    )


def _load_repeat_rating(paths: dict, notes: list[str]) -> dict | None:
    """Jonas' closed repeat rating, paired with his first one through the key file."""
    return _load_rating(
        paths,
        notes,
        "intra_rater_dir",
        REPEAT_CLOSE_STEP,
        "Wiederholungsbewertung fehlt oder ist nicht abgeschlossen: Tabelle agreement_intra "
        "entfällt",
        "the repeat rating",
        keyed=True,
    )


def _original_codes(key_file: Path, items: list[dict], own_items: list[dict]) -> dict[str, str]:
    """new code -> original code from the key file; it must map exactly the repeat items onto
    distinct items of the first rating."""
    key = read_csv(key_file, REPEAT_KEY_HEADER)
    mapping = {r["code"]: r["original_code"] for r in key}
    if len(mapping) != len(key) or len(set(mapping.values())) != len(key):
        raise ValueError(f"{key_file.name} maps a code twice")
    if set(mapping) != {i["code"] for i in items}:
        raise ValueError(f"{key_file.name} does not cover exactly the codes of the repeat items")
    unknown = sorted(set(mapping.values()) - {i["code"] for i in own_items})
    if unknown:
        raise ValueError(f"{key_file.name} names {unknown[0]}, which the first rating lacks")
    return mapping


def _load_rating(
    paths: dict,
    notes: list[str],
    folder_key: str,
    close_step: str,
    missing_note: str,
    label: str,
    keyed: bool = False,
) -> dict | None:
    """A closed second rating in `paths[folder_key]`, paired with Jonas' first one. With `keyed`
    the folder holds a key file (new code -> original code), covered by the close record, and the
    rating is mapped back to the first rating's codes before the comparison."""
    folder = paths.get(folder_key)
    runs = None if folder is None else folder / PILOT_RUNS_FILE_NAME
    if runs is None or latest_run(runs, close_step, EXPERIMENT) is None:
        notes.append(missing_note)
        return None
    items, points = folder / SCORING_ITEMS_FILE.name, folder / KEY_POINTS_FILE.name
    checks, sheet = folder / SCORING_CHECKS_FILE.name, folder / SCORING_SHEET_FILE.name
    key_file = folder / INTRA_RATER_KEY_FILE_NAME
    require_run(
        runs,
        close_step,
        EXPERIMENT,
        [items, points, *([key_file] if keyed else [])],
        [checks, sheet],
    )
    own = {k: paths.get(k) for k in ("scoring_items_file", "key_points_file")}
    own_checks, own_sheet = paths.get("scoring_checks_file"), paths.get("scoring_sheet_file")
    missing = [p for p in (*own.values(), own_checks, own_sheet) if p is None or not p.exists()]
    if missing:
        raise RuntimeError(f"{label} needs the first rating's files: {missing[0]} missing")
    second_items = _read_items(items)
    second = {"checks": read_csv(checks, CHECKS_HEADER), "sheet": read_csv(sheet, SHEET_HEADER)}
    if keyed:
        mapping = _original_codes(key_file, second_items, _read_items(own["scoring_items_file"]))
        second_items = [i | {"code": mapping[i["code"]]} for i in second_items]
        second = {
            name: [r | {"code": mapping[r["code"]]} for r in rows] for name, rows in second.items()
        }
    agreement.require_same_inputs(
        _read_items(own["scoring_items_file"]),
        second_items,
        read_csv(own["key_points_file"], KEY_POINTS_HEADER),
        read_csv(points, KEY_POINTS_HEADER),
    )
    paired = agreement.pair(
        read_csv(own_checks, CHECKS_HEADER),
        read_csv(own_sheet, SHEET_HEADER),
        second["checks"],
        second["sheet"],
    )
    return second | {"paired": paired}


def _load_llm_rating(paths: dict, notes: list[str], human: list[str] | None = None) -> dict | None:
    """The LLM cross-check (ADR 0046 fallback), paired with Jonas' own rating. Its codes are
    Jonas' (no key). Its files must be those the latest llm_rater record hashed, and that run
    must have rated with the current items and key points (changed after -> RuntimeError). No
    record: None with a note."""
    folder, runs = paths.get("llm_rater_dir"), paths.get("generation_runs_file")
    if human is not None and (
        folder is None or runs is None or (latest_run(runs, LLM_STEP, EXPERIMENT) is None)
    ):
        raise RuntimeError(
            f"a hybrid run needs the {LLM_STEP} record of the LLM's scoring (ADR 0051)"
        )
    if folder is None or runs is None or latest_run(runs, LLM_STEP, EXPERIMENT) is None:
        notes.append(
            "LLM-Gegenprobe fehlt oder ist nicht abgeschlossen: Tabelle agreement_llm entfällt"
        )
        return None
    own = {k: paths.get(k) for k in ("scoring_items_file", "key_points_file")}
    own_checks, own_sheet = paths.get("scoring_checks_file"), paths.get("scoring_sheet_file")
    missing = [p for p in (*own.values(), own_checks, own_sheet) if p is None or not p.exists()]
    if missing:
        raise RuntimeError(
            f"the LLM cross-check needs the first rating's files: {missing[0]} missing"
        )
    checks, sheet = folder / SCORING_CHECKS_FILE.name, folder / SCORING_SHEET_FILE.name
    record = require_run(runs, LLM_STEP, EXPERIMENT, list(own.values()), [checks, sheet])
    llm = {"checks": read_csv(checks, CHECKS_HEADER), "sheet": read_csv(sheet, SHEET_HEADER)}
    if human is not None:  # Jonas rated his questions only
        llm = {
            "checks": [r for r in llm["checks"] if r["code"].rsplit("-", 1)[0] in human],
            "sheet": [r for r in llm["sheet"] if r["question_id"] in human],
        }
    paired = agreement.pair(
        read_csv(own_checks, CHECKS_HEADER), read_csv(own_sheet, SHEET_HEADER),
        llm["checks"], llm["sheet"],
    )  # fmt: skip
    return llm | {"paired": paired, "model": record.get("model"), "answers": len(paired)}


def _embedding_run(runs_file: Path, key: str, chunk_file: Path | None) -> dict | None:
    """The embed record that paid for the vectors of `key`: the latest one that called the API
    and, when the chunk file is there, embedded exactly that file. A later run that only reused
    the stored vectors (new clone, second machine) logs no tokens and must not zero the costs."""
    records = [json.loads(line) for line in runs_file.read_text(encoding="utf-8").splitlines()]
    paid = [
        r
        for r in records
        if r.get("step") == "embed" and r.get("strategy") == key and r.get("input_tokens", 0) > 0
    ]
    if chunk_file is not None and chunk_file.exists():
        digest = sha256_of(chunk_file)
        paid = [r for r in paid if r.get("inputs_sha256", {}).get(chunk_file.name) == digest]
    return paid[-1] if paid else None


def load(paths: dict, main: bool, frozen_check: bool = True) -> AnalysisData:
    notes: list[str] = []
    # a set that resolves to the main catalogue gets no pilot exceptions
    main = main or is_main_catalogue(paths["questions_file"], paths["ground_truth_file"])
    if frozen_check:  # passes for any catalogue but the main one
        require_frozen(
            paths["questions_file"],
            paths["ground_truth_file"],
            paths["sections_file"],
            paths["documents_file"],
            paths["freeze_file"],
        )
    questions = read_rows(
        paths["questions_file"], "question catalogue", QUESTIONS_HEADER, QUESTIONS_REQUIRED
    )
    truth = read_rows(
        paths["ground_truth_file"], "ground truth", GROUND_TRUTH_HEADER, GROUND_TRUTH_HEADER
    )
    qids = sorted(q["question_id"] for q in questions)

    runs = paths["retrieval_runs_file"]
    inputs = paths["retrieval_inputs"]
    for file, key in (
        (paths["retrieval_file"], EXPERIMENT),
        (paths["retrieval_control_file"], K1),
    ):
        _checked(file, inputs[key], runs, "evaluate_retrieval", key, main, notes)
    retrieval = pd.DataFrame(
        read_csv(paths["retrieval_file"], RETRIEVAL_HEADER)
        + read_csv(paths["retrieval_control_file"], RETRIEVAL_HEADER)
    )
    _complete(retrieval, qids, [*STRATEGY_IDS, K1], paths["retrieval_file"].name)

    gen_runs = paths["generation_runs_file"]
    # hybrid scoring (ADR 0051): a hybrid_summarise record names the mixed scores.csv; the LLM's
    # files share their names with Jonas', so hybrid.require_summarise checks both sets apart
    is_hybrid = latest_run(gen_runs, hybrid.SUMMARISE_STEP, EXPERIMENT) is not None
    scores_llm = human = hybrid_files = None
    if is_hybrid:
        hybrid_files = _hybrid_paths(paths)
        hybrid.require_summarise(hybrid_files)
        scores = pd.DataFrame(read_csv(paths["scores_file"], HYBRID_SCORES_HEADER))
        scores_llm = pd.DataFrame(read_csv(paths["llm_scores_file"], SCORES_HEADER))
        _complete(scores_llm, qids, list(STRATEGY_IDS), paths["llm_scores_file"].name)
        human = sorted(hybrid.human_questions(hybrid_files))
    else:
        _checked(
            paths["scores_file"],
            paths["scores_inputs"],
            gen_runs,
            "summarise",
            EXPERIMENT,
            main,
            notes,
        )
        scores = pd.DataFrame(read_csv(paths["scores_file"], SCORES_HEADER))
    _complete(scores, qids, list(STRATEGY_IDS), paths["scores_file"].name)

    control = None
    if paths["scores_control_file"].exists():
        control_inputs = paths["scores_control_inputs"]
        if is_hybrid:  # its record hashes the LLM's files: scores.csv, sheet and checks of K0
            folder = paths["llm_rater_dir"]
            control_inputs = [
                folder / SCORING_SHEET_CONTROL_FILE.name,
                folder / SCORING_CHECKS_CONTROL_FILE.name,
                paths["key_points_file"],
                paths["llm_scores_file"],
            ]
        _checked(
            paths["scores_control_file"], control_inputs, gen_runs,
            "summarise_control", K0, main, notes,
        )  # fmt: skip
        control = pd.DataFrame(read_csv(paths["scores_control_file"], CONTROL_SCORES_HEADER))
        _complete(control, qids, [K0], paths["scores_control_file"].name)
    else:
        notes.append("K0 ohne Bewertung: Vergleich mit K0 entfällt")

    verdicts = None
    book = paths["closed_book_file"]
    if book is not None and book.exists():
        listed = [{"question_id": q["question_id"], "question": q["question"]} for q in questions]
        by_id = {t["question_id"]: t for t in truth}
        states = closed_book.states(closed_book.read_screen(book), listed, by_id)
        verdicts = {q: VERDICT_GROUPS.get(s, "not judged") for q, s in states.items()}
    else:
        notes.append("keine closed-book-Urteile: Aufteilung nach Urteil entfällt")

    chunk_files = paths["chunk_files"]
    if chunk_files and all(p.exists() for p in chunk_files.values()):
        chunks = {
            key: [
                c["end_token"] - c["start_token"]
                for c in map(json.loads, path.read_text(encoding="utf-8").splitlines())
            ]
            for key, path in chunk_files.items()
        }
    else:
        chunks = None
        notes.append("Chunk-Dateien fehlen: Chunk-Längen entfallen")

    embedding = None
    emb = paths["embedding_runs_file"]
    if emb.exists():
        found = {k: _embedding_run(emb, k, (chunk_files or {}).get(k)) for k in [*STRATEGY_IDS, K1]}
        if all(found.values()):
            embedding = {
                k: {f: r[f] for f in ("input_tokens", "cost_usd", "vector_bytes", "vectors")}
                for k, r in found.items()
                if r is not None
            }
    if embedding is None:
        notes.append("Embedding-Läufe fehlen: Index- und Embedding-Kosten entfallen")

    ragas, ragas_repeat = _load_ragas(paths, gen_runs, main, qids, notes)
    checks = _load_checks(paths, notes, hybrid_files["llm_checks_file"] if hybrid_files else None)
    answers_question = _load_answers_question(checks, paths.get("scoring_checks_file"))
    second_rating = _load_second_rating(paths, notes)
    repeat_rating = _load_repeat_rating(paths, notes)
    llm_rating = _load_llm_rating(paths, notes, human)
    # the LLM's checks of every answer, once a run record vouches for its file (the hybrid
    # summarise record or the llm_rater record); its codes are Jonas', so the same key maps them
    checks_llm = None
    if checks is not None and (is_hybrid or llm_rating is not None):
        llm_checks = paths["llm_rater_dir"] / SCORING_CHECKS_FILE.name
        checks_llm = _unblinded(
            read_csv(llm_checks, CHECKS_HEADER), llm_checks, paths["scoring_key_file"]
        )

    # the costs belong to the run that wrote the scored answers
    answers = [p for p in paths["answers_files"] if p.exists()]
    generate = require_run(gen_runs, "generate", EXPERIMENT, [], answers, outputs_required=False)
    return AnalysisData(
        questions=pd.DataFrame(questions).loc[:, ["question_id", "type", "difficulty"]],
        retrieval=retrieval,
        scores=scores,
        scores_control=control,
        verdicts=verdicts,
        chunks=chunks,
        embedding=embedding,
        generation=generate["by_strategy"],
        notes=notes,
        ragas=ragas,
        ragas_repeat=ragas_repeat,
        answers_question=answers_question,
        checks=checks,
        checks_llm=checks_llm,
        second_rating=second_rating,
        repeat_rating=repeat_rating,
        llm_rating=llm_rating,
        scores_llm=scores_llm,
        human_questions=human,
    )


def load_main() -> AnalysisData:
    return load(main_paths(), main=True)
