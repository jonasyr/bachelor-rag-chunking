"""Exploratory robustness runs (ADR 0053): run definitions, budget, preflight and set folders.

Five small paid runs (`config.ROBUST_RUNS`: repeat the rating and the generation of the main run,
C3 with as many tokens as C1 for two generators, a second judge) and one retrieval-only run with
a smaller embedding (`config.ROBUST_EMBED_RUN`). Their sets live below `config.ROBUST_DIR`
(`data/explore/robust/`), never among the stress-test conditions (`explore_sets.CONDITIONS`):
the stress test's preflight, tests and accounting stay untouched. The building blocks of the
stress test (frozen-main checks, copies, run records, journal cost) are reused, not widened.

Budget: `spent_usd` counts only what the records and the uncovered journals below `ROBUST_DIR`
cost (not the stress test's sets beside it); `require_budget` refuses a step unless that plus
its estimate x STRESS_COST_MARGIN stays within ROBUST_BUDGET_USD.

`runs_preflight` makes free lookups only (`client.models.retrieve`): the creation times of the
answer model, the judge, the weak model and the second judge, compared with the main run's
records (and the weak model with the stress test's generation at k = TOP_K, which c3tok-mini is
compared with). A changed answer model drops the runs it generates (repeat-gen, c3tok-luna); a
changed judge drops every run it rates (all but judge2-main), since their values would be
compared with the old judge's; a changed weak model drops c3tok-mini. The second judge and E run
in any case. `drop` N leaves out the first N runs of ROBUST_DROP_ORDER. The estimate per run
uses the real contexts: the generation prompt is the main prompt with its top-TOP_K context
swapped for the run's (C3 token-matched: k_q chunks per question), every completion at
LLM_MAX_TOKENS; the judge's prompt is the main run's tokens per answer, longer or shorter by the
excerpt tokens of the run's context over the main mean, at the prices of the run's judge; E is
the token count of every chunk and question. The result is stored in `preflight.json` of the
robustness folder; while it is over budget every paid step refuses (`require_runnable`).
"""

from __future__ import annotations

import functools
import json
import math
import os
import shutil
import tempfile
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import openai

import control_k0
import evaluate_answers
import explore_sets
import generate
import hybrid
import llm_client
import llm_rater
import prompt
import run_log
import tokens
from atomic_csv import read_csv, write_csv
from canary import _probes, check_vintage
from config import (
    C3TOK_CONTEXT_FILE_NAME,
    C3TOK_MAX_K,
    C3TOK_REFERENCE,
    C3TOK_STRATEGY,
    CATALOGUE_FREEZE_FILE,
    CHUNK_FILES,
    CONTROL_ANSWER_STRATEGIES,
    CONTROL_CHUNK_FILES,
    EMBED_SMALL_DIMENSIONS,
    EMBED_SMALL_JOURNAL_FILE_NAME,
    EMBED_SMALL_MODEL,
    EMBED_SMALL_PRICE_PER_MTOK,
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_FILES,
    EMBEDDING_RUNS_FILE,
    EXPLORE_DIR,
    GENERATED_ANSWERS_CONTROL_FILE,
    GENERATED_ANSWERS_FILE,
    GENERATION_JOURNAL_FILE,
    GENERATION_RUNS_FILE,
    GROUND_TRUTH_FILE,
    ID_SEPARATOR,
    JUDGE2_MODEL,
    JUDGE2_PRICE_INPUT_PER_MTOK,
    JUDGE2_PRICE_OUTPUT_PER_MTOK,
    KEY_POINTS_FILE,
    LLM_MAX_TOKENS,
    LLM_MODEL,
    LLM_RATER_CONTROL_JOURNAL_FILE_NAME,
    LLM_RATER_DIR_NAME,
    LLM_RATER_EXCERPT_TEMPLATE,
    LLM_RATER_JOURNAL_FILE_NAME,
    LLM_RATER_MODEL,
    PILOT_RUNS_FILE_NAME,
    QUERY_EMBEDDINGS_FILE,
    QUESTIONS_FILE,
    RAGAS_JUDGE_PRICE_INPUT_PER_MTOK,
    RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK,
    REASK_LIMIT,
    RELEVANCE_MIN_OVERLAP,
    RETRIEVED_RESULTS_FILE,
    ROBUST_BUDGET_USD,
    ROBUST_CONTEXT_C3TOK,
    ROBUST_CONTEXT_MAIN,
    ROBUST_DIR,
    ROBUST_DROP_ORDER,
    ROBUST_EMBED_RUN,
    ROBUST_LEDGER_FILE_NAME,
    ROBUST_PREFLIGHT_FILE,
    ROBUST_RUNS,
    ROOT,
    SCORES_FILE,
    SCORING_ITEMS_FILE,
    SCORING_KEY_FILE,
    SECTIONS_FILE,
    STRATEGY_IDS,
    STRESS_COST_MARGIN,
    STRESS_DROPPED_NOTE,
    STRESS_WEAK_MODEL,
    TOP_K,
)
from embed import ALL_CHUNK_FILES, ALL_EMBEDDING_FILES, load_jsonl, load_vectors, save_vectors
from embedding_client import _openai_client, drain_http_errors, embed_texts
from evaluate_answers import KEY_HEADER, SCORES_HEADER
from explore_retrieval import Rankings, load_wanted, rankings
from explore_sets import _at
from generate import ANSWERS_HEADER, created_iso
from journal import Journal
from relevance import is_relevant
from retrieve import HEADER, QUESTIONS_HEADER, QUESTIONS_REQUIRED, read_rows
from run_log import (
    append_record,
    append_step_run,
    environment,
    generation_settings,
    latest_run,
    require_run,
    session_commits,
    sha256_of,
)
from scoring_rules import KEY_POINTS_HEADER
from vector_index import exact_top_k

LABEL = "explorativ"
# USD per 1M input and output tokens of each judge (LLM_RATER_MODEL is priced as the RAGAS judge)
JUDGE_PRICES = {
    LLM_RATER_MODEL: (RAGAS_JUDGE_PRICE_INPUT_PER_MTOK, RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK),
    JUDGE2_MODEL: (JUDGE2_PRICE_INPUT_PER_MTOK, JUDGE2_PRICE_OUTPUT_PER_MTOK),
}
RATER_STEPS = ("llm_rater", "llm_rater_control")
EXPERIMENT = ",".join(STRATEGY_IDS)
(K0,) = CONTROL_ANSWER_STRATEGIES  # closed-book control, rated only by judge2-main
KNOWN = (*ROBUST_RUNS, ROBUST_EMBED_RUN)
EMBED_STEP = "embed_small"  # the record of E (its last and only paid step), strategy EXPERIMENT
SCORES_STEP = "explore_scores"  # the set's scores.csv: the LLM's values, unblinded (ADR 0052)
CONTROL_SCORES_STEP = "summarise_control"  # the set's scores_control.csv (control_k0)
CONTEXT_STEP = "explore_context"  # the set's retrieved_results.csv: the run's context
MAIN_ANSWERS_STEP = explore_sets.MAIN_ANSWERS_STEP  # byte copies of the main answers
C3TOK_HEADER = ["question_id", "k", "c3_tokens", "c1_tokens"]


def _cost(prompt: float, completion: float, price: tuple[float, float]) -> float:
    return (prompt * price[0] + completion * price[1]) / 1_000_000


# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------


def _entries(journal: Path) -> list[dict]:
    out = []
    for line in journal.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:  # a torn last line: that item is asked again
            break
    return out


def journal_usd(journal: Path) -> float:
    """USD of the items journaled in `journal` (each paid the moment it arrived): a header with
    `price_per_mtok` at that price; a judge step at the prices of the judge its header names
    (`JUDGE_PRICES`); anything else as the stress test charges it (`explore_sets`)."""
    entries = _entries(journal)
    if not entries or entries[0].get("kind") != "start":
        return 0.0
    start = entries[0]
    items = [e for e in entries if e.get("kind") == "item"]
    prompt = sum(e.get("prompt_tokens") or 0 for e in items)
    completion = sum(e.get("completion_tokens") or 0 for e in items)
    if start.get("price_per_mtok"):
        price = start["price_per_mtok"]
        return _cost(prompt, completion, (float(price[0]), float(price[1])))
    if start.get("step") in RATER_STEPS and start.get("model") in JUDGE_PRICES:
        return _cost(prompt, completion, JUDGE_PRICES[start["model"]])
    return explore_sets._journal_usd(journal)


def _ledger_key(run: str, record: dict) -> tuple:
    return (
        run,
        record.get("step"),
        record.get("strategy"),
        tuple(sorted((record.get("outputs_sha256") or {}).items())),
    )


def _ledger(robust_dir: Path) -> list[dict]:
    ledger = robust_dir / ROBUST_LEDGER_FILE_NAME
    if not ledger.exists():
        return []
    return [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line]


def record_spending(robust_dir: Path, run: str, record: dict) -> dict:
    """Append the cost of a paid step's `record` (its `cost_usd`, step, strategy and output
    hashes) to the spending ledger below `robust_dir`, which is only ever appended to: a set
    moved or deleted later keeps counting in `spent_usd`. Every paid step calls this right
    after appending its run record."""
    cost = record.get("cost_usd")
    if not isinstance(cost, int | float):
        raise ValueError(f"{run}: a spending entry needs a numeric cost_usd, got {cost!r}")
    entry = {
        "time": datetime.now(UTC).isoformat(),
        "run": run,
        "step": record.get("step"),
        "strategy": record.get("strategy"),
        "cost_usd": cost,
        "outputs_sha256": record.get("outputs_sha256") or {},
    }
    ledger = robust_dir / ROBUST_LEDGER_FILE_NAME
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return entry


def spent_usd(robust_dir: Path = ROBUST_DIR) -> float:
    """USD the robustness runs spent so far: every entry of the spending ledger
    (`record_spending`), plus the `cost_usd` of every record in a run log below `robust_dir`
    (any depth: also sets moved aside there) that the ledger does not hold yet (same run, step,
    strategy and output hashes), plus every journal below it that neither covers as it is now
    (`outputs_sha256`: a run that stopped; its answers are paid). A set must never be deleted:
    move it aside below `robust_dir`; the ledger keeps its recorded cost even so. The stress
    test's sets beside `robust_dir` never count."""
    if not robust_dir.is_dir():
        return 0.0
    ledger = _ledger(robust_dir)
    total = sum(float(e["cost_usd"]) for e in ledger)
    pending = Counter(_ledger_key(e["run"], e) for e in ledger)
    covered: set[tuple[str, str]] = {
        item for e in ledger for item in (e.get("outputs_sha256") or {}).items()
    }
    for runs in sorted(robust_dir.rglob(PILOT_RUNS_FILE_NAME)):
        for line in runs.read_text(encoding="utf-8").splitlines():
            record = json.loads(line) if line.strip() else {}
            cost = record.get("cost_usd")
            if isinstance(cost, int | float):
                key = _ledger_key(runs.parent.name, record)
                if pending[key] > 0:
                    pending[key] -= 1  # already in the ledger
                else:
                    total += cost
            covered |= set((record.get("outputs_sha256") or {}).items())
    for journal in sorted(robust_dir.rglob("*journal*.jsonl")):
        if (journal.name, sha256_of(journal)) not in covered:
            total += journal_usd(journal)
    return total


def require_budget(estimate_usd: float, robust_dir: Path = ROBUST_DIR, what: str = "") -> dict:
    """Refuse unless what the robustness runs spent plus `estimate_usd` x STRESS_COST_MARGIN
    fits within ROBUST_BUDGET_USD; return the three numbers."""
    spent = spent_usd(robust_dir)
    planned = estimate_usd * STRESS_COST_MARGIN
    if spent + planned > ROBUST_BUDGET_USD:
        raise RuntimeError(
            f"{what}: Schätzung {planned:.2f} USD (mit Aufschlag {STRESS_COST_MARGIN:.2f}) plus "
            f"bisher ausgegeben {spent:.2f} USD ergibt {spent + planned:.2f} USD und liegt über "
            f"dem Budget von {ROBUST_BUDGET_USD:.2f} USD (config.ROBUST_BUDGET_USD); es wurde "
            "nichts ausgegeben (ADR 0053)"
        )
    return {"spent_usd": spent, "estimate_usd": planned, "budget_usd": ROBUST_BUDGET_USD}


# ---------------------------------------------------------------------------
# Contexts: the main top-TOP_K and C3 token-matched
# ---------------------------------------------------------------------------


def _tokens_of(chunk: dict) -> int:
    """Tokens of a chunk in the shared token space (src/tokens.py, ADR 0019)."""
    return chunk["end_token"] - chunk["start_token"]


def c3tok_rows(ranked: Rankings, qids: list[str]) -> list[dict]:
    """Per question the k (1..C3TOK_MAX_K) of C3TOK_STRATEGY whose token sum is closest to the
    token sum of the top TOP_K of C3TOK_REFERENCE (ties: the smaller k), with both sums."""
    out = []
    for qid in qids:
        target = sum(_tokens_of(c) for c in ranked[(qid, C3TOK_REFERENCE)][:TOP_K])
        best_k, best_sum, total = 0, 0, 0
        for k, chunk in enumerate(ranked[(qid, C3TOK_STRATEGY)][:C3TOK_MAX_K], start=1):
            total += _tokens_of(chunk)
            if best_k == 0 or abs(total - target) < abs(best_sum - target):
                best_k, best_sum = k, total
        if best_k == 0:
            raise ValueError(f"{qid}: no {C3TOK_STRATEGY} chunk in the ranking")
        out.append({"question_id": qid, "k": best_k, "c3_tokens": best_sum, "c1_tokens": target})
    return out


def c3tok_k(ranked: Rankings, qids: list[str]) -> dict[str, int]:
    """Per question the k of C3 token-matched to the C1 top TOP_K (`c3tok_rows`)."""
    return {r["question_id"]: r["k"] for r in c3tok_rows(ranked, qids)}


def _chunks(root: Path, key: str) -> list[dict]:
    return load_jsonl(_at(CHUNK_FILES[key], root), "run src/chunking.py")


def _qids(root: Path) -> list[str]:
    rows = read_rows(
        _at(QUESTIONS_FILE, root), "question catalogue", QUESTIONS_HEADER, QUESTIONS_REQUIRED
    )
    return [r["question_id"] for r in rows]


def _main_top(root: Path) -> dict[tuple[str, str], list[str]]:
    """(question, strategy) -> chunk IDs of the main top-TOP_K ranking, by rank."""
    rows = read_rows(
        _at(RETRIEVED_RESULTS_FILE, root), "retrieval results", HEADER, HEADER, unique_ids=False
    )
    out: dict[tuple[str, str], list[tuple[int, str]]] = {}
    for r in rows:
        out.setdefault((r["question_id"], r["strategy"]), []).append(
            (int(r["rank"]), r["chunk_id"])
        )
    return {key: [cid for _, cid in sorted(v)] for key, v in out.items()}


def _catalogue(root: Path) -> list[Path]:
    """Questions, ground truth and sections below `root`: the relevance rule's inputs."""
    return [_at(p, root) for p in (QUESTIONS_FILE, GROUND_TRUTH_FILE, SECTIONS_FILE)]


def c3tok_ranking(root: Path) -> tuple[Rankings, list[str]]:
    """The exact cosine ranking of C3TOK_REFERENCE and C3TOK_STRATEGY over every chunk, to depth
    C3TOK_MAX_K (a prefix of `explore.rank_all`: the order is deterministic, ties by chunk ID),
    from the vectors the latest main retrieval used; refused unless its top TOP_K is the main
    ranking (`retrieved_results.csv`)."""
    keys = (C3TOK_REFERENCE, C3TOK_STRATEGY)
    chunk_files = {k: _at(CHUNK_FILES[k], root) for k in keys}
    vector_files = {k: _at(EMBEDDING_FILES[k], root) for k in keys}
    query_file = _at(QUERY_EMBEDDINGS_FILE, root)
    require_run(
        _at(EMBEDDING_RUNS_FILE, root),
        "retrieve",
        EXPERIMENT,
        [*_catalogue(root), query_file, *chunk_files.values(), *vector_files.values()],
        [_at(RETRIEVED_RESULTS_FILE, root)],
    )
    qids = _qids(root)
    ranked = rankings(chunk_files, vector_files, query_file, qids, C3TOK_MAX_K)
    main = _main_top(root)
    for qid in qids:
        for key in keys:
            if [c["chunk_id"] for c in ranked[(qid, key)][:TOP_K]] != main.get((qid, key)):
                raise RuntimeError(
                    f"{qid}/{key}: the exact ranking differs from {RETRIEVED_RESULTS_FILE.name} "
                    "of the main run; the vectors are not those of the main retrieval"
                )
    return ranked, qids


def contexts(root: Path) -> dict:
    """The contexts a run can use, as chunk IDs per (question, strategy): ROBUST_CONTEXT_MAIN
    (the main top TOP_K of every strategy) and ROBUST_CONTEXT_C3TOK (C3 only, its first k_q
    chunks of the full ranking), and the rows of `c3tok_rows`."""
    ranked, qids = c3tok_ranking(root)
    rows = c3tok_rows(ranked, qids)
    c3tok = {
        (r["question_id"], C3TOK_STRATEGY): [
            c["chunk_id"] for c in ranked[(r["question_id"], C3TOK_STRATEGY)][: r["k"]]
        ]
        for r in rows
    }
    return {ROBUST_CONTEXT_MAIN: _main_top(root), ROBUST_CONTEXT_C3TOK: c3tok, "c3tok_rows": rows}


def c3tok_results(root: Path, k: dict[str, int]) -> list[dict]:
    """Result rows (retrieve.HEADER) of C3TOK_STRATEGY at rank 1..k[question] of the exact
    ranking over every chunk, scored and judged relevant as `retrieve.py` does; ranks within
    the main top TOP_K must equal the main rows field for field."""
    qids = _qids(root)
    _, wanted = load_wanted(*_catalogue(root))
    chunks = {c["chunk_id"]: c for c in _chunks(root, C3TOK_STRATEGY)}
    with np.load(_at(QUERY_EMBEDDINGS_FILE, root)) as data:
        queries = {str(i): v for i, v in zip(data["ids"], data["vectors"], strict=True)}
    with np.load(_at(EMBEDDING_FILES[C3TOK_STRATEGY], root)) as data:
        ids = [str(i) for i in data["ids"]]
        vectors = data["vectors"]
    main_rows = read_rows(
        _at(RETRIEVED_RESULTS_FILE, root), "retrieval results", HEADER, HEADER, unique_ids=False
    )
    main = {(r["question_id"], r["strategy"], r["rank"]): r for r in main_rows}
    out = []
    for qid in qids:
        hits = exact_top_k(ids, vectors, queries[qid], k[qid])
        for rank, (cid, score) in enumerate(hits, start=1):
            hit = is_relevant(chunks[cid], wanted[qid], RELEVANCE_MIN_OVERLAP)
            row = dict(zip(HEADER, [qid, C3TOK_STRATEGY, str(rank), cid, f"{score:.6f}",
                                    str(int(hit))], strict=True))  # fmt: skip
            if rank <= TOP_K and row != main.get((qid, C3TOK_STRATEGY, str(rank))):
                raise RuntimeError(
                    f"{qid}/{C3TOK_STRATEGY} rank {rank}: the exact ranking differs from "
                    f"{RETRIEVED_RESULTS_FILE.name} of the main run"
                )
            out.append(row)
    return out


def _excerpts(ids: list[str], chunks: dict[str, dict]) -> int:
    """Tokens of the excerpts section the judge reads for a context (llm_rater.messages)."""
    return tokens.count(
        "\n\n".join(
            LLM_RATER_EXCERPT_TEMPLATE.format(n=n, text=chunks[cid]["text"])
            for n, cid in enumerate(ids, start=1)
        )
    )


def _all_chunks(root: Path) -> dict[str, dict]:
    return {c["chunk_id"]: c for key in STRATEGY_IDS for c in _chunks(root, key)}


def excerpt_tokens(root: Path, ctx: dict | None = None) -> dict:
    """Excerpt tokens the judge reads: the mean over the main answers C1-C3 (`main_mean`) and,
    per question, those of the C3 token-matched context (ROBUST_CONTEXT_C3TOK)."""
    ctx = ctx or contexts(root)
    chunks = _all_chunks(root)
    main = [
        _excerpts(ids, chunks)
        for (_, s), ids in ctx[ROBUST_CONTEXT_MAIN].items()
        if s in STRATEGY_IDS
    ]
    return {
        "main_mean": sum(main) / len(main),
        ROBUST_CONTEXT_C3TOK: {
            q: _excerpts(ids, chunks) for (q, _), ids in ctx[ROBUST_CONTEXT_C3TOK].items()
        },
    }


# ---------------------------------------------------------------------------
# Cost estimate
# ---------------------------------------------------------------------------


def _per_answer(root: Path, step: str, strategy: str) -> tuple[float, float]:
    """The main run's judge tokens per answer (prompt, completion) of record `step`."""
    record = latest_run(_at(GENERATION_RUNS_FILE, root), step, strategy)
    if record is None:
        raise RuntimeError(f"the main run has no {step} record")
    n = record["answers"]
    return record["prompt_tokens"] / n, record["completion_tokens"] / n


def _items(run: dict, ctx: dict, qids: list[str]) -> list[tuple[str, str, list[str]]]:
    """(question, strategy, context chunk IDs) of every answer of `run`."""
    source = ctx[run["context"] or ROBUST_CONTEXT_MAIN]
    return [(q, s, source[(q, s)]) for s in run["strategies"] for q in qids]


def _estimate_inputs(root: Path) -> dict:
    ctx = contexts(root)
    answers = read_rows(_at(GENERATED_ANSWERS_FILE, root), "answers", ANSWERS_HEADER, [], False)
    control = read_rows(
        _at(GENERATED_ANSWERS_CONTROL_FILE, root), "answers", ANSWERS_HEADER, [], False
    )
    return {
        "ctx": ctx,
        "qids": _qids(root),
        "chunks": _all_chunks(root),
        "prompt": {(r["question_id"], r["strategy"]): int(r["prompt_tokens"]) for r in answers},
        "control": len(control),
        "excerpts": excerpt_tokens(root, ctx),
        "rater": _per_answer(root, "llm_rater", EXPERIMENT),
        "rater_k0": _per_answer(root, "llm_rater_control", K0),
    }


def _generation_usd(run: dict, inp: dict) -> float:
    """The main prompt of each answer with its top-TOP_K context swapped for the run's (tokens
    of src/tokens.py), every completion at LLM_MAX_TOKENS, at the generator's prices."""
    if run["kind"] != "generate":
        return 0.0
    main = inp["ctx"][ROBUST_CONTEXT_MAIN]
    prompt_tokens = completion = 0
    for q, s, ids in _items(run, inp["ctx"], inp["qids"]):
        swapped = tokens.count(prompt.context(ids, inp["chunks"]))
        prompt_tokens += inp["prompt"][(q, s)] + swapped
        prompt_tokens -= tokens.count(prompt.context(main[(q, s)], inp["chunks"]))
        completion += LLM_MAX_TOKENS
    return _cost(prompt_tokens, completion, explore_sets.PRICES[run["generator"]])


def _rater_usd(run: dict, inp: dict) -> float:
    """The main judge's tokens per answer, the prompt longer or shorter by the excerpt tokens
    of the run's context over the main mean (the answers' length as in the main run), plus K0
    where the run rates it, at the prices of the run's judge."""
    prompt_per, completion_per = inp["rater"]
    excerpts = inp["excerpts"]
    chunks = inp["chunks"]
    prompt_tokens = completion = 0.0
    for q, _, ids in _items(run, inp["ctx"], inp["qids"]):
        if run["context"] == ROBUST_CONTEXT_C3TOK:
            own = excerpts[ROBUST_CONTEXT_C3TOK][q]
        else:
            own = _excerpts(ids, chunks)
        prompt_tokens += prompt_per + own - excerpts["main_mean"]
        completion += completion_per
    if run["with_control"]:
        prompt_tokens += inp["rater_k0"][0] * inp["control"]
        completion += inp["rater_k0"][1] * inp["control"]
    return _cost(max(prompt_tokens, 0.0), completion, JUDGE_PRICES[run["judge"]])


def embedding_usd(root: Path) -> float:
    """USD of embedding every chunk (C1-C3 and the control chunks) and every question with
    EMBED_SMALL_MODEL: their token count (src/tokens.py) at EMBED_SMALL_PRICE_PER_MTOK."""
    files = [*CHUNK_FILES.values(), *CONTROL_CHUNK_FILES.values()]
    texts = [c["text"] for f in files for c in load_jsonl(_at(f, root), "run src/chunking.py")]
    questions = read_rows(
        _at(QUESTIONS_FILE, root), "question catalogue", QUESTIONS_HEADER, QUESTIONS_REQUIRED
    )
    texts += [r["question"] for r in questions]
    return sum(tokens.count(t) for t in texts) * EMBED_SMALL_PRICE_PER_MTOK / 1_000_000


def estimate(names: list[str], root: Path, embed: bool = True) -> dict:
    """Cost of the runs `names` and, with `embed`, of E (USD): one row per run with its
    generation, judge and embedding part; the sum raw and x STRESS_COST_MARGIN."""
    inp = _estimate_inputs(root)
    rows = []
    for name in names:
        run = ROBUST_RUNS[name]
        rows.append(
            {
                "run": name,
                "generation_usd": _generation_usd(run, inp),
                "rater_usd": _rater_usd(run, inp),
                "embedding_usd": 0.0,
            }
        )
    if embed:
        rows.append(
            {
                "run": ROBUST_EMBED_RUN,
                "generation_usd": 0.0,
                "rater_usd": 0.0,
                "embedding_usd": embedding_usd(root),
            }
        )
    for r in rows:
        r["total_usd"] = r["generation_usd"] + r["rater_usd"] + r["embedding_usd"]
    raw = sum(r["total_usd"] for r in rows)
    return {"rows": rows, "raw_usd": raw, "total_usd": raw * STRESS_COST_MARGIN}


# ---------------------------------------------------------------------------
# Preflight
# ---------------------------------------------------------------------------


def final_steps(name: str) -> list[tuple[str, str]]:
    """(step, strategy) of the records that finish run `name` (its last paid steps): the judge
    over C1-C3 and, where it rates K0, over K0; for E its embedding record."""
    if name == ROBUST_EMBED_RUN:
        return [(EMBED_STEP, EXPERIMENT)]
    steps = [(RATER_STEPS[0], EXPERIMENT)]
    if ROBUST_RUNS[name]["with_control"]:
        steps.append((RATER_STEPS[1], K0))
    return steps


def output_steps(name: str) -> list[tuple[str, str]]:
    """(step, strategy) of the local records that write the values of a rated run after its
    judge: scores.csv (`rate_run`) and, where K0 is rated, scores_control.csv."""
    if name == ROBUST_EMBED_RUN:
        return []
    steps = [(SCORES_STEP, EXPERIMENT)]
    if ROBUST_RUNS[name]["with_control"]:
        steps.append((CONTROL_SCORES_STEP, K0))
    return steps


def paid_done(robust_dir: Path, name: str) -> bool:
    """Whether the set of `name` holds the record of every one of its final paid steps."""
    runs = robust_dir / name / PILOT_RUNS_FILE_NAME
    return all(latest_run(runs, step, strategy) is not None for step, strategy in final_steps(name))


def finished(robust_dir: Path, name: str) -> bool:
    """Whether the set of `name` holds the record of every one of its final steps: the paid
    ones and those that write its values (`output_steps`). A run stopped between the two is not
    finished: `rate_run` may run again (it pays nothing more) and writes the values."""
    runs = robust_dir / name / PILOT_RUNS_FILE_NAME
    steps = [*final_steps(name), *output_steps(name)]
    return all(latest_run(runs, step, strategy) is not None for step, strategy in steps)


def weak_reference_condition() -> str:
    """The stress-test condition c3tok-mini is compared with: the weak model at TOP_K."""
    (name,) = (
        n
        for n, c in explore_sets.CONDITIONS.items()
        if c["model"] == STRESS_WEAK_MODEL and c["k"] == TOP_K
    )
    return name


def _created(client, model: str) -> str | None:
    """Creation time of `model` (free lookup), None if the API does not list it."""
    try:
        return created_iso(explore_sets._lookup(client, model))
    except openai.NotFoundError:
        return None


def _model_drops(created: dict[str, dict]) -> dict[str, str]:
    """Run -> reason for every run the model-change rules of the spec drop."""
    drops: dict[str, str] = {}

    def changed(model: str) -> bool:
        c = created[model]
        return c["now"] is None or c["now"] != c["main_run"]

    for name, run in ROBUST_RUNS.items():
        if run["judge"] == LLM_RATER_MODEL and changed(LLM_RATER_MODEL):
            drops[name] = (
                f"Richter {LLM_RATER_MODEL} seit dem Hauptlauf geändert: die Werte würden mit "
                "denen des alten Richters verglichen (Modellwechsel, ADR 0053)"
            )
        elif run["generator"] == LLM_MODEL and changed(LLM_MODEL):
            drops[name] = (
                f"Antwortmodell {LLM_MODEL} seit dem Hauptlauf geändert (Modellwechsel, ADR 0053)"
            )
        elif run["generator"] == STRESS_WEAK_MODEL and changed(STRESS_WEAK_MODEL):
            drops[name] = (
                f"schwaches Modell {STRESS_WEAK_MODEL} nicht mehr der Stand von "
                f"{weak_reference_condition()} (Modellwechsel, ADR 0053)"
            )
        elif run["judge"] == JUDGE2_MODEL and created[JUDGE2_MODEL]["now"] is None:
            drops[name] = f"zweiter Richter {JUDGE2_MODEL} ist nicht gelistet (ADR 0053)"
    return drops


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _weak_reference(root: Path) -> str | None:
    """Creation time of the weak model in the stress test's generation at TOP_K, None if that
    set has no generation of STRESS_WEAK_MODEL."""
    runs = _at(EXPLORE_DIR, root) / weak_reference_condition() / PILOT_RUNS_FILE_NAME
    record = latest_run(runs, "generate", EXPERIMENT)
    if record is None or record.get("model") != STRESS_WEAK_MODEL:
        return None
    return record.get("model_created")


def runs_preflight(
    client=None,
    root: Path = ROOT,
    robust_dir: Path = ROBUST_DIR,
    drop: int = 0,
    out: Callable[[str], None] = print,
) -> dict:
    """Free lookups and the cost estimate of the robustness runs; prints a German summary and
    stores the result in `robust_dir`/preflight.json (an earlier one is kept, renamed by its
    time). `drop` N leaves out the first N runs of ROBUST_DROP_ORDER; the model-change rules
    leave out others (`dropped_models`, with the reason). `over_budget` says whether what was
    spent plus the estimate x STRESS_COST_MARGIN exceeds ROBUST_BUDGET_USD."""
    if not 0 <= drop <= len(ROBUST_DROP_ORDER):
        raise ValueError(
            f"--drop {drop}: between 0 and {len(ROBUST_DROP_ORDER)}, the length of "
            f"ROBUST_DROP_ORDER {ROBUST_DROP_ORDER} (ADR 0053)"
        )
    runs = _at(GENERATION_RUNS_FILE, root)
    luna_then = explore_sets._recorded(runs, "generate", EXPERIMENT)
    # the runs judged by LLM_RATER_MODEL rate C1-C3 and are compared with the main llm_rater
    # values, so that record is the reference (K0 is rated again only by the second judge)
    judge_then = explore_sets._recorded(runs, "llm_rater", EXPERIMENT)
    created = {
        LLM_MODEL: {
            "main_run": luna_then,
            "now": _created(client, LLM_MODEL),  # None if retired: counts as changed
        },
        LLM_RATER_MODEL: {
            "main_run": judge_then,
            "now": _created(client, LLM_RATER_MODEL),
        },
        STRESS_WEAK_MODEL: {
            "main_run": _weak_reference(root),
            "now": _created(client, STRESS_WEAK_MODEL),
        },
        JUDGE2_MODEL: {"main_run": None, "now": _created(client, JUDGE2_MODEL)},
        # E has no reference in the main run: its step checks the snapshot seen here
        EMBED_SMALL_MODEL: {"main_run": None, "now": _created(client, EMBED_SMALL_MODEL)},
    }
    luna_changed = created[LLM_MODEL]["now"] != luna_then
    judge_changed = created[LLM_RATER_MODEL]["now"] != judge_then
    dropped_models = _model_drops(created)
    dropped = list(ROBUST_DROP_ORDER[:drop])
    # finished runs (their last paid step recorded) are paid and in `spent`: never estimated again
    done = [n for n in KNOWN if finished(robust_dir, n)]
    names = [
        n for n in ROBUST_RUNS if n not in dropped_models and n not in dropped and n not in done
    ]
    est = estimate(names, root, embed=ROBUST_EMBED_RUN not in done)
    spent = spent_usd(robust_dir)
    result = {
        "luna_changed": luna_changed,
        "judge_changed": judge_changed,
        "runs": sorted(names),
        "done": done,
        "dropped": dropped,
        "dropped_models": dropped_models,
        "created": created,
        "estimate": est,
        "estimate_usd": est["total_usd"],
        "spent_usd": spent,
        "budget_usd": ROBUST_BUDGET_USD,
        "over_budget": spent + est["total_usd"] > ROBUST_BUDGET_USD,
    }
    result["within_budget"] = not result["over_budget"]
    out(summary(result))
    out_file = robust_dir / ROBUST_PREFLIGHT_FILE.name
    stored = {"label": LABEL, "time": datetime.now(UTC).isoformat(), **result}
    out_file.parent.mkdir(parents=True, exist_ok=True)
    if out_file.exists():  # keep the earlier result: which preflight a set relied on
        old = json.loads(out_file.read_text(encoding="utf-8")).get("time", "unknown")
        stamp = "".join(ch for ch in old if ch.isalnum())
        out_file.rename(out_file.with_name(f"{out_file.stem}.{stamp}{out_file.suffix}"))
    out_file.write_text(json.dumps(stored, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return result


def stored_preflight(robust_dir: Path = ROBUST_DIR) -> dict:
    """The stored preflight of the robustness runs; raise if there is none."""
    pre_file = robust_dir / ROBUST_PREFLIGHT_FILE.name
    if not pre_file.exists():
        raise RuntimeError(
            f"{pre_file} not found: run `uv run python src/explore.py --mode runs-preflight` "
            "first (ADR 0053)"
        )
    return json.loads(pre_file.read_text(encoding="utf-8"))


BUDGET_ADVICE = (
    "Entweder ROBUST_BUDGET_USD in src/config.py erhöhen (nach dem Aufladen des Guthabens) und "
    "die Vorabprüfung wiederholen, oder sie mit `--drop N` wiederholen: das verwirft die ersten N "
    f"Läufe von ROBUST_DROP_ORDER ({', '.join(ROBUST_DROP_ORDER)}) (ADR 0053)."
)


def require_runnable(pre: dict, name: str) -> None:
    """Refuse run `name` (or E) when the stored preflight `pre` dropped it (budget or model
    change), or any run while that preflight is over budget."""
    if name not in KNOWN:
        raise ValueError(f"unknown run {name!r}; known: {sorted(KNOWN)}")
    if name in pre.get("dropped", []):
        raise RuntimeError(
            f"{name}: {STRESS_DROPPED_NOTE}; die Vorabprüfung von {pre.get('time')} hat den Lauf "
            "verworfen (--drop, ADR 0053)"
        )
    if name in pre.get("done", []):
        raise RuntimeError(
            f"{name}: erledigt laut der Vorabprüfung von {pre.get('time')} (der letzte bezahlte "
            "Schritt ist aufgezeichnet); er läuft nicht noch einmal (ADR 0053)"
        )
    reason = (pre.get("dropped_models") or {}).get(name)
    if reason:
        raise RuntimeError(f"{name}: entfällt, {reason}; Vorabprüfung von {pre.get('time')}")
    if pre.get("over_budget"):
        raise RuntimeError(
            f"Schätzung über Budget: {pre['estimate_usd']:.2f} USD plus bisher ausgegeben "
            f"{pre.get('spent_usd', 0.0):.2f} USD > {pre['budget_usd']:.2f} USD (Vorabprüfung "
            f"von {pre.get('time')}); es wurde nichts ausgegeben. {BUDGET_ADVICE}"
        )


def summary(result: dict) -> str:
    """The preflight result as a readable German text."""
    lines = [
        "Vorabprüfung der Robustheitsläufe (explorativ, ADR 0053): nur kostenlose Abfragen",
        "",
    ]
    for model, c in result["created"].items():
        then = ", ".join(_as_list(c["main_run"])) or "nicht verwendet"
        lines.append(f"  {model}: erstellt {c['now'] or 'nicht gelistet'} (Referenz: {then})")
    lines.append("")
    if result.get("done"):
        lines.append(f"  Erledigt (in 'bisher ausgegeben' enthalten): {', '.join(result['done'])}.")
    for name, reason in sorted(result["dropped_models"].items()):
        lines.append(f"  ENTFÄLLT {name}: {reason}.")
    if result["dropped"]:
        lines.append(
            f"  Verworfen (--drop {len(result['dropped'])}, Reihenfolge ROBUST_DROP_ORDER): "
            f"{', '.join(result['dropped'])}: {STRESS_DROPPED_NOTE}."
        )
    lines += ["", "  Lauf          Generierung  Bewerter  Embedding  Summe (USD)"]
    for r in result["estimate"]["rows"]:
        lines.append(
            f"  {r['run']:<12}  {r['generation_usd']:>10.2f}  {r['rater_usd']:>8.2f}  "
            f"{r['embedding_usd']:>9.2f}  {r['total_usd']:>10.2f}"
        )
    est = result["estimate"]
    budget = result["budget_usd"]
    total = result["spent_usd"] + est["total_usd"]
    lines += [
        "",
        f"  Ohne Aufschlag: {est['raw_usd']:.2f} USD; mit Aufschlag {STRESS_COST_MARGIN:.2f}: "
        f"{est['total_usd']:.2f} USD; bisher ausgegeben: {result['spent_usd']:.2f} USD.",
        "  Annahmen: Generierung = Prompt des Hauptlaufs mit dem Kontext des Laufs (C3 "
        f"tokengleich: k_q Chunks je Frage), jede Antwort mit {LLM_MAX_TOKENS} Ausgabe-Tokens; "
        "Bewerter = Tokens je Antwort des Hauptlaufs, Prompt um die Auszüge des Laufs "
        "gegenüber dem Mittel des Hauptlaufs verschoben, Antwortlängen wie im Hauptlauf, zu den "
        "Preisen des jeweiligen Richters; E = Tokens aller Chunks und Fragen.",
    ]
    if result["over_budget"]:
        lines.append(
            f"  Schätzung über Budget: {total:.2f} USD > {budget:.2f} USD (ROBUST_BUDGET_USD); "
            f"jeder bezahlte Schritt verweigert. {BUDGET_ADVICE}"
        )
    else:
        lines.append(
            f"  Schätzung im Budget: {total:.2f} USD ≤ {budget:.2f} USD (ROBUST_BUDGET_USD)."
        )
    lines.append("  Es wurde nichts ausgegeben.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Set folders
# ---------------------------------------------------------------------------

COPIED = (QUESTIONS_FILE, GROUND_TRUTH_FILE, KEY_POINTS_FILE, CATALOGUE_FREEZE_FILE)


def prepare_run(name: str, root: Path = ROOT, robust_dir: Path = ROBUST_DIR) -> Path:
    """Create the set folder `robust_dir/<name>` from the main run below `root`; return it.

    Every set holds byte-identical copies of the frozen main catalogue and key points, the main
    key-point freeze record (copied_from main) and an `explore_copy` record, like a stress-test
    set. Then by run: a rated run (repeat-rate, judge2-main) the main answers C1-C3 (K0 too
    where it rates them) and the main ranking, copied (`explore_main_answers`, as main-k5); a
    generated run its context as `retrieved_results.csv` (`explore_context`): the main top
    TOP_K (repeat-gen) or C3 only at k_q per question with `c3tok_context.csv` (c3tok-*).

    Refuses an unknown run, a missing preflight, a run it dropped or any run while it is over
    budget, and an existing folder. Built in a temporary folder next to it and renamed at the
    end, so a stop leaves no half-built set."""
    if name not in ROBUST_RUNS:
        raise ValueError(f"unknown run {name!r}; known: {sorted(ROBUST_RUNS)}")
    run = ROBUST_RUNS[name]
    set_dir = robust_dir / name
    if set_dir.exists():
        raise FileExistsError(
            f"{set_dir} exists; a robustness set is prepared once. To redo a broken set, move it "
            "aside below the robustness folder (e.g. superseded/), never delete it: its cost "
            "keeps counting (ADR 0053)"
        )
    require_runnable(stored_preflight(robust_dir), name)
    explore_sets._require_frozen_main(root)
    main_q, main_gt = _at(QUESTIONS_FILE, root), _at(GROUND_TRUTH_FILE, root)
    chunk_files = [_at(CHUNK_FILES[key], root) for key in STRATEGY_IDS]
    main_results = _at(RETRIEVED_RESULTS_FILE, root)
    # the main ranking is the output of the latest retrieval over exactly these files
    require_run(
        _at(EMBEDDING_RUNS_FILE, root),
        "retrieve",
        EXPERIMENT,
        [main_q, main_gt, *chunk_files],
        [main_results],
    )
    main_answers = _at(GENERATED_ANSWERS_FILE, root)
    main_control = _at(GENERATED_ANSWERS_CONTROL_FILE, root)
    main_generate = {}
    if run["kind"] == "rate":  # the main answers are the output of the latest main generation
        main_generate = require_run(
            _at(GENERATION_RUNS_FILE, root),
            "generate",
            EXPERIMENT,
            [main_results, main_q, main_gt, *chunk_files],
            [main_answers, main_control],
        )
    c3tok: dict = {}
    if run["context"] == ROBUST_CONTEXT_C3TOK:  # local work before any file is written
        c3tok["rows"] = contexts(root)["c3tok_rows"]
        c3tok["k"] = {r["question_id"]: r["k"] for r in c3tok["rows"]}
        c3tok["results"] = c3tok_results(root, c3tok["k"])

    robust_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=robust_dir, prefix=f".{name}."))
    try:
        copies = []
        for path in COPIED:
            shutil.copyfile(_at(path, root), tmp / path.name)
            copies.append(tmp / path.name)
        runs = tmp / PILOT_RUNS_FILE_NAME
        # carried, not re-made: the freeze of the key points happened once, in the main run
        freeze = latest_run(_at(GENERATION_RUNS_FILE, root), "key_points", EXPERIMENT)
        append_record(freeze | {"copied_from": "main"}, runs)
        append_step_run(
            explore_sets.COPY_STEP, EXPERIMENT, [_at(p, root) for p in COPIED], copies, runs
        )
        # named like the inputs generate.py and evaluate_answers.scaffold check of a retrieval
        inputs = [tmp / QUESTIONS_FILE.name, tmp / GROUND_TRUTH_FILE.name, *chunk_files]
        results = tmp / RETRIEVED_RESULTS_FILE.name
        if run["kind"] == "rate":
            answers = tmp / GENERATED_ANSWERS_FILE.name
            shutil.copyfile(main_results, results)
            shutil.copyfile(main_answers, answers)
            outputs, sources = [answers], {answers.name: sha256_of(main_answers)}
            if run["with_control"]:
                control = tmp / GENERATED_ANSWERS_CONTROL_FILE.name
                shutil.copyfile(main_control, control)
                outputs.append(control)
                sources[control.name] = sha256_of(main_control)
            sources[results.name] = sha256_of(main_results)
            append_step_run(
                MAIN_ANSWERS_STEP,
                EXPERIMENT,
                inputs,
                [*outputs, results],
                runs,
                {
                    "run": name,
                    "k": TOP_K,
                    "source_sha256": sources,
                    "source_model_created": main_generate.get("model_created"),
                },
            )
        elif run["context"] == ROBUST_CONTEXT_MAIN:
            shutil.copyfile(main_results, results)
            append_step_run(
                CONTEXT_STEP,
                EXPERIMENT,
                inputs,
                [results],
                runs,
                {"run": name, "context": run["context"], "source_sha256": sha256_of(main_results)},
            )
        else:
            table = tmp / C3TOK_CONTEXT_FILE_NAME
            write_csv(results, HEADER, c3tok["results"])
            write_csv(table, C3TOK_HEADER, c3tok["rows"])
            vectors = [_at(EMBEDDING_FILES[k], root) for k in (C3TOK_REFERENCE, C3TOK_STRATEGY)]
            append_step_run(
                CONTEXT_STEP,
                EXPERIMENT,
                [*inputs, _at(SECTIONS_FILE, root), _at(QUERY_EMBEDDINGS_FILE, root), *vectors],
                [results, table],
                runs,
                {
                    "run": name,
                    "context": run["context"],
                    "k": c3tok["k"],
                    "source_sha256": sha256_of(main_results),
                },
            )
        os.rename(tmp, set_dir)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return set_dir


# ---------------------------------------------------------------------------
# Paid steps: the guards every one of them runs
# ---------------------------------------------------------------------------


class GuardedClient:
    """The OpenAI client of a paid step with `before_call` run before every paid request (chat
    and embeddings); the free model lookups pass through. `after_embed` sees every embedding
    response (the embedding check journals its usage)."""

    def __init__(
        self,
        client,
        before_call: Callable[[], None],
        after_embed: Callable[[object], None] | None = None,
    ) -> None:
        self._client = client
        self._before = before_call
        self._after_embed = after_embed
        self.models = client.models
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._chat))
        self.embeddings = SimpleNamespace(create=self._embed)

    def _chat(self, **request):
        self._before()
        return self._client.chat.completions.create(**request)

    def _embed(self, **request):
        self._before()
        response = self._client.embeddings.create(**request)
        if self._after_embed is not None:
            self._after_embed(response)
        return response


def _api(client):
    """The given client, or the real one (reads the API key; only outside tests)."""
    return client if client is not None else _openai_client()


def spend_guard(robust_dir: Path, what: str, per_call_usd: float, calls: int) -> Callable[[], None]:
    """The budget check a paid step runs before each of its `calls` paid requests: what the
    robustness runs spent so far (`spent_usd`: the step's own journal included, it is not
    covered by a record yet) plus the estimate of the requests still to come (this one
    included, `per_call_usd` each) x STRESS_COST_MARGIN must fit ROBUST_BUDGET_USD. A journal
    that costs more than estimated thus stops the step before the budget is gone."""
    made = 0

    def before_call() -> None:
        nonlocal made
        left = max(calls - made, 1) * per_call_usd
        spent = spent_usd(robust_dir)
        if spent + left * STRESS_COST_MARGIN > ROBUST_BUDGET_USD:
            raise RuntimeError(
                f"{what}: nach {made} Aufrufen bisher ausgegeben {spent:.2f} USD (Journal "
                f"eingeschlossen) plus Rest {left * STRESS_COST_MARGIN:.2f} USD (mit Aufschlag) "
                f"liegt über dem Budget von {ROBUST_BUDGET_USD:.2f} USD; der Schritt hält an, "
                "das Journal behält das Bezahlte (ADR 0050, 0053)"
            )
        made += 1

    return before_call


PAID_STEPS = ("generate", *RATER_STEPS, EMBED_STEP)


def reconcile_ledger(robust_dir: Path, name: str) -> list[dict]:
    """Append to the spending ledger every costed record of a paid step in the set of `name`
    that it does not hold yet (same run, step, strategy and output hashes): a stop between a
    run record and its `record_spending` is healed at the start of the next paid step. Return
    the entries added."""
    runs = robust_dir / name / PILOT_RUNS_FILE_NAME
    if not runs.exists():
        return []
    have = Counter(_ledger_key(e["run"], e) for e in _ledger(robust_dir))
    added = []
    for line in runs.read_text(encoding="utf-8").splitlines():
        record = json.loads(line) if line.strip() else {}
        if record.get("step") not in PAID_STEPS or not isinstance(
            record.get("cost_usd"), int | float
        ):
            continue
        key = _ledger_key(name, record)
        if have[key] > 0:
            have[key] -= 1
        else:
            added.append(record_spending(robust_dir, name, record))
    return added


def _begin_paid_step(name: str, robust_dir: Path) -> dict:
    """The stored preflight, after healing the spending ledger of `name` (`reconcile_ledger`)
    and the preflight's verdict on `name` (`require_runnable`); called right after the
    clean-tree check."""
    if name in KNOWN:
        reconcile_ledger(robust_dir, name)
    pre = stored_preflight(robust_dir)
    require_runnable(pre, name)
    return pre


def require_model_state(client, pre: dict, model: str) -> str:
    """The creation time of `model` now (free lookup); refused unless it is the one the stored
    preflight `pre` saw and, for a model of the main run (answer model, judge) or of the
    stress test (weak model), the one their records name. The second judge and the small
    embedding model have no reference but the preflight."""
    now = _created(client, model)
    seen = pre.get("created", {}).get(model, {})
    referenced = model not in (JUDGE2_MODEL, EMBED_SMALL_MODEL)
    then = seen.get("main_run") if referenced else None
    if now is None or now != seen.get("now") or (referenced and now != then):
        raise RuntimeError(
            f"{model} was created {now}, the preflight of {pre.get('time')} saw "
            f"{seen.get('now')} (reference {then}): run the robustness preflight again; nothing "
            "was asked (model-change rule, ADR 0053)"
        )
    return now


# ---------------------------------------------------------------------------
# Generation (A1 repeat-gen, B c3tok-luna and c3tok-mini)
# ---------------------------------------------------------------------------


def _set_context(set_dir: Path) -> dict[tuple[str, str], list[str]]:
    """(question, strategy) -> chunk IDs by rank of the set's retrieved_results.csv."""
    rows = read_rows(
        set_dir / RETRIEVED_RESULTS_FILE.name, "retrieval results", HEADER, HEADER, False
    )
    out: dict[tuple[str, str], list[tuple[int, str]]] = {}
    for r in rows:
        out.setdefault((r["question_id"], r["strategy"]), []).append(
            (int(r["rank"]), r["chunk_id"])
        )
    return {key: [cid for _, cid in sorted(v)] for key, v in out.items()}


def generation_settled(set_dir: Path) -> set[tuple[str, str]]:
    """(question, strategy) of the answers that need no further paid call: the latest journal
    entry of the job is usable, or the job used REASK_LIMIT answers already (then the step
    refuses it instead of asking). An unusable answer that may still be asked once more is
    not settled, so estimates and the guard reserve its call (ADR 0053)."""
    items = explore_sets._journal_items(set_dir / GENERATION_JOURNAL_FILE.name)
    latest: dict[tuple[str, str], dict] = {}
    asked: Counter = Counter()
    for e in items:
        key = (e["question_id"], e["strategy"])
        latest[key] = e
        asked[key] += 1
    return {k for k, e in latest.items() if generate.unusable(e) is None or asked[k] >= REASK_LIMIT}


def rater_settled(set_dir: Path) -> set[tuple[str, str]]:
    """As `generation_settled` for the judge's journals (C1-C3 by code through the set's
    scoring key, K0 by question), with the key points of each question for the check."""
    out = set_dir / LLM_RATER_DIR_NAME
    points = Counter(
        r["question_id"]
        for r in read_rows(
            set_dir / KEY_POINTS_FILE.name, "key points", KEY_POINTS_HEADER, [], False
        )
    )
    by_code = {}
    if (set_dir / SCORING_KEY_FILE.name).exists():
        by_code = {
            r["code"]: (r["question_id"], r["strategy"])
            for r in read_rows(
                set_dir / SCORING_KEY_FILE.name, "scoring key", KEY_HEADER, KEY_HEADER, False
            )
        }
    settled: set[tuple[str, str]] = set()
    for journal, control in (
        (out / LLM_RATER_JOURNAL_FILE_NAME, False),
        (out / LLM_RATER_CONTROL_JOURNAL_FILE_NAME, True),
    ):
        latest: dict[str, dict] = {}
        asked: Counter = Counter()
        for e in explore_sets._journal_items(journal):
            latest[e["code"]] = e
            asked[e["code"]] += 1
        for code, e in latest.items():
            key = (e["question_id"], K0) if control else by_code.get(code)
            if key is None:
                raise RuntimeError(
                    f"{journal} holds code {code} the set's scoring key does not know"
                )
            ok = llm_rater.unusable(e, points[e["question_id"]], control) is None
            if ok or asked[code] >= REASK_LIMIT:
                settled.add(key)
    return settled


def generation_estimate(name: str, robust_dir: Path = ROBUST_DIR, root: Path = ROOT) -> float:
    """USD (no margin) of the answers of run `name` its journal does not hold yet (those are
    paid and in `spent_usd`): per answer the main prompt with its top-TOP_K context swapped for
    the set's context (retrieved_results.csv of the set), every completion at LLM_MAX_TOKENS,
    at the generator's prices."""
    run = ROBUST_RUNS[name]
    set_dir = robust_dir / name
    done = generation_settled(set_dir)
    main = _main_top(root)
    chunks = _all_chunks(root)
    answers = read_rows(_at(GENERATED_ANSWERS_FILE, root), "answers", ANSWERS_HEADER, [], False)
    main_prompt = {(r["question_id"], r["strategy"]): int(r["prompt_tokens"]) for r in answers}
    prompt_tokens = completion = 0
    for (q, s), ids in sorted(_set_context(set_dir).items()):
        if s not in run["strategies"] or (q, s) in done:
            continue
        prompt_tokens += main_prompt[(q, s)] + tokens.count(prompt.context(ids, chunks))
        prompt_tokens -= tokens.count(prompt.context(main[(q, s)], chunks))
        completion += LLM_MAX_TOKENS
    return _cost(prompt_tokens, completion, explore_sets.PRICES[run["generator"]])


def main_messages_sha256(root: Path = ROOT) -> dict[tuple[str, str], str]:
    """(question, strategy) -> messages_sha256 of every C1-C3 request of the main generation
    journal; refused unless the journal's settings (model, reasoning effort, temperature, seed,
    token limit, prompts) are the pinned ones a repeat sends."""
    journal = _at(GENERATION_JOURNAL_FILE, root)
    if not journal.exists():
        raise RuntimeError(
            f"{journal.name} of the main run not found ({journal}); a repeat must prove it sends "
            "exactly the main run's requests (ADR 0053)"
        )
    entries = _entries(journal)
    start = entries[0] if entries else {}
    want = {**generation_settings(), "prompts_sha256": run_log.prompts_sha256()}
    keys = ("model", "reasoning_effort", "temperature", "seed", "max_completion_tokens")
    differ = [k for k in (*keys, "prompts_sha256") if start.get(k) != want[k]]
    if differ:
        raise RuntimeError(
            f"{journal.name} of the main run was asked with other settings ({', '.join(differ)}) "
            "than a repeat sends; nothing was asked (ADR 0053)"
        )
    return {
        (e["question_id"], e["strategy"]): e["messages_sha256"]
        for e in entries
        if e.get("kind") == "item" and e.get("strategy") in STRATEGY_IDS
    }


def _require_context(name: str, set_dir: Path, root: Path) -> dict:
    """The set's context record (`explore_context` of this run and context, covering its
    retrieved_results.csv as it is now), refused unless its source is the latest main
    ranking."""
    run = ROBUST_RUNS[name]
    runs = set_dir / PILOT_RUNS_FILE_NAME
    record = require_run(
        runs, CONTEXT_STEP, EXPERIMENT, [], [set_dir / RETRIEVED_RESULTS_FILE.name]
    )
    if (record.get("run"), record.get("context")) != (name, run["context"]):
        raise RuntimeError(f"{set_dir} holds no {CONTEXT_STEP} record of {name}")
    main = latest_run(_at(EMBEDDING_RUNS_FILE, root), "retrieve", EXPERIMENT)
    main_hash = (main or {}).get("outputs_sha256", {}).get(RETRIEVED_RESULTS_FILE.name)
    if main_hash is None or record.get("source_sha256") != main_hash:
        raise RuntimeError(
            f"{set_dir}: its context comes from another main ranking than the latest main "
            "retrieve run; move the set aside below the robustness folder and prepare it again"
        )
    return record


def generate_run(name: str, client=None, robust_dir: Path = ROBUST_DIR, root: Path = ROOT) -> int:
    """Generate the answers of run `name` (repeat-gen, c3tok-luna, c3tok-mini) into its set;
    return their number.

    The request of every answer is built by `generate.generate` (system prompt, template,
    chunks in rank order) from the set's context: repeat-gen the main top TOP_K, refused
    unless every request equals the main run's journaled one (`main_messages_sha256`);
    c3tok-* only C3 with its k_q chunks per question. Settings of the generator: the answer
    model with its pinned effort and seed, or the weak model as the stress test runs it
    (STRESS_SEED, no reasoning_effort, fingerprints logged, not fatal).

    Guards, in this order, before the first paid call: clean tree, the run is generated (not
    rated), stored preflight and its verdict, the set and its context record, no earlier
    generation (a finished set is never overwritten), the main requests (repeat-gen), the
    budget for the answers the journal does not hold yet, the model's creation time against
    the preflight and the main run. While running, `spend_guard` checks the budget before every
    paid request. The run record goes into the set's runs.jsonl, then into the spending
    ledger (`record_spending`)."""
    run_log.require_clean_tree()
    if name not in ROBUST_RUNS:
        raise ValueError(f"unknown run {name!r}; known: {sorted(ROBUST_RUNS)}")
    run = ROBUST_RUNS[name]
    if run["kind"] != "generate":
        raise ValueError(f"{name} holds the main run's answers; it is rated, never generated")
    pre = _begin_paid_step(name, robust_dir)
    set_dir = robust_dir / name
    if not set_dir.is_dir():
        raise FileNotFoundError(f"{set_dir} not found: prepare the run first")
    runs = set_dir / PILOT_RUNS_FILE_NAME
    if latest_run(runs, "generate", EXPERIMENT) is not None:
        raise FileExistsError(
            f"{set_dir} is generated already; a robustness set is never generated again "
            "(ADR 0050, 0053)"
        )
    context = _require_context(name, set_dir, root)
    expected = main_messages_sha256(root) if run["context"] == ROBUST_CONTEXT_MAIN else None
    model = run["generator"]
    settings = explore_sets._condition(model, TOP_K, (), False)
    pending = generation_estimate(name, robust_dir, root)
    require_budget(pending, robust_dir, f"{name}: Generierung")
    calls = len(run["strategies"]) * len(_qids(root)) - len(generation_settled(set_dir))
    require_model_state(_api(client), pre, model)
    guard = spend_guard(robust_dir, f"{name}: Generierung", pending / max(calls, 1), calls)
    api = GuardedClient(_api(client), guard)
    k = context["k"] if run["context"] == ROBUST_CONTEXT_C3TOK else TOP_K
    count = generate.generate(
        functools.partial(llm_client.complete, client=api),
        lambda: llm_client.model_created(api, model=model),
        results_file=set_dir / RETRIEVED_RESULTS_FILE.name,
        questions_file=set_dir / QUESTIONS_FILE.name,
        ground_truth_file=set_dir / GROUND_TRUTH_FILE.name,
        chunk_files={key: _at(path, root) for key, path in CHUNK_FILES.items()},
        out_file=set_dir / GENERATED_ANSWERS_FILE.name,
        control_file=set_dir / GENERATED_ANSWERS_CONTROL_FILE.name,
        runs_file=runs,
        retrieval_runs_file=runs,
        model=model,
        reasoning_effort=settings["reasoning_effort"],
        seed=settings["seed"],
        price=settings["price"],
        retrieval_step=CONTEXT_STEP,
        with_control=False,
        strict_fingerprint=settings["strict_fingerprint"],
        k=k,
        extra={"run": name, "context": run["context"], "label": LABEL},
        strategies=tuple(run["strategies"]),
        expect_messages_sha256=expected,
        reask_unusable=True,
    )
    record_spending(robust_dir, name, latest_run(runs, "generate", EXPERIMENT))
    return count


# ---------------------------------------------------------------------------
# Rating (A1, A2, B with the main judge; C with the second judge)
# ---------------------------------------------------------------------------

SCAFFOLD_SKIPS = ("scores_file", "checks_file", "key_points_file")  # not scaffold's keys


def _answer_rows(path: Path) -> list[dict]:
    if not path.exists():
        raise RuntimeError(f"{path} not found: generate the run first")
    return read_rows(path, "answers", ANSWERS_HEADER, [], False)


def _rater_part(
    rows: list[dict],
    main_rows: list[dict],
    per_answer: tuple[float, float],
    chunks: dict[str, dict] | None,
) -> tuple[float, float]:
    """Judge tokens (prompt, completion) of rating `rows`: per answer the main judge's tokens
    per answer, the prompt longer or shorter by the answer's length over the main mean and (RAG
    answers, `chunks`) by its excerpts over the main mean, the completion scaled up, never down,
    by the length ratio."""
    mean = sum(int(r["completion_tokens"]) for r in main_rows) / len(main_rows)

    def excerpts(r: dict) -> int:
        return _excerpts([c for c in r["sources"].split(ID_SEPARATOR) if c], chunks)

    shift = 0.0
    if chunks is not None:
        shift = sum(excerpts(r) for r in main_rows) / len(main_rows)
    prompt_tokens = completion = 0.0
    for r in rows:
        length = int(r["completion_tokens"])
        own = excerpts(r) if chunks is not None else 0.0
        prompt_tokens += per_answer[0] + length - mean + own - shift
        completion += per_answer[1] * max(1.0, length / mean)
    return max(prompt_tokens, 0.0), completion


def rater_estimate(
    name: str, robust_dir: Path = ROBUST_DIR, root: Path = ROOT, control: bool | None = None
) -> float:
    """USD (no margin) of the judge of run `name` on the answers of its set that its journals do
    not hold yet (those are paid and in `spent_usd`), from the set's actual answers and
    excerpts (`_rater_part`) at the prices of the run's judge. `control` None: C1-C3 and, where
    the run rates it, K0; False: C1-C3 only; True: K0 only."""
    run = ROBUST_RUNS[name]
    set_dir = robust_dir / name
    done = rater_settled(set_dir)
    price = JUDGE_PRICES[run["judge"]]
    total = 0.0
    if control is not True:
        rows = _answer_rows(set_dir / GENERATED_ANSWERS_FILE.name)
        rows = [r for r in rows if (r["question_id"], r["strategy"]) not in done]
        main = _answer_rows(_at(GENERATED_ANSWERS_FILE, root))
        per = _per_answer(root, RATER_STEPS[0], EXPERIMENT)
        total += _cost(*_rater_part(rows, main, per, _all_chunks(root)), price)
    if control is True or (control is None and run["with_control"]):
        rows = _answer_rows(set_dir / GENERATED_ANSWERS_CONTROL_FILE.name)
        rows = [r for r in rows if (r["question_id"], K0) not in done]
        main = _answer_rows(_at(GENERATED_ANSWERS_CONTROL_FILE, root))
        per = _per_answer(root, RATER_STEPS[1], K0)
        total += _cost(*_rater_part(rows, main, per, None), price)
    return total


def _step_done(runs: Path, step: str, strategy: str, check: Callable[[], object]) -> bool:
    """Whether `step` ran for this set: False while `runs` holds no record of it; with a record,
    `check` (its files as they are now) must pass, any inconsistency is an error, never a reason
    to run the step again."""
    if latest_run(runs, step, strategy) is None:
        return False
    check()
    return True


def _require_answers(name: str, set_dir: Path, pre: dict) -> str:
    """The step that made the set's answers; refused unless its record is there and, for new
    answers, comes from the generator snapshot the preflight saw."""
    run = ROBUST_RUNS[name]
    step = MAIN_ANSWERS_STEP if run["kind"] == "rate" else "generate"
    record = latest_run(set_dir / PILOT_RUNS_FILE_NAME, step, EXPERIMENT)
    if record is None:
        raise RuntimeError(
            f"{set_dir} has no {step} record: "
            + ("prepare the run first" if step == MAIN_ANSWERS_STEP else "generate the run first")
        )
    if step == "generate":
        model = run["generator"]
        want = pre.get("created", {}).get(model, {}).get("now")
        if (record.get("model"), record.get("model_created")) != (model, want):
            raise RuntimeError(
                f"{set_dir}: its answers come from {record.get('model')} created "
                f"{record.get('model_created')}, the preflight of {pre.get('time')} saw {model} "
                f"created {want}; nothing was judged (model-change rule, ADR 0053)"
            )
    elif record.get("run") != name:
        raise RuntimeError(f"{set_dir} holds the main answers of {record.get('run')}, not {name}")
    return step


def _rater_guard(name: str, robust_dir: Path, estimate_usd: float, calls: int, api):
    guard = spend_guard(robust_dir, f"{name}: Bewertung", estimate_usd / max(calls, 1), calls)
    return GuardedClient(api, guard)


def rate_run(name: str, client=None, robust_dir: Path = ROBUST_DIR, root: Path = ROOT) -> dict:
    """Rate the answers of run `name` with its judge and write the set's LLM-only scores
    (scores.csv, and scores_control.csv where the run rates K0); return the counts.

    The judge is `llm_rater.run` with the run's judge: LLM_RATER_MODEL as in the experiment, or
    JUDGE2_MODEL (no reasoning_effort, temperature and seed of the experiment's judge, its
    prices, changing fingerprints logged). The blind scaffold of the set (only C3 for a
    c3tok set), the key points frozen on the main item file below `root`; scores.csv as
    `hybrid.llm_scores` derives llm_rater/scores.csv (record SCORES_STEP); K0 (judge2-main) with
    its own scaffold, the K0 rules and `hybrid.llm_control_scores`.

    Guards before the first paid call: clean tree, stored preflight and its verdict, the
    answers' record (new answers from the generator snapshot the preflight saw), scores not
    written yet (a rated set is never rated again), the budget for what the journals do not hold
    yet, estimated from the set's actual answers (`rater_estimate`), the judge's creation time
    against the preflight (and the main run for LLM_RATER_MODEL). While running, `spend_guard`
    checks the budget before every request. Each judge record, then the spending ledger."""
    run_log.require_clean_tree()
    if name not in ROBUST_RUNS:
        raise ValueError(f"unknown run {name!r}; known: {sorted(ROBUST_RUNS)}")
    run = ROBUST_RUNS[name]
    pre = _begin_paid_step(name, robust_dir)
    set_dir = robust_dir / name
    if not set_dir.is_dir():
        raise FileNotFoundError(f"{set_dir} not found: prepare the run first")
    answers_step = _require_answers(name, set_dir, pre)
    strategies = tuple(run["strategies"])
    freeze_items = _at(SCORING_ITEMS_FILE, root)
    p = llm_rater.paths(set_dir) | {"freeze_items_file": freeze_items}
    h = hybrid.paths(set_dir) | {"llm_scores_file": set_dir / SCORES_FILE.name}
    c = control_k0.control_paths(set_dir)
    runs = p["runs_file"]
    final = [h["llm_scores_file"]] + ([c["control_scores_file"]] if run["with_control"] else [])
    if all(f.exists() for f in final):
        raise FileExistsError(
            f"{set_dir}: {', '.join(f.name for f in final)} exist; a robustness set is rated once "
            "(ADR 0050, 0053)"
        )
    rated = _step_done(runs, llm_rater.STEP, EXPERIMENT, lambda: hybrid.require_llm_run(h))
    k0_rated = not run["with_control"] or _step_done(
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
    main_usd = 0.0 if rated else rater_estimate(name, robust_dir, root, False)
    k0_usd = 0.0 if k0_rated else rater_estimate(name, robust_dir, root, True)
    budget = require_budget(main_usd + k0_usd, robust_dir, f"{name}: Bewertung")
    api = _api(client)
    if not (rated and k0_rated):  # a paid rating remains: the live judge must be the one seen
        live = require_model_state(api, pre, run["judge"])
        # C1-C3 and K0 of one set come from one judge snapshot (AGENTS.md, experiment validity):
        # a phase already rated must name the live snapshot, else the remaining phase is refused
        for step, strategy in ((llm_rater.STEP, EXPERIMENT),
                               (llm_rater.CONTROL_STEP, control_k0.CODE_SUFFIX)):  # fmt: skip
            earlier = latest_run(runs, step, strategy)
            if earlier is not None and earlier.get("model_created") != live:
                raise RuntimeError(
                    f"{name}: {step} was rated by the judge snapshot "
                    f"{earlier.get('model_created')}, the live one is {live}; the remaining "
                    "phase would mix two snapshots, nothing was asked (ADR 0053)"
                )
    judged = {"run": name, "label": LABEL}
    done = rater_settled(set_dir)
    if not rated:
        scaffold_args = {
            k: v
            for k, v in evaluate_answers.pilot_paths(set_dir).items()
            if k not in SCAFFOLD_SKIPS
        }
        scaffold_args["chunk_files"] = {k: _at(f, root) for k, f in CHUNK_FILES.items()}
        evaluate_answers.scaffold(
            **scaffold_args,
            answers_step=answers_step,
            strategies=None if strategies == tuple(STRATEGY_IDS) else strategies,
        )
        calls = len(_answer_rows(set_dir / GENERATED_ANSWERS_FILE.name))
        calls -= len([d for d in done if d[1] != K0])
        guarded = _rater_guard(name, robust_dir, main_usd, calls, api)
        record = llm_rater.run(p, guarded, judge=run["judge"], extra=judged, reask_unusable=True)
        record_spending(robust_dir, name, record)
    scores_inputs = [h["llm_sheet_file"], h["llm_checks_file"], h["key_file"], h["key_points_file"]]
    if not _step_done(
        runs,
        SCORES_STEP,
        EXPERIMENT,
        lambda: require_run(runs, SCORES_STEP, EXPERIMENT, scores_inputs, [h["llm_scores_file"]]),
    ):
        rows = hybrid.llm_scores(h, freeze_items, strategies)
        write_csv(h["llm_scores_file"], SCORES_HEADER, rows)
        append_step_run(
            SCORES_STEP,
            EXPERIMENT,
            scores_inputs,
            [h["llm_scores_file"]],
            runs,
            extra={"run": name, "rater": hybrid.RATER_LLM, "judge": run["judge"], "label": LABEL},
        )
    out = {"run": name, "answers": len(read_csv(h["llm_scores_file"], SCORES_HEADER))}
    if run["with_control"]:
        if not k0_rated:
            if not _step_done(
                runs,
                "scaffold",
                control_k0.CODE_SUFFIX,
                lambda: require_run(
                    runs, "scaffold", control_k0.CODE_SUFFIX, [], [p["control_items_file"]]
                ),
            ):
                control_k0.scaffold_control(
                    **{k: v for k, v in c.items() if k in control_k0.SCAFFOLD_KEYS},
                    answers_step=answers_step,  # the main K0 answers, copied
                )
            main_rec = latest_run(runs, llm_rater.STEP, EXPERIMENT)
            now = _created(api, run["judge"])  # free lookup: the snapshot may have moved meanwhile
            if main_rec is None or now != main_rec.get("model_created"):
                raise RuntimeError(
                    f"{name}: C1-C3 were rated by the judge snapshot "
                    f"{(main_rec or {}).get('model_created')}, the live one is now {now}; K0 would "
                    "mix two snapshots, nothing was asked for K0 (ADR 0053)"
                )
            calls = len(_answer_rows(set_dir / GENERATED_ANSWERS_CONTROL_FILE.name))
            calls -= len([d for d in done if d[1] == K0])
            guarded = _rater_guard(name, robust_dir, k0_usd, calls, api)
            record = llm_rater.run(
                p, guarded, control=True, judge=run["judge"], extra=judged, reask_unusable=True
            )
            record_spending(robust_dir, name, record)
        hybrid.llm_control_scores(h)  # no closed-book verdicts: the set is no main catalogue
        out["control_answers"] = len(
            read_csv(c["control_scores_file"], control_k0.CONTROL_SCORES_HEADER)
        )
    return out | {"budget": budget}


# ---------------------------------------------------------------------------
# Embedding check (E): the chunks and questions with the smaller embedding model
# ---------------------------------------------------------------------------


def _embed_inputs(root: Path) -> list[tuple[str, list[str], list[str], Path]]:
    """(vector file name, IDs, texts, input file) of every vector file of E: the chunks of
    C1-C3 and K1 (named like the main run's vector files) and the questions (named like its
    query vectors, in catalogue order as `retrieve.py` embeds them)."""
    out = []
    for key, path in ALL_CHUNK_FILES.items():
        chunks = load_jsonl(_at(path, root), "run src/chunking.py")
        ids, texts = [c["chunk_id"] for c in chunks], [c["text"] for c in chunks]
        out.append((ALL_EMBEDDING_FILES[key].name, ids, texts, _at(path, root)))
    questions_file = _at(QUESTIONS_FILE, root)
    questions = read_rows(
        questions_file, "question catalogue", QUESTIONS_HEADER, QUESTIONS_REQUIRED
    )
    qids, texts = [q["question_id"] for q in questions], [q["question"] for q in questions]
    out.append((QUERY_EMBEDDINGS_FILE.name, qids, texts, questions_file))
    return out


def _embed_state(root: Path, robust_dir: Path) -> tuple[list, list[Path]]:
    """The vector files of E still to embed and those stored already (exactly these IDs and
    texts, of EMBED_SMALL_MODEL; any other stored file is refused by `load_vectors`)."""
    out_dir = robust_dir / ROBUST_EMBED_RUN
    pending, stored = [], []
    for name, ids, texts, source in _embed_inputs(root):
        if load_vectors(out_dir / name, ids, texts, model=EMBED_SMALL_MODEL) is None:
            pending.append((name, ids, texts, source))
        else:
            stored.append(out_dir / name)
    return pending, stored


def embed_estimate(root: Path = ROOT, robust_dir: Path = ROBUST_DIR) -> float:
    """USD (no margin) of what E still has to embed: the tokens (src/tokens.py) of the files not
    stored yet and of the canary probes of those stored (ADR 0024), at
    EMBED_SMALL_PRICE_PER_MTOK."""
    pending, stored = _embed_state(root, robust_dir)
    texts = [t for _, _, file_texts, _ in pending for t in file_texts]
    texts += [t for path in stored for t in _probes(path)[0]]
    return sum(tokens.count(t) for t in texts) * EMBED_SMALL_PRICE_PER_MTOK / 1_000_000


def embed_run(client=None, root: Path = ROOT, robust_dir: Path = ROBUST_DIR) -> dict:
    """Embed the chunks of C1-C3 and K1 and the questions with EMBED_SMALL_MODEL into
    `robust_dir`/ROBUST_EMBED_RUN (vector files named like the main run's, with the model in
    each file) and append the record EMBED_STEP there; return it.

    Guards before the first paid call: clean tree, stored preflight and its verdict, E not
    finished (never embedded again), the budget for the files not stored yet. Every embedding
    request is journaled (its usage, ADR 0050) the moment it returns, and `spend_guard` checks
    the budget before each. A stopped run resumes file by file: stored files are reused after a
    canary on their probes (ADR 0024), and the journal header holds the model's creation time,
    so a changed model refuses the resume. The record (model, dimensions, tokens of every
    session, USD, input and output hashes) goes into the folder's runs.jsonl, then into the
    spending ledger. Retrieval on these vectors is local (`explore_retrieval.rankings`, which
    refuses query and chunk vectors of different models)."""
    run_log.require_clean_tree()
    pre = _begin_paid_step(ROBUST_EMBED_RUN, robust_dir)
    out_dir = robust_dir / ROBUST_EMBED_RUN
    if finished(robust_dir, ROBUST_EMBED_RUN):
        raise FileExistsError(
            f"{out_dir} holds its {EMBED_STEP} record; the embedding check runs once (ADR 0053)"
        )
    inputs = _embed_inputs(root)
    pending, stored = _embed_state(root, robust_dir)
    estimate = embed_estimate(root, robust_dir)
    require_budget(estimate, robust_dir, f"{ROBUST_EMBED_RUN}: Embedding")
    calls = sum(math.ceil(len(texts) / EMBEDDING_BATCH_SIZE) for _, _, texts, _ in pending)
    calls += 1 if stored else 0
    api = _api(client)
    require_model_state(api, pre, EMBED_SMALL_MODEL)  # the snapshot the preflight saw
    created_before = llm_client.model_created(api, model=EMBED_SMALL_MODEL)  # free lookup
    sources = list(dict.fromkeys(source for *_, source in inputs))
    price = [EMBED_SMALL_PRICE_PER_MTOK, 0.0]
    journal_file = out_dir / EMBED_SMALL_JOURNAL_FILE_NAME
    journal = Journal(
        journal_file,
        {
            "step": EMBED_STEP,
            "strategy": EXPERIMENT,
            "model": EMBED_SMALL_MODEL,
            "dimensions": EMBED_SMALL_DIMENSIONS,
            "price_per_mtok": price,
            "model_created": created_iso(created_before),
            "inputs_sha256": {f.name: sha256_of(f) for f in sources},
        },
        session=environment(),
    )
    current = {"file": ""}

    def journaled(response) -> None:
        journal.append(
            {
                "kind": "item",
                "file": current["file"],
                "inputs": len(response.data),
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": 0,
                "http_errors": drain_http_errors(),
            }
        )

    guard = spend_guard(
        robust_dir, f"{ROBUST_EMBED_RUN}: Embedding", estimate / max(calls, 1), calls
    )
    guarded = GuardedClient(api, guard, journaled)

    def embedder(texts: list[str]):
        return embed_texts(
            texts, guarded, model=EMBED_SMALL_MODEL, dimensions=EMBED_SMALL_DIMENSIONS
        )

    canary_cosine = None
    try:
        if stored:  # the files of an earlier session must share the model behind the name
            current["file"] = "canary"
            canary_cosine, _ = check_vintage(embedder, stored, model=EMBED_SMALL_MODEL)
        for name, ids, texts, _ in pending:
            current["file"] = name
            vectors = embedder(texts).vectors
            tmp = out_dir / f".{name}.tmp.npz"  # renamed whole: a stop leaves no torn file
            save_vectors(tmp, ids, texts, vectors, model=EMBED_SMALL_MODEL)
            os.replace(tmp, out_dir / name)
        created_after = llm_client.model_created(api, model=EMBED_SMALL_MODEL)
        if created_after != created_before:
            raise RuntimeError(
                f"the model behind {EMBED_SMALL_MODEL} changed during the run (created "
                f"{created_iso(created_before)}, now {created_iso(created_after)}); no record "
                "was written (ADR 0053)"
            )
    except BaseException as error:
        journal.abort(error, http_errors=drain_http_errors())
        raise
    outputs = []
    for name, ids, texts, _ in inputs:
        if load_vectors(out_dir / name, ids, texts, model=EMBED_SMALL_MODEL) is None:
            raise RuntimeError(f"{out_dir / name} missing after the run")
        outputs.append(out_dir / name)
    items = journal.of("item")
    by_file = Counter()
    for e in items:
        by_file[e["file"]] += e["prompt_tokens"]
    total = sum(e["prompt_tokens"] for e in items)
    record = {
        "date": datetime.now(UTC).date().isoformat(),
        **environment(),
        "step": EMBED_STEP,
        "strategy": EXPERIMENT,
        "run": ROBUST_EMBED_RUN,
        "label": LABEL,
        "model": EMBED_SMALL_MODEL,
        "dimensions": EMBED_SMALL_DIMENSIONS,
        "model_created": created_iso(created_before),
        "price_per_mtok": price,
        "input_tokens": total,
        "by_file": dict(sorted(by_file.items())),
        "vectors": {name: len(ids) for name, ids, _, _ in inputs},
        "canary_min_cosine": canary_cosine,
        "sessions": len(journal.of("session")),
        "session_commits": session_commits(journal),
        "aborts": len(journal.of("abort")),
        "http_errors": sum(len(e.get("http_errors", [])) for e in journal.entries),
        "inputs_sha256": {f.name: sha256_of(f) for f in sources},
        "outputs_sha256": {f.name: sha256_of(f) for f in [*outputs, journal_file]},
        "cost_usd": round(total * EMBED_SMALL_PRICE_PER_MTOK / 1_000_000, 10),
    }
    append_record(record, out_dir / PILOT_RUNS_FILE_NAME)
    record_spending(robust_dir, ROBUST_EMBED_RUN, record)
    return record
