# Evaluation

Metrics, rubric, rule-based scoring, K0, RAGAS, second rater, statistics: `docs/reference/evaluation.md`
(ADR 0007, 0008, 0012, 0013, 0035–0037, 0041, 0044, 0046, 0047, 0051–0055). Procedure and order: `docs/how-to/run-the-experiment.md`.
- Relevance annotation is blind (before any retrieval); later additions count only as a sensitivity analysis (ADR 0027).
- The scoring page never opens `scoring_key.csv` (`tests/test_scoring_page.py`); key-point text is Jonas's only; the
  check wording lives in `config.RUBRIC_*` (the form and the LLM cross-check read it): `evaluation.md#regelbasierte-bewertung`.
- K0 is scored only after `scores.csv` exists (enforced), with the K0 rule variant (no `grounded`): `#kontrolle-k0`.
- Main run: hybrid scoring (Jonas 24 questions, LLM all answers, no repeat rating): ADR 0051,
  `docs/reference/evaluation.md#hybride-bewertung`. The repeat rating (`second_rater.py --mode mark|repeat`,
  `SCORING_RATER=R1W`) is pilot-only since ADR 0051.
  Gotcha: run_log keys checksums by file name, and Jonas' and the LLM's files share names (scores.csv, scoring_sheet.csv,
  scoring_checks.csv); the `hybrid_summarise` record keeps the LLM's under llm_inputs_sha256/llm_outputs_sha256, so check
  them with `hybrid.require_summarise`, never a bare `require_run` (docs/reference/data-formats.md#laufprotokoll).
- RAGAS, second-rater and LLM cross-check steps are one-shot and never overwrite; options: `docs/reference/tooling.md#skripte-und-optionen`;
  test isolation (autouse fixtures): `docs/reference/tooling.md#tests`.
- Exploratory analysis, stress test, robustness runs and figures: ADR 0052–0054,
  `docs/reference/evaluation.md#explorative-auswertung`; the confirmatory tests of ADR 0044 are never re-run with
  exploratory data.
- Figure gotchas: ruff reports dead imports itself (F401 is on); dead config keys only show up with a search; constrained layout
  ignores colour-bar `shrink`; top legends stay at `FIGURE_EXPLORE_TOP_LEGEND_PAD = 0` (any padding adds white above the
  figure and fails `paperlab check` gleitobjekt; a 140-dpi preview only looks clipped at the edge); a second text line
  under the x axis breaks the gap to the source line. Check figures in a thesis copy with `./paperlab check` (PaperLab).
