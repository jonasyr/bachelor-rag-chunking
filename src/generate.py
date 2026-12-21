"""Answer generation (ADR 0006, 0014, 0033).

For every question of the catalogue and every experiment strategy C1-C3, builds the prompt from
the top-k chunks of retrieved_results.csv in rank order (docs/reference/prompts.md), asks the
pinned model (config.LLM_MODEL, temperature 0, reasoning effort "none") and writes
generated_answers.csv. All strategies run together from the same inputs; the control K1 gets no
answers (ADR 0026). The control K0 answers every question once without excerpts (closed-book
prompt, ADR 0040) in the same run, into generated_answers_control.csv (ADR 0041). The main
catalogue is used only while it matches its freeze record (ADR 0030), and everything is checked
before the first API call.

OpenAI offers the model only as an alias, so the answers are generated once: an existing
answer file is never overwritten, the results must come from the latest retrieval run over the
current questions and chunk files, and the run stops without writing anything if an answer is
cut off or empty, if the API reports a different model or system fingerprint within the run, or
if the creation time of the model object behind the alias differs before and after the run.
The run log records the model and fingerprint the API reported, the input and output checksums,
tokens and cost per strategy.

Output schema of both files (docs/reference/data-formats.md): question_id, strategy, answer,
sources, prompt_tokens, completion_tokens
"""

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import asdict, fields
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from atomic_csv import write_csv
from config import (
    CATALOGUE_FREEZE_FILE,
    CHUNK_FILES,
    CONTROL_ANSWER_STRATEGIES,
    DOCUMENTS_FILE,
    EMBEDDING_RUNS_FILE,
    GENERATED_ANSWERS_CONTROL_FILE,
    GENERATED_ANSWERS_FILE,
    GENERATION_JOURNAL_FILE,
    GENERATION_RUNS_FILE,
    GROUND_TRUTH_FILE,
    ID_SEPARATOR,
    LLM_MODEL,
    LLM_PRICE_INPUT_PER_MTOK,
    LLM_PRICE_OUTPUT_PER_MTOK,
    LLM_REASONING_EFFORT,
    LLM_SEED,
    PILOT_RUNS_FILE_NAME,
    QUESTIONS_FILE,
    REASK_LIMIT,
    RETRIEVED_RESULTS_FILE,
    SECTIONS_FILE,
    STRATEGY_IDS,
    TOP_K,
    UNUSABLE_SHOWN_CHARS,
)
from embed import load_jsonl
from embedding_client import drain_http_errors
from evaluate_retrieval import ranked_results
from freeze import is_main_catalogue, require_frozen
from journal import Journal
from llm_client import Completer, Completion, ModelCreated, complete, model_created
from prompt import closed_book_messages, context, messages
from retrieve import QUESTIONS_HEADER, QUESTIONS_REQUIRED, read_rows
from run_log import (
    append_generation_run,
    environment,
    generation_cost,
    generation_settings,
    prompts_sha256,
    require_run,
    session_commits,
    sha256_of,
)

ANSWERS_HEADER = [
    "question_id",
    "strategy",
    "answer",
    "sources",
    "prompt_tokens",
    "completion_tokens",
]


COMPLETION_FIELDS = [f.name for f in fields(Completion) if f.name != "raw"]


def messages_sha256(msgs: list[dict]) -> str:
    return hashlib.sha256(json.dumps(msgs, ensure_ascii=False).encode()).hexdigest()


def usage_detail(response: dict, name: str) -> int:
    """reasoning_tokens or cached_tokens from a raw response's usage details (0 if absent)."""
    usage = response.get("usage") or {}
    for details in ("completion_tokens_details", "prompt_tokens_details"):
        value = (usage.get(details) or {}).get(name)
        if value is not None:
            return int(value)
    return 0


def checked(
    answer: Completion,
    label: str,
    models: set[str],
    fingerprints: set[str],
    strict_fingerprint: bool = True,
) -> Completion:
    """The answer, unless it is cut off, empty or from another model or backend configuration
    (system_fingerprint, when the API reports one) than the run so far. Without
    `strict_fingerprint` (the weak model of the stress test only, ADR 0052) a changed
    fingerprint is collected in `fingerprints` instead of stopping the run."""
    if answer.finish_reason != "stop":
        raise RuntimeError(
            f"{label}: the answer ended with finish_reason={answer.finish_reason!r}, not 'stop'; "
            "nothing was written (ADR 0033)"
        )
    if not answer.text.strip():
        raise RuntimeError(f"{label}: the answer is empty; nothing was written (ADR 0033)")
    models.add(answer.model)
    if len(models) > 1:
        raise RuntimeError(
            f"{label}: the API reported the models {sorted(models)} within one run; nothing was "
            "written (ADR 0033)"
        )
    if answer.system_fingerprint:
        fingerprints.add(answer.system_fingerprint)
    if strict_fingerprint and len(fingerprints) > 1:
        raise RuntimeError(
            f"{label}: the backend configuration changed within one run (system_fingerprint "
            f"{sorted(fingerprints)}); nothing was written (ADR 0033)"
        )
    return answer


def unusable(entry: dict) -> str | None:
    """Why a journaled answer cannot be used (cut off or empty), or None."""
    if entry.get("finish_reason") != "stop":
        return f"finish_reason={entry.get('finish_reason')!r}, not 'stop'"
    if not (entry.get("text") or "").strip():
        return "finish_reason='stop' but the answer is empty"
    return None


def created_iso(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, UTC).isoformat()


def generate(
    completer: Completer = complete,
    model_created: ModelCreated = model_created,
    results_file: Path = RETRIEVED_RESULTS_FILE,
    questions_file: Path = QUESTIONS_FILE,
    ground_truth_file: Path = GROUND_TRUTH_FILE,
    sections_file: Path = SECTIONS_FILE,
    documents_file: Path = DOCUMENTS_FILE,
    freeze_file: Path = CATALOGUE_FREEZE_FILE,
    chunk_files: dict[str, Path] = CHUNK_FILES,
    out_file: Path = GENERATED_ANSWERS_FILE,
    control_file: Path = GENERATED_ANSWERS_CONTROL_FILE,
    runs_file: Path = GENERATION_RUNS_FILE,
    retrieval_runs_file: Path = EMBEDDING_RUNS_FILE,
    legacy_retrieval: bool = False,
    journal_file: Path | None = None,
    *,
    model: str = LLM_MODEL,
    reasoning_effort: str | None = LLM_REASONING_EFFORT,
    seed: int = LLM_SEED,
    price: tuple[float, float] | None = None,
    retrieval_step: str = "retrieve",
    with_control: bool = True,
    strict_fingerprint: bool = True,
    k: int | Mapping[str, int] = TOP_K,
    extra: dict | None = None,
    strategies: tuple[str, ...] | None = None,
    expect_messages_sha256: Mapping[tuple[str, str], str] | None = None,
    reask_unusable: bool = False,
) -> int:
    """Write one answer per question and experiment strategy; return the number of answers.

    `legacy_retrieval` lets a retrieval record without an output checksum (pilot sets, written
    before 17.10.2026) pass on its inputs; the main experiment always needs the checksum.

    The keyword-only parameters exist for the exploratory stress test (ADR 0052) and are
    refused for the main answer files: another model, reasoning effort (None: the field is not
    sent), seed and price (input, output USD per 1M tokens); the run record `retrieval_step`
    that produced `results_file`; K0 only `with_control`; fingerprint changes logged, not
    fatal, without `strict_fingerprint`; `k` results per question and strategy; `extra`
    fields for journal header and run record. With every default the run, its journal and its
    record are exactly those of the main experiment.

    For the robustness runs (ADR 0053): `k` may map each question to its own k (C3
    token-matched), `strategies` answers only those experiment strategies (the results file
    holds only theirs; the record keeps the step's strategy "C1,C2,C3" and lists them), and
    `expect_messages_sha256` ((question, strategy) -> messages_sha256, e.g. of the main run's
    journal) refuses before any paid call unless every request is exactly that one. With
    `reask_unusable` an unusable answer (cut off or empty) stops the run right after its call
    with a message naming the model, the finish_reason and the start of the output (the first
    call is thus a canary), and a rerun asks a journaled unusable answer once more (a new
    journal entry, the last one counts; `reasked` in the record).
    """
    prices = price or (LLM_PRICE_INPUT_PER_MTOK, LLM_PRICE_OUTPUT_PER_MTOK)
    chosen = (model, reasoning_effort, seed)
    pinned = (LLM_MODEL, LLM_REASONING_EFFORT, LLM_SEED)
    exploratory = (
        chosen != pinned
        or prices != (LLM_PRICE_INPUT_PER_MTOK, LLM_PRICE_OUTPUT_PER_MTOK)
        or (retrieval_step, with_control, strict_fingerprint, k) != ("retrieve", True, True, TOP_K)
        or bool(extra)
        or strategies is not None
    )
    main_files = {GENERATED_ANSWERS_FILE.resolve(), GENERATED_ANSWERS_CONTROL_FILE.resolve()}
    if exploratory and {out_file.resolve(), control_file.resolve()} & main_files:
        raise ValueError(
            "the main answer file is written only with the pinned settings (LLM_MODEL, its "
            f"reasoning effort, seed and price, TOP_K = {TOP_K}, K0, strict fingerprint; ADR "
            "0033); other settings are for the exploratory sets (ADR 0052)"
        )
    main_logs = {GENERATION_RUNS_FILE.resolve(), EMBEDDING_RUNS_FILE.resolve()}
    if exploratory and {runs_file.resolve(), retrieval_runs_file.resolve()} & main_logs:
        raise ValueError(
            "an exploratory run never reads its retrieval from or logs into the main run log "
            "(ADR 0052); pass the set's runs.jsonl"
        )
    if not strict_fingerprint and model == LLM_MODEL:
        raise ValueError(
            f"strict_fingerprint=False is for the weak model only; {LLM_MODEL} always stops on a "
            "changed system_fingerprint (ADR 0033, 0052)"
        )
    # settings other than the pinned ones go to the completer explicitly (llm_client.complete)
    with_settings = cast(Callable[..., Completion], completer)
    ask = (
        completer
        if chosen == pinned
        else lambda msgs: with_settings(
            msgs, model=model, reasoning_effort=reasoning_effort, seed=seed
        )
    )
    explore_fields = (
        {
            "top_k": k,
            "retrieval_step": retrieval_step,
            "with_control": with_control,
            "strict_fingerprint": strict_fingerprint,
            "price_per_mtok": list(prices),
            **({"strategies": list(strategies)} if strategies is not None else {}),
            **(extra or {}),
        }
        if exploratory
        else {}
    )
    journal_file = journal_file or out_file.with_name(GENERATION_JOURNAL_FILE.name)
    for path in (out_file, control_file) if with_control else (out_file,):
        if path.exists():
            raise FileExistsError(
                f"{path} exists; answers are generated once (ADR 0033). If it was written without "
                f"a run record (a stop right after writing), delete both answer files: a new run "
                f"takes every answer from {journal_file.name} and calls the API for none (ADR 0050)"
            )
    require_frozen(questions_file, ground_truth_file, sections_file, documents_file, freeze_file)
    keys = list(STRATEGY_IDS)  # always the complete experiment, never K1 (ADR 0026)
    if sorted(chunk_files) != sorted(keys):
        raise ValueError(f"chunk_files must cover exactly the strategies {sorted(keys)}")
    answered = keys if strategies is None else [key for key in keys if key in strategies]
    if strategies is not None and (not answered or len(answered) != len(set(strategies))):
        raise ValueError(f"strategies {strategies} must be experiment strategies of {keys}")
    questions = sorted(
        read_rows(questions_file, "question catalogue", QUESTIONS_HEADER, QUESTIONS_REQUIRED),
        key=lambda q: q["question_id"],
    )
    chunks = {
        c["chunk_id"]: c
        for key in keys
        for c in load_jsonl(chunk_files[key], "run src/chunking.py first")
    }
    qids = [q["question_id"] for q in questions]
    inputs = [questions_file, ground_truth_file, *(chunk_files[k] for k in keys)]
    # the results must come from the latest retrieval over exactly these files (ADR 0033)
    require_run(
        retrieval_runs_file,
        retrieval_step,
        ",".join(keys),
        inputs,
        [results_file],
        outputs_required=not legacy_retrieval,
    )
    grouped = ranked_results(results_file, qids, answered, chunks, k=k)

    created_before = model_created()  # free lookup, only after every local check
    jobs = [
        (
            q["question_id"],
            key,
            messages(
                q["question"],
                context([r["chunk_id"] for r in grouped[(q["question_id"], key)]], chunks),
            ),
        )
        for q in questions
        for key in answered
    ]
    (control,) = CONTROL_ANSWER_STRATEGIES  # K0: no retrieval, the closed-book prompt (ADR 0041)
    if with_control:
        jobs += [
            (q["question_id"], control, closed_book_messages(q["question"])) for q in questions
        ]
    if expect_messages_sha256 is not None:  # before the journal: nothing is paid yet
        differ = [
            f"{qid}/{key}"
            for qid, key, msgs in jobs
            if expect_messages_sha256.get((qid, key)) != messages_sha256(msgs)
        ]
        if differ:
            raise RuntimeError(
                f"the requests of {', '.join(differ)} differ from those expected (e.g. the main "
                "run's journal); nothing was asked (ADR 0053)"
            )
    journal = Journal(
        journal_file,
        {
            "step": "generate",
            "strategy": ",".join(keys),
            **generation_settings(model, reasoning_effort, seed),
            "prompts_sha256": prompts_sha256(),
            "model_created": created_iso(created_before),
            "inputs_sha256": {f.name: sha256_of(f) for f in [results_file, *inputs]},
            **explore_fields,
        },
        session=environment(),
    )
    done = {(e["question_id"], e["strategy"]): e for e in journal.of("item")}
    # paid answers per job: an unusable one is asked once more, never a third time (ADR 0053)
    asked = Counter((e["question_id"], e["strategy"]) for e in journal.of("item"))
    answers: dict[tuple[str, str], Completion] = {}
    models: set[str] = set()
    fingerprints: set[str] = set()
    received = 0
    try:
        for qid, key, msgs in jobs:
            digest = messages_sha256(msgs)
            entry = done.get((qid, key))
            if entry is not None and entry["messages_sha256"] != digest:
                raise RuntimeError(
                    f"{qid}/{key}: the journaled answer was asked with another prompt; nothing "
                    "was written (ADR 0050)"
                )
            if entry is not None and reask_unusable and unusable(entry):
                if asked[(qid, key)] >= REASK_LIMIT:
                    raise RuntimeError(
                        f"{qid}/{key}: unusable again after it was asked once more; a further "
                        "paid call is refused (ADR 0053). Look at the journal before going on."
                    )
                entry = None  # paid, journaled and unusable: asked once more
            if entry is None:  # not yet paid for: ask the API and journal the answer at once
                answer = ask(msgs)
                entry = {
                    "kind": "item",
                    "question_id": qid,
                    "strategy": key,
                    "messages_sha256": digest,
                    **{k: v for k, v in asdict(answer).items() if k != "raw"},
                    "response": answer.raw,
                    "http_errors": drain_http_errors(),
                }
                journal.append(entry)
                received += 1
            reason = unusable(entry) if reask_unusable else None
            if reason:
                shown = (entry.get("text") or "")[:UNUSABLE_SHOWN_CHARS]
                raise RuntimeError(
                    f"{qid}/{key}: unusable answer of {model} (reported {entry.get('model')}): "
                    f"{reason}; output begins {shown!r}. "
                    "The journal keeps it (paid); a rerun asks it once more (ADR 0050, 0053)"
                )
            answers[(qid, key)] = checked(
                Completion(**{f: entry[f] for f in COMPLETION_FIELDS}),
                f"{qid}/{key}",
                models,
                fingerprints,
                strict_fingerprint,
            )
        created_after = model_created()
        if created_after != created_before:
            raise RuntimeError(
                f"the model behind {model} changed during the run (created "
                f"{created_iso(created_before)}, now {created_iso(created_after)}); nothing was "
                "written (ADR 0033)"
            )
    except BaseException as error:
        journal.abort(error, answers_received=received, http_errors=drain_http_errors())
        raise

    def row(qid: str, key: str) -> dict:
        answer = answers[(qid, key)]
        sources = [] if key == control else [r["chunk_id"] for r in grouped[(qid, key)]]
        return {
            "question_id": qid,
            "strategy": key,
            "answer": answer.text,
            "sources": ID_SEPARATOR.join(sources),
            "prompt_tokens": answer.prompt_tokens,
            "completion_tokens": answer.completion_tokens,
        }

    rows = [row(qid, key) for qid, key, _ in jobs if key != control]
    control_rows = [row(qid, key) for qid, key, _ in jobs if key == control]
    by_strategy = {}
    for key in [*answered, control] if with_control else answered:
        items = [e for e in journal.of("item") if e["strategy"] == key]
        p = sum(e["prompt_tokens"] for e in items)
        c = sum(e["completion_tokens"] for e in items)
        by_strategy[key] = {
            "prompt_tokens": p,
            "completion_tokens": c,
            "reasoning_tokens": sum(usage_detail(e["response"], "reasoning_tokens") for e in items),
            "cached_tokens": sum(usage_detail(e["response"], "cached_tokens") for e in items),
            "cost_usd": generation_cost(p, c, price),
        }
    if reask_unusable:  # journal entries beyond one per answer: answers asked once more
        items = journal.of("item")
        explore_fields["reasked"] = len(items) - len(
            {(e["question_id"], e["strategy"]) for e in items}
        )
    if not strict_fingerprint:  # every reported configuration and how many answers it gave
        counts = Counter(a.system_fingerprint for a in answers.values() if a.system_fingerprint)
        explore_fields["system_fingerprints"] = dict(sorted(counts.items()))
    outputs = [out_file, control_file] if with_control else [out_file]
    write_csv(out_file, ANSWERS_HEADER, rows)
    if with_control:
        write_csv(control_file, ANSWERS_HEADER, control_rows)
    append_generation_run(
        {
            "step": "generate",
            "strategy": ",".join(keys),
            "model_reported": next(iter(models), None),
            "model_created": created_iso(created_before),
            # one configuration, or None (none reported, or several without strict_fingerprint)
            "system_fingerprint": next(iter(fingerprints)) if len(fingerprints) == 1 else None,
            "prompts_sha256": prompts_sha256(),
            "answers": len(rows),
            "control_answers": len(control_rows),
            "sessions": len(journal.of("session")),
            "session_commits": session_commits(journal),
            "aborts": len(journal.of("abort")),
            "http_errors": sum(len(e.get("http_errors", [])) for e in journal.entries),
            "inputs_sha256": {f.name: sha256_of(f) for f in [results_file, *inputs]},
            "outputs_sha256": {f.name: sha256_of(f) for f in [*outputs, journal_file]},
            "by_strategy": by_strategy,
            **explore_fields,
        },
        sum(v["prompt_tokens"] for v in by_strategy.values()),
        sum(v["completion_tokens"] for v in by_strategy.values()),
        runs_file,
        settings=generation_settings(model, reasoning_effort, seed),
        price=price,
    )
    return len(rows)


def pilot_paths(set_dir: Path) -> dict:
    """The files of a pilot set (data/pilot/...); it has no freeze record and its own run log,
    whose retrieval records may predate output checksums."""
    return {
        "results_file": set_dir / RETRIEVED_RESULTS_FILE.name,
        "questions_file": set_dir / QUESTIONS_FILE.name,
        "ground_truth_file": set_dir / GROUND_TRUTH_FILE.name,
        "out_file": set_dir / GENERATED_ANSWERS_FILE.name,
        "control_file": set_dir / GENERATED_ANSWERS_CONTROL_FILE.name,
        "runs_file": set_dir / PILOT_RUNS_FILE_NAME,
        "retrieval_runs_file": set_dir / PILOT_RUNS_FILE_NAME,
        "legacy_retrieval": True,
    }


if __name__ == "__main__":
    import argparse
    import logging

    from run_log import require_clean_tree

    p = argparse.ArgumentParser(
        description=(
            "Generate one answer per question and strategy C1-C3 plus the closed-book "
            "control K0 (ADR 0033, 0041)."
        )
    )
    p.add_argument(
        "--set", type=Path, metavar="DIR", help="a pilot set (e.g. data/pilot/hard) instead"
    )
    args = p.parse_args()
    if args.set and is_main_catalogue(
        args.set / QUESTIONS_FILE.name, args.set / GROUND_TRUTH_FILE.name
    ):
        raise SystemExit(f"{args.set} holds the main catalogue; run without --set (ADR 0033)")
    paths = pilot_paths(args.set) if args.set else {}
    if not args.set:
        require_clean_tree()
    logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("openai").setLevel(logging.INFO)  # shows each SDK retry (ADR 0050)
    count = generate(**paths)
    print(f"{count} answers -> {paths.get('out_file', GENERATED_ANSWERS_FILE)}")
    control_out = paths.get("control_file", GENERATED_ANSWERS_CONTROL_FILE)
    print(f"control K0 (one answer per question, no retrieval) -> {control_out}")
