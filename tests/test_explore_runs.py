"""Exploratory robustness runs (ADR 0053): run definitions, budget accounting below
config.ROBUST_DIR only, preflight with the model-change drop rules and set preparation. No test
calls the API: the preflight's model lookups go to a fake client."""

import json
from pathlib import Path

import pytest

import config
import explore_runs
from config import (
    C3TOK_MAX_K,
    EXPLORE_KS,
    JUDGE2_MODEL,
    LLM_MODEL,
    LLM_RATER_MODEL,
    PILOT_RUNS_FILE_NAME,
    ROBUST_BUDGET_USD,
    ROBUST_DROP_ORDER,
    ROBUST_RUNS,
    STRATEGY_IDS,
    STRESS_COST_MARGIN,
    STRESS_WEAK_MODEL,
)

KEYS = tuple(STRATEGY_IDS)
EXPERIMENT = ",".join(KEYS)


def _jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


# ---------------------------------------------------------------- Task 1: definitions, budget


def test_run_definitions_from_config():
    assert sorted(ROBUST_RUNS) == sorted(
        ["repeat-rate", "repeat-gen", "c3tok-luna", "c3tok-mini", "judge2-main"]
    )
    assert ROBUST_DROP_ORDER == (
        "judge2-main", "c3tok-mini", "c3tok-luna", "repeat-gen", "repeat-rate",
    )  # fmt: skip
    assert set(ROBUST_DROP_ORDER) == set(ROBUST_RUNS)
    r = ROBUST_RUNS
    assert {n: v["kind"] for n, v in r.items()} == {
        "repeat-rate": "rate",
        "repeat-gen": "generate",
        "c3tok-luna": "generate",
        "c3tok-mini": "generate",
        "judge2-main": "rate",
    }
    assert r["repeat-gen"]["generator"] == LLM_MODEL
    assert r["c3tok-luna"]["generator"] == LLM_MODEL
    assert r["c3tok-mini"]["generator"] == STRESS_WEAK_MODEL
    assert r["repeat-rate"]["generator"] is None and r["judge2-main"]["generator"] is None
    assert r["judge2-main"]["judge"] == JUDGE2_MODEL
    assert all(v["judge"] == LLM_RATER_MODEL for n, v in r.items() if n != "judge2-main")
    assert [n for n, v in r.items() if v["with_control"]] == ["judge2-main"]  # only C rates K0
    assert r["repeat-gen"]["context"] == "main-top5"
    assert r["c3tok-luna"]["context"] == r["c3tok-mini"]["context"] == "c3tok"
    assert r["repeat-rate"]["context"] is None and r["judge2-main"]["context"] is None
    for name in ("repeat-rate", "repeat-gen", "judge2-main"):
        assert tuple(r[name]["strategies"]) == KEYS
    assert tuple(r["c3tok-luna"]["strategies"]) == (config.C3TOK_STRATEGY,)
    assert tuple(r["c3tok-mini"]["strategies"]) == (config.C3TOK_STRATEGY,)


def test_robust_constants():
    assert config.ROBUST_DIR == config.EXPLORE_DIR / "robust"
    assert ROBUST_BUDGET_USD == 9.0
    assert C3TOK_MAX_K == max(EXPLORE_KS)
    assert JUDGE2_MODEL == "gpt-4.1-2025-04-14" and JUDGE2_MODEL != LLM_RATER_MODEL
    assert (config.JUDGE2_PRICE_INPUT_PER_MTOK, config.JUDGE2_PRICE_OUTPUT_PER_MTOK) == (2.0, 8.0)
    assert config.EMBED_SMALL_MODEL == "text-embedding-3-small"
    assert config.EMBED_SMALL_DIMENSIONS == 1536
    assert config.EMBED_SMALL_PRICE_PER_MTOK == 0.02
    assert config.EMBED_SMALL_MODEL != config.EMBEDDING_MODEL
    assert config.ROBUST_EMBED_RUN not in ROBUST_RUNS


def test_large_file_hook_excludes_embed_small():
    import re

    text = (Path(__file__).resolve().parent.parent / ".pre-commit-config.yaml").read_text()
    hook = text[text.index("check-added-large-files") :]
    pattern = re.search(r"exclude: (\S+)", hook).group(1)
    prefix = f"data/explore/robust/{config.ROBUST_EMBED_RUN}/"
    assert re.search(pattern, prefix + "embeddings_c1.npz")
    assert re.search(pattern, prefix + "query_embeddings.npz")
    # still excluded as before: main vectors and journals of the sets
    assert re.search(pattern, "data/processed/embeddings_c1.npz")
    assert re.search(pattern, "data/explore/robust/repeat-gen/generation_journal.jsonl")
    assert not re.search(pattern, "data/explore/robust/repeat-gen/generated_answers.csv")


def _record(runs: Path, cost: float, step: str = "generate") -> None:
    with runs.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"step": step, "strategy": EXPERIMENT, "cost_usd": cost}) + "\n")


def test_spent_counts_only_runs_below_robust(tmp_path):
    explore = tmp_path / "explore"
    robust = explore / "robust"
    # a stress-test set beside robust/ with its record and an uncovered journal: never counted
    stress = explore / "mini-k5"
    stress.mkdir(parents=True)
    _record(stress / PILOT_RUNS_FILE_NAME, 17.28)
    _jsonl(
        stress / "generation_journal.jsonl",
        [
            {"kind": "start", "step": "generate", "price_per_mtok": [1.0, 1.0]},
            {"kind": "item", "prompt_tokens": 1_000_000, "completion_tokens": 0},
        ],
    )
    assert explore_runs.spent_usd(robust) == 0.0  # no robust folder yet
    (robust / "repeat-rate").mkdir(parents=True)
    _record(robust / "repeat-rate" / PILOT_RUNS_FILE_NAME, 0.9, "llm_rater")
    (robust / config.ROBUST_EMBED_RUN).mkdir(parents=True)
    _record(robust / config.ROBUST_EMBED_RUN / PILOT_RUNS_FILE_NAME, 0.03, "embed")
    assert explore_runs.spent_usd(robust) == pytest.approx(0.93)


def test_spent_charges_uncovered_journals_at_their_judge(tmp_path):
    robust = tmp_path / "robust"
    set_dir = robust / "judge2-main"
    journal = set_dir / "llm_rater" / "llm_rater_journal.jsonl"
    entries = [
        {"kind": "start", "step": "llm_rater", "model": JUDGE2_MODEL},
        {"kind": "session"},
        {"kind": "item", "code": "Q1-A", "prompt_tokens": 1_000_000, "completion_tokens": 100_000},
    ]
    _jsonl(journal, entries)
    # judge 2 at 2.0 / 8.0 USD per 1M tokens, not the main judge's prices
    assert explore_runs.spent_usd(robust) == pytest.approx(2.0 + 0.8)
    # covered by a record: its cost_usd counts, the journal no longer does
    from run_log import sha256_of

    record = {"step": "llm_rater", "strategy": EXPERIMENT, "cost_usd": 2.8,
              "outputs_sha256": {journal.name: sha256_of(journal)}}  # fmt: skip
    _jsonl(set_dir / PILOT_RUNS_FILE_NAME, [record])
    assert explore_runs.spent_usd(robust) == pytest.approx(2.8)
    # a main-judge journal at the main judge's prices
    other = robust / "repeat-rate" / "llm_rater" / "llm_rater_journal.jsonl"
    _jsonl(other, [{**entries[0], "model": LLM_RATER_MODEL}, *entries[1:]])
    main_judge = (
        1_000_000 * config.RAGAS_JUDGE_PRICE_INPUT_PER_MTOK
        + 100_000 * config.RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK
    ) / 1_000_000
    assert explore_runs.spent_usd(robust) == pytest.approx(2.8 + main_judge)


def test_require_budget_refuses_and_names_both_numbers(tmp_path):
    robust = tmp_path / "robust"
    (robust / "repeat-rate").mkdir(parents=True)
    _record(robust / "repeat-rate" / PILOT_RUNS_FILE_NAME, 8.0)
    fits = (ROBUST_BUDGET_USD - 8.0) / STRESS_COST_MARGIN
    got = explore_runs.require_budget(fits * 0.99, robust, "repeat-gen")
    assert got["spent_usd"] == pytest.approx(8.0)
    assert got["budget_usd"] == ROBUST_BUDGET_USD
    with pytest.raises(RuntimeError) as err:
        explore_runs.require_budget(fits * 1.01, robust, "repeat-gen")
    message = str(err.value)
    assert "8.00" in message  # spent
    assert f"{fits * 1.01 * STRESS_COST_MARGIN:.2f}" in message  # estimate with margin
    assert f"{ROBUST_BUDGET_USD:.2f}" in message and "repeat-gen" in message
