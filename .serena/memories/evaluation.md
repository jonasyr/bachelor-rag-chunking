# Evaluation

Metrics, rubric, rule-based scoring, K0, RAGAS, second rater, statistics: `docs/reference/evaluation.md`
(ADR 0007, 0008, 0012, 0013, 0035–0037, 0041, 0044, 0046, 0047). Procedure and order: `docs/how-to/run-the-experiment.md`.
- Relevance annotation is blind (before any retrieval); later additions count only as a sensitivity analysis (ADR 0027).
- The scoring page never opens `scoring_key.csv` (`tests/test_scoring_page.py`); key-point text is Jonas's only; the
  check wording lives in `config.RUBRIC_*` (the form and the LLM cross-check read it): `evaluation.md#regelbasierte-bewertung`.
- K0 is scored only after `scores.csv` exists (enforced), with the K0 rule variant (no `grounded`): `#kontrolle-k0`.
- Second rating without a second person (ADR 0046 addendum): repeat rating (`second_rater.py --mode mark|repeat`,
  `SCORING_RATER=R1W`, key file only after `close --repeat`) and LLM cross-check (`llm_rater.py`); the check wording is
  `config.RUBRIC_*`, shared by the app and the LLM: `docs/reference/evaluation.md#zweitbewertung`,
  steps `docs/how-to/run-the-experiment.md#hybride-bewertung-ohne-zweite-person`; hybrid scoring (Jonas 24 questions, LLM all, no repeat rating): ADR 0051.
  Gotcha: run_log keys checksums by file name, and Jonas' and the LLM's files share names (scores.csv, scoring_sheet.csv,
  scoring_checks.csv); the `hybrid_summarise` record keeps the LLM's under llm_inputs_sha256/llm_outputs_sha256, so check
  them with `hybrid.require_summarise`, never a bare `require_run` (docs/reference/data-formats.md#laufprotokoll).
- RAGAS, second-rater and LLM cross-check steps are one-shot and never overwrite; options: `docs/reference/tooling.md#skripte-und-optionen`;
  test isolation (autouse fixtures): `docs/reference/tooling.md#tests`.
- Exploratory statistics (TOST equivalence, minimum detectable difference, win/loss, stress-test cells scored by the
  LLM only): ADR 0052, `docs/reference/evaluation.md`; the confirmatory tests of ADR 0044 stay unchanged and are never
  re-run with exploratory data. Budget recall has two rules (whole/truncate; truncate is fair to the up-to-800-token C3 chunks), every p of the re-analysis and the stress test has a Holm `p_holm` per family (the sign tests of explore_finer stay uncorrected), equivalence is decided on rounded bounds (ADR 0052 addendum "Robustheit").
- Figures (ADR 0054): differences as dot + interval on one shared frame (`explore_report.diff_frame`, x ±`FIGURE_DIFF_LIMIT`); `retrieval.pdf` replaced recall/mrr bars (thesis must reference `retrieval`); digits on fills via `report_figures.digit_color` (WCAG). Gotchas: ruff ignores F401 repo-wide (run `uvx pyflakes` for dead imports/config keys); constrained layout ignores colour-bar `shrink`; top legends stay at `FIGURE_EXPLORE_TOP_LEGEND_PAD = 0` (any padding adds white above the figure and fails `paperlab check` gleitobjekt; a 140-dpi preview only looks clipped at the edge); a second text line under the x axis breaks the gap to the source line too. Check figures in a thesis copy with `./paperlab check` (PaperLab).
