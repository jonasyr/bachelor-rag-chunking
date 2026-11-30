# Exploratory Robustness Runs: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Five small paid runs and one retrieval-only run, behind a preflight and a 9.0 USD budget gate: repeat the
rating (A2) and the generation (A1) of the main run to measure noise, give C3 as much context as C1 (B, two
generators), rate the main run with a second judge (C), and redo retrieval with `text-embedding-3-small` (E); then
analyse them (exploratory, new ADR 0053).

**Architecture:** A new module `src/explore_runs.py` holds run definitions, preflight, set preparation, the paid
steps and their accounting below `config.ROBUST_DIR` (`data/explore/robust/`); it reuses the stress-test building
blocks (prompt construction of `generate`, `llm_rater`, `llm_client`, journals of ADR 0050, `run_log`) through new
parameterised paths, never by widening `explore_sets.CONDITIONS`. `src/explore_runs_report.py` analyses and writes
tables; `src/explore.py` gets the CLI modes.

**Tech Stack:** Python 3.13, OpenAI SDK (via `llm_client`, `embedding_client`), numpy, scipy, pytest; uv.

**Spec:** `docs/superpowers/specs/2026-11-30-explore-robustness-runs-design.md` (German; the section "Entscheidungen
nach der Prüfung des Entwurfs" is binding).

**Base:** rebase onto `main` after packages 1 and 2 are merged (it reuses `explore_classes` for the per-group view of B
and C, and the Holm helper of package 2).

## Global Constraints

- Tests never call the API (fake clients, as in `tests/test_explore_generate.py` and `tests/test_explore_rate.py`).
- Every paid mode calls `run_log.require_clean_tree()` first, checks the budget from the stored preflight before the
  first call and again from its own journal while running, journals every call and resumes without duplicate calls
  (ADR 0050), never overwrites a finished set, and appends a run record with model, creation time, tokens, USD,
  input/output hashes and `label: "explorativ"`.
- Budget: only runs below `ROBUST_DIR` count; `ROBUST_BUDGET_USD = 9.0`, margin `STRESS_COST_MARGIN` (1.25).
- Main-run files are only read; nothing under `data/evaluation/` or `data/processed/` changes.
- All parameters in `src/config.py`; the AST guard covers the new modules.
- Conventional Commits, no AI attribution; German docs.

## Review Focus

1. Preflight finds `gpt-6-luna` or `gpt-6-sol` changed: the drop rules of the spec apply, C and E stay (Task 2).
2. A repeat generation must send byte-identical requests to the main run's (same `messages_sha256` per item) (Task 4).
3. Budget: a step whose estimate plus spent exceeds 9.0 USD refuses before any call; the stress test's spending is
   not counted (Task 1/2).
4. Second judge without `reasoning_effort`, price 2/8, fingerprints logged, not fatal (Task 5).
5. Query and chunk vectors from different embedding models are refused explicitly (Task 6).

---

### Task 1: Run definitions, config, accounting

**Files:** Modify `src/config.py`, `.pre-commit-config.yaml` (exclude `data/explore/robust/embed-small/`); Create
`src/explore_runs.py`; Test `tests/test_explore_runs.py`

**Interfaces:**
- Config: `ROBUST_DIR`, `ROBUST_BUDGET_USD = 9.0`, `ROBUST_RUNS` (dict name → {"kind": "rate"|"generate", "strategies",
  "generator", "judge", "with_control", "context": "main-top5"|"c3tok"|None}) for `repeat-rate`, `repeat-gen`,
  `c3tok-luna`, `c3tok-mini`, `judge2-main`; `ROBUST_DROP_ORDER = ("judge2-main", "c3tok-mini", "c3tok-luna",
  "repeat-gen", "repeat-rate")`; `JUDGE2_MODEL = "gpt-4.1-2025-04-14"`, `JUDGE2_PRICE_INPUT_PER_MTOK = 2.0`,
  `JUDGE2_PRICE_OUTPUT_PER_MTOK = 8.0` (comment: check on the day of the run); `EMBED_SMALL_MODEL =
  "text-embedding-3-small"`, `EMBED_SMALL_DIMENSIONS = 1536`, `EMBED_SMALL_PRICE_PER_MTOK = 0.02`;
  `C3TOK_MAX_K = max(EXPLORE_KS)`.
- `spent_usd(robust_dir: Path = ROBUST_DIR) -> float` over the runs below `robust_dir` only;
  `require_budget(estimate_usd, robust_dir)` refusing with spent + estimate·margin > budget.

- [ ] Steps: failing tests (accounting ignores a fake stress set beside `robust/`; refusal message names both numbers)
  → implement → pass → commit `feat(explore): robustness run definitions and budget`.

### Task 2: Preflight

**Interfaces:** `runs_preflight(client, root, robust_dir, drop: int = 0) -> dict` writing `robust_dir/preflight.json`:
creation times of `LLM_MODEL`, `LLM_RATER_MODEL`, `STRESS_WEAK_MODEL`, `JUDGE2_MODEL` (lookups only, free) against the
main run's records; `luna_changed`, `judge_changed`; runs dropped by the spec's model-change rules and by `drop`
(`ROBUST_DROP_ORDER`); per-run estimates (generation scaled by the real context tokens of the set, rater scaled by
excerpt length, judge prices per model, E by token count); total raw and with margin; verdict against the budget.

- [ ] Failing tests with a fake client: unchanged models → all runs; luna changed → no `repeat-gen`, no `c3tok-luna`;
  judge changed → only `judge2-main` and E; over budget → verdict false and every paid step refuses; estimate within
  ±20 % of the recorded costs of the main run for `repeat-rate` (use `data`-shaped fixtures). → commit
  `feat(explore): preflight of the robustness runs`.

### Task 3: Preparing the sets

**Interfaces:** `prepare_run(name, root, robust_dir) -> Path`:
- `repeat-rate`, `judge2-main`: copy the main answers C1–C3 (and K0 answers for `judge2-main`), questions, ground
  truth, frozen key points and the freeze record; scaffold as `explore_sets.prepare` does for `main-k5`.
- `repeat-gen`: the main top-5 contexts (`retrieved_results.csv`) for C1–C3.
- `c3tok-*`: `c3tok_k(ranked, qids) -> dict[str, int]` = per question the k (1…`C3TOK_MAX_K`) whose C3 token sum is
  closest to the C1 top-5 token sum (ties: smaller k); writes `c3tok_context.csv` (question_id, k, c3_tokens,
  c1_tokens) and C3-only context rows from the full ranking (`explore.rank_all`).

- [ ] Failing tests: `c3tok_k` tie and cap cases, a question whose C1 sum is below the first C3 chunk (k = 1); prepared
  files hashed equal to the sources; nothing written outside the set. → commit `feat(explore): robustness sets`.

### Task 4: Generation (A1, B)

**Interfaces:** `generate_run(name, client, robust_dir, root) -> int`: builds each request with the same prompt
function as `generate.py` (system prompt, template, chunk formatting), model and settings of the run's generator
(`LLM_MODEL` with `LLM_SEED`, or the weak model with `STRESS_SEED` and no `reasoning_effort`), only the run's
strategies; journal and resume; model and creation-time check; budget gate before and during; run record.

- [ ] Failing tests with a fake client: `repeat-gen` requests have the same `messages_sha256` as the main run's
  journal for every item; `c3tok` sends k_q chunks; resume after an abort makes no duplicate call; budget refusal.
  → commit `feat(explore): generation of the robustness runs`.

### Task 5: Rating (A1, A2, B, C)

**Interfaces:** `rate_run(name, client, robust_dir, root) -> dict`: `llm_rater`'s request building and parsing with a
`judge` parameter (`LLM_RATER_MODEL` with its reasoning effort and strict fingerprint, or `JUDGE2_MODEL` without
`reasoning_effort`, fingerprints logged); price per judge; K0 rating for `judge2-main` with the K0 rules; writes the
set's `scores.csv` (and `scores_control.csv`) in the LLM-only format; journal, resume, budget, run record. Existing
`llm_rater.run` keeps its behaviour (default arguments).

- [ ] Failing tests: judge 2 request has no `reasoning_effort`, model `JUDGE2_MODEL`, temperature 0, seed
  `LLM_RATER_SEED`; cost uses 2/8; a changing fingerprint is logged, not fatal; judge 1 path unchanged (existing rater
  tests pass). → commit `feat(explore): rating with the main and a second judge`.

### Task 6: Embedding check (E)

**Interfaces:** parameterised `embed.embed_texts`/`save_vectors`/`load_vectors`/`check_vintage` (model and dimensions as
arguments, defaults unchanged); `embed_run(client, root, robust_dir) -> dict` embeds C1–C3 and K1 chunks and the 48
questions into `robust_dir/embed-small/` with a record (model, dimensions, tokens, USD, hashes);
`explore_retrieval.rankings(..., model_check=True)` refuses query and chunk vectors of different models.

- [ ] Failing tests: model mismatch refused; defaults reproduce the large-model files' loading; budget gate; resume.
  → commit `feat(explore): retrieval check with a smaller embedding model`.

### Task 7: Analysis and tables

**Interfaces:** `build_runs(inputs) -> dict` and `write_runs_tables(block, out_dir)` in `src/explore_runs_report.py`:
- Noise (A): per pair, change of the paired strategy difference between runs (A2 vs main, A1 vs main, A1 vs A2) with
  90 % CI over questions (headline), per strategy mean differences, per answer test-retest (share equal, mean absolute
  difference, Gwet's AC2 via `stats.gwet_ac`); table `explore_noise.tex`.
- B: C3 token-matched vs C1/C2 at k = 5 per generator: totals, criteria, pair differences with CI, token check, per
  group via `explore_classes.group_differences`; table `explore_c3tok.tex`.
- C: judge 2 vs judge 1 and vs human (72 answers): AC1/AC2 per check and criterion as `agreement_llm.tex`, positive
  agreement, per-strategy means and differences per judge, judge × strategy vs human, H3 per group under judge 2, RAG
  vs K0 under judge 2; tables `explore_judge2.tex`, `explore_judge2_strategy.tex`.
- E: recall/hit/MRR over `EXPLORE_KS` and budgets with `text-embedding-3-small`, Friedman per k with Holm, next to the
  large model; table `explore_embedding.tex`.
- Mode `runs-analyse` writes them and the key `robust_runs` of `explore.json`; a missing run is a dash and a note.

- [ ] Failing tests on fixture sets for each block and the title rules. → commit `feat(explore): analysis of the
  robustness runs`.

### Task 8: CLI modes

**Interfaces:** modes `runs-preflight [--drop N]`, `runs-prepare [--run NAME]`, `runs-generate --run NAME`,
`runs-rate --run NAME`, `runs-embed`, `runs-analyse` in `src/explore.py`; paid modes call `require_clean_tree()`.

- [ ] Failing CLI tests (fake clients, out dirs). → commit `feat(explore): CLI of the robustness runs`.

### Task 9: ADR, docs, the runs (inline, with Jonas)

- [ ] ADR 0053 "Explorative Robustheitsläufe" (context, decision, consequences, the spec's decisions), how-to section,
  data formats, configuration, tooling, experiment-record section (empty rows), Serena memory line. Commit
  `docs: exploratory robustness runs (ADR 0053)`; PR, Codex, Jonas' approval, merge; `run/hauptlauf` merges main.
- [ ] On `run/hauptlauf`: `runs-preflight`; show Jonas the estimate and model states; **wait for his yes**.
- [ ] Runs in the spec's order (E, repeat-rate, repeat-gen, c3tok-luna, c3tok-mini, judge2-main), each as a systemd
  transient service like the stress test, committing each set after its step.
- [ ] `runs-analyse`; fill the experiment record (costs, commits); check copy with `paperlab check`; push; report.
