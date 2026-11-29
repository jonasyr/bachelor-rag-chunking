"""Conditions, preflight and set folders of the exploratory stress test (ADR 0052).

A condition is a generator and a k (`CONDITIONS`). `prepare` lays out one set folder per
condition below `config.EXPLORE_DIR` exactly like a pilot set (`generate.pilot_paths`,
`evaluate_answers.pilot_paths`, `llm_rater.paths`, `control_k0.control_paths`,
`ragas_eval.set_paths`): byte-identical copies of the frozen main catalogue and key points,
and as `retrieved_results.csv` the first k rows by rank of the main top-5 list (no new
retrieval). Its run log carries the main key-point freeze verbatim and logs two local steps of
its own, `explore_copy` and `explore_prefix`; it never holds a record of a step that did not run.

`preflight` makes free lookups only (`client.models.retrieve`): the creation times of the
answer model, the judge and the weak model, compared with the main run's records (model-change
rule of ADR 0052), and a conservative cost estimate with its verdict against STRESS_BUDGET_USD
(`over_budget`). `drop` N leaves out the first N conditions of STRESS_DROP_ORDER and estimates
the rest (`dropped`). It prints a German summary, spends nothing and, given `out_file` (the CLI:
`config.STRESS_PREFLIGHT_FILE`), stores its result there. While the stored result is over budget,
`prepare` and every paid step refuse; a dropped condition is refused for good (`require_runnable`).

`generation_condition` checks everything a condition's generation builds on before any paid
call: the stored preflight (it fixes the weak model, so a fallback is recorded, not decided
again), that the condition belongs to it and its models are unchanged since, the prepared set
and that its prefix comes from the latest main retrieval. `rating_condition` does the same
before the judge runs (generated answers, one judge snapshot across the sets), and
`ragas_condition` before RAGAS (one RAGAS judge snapshot across the sets).

Cost gate: before a generation its row of the estimate (`generation_estimate`) must fit
(`require_budget`). The preflight's judge part uses the main run's answer lengths, which the weak
model may exceed; so before any judge spend `rater_estimate` (and, for RAGAS,
`ragas_estimate`) re-estimates from the set's actual answers and `require_budget` refuses
unless that x STRESS_COST_MARGIN plus what the sets' records spent (`spent_usd`) stays within
STRESS_BUDGET_USD.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import openai

import llm_client
import tokens
from atomic_csv import write_csv
from config import (
    CATALOGUE_FREEZE_FILE,
    CHUNK_FILES,
    CONTROL_ANSWER_STRATEGIES,
    EMBEDDING_PRICE_PER_MTOK,
    EMBEDDING_RUNS_FILE,
    EXPLORE_DIR,
    GENERATED_ANSWERS_CONTROL_FILE,
    GENERATED_ANSWERS_FILE,
    GENERATION_JOURNAL_FILE,
    GENERATION_RUNS_FILE,
    GROUND_TRUTH_FILE,
    KEY_POINTS_FILE,
    LLM_MAX_TOKENS,
    LLM_MODEL,
    LLM_PRICE_INPUT_PER_MTOK,
    LLM_PRICE_OUTPUT_PER_MTOK,
    LLM_RATER_CONTROL_JOURNAL_FILE_NAME,
    LLM_RATER_DIR_NAME,
    LLM_RATER_JOURNAL_FILE_NAME,
    LLM_RATER_MODEL,
    LLM_RATER_SCORES_FILE,
    LLM_REASONING_EFFORT,
    LLM_SEED,
    PILOT_RUNS_FILE_NAME,
    QUESTIONS_FILE,
    RAGAS_JOURNAL_SUFFIX,
    RAGAS_JUDGE_MODEL,
    RAGAS_JUDGE_PRICE_INPUT_PER_MTOK,
    RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK,
    RAGAS_METRICS,
    RAGAS_SCORES_FILE,
    RETRIEVED_RESULTS_FILE,
    ROOT,
    SCORES_CONTROL_FILE,
    SCORES_FILE,
    SCORING_KEY_FILE,
    STRATEGY_IDS,
    STRESS_BUDGET_USD,
    STRESS_COST_MARGIN,
    STRESS_DROP_ORDER,
    STRESS_DROPPED_NOTE,
    STRESS_MAIN_K5_CONDITION,
    STRESS_PREFLIGHT_FILE,
    STRESS_RAGAS_ANSWER_METRICS,
    STRESS_RAGAS_CONTEXT_METRICS,
    STRESS_SEED,
    STRESS_SUPERSEDED_DIR_NAME,
    STRESS_TOP_KS,
    STRESS_WEAK_FALLBACK_PRICE_INPUT_PER_MTOK,
    STRESS_WEAK_FALLBACK_PRICE_OUTPUT_PER_MTOK,
    STRESS_WEAK_MODEL,
    STRESS_WEAK_MODEL_FALLBACK,
    STRESS_WEAK_PRICE_INPUT_PER_MTOK,
    STRESS_WEAK_PRICE_OUTPUT_PER_MTOK,
    TOP_K,
)
from embed import load_jsonl
from evaluate_answers import KEY_HEADER
from evaluate_retrieval import ranked_results
from generate import ANSWERS_HEADER, created_iso
from prompt import closed_book_messages, messages
from retrieve import HEADER, QUESTIONS_HEADER, QUESTIONS_REQUIRED, read_rows
from run_log import append_record, append_step_run, latest_run, require_run, sha256_of

EXPERIMENT = ",".join(STRATEGY_IDS)
(K0,) = CONTROL_ANSWER_STRATEGIES  # closed-book control, held by the sets at TOP_K
PREFIX_STEP = "explore_prefix"  # the set's retrieved_results.csv: first k of the main ranking
COPY_STEP = "explore_copy"  # byte-identical copies of the frozen main inputs
COPIED = (QUESTIONS_FILE, GROUND_TRUTH_FILE, KEY_POINTS_FILE, CATALOGUE_FREEZE_FILE)
# main-k5: byte copies of the main run's answers (C1-C3 and K0) and ranking; this record says so
# (no generate record: those answers were generated once, in the main run)
MAIN_ANSWERS_STEP = "explore_main_answers"
MAIN_K5 = STRESS_MAIN_K5_CONDITION
PRICES = {
    LLM_MODEL: (LLM_PRICE_INPUT_PER_MTOK, LLM_PRICE_OUTPUT_PER_MTOK),
    STRESS_WEAK_MODEL: (STRESS_WEAK_PRICE_INPUT_PER_MTOK, STRESS_WEAK_PRICE_OUTPUT_PER_MTOK),
    STRESS_WEAK_MODEL_FALLBACK: (
        STRESS_WEAK_FALLBACK_PRICE_INPUT_PER_MTOK,
        STRESS_WEAK_FALLBACK_PRICE_OUTPUT_PER_MTOK,
    ),
}


def _condition(
    model: str,
    k: int,
    ragas_metrics: tuple[str, ...],
    control: bool,
    answers_step: str = "generate",
) -> dict:
    weak = model != LLM_MODEL
    return {
        "answers_step": answers_step,  # the record that made the set's answers
        "model": model,
        "k": k,
        # the weak model is no reasoning model: it gets no reasoning_effort (spec)
        "reasoning_effort": None if weak else LLM_REASONING_EFFORT,
        "seed": STRESS_SEED if weak else LLM_SEED,
        "price": PRICES[model],
        "strict_fingerprint": not weak,  # weak model: fingerprints logged, not fatal (ADR 0052)
        "with_control": control,
        "ragas_metrics": ragas_metrics,
    }


def conditions(
    weak_model: str = STRESS_WEAK_MODEL,
    luna_k5: bool = False,
    judge_changed: bool = False,
    rerate_main_k5: bool = False,
) -> dict[str, dict]:
    """The stress-test conditions: `LLM_MODEL` at each k of `STRESS_TOP_KS` (with the context
    metrics, once per new k), the weak model at those k and at `TOP_K` (that one also holds K0,
    as do luna-k5 and main-k5).
    `luna_k5` adds `LLM_MODEL` at `TOP_K` (the answer model changed since the main run) with
    its own K0 (closed-book, same prompt), so the luna cells and luna's K0 come from the current
    answer model and the current judge; its context metrics run only if the judge changed too,
    else the main run's values hold. It supersedes main-k5 (which the preflight then omits).
    `rerate_main_k5` (judge changed, answer model not) adds STRESS_MAIN_K5_CONDITION: the main
    run's answers at `TOP_K` and its K0 answers, copied, rated again by the current judge (all
    RAGAS metrics), so no comparison (also RAG against K0) mixes two judges."""
    answer = STRESS_RAGAS_ANSWER_METRICS
    both = STRESS_RAGAS_ANSWER_METRICS + STRESS_RAGAS_CONTEXT_METRICS
    out = {f"luna-k{k}": _condition(LLM_MODEL, k, both, False) for k in STRESS_TOP_KS}
    if luna_k5:
        out[f"luna-k{TOP_K}"] = _condition(
            LLM_MODEL, TOP_K, both if judge_changed else answer, True
        )
    for k in (*STRESS_TOP_KS, TOP_K):
        out[f"mini-k{k}"] = _condition(weak_model, k, answer, k == TOP_K)
    if rerate_main_k5:
        out[MAIN_K5] = _condition(LLM_MODEL, TOP_K, RAGAS_METRICS, True, MAIN_ANSWERS_STEP)
    return out


def planned(sets_dir: Path = EXPLORE_DIR) -> list[str]:
    """The conditions to prepare: those of the stored preflight (with luna-k5 or main-k5 when it
    flags a change), else `CONDITIONS`."""
    pre_file = sets_dir / STRESS_PREFLIGHT_FILE.name
    if not pre_file.exists():
        return sorted(CONDITIONS)
    return sorted(json.loads(pre_file.read_text(encoding="utf-8"))["conditions"])


def known_conditions() -> dict[str, dict]:
    """Every condition a preflight can name (for name checks and the CLI)."""
    return conditions(luna_k5=True, rerate_main_k5=True)


CONDITIONS = conditions()


def _at(path: Path, root: Path) -> Path:
    """`path` (below config.ROOT) below `root` instead."""
    return root / path.relative_to(ROOT)


def prefix_rows(rows: list[dict], k: int) -> list[dict]:
    """The result rows of rank 1..k, in the order of `rows`."""
    return [r for r in rows if int(r["rank"]) <= k]


def _require_frozen_main(root: Path) -> None:
    """The main catalogue and key points as frozen (ADR 0030, 0035), checked by hash, so the
    check holds for another checkout too (`freeze.require_frozen` only knows this one)."""
    freeze = _at(CATALOGUE_FREEZE_FILE, root)
    if not freeze.exists():
        raise RuntimeError(f"{freeze} not found: the main catalogue is not frozen (ADR 0030)")
    frozen = json.loads(freeze.read_text(encoding="utf-8"))["sha256"]
    for path in (_at(QUESTIONS_FILE, root), _at(GROUND_TRUTH_FILE, root)):
        if frozen.get(path.name) != sha256_of(path):
            raise RuntimeError(f"{path} differs from the catalogue freeze {freeze} (ADR 0030)")
    runs, kp = _at(GENERATION_RUNS_FILE, root), _at(KEY_POINTS_FILE, root)
    record = latest_run(runs, "key_points", EXPERIMENT)
    if record is None or record["outputs_sha256"].get(kp.name) != sha256_of(kp):
        raise RuntimeError(f"{kp} is not the frozen key points of {runs} (ADR 0035)")


def prepare(condition: str, root: Path = ROOT, out_dir: Path = EXPLORE_DIR) -> Path:
    """Create the set folder `out_dir/<condition>` from the main run below `root`; return it.

    Refuses an existing folder. Built in a temporary folder next to it and renamed at the end,
    so a stop leaves no half-built set."""
    known = known_conditions()
    if condition not in known:
        raise ValueError(f"unknown condition {condition!r}; known: {sorted(known)}")
    k = known[condition]["k"]
    set_dir = out_dir / condition
    if set_dir.exists():
        raise FileExistsError(f"{set_dir} exists; a condition set is prepared once (ADR 0052)")
    copied = known[condition]["answers_step"] == MAIN_ANSWERS_STEP
    pre_file = out_dir / STRESS_PREFLIGHT_FILE.name
    pre = json.loads(pre_file.read_text(encoding="utf-8")) if pre_file.exists() else {}
    if pre:
        require_runnable(pre, condition)
    if copied:
        if not pre.get("rerate_main_k5"):
            raise RuntimeError(
                f"{condition} exists only when the stored preflight ({pre_file}) finds the judge "
                "changed since the main run (rerate_main_k5, ADR 0052)"
            )
    _require_frozen_main(root)
    main_results = _at(RETRIEVED_RESULTS_FILE, root)
    chunk_files = [_at(CHUNK_FILES[key], root) for key in STRATEGY_IDS]
    main_q, main_gt = _at(QUESTIONS_FILE, root), _at(GROUND_TRUTH_FILE, root)
    # the main ranking is the output of the latest retrieval over exactly these files
    require_run(
        _at(EMBEDDING_RUNS_FILE, root),
        "retrieve",
        EXPERIMENT,
        [main_q, main_gt, *chunk_files],
        [main_results],
    )
    qids = [
        q["question_id"]
        for q in read_rows(main_q, "question catalogue", QUESTIONS_HEADER, QUESTIONS_REQUIRED)
    ]
    chunks = {c["chunk_id"]: c for f in chunk_files for c in load_jsonl(f, "run src/chunking.py")}
    ranked_results(main_results, qids, list(STRATEGY_IDS), chunks)  # complete, ranks 1..TOP_K
    rows = read_rows(main_results, "retrieval results", HEADER, HEADER, unique_ids=False)
    main_answers = _at(GENERATED_ANSWERS_FILE, root)
    main_control = _at(GENERATED_ANSWERS_CONTROL_FILE, root)
    main_generate: dict = {}
    if copied:  # the main answers are the output of the latest main generation over these files
        main_generate = require_run(
            _at(GENERATION_RUNS_FILE, root),
            "generate",
            EXPERIMENT,
            [main_results, main_q, main_gt, *chunk_files],
            [main_answers, main_control],
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out_dir, prefix=f".{condition}."))
    try:
        copies = []
        for path in COPIED:
            shutil.copyfile(_at(path, root), tmp / path.name)
            copies.append(tmp / path.name)
        runs = tmp / PILOT_RUNS_FILE_NAME
        # carried, not re-made: the freeze of the key points happened once, in the main run; the
        # record is the main one plus copied_from (require_frozen_key_points reads its hashes)
        freeze = latest_run(_at(GENERATION_RUNS_FILE, root), "key_points", EXPERIMENT)
        append_record(freeze | {"copied_from": "main"}, runs)
        append_step_run(COPY_STEP, EXPERIMENT, [_at(p, root) for p in COPIED], copies, runs)
        prefix = tmp / RETRIEVED_RESULTS_FILE.name
        if copied:
            answers = tmp / GENERATED_ANSWERS_FILE.name
            control = tmp / GENERATED_ANSWERS_CONTROL_FILE.name
            shutil.copyfile(main_results, prefix)
            shutil.copyfile(main_answers, answers)
            shutil.copyfile(main_control, control)  # K0 of LLM_MODEL, re-rated by the same judge
            append_step_run(
                MAIN_ANSWERS_STEP,
                EXPERIMENT,
                # named like the inputs evaluate_answers.scaffold (and control_k0's) checks of a
                # generation
                [tmp / QUESTIONS_FILE.name, tmp / GROUND_TRUTH_FILE.name, *chunk_files],
                [answers, control, prefix],
                runs,
                {
                    "condition": condition,
                    "k": k,
                    "source_sha256": {
                        answers.name: sha256_of(main_answers),
                        control.name: sha256_of(main_control),
                        prefix.name: sha256_of(main_results),
                    },
                    "source_model_created": main_generate.get("model_created"),
                },
            )
            os.rename(tmp, set_dir)
            return set_dir
        write_csv(prefix, HEADER, prefix_rows(rows, k))
        append_step_run(
            PREFIX_STEP,
            EXPERIMENT,
            # named like the inputs generate.py checks for a retrieval (questions, ground truth,
            # chunk files); the main ranking itself under source_sha256 (same file name)
            [tmp / QUESTIONS_FILE.name, tmp / GROUND_TRUTH_FILE.name, *chunk_files],
            [prefix],
            runs,
            {"condition": condition, "k": k, "source_sha256": sha256_of(main_results)},
        )
        os.rename(tmp, set_dir)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return set_dir


# ---------------------------------------------------------------------------
# Preflight
# ---------------------------------------------------------------------------


def _lookup(client, model: str) -> int:
    return llm_client.model_created(client, model=model)


def _weak_model(client) -> tuple[str, int]:
    """The weak model and its creation time; the fallback only if the API does not list the
    primary (any other error stops, it says nothing about the model)."""
    try:
        return STRESS_WEAK_MODEL, _lookup(client, STRESS_WEAK_MODEL)
    except openai.NotFoundError:
        pass
    try:
        return STRESS_WEAK_MODEL_FALLBACK, _lookup(client, STRESS_WEAK_MODEL_FALLBACK)
    except openai.NotFoundError:
        raise RuntimeError(
            f"the API lists neither {STRESS_WEAK_MODEL} nor the fallback "
            f"{STRESS_WEAK_MODEL_FALLBACK}; the stress test cannot run (ADR 0052)"
        ) from None


def _recorded(runs: Path, step: str, strategy: str) -> str:
    record = latest_run(runs, step, strategy)
    if record is None or not record.get("model_created"):
        raise RuntimeError(f"{runs} has no {step} record with model_created")
    return record["model_created"]


def preflight(
    client=None,
    root: Path = ROOT,
    out: Callable[[str], None] = print,
    out_file: Path | None = None,
    drop: int = 0,
) -> dict:
    """Free lookups and the cost estimate of the stress test; prints a German summary and, given
    `out_file`, stores the result there (with the time and the label "explorativ").

    `drop` N leaves out the first N conditions of STRESS_DROP_ORDER (`dropped`), the estimate
    covers the rest; `over_budget` says whether that estimate (x STRESS_COST_MARGIN) exceeds
    STRESS_BUDGET_USD (then `prepare` and the paid steps refuse, `require_runnable`)."""
    if not 0 <= drop <= len(STRESS_DROP_ORDER):
        raise ValueError(
            f"--drop {drop}: between 0 and {len(STRESS_DROP_ORDER)}, the length of "
            f"STRESS_DROP_ORDER {STRESS_DROP_ORDER} (ADR 0052)"
        )
    runs = _at(GENERATION_RUNS_FILE, root)
    luna_then = _recorded(runs, "generate", EXPERIMENT)
    judge_then = {_recorded(runs, "llm_rater", EXPERIMENT), _recorded(runs, "ragas", EXPERIMENT)}
    luna_now = created_iso(_lookup(client, LLM_MODEL))
    judges = {LLM_RATER_MODEL, RAGAS_JUDGE_MODEL}
    judge_now = {m: created_iso(_lookup(client, m)) for m in sorted(judges)}
    weak, weak_created = _weak_model(client)
    luna_changed = luna_now != luna_then
    judge_changed = set(judge_now.values()) != judge_then or len(judge_then) != 1
    rerate = judge_changed and not luna_changed
    conds = conditions(weak, luna_changed, judge_changed, rerate)
    dropped = list(STRESS_DROP_ORDER[:drop])
    for name in dropped:
        if name not in conds:
            raise ValueError(f"STRESS_DROP_ORDER names {name!r}, no condition of this preflight")
        del conds[name]
    est = estimate(conds, root)  # the re-rate is the row of its condition
    result = {
        "luna_changed": luna_changed,
        "judge_changed": judge_changed,
        "weak_model": weak,
        "estimate_usd": est["total_usd"],
        "budget_usd": STRESS_BUDGET_USD,
        "over_budget": est["total_usd"] > STRESS_BUDGET_USD,
        "dropped": dropped,
        "conditions": sorted(conds),
        "rerate_main_k5": rerate,
        "created": {
            LLM_MODEL: {"main_run": luna_then, "now": luna_now},
            **{m: {"main_run": sorted(judge_then), "now": t} for m, t in judge_now.items()},
            weak: {"main_run": None, "now": created_iso(weak_created)},
        },
        "estimate": est,
    }
    out(summary(result))
    if out_file is not None:
        stored = {"label": "explorativ", "time": datetime.now(UTC).isoformat(), **result}
        out_file.parent.mkdir(parents=True, exist_ok=True)
        if out_file.exists():  # keep the earlier result: which preflight a set relied on
            old = json.loads(out_file.read_text(encoding="utf-8")).get("time", "unknown")
            stamp = "".join(ch for ch in old if ch.isalnum())
            out_file.rename(out_file.with_name(f"{out_file.stem}.{stamp}{out_file.suffix}"))
        out_file.write_text(json.dumps(stored, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return result


BUDGET_ADVICE = (
    "Entweder STRESS_BUDGET_USD in src/config.py erhöhen (nach dem Aufladen des Guthabens) und "
    "die Vorabprüfung wiederholen, oder sie mit `--drop N` wiederholen: das verwirft die ersten N "
    f"Bedingungen von STRESS_DROP_ORDER ({', '.join(STRESS_DROP_ORDER)}) und hält sie in "
    "preflight.json fest (ADR 0052)."
)


def require_runnable(pre: dict, name: str) -> None:
    """Refuse condition `name` when the stored preflight `pre` dropped it for the budget
    (`dropped`), or any condition while that preflight is over budget (`over_budget`)."""
    if name in pre.get("dropped", []):
        raise RuntimeError(
            f"{name}: {STRESS_DROPPED_NOTE}; die Vorabprüfung von {pre.get('time')} hat die "
            "Bedingung verworfen (--drop, ADR 0052)"
        )
    if pre.get("over_budget"):
        raise RuntimeError(
            f"Schätzung über Budget: {pre['estimate_usd']:.2f} USD > {pre['budget_usd']:.2f} USD "
            f"(Vorabprüfung von {pre.get('time')}); es wurde nichts ausgegeben. {BUDGET_ADVICE}"
        )


def _preflight_condition(name: str, sets_dir: Path) -> tuple[dict, dict]:
    """The stored preflight and the condition `name` as it fixes it; raise unless the name is
    known, the preflight stored, the condition part of it and its set prepared."""
    if name not in known_conditions():
        raise ValueError(f"unknown condition {name!r}; known: {sorted(known_conditions())}")
    pre_file = sets_dir / STRESS_PREFLIGHT_FILE.name
    if not pre_file.exists():
        raise RuntimeError(
            f"{pre_file} not found: run `uv run python src/explore.py --mode preflight` first; "
            "it fixes the weak model (ADR 0052)"
        )
    pre = json.loads(pre_file.read_text(encoding="utf-8"))
    require_runnable(pre, name)
    conds = conditions(
        pre["weak_model"],
        pre["luna_changed"],
        pre["judge_changed"],
        pre.get("rerate_main_k5", False),
    )
    if name not in conds:
        raise RuntimeError(f"{name} is not a condition of the preflight of {pre['time']}")
    set_dir = sets_dir / name
    if not set_dir.is_dir():
        raise FileNotFoundError(
            f"{set_dir} not found: run `uv run python src/explore.py --mode prepare "
            f"--condition {name}` first"
        )
    return pre, conds[name]


def generation_condition(
    name: str, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT, client=None
) -> dict:
    """The condition `name` as the stored preflight fixes it; raise unless its generation may
    run: preflight stored, condition part of it, set prepared from the latest main retrieval,
    the weak model the one of the sets generated before, the model unchanged since the
    preflight (one free lookup, after every local check)."""
    pre, cond = _preflight_condition(name, sets_dir)
    if cond["answers_step"] != "generate":
        raise ValueError(
            f"{name} holds the main run's answers, copied ({cond['answers_step']}); it is rated, "
            "never generated (ADR 0052)"
        )
    set_dir = sets_dir / name
    prefix = latest_run(set_dir / PILOT_RUNS_FILE_NAME, PREFIX_STEP, EXPERIMENT)
    if prefix is None or (prefix.get("condition"), prefix.get("k")) != (name, cond["k"]):
        raise RuntimeError(f"{set_dir} holds no {PREFIX_STEP} record of {name} at k={cond['k']}")
    # require_run cannot check this: the main ranking shares its file name with the prefix
    main = latest_run(_at(EMBEDDING_RUNS_FILE, root), "retrieve", EXPERIMENT)
    main_hash = (main or {}).get("outputs_sha256", {}).get(RETRIEVED_RESULTS_FILE.name)
    if main_hash is None or prefix.get("source_sha256") != main_hash:
        raise RuntimeError(
            f"{set_dir}: the source_sha256 of its prefix differs from the output of the latest "
            "main retrieve run; prepare the set again from the current main ranking"
        )
    model = cond["model"]
    if model != LLM_MODEL:  # every weak-model condition with one and the same model
        for other, c in conditions(luna_k5=True).items():
            if c["model"] == LLM_MODEL:  # this set included
                continue
            done = latest_run(sets_dir / other / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
            if done is not None and done["model"] != model:
                raise RuntimeError(
                    f"{other} was generated with {done['model']}, the preflight now names "
                    f"{model}; the weak-model conditions must share one model (ADR 0052)"
                )
    now = created_iso(_lookup(client, model))
    then = pre["created"].get(model, {}).get("now")
    if now != then:
        raise RuntimeError(
            f"{model} was created {now}, the preflight of {pre['time']} saw {then}: run "
            "`uv run python src/explore.py --mode preflight` again (model-change rule, ADR 0052)"
        )
    # one snapshot per model across conditions, this one included: a set generated against
    # another creation time would compare two models under one name
    stale = []
    for other, c in conditions(pre["weak_model"], luna_k5=True).items():
        if c["model"] != model:
            continue
        done = latest_run(sets_dir / other / PILOT_RUNS_FILE_NAME, "generate", EXPERIMENT)
        if done is not None and done.get("model_created") != now:
            stale.append(f"{other} ({done.get('model_created')})")
    if stale:
        raise RuntimeError(
            f"{model} is now the snapshot created {now}, but {', '.join(stale)} was generated "
            "with another one: regenerate those sets (move them into "
            f"{STRESS_SUPERSEDED_DIR_NAME}/ of the sets folder, so their cost still counts, and "
            "prepare them again) or "
            "restart the stress test, so no comparison spans two snapshots (ADR 0052)"
        )
    return cond


def rating_condition(
    name: str, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT, client=None
) -> dict:
    """The condition `name` as the stored preflight fixes it; raise unless its answers may be
    judged: preflight stored, condition part of it, answers generated, and the judge the
    snapshot the preflight saw and every set judged before used (one free lookup, after every
    local check), so no comparison spans two judge snapshots."""
    pre, cond = _preflight_condition(name, sets_dir)
    if latest_run(sets_dir / name / PILOT_RUNS_FILE_NAME, cond["answers_step"], EXPERIMENT) is None:
        raise RuntimeError(
            f"{sets_dir / name} has no {cond['answers_step']} record: run `uv run python "
            f"src/explore.py --mode generate --condition {name}` first"
        )
    require_current_answers(pre, name, cond, sets_dir)
    require_main_k5(pre, sets_dir)
    now = created_iso(_lookup(client, LLM_RATER_MODEL))
    then = pre["created"].get(LLM_RATER_MODEL, {}).get("now")
    if now != then:
        raise RuntimeError(
            f"the judge {LLM_RATER_MODEL} was created {now}, the preflight of {pre['time']} saw "
            f"{then}: run `uv run python src/explore.py --mode preflight` again (model-change "
            "rule, ADR 0052)"
        )
    stale = []
    for other in conditions(pre["weak_model"], luna_k5=True, rerate_main_k5=True):
        runs = sets_dir / other / PILOT_RUNS_FILE_NAME
        for step, strategy in (("llm_rater", EXPERIMENT), ("llm_rater_control", K0)):
            done = latest_run(runs, step, strategy)
            # this set too: a record of an old judge must never be reused (rate_condition's
            # _done) nor completed by the new one (K0)
            if done is not None and done.get("model_created") != now:
                stale.append(f"{other} ({done.get('model_created')})")
    if stale:
        raise RuntimeError(
            f"the judge is now the snapshot created {now}, but {', '.join(sorted(set(stale)))} "
            f"was judged by another one: move those sets into {STRESS_SUPERSEDED_DIR_NAME}/ and "
            "prepare, generate and rate them again, or restart the stress test (ADR 0052)"
        )
    return cond


def require_current_answers(pre: dict, name: str, cond: dict, sets_dir: Path) -> None:
    """Refuse a judge step on answers the stored preflight no longer covers: the record that
    made the set's answers (`generate`, or `explore_main_answers` for main-k5 with the main
    generation's `source_model_created`) must name the condition's model and the creation
    time the preflight saw for it. A preflight rerun after the model moved thus stops `rate`
    and `ragas` on sets generated before, instead of judging a stale snapshot."""
    record = latest_run(sets_dir / name / PILOT_RUNS_FILE_NAME, cond["answers_step"], EXPERIMENT)
    model = cond["model"]
    if cond["answers_step"] == MAIN_ANSWERS_STEP:
        got_model, got = model, (record or {}).get("source_model_created")
    else:
        got_model, got = (record or {}).get("model"), (record or {}).get("model_created")
    want = pre["created"].get(model, {}).get("now")
    if got_model != model or got is None or got != want:
        raise RuntimeError(
            f"{sets_dir / name}: its answers come from {got_model} created {got}, the "
            f"preflight of {pre.get('time')} saw {model} created {want}: regenerate {name} "
            f"(move the set into {STRESS_SUPERSEDED_DIR_NAME}/ of the sets folder and prepare "
            "it again); nothing was judged (model-change rule, ADR 0052)"
        )


def require_main_k5(pre: dict, sets_dir: Path = EXPLORE_DIR) -> None:
    """Refuse any judge step while the preflight flags a changed judge (`rerate_main_k5`) and the
    main-k5 set is not prepared: else the new conditions would be judged by another judge than
    the k = TOP_K cell they are compared with."""
    if not pre.get("rerate_main_k5"):
        return
    runs = sets_dir / MAIN_K5 / PILOT_RUNS_FILE_NAME
    if latest_run(runs, MAIN_ANSWERS_STEP, EXPERIMENT) is None:
        raise RuntimeError(
            f"the judge changed since the main run: prepare {MAIN_K5} first (`uv run python "
            f"src/explore.py --mode prepare --condition {MAIN_K5}`), so the k = {TOP_K} cell is "
            "judged by the same judge (ADR 0052)"
        )


def k5_cell_scores_file(pre: dict, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT) -> Path:
    """The LLM-only scores of the answer model at k = TOP_K that the stress test compares with.
    Precedence: luna-k5's when the answer model changed (new answers, rated by the current
    judge, whether or not the judge changed too; the preflight then sets no rerate_main_k5);
    main-k5's when only the judge changed (the main answers re-rated); else the main run's
    llm_rater/scores.csv."""
    if pre.get("luna_changed"):
        return sets_dir / f"luna-k{TOP_K}" / SCORES_FILE.name
    if pre.get("rerate_main_k5"):
        return sets_dir / MAIN_K5 / SCORES_FILE.name
    return _at(LLM_RATER_SCORES_FILE, root)


def k0_cell_scores_file(pre: dict, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT) -> Path:
    """The LLM-only K0 scores of the answer model that the stress test compares its RAG cells
    with, by the precedence of `k5_cell_scores_file`: luna-k5's scores_control.csv when the
    answer model changed (K0 generated again by the current model, rated by the current judge);
    main-k5's when only the judge changed (the main K0 answers re-rated); else the main run's
    scores_control.csv. That file is LLM-only: in the hybrid run (ADR 0051) K0 is rated by the
    LLM alone, and `hybrid.py --mode summarise-control` (`llm_control_scores`) derives it from
    llm_rater/scoring_sheet_control.csv and scoring_checks_control.csv against
    llm_rater/scores.csv, which its summarise_control record hashes."""
    if pre.get("luna_changed"):
        return sets_dir / f"luna-k{TOP_K}" / SCORES_CONTROL_FILE.name
    if pre.get("rerate_main_k5"):
        return sets_dir / MAIN_K5 / SCORES_CONTROL_FILE.name
    return _at(SCORES_CONTROL_FILE, root)


def k5_cell_ragas_files(
    pre: dict, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT
) -> dict[str, Path]:
    """Per RAGAS metric the ragas_scores.csv that holds the answer model's k = TOP_K cell, by the
    precedence of `k5_cell_scores_file`: a re-rated set (luna-k5, main-k5) for every metric it
    measures, the main run's file for the rest. luna-k5 without a judge change measures only the
    answer metrics; its context metrics are the main run's (same contexts, same judge). A
    re-rated set that has not run yet stays the source of its metrics (never the main file)."""
    main = _at(RAGAS_SCORES_FILE, root)
    if pre.get("luna_changed"):
        name = f"luna-k{TOP_K}"
    elif pre.get("rerate_main_k5"):
        name = MAIN_K5
    else:
        return dict.fromkeys(RAGAS_METRICS, main)
    cond = conditions(
        pre["weak_model"], pre["luna_changed"], pre["judge_changed"], pre["rerate_main_k5"]
    )[name]
    own = sets_dir / name / RAGAS_SCORES_FILE.name
    return {m: own if m in cond["ragas_metrics"] else main for m in RAGAS_METRICS}


def ragas_condition(
    name: str, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT, client=None
) -> dict:
    """The condition `name` as the stored preflight fixes it; raise unless RAGAS may score its
    answers: preflight stored, condition part of it, answers in the set, main-k5 prepared when
    the judge changed, and the RAGAS judge the snapshot the preflight saw and every set scored
    before used (one free lookup, after every local check)."""
    pre, cond = _preflight_condition(name, sets_dir)
    if latest_run(sets_dir / name / PILOT_RUNS_FILE_NAME, cond["answers_step"], EXPERIMENT) is None:
        raise RuntimeError(
            f"{sets_dir / name} has no {cond['answers_step']} record: run `uv run python "
            f"src/explore.py --mode generate --condition {name}` first"
        )
    require_current_answers(pre, name, cond, sets_dir)
    require_main_k5(pre, sets_dir)
    now = created_iso(_lookup(client, RAGAS_JUDGE_MODEL))
    then = pre["created"].get(RAGAS_JUDGE_MODEL, {}).get("now")
    if now != then:
        raise RuntimeError(
            f"the RAGAS judge {RAGAS_JUDGE_MODEL} was created {now}, the preflight of "
            f"{pre['time']} saw {then}: run `uv run python src/explore.py --mode preflight` "
            "again (model-change rule, ADR 0052)"
        )
    stale = []
    for other in conditions(pre["weak_model"], luna_k5=True, rerate_main_k5=True):
        done = latest_run(sets_dir / other / PILOT_RUNS_FILE_NAME, "ragas", EXPERIMENT)
        if done is not None and done.get("model_created") != now:  # this set included
            stale.append(f"{other} ({done.get('model_created')})")
    if stale:
        raise RuntimeError(
            f"the RAGAS judge is now the snapshot created {now}, but {', '.join(stale)} was "
            f"scored by another one: move those sets into {STRESS_SUPERSEDED_DIR_NAME}/ and run "
            "them again, or restart the stress test (ADR 0052)"
        )
    return cond


def summary(result: dict) -> str:
    """The preflight result as a readable German text."""
    lines = ["Vorabprüfung des Stresstests (explorativ, ADR 0052): nur kostenlose Abfragen", ""]
    for model, c in result["created"].items():
        then = c["main_run"]
        then = ", ".join(then) if isinstance(then, list) else then
        lines.append(f"  {model}: erstellt {c['now']} (Hauptlauf: {then or 'nicht verwendet'})")
    lines.append("")
    if result["luna_changed"]:
        lines.append(
            f"  ACHTUNG: {LLM_MODEL} hat sich seit dem Hauptlauf geändert: die Zelle k = {TOP_K} "
            "und K0 werden neu erzeugt (Bedingung luna-k5)."
        )
    if result["judge_changed"]:
        lines.append(
            "  ACHTUNG: der Richter hat sich seit dem Hauptlauf geändert: die Zelle "
            f"k = {TOP_K} wird neu bewertet (LLM-Bewerter und RAGAS)."
        )
    if not (result["luna_changed"] or result["judge_changed"]):
        lines.append("  Antwortmodell und Richter unverändert seit dem Hauptlauf.")
    if result["weak_model"] != STRESS_WEAK_MODEL:
        lines.append(
            f"  {STRESS_WEAK_MODEL} ist nicht gelistet: Ersatzmodell {result['weak_model']}."
        )
    lines += ["", "  Bedingung     Generierung  Bewerter    RAGAS      Summe (USD)"]
    for r in result["estimate"]["rows"]:
        lines.append(
            f"  {r['condition']:<12}  {r['generation_usd']:>10.2f}  {r['rater_usd']:>8.2f}  "
            f"{r['ragas_usd']:>8.2f}  {r['total_usd']:>10.2f}"
        )
    est = result["estimate"]
    lines += [
        "",
        f"  Obergrenze ohne Aufschlag: {est['raw_usd']:.2f} USD; mit Aufschlag "
        f"{STRESS_COST_MARGIN:.2f}: {est['total_usd']:.2f} USD.",
        "  Annahmen: Prompt = fester Teil + Kontext x k / "
        f"{TOP_K} (Tokens des Hauptlaufs), jede Antwort mit {LLM_MAX_TOKENS} Ausgabe-Tokens; "
        f"Bewerter und RAGAS mit den Tokens je Antwort des Hauptlaufs (k = {TOP_K}; Context "
        f"Precision x k / {TOP_K}, ein Aufruf je Kontext) und den Antwortlängen des "
        "Hauptlaufs: für diesen Teil keine Obergrenze, das schwächere Modell kann länger "
        "antworten.",
        "  Vor jeder Bewertung (LLM-Bewerter, RAGAS) wird aus den tatsächlichen Antworten des "
        "Sets neu geschätzt; mit dem bisher Ausgegebenen muss sie unter "
        f"STRESS_BUDGET_USD = {STRESS_BUDGET_USD:.2f} USD bleiben, sonst bricht der Schritt ab.",
    ]
    dropped = result.get("dropped") or []
    if dropped:
        lines.append(
            f"  Verworfen (--drop {len(dropped)}, Reihenfolge STRESS_DROP_ORDER): "
            f"{', '.join(dropped)}: {STRESS_DROPPED_NOTE}."
        )
    budget = result.get("budget_usd", STRESS_BUDGET_USD)
    if result.get("over_budget"):
        lines.append(
            f"  Schätzung über Budget: {est['total_usd']:.2f} USD > {budget:.2f} USD "
            f"(STRESS_BUDGET_USD); prepare und generate verweigern. {BUDGET_ADVICE}"
        )
    else:
        lines.append(
            f"  Schätzung im Budget: {est['total_usd']:.2f} USD ≤ {budget:.2f} USD "
            "(STRESS_BUDGET_USD)."
        )
    lines.append("  Es wurde nichts ausgegeben.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Cost estimate
# ---------------------------------------------------------------------------


def _tokens(msgs: list[dict]) -> int:
    return sum(tokens.count(m["content"]) for m in msgs)


def _cost(prompt: float, completion: float, price: tuple[float, float]) -> float:
    return (prompt * price[0] + completion * price[1]) / 1_000_000


def _judge(prompt: float, completion: float) -> float:
    return _cost(
        prompt, completion, (RAGAS_JUDGE_PRICE_INPUT_PER_MTOK, RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK)
    )


# RAGAS asks the judge once per retrieved context for this metric (ContextPrecisionWithReference),
# so its tokens scale with k; every other metric is charged at the main run's k = TOP_K
PER_CONTEXT_METRIC = "context_precision"
EMBEDDING_METRIC = "response_relevancy"  # the only metric that embeds (question variants)


def _ragas_per_answer(root: Path) -> dict[str, float]:
    """USD per answer and metric in the main run: the record's judge tokens split by each
    metric's share of the journaled chat calls (job `<question>/<strategy>/<metric>`), the
    embedding cost added to response relevancy. Without a journal every metric is charged the
    whole cost (an upper bound)."""
    record = latest_run(_at(GENERATION_RUNS_FILE, root), "ragas", EXPERIMENT)
    if record is None:
        raise RuntimeError("the main run has no ragas record")
    rows = record["rows"]
    prompt = record["judge_prompt_tokens"] / rows
    completion = record["judge_completion_tokens"] / rows
    embedding = record["embedding_tokens"] / rows * EMBEDDING_PRICE_PER_MTOK / 1_000_000
    scores = _at(RAGAS_SCORES_FILE, root)
    journal = scores.with_name(scores.stem + RAGAS_JOURNAL_SUFFIX)
    if not journal.exists():
        return dict.fromkeys(RAGAS_METRICS, _judge(prompt, completion) + embedding)
    sums = {m: [0, 0] for m in RAGAS_METRICS}
    for line in journal.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        for call in entry.get("calls", []) if entry.get("kind") == "batch" else []:
            metric = call["job"].rsplit("/", 1)[-1]
            if metric in sums and call["path"].endswith("/chat/completions"):
                usage = (call.get("response") or {}).get("usage") or {}
                sums[metric][0] += usage.get("prompt_tokens") or 0
                sums[metric][1] += usage.get("completion_tokens") or 0
    p_all = sum(v[0] for v in sums.values()) or 1
    c_all = sum(v[1] for v in sums.values()) or 1
    out = {m: _judge(prompt * v[0] / p_all, completion * v[1] / c_all) for m, v in sums.items()}
    out[EMBEDDING_METRIC] += embedding
    return out


def _ragas_cost(per_answer: dict[str, float], metrics: tuple[str, ...], k: int) -> float:
    """USD per answer of `metrics` at k."""
    return sum(per_answer[m] * (k / TOP_K if m == PER_CONTEXT_METRIC else 1) for m in metrics)


def _rater_per_answer(root: Path, step: str, strategy: str) -> float:
    record = latest_run(_at(GENERATION_RUNS_FILE, root), step, strategy)
    if record is None:
        raise RuntimeError(f"the main run has no {step} record")
    n = record["answers"]
    return _judge(record["prompt_tokens"] / n, record["completion_tokens"] / n)


def _generation_inputs(root: Path) -> tuple[list[dict], dict[str, int], int]:
    """The main run's answers, K0 prompt tokens per question and the extra tokens of the RAG
    prompt over the closed-book one (src/tokens.py)."""
    answers = read_rows(_at(GENERATED_ANSWERS_FILE, root), "answers", ANSWERS_HEADER, [], False)
    control = read_rows(
        _at(GENERATED_ANSWERS_CONTROL_FILE, root), "answers", ANSWERS_HEADER, [], False
    )
    k0 = {r["question_id"]: int(r["prompt_tokens"]) for r in control}
    extra = max(0, _tokens(messages("", "")) - _tokens(closed_book_messages("")))
    return answers, k0, extra


def _journal_items(journal: Path) -> list[dict]:
    """The `item` entries of an API journal (ADR 0050); a torn last line is no item (that
    answer is asked again, as `journal.Journal` and `_journal_usd` treat it)."""
    if not journal.exists():
        return []
    items = []
    for line in journal.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            break
        if entry.get("kind") == "item":
            items.append(entry)
    return items


def generation_done(set_dir: Path) -> set[tuple[str, str]]:
    """(question, strategy) of every answer the set's generation journal holds: paid, and
    charged by `spent_usd` until the run record covers the journal."""
    journal = set_dir / GENERATION_JOURNAL_FILE.name
    return {(e["question_id"], e["strategy"]) for e in _journal_items(journal)}


def generation_estimate(
    cond: dict,
    root: Path = ROOT,
    inputs: tuple[list[dict], dict[str, int], int] | None = None,
    done: set[tuple[str, str]] = frozenset(),
) -> float:
    """USD (no margin) of generating condition `cond`, the generation row of `estimate`: per
    answer of the main run (prompt P, question q) the fixed part F = K0 prompt tokens of q + the
    extra tokens of the RAG prompt, context = P - F, prompt F + context x k / TOP_K (rounded
    up); every completion at LLM_MAX_TOKENS; K0 (closed-book) at its main prompt tokens; a
    condition of copied answers (main-k5) generates nothing. Answers in `done` (question,
    strategy; `generation_done` of a stopped run) are left out: they are paid and counted as
    spent already."""
    if cond["answers_step"] != "generate":
        return 0.0
    answers, k0, extra = inputs or _generation_inputs(root)
    prompt = completion = 0
    for r in answers:
        if (r["question_id"], r["strategy"]) in done:
            continue
        p = int(r["prompt_tokens"])
        fixed = min(p, k0[r["question_id"]] + extra)
        prompt += fixed + math.ceil((p - fixed) * cond["k"] / TOP_K)
        completion += LLM_MAX_TOKENS
    if cond["with_control"]:
        pending = [t for q, t in k0.items() if (q, K0) not in done]
        prompt += sum(pending)
        completion += len(pending) * LLM_MAX_TOKENS
    return _cost(prompt, completion, cond["price"])


def estimate(conds: dict[str, dict], root: Path = ROOT) -> dict:
    """Conservative cost of the stress test from the main run's token counts (USD), one row per
    condition (a re-rated main k = TOP_K cell is the row of main-k5).

    Generation: `generation_estimate`. LLM rater and RAGAS: the main run's tokens per answer and
    metric (k = TOP_K, more excerpts than any smaller k), context precision x k / TOP_K (one
    judge call per context); answer metrics everywhere, context metrics where the condition
    runs them; K0 rated where the condition holds it. The sum is multiplied by
    STRESS_COST_MARGIN."""
    inputs = _generation_inputs(root)
    answers, k0, _ = inputs
    rater = _rater_per_answer(root, "llm_rater", EXPERIMENT)
    rater_k0 = _rater_per_answer(root, "llm_rater_control", K0)
    ragas = _ragas_per_answer(root)
    rows = []
    for name, c in conds.items():
        rate = rater * len(answers) + (rater_k0 * len(k0) if c["with_control"] else 0.0)
        rows.append(
            {
                "condition": name,
                "generation_usd": generation_estimate(c, root, inputs),
                "rater_usd": rate,
                "ragas_usd": len(answers) * _ragas_cost(ragas, c["ragas_metrics"], c["k"]),
            }
        )
    for r in rows:
        r["total_usd"] = r["generation_usd"] + r["rater_usd"] + r["ragas_usd"]
    raw = sum(r["total_usd"] for r in rows)
    return {"rows": rows, "raw_usd": raw, "total_usd": raw * STRESS_COST_MARGIN}


# ---------------------------------------------------------------------------
# Cost gate before any judge spend (LLM rater here, RAGAS in its mode)
# ---------------------------------------------------------------------------


def _completion_tokens(path: Path) -> list[int]:
    rows = read_rows(path, "answers", ANSWERS_HEADER, [], False)
    return [int(r["completion_tokens"]) for r in rows]


def _length_factors(set_file: Path, main_file: Path) -> tuple[list[int], float]:
    """The set's answer lengths (completion tokens, model-reported) and the main run's mean."""
    if not set_file.exists():
        raise RuntimeError(f"{set_file} not found: generate the condition first")
    main = _completion_tokens(main_file)
    return _completion_tokens(set_file), sum(main) / len(main)


def _rater_part_usd(
    set_file: Path,
    main_file: Path,
    root: Path,
    step: str,
    strategy: str,
    done: set[tuple[str, str]] = frozenset(),
) -> float:
    """Judge cost of rating the answers of `set_file`: per answer the main run's judge tokens
    (record `step`), the prompt longer or shorter by the answer's length over the main mean,
    the completion (reasoning grows with what it checks) scaled up, never down, by that ratio.
    The excerpts stay those of the main run (a prefix of its top-k: never more). Answers in
    `done` (question, strategy: judged in the journal of a stopped run, paid and counted as
    spent) are left out."""
    record = latest_run(_at(GENERATION_RUNS_FILE, root), step, strategy)
    if record is None:
        raise RuntimeError(f"the main run has no {step} record")
    n = record["answers"]
    prompt, completion = record["prompt_tokens"] / n, record["completion_tokens"] / n
    if not set_file.exists():
        raise RuntimeError(f"{set_file} not found: generate the condition first")
    main = _completion_tokens(_at(main_file, root))
    main_mean = sum(main) / len(main)
    rows = read_rows(set_file, "answers", ANSWERS_HEADER, [], False)
    lengths = [
        int(r["completion_tokens"]) for r in rows if (r["question_id"], r["strategy"]) not in done
    ]
    p = sum(prompt + a - main_mean for a in lengths)
    c = sum(completion * max(1.0, a / main_mean) for a in lengths)
    return _judge(max(p, 0.0), c)


def rater_estimate(
    name: str, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT, control: bool | None = None
) -> float:
    """USD (no margin) of the LLM rater on the set of `name`, from the set's actual answers
    (generated_answers.csv; K0: generated_answers_control.csv) instead of the main-run
    lengths. `control` None: C1-C3 and, where the condition holds it, K0; False: C1-C3 only;
    True: K0 only."""
    cond = known_conditions()[name]
    set_dir = sets_dir / name
    total = 0.0
    done = rater_done(set_dir)
    if control is not True:
        set_file = set_dir / GENERATED_ANSWERS_FILE.name
        total += _rater_part_usd(
            set_file, GENERATED_ANSWERS_FILE, root, "llm_rater", EXPERIMENT, done
        )
    if control is True or (control is None and cond["with_control"]):
        set_file = set_dir / GENERATED_ANSWERS_CONTROL_FILE.name
        total += _rater_part_usd(
            set_file, GENERATED_ANSWERS_CONTROL_FILE, root, "llm_rater_control", K0, done
        )
    return total


def rater_done(set_dir: Path) -> set[tuple[str, str]]:
    """(question, strategy) of every answer the set's LLM-rater journals hold (paid, charged by
    `spent_usd` until a record covers them): C1-C3 by the blind code through the set's
    scoring_key.csv, K0 by the question of each item."""
    out = set_dir / LLM_RATER_DIR_NAME
    codes = {e["code"] for e in _journal_items(out / LLM_RATER_JOURNAL_FILE_NAME)}
    done = set()
    if codes:
        key = read_rows(
            set_dir / SCORING_KEY_FILE.name, "scoring key", KEY_HEADER, KEY_HEADER, False
        )
        done = {(r["question_id"], r["strategy"]) for r in key if r["code"] in codes}
        if len(done) != len(codes):
            raise RuntimeError(
                f"{out / LLM_RATER_JOURNAL_FILE_NAME} holds codes that "
                f"{set_dir / SCORING_KEY_FILE.name} does not know"
            )
    control = _journal_items(out / LLM_RATER_CONTROL_JOURNAL_FILE_NAME)
    return done | {(e["question_id"], K0) for e in control}


def ragas_estimate(
    name: str,
    sets_dir: Path = EXPLORE_DIR,
    root: Path = ROOT,
    metrics: tuple[str, ...] | None = None,
) -> float:
    """USD (no margin) of RAGAS on the set of `name` (default: its condition's metrics): the
    main run's cost per answer and metric (`_ragas_per_answer`), context precision x k /
    TOP_K, and the answer metrics (STRESS_RAGAS_ANSWER_METRICS: their statements and question
    variants come from the answer) scaled up, never down, by each answer's length over the main
    mean (the set's generated_answers.csv)."""
    cond = known_conditions()[name]
    per = _ragas_per_answer(root)
    lengths, main_mean = _length_factors(
        sets_dir / name / GENERATED_ANSWERS_FILE.name, _at(GENERATED_ANSWERS_FILE, root)
    )
    scale = sum(max(1.0, a / main_mean) for a in lengths)
    total = 0.0
    for m in cond["ragas_metrics"] if metrics is None else metrics:
        weight = scale if m in STRESS_RAGAS_ANSWER_METRICS else len(lengths)
        total += weight * per[m] * (cond["k"] / TOP_K if m == PER_CONTEXT_METRIC else 1)
    return total


def _journal_usd(journal: Path) -> float:
    """USD of the answers journaled in `journal` (each paid the moment it arrived): generation
    at the price of its header (`price_per_mtok`, else the answer model's), LLM rater at the
    judge prices, RAGAS from the usage of each journaled call (chat at the judge prices,
    embeddings at the embedding price)."""
    entries = []
    for line in journal.read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:  # a torn last line: that answer is asked again
            break
    if not entries or entries[0].get("kind") != "start":
        return 0.0
    start = entries[0]
    items = [e for e in entries if e.get("kind") == "item"]
    prompt = sum(e.get("prompt_tokens") or 0 for e in items)
    completion = sum(e.get("completion_tokens") or 0 for e in items)
    if start.get("step") == "generate":
        price = start.get("price_per_mtok") or (LLM_PRICE_INPUT_PER_MTOK, LLM_PRICE_OUTPUT_PER_MTOK)
        return _cost(prompt, completion, (float(price[0]), float(price[1])))
    if start.get("step") in ("llm_rater", "llm_rater_control"):
        return _judge(prompt, completion)
    total = 0.0  # RAGAS: batches and aborts carry the raw calls
    for call in (c for e in entries for c in e.get("calls", [])):
        usage = (call.get("response") or {}).get("usage") or {}
        if str(call.get("path", "")).endswith("/embeddings"):
            tokens = usage.get("prompt_tokens") or usage.get("total_tokens") or 0
            total += tokens * EMBEDDING_PRICE_PER_MTOK / 1_000_000
        else:
            total += _judge(usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0)
    return total


def spent_usd(sets_dir: Path = EXPLORE_DIR) -> float:
    """USD the stress test spent so far: the `cost_usd` of every record in the sets' run logs
    (generate, llm_rater, ragas, ...), also of the stale sets moved aside into
    STRESS_SUPERSEDED_DIR_NAME (their answers were paid; a set moved anywhere else no longer
    counts), plus every journal no record covers yet (a run that stopped and was not rerun: its
    answers are paid). A record covers a journal when its
    `outputs_sha256` holds the journal as it is now; its `cost_usd` counts every journaled
    answer, also those of earlier sessions, so nothing is counted twice."""
    total = 0.0
    patterns = (
        f"*/{PILOT_RUNS_FILE_NAME}",
        f"{STRESS_SUPERSEDED_DIR_NAME}/*/{PILOT_RUNS_FILE_NAME}",
    )
    for runs in sorted(p for pattern in patterns for p in sets_dir.glob(pattern)):
        covered: set[tuple[str, str]] = set()
        for line in runs.read_text(encoding="utf-8").splitlines():
            record = json.loads(line) if line.strip() else {}
            cost = record.get("cost_usd")
            if isinstance(cost, int | float):
                total += cost
            covered |= set((record.get("outputs_sha256") or {}).items())
        for journal in sorted(runs.parent.rglob("*journal*.jsonl")):
            if (journal.name, sha256_of(journal)) not in covered:
                total += _journal_usd(journal)
    return total


def require_budget(estimate_usd: float, sets_dir: Path = EXPLORE_DIR, what: str = "") -> dict:
    """Refuse unless what the sets spent plus `estimate_usd` x STRESS_COST_MARGIN fits within
    STRESS_BUDGET_USD; return the three numbers."""
    spent = spent_usd(sets_dir)
    planned = estimate_usd * STRESS_COST_MARGIN
    if spent + planned > STRESS_BUDGET_USD:
        raise RuntimeError(
            f"{what}: Schätzung {planned:.2f} USD (aus den Antworten des Sets, mit Aufschlag "
            f"{STRESS_COST_MARGIN:.2f}) plus bisher ausgegeben {spent:.2f} USD ergibt "
            f"{spent + planned:.2f} USD und liegt über dem Budget von {STRESS_BUDGET_USD:.2f} USD "
            "(config.STRESS_BUDGET_USD); es wurde nichts ausgegeben (ADR 0052)"
        )
    return {"spent_usd": spent, "estimate_usd": planned, "budget_usd": STRESS_BUDGET_USD}
