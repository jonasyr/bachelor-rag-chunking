"""Exploratory analysis and stress test of the main run (ADR 0052); never replaces ADR 0044.

`--mode reanalyse` re-analyses the main run without any API call: retrieval curves over k and
token budgets (exact cosine search over every chunk), equivalence (TOST), sensitivity, win/loss
and case questions of the answer scores. It reads the main run's files, checked like
`analyse.py` does (`analysis_data.load`), and writes only below `config.EXPLORE_OUTPUT_DIR`
(`output/explore/`): never into the files of `analyse.py`. `--root DIR` reads the data of
another checkout (e.g. the one that holds the main run) while the code runs from this one.

Stress test (`explore_sets`): `--mode preflight` makes free lookups only (creation times of
the answer model, the judge and the weak model against the main run's records) and prints a
cost estimate with its verdict against the budget, and stores its result in `preflight.json`
of the sets folder (`--drop N`: without the first N conditions of
`config.STRESS_DROP_ORDER`, recorded there); `--mode prepare`
creates the set folder of one condition (`--condition NAME`) or of every condition below
`config.EXPLORE_DIR` (`--sets DIR` elsewhere); `--mode generate --condition NAME` writes the
condition's answers into its set (`generate_condition`); `--mode rate --condition NAME` has
the LLM judge them and writes the set's LLM-only scores (`rate_condition`, behind a cost gate
from the set's own answers); `--mode ragas --condition NAME` scores them with RAGAS, only the
metrics the condition measures (`ragas_condition`, after rate, behind the same gate);
`--mode analyse` analyses every cell (generator x k) with the LLM's values only, RAGAS and RAG
against K0 per generator (`analyse_stress`); a missing condition is noted, not fatal.
`--mode classes` analyses H3 per question type and construction class (`analyse_classes`,
`explore_classes`, ADR 0052 addendum 30.11.2026) from the same checked inputs, without API.
`--mode robustness` analyses H2 within the questions, the judge's validity per check and per
strategy and a finer answer measure (`analyse_robustness`, `explore_robust`, same addendum) from
the checked inputs and the check rows of `analysis_data`, without API.

Usage: uv run python src/explore.py --mode reanalyse [--out DIR] [--root DIR]
       uv run python src/explore.py --mode preflight [--drop N] [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode prepare [--condition NAME] [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode generate --condition NAME [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode rate --condition NAME [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode ragas --condition NAME [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode analyse [--out DIR] [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode classes [--out DIR] [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode robustness [--out DIR] [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode runs-preflight [--drop N] [--root DIR] [--robust DIR]
       uv run python src/explore.py --mode runs-prepare [--run NAME] [--root DIR] [--robust DIR]
       uv run python src/explore.py --mode runs-generate --run NAME [--root DIR] [--robust DIR]
       uv run python src/explore.py --mode runs-rate --run NAME [--root DIR] [--robust DIR]
       uv run python src/explore.py --mode runs-embed [--root DIR] [--robust DIR]
       uv run python src/explore.py --mode runs-analyse [--out DIR] [--root DIR] [--robust DIR]

Robustness runs (`explore_runs`, ADR 0053): `--mode runs-preflight` makes the free lookups and
the cost estimate of every run and stores `preflight.json` below `config.ROBUST_DIR` (`--drop N`:
without the first N runs of `config.ROBUST_DROP_ORDER`); `--mode runs-prepare` lays out the set
of one run (`--run NAME`) or of every run that preflight plans; the paid modes `--mode
runs-generate --run NAME`, `--mode runs-rate --run NAME` and `--mode runs-embed` (E) need a
clean tree, run behind the budget gate and print what was spent so far and the budget;
`--mode runs-analyse` analyses the finished sets
below `config.ROBUST_DIR` (`--robust DIR` elsewhere) against the main run: noise of the repeated
rating and generation, C3 token-matched, the second judge, the smaller embedding
(`analyse_runs`, `explore_runs_report`); a missing run is a dash and a note, never an error.
"""

from __future__ import annotations

import argparse
import functools
import json
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import numpy as np

import agreement
import analysis_data
import control_k0
import evaluate_answers
import explore_classes
import explore_classes_report
import explore_report
import explore_robust
import explore_robust_report
import explore_runs
import explore_runs_report
import explore_sets
import generate
import hybrid
import llm_client
import llm_rater
import ragas_eval
from atomic_csv import read_csv, write_csv
from config import (
    ANALYSIS_RULE,
    C3TOK_CONTEXT_FILE_NAME,
    CHUNK_FILES,
    CONTROL_ANSWER_STRATEGIES,
    CONTROL_CHUNK_FILES,
    CONTROL_CRITERIA,
    CONTROL_EMBEDDING_FILES,
    CONTROL_RETRIEVED_FILE,
    CONTROL_STRATEGIES,
    DOCUMENTS_FILE,
    EMBED_SMALL_MODEL,
    EMBEDDING_FILES,
    EXPLORE_DIR,
    EXPLORE_FILE,
    EXPLORE_OUTPUT_DIR,
    EXPLORE_SIMILARITY_DEPTH,
    EXPLORE_SIMILARITY_PAIR,
    EXPLORE_THRESHOLD_MANY,
    FIGURES_DIR,
    GENERATION_RUNS_FILE,
    KEY_POINTS_FILE,
    LLM_MODEL,
    LLM_RATER_DIR,
    LLM_RATER_MODEL,
    OUTPUT_DIR,
    PILOT_RUNS_FILE_NAME,
    QUERY_EMBEDDINGS_FILE,
    QUESTIONS_FILE,
    RAGAS_JOURNAL_SUFFIX,
    RAGAS_JUDGE_MODEL,
    RAGAS_SCORES_FILE,
    RETRIEVED_RESULTS_FILE,
    ROBUST_BUDGET_USD,
    ROBUST_CONTEXT_C3TOK,
    ROBUST_DIR,
    ROBUST_EMBED_RUN,
    ROBUST_PREFLIGHT_FILE,
    ROBUST_RUNS,
    ROOT,
    RUBRIC_CRITERIA,
    SCORES_CONTROL_FILE,
    SCORES_FILE,
    SCORING_CHECKS_FILE,
    SCORING_ITEMS_FILE,
    SCORING_SHEET_FILE,
    SECTIONS_FILE,
    STRATEGY_IDS,
    STRESS_DROP_ORDER,
    STRESS_DROPPED_NOTE,
    STRESS_PREFLIGHT_FILE,
    STRESS_RAGAS_ANSWER_METRICS,
    STRESS_RAGAS_CONTEXT_METRICS,
    STRESS_TOP_KS,
    STRESS_WEAK_MODEL,
    TABLES_DIR,
    TOP_K,
)
from embed import load_jsonl
from evaluate_answers import SCORES_HEADER, SHEET_HEADER
from explore_retrieval import Rankings, load_wanted, rankings, similarity_block, threshold_block
from run_log import append_step_run, latest_run, require_clean_tree, require_run, sha256_of
from scoring_rules import CHECKS_HEADER, KEY_POINTS_HEADER

MODES = (
    "reanalyse", "preflight", "prepare", "generate", "rate", "ragas", "analyse", "classes",
    "robustness", "runs-preflight", "runs-prepare", "runs-generate", "runs-rate", "runs-embed",
    "runs-analyse",
)  # fmt: skip
RUNS_NAMED_MODES = ("runs-prepare", "runs-generate", "runs-rate")  # the modes --run belongs to
EXPERIMENT = ",".join(STRATEGY_IDS)
(K1,) = CONTROL_STRATEGIES  # "K1"
(K0,) = CONTROL_ANSWER_STRATEGIES  # "K0"


def rebase(obj, root: Path):
    """``obj`` (paths, possibly nested in dicts and lists) with every path below ``config.ROOT``
    moved below ``root``; other values unchanged."""
    if isinstance(obj, dict):
        return {k: rebase(v, root) for k, v in obj.items()}
    if isinstance(obj, list | tuple):
        return type(obj)(rebase(v, root) for v in obj)
    if isinstance(obj, Path) and obj.is_relative_to(ROOT):
        return root / obj.relative_to(ROOT)
    return obj


def require_retrieved(
    runs_file: Path,
    chunk_files: dict[str, Path],
    vector_files: dict[str, Path],
    query_file: Path,
    retrieved: dict[str, Path],
    catalogue: list[Path],
) -> None:
    """Refuse unless the catalogue (questions, ground truth, sections), chunk, vector and query
    files are exactly those the latest `retrieve` record hashed for each results file in
    ``retrieved`` (record strategy, e.g. "C1,C2,C3" or "K1" -> its results file):
    `analysis_data.load` checks the results and the chunks, but the re-ranking reads the vectors
    themselves, so a regenerated .npz must not slip through, and the relevance comes from the
    current catalogue, so one changed after `retrieve` (evaluate_retrieval rerun alone) must not
    either."""
    for strategy, results_file in retrieved.items():
        keys = strategy.split(",")
        inputs = [
            *catalogue,
            query_file,
            *(chunk_files[k] for k in keys),
            *(vector_files[k] for k in keys),
        ]
        require_run(runs_file, "retrieve", strategy, inputs, [results_file])


def rank_all(
    chunk_files: dict[str, Path], vector_files: dict[str, Path], query_file: Path, qids: list[str]
) -> tuple[Rankings, dict[str, int]]:
    """Rankings over every chunk of every strategy (depth = the largest chunk count, so curves
    and budgets never run out of ranking), and the chunk count per strategy."""
    total = {k: len(load_jsonl(p, "run src/chunking.py")) for k, p in chunk_files.items()}
    return rankings(chunk_files, vector_files, query_file, qids, max(total.values())), total


def llm_score_map(data: analysis_data.AnalysisData) -> dict[str, dict[str, float]] | None:
    """The LLM-only scores, only as AnalysisData exposes them after hybrid.require_summarise
    checked their hashes and completeness; a stale llm_rater/scores.csv is never read."""
    frame = data.scores_llm
    return None if frame is None else _score_map(frame.to_dict("records"))


def _score_map(rows: list[dict]) -> dict[str, dict[str, float]]:
    """strategy -> question -> total_score of the experiment strategies."""
    out: dict[str, dict[str, float]] = {s: {} for s in STRATEGY_IDS}
    for r in rows:
        if r["strategy"] in out:
            out[r["strategy"]][r["question_id"]] = float(r["total_score"])
    return out


def load_inputs(root: Path) -> dict:
    """The checked main-run inputs below ``root``: rankings, relevant sections, chunk counts,
    and the answer scores (mixed set and, where present, the LLM's values of every answer),
    and the question groups (type, construction class) of the checked questions frame, the
    author's totals (rows of the mixed set rated by him) and the files read."""
    paths = rebase(analysis_data.main_paths(), root)
    data = analysis_data.load(paths, main=True)
    qids, wanted = load_wanted(
        paths["questions_file"], paths["ground_truth_file"], paths["sections_file"]
    )
    chunk_files = rebase({**CHUNK_FILES, **CONTROL_CHUNK_FILES}, root)
    vector_files = rebase({**EMBEDDING_FILES, **CONTROL_EMBEDDING_FILES}, root)
    query_file = rebase(QUERY_EMBEDDINGS_FILE, root)
    retrieved = {",".join(STRATEGY_IDS): RETRIEVED_RESULTS_FILE, K1: CONTROL_RETRIEVED_FILE}
    catalogue = [paths["questions_file"], paths["ground_truth_file"], paths["sections_file"]]
    require_retrieved(
        paths["retrieval_runs_file"],
        chunk_files,
        vector_files,
        query_file,
        rebase(retrieved, root),
        catalogue,
    )
    ranked, total = rank_all(chunk_files, vector_files, query_file, qids)
    rows = data.scores.to_dict("records")
    human = [r for r in rows if r.get("rater") == hybrid.RATER_HUMAN]
    main_rule = data.retrieval[data.retrieval["rule"] == ANALYSIS_RULE]
    tokens = {
        s: {
            q: float(v)
            for q, v in main_rule[main_rule["strategy"] == s][
                ["question_id", "context_tokens"]
            ].itertuples(index=False)
        }
        for s in STRATEGY_IDS
    }
    llm = llm_score_map(data)
    return {
        "ranked": ranked,
        "wanted": wanted,
        "total": total,
        "scores": {
            "hybrid": _score_map(rows),
            "llm": llm,
        },
        # data.notes name the skipped parts of analyse.py (agreement tables, ...), not ours
        "notes": [],
        "groups": {
            column: dict(zip(data.questions["question_id"], data.questions[column], strict=True))
            for column in ("type", "difficulty")
        },
        "human": _score_map(human) if human else None,
        # context tokens of the top TOP_K per question and strategy (efficiency, ADR 0054)
        "tokens": tokens,
        # a fixed similarity threshold against the top TOP_K, over every ranked chunk
        "threshold": threshold_block(
            ranked,
            wanted,
            vector_files,
            query_file,
            list(STRATEGY_IDS),
            TOP_K,
            EXPLORE_THRESHOLD_MANY,
        )
        if ranked
        else None,  # fmt: skip
        # cosine curves of two rule-picked example questions (similarity figure, 4.5)
        "similarity": similarity_block(
            ranked,
            wanted,
            vector_files,
            query_file,
            EXPLORE_SIMILARITY_PAIR,
            EXPLORE_SIMILARITY_DEPTH,
            TOP_K,
        ),  # fmt: skip
        "files": {
            "questions": paths["questions_file"],
            "ground_truth": paths["ground_truth_file"],
            "sections": paths["sections_file"],
            "retrieval_runs": paths["retrieval_runs_file"],
            "chunks": chunk_files,
            "vectors": vector_files,
            "query": query_file,
            "scores": paths["scores_file"],
            "llm_scores": None if llm is None else paths["llm_scores_file"],
        },
    }


def reanalyse(out_dir: Path = EXPLORE_OUTPUT_DIR, root: Path = ROOT) -> dict:
    """Write the re-analysis below ``out_dir`` (tables/, figures/, config.EXPLORE_FILE's name);
    return it."""
    inputs = load_inputs(root)
    block = explore_report.build_reanalysis(
        inputs["ranked"],
        inputs["wanted"],
        inputs["total"],
        inputs["scores"],
        inputs["notes"],
        tokens=inputs.get("tokens"),
        similarity=inputs.get("similarity"),
        threshold=inputs.get("threshold"),
    )
    explore_report.write_figures(
        block, out_dir / FIGURES_DIR.relative_to(OUTPUT_DIR), block["notes"]
    )
    explore_report.write_tables(block, out_dir / TABLES_DIR.relative_to(OUTPUT_DIR))
    explore_report.write_json(block, out_dir / EXPLORE_FILE.relative_to(EXPLORE_OUTPUT_DIR))
    return block


def generate_condition(
    name: str, client=None, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT
) -> int:
    """Generate the answers of condition `name` into its set folder (`generate.generate` on
    `generate.pilot_paths`); return the number of answers. Model, reasoning effort, seed,
    price, k, K0 and fingerprint policy come from the condition of the stored preflight
    (`explore_sets.generation_condition`, checked before any paid call); then the cost gate:
    the condition's generation row of the estimate (`explore_sets.generation_estimate`) for the
    answers its journal does not hold yet must fit (`require_budget`; the journaled ones are in
    `spent_usd`). The ranking is
    the set's prefix of the main top-k (`explore_prefix`), the chunk files those below `root`."""
    cond = explore_sets.generation_condition(name, sets_dir, root, client)
    pending = explore_sets.generation_estimate(  # journaled answers are spent, not planned
        cond, root, done=explore_sets.generation_done(sets_dir / name)
    )
    explore_sets.require_budget(pending, sets_dir, f"{name}: Generierung")
    model = cond["model"]
    paths: dict[str, Any] = generate.pilot_paths(sets_dir / name) | {"legacy_retrieval": False}
    return generate.generate(
        functools.partial(llm_client.complete, client=client),
        lambda: llm_client.model_created(client, model=model),
        chunk_files={k: root / p.relative_to(ROOT) for k, p in CHUNK_FILES.items()},
        **paths,
        model=model,
        reasoning_effort=cond["reasoning_effort"],
        seed=cond["seed"],
        price=cond["price"],
        retrieval_step=explore_sets.PREFIX_STEP,
        with_control=cond["with_control"],
        strict_fingerprint=cond["strict_fingerprint"],
        k=cond["k"],
        extra={"condition": name, "label": "explorativ"},
    )


SCORES_STEP = "explore_scores"  # the set's scores.csv: the LLM's values, unblinded (ADR 0052)
SCAFFOLD_SKIPS = (
    "scores_file",
    "checks_file",
    "key_points_file",
)  # pilot_paths keys scaffold lacks


def _done(runs: Path, step: str, strategy: str, check: Callable[[], object]) -> bool:
    """Whether `step` ran for this set: False while `runs` holds no record of it; with a record,
    `check` (its files as they are now, its settings) must pass, any inconsistency is an error,
    never a reason to run the step again."""
    if latest_run(runs, step, strategy) is None:
        return False
    check()
    return True


def rate_condition(name: str, client=None, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT) -> dict:
    """Judge the answers of condition `name` with the LLM rater and write the set's LLM-only
    scores; return the counts and the budget check.

    Order: the checks of `explore_sets.rating_condition` (preflight, generated answers, one
    judge snapshot); the cost gate from the set's own answers (`explore_sets.rater_estimate`,
    `require_budget`) before any paid call; the blind scaffold of the set; `llm_rater.run` with
    the key-point freeze checked on the main item file below `root` (the set's runs carry that
    freeze); scores.csv in the format of llm_rater/scores.csv via `hybrid.llm_scores` (record
    SCORES_STEP); with K0 (mini-k5 only) its scaffold, the judge's control run and
    scores_control.csv as `hybrid.llm_control_scores`. A step whose record already covers its
    files is not run again (a restart after a stop pays for nothing twice); a set whose scores
    are complete is refused."""
    cond = explore_sets.rating_condition(name, sets_dir, root, client)
    set_dir = sets_dir / name
    freeze_items = root / SCORING_ITEMS_FILE.relative_to(ROOT)
    p = llm_rater.paths(set_dir) | {"freeze_items_file": freeze_items}
    h = hybrid.paths(set_dir) | {"llm_scores_file": set_dir / SCORES_FILE.name}
    c = control_k0.control_paths(set_dir)
    runs = p["runs_file"]
    final = [h["llm_scores_file"]] + ([c["control_scores_file"]] if cond["with_control"] else [])
    if all(f.exists() for f in final):
        raise FileExistsError(
            f"{set_dir}: {', '.join(f.name for f in final)} exist; a condition is rated once "
            "(ADR 0046, 0050, 0052)"
        )
    rated = _done(runs, llm_rater.STEP, EXPERIMENT, lambda: hybrid.require_llm_run(h))
    k0_rated = not cond["with_control"] or _done(
        runs,
        llm_rater.CONTROL_STEP,
        control_k0.CODE_SUFFIX,
        lambda: require_run(
            runs,
            llm_rater.CONTROL_STEP,
            control_k0.CODE_SUFFIX,
            [p["control_items_file"], p["key_points_file"]],
            [h["llm_control_checks_file"], h["llm_control_sheet_file"]],
        ),
    )
    estimate = (0.0 if rated else explore_sets.rater_estimate(name, sets_dir, root, False)) + (
        0.0 if k0_rated else explore_sets.rater_estimate(name, sets_dir, root, True)
    )
    budget = explore_sets.require_budget(estimate, sets_dir, f"{name}: LLM-Bewerter")
    if not rated:
        scaffold_args: dict[str, Any] = {
            k: v
            for k, v in evaluate_answers.pilot_paths(set_dir).items()
            if k not in SCAFFOLD_SKIPS
        }
        scaffold_args["chunk_files"] = {
            k: root / f.relative_to(ROOT) for k, f in CHUNK_FILES.items()
        }
        evaluate_answers.scaffold(**scaffold_args, answers_step=cond["answers_step"])
        llm_rater.run(p, client)
    scores_inputs = [h["llm_sheet_file"], h["llm_checks_file"], h["key_file"], h["key_points_file"]]
    if not _done(
        runs,
        SCORES_STEP,
        EXPERIMENT,
        lambda: require_run(runs, SCORES_STEP, EXPERIMENT, scores_inputs, [h["llm_scores_file"]]),
    ):
        write_csv(h["llm_scores_file"], SCORES_HEADER, hybrid.llm_scores(h, freeze_items))
        append_step_run(
            SCORES_STEP,
            EXPERIMENT,
            scores_inputs,
            [h["llm_scores_file"]],
            runs,
            extra={"condition": name, "rater": hybrid.RATER_LLM, "label": "explorativ"},
        )
    out = {"condition": name, "answers": len(read_csv(h["llm_scores_file"], SCORES_HEADER))}
    if cond["with_control"]:
        if not k0_rated:
            if not _done(
                runs,
                "scaffold",
                control_k0.CODE_SUFFIX,
                lambda: require_run(
                    runs, "scaffold", control_k0.CODE_SUFFIX, [], [p["control_items_file"]]
                ),
            ):
                control_k0.scaffold_control(
                    **{k: v for k, v in c.items() if k in control_k0.SCAFFOLD_KEYS},
                    answers_step=cond["answers_step"],  # main-k5: the main K0 answers, copied
                )
            llm_rater.run(p, client, control=True)
        hybrid.llm_control_scores(h)  # no closed-book verdicts: the set is no main catalogue
        out["control_answers"] = len(
            read_csv(c["control_scores_file"], control_k0.CONTROL_SCORES_HEADER)
        )
    return out | {"budget": budget}


def real_scorers() -> tuple[Callable[[tuple[str, ...]], ragas_eval.Scorer], Any]:
    """The RAGAS scorer factory over the real API (`ragas_client.make_scorer(client, metrics)`)
    and the recorder all its responses pass through; imported only here (the API key is read
    when the factory is called)."""
    from ragas_client import ApiRecorder, async_client, make_scorer

    recorder = ApiRecorder()
    return (lambda metrics: make_scorer(async_client(recorder), metrics=metrics)), recorder


def _journaled(journal: Path) -> int:
    """The (question, strategy) pairs a RAGAS journal already holds scores of."""
    if not journal.exists():
        return 0
    done = set()
    for line in journal.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:  # a torn last line: that batch is scored again
            break
        if entry.get("kind") == "batch":
            done |= {(i["question_id"], i["strategy"]) for i in entry["items"]}
    return len(done)


def ragas_condition(
    name: str,
    client=None,
    scorer_factory: Callable[[tuple[str, ...]], ragas_eval.Scorer] | None = None,
    recorder=None,
    sets_dir: Path = EXPLORE_DIR,
    root: Path = ROOT,
) -> dict:
    """Score the answers of condition `name` with RAGAS, only the metrics the condition
    measures (`ragas_metrics`: the answer metrics everywhere, the context metrics in luna-k1,
    luna-k3 and main-k5); the other columns stay empty with their reason
    (`ragas_eval.run(metrics=...)`). Return the counts and the budget check.

    Order: the checks of `explore_sets.ragas_condition` (preflight, answers, main-k5 when the
    judge changed, one RAGAS judge snapshot); the set's LLM scores done (record SCORES_STEP);
    no ragas_scores.csv yet; the cost gate (`explore_sets.ragas_estimate` for what the journal
    does not hold yet, `require_budget`); then `ragas_eval.run` on the set with the answer
    record of the condition, SCORES_STEP as the scored step and the chunk files below `root`.
    A restart takes every journaled score and pays for none twice. `scorer_factory` (metrics ->
    scorer) and `recorder` default to the real API (`real_scorers`)."""
    cond = explore_sets.ragas_condition(name, sets_dir, root, client)
    set_dir = sets_dir / name
    paths = ragas_eval.set_paths(set_dir)
    runs = set_dir / PILOT_RUNS_FILE_NAME
    if paths["runs_file"] != runs:
        raise RuntimeError(f"{set_dir} resolves to the main catalogue; it is no stress-test set")
    if latest_run(runs, SCORES_STEP, EXPERIMENT) is None:
        raise RuntimeError(
            f"{set_dir} has no {SCORES_STEP} record: run `uv run python src/explore.py --mode "
            f"rate --condition {name}` first; RAGAS comes after the LLM scoring (ADR 0052)"
        )
    out_file = paths["out_file"]
    if out_file.exists():
        raise FileExistsError(f"{out_file} exists; a condition is scored by RAGAS once (ADR 0047)")
    answers = read_csv(paths["answers_file"], generate.ANSWERS_HEADER)
    total = sum(1 for r in answers if r["strategy"] in STRATEGY_IDS)
    journal = out_file.with_name(out_file.stem + RAGAS_JOURNAL_SUFFIX)
    pending = max(total - _journaled(journal), 0)
    estimate = explore_sets.ragas_estimate(name, sets_dir, root) * pending / max(total, 1)
    budget = explore_sets.require_budget(estimate, sets_dir, f"{name}: RAGAS")
    paths |= rebase(
        {
            "chunk_files": dict(CHUNK_FILES),
            "sections_file": SECTIONS_FILE,
            "documents_file": DOCUMENTS_FILE,
        },
        root,
    )
    if scorer_factory is None:
        scorer_factory, recorder = real_scorers()
    elif recorder is None:
        raise ValueError("a scorer_factory needs the recorder its client reports to")
    metrics = tuple(cond["ragas_metrics"])
    count = ragas_eval.run(
        scorer_factory(metrics),
        recorder,
        lambda: llm_client.model_created(client, model=RAGAS_JUDGE_MODEL),
        paths,
        main=False,
        metrics=metrics,
        answers_step=cond["answers_step"],
        scored_step=SCORES_STEP,
        extra={"condition": name, "label": "explorativ"},
    )
    return {"condition": name, "rows": count, "metrics": list(metrics), "budget": budget}


# ---------------------------------------------------------------- stress-test analysis

STRESS_GENERATORS = ("luna", "mini")  # name prefixes of the conditions (explore_sets.conditions)
CONTROL_STEP = "summarise_control"  # the record of a scores_control.csv (control_k0)
RAGAS_STEP = "ragas"


def _shown(path: Path, root: Path, sets_dir: Path) -> str:
    """A path as explore.json names it: below the sets folder or the checkout, never this
    machine's absolute path (the repo is public)."""
    if path.is_relative_to(sets_dir):
        return (EXPLORE_DIR.relative_to(ROOT) / path.relative_to(sets_dir)).as_posix()
    if path.is_relative_to(root):
        return path.relative_to(root).as_posix()
    return path.name


class _StressFiles:
    """Reads the stress-test inputs, each only as the record that wrote it hashed it: a set's
    file against the set's runs.jsonl, a main-run file against the main generation runs; a set
    judged by another snapshot than the preflight saw is refused (one instrument per
    comparison). A missing file is None (the analysis notes it), a changed one an error."""

    def __init__(self, pre: dict, sets_dir: Path, root: Path):
        self.sets_dir, self.root = sets_dir, root
        self.main_runs = root / GENERATION_RUNS_FILE.relative_to(ROOT)
        self.judge = pre["created"][LLM_RATER_MODEL]["now"]
        self.ragas_judge = pre["created"][RAGAS_JUDGE_MODEL]["now"]

    def _runs(self, path: Path) -> Path | None:
        """The set's runs file, or None for a file of the main run."""
        return path.parent / PILOT_RUNS_FILE_NAME if path.is_relative_to(self.sets_dir) else None

    def _judged(self, runs: Path, step: str, strategy: str, expected: str) -> None:
        record = latest_run(runs, step, strategy)
        if record is None or record.get("model_created") != expected:
            got = None if record is None else record.get("model_created")
            raise RuntimeError(
                f"{runs.parent.name}: the {step} judge snapshot {got} is not the one of the "
                f"preflight ({expected}); a comparison never spans two judges (ADR 0052)"
            )

    def require_one_snapshot(self, pre: dict, conds: dict[str, dict]) -> None:
        """Every set of `conds` (the conditions the preflight runs) that was generated used
        the condition's model and one creation time of it, the one the preflight saw where it
        names the model (`generation_condition` checked this before each generation; checked
        again here, as the analysis reads the sets as they are now). Sets of no such condition
        (left from an earlier preflight, or dropped) are no input and not looked at."""
        seen: dict[str, dict[str, list[str]]] = {}
        for model, c in pre.get("created", {}).items():
            if c.get("now"):
                seen.setdefault(model, {}).setdefault(c["now"], []).append("preflight")
        for name, cond in sorted(conds.items()):
            record = latest_run(self.sets_dir / name / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
            if record is not None and record.get("model") != cond["model"]:
                raise RuntimeError(
                    f"{name} was generated with {record.get('model')}, the preflight names "
                    f"{cond['model']} for it; regenerate the set (ADR 0052)"
                )
            if record is not None:
                created = str(record.get("model_created"))
                seen.setdefault(record.get("model"), {}).setdefault(created, []).append(name)
        for model, times in seen.items():
            if len(times) > 1:
                parts = "; ".join(f"{t}: {', '.join(n)}" for t, n in sorted(times.items()))
                raise RuntimeError(
                    f"{model} was generated as more than one snapshot ({parts}); a comparison "
                    "never spans two snapshots of one model (ADR 0052)"
                )

    def scores(self, path: Path) -> list[dict] | None:
        """LLM-only C1-C3 scores: a set's scores.csv (record SCORES_STEP) or the main run's
        llm_rater/scores.csv (the LLM outputs of the latest hybrid_summarise record), never
        the mixed scores.csv."""
        if not path.exists():
            return None
        runs = self._runs(path)
        if runs is None:
            record = latest_run(self.main_runs, hybrid.SUMMARISE_STEP, hybrid.STRATEGY)
            if (record or {}).get("llm_outputs_sha256", {}).get(path.name) != sha256_of(path):
                raise RuntimeError(
                    f"{_shown(path, self.root, self.sets_dir)} differs from the LLM outputs of "
                    f"the latest {hybrid.SUMMARISE_STEP} run; run src/hybrid.py --mode summarise"
                )
        else:
            require_run(runs, SCORES_STEP, EXPERIMENT, [], [path])
            self._judged(runs, llm_rater.STEP, EXPERIMENT, self.judge)
        return read_csv(path, SCORES_HEADER)

    def control(self, path: Path) -> list[dict] | None:
        """LLM-only K0 scores (record summarise_control of the set or of the main run)."""
        if not path.exists():
            return None
        runs = self._runs(path)
        require_run(runs or self.main_runs, CONTROL_STEP, K0, [], [path])
        if runs is not None:
            self._judged(runs, llm_rater.CONTROL_STEP, K0, self.judge)
        return read_csv(path, control_k0.CONTROL_SCORES_HEADER)

    def ragas(self, path: Path) -> list[dict] | None:
        """A ragas_scores.csv (record ragas of the set or of the main run)."""
        if not path.exists():
            return None
        runs = self._runs(path)
        require_run(runs or self.main_runs, RAGAS_STEP, EXPERIMENT, [], [path])
        if runs is not None:
            self._judged(runs, RAGAS_STEP, EXPERIMENT, self.ragas_judge)
        return read_csv(path, ragas_eval.RAGAS_HEADER)


def _per_question(rows: list[dict], strategies: Iterable[str], columns: list[str]) -> dict:
    """strategy -> question -> column -> value."""
    out: dict[str, dict[str, dict[str, float]]] = {s: {} for s in strategies}
    for r in rows:
        if r["strategy"] in out:
            out[r["strategy"]][r["question_id"]] = {c: float(r[c]) for c in columns}
    return out


def _ragas_values(rows: list[dict], metric: str) -> dict[str, dict[str, float]]:
    """strategy -> question -> value of `metric`; empty cells (not measured, NaN with its
    reason) are left out."""
    out: dict[str, dict[str, float]] = {s: {} for s in STRATEGY_IDS}
    for r in rows:
        if r["strategy"] in out and r[metric] != "":
            out[r["strategy"]][r["question_id"]] = float(r[metric])
    return out


def load_stress(sets_dir: Path = EXPLORE_DIR, root: Path = ROOT) -> dict:
    """The stress-test inputs of every cell (generator x k) as the stored preflight fixes them:
    LLM-only scores, K0 per generator and RAGAS, the answer model's k = TOP_K cell and its K0
    from the resolvers of `explore_sets` (main run, main-k5 or luna-k5, all four preflight
    states); a missing file is noted, never guessed."""
    pre_file = sets_dir / STRESS_PREFLIGHT_FILE.name
    if not pre_file.exists():
        raise RuntimeError(
            f"{_shown(pre_file, root, sets_dir)} not found: no stress test ran (run `uv run "
            "python src/explore.py --mode preflight` first, ADR 0052)"
        )
    pre = json.loads(pre_file.read_text(encoding="utf-8"))
    if pre.get("over_budget"):
        raise RuntimeError(
            f"{_shown(pre_file, root, sets_dir)}: Schätzung über Budget ({pre.get('estimate_usd')} "
            f"USD > {pre.get('budget_usd')} USD); unter dieser Vorabprüfung lief keine Bedingung, "
            "es gibt nichts auszuwerten (ADR 0052)"
        )
    # the stored preflight is authoritative: its flags pick the conditions and resolvers, its
    # dropped list is never read (even if files of it lie around), other sets are no input
    dropped = set(pre.get("dropped", []))
    planned = {
        name: cond
        for name, cond in explore_sets.conditions(
            pre["weak_model"],
            pre["luna_changed"],
            pre["judge_changed"],
            pre.get("rerate_main_k5", False),
        ).items()
        if name not in dropped
    }
    files = _StressFiles(pre, sets_dir, root)
    files.require_one_snapshot(pre, planned)
    generators = {"luna": LLM_MODEL, "mini": pre["weak_model"]}
    ks = sorted({*STRESS_TOP_KS, TOP_K})
    k5_ragas = explore_sets.k5_cell_ragas_files(pre, sets_dir, root)
    criteria = [*RUBRIC_CRITERIA, "total_score"]
    notes: list[str] = []
    shown = functools.partial(_shown, root=root, sets_dir=sets_dir)

    def ragas_block(sources: dict[str, Path], what: str) -> dict:
        """metric -> strategy -> question -> value; one note per missing file."""
        out, missing = {}, {}
        for metric, path in sources.items():
            rows = files.ragas(path)
            if rows is None:
                missing.setdefault(path, []).append(metric)
                continue
            out[metric] = _ragas_values(rows, metric)
        for path, metrics in missing.items():
            notes.append(f"{what}: RAGAS fehlt ({shown(path)}), {', '.join(metrics)} entfällt")
        return out

    answers, ragas, sources = {}, {}, {}
    for g in STRESS_GENERATORS:
        for k in ks:
            name = f"{g}-k{k}"
            set_dir = sets_dir / name
            if name in dropped:  # never loaded nor validated: the cell stays empty
                notes.append(f"{name}: {STRESS_DROPPED_NOTE}")
                answers[name], ragas[name] = None, {}
                sources[name] = {"dropped": True}
                continue
            reused = (g, k) == ("luna", TOP_K)
            scores_file = (
                explore_sets.k5_cell_scores_file(pre, sets_dir, root)
                if reused
                else set_dir / SCORES_FILE.name
            )
            rows = files.scores(scores_file)
            if rows is None:
                notes.append(f"{name}: {shown(scores_file)} fehlt, Bedingung nicht ausgewertet")
            answers[name] = None if rows is None else _per_question(rows, STRATEGY_IDS, criteria)
            ragas_files = {
                m: k5_ragas[m] if reused else set_dir / RAGAS_SCORES_FILE.name
                for m in STRESS_RAGAS_ANSWER_METRICS
            }
            ragas[name] = ragas_block(ragas_files, name)
            sources[name] = {
                "scores": shown(scores_file),
                "ragas": {m: shown(p) for m, p in ragas_files.items()},
            }
    context, context_sources = {}, {}
    for k in ks:  # the context metrics depend on the retrieval only: once per k
        context_files = {
            m: k5_ragas[m] if k == TOP_K else sets_dir / f"luna-k{k}" / RAGAS_SCORES_FILE.name
            for m in STRESS_RAGAS_CONTEXT_METRICS
        }
        source = f"luna-k{k}"
        if k != TOP_K and source in dropped:  # never loaded: the context cells stay empty
            notes.append(f"Kontext k = {k}: {STRESS_DROPPED_NOTE} ({source})")
            context[k], context_sources[k] = {}, {"dropped": True}
            continue
        context[k] = ragas_block(context_files, f"Kontext k = {k}")
        context_sources[k] = {m: shown(p) for m, p in context_files.items()}
    k0_files = {
        "luna": explore_sets.k0_cell_scores_file(pre, sets_dir, root),
        "mini": sets_dir / f"mini-k{TOP_K}" / SCORES_CONTROL_FILE.name,
    }
    k0 = {}
    for g, path in k0_files.items():
        rows = files.control(path)
        if rows is None:
            notes.append(f"K0 {g}: {shown(path)} fehlt, Vergleich mit K0 entfällt")
        k0[g] = (
            None
            if rows is None
            else _per_question(rows, (K0,), [*CONTROL_CRITERIA, "total_score"])[K0]
        )
    return {
        "preflight": {
            key: pre.get(key)
            for key in ("time", "luna_changed", "judge_changed", "rerate_main_k5", "weak_model")
        }
        | {"dropped": list(pre.get("dropped", []))},
        "generators": generators,
        "ks": ks,
        "answers": answers,
        "ragas": ragas,
        "context": context,
        "k0": k0,
        "sources": {
            "conditions": sources,
            "context": context_sources,
            "k0": {g: shown(p) for g, p in k0_files.items()},
        },
        "notes": notes,
    }


def analyse_stress(
    out_dir: Path = EXPLORE_OUTPUT_DIR, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT
) -> dict:
    """The stress-test analysis (`explore_report.build_stress` on `load_stress`): tables and
    figures below ``out_dir`` and the ``stress`` key of explore.json (other keys stay); return
    the block."""
    block = explore_report.build_stress(load_stress(sets_dir, root))
    explore_report.write_stress_figures(
        block, out_dir / FIGURES_DIR.relative_to(OUTPUT_DIR), block["notes"]
    )
    explore_report.write_stress_tables(block, out_dir / TABLES_DIR.relative_to(OUTPUT_DIR))
    explore_report.write_json(
        block, out_dir / EXPLORE_FILE.relative_to(EXPLORE_OUTPUT_DIR), key="stress"
    )
    return block


def _shown_all(obj, root: Path, sets_dir: Path):
    """`_shown` over the paths of a nested dict (``None`` stays)."""
    if isinstance(obj, dict):
        return {k: _shown_all(v, root, sets_dir) for k, v in obj.items()}
    return None if obj is None else _shown(obj, root, sets_dir)


def load_classes(sets_dir: Path = EXPLORE_DIR, root: Path = ROOT) -> dict:
    """The inputs of `explore_classes.build_classes`, composed of the checked loaders: answers,
    generators, sources and notes of the stress cells (`load_stress`), ranking, ground truth,
    question groups, the mixed set, the author's and the LLM's totals of the main run
    (`load_inputs`); the main-run files join the sources under ``main``."""
    stress = load_stress(sets_dir, root)
    main = load_inputs(root)
    return {
        "answers": stress["answers"],
        "cells": [f"{g}-k{k}" for g in STRESS_GENERATORS for k in stress["ks"]],
        "generators": stress["generators"],
        "groups": main["groups"],
        "mixed": main["scores"]["hybrid"],
        "human": main["human"],
        "llm": main["scores"]["llm"],
        "ranked": main["ranked"],
        "wanted": main["wanted"],
        "sources": stress["sources"] | {"main": _shown_all(main["files"], root, sets_dir)},
        "notes": stress["notes"],
        "main_cell": f"luna-k{TOP_K}",  # the answer model's main-run cell, as load_stress names it
    }


def analyse_classes(
    out_dir: Path = EXPLORE_OUTPUT_DIR, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT
) -> dict:
    """The question-class analysis (`explore_classes.build_classes` on `load_classes`): tables
    and figures below ``out_dir`` and the ``classes`` key of explore.json (other keys stay);
    return the block."""
    block = explore_classes.build_classes(load_classes(sets_dir, root))
    explore_classes_report.write_classes_figures(
        block, out_dir / FIGURES_DIR.relative_to(OUTPUT_DIR), block["notes"]
    )
    explore_classes_report.write_classes_tables(block, out_dir / TABLES_DIR.relative_to(OUTPUT_DIR))
    explore_report.write_json(
        block, out_dir / EXPLORE_FILE.relative_to(EXPLORE_OUTPUT_DIR), key="classes"
    )
    return block


def load_robustness(sets_dir: Path = EXPLORE_DIR, root: Path = ROOT) -> dict:
    """The inputs of `explore_robust.build_robustness`, composed of the checked loaders: the
    stress cells, generators, sources and notes (`load_stress`), ranking, ground truth, the mixed
    and the LLM totals and the author's totals of the main run (`load_inputs`), and from
    `analysis_data.load` the check rows of both sets (``checks``, ``checks_llm``; they carry the
    blinded codes, `build_robustness` never copies them) and the pairing of the author's and the
    LLM's checks (``llm_rating["paired"]``). The main-run files join the sources under ``main``."""
    stress = load_stress(sets_dir, root)
    main = load_inputs(root)
    paths = rebase(analysis_data.main_paths(), root)
    data = analysis_data.load(paths, main=True)
    checks_files = {
        "checks": None if data.checks is None else paths["scoring_checks_file"],
        "llm_checks": None
        if data.checks_llm is None
        else paths["llm_rater_dir"] / SCORING_CHECKS_FILE.name,
    }
    return {
        "answers": stress["answers"],
        "generators": stress["generators"],
        "ranked": main["ranked"],
        "wanted": main["wanted"],
        "scores": main["scores"],
        "human": main["human"],
        "checks": data.checks,
        "checks_llm": data.checks_llm,
        "paired": None if data.llm_rating is None else data.llm_rating["paired"],
        "sources": stress["sources"]
        | {"main": _shown_all(main["files"] | checks_files, root, sets_dir)},
        "notes": stress["notes"],
    }


def analyse_robustness(
    out_dir: Path = EXPLORE_OUTPUT_DIR, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT
) -> dict:
    """The robustness analysis (`explore_robust.build_robustness` on `load_robustness`): tables
    below ``out_dir`` and the ``robustness`` key of explore.json (other keys stay); return the
    block."""
    block = explore_robust.build_robustness(load_robustness(sets_dir, root))
    explore_robust_report.write_robust_tables(block, out_dir / TABLES_DIR.relative_to(OUTPUT_DIR))
    explore_report.write_json(
        block, out_dir / EXPLORE_FILE.relative_to(EXPLORE_OUTPUT_DIR), key="robustness"
    )
    return block


# ---------------------------------------------------------------- robustness runs (ADR 0053)

RUNS_CRITERIA = [*RUBRIC_CRITERIA, "total_score"]
RUNS_DROPPED_NOTE = "von der Vorabprüfung weggelassen, Werte leer"
RUNS_MINI_NOTE = "mini-k5 (Stresstest) fehlt: c3tok-mini ohne Vergleichszelle"  # its C1-C3 at TOP_K
RUNS_UNWRITTEN_NOTE = (
    "Richter aufgezeichnet, Werte-Datei fehlt: `--mode runs-rate --run {run}` erneut ausführen "
    "(zahlt nichts mehr), Werte leer"
)


def load_small_ranking(robust_dir: Path, root: Path, qids: list[str]) -> Rankings | None:
    """E's ranking (C1-C3 and K1, every chunk, as `rank_all` ranks the main vectors) from the
    vectors of EMBED_SMALL_MODEL below `robust_dir`/ROBUST_EMBED_RUN; None until E finished.
    Refused unless its record covers the chunk, question and vector files as they are now and
    the query vectors name EMBED_SMALL_MODEL; `rankings` refuses chunk vectors of another
    model (ADR 0053)."""
    if not explore_runs.finished(robust_dir, ROBUST_EMBED_RUN):
        return None
    out = robust_dir / ROBUST_EMBED_RUN
    chunk_files = rebase({**CHUNK_FILES, **CONTROL_CHUNK_FILES}, root)
    vector_files = {
        k: out / p.name for k, p in {**EMBEDDING_FILES, **CONTROL_EMBEDDING_FILES}.items()
    }
    query_file = out / QUERY_EMBEDDINGS_FILE.name
    require_run(
        out / PILOT_RUNS_FILE_NAME,
        explore_runs.EMBED_STEP,
        EXPERIMENT,
        [*chunk_files.values(), rebase(QUESTIONS_FILE, root)],
        [*vector_files.values(), query_file],
    )
    with np.load(query_file) as data:
        model = str(data["model"]) if "model" in data.files else None
    if model != EMBED_SMALL_MODEL:
        raise RuntimeError(f"{query_file} holds vectors of {model}, not {EMBED_SMALL_MODEL}")
    ranked, _ = rank_all(chunk_files, vector_files, query_file, qids)
    return ranked


def _last_record(runs: Path, step: str) -> dict | None:
    """The latest record of `step` over any strategy (a C3-only set records C3)."""
    if not runs.exists():
        return None
    records = [json.loads(line) for line in runs.read_text(encoding="utf-8").splitlines() if line]
    matching = [r for r in records if r.get("step") == step]
    return matching[-1] if matching else None


def _recorded(runs: Path, path: Path) -> Path:
    """`path`, refused unless the latest record of its set that hashed it has its bytes now."""
    records = [json.loads(line) for line in runs.read_text(encoding="utf-8").splitlines() if line]
    hashed = [r for r in records if path.name in r.get("outputs_sha256", {})]
    if not hashed or hashed[-1]["outputs_sha256"][path.name] != sha256_of(path):
        raise RuntimeError(
            f"{path.parent.name}/{path.name} differs from the record that wrote it (or none did); "
            "a robustness set is analysed only as its run recorded it (ADR 0053)"
        )
    return path


def _same_snapshot(record: dict | None, model: str, created: str | None, what: str) -> None:
    if record is None or record.get("model") != model or record.get("model_created") != created:
        got = None if record is None else (record.get("model"), record.get("model_created"))
        raise RuntimeError(
            f"{what}: snapshot {got} is not {model} of {created}; a comparison never spans two "
            "snapshots (ADR 0052, 0053)"
        )


def _robust_run(name: str, set_dir: Path, ref: dict) -> dict:
    """One finished robustness set: its LLM-only scores (and K0, context), each file as its
    record hashed it, the judge (and generator) the snapshot its comparison needs."""
    run = ROBUST_RUNS[name]
    runs = set_dir / PILOT_RUNS_FILE_NAME
    judge = _last_record(runs, llm_rater.STEP)
    if run["judge"] == LLM_RATER_MODEL:  # compared with the main run's judge-1 values
        _same_snapshot(judge, LLM_RATER_MODEL, ref["judge_created"], f"{name} judge")
    elif judge is None or judge.get("model") != run["judge"]:
        raise RuntimeError(f"{name}: judged by {(judge or {}).get('model')}, not {run['judge']}")
    # without its comparison cell (no stress test for the weak model) nothing is compared, so
    # there is no snapshot to match: the run is read, its reference stays None (noted)
    if run["kind"] == "generate" and ref["cells"].get(run["generator"]) is not None:
        created = ref["generated"].get(run["generator"])
        _same_snapshot(_last_record(runs, "generate"), run["generator"], created,
                       f"{name} generator")  # fmt: skip
    rows = read_csv(_recorded(runs, set_dir / SCORES_FILE.name), SCORES_HEADER)
    out: dict[str, Any] = {
        "scores": _per_question(rows, run["strategies"], RUNS_CRITERIA),
        "control": None,
        "context": None,
        "generator": run["generator"],
        "reference": None,
        "model": judge.get("model"),
    }
    if run["with_control"]:
        control = _recorded(runs, set_dir / SCORES_CONTROL_FILE.name)
        rows = read_csv(control, control_k0.CONTROL_SCORES_HEADER)
        out["control"] = _per_question(rows, (K0,), [*CONTROL_CRITERIA, "total_score"])[K0]
    if run["context"] == ROBUST_CONTEXT_C3TOK:
        context = _recorded(runs, set_dir / C3TOK_CONTEXT_FILE_NAME)
        out["context"] = read_csv(context, explore_runs.C3TOK_HEADER)
        out["reference"] = ref["cells"].get(run["generator"])
    return out


def _judge2_pairings(set_dir: Path, paths: dict, human: list[str] | None) -> dict:
    """Judge 2's checks and sheet paired with judge 1's (every answer) and the human's (his
    questions), by code: refused unless judge 2 rated the main run's items against its key
    points (`agreement.require_same_inputs`), so a code names the same answer in both."""
    runs = set_dir / PILOT_RUNS_FILE_NAME
    folder = set_dir / LLM_RATER_DIR.name
    checks = read_csv(_recorded(runs, folder / SCORING_CHECKS_FILE.name), CHECKS_HEADER)
    sheet = read_csv(_recorded(runs, folder / SCORING_SHEET_FILE.name), SHEET_HEADER)
    agreement.require_same_inputs(
        analysis_data._read_items(paths["scoring_items_file"]),
        analysis_data._read_items(set_dir / SCORING_ITEMS_FILE.name),
        read_csv(paths["key_points_file"], KEY_POINTS_HEADER),
        read_csv(set_dir / KEY_POINTS_FILE.name, KEY_POINTS_HEADER),
    )
    llm_dir = paths["llm_rater_dir"]
    judge1 = [
        read_csv(llm_dir / SCORING_CHECKS_FILE.name, CHECKS_HEADER),
        read_csv(llm_dir / SCORING_SHEET_FILE.name, SHEET_HEADER),
    ]
    out = {"judge2_judge1": agreement.pair(*judge1, checks, sheet), "judge2_human": None}
    if human:
        mine = [r for r in checks if r["code"].rsplit("-", 1)[0] in human]
        out["judge2_human"] = agreement.pair(
            read_csv(paths["scoring_checks_file"], CHECKS_HEADER),
            read_csv(paths["scoring_sheet_file"], SHEET_HEADER),
            mine,
            [r for r in sheet if r["question_id"] in human],
        )
    return out


def _mini_reference(sets_dir: Path, root: Path, notes: list[str]) -> tuple[dict | None, str | None]:
    """The weak model's stress cell at TOP_K (C1-C3, LLM-only, checked by `load_stress`) and
    its generation snapshot; (None, None) with a note when no stress test is there."""
    name = explore_runs.weak_reference_condition()
    if not (sets_dir / STRESS_PREFLIGHT_FILE.name).exists():
        notes.append(RUNS_MINI_NOTE)
        return None, None
    cell = load_stress(sets_dir, root)["answers"].get(name)
    if cell is None:
        notes.append(RUNS_MINI_NOTE)
    record = latest_run(sets_dir / name / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
    return cell, (record or {}).get("model_created")


def load_runs(
    robust_dir: Path = ROBUST_DIR, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT
) -> dict:
    """The inputs of `explore_runs_report.build_runs`: the main run's checked inputs
    (`load_inputs`, `analysis_data.load`: LLM-only, human and K0 values, ranking, groups), every
    finished robustness set below ``robust_dir`` (`explore_runs.finished`; a dropped or
    unfinished run is None), judge 2's pairings, the top-TOP_K context tokens per strategy and
    question, and the weak model's stress cell for c3tok-mini. E's small-model ranking comes from
    `load_small_ranking` (``embedding["small"]`` is None until E finished, noted by the
    analysis)."""
    main = load_inputs(root)
    paths = rebase(analysis_data.main_paths(), root)
    data = analysis_data.load(paths, main=True)
    notes: list[str] = []
    llm = (
        None
        if data.scores_llm is None
        else _per_question(data.scores_llm.to_dict("records"), STRATEGY_IDS, RUNS_CRITERIA)
    )
    rows = [r for r in data.scores.to_dict("records") if r.get("rater") == hybrid.RATER_HUMAN]
    human = _per_question(rows, STRATEGY_IDS, RUNS_CRITERIA) if rows else None
    k0 = (
        None
        if data.scores_control is None
        else _per_question(
            data.scores_control.to_dict("records"), (K0,), [*CONTROL_CRITERIA, "total_score"]
        )[K0]
    )
    main_runs = paths["generation_runs_file"]
    mini, mini_created = _mini_reference(sets_dir, root, notes)
    ref = {
        "judge_created": (latest_run(main_runs, llm_rater.STEP, EXPERIMENT) or {}).get(
            "model_created"
        ),
        "generated": {
            LLM_MODEL: (latest_run(main_runs, "generate", EXPERIMENT) or {}).get("model_created"),
            STRESS_WEAK_MODEL: mini_created,
        },
        "cells": {LLM_MODEL: llm, STRESS_WEAK_MODEL: mini},
    }
    pre_file = robust_dir / ROBUST_PREFLIGHT_FILE.name
    dropped = (
        set(json.loads(pre_file.read_text(encoding="utf-8")).get("dropped", []))
        if pre_file.exists()
        else set()
    )
    runs: dict[str, dict | None] = {}
    for name in ROBUST_RUNS:
        if name in dropped:
            notes.append(f"{name}: {RUNS_DROPPED_NOTE}")
            runs[name] = None
        elif explore_runs.finished(robust_dir, name):
            runs[name] = _robust_run(name, robust_dir / name, ref)
        else:
            if explore_runs.paid_done(robust_dir, name):  # judged, its values not written yet
                notes.append(f"{name}: {RUNS_UNWRITTEN_NOTE.format(run=name)}")
            runs[name] = None
    paired = {"judge2_judge1": None, "judge2_human": None}
    if runs.get("judge2-main") is not None:
        paired = _judge2_pairings(robust_dir / "judge2-main", paths, data.human_questions)
    paired["judge1_human"] = None if data.llm_rating is None else data.llm_rating["paired"]
    ranked = main["ranked"]
    qids = sorted({q for q, _ in ranked})
    tokens = {
        s: {q: sum(c["end_token"] - c["start_token"] for c in ranked[(q, s)][:TOP_K]) for q in qids}
        for s in STRATEGY_IDS
    }
    return {
        "main": {"llm": llm, "human": human, "k0": k0},
        "runs": runs,
        "paired": paired,
        "groups": main["groups"],
        "tokens": tokens,
        "embedding": {
            "small": load_small_ranking(robust_dir, root, sorted(main["wanted"])),
            "large": ranked,
            "wanted": main["wanted"],
            "total": main["total"],
        },
        "sources": {"main": _shown_all(main["files"], root, sets_dir)}
        | {
            "runs": {
                n: _shown(robust_dir / n, root, sets_dir) for n, r in runs.items() if r is not None
            }
        },
        "notes": notes,
    }


def analyse_runs(
    out_dir: Path = EXPLORE_OUTPUT_DIR,
    robust_dir: Path = ROBUST_DIR,
    sets_dir: Path = EXPLORE_DIR,
    root: Path = ROOT,
) -> dict:
    """The robustness-run analysis (`explore_runs_report.build_runs` on `load_runs`): figures and
    tables below ``out_dir`` and the ``robust_runs`` key of explore.json (other keys stay)."""
    block = explore_runs_report.build_runs(load_runs(robust_dir, sets_dir, root))
    explore_runs_report.write_runs_figures(
        block, out_dir / FIGURES_DIR.relative_to(OUTPUT_DIR), block["notes"]
    )
    explore_runs_report.write_runs_tables(block, out_dir / TABLES_DIR.relative_to(OUTPUT_DIR))
    explore_report.write_json(
        block, out_dir / EXPLORE_FILE.relative_to(EXPLORE_OUTPUT_DIR), key="robust_runs"
    )
    return block


def robust_client():
    """The OpenAI client of the robustness modes (reads the API key; tests replace it)."""
    from embedding_client import _openai_client

    return _openai_client()


def _spent(robust_dir: Path) -> str:
    return (
        f"bisher {explore_runs.spent_usd(robust_dir):.2f} USD, Budget {ROBUST_BUDGET_USD:.2f} USD"
    )


def runs_mode(args, p: argparse.ArgumentParser) -> int:
    """The modes of the robustness runs except runs-analyse (ADR 0053)."""
    if args.mode == "runs-preflight":
        explore_runs.runs_preflight(robust_client(), args.root, args.robust, drop=args.drop)
        print(f"{ROBUST_PREFLIGHT_FILE.name} -> {args.robust}")
        return 0
    if args.mode == "runs-prepare":
        names = [args.run] if args.run else explore_runs.stored_preflight(args.robust)["runs"]
        for name in names:
            if not args.run and (args.robust / name).exists():
                print(f"{name}: prepared already ({args.robust / name})")
                continue
            print(f"{name} -> {explore_runs.prepare_run(name, args.root, args.robust)}")
        return 0
    if args.mode in ("runs-generate", "runs-rate") and not args.run:
        p.error(f"--mode {args.mode} needs --run NAME")
    require_clean_tree()  # the record names exactly the code that ran (ADR 0050)
    import logging

    logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("openai").setLevel(logging.INFO)  # shows each SDK retry (ADR 0050)
    client = robust_client()
    if args.mode == "runs-generate":
        count = explore_runs.generate_run(args.run, client, args.robust, args.root)
        print(f"{args.run}: {count} answers -> {args.robust / args.run} ({_spent(args.robust)})")
    elif args.mode == "runs-rate":
        done = explore_runs.rate_run(args.run, client, args.robust, args.root)
        print(
            f"{args.run}: {done['answers']} LLM-only scores -> "
            f"{args.robust / args.run / SCORES_FILE.name}"
            + (f", K0 {done['control_answers']}" if "control_answers" in done else "")
            + f" ({_spent(args.robust)})"
        )
    else:
        record = explore_runs.embed_run(client, args.root, args.robust)
        print(
            f"{ROBUST_EMBED_RUN}: {record['input_tokens']} tokens, {record['cost_usd']:.4f} USD -> "
            f"{args.robust / ROBUST_EMBED_RUN} ({_spent(args.robust)})"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Exploratory analysis, stress test and robustness runs (ADR 0052-0054)."
    )
    p.add_argument("--mode", choices=MODES, required=True)
    p.add_argument("--out", type=Path, default=EXPLORE_OUTPUT_DIR, help="output folder")
    p.add_argument(
        "--root", type=Path, default=ROOT, help="checkout whose data/ is read (default: this one)"
    )
    p.add_argument(
        "--condition",
        choices=sorted(explore_sets.known_conditions()),
        help="prepare: one condition (default: every condition of explore_sets.CONDITIONS); "
        "generate, rate, ragas: the condition (required)",
    )
    p.add_argument("--sets", type=Path, default=EXPLORE_DIR, help="folder of the sets")
    p.add_argument(
        "--drop",
        type=int,
        default=0,
        help="preflight: leave out the first N conditions of config.STRESS_DROP_ORDER "
        f"({', '.join(STRESS_DROP_ORDER)}) when the budget is short; runs-preflight: the first N "
        "runs of config.ROBUST_DROP_ORDER; recorded in preflight.json",
    )
    p.add_argument("--robust", type=Path, default=ROBUST_DIR, help="folder of the robustness sets")
    p.add_argument(
        "--run",
        choices=sorted(ROBUST_RUNS),
        help=f"robustness run of the modes {', '.join(RUNS_NAMED_MODES)} (config.ROBUST_RUNS)",
    )
    args = p.parse_args(argv)
    if args.run and args.mode not in RUNS_NAMED_MODES:
        p.error(f"--run belongs to the modes {', '.join(RUNS_NAMED_MODES)}")
    if args.drop and args.mode not in ("preflight", "runs-preflight"):
        p.error("--drop belongs to --mode preflight and --mode runs-preflight")
    if args.mode.startswith("runs-") and args.mode != "runs-analyse":
        return runs_mode(args, p)
    if args.mode == "preflight":
        explore_sets.preflight(
            root=args.root, out_file=args.sets / STRESS_PREFLIGHT_FILE.name, drop=args.drop
        )
        return 0
    if args.mode == "generate":
        if not args.condition:
            p.error("--mode generate needs --condition NAME")
        require_clean_tree()  # the record names exactly the code that ran (ADR 0050)
        count = generate_condition(args.condition, sets_dir=args.sets, root=args.root)
        print(f"{args.condition}: {count} answers -> {args.sets / args.condition}")
        return 0
    if args.mode == "rate":
        if not args.condition:
            p.error("--mode rate needs --condition NAME")
        require_clean_tree()  # the record names exactly the code that ran (ADR 0050)
        done = rate_condition(args.condition, sets_dir=args.sets, root=args.root)
        print(
            f"{args.condition}: {done['answers']} LLM-only scores -> "
            f"{args.sets / args.condition / SCORES_FILE.name}"
            + (f", K0 {done['control_answers']}" if "control_answers" in done else "")
            + f" (bisher {done['budget']['spent_usd']:.2f} USD, Budget "
            f"{done['budget']['budget_usd']:.2f} USD)"
        )
        return 0
    if args.mode == "ragas":
        if not args.condition:
            p.error("--mode ragas needs --condition NAME")
        require_clean_tree()  # the record names exactly the code that ran (ADR 0050)
        import logging

        logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
        logging.getLogger("openai").setLevel(logging.INFO)  # shows each SDK retry (ADR 0050)
        done = ragas_condition(args.condition, sets_dir=args.sets, root=args.root)
        print(
            f"{args.condition}: {done['rows']} RAGAS rows ({', '.join(done['metrics'])}) -> "
            f"{args.sets / args.condition / RAGAS_SCORES_FILE.name} (bisher "
            f"{done['budget']['spent_usd']:.2f} USD, Budget {done['budget']['budget_usd']:.2f} USD)"
        )
        return 0
    if args.mode == "prepare":
        for name in [args.condition] if args.condition else explore_sets.planned(args.sets):
            print(f"{name} -> {explore_sets.prepare(name, args.root, args.sets)}")
        return 0
    if args.mode == "analyse":
        block = analyse_stress(args.out, args.sets, args.root)
        for note in block["notes"]:
            print(f"note: {note}")
        print(f"exploratory stress-test tables, figures and {EXPLORE_FILE.name} -> {args.out}")
        return 0
    if args.mode == "classes":
        block = analyse_classes(args.out, args.sets, args.root)
        for note in block["notes"]:
            print(f"note: {note}")
        print(f"exploratory question-class tables, figures and {EXPLORE_FILE.name} -> {args.out}")
        return 0
    if args.mode == "robustness":
        block = analyse_robustness(args.out, args.sets, args.root)
        for note in block["notes"]:
            print(f"note: {note}")
        print(f"exploratory robustness tables and {EXPLORE_FILE.name} -> {args.out}")
        return 0
    if args.mode == "runs-analyse":
        block = analyse_runs(args.out, args.robust, args.sets, args.root)
        for note in block["notes"]:
            print(f"note: {note}")
        print(f"exploratory robustness-run figures, tables and {EXPLORE_FILE.name} -> {args.out}")
        return 0
    block = reanalyse(args.out, args.root)
    for note in block["notes"]:
        print(f"note: {note}")
    print(f"exploratory tables, figures and {EXPLORE_FILE.name} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
