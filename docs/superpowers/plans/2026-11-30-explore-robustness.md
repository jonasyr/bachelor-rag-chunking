# Robustness of the Exploratory Analysis: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every exploratory number that goes into the thesis withstand an examiner: a fair budget rule, Holm per
test family, the smallest equivalence margin the data support, H2 within questions, the judge's validity in detail and
a finer answer measure; zero API cost.

**Architecture:** Corrections of existing calculations stay where they are (`explore_retrieval`, `explore_report`,
`explore_stats`); a new loader path in `analysis_data` exposes the check rows per (question, strategy); the new
analyses live in `src/explore_robust.py` (computation) and `src/explore_robust_report.py` (tables), run by a new mode
`uv run python src/explore.py --mode robustness` that writes the key `robustness` of `explore.json`.

**Tech Stack:** Python 3.13, numpy, scipy (`binomtest`), matplotlib, pytest; uv.

**Spec:** `docs/superpowers/specs/2026-11-30-explore-robustness-design.md` (German; read the section "Entscheidungen
nach der Prüfung des Entwurfs").

**Base:** this branch is rebased onto `main` after package 1 (`feat/explore-h3-classes`, mode `classes`) is merged;
start only then (`git fetch && git rebase origin/main`).

## Global Constraints

- No API call, no network; never read `scoring_key.csv` outside the places that already do (`analysis_data`).
- `analyse.py` outputs stay byte-identical (a test regenerates them from fixtures before/after); changed exploratory
  outputs only where a task says so; everything else byte-identical.
- All parameters in `src/config.py`; the AST guard covers every new module.
- Tables: title ≤ `MAX_TITLE`, ends "(explorativ)", no Ä/Ö/Ü; source line starts with `explore_report.EXPLORATIVE`.
- Bootstrap: `stats.mean_diff_ci`, `ANALYSIS_BOOTSTRAP_REPS`, level `EXPLORE_TOST_LEVEL`, `ANALYSIS_SEED`.
- Holm via `stats.holm`; untestable tests (`p` None) stay out of a family and get `p_holm: None`.
- Conventional Commits, no AI attribution, English code and commits, German docs.

## Review Focus

1. A rank-1 chunk longer than the budget under `"truncate"`: it is cut, never dropped; a cut chunk whose remaining span
   misses the relevant section is not relevant (Task 1).
2. A check that is never "yes" for either rater: positive agreement is `None`, not 0 (Task 5).
3. Declined answers in the key-point share: counted as 0 covered points, and the decline rate is reported beside it
   (Task 5).
4. A stress cell missing in H2 within: row of dashes, no crash (Task 5/6).
5. `analyse.py` outputs unchanged after the `analysis_data` change (Task 4).

---

### Task 1: Fair budget rule

**Files:** Modify `src/explore_retrieval.py` (`within_budget`, `budget_recall`), `src/explore_report.py`
(`build_reanalysis`, `_budget_table`, `_budget`), `src/config.py`; Test `tests/test_explore_retrieval.py`,
`tests/test_explore_report.py`

**Interfaces:**
- `within_budget(chunks, budget, rule: str = "whole") -> tuple[list[dict], bool]`; `"truncate"` appends a copy of
  the first chunk that does not fit with `end_token = start_token + remaining` (only if `remaining > 0`) and stops.
- `budget_recall(ranked, wanted, budgets, total=None, rule: str = "whole")`, same return shape as today.
- `first_over_budget(ranked, budgets) -> dict[str, dict[int, int]]`: per strategy and budget, the number of questions
  whose rank-1 chunk is longer than the budget.
- Config: `EXPLORE_BUDGET_RULES = ("whole", "truncate")`, `EXPLORE_BUDGET_FIGURE_RULE = "truncate"`.
- `build_reanalysis` adds `retrieval["budget_rules"] = {rule: {"means": ..., "friedman": {b: ...}}}` and
  `retrieval["first_over_budget"]`; the existing `budget`/`friedman_budget` keys keep the `"whole"` values.
- `_budget_table` shows both rules (two column groups) and the over-budget counts; `_budget` plots
  `EXPLORE_BUDGET_FIGURE_RULE` and its source line names the other rule.

- [ ] **Step 1: Failing tests**: `test_truncate_cuts_first_oversized_chunk` (budget 100, first chunk 300 tokens →
  one chunk of 100 tokens, original unchanged); `test_truncated_chunk_relevance_uses_remaining_span` (relevant section
  only in the cut-off tail → recall 0); `test_budget_on_chunk_boundary_cuts_nothing`; `test_whole_rule_unchanged`
  (existing two tests still pass untouched); `test_first_over_budget_counts`; table test: both rules present.
- [ ] **Step 2: Run** `uv run pytest tests/test_explore_retrieval.py tests/test_explore_report.py -q` → FAIL.
- [ ] **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `fix(explore): truncate the last chunk to the budget instead of dropping it`

### Task 2: Holm per exploratory family

**Files:** Modify `src/explore_report.py` (`build_reanalysis`, `build_stress`, tables with p), tests
`tests/test_explore_report.py`

**Interfaces:**
- `holm_family(tests: dict, key_path) -> None` style helper in `explore_report` (or `explore_stats`) that adds
  `p_holm` to every testable entry of one family.
- Families: `reanalysis.retrieval.tests[metric][k]` (all metrics × all k; `retrieval.friedman[k]` gets the recall
  value), budget per rule (`budget_rules[rule]["friedman"]`), `stress.conditions[cell].friedman` (six), stress RAGAS per
  metric over the cells (`conditions[cell].ragas[metric].friedman`).
- `stress["p_values"]` and the reanalysis label become `"unkorrigiert; Holm je Familie in p_holm"`; tests asserting
  `"unkorrigiert"` are updated.
- Tables `explore_retrieval_k`, `explore_budget`, `explore_stress_answers` get a "p (Holm)" column; source lines name
  the family and its size.

- [ ] **Step 1: Failing tests**: `p_holm` present and ≥ `p`, monotone in the family order, `None` for untestable;
  family sizes as listed; the effect figure is unchanged (bytes equal before/after on the fixture).
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(explore): Holm-adjusted p per exploratory test family`

### Task 3: Smallest equivalence margin

**Files:** Modify `src/explore_stats.py`, `src/explore_report.py` (`build_reanalysis`, `_equivalence_table`); tests
`tests/test_explore_stats.py`, `tests/test_explore_report.py`

**Interfaces:** `smallest_margin(ci: dict) -> float` = `max(abs(ci["low"]), abs(ci["high"]))`; each TOST entry gains
`smallest_margin`; the equivalence table gets a column "kleinste Grenze"; its source line justifies ±0,2 as one rubric
step in one of five criteria.

- [ ] **Step 1: Failing tests**: `smallest_margin({"low": -0.07, "high": 0.01}) == 0.07`; table column present.
- [ ] **Step 2–4.** **Step 5: Commit** `feat(explore): smallest equivalence margin the data support`

### Task 4: Check rows per (question, strategy) in `analysis_data`

**Files:** Modify `src/analysis_data.py`; Test `tests/test_analysis_data.py` (or the existing analysis_data tests),
`tests/test_analyse.py` (byte-identical outputs)

**Interfaces:**
- `_load_checks(paths, notes, llm_checks: Path | None) -> dict[tuple[str, str], dict] | None`: every check row mapped
  through the key to (question, strategy), values as in the CSV (`points` split on `;`); the mixed set (Jonas' rows,
  LLM's rows for codes he lacks) when `llm_checks` is given.
- `AnalysisData` gains `checks` (mixed set) and `checks_llm` (LLM over all answers, from `llm_rater/scoring_checks.csv`
  via the same key), both `None` when files are missing (note added).
- `_load_answers_question` is rebuilt on `_load_checks` (same result).

- [ ] **Step 1: Failing tests**: the new fields on the existing fixtures; `answers_question` unchanged; `analyse.py`
  run on the fixture writes byte-identical tables/figures/JSON compared with a copy taken before the change (store the
  expected hashes in the test from the current code's output in the RED step).
- [ ] **Step 2–4.** **Step 5: Commit** `refactor(analysis): expose all check rows per question and strategy`

### Task 5: Robustness computations

**Files:** Create `src/explore_robust.py`; Test `tests/test_explore_robust.py`

**Interfaces:**
- `h2_within(retrieval: dict[str, dict[str, float]], answers: dict[str, dict[str, float]]) -> dict`: per pair
  (`explore_report.PAIRS`) and question, Δrecall and Δtotal; sign table 3×3 (keys `"-"`, `"0"`, `"+"`), counts
  `follows`, `same_answer`, `opposite` among pairs with Δrecall ≠ 0 (denominator = those pairs), `rho` (Spearman of the
  differences, descriptive, no p), `n_pairs`.
- `judge_checks(paired: list[dict]) -> dict` from `data.llm_rating["paired"]`: per check a 2×2 (`both`, `human_only`,
  `llm_only`, `neither`) on the event: yes for the yes/no checks, `grounded != "all"`, `hallucination != "none"`;
  `positive_agreement = 2·both / (human + llm)` or `None` when the denominator is 0; key points pooled the same way
  (event "missing").
- `judge_strategy(human: dict, llm: dict) -> dict`: on Jonas' questions, per strategy mean LLM − human with CI, and per
  pair the difference of the strategy differences (LLM minus human) with CI.
- `finer(checks: dict, scores: dict) -> dict`: per strategy the mean key-point coverage (covered / points; a declined
  answer counts 0) and the decline rate; per pair the exact two-sided sign test (`scipy.stats.binomtest`) over the
  questions whose totals differ (wins, losses, p).
- `build_robustness(inputs) -> dict` with `label`, the four blocks for the mixed set and the LLM set (H2 within for the
  mixed set at k = 5 and for the six stress cells using recall at the cell's k), `sources`, `notes`.

- [ ] **Step 1: Failing tests** for each function including the Review Focus cases (never-yes check → `None`;
  declined → 0 coverage; missing cell → `None` entry and note; Δrecall all 0 → shares `None`).
- [ ] **Step 2–4.** **Step 5: Commit** `feat(explore): H2 within questions, judge validity and a finer answer measure`

### Task 6: Robustness tables

**Files:** Create `src/explore_robust_report.py`; Test `tests/test_explore_robust.py`

**Interfaces:** `ROBUST_TABLE_NAMES = ["explore_h2_within.tex", "explore_judge_checks.tex",
"explore_judge_strategy.tex", "explore_finer.tex"]`, `write_robust_tables(block, out_dir) -> list[Path]`. Titles:
"Retrieval und Antwort innerhalb der Fragen (explorativ)", "Prüffragen: Mensch und Sprachmodell (explorativ)",
"Bewerter und Strategie (explorativ)", "Kernpunkte, Ablehnungen und Vorzeichentest (explorativ)" (the thesis calls
the raters "Mensch" and "Sprachmodell", as `agreement_llm.tex`; no personal name in table text). Source lines state the rules (dichotomisation, denominators, no p for ρ).

- [ ] **Step 1: Failing tests**: written, title rules, `EXPLORATIVE` in every source, byte-identical rerun, dashes for
  missing cells. **Step 2–4.** **Step 5: Commit** `feat(explore): robustness tables`

### Task 7: Mode `robustness`

**Files:** Modify `src/explore.py` (`MODES`, docstring, `load_robustness`, `analyse_robustness`, `main`); Test
`tests/test_explore_cli.py`

**Interfaces:** `load_robustness(sets_dir, root) -> dict` composing `load_inputs` (rankings, wanted, groups, mixed
scores), `load_stress` (cells) and `analysis_data.load` (checks, llm_rating, scores, scores_llm, human questions);
`analyse_robustness(out_dir, sets_dir, root) -> dict` writes the tables and key `robustness`.

- [ ] **Step 1: Failing tests**: CLI writes only below its out dir; other JSON keys kept. **Step 2–4.** Full suite.
- [ ] **Step 5: Commit** `feat(explore): --mode robustness`

### Task 8: Docs, real-data run, check copy

**Files:** `docs/adr/0052-explorative-auswertung-und-stresstest.md` (Nachtrag 30.11.2026 "Robustheit": old and new
budget-500 values W 0,101449 / p 0,007677 → new values; Holm families; margin justification; H2 within; judge
validity; finer measure), `docs/reference/evaluation.md`, `docs/reference/data-formats.md`,
`docs/reference/configuration.md`, `docs/how-to/run-the-experiment.md`, `docs/reference/tooling.md`,
`.serena/memories/pipeline.md`, `.serena/memories/evaluation.md`.

- [ ] **Step 1:** write the docs.
- [ ] **Step 2:** throwaway worktree of `run/hauptlauf` with the branch cherry-picked and git-ignored data copied; run
  `--mode reanalyse`, `--mode analyse`, `--mode classes`, `--mode robustness`; `git status --short output` shows only
  the intended files; read the tables, look at `explore_budget.pdf`.
- [ ] **Step 3:** thesis check copy with the new/changed outputs included; `./paperlab check` clean for them.
- [ ] **Step 4:** `uvx pre-commit run --all-files`, `uv run pytest -q`.
- [ ] **Step 5: Commit** `docs: robustness of the exploratory analysis (ADR 0052 addendum)`
