# Figure polish and new robustness figures (design)

Date 30.11.2026. Approved by Jonas in chat (audit list, scope "all 16 + 4 new", form changes 1, 2, 3, 5,
short model names in figures).

## Why

The figures go into the thesis as they are rendered. An audit at final size (dataviz anti-patterns, IU rules:
17 cm, Arial >= 8 pt, no title in the figure, German numbers, colour never the only carrier) found overlaps,
clipped marks and forms that hide uncertainty. The thesis reports a null result, so figures should show
uncertainty and differences, not only means.

## Goals

1. Fix every audit finding:
   - `explore_classes_mechanism`: top legend collides with the panel titles; five criterion markers per row overlap.
   - `explore_equivalence`: label boxes cut the margin band.
   - `scatter_retrieval_answer`: largest markers clipped at the axes.
   - `answers_distribution`: median bar hides the dots at the median.
   - `chunk_lengths`: dashed median lines reach into the panel titles.
   - `catalogue_composition`: axis title collides with the column labels.
   - `explore_stress_heatmap`: white digits on mid-blue; colour-bar ticks every 0,1.
   - `explore_winloss`, `explore_classes`: legend/group heads touch the panel titles.
   - Model names in figures without snapshot date (`gpt-4o-mini`); the snapshot stays in the captions/tables.
2. Form changes:
   - (1) `recall.pdf` + `mrr.pdf` -> one `retrieval.pdf`: two panels (Recall@5, MRR), mean per strategy as a dot with
     its 95 % bootstrap interval over the questions (`ANALYSIS_BOOTSTRAP_REPS`, `ANALYSIS_CI_LEVEL`,
     `ANALYSIS_SEED`), K1 as hatched/grey control.
   - (2) `explore_stress_effect` (Kendall's W) -> paired differences C1−C2, C1−C3, C2−C3 per cell with the stored
     interval of the stress block (`conditions[cell]["pairs"]`), one panel per generator, rows grouped by pair and k,
     equivalence margins as in `explore_equivalence`.
   - (3) `explore_classes_mechanism` answer panel: total score C3 − C1 at k = 1 and k = 5 (mean over the generators'
     cells), same encoding as the retrieval and context panels; criteria stay in the table.
   - (5) new `explore_noise`: per pair the difference in the main run, in the re-rating (A2) and in the regeneration
     (A1) side by side with their intervals, margins marked.
3. New figures of the paid runs (ADR 0053), written by `--mode runs-analyse`:
   `explore_noise`, `explore_judge2` (left: pair differences per rater — human, judge 1, judge 2; right: RAG − K0
   per strategy per judge), `explore_c3tok` (C3tok − C1/C2/C3 with intervals, one panel per generator),
   `explore_embedding` (Recall@k over k, panel large | small, as `explore_recall_k`).

## Non-goals

- No change to any number, test statistic or table; only figures and the data they need. One additive JSON field:
  `robust_runs.noise[comparison].compared` (pair differences of the first run with intervals), needed for (5).
- No new colours: the validated palette of `config.FIGURE_COLORS`, controls grey/hatched.

## Constraints

- All parameters in `src/config.py`; deterministic, byte-identical PDFs on rerun.
- Ink flush with the page box (IU 6 pt to caption) stays; legends above panels get their own row, never on a title.
- Final size: 17 cm wide (heat/table-like figures may be narrower), Arial 9 pt.
- Each figure verified visually at final size (render, no overlap, no clipping, contrast >= 4.5:1 for digits on
  fills).

## Approaches

- A: patch each function in place, add new figure functions next to their tables (chosen: smallest change,
  follows the modules' structure).
- B: a shared figure module for all explore figures (rejected: large move, no gain for the thesis).

## Left to the builder

Exact offsets, heights and tick steps (as config keys), marker choice for the run comparison (filled/hollow).
