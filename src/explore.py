"""Exploratory analysis and stress test of the main run (ADR 0052); never replaces ADR 0044.

`--mode reanalyse` re-analyses the main run without any API call: retrieval curves over k and
token budgets (exact cosine search over every chunk), equivalence (TOST), sensitivity, win/loss
and case questions of the answer scores. It reads the main run's files, checked like
`analyse.py` does (`analysis_data.load`), and writes only below `config.EXPLORE_OUTPUT_DIR`
(`output/explore/`): never into the files of `analyse.py`. `--root DIR` reads the data of
another checkout (e.g. the one that holds the main run) while the code runs from this one.

Stress test (`explore_sets`): `--mode preflight` makes free lookups only (creation times of
the answer model, the judge and the weak model against the main run's records) and prints a
cost estimate, and stores its result in `preflight.json` of the sets folder; `--mode prepare`
creates the set folder of one condition (`--condition NAME`) or of every condition below
`config.EXPLORE_DIR` (`--sets DIR` elsewhere); `--mode generate --condition NAME` writes the
condition's answers into its set (`generate_condition`); `--mode rate --condition NAME` has
the LLM judge them and writes the set's LLM-only scores (`rate_condition`, behind a cost gate
from the set's own answers). The modes ragas and analyse follow.

Usage: uv run python src/explore.py --mode reanalyse [--out DIR] [--root DIR]
       uv run python src/explore.py --mode preflight [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode prepare [--condition NAME] [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode generate --condition NAME [--root DIR] [--sets DIR]
       uv run python src/explore.py --mode rate --condition NAME [--root DIR] [--sets DIR]
"""

from __future__ import annotations

import argparse
import functools
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import analysis_data
import control_k0
import evaluate_answers
import explore_report
import explore_sets
import generate
import hybrid
import llm_client
import llm_rater
from atomic_csv import read_csv, write_csv
from config import (
    CHUNK_FILES,
    CONTROL_CHUNK_FILES,
    CONTROL_EMBEDDING_FILES,
    CONTROL_RETRIEVED_FILE,
    CONTROL_STRATEGIES,
    EMBEDDING_FILES,
    EXPLORE_DIR,
    EXPLORE_FILE,
    EXPLORE_OUTPUT_DIR,
    FIGURES_DIR,
    OUTPUT_DIR,
    QUERY_EMBEDDINGS_FILE,
    RETRIEVED_RESULTS_FILE,
    ROOT,
    SCORES_FILE,
    SCORING_ITEMS_FILE,
    STRATEGY_IDS,
    STRESS_PREFLIGHT_FILE,
    TABLES_DIR,
)
from embed import load_jsonl
from evaluate_answers import SCORES_HEADER
from explore_retrieval import Rankings, load_wanted, rankings
from run_log import append_step_run, latest_run, require_clean_tree, require_run

MODES = ("reanalyse", "preflight", "prepare", "generate", "rate", "ragas", "analyse")
EXPERIMENT = ",".join(STRATEGY_IDS)
(K1,) = CONTROL_STRATEGIES  # "K1"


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
    and the answer scores (mixed set and, where present, the LLM's values of every answer)."""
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
    return {
        "ranked": ranked,
        "wanted": wanted,
        "total": total,
        "scores": {
            "hybrid": _score_map(data.scores.to_dict("records")),
            "llm": llm_score_map(data),
        },
        # data.notes name the skipped parts of analyse.py (agreement tables, ...), not ours
        "notes": [],
    }


def reanalyse(out_dir: Path = EXPLORE_OUTPUT_DIR, root: Path = ROOT) -> dict:
    """Write the re-analysis below ``out_dir`` (tables/, figures/, config.EXPLORE_FILE's name);
    return it."""
    inputs = load_inputs(root)
    block = explore_report.build_reanalysis(
        inputs["ranked"], inputs["wanted"], inputs["total"], inputs["scores"], inputs["notes"]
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
    (`explore_sets.generation_condition`, checked before any paid call); the ranking is the
    set's prefix of the main top-k (`explore_prefix`), the chunk files those below `root`."""
    cond = explore_sets.generation_condition(name, sets_dir, root, client)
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
                    **{k: v for k, v in c.items() if k in control_k0.SCAFFOLD_KEYS}
                )
            llm_rater.run(p, client, control=True)
        hybrid.llm_control_scores(h)  # no closed-book verdicts: the set is no main catalogue
        out["control_answers"] = len(
            read_csv(c["control_scores_file"], control_k0.CONTROL_SCORES_HEADER)
        )
    return out | {"budget": budget}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Exploratory analysis and stress test (ADR 0052).")
    p.add_argument("--mode", choices=MODES, required=True)
    p.add_argument("--out", type=Path, default=EXPLORE_OUTPUT_DIR, help="output folder")
    p.add_argument(
        "--root", type=Path, default=ROOT, help="checkout whose data/ is read (default: this one)"
    )
    p.add_argument(
        "--condition",
        choices=sorted(explore_sets.known_conditions()),
        help="prepare: one condition (default: every condition of explore_sets.CONDITIONS); "
        "generate, rate: the condition (required)",
    )
    p.add_argument("--sets", type=Path, default=EXPLORE_DIR, help="folder of the sets")
    args = p.parse_args(argv)
    if args.mode == "preflight":
        explore_sets.preflight(root=args.root, out_file=args.sets / STRESS_PREFLIGHT_FILE.name)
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
    if args.mode == "prepare":
        for name in [args.condition] if args.condition else explore_sets.planned(args.sets):
            print(f"{name} -> {explore_sets.prepare(name, args.root, args.sets)}")
        return 0
    if args.mode != "reanalyse":
        raise NotImplementedError(
            f"--mode {args.mode}: not built yet (PR B, ADR 0052); "
            "reanalyse, preflight, prepare, generate and rate exist"
        )
    block = reanalyse(args.out, args.root)
    for note in block["notes"]:
        print(f"note: {note}")
    print(f"exploratory tables, figures and {EXPLORE_FILE.name} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
