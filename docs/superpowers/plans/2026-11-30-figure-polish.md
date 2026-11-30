# Figure Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Fix every figure audit finding, apply the four approved form changes and add the four robustness-run figures.

**Architecture:** Patch the figure functions in `src/report_figures.py`, `src/explore_report.py`,
`src/explore_classes_report.py`; add `write_runs_figures` to `src/explore_runs_report.py`, called by
`explore.analyse_runs`. New parameters in `src/config.py`.

**Tech Stack:** Python, matplotlib (Agg), pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-figure-polish-design.md`

## Global Constraints

- Parameters only in `src/config.py`; PDFs byte-identical on rerun; Arial 9 pt; 17 cm wide; no figure titles.
- Numbers, tests and tables unchanged; one additive JSON field `noise[...]["compared"]`.
- Every figure rendered and inspected at final size after its change (no overlap, no clipping).

## Review Focus

1. Missing data (run missing, cell missing, `None` interval): figures must skip or dash, never crash.
2. Byte identity of every new PDF on rerun (bootstrap seeded).
3. Figure names lists (`FIGURE_NAMES`, `RUNS_FIGURE_NAMES`) and docs (`evaluation.md`, `data-formats.md`) agree.
4. Thesis references `recall`/`mrr` break when the files disappear: PaperLab must switch to `retrieval`.
5. Short model names must not leak into tables (tables keep the snapshot).

---

### Task 1: Main-run figures (`src/report_figures.py`)

- [ ] Test: `test_all_figures_written` expects `retrieval.pdf` instead of `recall.pdf`/`mrr.pdf`; new
  `test_retrieval_interval_contains_the_mean` (helper `retrieval_intervals(data) -> {metric: {strategy: {mean, low,
  high}}}`, low <= mean <= high, deterministic). Run: FAIL.
- [ ] Implement `_retrieval` (two panels, dot + interval, K1 grey/hatched marker), `retrieval_intervals`;
  answers_distribution median behind the dots and wider; scatter limits from marker size; chunk_lengths median
  clipped to the axes; composition label padding; heatmap colour bar shorter. PASS, render, inspect.
- [ ] Update `docs/reference/evaluation.md` figure table. Commit `feat(figures): ...`.

### Task 2: Exploratory figures (`src/explore_report.py`)

- [ ] Test: `test_stress_effect_shows_pair_differences` (figure writes with a cell missing and with `None`
  intervals). FAIL first via a missing-interval fixture.
- [ ] Implement the pair-difference stress figure; equivalence labels without box; win/loss and stress
  legend spacing; stress heatmap digit colour by contrast and tick step; short generator labels. Render, inspect.
  Commit.

### Task 3: Class figures (`src/explore_classes_report.py`)

- [ ] Test: mechanism answer panel uses total score at `FIGURE_CLASSES_MECH_KS` (helper value check).
- [ ] Implement; legend in its own row; heatmap group heads clear of the top edge; short names. Render, inspect.
  Commit.

### Task 4: Robustness-run figures (`src/explore_runs_report.py`, `src/explore.py`)

- [ ] Tests: `noise()` returns `compared`; `write_runs_figures` writes `RUNS_FIGURE_NAMES` byte-identically,
  and with every run missing writes nothing but notes; CLI `runs-analyse` writes the figures.
- [ ] Implement `compared`, the four figures, wire into `analyse_runs`; docs `data-formats.md`, `tooling.md`/
  `run-the-experiment.md` outputs. Render, inspect. Commit.

### Task 5: Final

- [ ] Full suite, ruff, render all 19 figures at final size, inspect each; Opus whole-branch review; PR + Codex.
