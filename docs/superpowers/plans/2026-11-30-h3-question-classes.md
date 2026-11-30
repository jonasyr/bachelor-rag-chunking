# H3 by Question Type and Construction Class: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A new exploratory step `uv run python src/explore.py --mode classes` (no API) that shows per question type and
construction class where C3 beats or loses to C1/C2, why (retrieval, context, criteria), whether the pattern holds
statistically (one global permutation test), and what an adaptive strategy per type would gain.

**Architecture:** Pure computation in a new `src/explore_classes.py`; LaTeX tables and figures in a new
`src/explore_classes_report.py` (reusing the helpers of `explore_report.py`); loading and the CLI mode in
`src/explore.py`, which composes the existing checked loaders `load_stress` and `load_inputs`. Outputs go below
`output/explore/` and under the key `classes` of `explore.json`; every existing output stays byte-identical.

**Tech Stack:** Python 3.13, numpy, scipy (`scipy.stats.kruskal`), matplotlib, pytest; uv.

**Spec:** `docs/superpowers/specs/2026-11-30-h3-question-classes-design.md` (read it; it holds the why, the decisions
and the anti-goals).

## Global Constraints

- No API call, no network, in code or tests (AGENTS.md, Tests).
- Every parameter (sizes, decimals, seeds, permutation count, colour limits, k lists) lives in `src/config.py`; the AST
  guard `test_output_parameters_come_from_config` must cover the two new modules.
- Nothing written by `analyse.py`, `--mode reanalyse` or `--mode analyse` changes (byte-identical); `load_inputs` may
  only gain a key.
- Every table title ends with `(explorativ)`, fits `MAX_TITLE` of `tests/test_explore_report.py` and contains no `Ä`,
  `Ö`, `Ü`; every source line starts with `explore_report.EXPLORATIVE` and says the groups were analysed after seeing
  the data; JSON block `label` = `"explorativ"`.
- No p-value per group (ADR 0044); the only test is the global one (four p-values, uncorrected and Holm over the four).
- Instrument: the six LLM-only cells as `load_stress` resolves them (`luna-k1`, `luna-k3`, `luna-k5`, `mini-k1`,
  `mini-k3`, `mini-k5`); the mixed set (`load_inputs()["scores"]["hybrid"]`) only as reference column and router row.
- Group order and names as `breakdown.tex`: dimensions `type` ("Fragetyp") then `difficulty` ("Konstruktionsklasse"),
  levels sorted alphabetically, English IDs.
- Bootstrap: `stats.mean_diff_ci` with `ANALYSIS_BOOTSTRAP_REPS`, level `EXPLORE_TOST_LEVEL` (90 %), `ANALYSIS_SEED`.
- German numbers (`fmt_de`), final width `FIGURE_WIDTH_CM`, fonts via `explore_report._style`, the "explorativ" mark
  (`explore_report._mark_explorative`), colours of the strategies from `FIGURE_COLORS`.
- Conventional Commits, no AI attribution, English code comments and commit messages, German docs.

## Review Focus

1. A missing or dropped stress cell: its heatmap cell is a dash, the counts read "von 5", the router row is a dash,
   nothing raises (test in Task 2 and Task 5).
2. A group in which every difference is 0 (or every value identical): CI is [0; 0], the global test reports
   `testable: False` instead of raising (test in Task 1).
3. A type with a single question, or a type where every other question ties: the router never uses the held-out
   question, falls back as specified, and does not raise (test in Task 4).
4. Two runs give byte-identical tables, figures and JSON (seeded permutations and bootstrap, sorted keys) (test in
   Task 6 and Task 7).
5. The mixed-set reference per level equals the per-level means that `breakdown.tex` derives from the same scores, and
   the per-cell mean over all questions equals the stress block's pair difference (consistency tests in Task 5).

---

### Task 1: Config keys and the global interaction test

**Files:**
- Modify: `src/config.py` (explore section, after `STRESS_*` keys)
- Create: `src/explore_classes.py`
- Test: `tests/test_explore_classes.py`

**Interfaces:**
- Produces (config): `EXPLORE_CLASS_DIMENSIONS = ("type", "difficulty")`, `EXPLORE_CLASS_COMPARISONS = (("C3", "C1"),
  ("C3", "C2"))`, `EXPLORE_CLASS_PERMUTATIONS = 10000`, `EXPLORE_CLASS_SEED = 20261130`,
  `EXPLORE_CLASS_RECALL_KS = (1, 3, 5)`, `EXPLORE_CLASS_TOKEN_KS = (1, 5)`; each with a one-line comment naming ADR
  0052 (addendum 30.11.2026).
- Produces: `interaction_test(values: dict[str, float], labels: dict[str, str], permutations: int, seed: int) -> dict`
  with keys `h` (float | None), `epsilon_sq` (float | None, = H / (n − 1)), `p` (float | None, permutation p =
  (1 + #{H_perm ≥ H_obs}) / (1 + permutations)), `n` (int), `groups` (int), `testable` (bool).
- Produces: `holm_four(results: dict[str, dict]) -> dict[str, dict]` adding `p_holm` (via `stats.holm` over the testable
  results' `p`; untestable keep `p_holm: None`).

- [ ] **Step 1: Write the failing tests**

```python
def test_interaction_separated_groups_small_p():
    values = {f"Q{i}": (1.0 if i < 6 else -1.0) + i * 0.001 for i in range(12)}
    labels = {f"Q{i}": ("a" if i < 6 else "b") for i in range(12)}
    r = interaction_test(values, labels, 2000, 7)
    assert r["testable"] and r["groups"] == 2 and r["n"] == 12
    assert r["p"] < 0.01 and r["epsilon_sq"] == pytest.approx(r["h"] / 11)

def test_interaction_identical_values_not_testable():
    r = interaction_test({f"Q{i}": 0.0 for i in range(6)}, {f"Q{i}": "ab"[i % 2] for i in range(6)}, 100, 1)
    assert r == {"h": None, "epsilon_sq": None, "p": None, "n": 6, "groups": 2, "testable": False}

def test_interaction_is_deterministic_and_p_in_range():
    values = {f"Q{i}": (i % 5) / 5 for i in range(15)}
    labels = {f"Q{i}": "abc"[i % 3] for i in range(15)}
    a, b = (interaction_test(values, labels, 500, 3) for _ in range(2))
    assert a == b and 1 / 501 <= a["p"] <= 1.0

def test_holm_four_adjusts_only_testable():
    res = {"x": {"p": 0.01, "testable": True}, "y": {"p": 0.04, "testable": True},
           "z": {"p": None, "testable": False}}
    out = holm_four(res)
    assert out["x"]["p_holm"] == pytest.approx(0.02) and out["y"]["p_holm"] == pytest.approx(0.04)
    assert out["z"]["p_holm"] is None
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_explore_classes.py -q`
Expected: FAIL (`ModuleNotFoundError: explore_classes`).

- [ ] **Step 3: Implement** `interaction_test` and `holm_four` in `src/explore_classes.py` (module docstring: ADR 0052
  addendum, exploratory, no API). H from `scipy.stats.kruskal` over the groups (only groups with at least one value);
  untestable when fewer than 2 groups or all values identical; permute the labels with
  `np.random.default_rng(seed).permutation` over the question order sorted by id; add the config keys.

- [ ] **Step 4: Run** `uv run pytest tests/test_explore_classes.py -q` → PASS.

- [ ] **Step 5: Commit** `feat(explore): global interaction test for the question classes (ADR 0052)`

---

### Task 2: Differences per group and cell

**Files:** Modify `src/explore_classes.py`; Test `tests/test_explore_classes.py`

**Interfaces:**
- Consumes: answers as `load_stress` returns them: `answers[cell]` is `None` or
  `strategy -> question -> criterion -> value` (criteria include `total_score`).
- Produces: `group_differences(answers: dict[str, dict | None], groups: dict[str, dict[str, str]], cells: list[str])
  -> dict` shaped `dimension -> level -> {"n": int, "comparisons": {"C3-C1": {"cells": {cell: float | None},
  "ahead": int, "behind": int, "available": int}, "C3-C2": {...}}}`. A cell value is the mean over the level's
  questions of (a − b) on `total_score`; `None` when the cell is missing; `ahead`/`behind` count cells with value > 0
  / < 0; `available` counts non-missing cells. Comparison key via `explore_report.pair_key`-style `f"{a}-{b}"`
  (constant `COMPARISON_KEYS`).
- Produces: `level_ci(scores: dict[str, dict[str, float]], groups, dimension: str, level: str, a: str, b: str) ->
  dict` = `stats.mean_diff_ci` output on the level's questions (sorted), with the bootstrap parameters of the Global
  Constraints; works on a plain `strategy -> question -> total` map (mixed set) and on a cell reduced to totals.
- Produces: `totals(cell: dict) -> dict[str, dict[str, float]]` (`strategy -> question -> total_score`).

- [ ] **Step 1: Write the failing tests**: a two-level fixture (4 questions, levels `x`, `y`) where C3 − C1 is +0.5 on
  `x` and −0.5 on `y` in every cell: assert the cell values, `ahead == 6` on `x`, `behind == 6` on `y`; set one cell
  to `None`: assert that cell's value is `None`, `available == 5`, `ahead == 5`; a level whose differences are all 0:
  `level_ci` gives `mean_diff == low == high == 0`; `level_ci` equals a direct `stats.mean_diff_ci` call on the same
  lists.
- [ ] **Step 2: Run** → FAIL (names missing).
- [ ] **Step 3: Implement** the three functions.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(explore): C3 differences per question class and stress cell`

---

### Task 3: Mechanism (retrieval, context, criteria)

**Files:** Modify `src/explore_classes.py`; Test `tests/test_explore_classes.py`

**Interfaces:**
- Consumes: `ranked: explore_retrieval.Rankings` (`(qid, strategy) -> [chunk]`, chunks with `start_token`,
  `end_token`), `wanted` (from `load_wanted`), `explore_retrieval.curves(ranked, wanted, ks)`.
- Produces: `retrieval_by_group(ranked, wanted, groups, recall_ks: tuple[int, ...], token_ks: tuple[int, ...]) ->
  dict` = `dimension -> level -> strategy (C1-C3 only) -> {"recall@k": float for k in recall_ks} | {"tokens@k":
  float for k in token_ks}` (means over the level's questions; tokens = sum of `end_token − start_token` of the
  first k chunks).
- Produces: `criteria_by_group(answers, groups, cells) -> dict` = `dimension -> level -> strategy -> criterion ->
  float` for `RUBRIC_CRITERIA` + `total_score`: per cell the mean over the level's questions, then the mean over the
  available cells (`cells_used` stored beside it).

- [ ] **Step 1: Write the failing tests**: reuse `ranked_fixture()` and `WANTED` from `tests/test_explore_report.py`
  and `tests/test_explore_retrieval.py`; assert `recall@5` per strategy over all questions equals the mean of
  `curves(...)[s][5]["recall"]`; `tokens@1` equals the first chunk's length computed by hand for one question; for
  criteria, a fixture where `completeness` of C3 is 2 and of C1 is 0 in every available cell gives 2 and 0, and a
  missing cell is skipped (`cells_used == 5`).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(explore): retrieval, context and criteria per question class`

---

### Task 4: Adaptive strategy (router) and oracle

**Files:** Modify `src/explore_classes.py`; Test `tests/test_explore_classes.py`

**Interfaces:**
- Produces: `route(scores: dict[str, dict[str, float]], labels: dict[str, str]) -> dict` on one cell's totals:
  `{"best_single": strategy, "means": {C1..C3: float}, "router": float, "oracle": float, "choices": {strategy: int},
  "router_minus_best": ci-dict, "oracle_minus_best": ci-dict, "n": int}`.
  - Router, leave-one-question-out: for question q, among the *other* questions with q's label pick the strategy with
    the highest mean total; if q is the only one of its label, use all other questions; ties resolved in the order
    of `STRATEGY_IDS`. The router's value for q is the chosen strategy's total on q.
  - Best single: the strategy with the highest mean over all questions (ties: `STRATEGY_IDS` order).
  - Oracle: per question the maximum over C1–C3.
  - CIs: `stats.mean_diff_ci(router_values, best_values, ...)` paired over the sorted questions (Global Constraints).

- [ ] **Step 1: Write the failing tests**:
  - `test_router_never_uses_the_held_out_question`: label `a` with two questions where each one alone would favour a
    different strategy; assert each question's choice is the strategy that wins on the *other* question.
  - `test_router_singleton_label_falls_back_to_all_others`.
  - `test_router_ties_take_strategy_order`: all totals equal → every choice is `C1`, `router == best_single mean`.
  - `test_oracle_at_least_best_single_and_router`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(explore): adaptive strategy per question type with leave-one-out`

---

### Task 5: The `classes` block

**Files:** Modify `src/explore_classes.py`; Test `tests/test_explore_classes.py`

**Interfaces:**
- Consumes: Tasks 1–4.
- Produces: `build_classes(inputs: dict) -> dict` where `inputs` = `{"answers": load_stress()["answers"], "cells":
  [six names in the order luna-k1, luna-k3, luna-k5, mini-k1, mini-k3, mini-k5], "generators": {...}, "groups":
  {"type": {qid: level}, "difficulty": {qid: level}}, "mixed": {strategy: {qid: total}}, "ranked": ..., "wanted":
  ..., "sources": {...}, "notes": [...], "main_cell": "luna-k5"}`. Returns `{"label": "explorativ", "p_values":
  "unkorrigiert; Holm über die vier globalen Tests", "ci_level": EXPLORE_TOST_LEVEL, "cells", "generators",
  "groups": {dimension: {level: n}}, "differences": group_differences(...), "main_ci": {dimension: {level:
  {comparison: ci}}} (cell `main_cell`), "mixed_ci": same on the mixed set, "interaction": {f"{dimension}/{a}-{b}":
  interaction_test(...) + p_holm}, "retrieval": retrieval_by_group(...), "criteria": criteria_by_group(...),
  "router": {cell: route(...) or None, "mixed": route(mixed by type)}, "router_by_class": same by `difficulty`,
  "sources", "notes"}`. Interaction values per question = mean of (a − b) over the available cells.
  A missing cell adds a note `f"{cell}: fehlt, in der Klassenanalyse leer"`.

- [ ] **Step 1: Write the failing tests** (build the `inputs` from `stress_fixture` of `tests/test_explore_report.py`
  via `explore.load_stress`, plus synthetic groups over `STRESS_QIDS`, `ranked_fixture`-style rankings for those ids
  and a mixed map):
  - `test_block_label_and_keys`.
  - `test_cell_mean_over_levels_matches_stress_pairs`: for each dimension, the n-weighted mean of the level values of
    `C3-C1` in a cell equals `−explore_report.build_stress(...)["conditions"][cell]["pairs"]["C1-C3"]["mean_diff"]`
    (pair key as the stress block names it).
  - `test_mixed_reference_matches_breakdown_means`: per level, `mixed_ci[...]["mean_diff"]` equals the mean of the
    mixed C3 totals minus the mean of the mixed C1 totals over that level's questions.
  - `test_missing_cell_noted_and_counted` (drop `mini-k3` by setting it to `None`).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(explore): classes block of explore.json`

---

### Task 6: Tables

**Files:** Create `src/explore_classes_report.py`; Test `tests/test_explore_classes.py`

**Interfaces:**
- Produces: `CLASSES_TABLE_NAMES = ["explore_classes.tex", "explore_classes_retrieval.tex",
  "explore_classes_criteria.tex", "explore_router.tex"]` and `write_classes_tables(block: dict, out_dir: Path) ->
  list[Path]`, built with `report_tables.latex_table`, `explore_report._two_level`, `report_tables._group` and the
  formatting helpers of `explore_report` (`_f`, `_ci`, `fmt_de`).
  - `explore_classes.tex`, title "Unterschied von C3 je Fragegruppe (explorativ)": rows grouped "Fragetyp" /
    "Konstruktionsklasse", columns: Gruppe, n, then per comparison (C3 − C1, C3 − C2): main cell difference with CI
    below it, mixed-set difference with CI below it, "vorn/hinten" as `ahead/behind (von available)`. Source line:
    instrument, main cell, mixed set as reference, bootstrap level and reps, "Gruppen nach Sicht der Daten
    ausgewertet; Richtung vorab in H3", the judge effect sentence from the spec, and the four global tests (H, ε², p,
    p Holm) as text.
  - `explore_classes_retrieval.tex`, title "Retrieval und Kontext je Fragegruppe (explorativ)": long format, per level
    three rows C1/C2/C3, columns R@1, R@3, R@5, Tokens (k = 1), Tokens (k = 5).
  - `explore_classes_criteria.tex`, title "Antwortkriterien je Fragegruppe (explorativ)": long format, columns the five
    criteria (`report_tables.CRITERION_LABELS`) and Gesamtwert, means over the available cells.
  - `explore_router.tex`, title "Adaptive Strategie je Fragetyp (explorativ)": rows the six cells plus the mixed set;
    columns C1, C2, C3, Router (Typ), Router (Klasse), Orakel, Router − beste mit CI; source line: leave-one-out, the
    type is known from the catalogue (optimistic), the oracle is a bound only.

- [ ] **Step 1: Write the failing tests**: all four written; every title satisfies the title rules of the Global
  Constraints (reuse `MAX_TITLE` and the regex of `test_table_titles_fit_one_line_of_the_list`); every source line
  contains `EXPLORATIVE`; a missing cell prints `DASH`; two writes are byte-identical; the classes table contains
  "Fragetyp" and "Konstruktionsklasse".
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(explore): tables of the question-class analysis`

---

### Task 7: Figures

**Files:** Modify `src/explore_classes_report.py`, `src/config.py` (new `FIGURE_CLASSES_*` keys), `tests/test_explore_report.py`
(add both new modules to `EXPLORE_SOURCES`); Test `tests/test_explore_classes.py`

**Interfaces:**
- Produces: `CLASSES_FIGURE_NAMES = ["explore_classes.pdf", "explore_classes_mechanism.pdf"]`,
  `write_classes_figures(block: dict, out_dir: Path, notes: list[str]) -> list[Path]` (calls `explore_report._style`
  first, saves with `explore_report._save`).
- `explore_classes.pdf`: two heatmap panels (C3 − C1, C3 − C2) with shared rows (type levels, a gap row with the label
  "Konstruktionsklasse", class levels; row labels `level (n)`) and the six cells as columns grouped by generator
  (column labels as `explore_report._k_label`, generator names as panel-internal headers). Diverging colour map per
  panel from the compared strategy's colour (negative) through `FIGURE_EXPLORE_KNOCKOUT` (0) to C3's colour
  (positive), `TwoSlopeNorm` centred at 0 with symmetric limits `±FIGURE_CLASSES_HEAT_LIMIT` (values beyond are
  clipped in colour, the number stays exact); the value in every cell (`FIGURE_CLASSES_CELL_DECIMALS`), white digits
  above `FIGURE_CLASSES_HEAT_KNOCKOUT` of the limit; missing cell: `MISSING_MARK`; one colour bar labelled
  "Differenz (Punkte)"; the "explorativ" mark.
- `explore_classes_mechanism.pdf`: three dot panels sharing the y rows of the heatmap: (a) Δ Recall@1 and Δ Recall@5
  (C3 − C1), (b) Δ tokens at k = 1 and k = 5 (C3 − C1, in tokens), (c) Δ of the five criteria (C3 − C1, averaged over
  the cells); a zero line in each panel, markers from config, legend above the panels like `explore_winloss`.
- Before writing either figure, load the `dataviz` skill; validate the diverging palette with its validator (contrast
  of both digit colours on the end and middle colours) and record the result in the commit message body.

- [ ] **Step 1: Write the failing tests**: both PDFs written (start with `%PDF`); two writes byte-identical; the
  MediaBox width equals `FIGURE_WIDTH_CM` (as `test_figures_use_the_paperlab_palette_and_final_width`); the AST guard
  passes for `explore_classes.py` and `explore_classes_report.py`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Look at both figures** rendered from the test block (`pdftoppm -png -r 110`) and fix overlaps,
  clipped labels or unreadable digits before committing.
- [ ] **Step 6: Commit** `feat(explore): figures of the question-class analysis`

---

### Task 8: Mode `classes` in `explore.py`

**Files:** Modify `src/explore.py` (docstring usage line, `MODES`, `load_inputs`, new `load_classes`,
`analyse_classes`, `main`); Test `tests/test_explore_cli.py`, `tests/test_explore_classes.py`

**Interfaces:**
- `load_inputs(root)` gains the key `"groups": {"type": {qid: type}, "difficulty": {qid: difficulty}}` from
  `data.questions` (nothing else changes).
- Produces: `load_classes(sets_dir: Path = EXPLORE_DIR, root: Path = ROOT) -> dict` (the `inputs` of Task 5: answers,
  generators, sources and notes from `load_stress`; ranked, wanted, groups and `scores["hybrid"]` from `load_inputs`).
- Produces: `analyse_classes(out_dir: Path = EXPLORE_OUTPUT_DIR, sets_dir: Path = EXPLORE_DIR, root: Path = ROOT) ->
  dict`: tables, figures and `write_json(block, ..., key="classes")`; returns the block.
- `main`: `--mode classes` prints the notes and `exploratory question-class tables, figures and explore.json -> OUT`.

- [ ] **Step 1: Write the failing tests**:
  - `test_cli_classes_writes_only_into_explore_dir` (monkeypatch `explore.load_classes` to return the Task 5 fixture
    inputs; as `test_cli_reanalyse_writes_only_into_explore_dir`).
  - `test_classes_keeps_other_json_blocks`: an `explore.json` with `reanalysis` and `stress` keeps both unchanged.
  - `test_load_inputs_has_groups` on the existing `inputs`-style fixture path, or by asserting the key in
    `load_inputs` with `analysis_data.load` monkeypatched to a frame with `type`/`difficulty`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** `uv run pytest -q` (whole suite) → all pass.
- [ ] **Step 5: Commit** `feat(explore): --mode classes`

---

### Task 9: Docs, real-data run and check copy

**Files:**
- Modify: `docs/adr/0052-explorative-auswertung-und-stresstest.md` (new section "Nachtrag 30.11.2026: H3 nach
  Fragetyp und Konstruktionsklasse", status line pointer), `docs/reference/evaluation.md` (Explorative Auswertung:
  subsection), `docs/reference/data-formats.md` (four tables, two figures, `classes` key), `docs/reference/configuration.md`
  (every new key), `docs/how-to/run-the-experiment.md` (step `--mode classes` in "Explorativer Stresstest"),
  `docs/reference/tooling.md` (mode list), `.serena/memories/pipeline.md` (mode list in the explore line).

- [ ] **Step 1: Write the docs.** The ADR addendum states: analysed after seeing the data, direction fixed in H3
  beforehand; one instrument (LLM cells) plus the mixed set as reference; the judge effect (+0.075, CI [+0.025;
  +0.133]) and that package 2 and 3 quantify it; the router is optimistic (type known); the literature pointer of the
  spec.
- [ ] **Step 2: Real-data run** in a throwaway detached worktree of `run/hauptlauf` with this branch cherry-picked and
  the git-ignored data copied (as for PR #79/#81): `uv run python src/explore.py --mode classes`; confirm no other file
  under `output/` changed (`git status --short output`), read the four tables, look at both figures.
- [ ] **Step 3: Check copy:** copy the thesis folder to the scratchpad, add the four `\input`/`\includegraphics` of the
  new outputs to a results section, run `./paperlab check <copy>`; no `gleitobjekt`, `gleitumfeld` or list-of-tables
  finding for the new floats. Fix and repeat until clean.
- [ ] **Step 4:** `uvx pre-commit run --all-files`, `uv run pytest -q`.
- [ ] **Step 5: Commit** `docs: question-class analysis (ADR 0052 addendum)`
