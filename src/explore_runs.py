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
"""

from __future__ import annotations

import json
from pathlib import Path

import explore_sets
from config import (
    JUDGE2_MODEL,
    JUDGE2_PRICE_INPUT_PER_MTOK,
    JUDGE2_PRICE_OUTPUT_PER_MTOK,
    LLM_RATER_MODEL,
    PILOT_RUNS_FILE_NAME,
    RAGAS_JUDGE_PRICE_INPUT_PER_MTOK,
    RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK,
    ROBUST_BUDGET_USD,
    ROBUST_DIR,
    STRESS_COST_MARGIN,
)
from run_log import sha256_of

LABEL = "explorativ"
# USD per 1M input and output tokens of each judge (LLM_RATER_MODEL is priced as the RAGAS judge)
JUDGE_PRICES = {
    LLM_RATER_MODEL: (RAGAS_JUDGE_PRICE_INPUT_PER_MTOK, RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK),
    JUDGE2_MODEL: (JUDGE2_PRICE_INPUT_PER_MTOK, JUDGE2_PRICE_OUTPUT_PER_MTOK),
}
RATER_STEPS = ("llm_rater", "llm_rater_control")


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


def spent_usd(robust_dir: Path = ROBUST_DIR) -> float:
    """USD the robustness runs spent so far: the `cost_usd` of every record in a run log below
    `robust_dir` (any depth: also sets moved aside there), plus every journal below it that no
    record covers as it is now (`outputs_sha256`: a run that stopped; its answers are paid). The
    stress test's sets beside `robust_dir` never count."""
    if not robust_dir.is_dir():
        return 0.0
    total = 0.0
    covered: set[tuple[str, str]] = set()
    for runs in sorted(robust_dir.rglob(PILOT_RUNS_FILE_NAME)):
        for line in runs.read_text(encoding="utf-8").splitlines():
            record = json.loads(line) if line.strip() else {}
            cost = record.get("cost_usd")
            if isinstance(cost, int | float):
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
