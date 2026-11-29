# Explorative Auswertung und Stresstest Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a zero-cost exploratory re-analysis of the main run (PR A) and an exploratory stress test with smaller k and a weaker generator, scored by the LLM rater and RAGAS (PR B), without touching the confirmatory main run.

**Architecture:** New modules `src/explore_*.py` plus a CLI `src/explore.py` with modes. The stress test models every condition as a set directory `data/explore/<condition>/` (same layout as a pilot set) so the existing steps (`evaluate_answers.scaffold`, `llm_rater.run`, `ragas_eval.run`, `control_k0.scaffold_control`) run on it unchanged or with additive keyword parameters whose defaults keep main-run behaviour bit-identical. Outputs go to `output/explore/`.

**Tech Stack:** Python 3.13, uv, numpy, scipy (via `src/stats.py`), matplotlib (via `src/report_figures.py` style), pytest, ruff; OpenAI SDK through `src/llm_client.py`; RAGAS 0.4.3 through `src/ragas_client.py`.

**Spec:** `docs/superpowers/specs/2026-11-29-explorative-stress-test-design.md`

## Global Constraints

- Only chunking differs between C1–C3 within a condition; generator, k, prompt and questions are the same for all three (AGENTS.md, Experiment validity).
- No change to `config.TOP_K`, `config.LLM_MODEL`, prompts, questions, ground truth, key points, main-run data or `output/` (main). `analyse.py` output must stay byte-identical: `uv run python src/analyse.py` on the main data reproduces the committed `output/` (check with `git status --porcelain output/` empty).
- Every new parameter lives in `src/config.py` and gets a row in `docs/reference/configuration.md`; values: `EXPLORE_KS = (1, 2, 3, 5, 8, 10, 15, 20)`, `EXPLORE_TOKEN_BUDGETS = (500, 1000, 2000, 4000)`, `EXPLORE_TOST_MARGINS = (0.2, 0.25)`, `EXPLORE_TOST_LEVEL = 0.90`, `EXPLORE_POWER = 0.80`, `STRESS_TOP_KS = (1, 3)`, `STRESS_WEAK_MODEL = "gpt-4o-mini-2024-07-18"`, `STRESS_WEAK_MODEL_FALLBACK = "gpt-4.1-mini-2025-04-14"`, weak-model prices (input 0.15, output 0.60 USD per 1M tokens, OpenAI pricing page, accessed 29.11.2026 — re-check at implementation and write the access date), `STRESS_SEED = 20261129`, `EXPLORE_DIR = DATA / "explore"`, `EXPLORE_OUTPUT_DIR = OUTPUT / "explore"`.
- Every API step runs once with a journal, never overwrites, checks reported model and model creation time (ADR 0033, 0050). Only exception: for the weak model, differing `system_fingerprint` values are recorded per answer instead of stopping the run (ADR 0052).
- The weak model gets no `reasoning_effort`; temperature 0, seed `STRESS_SEED`, `max_tokens = LLM_MAX_TOKENS`.
- Tests never call the API or the network beyond tiktoken (AGENTS.md, Tests).
- Every exploratory table, figure caption and JSON block carries "explorativ"; stress-test p-values are reported uncorrected and labelled so.
- Conventional Commits, no AI attribution; branch + PR + `@codex review`; merge only after Jonas approves.
- Data formats follow `docs/reference/data-formats.md`; new formats get their own section there.

## Review Focus

1. A question with no relevant chunk in the top-k (Recall undefined vs 0): curves must use exactly the rule of `evaluate_retrieval.question_scores` (k=5 values reproduce `output/analysis.json` `retrieval.main` to 6 decimals) — Task 2.
2. Token budget smaller than the first chunk: the budget takes chunks in rank order while the cumulative token count stays ≤ budget; a first chunk larger than the budget yields no chunks and recall 0, not a crash — Task 2.
3. Paired data with missing values (a question missing in one strategy, or a RAGAS NaN): statistics run only on questions with values in all compared strategies and report n — Tasks 3 and 9.
4. Restart after a stop mid-run (network, credits exhausted): each API step continues from its journal without new calls for done items (ADR 0050) — Tasks 6–8 (test with a fake that fails on call N).
5. The weak model's per-answer `system_fingerprint` changes: recorded, run continues; the main model's fingerprint change still stops — Task 6.

---

## PR A — Re-analysis without API costs

### Task 1: Config, ADR 0052, data-format and docs skeleton

**Files:**
- Modify: `src/config.py` (new block "Exploratory analysis and stress test (D52)" after the RAGAS block)
- Create: `docs/adr/0052-explorative-auswertung-und-stresstest.md`
- Modify: `docs/adr/README.md`, `docs/reference/configuration.md`, `docs/reference/evaluation.md` (new section "Explorative Auswertung"), `docs/reference/data-formats.md` (section "Explorative Auswertung (`output/explore/`)"), `docs/reference/tooling.md` (row `explore.py`)
- Test: `tests/test_config.py` (or the existing config test file)

**Interfaces:**
- Produces: the constants listed in Global Constraints.

- [ ] **Step 1: Write the failing test** `test_explore_constants`: asserts `config.EXPLORE_KS[3] == config.TOP_K == 5`, `set(config.STRESS_TOP_KS).isdisjoint({config.TOP_K})`, `config.STRESS_WEAK_MODEL != config.LLM_MODEL`, `config.EXPLORE_OUTPUT_DIR.name == "explore"`.
- [ ] **Step 2: Run** `uv run pytest tests/test_config.py -k explore -v` — Expected: FAIL (AttributeError).
- [ ] **Step 3: Add the constants** with one-line comments citing D52.
- [ ] **Step 4: Write ADR 0052** (German, format of ADR 0051): context (null result, pre-registered tests unchanged), decision (exploratory re-analysis; stress test grid from the spec; LLM-only scoring justified by AC1 > 0,95; RAGAS scope; weak model and pre-named fallback; fingerprint exception; model-change rule; TOST margins chosen post hoc, Lakens et al. 2018), consequences, literature (Qu et al. 2024 arXiv:2410.13070; Bhat et al. 2025 arXiv:2505.21700; Lakens, Scheel & Isager 2018 doi:10.1177/2515245918770963; Nosek et al. 2018 doi:10.1073/pnas.1708274114). Docs rows for config and tooling; evaluation section names every exploratory analysis and states they are exploratory.
- [ ] **Step 5: Run** `uv run pytest tests/test_config.py -v && uvx pre-commit run --all-files` — Expected: PASS.
- [ ] **Step 6: Commit** `feat(config): exploratory analysis and stress test settings (ADR 0052)`.

### Task 2: Retrieval curves over k and token budgets

**Files:**
- Create: `src/explore_retrieval.py`
- Test: `tests/test_explore_retrieval.py`

**Interfaces:**
- Consumes: `vector_index.exact_top_k`, `evaluate_retrieval.question_scores`, `retrieve.relevant_sections`, `retrieve.read_rows`, `embed.load_jsonl`, `config.RELEVANCE_MIN_OVERLAP`, chunk/embedding/query files from `config`.
- Produces: `rankings(strategies: dict[str, Path], vector_files: dict[str, Path], query_file: Path, qids: list[str], depth: int) -> dict[tuple[str, str], list[dict]]` (ranked chunk dicts per question and strategy); `curves(rankings, wanted: dict[str, list[dict]], ks: tuple[int, ...]) -> dict[str, dict[int, dict[str, list[float]]]]` (strategy → k → metric `recall|hit|reciprocal_rank|ndcg` → per-question values in sorted qid order); `budget_recall(rankings, wanted, budgets: tuple[int, ...]) -> dict[str, dict[int, list[float]]]`; `retrieval_block(...) -> dict` (means per strategy/k/metric, Friedman per k for recall via `stats.friedman` over C1–C3 with `kendalls_w` and `p`).

- [ ] **Step 1: Write failing tests** on a tiny fixture (3 questions, 2 strategies, hand-made vectors and sections, conftest style):
  - `test_curve_at_k_equals_question_scores` — for every k, `curves(...)[s][k]["recall"][i] == question_scores(ranked[:k], wanted, k, RELEVANCE_MIN_OVERLAP)["recall"]`.
  - `test_budget_skips_chunks_beyond_budget` — first chunk 600 tokens, budget 500 → recall 0.0; budget 1000 with chunks 400+500 → both counted.
  - `test_ndcg_perfect_ranking_is_one` and `test_ndcg_no_relevant_is_zero`.
  - `test_reproduces_main_run_at_k5` — marked like the existing corpus integration tests (skip when `data/processed` vectors or `output/analysis.json` are missing): mean recall and MRR at k=5 equal `analysis.json` `retrieval.main` to 6 decimals for C1–C3 and K1.
- [ ] **Step 2: Run** `uv run pytest tests/test_explore_retrieval.py -v` — Expected: FAIL (module missing).
- [ ] **Step 3: Implement** the four functions. nDCG with binary gains and log2 discount, ideal over the number of relevant chunks in the ranking depth; budget counts `chunk["n_tokens"]` (or the field the chunk files carry; check `docs/reference/data-formats.md`) in rank order, stopping at the first chunk that would exceed the budget. The scratchpad prototype `scratchpad/explore/retrieval_curves.py` (see session) is a reference, not a source to copy blindly.
- [ ] **Step 4: Run** the tests — Expected: PASS (integration test PASS on the main-run checkout, SKIP in a bare worktree).
- [ ] **Step 5: Commit** `feat(explore): retrieval curves over k and token budgets`.

### Task 3: Equivalence, sensitivity and per-question statistics

**Files:**
- Create: `src/explore_stats.py`
- Test: `tests/test_explore_stats.py`

**Interfaces:**
- Consumes: `stats.mean_diff_ci(a, b, reps, level, seed)`, `stats.friedman`, `config.BOOTSTRAP_REPS`/seed constants already used by `analysis_data`/`report_tables` (reuse the same names).
- Produces: `tost(a: list[float], b: list[float], margins: tuple[float, ...], level: float) -> dict` → `{"mean_diff", "low", "high", "n", "equivalent": {margin: bool}}` (equivalent iff the `level` CI lies inside ±margin); `min_detectable_diff(diffs: list[float], power: float, alpha: float, tests: int = 1) -> float` (paired t normal approximation: `(z_{1-α/(2·tests)} + z_power) · sd(diffs) / sqrt(n)`); `win_loss(a, b) -> dict` (`wins`, `losses`, `ties`); `spread(scores: dict[str, dict[str, float]], recall: dict[str, dict[str, float]], n: int) -> list[dict]` (top-n questions by max−min total_score across strategies, ties broken by question_id).

- [ ] **Step 1: Write failing tests:**
  - `test_tost_equivalent_when_ci_inside_margin` — identical lists → `equivalent == {0.2: True, 0.25: True}`, `mean_diff == 0`.
  - `test_tost_not_equivalent_for_shift` — b = a + 0.5 → `equivalent[0.25] is False`.
  - `test_min_detectable_diff_formula` — diffs with sd 0.383, n 48, power 0.8, alpha 0.05 → ≈ 0.155 (abs tol 0.003); with `tests=3` ≈ 0.179.
  - `test_win_loss_counts` — `[2,1,1]` vs `[1,1,2]` → `{"wins":1,"losses":1,"ties":1}`.
  - `test_spread_orders_by_range_then_id`.
  - `test_pairs_drop_missing` — a question missing in one strategy is excluded and `n` reports it.
- [ ] **Step 2: Run** `uv run pytest tests/test_explore_stats.py -v` — Expected: FAIL.
- [ ] **Step 3: Implement**; z quantiles via `scipy.stats.norm.ppf`.
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(explore): equivalence, sensitivity and per-question statistics`.

### Task 4: Exploratory tables and figures, CLI `--mode reanalyse`

**Files:**
- Create: `src/explore_report.py`, `src/explore.py`
- Test: `tests/test_explore_report.py`, `tests/test_explore_cli.py`

**Interfaces:**
- Consumes: Tasks 2–3; `analysis_data.load_main()` (scores: hybrid `data/evaluation/scores.csv`; LLM-only `data/evaluation/llm_rater/scores.csv` loaded through the same reader `evaluate_answers.read_scores`); `report_tables.latex_table`, `fmt_de`, `fmt_p`; `report_figures.font_path` and the existing figure style (sizes, colours, fonts — read `report_figures.py` first).
- Produces: `reanalyse(out_dir: Path = EXPLORE_OUTPUT_DIR) -> dict` writing `out_dir/explore.json` (key `reanalysis`), tables `tables/explore_retrieval_k.tex`, `explore_budget.tex`, `explore_equivalence.tex` (hybrid and LLM-only rows), `explore_winloss.tex`, `explore_cases.tex`, and figures `figures/explore_recall_k.pdf`, `explore_budget.pdf`, `explore_equivalence.pdf`, `explore_winloss.pdf`; `main(argv)` with `--mode reanalyse|preflight|prepare|generate|rate|ragas|analyse` (PR A implements only `reanalyse`; the others raise `NotImplementedError` with a pointer to PR B until then).

- [ ] **Step 1: Load the dataviz skill** (`Skill dataviz`) before writing any figure code; follow its form heuristic and colour validator, keep the strategy colours already used in `report_figures.py`.
- [ ] **Step 2: Write failing tests** on a fixture `AnalysisData`/explore dict: `test_tables_written_and_labelled_explorativ` (every `.tex` contains "explorativ"), `test_figures_written` (four PDFs exist, non-empty), `test_json_has_reanalysis_block`, `test_cli_reanalyse_writes_only_into_explore_dir` (tmp `out_dir`; main `output/` untouched).
- [ ] **Step 3: Run** `uv run pytest tests/test_explore_report.py tests/test_explore_cli.py -v` — Expected: FAIL.
- [ ] **Step 4: Implement.** Figure content: recall@k lines per strategy (C1–C3, K1 dashed) over `EXPLORE_KS` with k=5 marked; budget recall lines over `EXPLORE_TOKEN_BUDGETS`; equivalence forest plot (three pairs, 90 % CI bars, shaded ±0.2 and dotted ±0.25, hybrid and LLM-only side by side); win/loss stacked bars per pair. Table texts in German like the existing ones.
- [ ] **Step 5: Run** the tests — Expected: PASS. Then on the main-run checkout `uv run python src/explore.py --mode reanalyse` and open each PDF with the Read tool to check it visually; `git status --porcelain output/` lists only `output/explore/`.
- [ ] **Step 6: Commit** `feat(explore): exploratory tables, figures and reanalyse mode`; docs (tooling, data-formats) in the same commit.
- [ ] **Step 7: PR A**: push, open PR "feat(explore): exploratory re-analysis of the main run (ADR 0052)" with `@codex review`; watch CI and Codex.

---

## PR B — Stress test

### Task 5: Preflight and condition sets

**Files:**
- Modify: `src/explore.py` (modes `preflight`, `prepare`)
- Create: `src/explore_sets.py`
- Test: `tests/test_explore_sets.py`

**Interfaces:**
- Consumes: `run_log.latest_run`, `run_log.append_step_run`, `llm_client.model_created`, `generate.created_iso`, main files from `config`.
- Produces: `CONDITIONS: dict[str, dict]` built from config: `luna-k1`, `luna-k3` (model `LLM_MODEL`, k 1/3), `mini-k1`, `mini-k3`, `mini-k5` (model `STRESS_WEAK_MODEL`, k 1/3/5; `mini-k5` also holds K0); `preflight(client=None) -> dict` (free lookups only: creation time of `LLM_MODEL`, `LLM_RATER_MODEL`/`RAGAS_JUDGE_MODEL`, `STRESS_WEAK_MODEL`; compares with the main-run `generate` and `llm_rater`/`ragas` records; returns `{"luna_changed": bool, "judge_changed": bool, "weak_model": str, "estimate_usd": float}` and adds condition `luna-k5` when `luna_changed`, re-rating of the k=5 cell when `judge_changed`; falls back to `STRESS_WEAK_MODEL_FALLBACK` only when the primary is not listed; prints and returns, never spends); `prepare(condition: str) -> Path` (creates `data/explore/<condition>/` with copies of `questions.csv`, `ground_truth.csv`, frozen `key_points.csv` and their freeze/key-point run records, and `retrieved_results.csv` = for every question and strategy the first k rows of the main `retrieved_results.csv` by rank; appends a run record `explore_prefix` with inputs = main `retrieved_results.csv` and output = the prefix file; refuses an existing directory).

- [ ] **Step 1: Write failing tests:** `test_prefix_keeps_first_k_by_rank` (k=1 keeps rank-1 rows only, same for every strategy), `test_prepare_refuses_existing_dir`, `test_prepare_copies_are_byte_identical` (questions, ground truth, key points hashes equal the main files), `test_preflight_flags_changed_luna` (fake `model_created` returning another time → `luna_changed` True and `luna-k5` added), `test_preflight_uses_fallback_only_when_primary_missing`, `test_preflight_makes_no_paid_call` (fake client records calls; only `models.retrieve`).
- [ ] **Step 2: Run** `uv run pytest tests/test_explore_sets.py -v` — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(explore): preflight and stress-test condition sets`.

### Task 6: Generation with a chosen model

**Files:**
- Modify: `src/generate.py` (additive keyword parameters only), `src/llm_client.py` (omit `reasoning_effort` when `None`)
- Modify: `src/explore.py` (mode `generate --condition NAME`)
- Test: `tests/test_generate.py` (new cases), `tests/test_explore_generate.py`

**Interfaces:**
- Consumes: Task 5 sets; `prompt.messages`, `prompt.context`, `prompt.closed_book_messages`.
- Produces: `generate.generate(..., model: str = LLM_MODEL, reasoning_effort: str | None = LLM_REASONING_EFFORT, seed: int = LLM_SEED, price: tuple[float, float] | None = None, retrieval_step: str = "retrieve", with_control: bool = True, strict_fingerprint: bool = True)` — defaults reproduce today's behaviour exactly; `generate.checked(..., strict_fingerprint: bool = True)`; `llm_client.complete(..., reasoning_effort: str | None)` sends the field only when not `None`. Run records and journal headers carry `model`, `reasoning_effort` and `seed` actually used. `explore.generate_condition(name: str, client=None) -> int` calls `generate.generate` with the set paths (`generate.pilot_paths(set_dir)`), the condition's model/seed/price, `retrieval_step="explore_prefix"`, `with_control` only for `mini-k5`, `strict_fingerprint=False` only for the weak model.

- [ ] **Step 1: Write failing tests:**
  - `test_defaults_unchanged` — existing generate tests pass untouched; plus a new one asserting the journal start header for default arguments equals the one before the change (compare keys and values with a recorded fixture).
  - `test_weak_model_sends_no_reasoning_effort` — fake client captures kwargs; `reasoning_effort` absent.
  - `test_fingerprint_change_recorded_when_not_strict` — two answers with different fingerprints, `strict_fingerprint=False` → both written, run record lists both fingerprints.
  - `test_fingerprint_change_stops_when_strict` — same input, default → RuntimeError (unchanged).
  - `test_explore_generate_uses_prefix_and_condition_model` — `luna-k1` set: every answer's `sources` has exactly 1 chunk id; model in record = `LLM_MODEL`.
  - `test_restart_continues_from_journal` — fake fails on call 3; second run calls the API only for the remaining items.
- [ ] **Step 2: Run** `uv run pytest tests/test_generate.py tests/test_explore_generate.py -v` — Expected: new tests FAIL, old PASS.
- [ ] **Step 3: Implement** with additive parameters; no default changes.
- [ ] **Step 4: Run** the full suite `uv run pytest -q` — Expected: PASS.
- [ ] **Step 5: Commit** `feat(generate): optional model, seed and fingerprint policy for exploratory runs`.

### Task 7: LLM scoring of the conditions

**Files:**
- Modify: `src/explore.py` (mode `rate --condition NAME`)
- Test: `tests/test_explore_rate.py`

**Interfaces:**
- Consumes: `evaluate_answers.scaffold` with `evaluate_answers.pilot_paths(set_dir)`; `llm_rater.run(llm_rater.paths(set_dir))`; for K0 in `mini-k5`: `control_k0.scaffold_control(**control_k0.control_paths(set_dir))` then `llm_rater.run(..., control=True)`; LLM-only scores via the same function `hybrid.run_summarise` uses for `llm_rater/scores.csv` (read `hybrid.py`; reuse, do not copy the derivation).
- Produces: per set `scoring_items.jsonl`, `llm_rater/` (sheet, checks, journal, run record), `scores.csv` (LLM-only, format of `data/evaluation/llm_rater/scores.csv`), and for `mini-k5` `scores_control.csv`. `explore.rate_condition(name: str, client=None) -> dict`.
- Note: `scoring_store.require_frozen_key_points` must accept the copied, frozen key points of the set (Task 5 copies the freeze record); if it needs a `ScoringSet` for the set directory, construct it the way `llm_rater._own_set` does for pilot sets.

- [ ] **Step 1: Write failing tests** with a fake judge: `test_rate_condition_writes_llm_only_scores` (144 rows for a 48-question fixture scaled down to 3 questions → 9 rows; values derived with `scoring_rules.derive`), `test_rate_uses_frozen_key_points_of_set`, `test_rate_k0_only_in_mini_k5`, `test_rate_refuses_second_run` (FileExistsError, as `llm_rater`).
- [ ] **Step 2: Run** `uv run pytest tests/test_explore_rate.py -v` — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(explore): LLM scoring of the stress-test conditions`.

### Task 8: RAGAS for the conditions

**Files:**
- Modify: `src/ragas_eval.py` (additive `metrics: tuple[str, ...] = RAGAS_METRICS` on `run` and on the scorer builder in `src/ragas_client.py`), `src/explore.py` (mode `ragas --condition NAME`)
- Test: `tests/test_ragas_eval.py` (new cases), `tests/test_explore_ragas.py`

**Interfaces:**
- Consumes: `ragas_eval.set_paths(set_dir)`, `ragas_eval.run(..., main=False, metrics=...)`, `ragas_client.make_scorer(client, metrics=...)`.
- Produces: per set `ragas_scores.csv` with all four metric columns; metrics not measured in a condition are empty cells with `nan_reasons` entry `"<metric>: nicht gemessen (ADR 0052)"`, so the existing format holds. Metric choice from config: `STRESS_RAGAS_ANSWER_METRICS = ("faithfulness", "response_relevancy")` for every condition, plus `("context_precision", "context_recall")` only for `luna-k1` and `luna-k3`.
- `validated` treats the "nicht gemessen" reason as a valid reason; the main run's checks (unexpected NaN without reason stops) are unchanged.

- [ ] **Step 1: Write failing tests:** `test_default_metrics_unchanged` (existing tests untouched; scorer built without `metrics` asks all four), `test_subset_leaves_unmeasured_columns_empty_with_reason`, `test_explore_ragas_context_only_for_luna`, `test_restart_from_journal_without_calls`.
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest -q` — Expected: PASS.
- [ ] **Step 5: Commit** `feat(ragas): optional metric subset for exploratory runs`.

### Task 9: Stress-test analysis, figures and docs

**Files:**
- Modify: `src/explore_report.py`, `src/explore.py` (mode `analyse`)
- Modify: `docs/how-to/run-the-experiment.md` (new section "Explorativer Stresstest" with the command sequence below), `docs/reference/experiment-record.md` (section "Explorativer Stresstest" with empty rows to fill), `docs/reference/data-formats.md`, `docs/reference/tooling.md`, ADR 0052 (final state)
- Test: `tests/test_explore_report.py` (new cases)

**Interfaces:**
- Consumes: per set `scores.csv`, `scores_control.csv`, `ragas_scores.csv`; the reused cell `luna-k5` = `data/evaluation/llm_rater/scores.csv` and main `ragas_scores.csv` (or the new `luna-k5` set when preflight flagged a change); K0 of `gpt-6-luna` = main `scores_control.csv`.
- Produces: `analyse_stress(out_dir: Path = EXPLORE_OUTPUT_DIR) -> dict` adding key `stress` to `explore.json`: per condition means per criterion and total, Friedman (W, p, n), pairwise `stats.mean_diff_ci` (95 %), RAG minus K0 per generator, RAGAS means and W; tables `explore_stress_answers.tex`, `explore_stress_ragas.tex`, `explore_stress_k0.tex`; figures `explore_stress_heatmap.pdf` (rows C1–C3, columns generator × k, value total score, annotated), `explore_stress_effect.pdf` (Kendalls W per condition over k, one line per generator).

- [ ] **Step 1: Write failing tests** on fixture sets: `test_stress_block_has_all_conditions`, `test_reused_cell_reads_llm_only_scores` (not the hybrid file), `test_missing_condition_is_reported_not_crashing` (a set without scores → note in JSON, others analysed), `test_stress_outputs_labelled_explorativ`.
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement**, dataviz skill rules as in Task 4.
- [ ] **Step 4: Run** `uv run pytest -q && uvx pre-commit run --all-files` — Expected: PASS.
- [ ] **Step 5: Commit** `feat(explore): stress-test analysis, figures and run instructions`.
- [ ] **Step 6: PR B** with `@codex review`; watch CI and Codex.

### Task 10: Run on `run/hauptlauf` (interactive, after both PRs and PR #75 are merged)

Needs Jonas' go-ahead per paid step; credits 30 USD.

- [ ] `git merge origin/main` into `run/hauptlauf`; `uv run python src/explore.py --mode reanalyse`; commit `output/explore/` (`chore(data): exploratory re-analysis of the main run`).
- [ ] `uv run python src/explore.py --mode preflight` — show Jonas the estimate and any model change; stop if the estimate exceeds the credits.
- [ ] For each condition in order `luna-k1`, `luna-k3`, `mini-k1`, `mini-k3`, `mini-k5`: `--mode prepare`, `--mode generate`, `--mode rate`, `--mode ragas --condition NAME`; commit after each step (`chore(data): stress test <condition> <step>`).
- [ ] `--mode analyse`; commit `output/explore/`; fill the experiment record; open the results PR; update the vault Fahrplan.
