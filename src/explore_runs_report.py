"""Analysis and tables of the exploratory robustness runs (explorativ, ADR 0053).

No API: everything comes from the finished sets below `config.ROBUST_DIR` and the main run, read
by the checked loader `explore.load_runs`. `build_runs` computes every number once, the table
writer only formats it; a run that is missing (not finished, dropped by the preflight) stays
``None`` with a note and its cells are dashes, never estimated.

- A (noise): per comparison of two runs (`config.ROBUST_NOISE_COMPARISONS`, x minus y) and per
  strategy pair the change of the paired strategy difference, (a - b in x) minus (a - b in y),
  with the bootstrap interval over the questions (the headline: the noise band on the scale of
  the conclusion); per strategy the difference of the means; per answer the test-retest values
  (share of equal totals, mean absolute difference, Gwet's AC2 with ordinal weights).
- B (C3 token-matched): per generator C3 with as many tokens as C1 against C1, C2 and C3 at
  k = TOP_K of the same cell (criteria, totals, differences with interval, token check, per
  question group as the class analysis does).
- C (second judge): agreement of judge 2 with judge 1 and with the human rater per check and
  criterion (the rows of ``agreement_llm.tex``, `agreement.rows`) and the positive agreement
  per check (`explore_robust.judge_checks`); strategy means and differences per rater, each
  judge against the human per pair, H3 per question group and RAG against K0 per judge.
- E (smaller embedding): recall, hit and MRR over `EXPLORE_KS` and recall per token budget
  with `text-embedding-3-small`, Friedman per k with Holm, beside the large model's means.

Every interval is the exploratory one (`EXPLORE_TOST_LEVEL`, 90 %). Tables say "manuell",
"LLM", "Richter 1" and "Richter 2"; no table names a person or a blinded code.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

import agreement
import report_tables
from config import (
    AGREEMENT_BOOTSTRAP_REPS,
    AGREEMENT_CI_LEVEL,
    ANALYSIS_BOOTSTRAP_REPS,
    ANALYSIS_SEED,
    C3TOK_REFERENCE,
    C3TOK_STRATEGY,
    CONTROL_ANSWER_STRATEGIES,
    CONTROL_STRATEGIES,
    EMBED_SMALL_MODEL,
    EMBEDDING_MODEL,
    EXPLORE_CLASS_COMPARISONS,
    EXPLORE_CLASS_DIMENSIONS,
    EXPLORE_KS,
    EXPLORE_LEVEL_DECIMALS,
    EXPLORE_TOKEN_BUDGETS,
    EXPLORE_TOST_LEVEL,
    EXPLORE_TOST_MARGINS,
    FIGURE_EXPLORE_AXIS_DECIMALS,
    FIGURE_EXPLORE_FOREST_TOP_PAD,
    FIGURE_EXPLORE_LEGEND_COLUMNS,
    FIGURE_EXPLORE_LEGEND_LOC,
    FIGURE_EXPLORE_MARGIN_LABEL_ROOM,
    FIGURE_EXPLORE_PANEL_HEIGHT_CM,
    FIGURE_EXPLORE_REFERENCE_DASH,
    FIGURE_EXPLORE_REFERENCE_LABEL_OFFSET,
    FIGURE_EXPLORE_REFERENCE_WIDTH,
    FIGURE_EXPLORE_ROW_PAD,
    FIGURE_EXPLORE_ZERO_WIDTH,
    FIGURE_JUDGE2_WIDTHS,
    FIGURE_K0_TICK,
    FIGURE_MUTED,
    FIGURE_RATER_STYLES,
    FIGURE_RUN_STYLES,
    JUDGE2_MODEL,
    LLM_RATER_MODEL,
    ROBUST_CONTEXT_C3TOK,
    ROBUST_EMBED_METRICS,
    ROBUST_MAIN_RUN,
    ROBUST_NOISE_COMPARISONS,
    ROBUST_RUNS,
    RUBRIC_CRITERIA,
    RUBRIC_MAX_SCORE,
    STRATEGY_IDS,
    TOP_K,
)
from explore_classes import group_differences, levels, totals
from explore_report import (
    METRIC_LABELS,
    PAIRS,
    TOTAL_COLUMNS,
    _f,
    _four,
    _int_de,
    _line,
    _log_ticks,
    _margin,
    _mark_explorative,
    _pair_label,
    _two_level,
    _unit_axis,
    _w,
    diff_frame,
    diff_row,
    forest_height,
    forest_layout,
    forest_ticks,
    holm_family,
    pair_key,
    short_model,
)
from explore_retrieval import LABEL, Rankings, retrieval_block
from explore_robust import judge_checks, judge_strategy
from report_figures import CM, WIDTH, _de_axis, _save, _style
from report_tables import (
    CHECK_LABELS,
    CRITERION_LABELS,
    DASH,
    MINUS,
    cref,
    fmt_de,
    fmt_p,
    latex_table,
    level_label,
    model_name,
)
from scoring_rules import CHECKS
from stats import cluster_bootstrap_ci, friedman, gwet_ac, mean_diff_ci, ordinal_weights

(K0,) = CONTROL_ANSWER_STRATEGIES  # "K0"
EXPLORATIVE = "Explorativ, nicht vorab festgelegt"  # the runs' decision record
(K1,) = CONTROL_STRATEGIES  # "K1"
EMBED_STRATEGIES = [*STRATEGY_IDS, K1]
C3TOK = "C3tok"  # the block's key of C3 token-matched (never a strategy ID of a data file)
P_VALUES = "unkorrigiert; Holm je Familie in p_holm"
RUNS_TABLE_NAMES = [
    "explore_noise.tex", "explore_c3tok.tex", "explore_judge2.tex",
    "explore_judge2_strategy.tex", "explore_embedding.tex",
]  # fmt: skip
# the answer total is the mean of the criteria (0..RUBRIC_MAX_SCORE each): its levels are
# multiples of 1/len(RUBRIC_CRITERIA), coded 0..TOTAL_LEVELS-1 for Gwet's AC2
TOTAL_LEVELS = RUBRIC_MAX_SCORE * len(RUBRIC_CRITERIA) + 1
_GRID_TOLERANCE = 1e-6  # a total off the grid by more than this is refused (no rounding of data)
RUN_LABELS = {
    ROBUST_MAIN_RUN: "Hauptlauf",
    "repeat-rate": "Wiederholung der Bewertung",
    "repeat-gen": "Wiederholung der Generierung",
}
COMPARISON_LABELS = {  # the source of the noise each comparison measures
    ("repeat-rate", ROBUST_MAIN_RUN): "Nur Bewertung",
    ("repeat-gen", ROBUST_MAIN_RUN): "Generierung und Bewertung",
    ("repeat-gen", "repeat-rate"): "Nur Generierung",
}
RATERS = {"human": "manuell", "judge1": "Bewerter 1", "judge2": "Bewerter 2"}
AGREEMENTS = {  # (first, second) of agreement.pair: the second is the one compared
    "judge2_judge1": ("Bewerter 2", "Bewerter 1"),
    "judge2_human": ("Bewerter 2", "manuell"),
    "judge1_human": ("Bewerter 1", "manuell"),
}
DIMENSION_LABELS = {"type": "Typ", "difficulty": "Klasse"}
MISSING_RUN_NOTE = "fehlt oder ist nicht abgeschlossen, Werte leer"
MISSING_REFERENCE_NOTE = "Vergleichszelle fehlt, Werte leer"
EMBED_MISSING_NOTE = (
    f"E ({EMBED_SMALL_MODEL}): Rangliste fehlt, nur die Werte von {EMBEDDING_MODEL} stehen da"
)


def comparison_key(x: str, y: str) -> str:
    return f"{x}-vs-{y}"


def _ci(a: list[float], b: list[float]) -> dict:
    return mean_diff_ci(a, b, ANALYSIS_BOOTSTRAP_REPS, EXPLORE_TOST_LEVEL, ANALYSIS_SEED)


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _paired(scores: dict[str, dict]) -> list[str]:
    """Sorted questions with a value of every strategy C1-C3."""
    return sorted(set.intersection(*(set(scores.get(s, {})) for s in STRATEGY_IDS)))


# ---------------------------------------------------------------- A: noise


def total_level(total: float) -> int:
    """The total as its level 0..TOTAL_LEVELS-1; a value off the grid is refused."""
    scaled = total * len(RUBRIC_CRITERIA)
    level = round(scaled)
    if abs(scaled - level) > _GRID_TOLERANCE or not 0 <= level < TOTAL_LEVELS:
        raise ValueError(f"total {total} is no level of the rubric (0 to {RUBRIC_MAX_SCORE})")
    return level


def retest(x: dict[str, dict[str, float]], y: dict[str, dict[str, float]]) -> dict:
    """Per answer (question x strategy C1-C3 with a total in both runs): share of equal totals,
    mean absolute difference and Gwet's AC2 with ordinal weights over the total's levels, its
    interval a bootstrap over the questions (all answers of a question stay together)."""
    clusters: dict[str, list[tuple[int, int]]] = {}
    diffs = []
    for s in STRATEGY_IDS:
        for q in sorted(set(x.get(s, {})) & set(y.get(s, {}))):
            clusters.setdefault(q, []).append((total_level(x[s][q]), total_level(y[s][q])))
            diffs.append(abs(x[s][q] - y[s][q]))
    pairs = [p for q in sorted(clusters) for p in clusters[q]]
    weights = ordinal_weights(TOTAL_LEVELS)

    def ac2(sample: list[list[tuple[int, int]]]) -> float | None:
        return gwet_ac([p for cluster in sample for p in cluster], TOTAL_LEVELS, weights)

    ci = cluster_bootstrap_ci(
        [clusters[q] for q in sorted(clusters)],
        ac2,
        ANALYSIS_BOOTSTRAP_REPS,
        EXPLORE_TOST_LEVEL,
        ANALYSIS_SEED,
    )
    return {
        "n": len(pairs),
        "n_questions": len(clusters),
        "equal": sum(a == b for a, b in pairs) / len(pairs) if pairs else None,
        "mean_abs_diff": _mean(diffs),
        "ac2": gwet_ac(pairs, TOTAL_LEVELS, weights) if pairs else None,
        "ac2_ci": {"low": ci["low"], "high": ci["high"]},
    }


def noise(x: dict[str, dict[str, float]], y: dict[str, dict[str, float]]) -> dict | None:
    """Run x against run y (totals per strategy and question) on the questions both pair:
    per strategy pair a - b the change (a - b in x) minus (a - b in y) with its interval, per
    strategy x minus y, the main question of each: the pair's difference in y (``reference``),
    and the noise band = the largest |interval end| of the changes. None without such a
    question."""
    qids = sorted(set(_paired(x)) & set(_paired(y)))
    if not qids:
        return None
    pairs = {
        pair_key(a, b): _ci([x[a][q] - x[b][q] for q in qids], [y[a][q] - y[b][q] for q in qids])
        for a, b in PAIRS
    }
    band = max(max(abs(c["low"]), abs(c["high"])) for c in pairs.values())
    return {
        "n": len(qids),
        "pairs": pairs,
        "reference": {
            pair_key(a, b): _ci([y[a][q] for q in qids], [y[b][q] for q in qids]) for a, b in PAIRS
        },
        "compared": {
            pair_key(a, b): _ci([x[a][q] for q in qids], [x[b][q] for q in qids]) for a, b in PAIRS
        },
        "strategies": {
            s: _ci([x[s][q] for q in qids], [y[s][q] for q in qids]) for s in STRATEGY_IDS
        },
        "band": band,
        "within_margin": {str(m): band < m for m in EXPLORE_TOST_MARGINS},
        "retest": retest(x, y),
    }


def noise_block(runs: dict[str, dict | None]) -> dict:
    """`noise` for every comparison of `ROBUST_NOISE_COMPARISONS` (None where a run is missing);
    ``runs`` maps a run name (and ``ROBUST_MAIN_RUN``) to its totals or None."""
    out = {}
    for x, y in ROBUST_NOISE_COMPARISONS:
        values = (runs.get(x), runs.get(y))
        result = None if None in values else noise(*values)
        out[comparison_key(x, y)] = None if result is None else result | {"runs": [x, y]}
    return out


# ---------------------------------------------------------------- B: C3 token-matched


def c3tok(
    run: dict[str, dict[str, float]],
    reference: dict[str, dict[str, dict[str, float]]],
    context: list[dict] | None,
    groups: dict[str, dict[str, str]],
    tokens: dict[str, dict[str, int]] | None = None,
) -> dict | None:
    """C3 token-matched (``run``: question -> criterion -> value) against the cell
    ``reference`` (strategy -> question -> criterion -> value, C1-C3 at k = TOP_K) on the
    questions both have: means per criterion and total, C3 token-matched minus each strategy
    with its interval, the token check from ``context`` (rows of c3tok_context.csv) and, where
    given, ``tokens`` (strategy -> question -> top-TOP_K context tokens), and per question group
    C3 - C1 and C3 - C2 at k = TOP_K and token-matched (`explore_classes.group_differences`)."""
    qids = sorted(set(run) & set(_paired(reference)))
    if not qids:
        return None
    columns = {s: {q: reference[s][q] for q in qids} for s in STRATEGY_IDS}
    columns[C3TOK] = {q: run[q] for q in qids}
    means = {
        s: {c: _mean([rows[q][c] for q in qids]) for c in TOTAL_COLUMNS}
        for s, rows in columns.items()
    }
    total = {s: [rows[q]["total_score"] for q in qids] for s, rows in columns.items()}
    swapped = {s: columns[s] for s in STRATEGY_IDS} | {C3TOK_STRATEGY: columns[C3TOK]}
    cells = {f"k{TOP_K}": columns, C3TOK: swapped}
    return {
        "n": len(qids),
        "means": means,
        "pairs": {pair_key(C3TOK, s): _ci(total[C3TOK], total[s]) for s in STRATEGY_IDS},
        "tokens": _token_check(context, tokens, qids),
        "groups": group_differences(cells, groups, list(cells)),
    }


def _token_check(
    context: list[dict] | None, tokens: dict[str, dict[str, int]] | None, qids: list[str]
) -> dict:
    """Mean context tokens per strategy on ``qids`` (C1-C3 at TOP_K from ``tokens``, C3
    token-matched and its reference from c3tok_context.csv), the mean k of C3 token-matched and
    the mean absolute gap of its tokens to the reference's."""
    out: dict = {"tokens": {}, "chunks": {}}
    for s in STRATEGY_IDS:
        if tokens is not None and s in tokens:
            out["tokens"][s] = _mean([tokens[s][q] for q in qids if q in tokens[s]])
            out["chunks"][s] = TOP_K
    if context is not None:
        rows = [r for r in context if r["question_id"] in set(qids)]
        out["tokens"][C3TOK] = _mean([int(r["c3_tokens"]) for r in rows])
        out["chunks"][C3TOK] = _mean([int(r["k"]) for r in rows])
        out["reference"] = C3TOK_REFERENCE
        out["reference_tokens"] = _mean([int(r["c1_tokens"]) for r in rows])
        out["gap"] = _mean([abs(int(r["c3_tokens"]) - int(r["c1_tokens"])) for r in rows])
    return out


# ---------------------------------------------------------------- C: second judge


def _agreement(paired: list[dict] | None) -> dict | None:
    """The rows of ``agreement_llm.tex`` (`agreement.rows`) and the 2x2 tables with the positive
    agreement per check (`explore_robust.judge_checks`) of one pairing; None without it."""
    if not paired:
        return None
    return {
        "rows": agreement.rows(paired),
        "checks": judge_checks(paired),
        "n_answers": len(paired),
        "n_questions": len({p["question_id"] for p in paired}),
    }


def _strategy_view(cell: dict[str, dict[str, float]] | None) -> dict | None:
    """Means per strategy and differences per pair (interval) of one rater's totals."""
    if cell is None:
        return None
    qids = _paired(cell)
    if not qids:
        return None
    return {
        "n": len(qids),
        "means": {s: _mean([cell[s][q] for q in qids]) for s in STRATEGY_IDS},
        "pairs": {
            pair_key(a, b): _ci([cell[a][q] for q in qids], [cell[b][q] for q in qids])
            for a, b in PAIRS
        },
    }


def rag_minus_k0(cell: dict | None, k0: dict[str, dict[str, float]] | None) -> dict | None:
    """Per strategy RAG minus K0 on the four criteria both share (`explore_report._four`),
    paired over the questions with values of C1-C3 and K0, with its interval; K0's mean."""
    if cell is None or k0 is None:
        return None
    qids = sorted(set(_paired(cell)) & set(k0))
    if not qids:
        return None
    return {
        "n": len(qids),
        "k0_mean": _mean([_four(k0[q]) for q in qids]),
        "strategies": {
            s: _ci([_four(cell[s][q]) for q in qids], [_four(k0[q]) for q in qids])
            for s in STRATEGY_IDS
        },
    }


def judge2_block(inputs: dict) -> dict | None:
    """C: the second judge's run (`inputs["runs"]["judge2-main"]`) against judge 1 (the main
    run's LLM-only values) and the human rater; None without the run."""
    run = inputs["runs"].get("judge2-main")
    if run is None:
        return None
    main = inputs["main"]
    cells = {"human": main["human"], "judge1": main["llm"], "judge2": run["scores"]}
    tot = {r: None if c is None else totals(c) for r, c in cells.items()}
    groups = {d: inputs["groups"][d] for d in EXPLORE_CLASS_DIMENSIONS}
    present = {r: c for r, c in cells.items() if c is not None}
    return {
        "model": run.get("model", JUDGE2_MODEL),
        "agreement": {k: _agreement(inputs["paired"].get(k)) for k in AGREEMENTS},
        "strategy": {r: _strategy_view(t) for r, t in tot.items()},
        "judge_vs_human": {r: judge_strategy(tot["human"], tot[r]) for r in ("judge1", "judge2")},
        "groups": group_differences(present, groups, list(cells)),
        "k0": {
            "judge1": rag_minus_k0(cells["judge1"], main.get("k0")),
            "judge2": rag_minus_k0(cells["judge2"], run.get("control")),
        },
    }


# ---------------------------------------------------------------- E: smaller embedding


def _model_view(ranked: Rankings, wanted: dict, total: dict[str, int] | None) -> dict:
    block = retrieval_block(ranked, wanted, EXPLORE_KS, EXPLORE_TOKEN_BUDGETS, total)
    per_question = block.pop("per_question")
    curves = per_question["curves"]
    tests: dict = {}
    for m in ROBUST_EMBED_METRICS:
        tests[m] = {}
        for k in block["ks"]:
            res = friedman({s: curves[s][k][m] for s in STRATEGY_IDS})
            tests[m][k] = {"kendalls_w": res["kendalls_w"], "p": res.get("p"), "n": res["n"]}
    block["tests"] = tests
    block["holm"] = {
        "retrieval": holm_family([tests[m][k] for m in ROBUST_EMBED_METRICS for k in block["ks"]]),
        "budget": holm_family([block["friedman_budget"][b] for b in block["budgets"]]),
    }
    return block


def embedding_block(
    ranked_small: Rankings | None,
    wanted: dict[str, list[dict]],
    ranked_large: Rankings,
    total: dict[str, int] | None = None,
) -> dict:
    """E: retrieval with the smaller embedding. ``ranked_small`` maps (question, strategy) to
    the chunks of `EMBED_SMALL_MODEL`'s ranking (C1-C3 and K1, exact cosine search over every
    chunk, as `explore.rank_all` ranks the large model's vectors; None while the run is
    missing), ``ranked_large`` the main run's (`explore.load_inputs`), ``wanted`` the annotated
    sections per question, ``total`` the chunk count per strategy (guards the depth). Per model
    the means of `ROBUST_EMBED_METRICS` over `EXPLORE_KS` and the recall per token budget; for
    the small model Friedman over C1-C3 per metric and k, Holm over that family and over the
    budgets."""
    return {
        "small_model": EMBED_SMALL_MODEL,
        "large_model": EMBEDDING_MODEL,
        "small": None if ranked_small is None else _model_view(ranked_small, wanted, total),
        "large": _model_view(ranked_large, wanted, total),
    }


# ---------------------------------------------------------------- the block


def build_runs(inputs: dict) -> dict:
    """The ``robust_runs`` block of ``explore.json`` from `explore.load_runs`:

    ``main``: ``llm`` and ``human`` (strategy -> question -> criterion -> value; the main run's
    LLM-only values and the human rater's), ``k0`` (question -> criterion -> value, judge 1);
    ``runs``: run name -> None (missing) or {``scores`` (as ``main["llm"]``; C3 only for
    c3tok-*), ``control`` (K0 or None), ``context`` (rows of c3tok_context.csv or None),
    ``generator`` (model), ``reference`` (the cell C1-C3 at TOP_K of that generator or None)};
    ``paired``: name of `AGREEMENTS` -> `agreement.pair` list or None; ``groups``: dimension ->
    question -> level; ``tokens``: strategy -> question -> top-TOP_K context tokens (or None);
    ``embedding``: {``small``, ``large``, ``wanted``, ``total``} for `embedding_block`;
    ``sources`` and ``notes``. A missing run or reference is None here and in the block, with a
    note."""
    notes = list(inputs["notes"])
    runs = inputs["runs"]
    for name, run in runs.items():
        if run is None:
            notes.append(f"{name}: {MISSING_RUN_NOTE}")
    main_totals = None if inputs["main"]["llm"] is None else totals(inputs["main"]["llm"])
    noise_runs = {ROBUST_MAIN_RUN: main_totals} | {
        name: None if run is None else totals(run["scores"]) for name, run in runs.items()
    }
    groups = {d: inputs["groups"][d] for d in EXPLORE_CLASS_DIMENSIONS}
    b = {}
    for name in (n for n, r in ROBUST_RUNS.items() if r["context"] == ROBUST_CONTEXT_C3TOK):
        run = runs.get(name)
        if run is None:
            b[name] = None
            continue
        if run.get("reference") is None:
            notes.append(f"{name}: {MISSING_REFERENCE_NOTE}")
            b[name] = None
            continue
        result = c3tok(
            run["scores"][C3TOK_STRATEGY], run["reference"], run["context"], groups,
            inputs.get("tokens"),
        )  # fmt: skip
        b[name] = None if result is None else result | {"generator": run["generator"]}
    e = inputs["embedding"]
    if e.get("small") is None:
        notes.append(EMBED_MISSING_NOTE)
    return {
        "label": LABEL,
        "p_values": P_VALUES,
        "ci_level": EXPLORE_TOST_LEVEL,
        "judge": LLM_RATER_MODEL,
        "noise": noise_block(noise_runs),
        "c3tok": b,
        "judge2": judge2_block(inputs),
        "embedding": embedding_block(e.get("small"), e["wanted"], e["large"], e.get("total")),
        "groups": {d: {lv: len(q) for lv, q in levels(groups, d).items()} for d in groups},
        "sources": inputs.get("sources", {}),
        "notes": notes,
    }


# ---------------------------------------------------------------- tables


def _level() -> str:
    return fmt_de(100 * EXPLORE_TOST_LEVEL, EXPLORE_LEVEL_DECIMALS)


def _pair(a: str, b: str) -> str:
    return f"{a} {MINUS} {b}"


def _has_dash(rows: list) -> bool:
    """Whether a cell of the table shows the dash of a missing value (then the note explains it)."""
    return any(DASH in row for row in rows if isinstance(row, list))


def _with_ci(d: dict | None) -> str:
    """A difference with its interval in one cell; a dash without it."""
    if d is None:
        return DASH
    return f"{_f(d['mean_diff'])} [{_f(d['low'])}; {_f(d['high'])}]"


def _reps() -> str:
    return _int_de(ANALYSIS_BOOTSTRAP_REPS)


# ---------------------------------------------------------------- explore_noise.tex

NOISE_COLUMNS = 5


def _noise_rows(n: dict | None) -> list:
    rows: list = []
    for a, b in PAIRS:
        if n is None:
            rows.append([_pair(a, b), DASH, DASH, DASH, DASH])
            continue
        c, ref = n["pairs"][pair_key(a, b)], n["reference"][pair_key(a, b)]
        rows.append([_pair(a, b), _f(c["mean_diff"]), f"[{_f(c['low'])}; {_f(c['high'])}]",
                     _f(ref["mean_diff"]), str(c["n"])])  # fmt: skip
    for s in STRATEGY_IDS:
        if n is None:
            rows.append([s, DASH, DASH, "", DASH])
            continue
        c = n["strategies"][s]
        rows.append([s, _f(c["mean_diff"]), f"[{_f(c['low'])}; {_f(c['high'])}]", "", str(c["n"])])
    r = None if n is None else n["retest"]
    ac2 = DASH
    if r is not None and r["ac2"] is not None:
        ac2 = _f(r["ac2"])
    ci = DASH if r is None else f"[{_f(r['ac2_ci']['low'])}; {_f(r['ac2_ci']['high'])}]"
    count = DASH if r is None else str(r["n"])
    rows.append(["Gleicher Gesamtwert (Anteil)", DASH if r is None else _f(r["equal"]), "", "",
                 count])  # fmt: skip
    rows.append(["Mittlere absolute Differenz", DASH if r is None else _f(r["mean_abs_diff"]), "",
                 "", count])  # fmt: skip
    rows.append(["Gwets AC2", ac2, ci, "", count])
    return rows


def _noise_table(block: dict) -> str:
    rows: list = []
    for i, (x, y) in enumerate(ROBUST_NOISE_COMPARISONS):
        label = f"{COMPARISON_LABELS[(x, y)]}: {RUN_LABELS[x]} {MINUS} {RUN_LABELS[y]}"
        rows.append(report_tables._group(label, NOISE_COLUMNS, i == 0))
        rows += _noise_rows(block["noise"][comparison_key(x, y)])
    level = _level()
    margins = " und ".join(_margin(m) for m in EXPLORE_TOST_MARGINS)
    return latex_table(
        "explore_noise",
        "Rauschen bei Wiederholung von Bewertung und Generierung (explorativ)",
        ["Paar/Strategie", "Änderung", f"{level}-%-Intervall", "Bezug", "n"],
        rows,
        "l" + "r" * (NOISE_COLUMNS - 1),
        f"{EXPLORATIVE}. Nur Werte des LLM ({model_name(block['judge'])}), Skala 0 bis "
        f"{RUBRIC_MAX_SCORE}. Je Strategiepaar: Änderung der gepaarten Differenz zwischen den "
        "beiden Läufen, (erste minus zweite Strategie im ersten Lauf) minus (dieselbe Differenz "
        f"im zweiten Lauf), mit {level}-%-Bootstrap-Intervall über die Fragen ({_reps()} "
        "Wiederholungen). Das Intervall ist das Rauschband, zu lesen gegen den Bezug (die "
        "Strategie-Differenz im zweiten Lauf: Hauptlauf beziehungsweise Wiederholung der "
        f"Bewertung) und die Grenzen {margins}. Je Strategie: "
        "mittlerer Gesamtwert erster minus zweiter Lauf. Je Antwort (n: Antworten): Anteil "
        "gleicher Gesamtwerte, mittlere absolute Differenz und Gwets AC2 mit ordinalen Gewichten "
        "über die Stufen des Gesamtwerts, Intervall über die Fragen. Nur Bewertung: dieselben "
        "Antworten zweimal bewertet. Generierung und Bewertung: neue Antworten mit Prompt, "
        "Modell, Seed und Kontext des Hauptlaufs, neu bewertet. Nur Generierung: beide Läufe "
        "vom selben Bewerter zur selben Zeit bewertet."
        + (f" {DASH}: Lauf fehlt." if _has_dash(rows) else ""),
    )


# ---------------------------------------------------------------- explore_c3tok.tex

C3TOK_HEADS = [*STRATEGY_IDS, C3TOK]
C3TOK_COLUMNS = 1 + len(C3TOK_HEADS)
C3TOK_HEAD_LABELS = {
    **{s: s for s in STRATEGY_IDS},
    C3TOK_STRATEGY: f"{C3TOK_STRATEGY} (k = {TOP_K})",
    C3TOK: f"{C3TOK_STRATEGY} tokengleich",
}
CRITERION_ROWS = {**CRITERION_LABELS, "total_score": "Gesamtwert"}


def _group_rows(groups: dict, cells: list[str], comparisons) -> list:
    """One row per question group: per cell and comparison the mean difference (or a dash)."""
    rows = []
    for dimension in EXPLORE_CLASS_DIMENSIONS:
        for level, values in groups[dimension].items():
            row = [f"{DIMENSION_LABELS[dimension]} {level_label(dimension, level)} ({values['n']})"]
            for cell in cells:
                for a, b in comparisons:
                    v = values["comparisons"][pair_key(a, b)]["cells"].get(cell)
                    row.append(_f(v))
            rows.append(row)
    return rows


def _c3tok_rows(r: dict | None) -> list:
    if r is None:
        rows = [[label, *[DASH] * len(C3TOK_HEADS)] for label in CRITERION_ROWS.values()]
        rows.append(["Kontext-Tokens (Mittel)", *[DASH] * len(C3TOK_HEADS)])
        return rows
    rows = [
        [label, *(_f(r["means"][s][c]) for s in C3TOK_HEADS)] for c, label in CRITERION_ROWS.items()
    ]
    t = r["tokens"]
    rows.append(["Kontext-Tokens (Mittel)",
                 *(DASH if t["tokens"].get(s) is None else _int_de(round(t["tokens"][s]))
                   for s in C3TOK_HEADS)])  # fmt: skip
    rows.append(["Chunks im Kontext (Mittel)",
                 *(DASH if t["chunks"].get(s) is None else _f(t["chunks"][s])
                   for s in C3TOK_HEADS)])  # fmt: skip
    diffs = [r["pairs"][pair_key(C3TOK, s)] for s in STRATEGY_IDS]
    rows.append([f"{C3TOK_HEAD_LABELS[C3TOK]} minus Spalte", *(_f(d["mean_diff"]) for d in diffs),
                 ""])  # fmt: skip
    rows.append(
        [f"{_level()}-%-Intervall", *(f"[{_f(d['low'])}; {_f(d['high'])}]" for d in diffs), ""]
    )
    return rows


def _c3tok_table(block: dict) -> str:
    comparisons = EXPLORE_CLASS_COMPARISONS
    sub = _two_level(
        [("", 1), (f"k = {TOP_K}", len(comparisons)), (C3TOK_HEAD_LABELS[C3TOK], len(comparisons))],
        ["Fragegruppe (n)", *[_pair(a, b) for a, b in comparisons] * 2],
    )
    rows: list = []
    for i, (name, r) in enumerate(block["c3tok"].items()):
        model = ROBUST_RUNS[name]["generator"] if r is None else r["generator"]
        n = DASH if r is None else str(r["n"])
        rows.append(report_tables._group(f"{model_name(model)} (n = {n})", C3TOK_COLUMNS, i == 0))
        rows += _c3tok_rows(r)
        rows += [r"\addlinespace", sub]
        if r is None:
            rows += [
                [
                    f"{DIMENSION_LABELS[d]} {level_label(d, lv)} ({count})",
                    *[DASH] * (2 * len(comparisons)),
                ]
                for d, lvs in block["groups"].items()
                for lv, count in lvs.items()
            ]
        else:
            rows += _group_rows(r["groups"], [f"k{TOP_K}", C3TOK], comparisons)
    if not block["c3tok"]:
        rows.append(report_tables._group(f"{DASH}: kein Lauf", C3TOK_COLUMNS, True))
    level = _level()
    return latex_table(
        "explore_c3tok",
        "C3 mit so vielen Tokens wie C1 (explorativ)",
        ["Kriterium", *(C3TOK_HEAD_LABELS[s] for s in C3TOK_HEADS)],
        rows,
        "l" + "r" * (C3TOK_COLUMNS - 1),
        f"{EXPLORATIVE}. Nur Werte des LLM ({model_name(block['judge'])}), Mittel über die n "
        f"Fragen mit Werten aller Spalten (Skala 0 bis {RUBRIC_MAX_SCORE}). "
        f"{C3TOK_HEAD_LABELS[C3TOK]}: je Frage so viele C3-Chunks aus der vollständigen "
        f"Rangliste, dass ihre Tokens den Top-{TOP_K} von {C3TOK_REFERENCE} am nächsten kommen "
        "(bei Gleichstand weniger Chunks), neu erzeugt und bewertet. C1, C2 und "
        f"{C3TOK_HEAD_LABELS[C3TOK_STRATEGY]}: dieselbe Zelle bei k = {TOP_K} (Hauptlauf "
        "beziehungsweise Stresstest). Kontext-Tokens: Mittel der Tokens im Kontext, "
        f"{C3TOK_HEAD_LABELS[C3TOK]} aus dem protokollierten Kontext (Kontrolle des Abgleichs). "
        f"Differenz mit {level}-%-Bootstrap-Intervall über die Fragen ({_reps()} "
        "Wiederholungen). Je Fragegruppe (Typ und Konstruktionsklasse, n Fragen): mittlere "
        "Differenz bei k = "
        f"{TOP_K} und tokengleich, ohne Intervall und ohne p wie in "
        f"{cref('tab:explore_classes')}."
        + (f" {DASH}: Lauf oder Wert fehlt." if _has_dash(rows) else ""),
    )


# ---------------------------------------------------------------- explore_judge2.tex

JUDGE2_COLUMNS = 1 + 2 * len(AGREEMENTS)
AGREEMENT_SHORT = "PÜ"


# the rows of agreement.rows in their order: (group, label, measure)
AGREEMENT_UNITS = [
    *(
        (agreement.GROUP_CHECKS, c, "AC2" if c in agreement.ORDERED_CHECKS else "AC1")
        for c in CHECKS
    ),
    (agreement.GROUP_POINTS, agreement.POINTS_LABEL, "AC1"),
    *((agreement.GROUP_CRITERIA, c, "AC2") for c in RUBRIC_CRITERIA),
]


def _agreement_cells(a: dict | None, index: int, check: str | None) -> tuple[list, list]:
    """(AC, PÜ) of one row and its interval below; dashes without the pairing."""
    if a is None:
        return [DASH, DASH], ["", ""]
    row = a["rows"][index]
    ac = _f(row["ac"])
    ci = (
        ""
        if row["ac_ci"]["low"] is None
        else f"[{_f(row['ac_ci']['low'])}; {_f(row['ac_ci']['high'])}]"
    )
    if check is None:
        pa = ""
    elif check == "points":
        pa = _f(a["checks"]["points"]["positive_agreement"])
    else:
        pa = _f(a["checks"]["checks"][check]["positive_agreement"])
    return [ac, pa], [ci, ""]


def _judge2_table(block: dict) -> str:
    j = block["judge2"]
    agreements = {k: None if j is None else j["agreement"][k] for k in AGREEMENTS}
    header = _two_level(
        [("", 1), *((f"{first} und {second}", 2) for first, second in AGREEMENTS.values())],
        ["Merkmal", *(["AC", AGREEMENT_SHORT] * len(AGREEMENTS))],
    )
    rows: list = []
    for a in (a for a in agreements.values() if a is not None):  # rows as the table names them
        computed = [(r["group"], r["label"], r["measure"]) for r in a["rows"]]
        if computed != AGREEMENT_UNITS:
            raise ValueError(f"agreement rows {computed} differ from {AGREEMENT_UNITS}")
    group = None
    for index, (g, label, _measure) in enumerate(AGREEMENT_UNITS):  # measure: in the caption
        if g != group:
            group = g
            rows.append(report_tables._group(g, JUDGE2_COLUMNS, index == 0))
        name = CHECK_LABELS.get(label) or CRITERION_LABELS.get(label) or label
        check = (
            label if label in CHECK_LABELS else "points" if g == agreement.GROUP_POINTS else None
        )
        cells = [_agreement_cells(a, index, check) for a in agreements.values()]
        rows.append([name, *(c for value, _ in cells for c in value)])
        intervals = [c for _, ci in cells for c in ci]
        if any(intervals):  # no empty line under a row of dashes
            rows.append(["", *intervals])
    counts = ", ".join(
        f"{first} und {second}: {DASH if a is None else a['n_answers']} Antworten"
        for (first, second), a in zip(AGREEMENTS.values(), agreements.values(), strict=True)
    )
    model = JUDGE2_MODEL if j is None else j["model"]
    return latex_table(
        "explore_judge2",
        "Zweiter Bewerter: Abgleich je Merkmal (explorativ)",
        header,
        rows,
        "l" + "r" * (JUDGE2_COLUMNS - 1),
        f"{EXPLORATIVE}. Bewerter 1: {model_name(LLM_RATER_MODEL)} (Hauptlauf). Bewerter 2: "
        f"{model_name(model)}, dieselben Antworten, Regeln, Prüffragen und Kernpunkte. manuell: "
        f"die manuell bewerteten Antworten. {counts}. AC: Gwets AC1 für Ja/Nein-Prüffragen und "
        "Kernpunkte, AC2 mit ordinalen Gewichten für die dreistufigen Prüffragen und die "
        f"Kriterien, wie in {cref('tab:agreement_llm')}. Darunter das "
        f"{fmt_de(100 * AGREEMENT_CI_LEVEL, EXPLORE_LEVEL_DECIMALS)}-%-Intervall (Perzentil-"
        f"Bootstrap über die Fragen, {_int_de(AGREEMENT_BOOTSTRAP_REPS)} Wiederholungen). "
        f"{AGREEMENT_SHORT}: Positivübereinstimmung, der Anteil übereinstimmender Fälle am "
        "kritischen Ereignis der Prüffrage (ja, nicht voll belegt, Halluzination vorhanden, "
        f"Kernpunkt fehlt), ohne Ereignis bei beiden nicht definiert ({DASH}).",
    )


# ---------------------------------------------------------------- explore_judge2_strategy.tex

STRATEGY_COLUMNS = 1 + len(RATERS)


def _judge2_strategy_table(block: dict) -> str:
    j = block["judge2"]
    view = {r: None if j is None else j["strategy"][r] for r in RATERS}
    rows: list = [report_tables._group("Mittlerer Gesamtwert", STRATEGY_COLUMNS, True)]
    for s in STRATEGY_IDS:
        rows.append([s, *(DASH if v is None else _f(v["means"][s]) for v in view.values())])
    rows.append(["n (Fragen)", *(DASH if v is None else str(v["n"]) for v in view.values())])
    rows.append(report_tables._group("Differenz je Paar", STRATEGY_COLUMNS, False))
    for a, b in PAIRS:
        rows.append(
            [_pair(a, b),
             *(DASH if v is None else _with_ci(v["pairs"][pair_key(a, b)]) for v in view.values())]
        )  # fmt: skip
    rows.append(
        report_tables._group(f"Bewerter {MINUS} manuell je Paar (manuell bewertete Fragen)",
                             STRATEGY_COLUMNS, False)
    )  # fmt: skip
    for a, b in PAIRS:
        cells = [DASH]
        for r in ("judge1", "judge2"):
            effect = None if j is None else j["judge_vs_human"][r]
            cells.append(DASH if effect is None else _with_ci(effect["pairs"][pair_key(a, b)]))
        rows.append([_pair(a, b), *cells])
    rows.append(report_tables._group(f"RAG {MINUS} K0 (vier Kriterien)", STRATEGY_COLUMNS, False))
    k0 = {r: None if j is None else j["k0"][r] for r in ("judge1", "judge2")}
    for s in STRATEGY_IDS:
        rows.append(
            [_pair(s, K0), DASH,
             *(DASH if v is None else _with_ci(v["strategies"][s]) for v in k0.values())]
        )  # fmt: skip
    rows.append(
        [f"{K0} (Mittel)", DASH, *(DASH if v is None else _f(v["k0_mean"]) for v in k0.values())]
    )
    comparisons = " / ".join(_pair(a, b) for a, b in EXPLORE_CLASS_COMPARISONS)
    rows.append(report_tables._group(f"Je Fragegruppe: {comparisons}", STRATEGY_COLUMNS, False))
    for dimension, lvs in block["groups"].items():
        for lv, count in lvs.items():
            cells = []
            for r in RATERS:
                if j is None:
                    cells.append(DASH)
                    continue
                values = j["groups"][dimension][lv]["comparisons"]
                cells.append(" / ".join(
                    _f(values[pair_key(a, b)]["cells"].get(r)) for a, b in EXPLORE_CLASS_COMPARISONS
                ))  # fmt: skip
            rows.append(
                [f"{DIMENSION_LABELS[dimension]} {level_label(dimension, lv)} ({count})", *cells]
            )
    level = _level()
    model = JUDGE2_MODEL if j is None else j["model"]
    return latex_table(
        "explore_judge2_strategy",
        "Zweiter Bewerter: Strategien und Kontrolle K0 (explorativ)",
        ["Zeile", *RATERS.values()],
        rows,
        "l" + "r" * (STRATEGY_COLUMNS - 1),
        f"{EXPLORATIVE}. manuell: Gesamtwerte der manuell bewerteten Fragen. "
        f"Bewerter 1: LLM {model_name(LLM_RATER_MODEL)} (Hauptlauf). Bewerter 2: LLM "
        f"{model_name(model)} auf denselben Antworten (Skala 0 bis {RUBRIC_MAX_SCORE}). "
        f"Differenz: erste minus zweite Strategie mit {level}-%-Bootstrap-Intervall über die "
        f"Fragen ({_reps()} Wiederholungen). Bewerter {MINUS} manuell: Strategiedifferenz laut "
        "Bewerter minus dieselbe laut manueller Bewertung auf den manuell bewerteten Fragen. "
        "Positiv heißt, der Bewerter bewertet die erste Strategie günstiger. RAG "
        f"{MINUS} K0: Gesamtwert über die vier Kriterien, die K0 (Antwort ohne Retrieval) und "
        "C1 bis C3 teilen. Je Fragegruppe (n Fragen): mittlere Differenz, ohne Intervall und "
        f"ohne p wie in {cref('tab:explore_classes')}."
        + (f" {DASH}: Wert fehlt." if _has_dash(rows) else ""),
    )


# ---------------------------------------------------------------- explore_embedding.tex


def _embedding_table(block: dict) -> str:
    e = block["embedding"]
    small, large = e["small"], e["large"]
    n = len(EMBED_STRATEGIES)
    columns = 1 + n + 3 + len(STRATEGY_IDS)
    header = _two_level(
        [
            ("", 1),
            (model_name(e["small_model"]), n + 3),
            (model_name(e["large_model"]), len(STRATEGY_IDS)),
        ],
        ["k", *EMBED_STRATEGIES, "W", "p", "p (Holm)", *STRATEGY_IDS],
    )
    rows: list = []
    for i, m in enumerate(ROBUST_EMBED_METRICS):
        rows.append(report_tables._group(METRIC_LABELS[m], columns, i == 0))
        for k in EXPLORE_KS:
            label = f"{k} (Hauptlauf)" if k == TOP_K else str(k)
            if small is None:
                left = [DASH] * (n + 3)
            else:
                t = small["tests"][m][k]
                left = [*(_f(small["means"][s][k][m]) for s in EMBED_STRATEGIES), _w(t),
                        fmt_p(t["p"]), fmt_p(t["p_holm"])]  # fmt: skip
            rows.append([label, *left, *(_f(large["means"][s][k][m]) for s in STRATEGY_IDS)])
    rows.append(report_tables._group("Recall bei Budget (Tokens)", columns, False))
    for b in EXPLORE_TOKEN_BUDGETS:
        if small is None:
            left = [DASH] * (n + 3)
        else:
            t = small["friedman_budget"][b]
            left = [*(_f(small["budget"][s][b]) for s in EMBED_STRATEGIES), _w(t), fmt_p(t["p"]),
                    fmt_p(t["p_holm"])]  # fmt: skip
        rows.append([_int_de(b), *left, *(_f(large["budget"][s][b]) for s in STRATEGY_IDS)])
    holm = DASH if small is None else str(small["holm"]["retrieval"])
    holm_budget = DASH if small is None else str(small["holm"]["budget"])
    questions = large["n_questions"]
    return latex_table(
        "explore_embedding",
        "Retrieval mit einem kleineren Embedding-Modell (explorativ)",
        header,
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. Dieselben Chunks und {questions} Fragen, mit "
        f"{model_name(e['small_model'])} eingebettet. Exakte Kosinus-Suche über alle Chunks, "
        f"Hauptregel der Relevanz. Rechts die Mittel mit {model_name(e['large_model'])} "
        f"(Hauptlauf, wie in {cref('tab:explore_retrieval_k')}). @k: gemessen auf den ersten k "
        "abgerufenen Chunks. W: Kendalls W des "
        "Friedman-Tests über C1 bis C3, p unkorrigiert. p (Holm): Holm über die Familie der "
        f"{len(ROBUST_EMBED_METRICS)} Metriken mal {len(EXPLORE_KS)} k (testbar: {holm}) und "
        f"über die {len(EXPLORE_TOKEN_BUDGETS)} Budgets (testbar: {holm_budget}). Budget: nur "
        "ganze Chunks. K1 ist die Kontrolle."
        + (f" {DASH}: Lauf fehlt." if _has_dash(rows) else ""),
    )


def write_runs_tables(block: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = [_noise_table, _c3tok_table, _judge2_table, _judge2_strategy_table, _embedding_table]
    paths = []
    for name, build in zip(RUNS_TABLE_NAMES, builders, strict=True):
        path = out_dir / name
        path.write_text(build(block), encoding="utf-8")
        paths.append(path)
    return paths


# ---------------------------------------------------------------- figures (ADR 0054)

RUNS_FIGURE_NAMES = [
    "explore_noise.pdf", "explore_judge2.pdf", "explore_c3tok.pdf", "explore_embedding.pdf",
]  # fmt: skip
NOISE_ROWS = [  # (comparison, side, run): the main run, then each repetition
    ((("repeat-rate", ROBUST_MAIN_RUN)), "reference", ROBUST_MAIN_RUN),
    ((("repeat-rate", ROBUST_MAIN_RUN)), "compared", "repeat-rate"),
    ((("repeat-gen", ROBUST_MAIN_RUN)), "compared", "repeat-gen"),
]


def _fig_level(block: dict) -> str:
    return fmt_de(100 * block["ci_level"], EXPLORE_LEVEL_DECIMALS)


def noise_entry(block: dict, comparison: tuple, side: str, key: str) -> dict | None:
    """One row of `explore_noise`: ``side`` of ``comparison`` for the pair ``key``. The main
    run's difference (``reference``) is in every comparison against it (on the questions both
    runs pair; all 48 when both are complete), so a missing comparison falls back to the first
    available one; a repetition (``compared``) has no other source and stays None."""
    candidates = [comparison]
    if side == "reference":
        candidates += [c for c in ROBUST_NOISE_COMPARISONS if c[1] == comparison[1]]
    for c in candidates:
        result = block["noise"].get(comparison_key(*c))
        if result is not None:
            return result[side][key]
    return None


def _noise_figure(block: dict, path: Path) -> Path | None:
    """Per strategy pair the difference of the answer total in the main run, in the re-rating
    (A2) and in the regeneration (A1) side by side with their intervals: how far one difference
    moves between identical runs (Bland & Altman 1999: noise beside the effect)."""
    noise_block = block["noise"]
    if all(noise_block.get(comparison_key(*c)) is None for c, _, _ in NOISE_ROWS):
        return None
    run_labels = [RUN_LABELS[run] for _, _, run in NOISE_ROWS]
    groups = [(pair_label, run_labels) for pair_label in (_pair_label(a, b) for a, b in PAIRS)]
    ys, labels, bottom = forest_layout(groups)
    fig, ax = plt.subplots(figsize=(WIDTH, forest_height(len(ys), len(groups))))
    diff_frame(ax, -FIGURE_EXPLORE_ROW_PAD, bottom, _fig_level(block))
    value_ys = iter(y for y, (_, heading) in zip(ys, labels, strict=True) if not heading)
    for a, b in PAIRS:
        for comparison, side, run in NOISE_ROWS:
            entry = noise_entry(block, comparison, side, pair_key(a, b))
            diff_row(ax, next(value_ys), entry, FIGURE_RUN_STYLES[run], label=False)
    forest_ticks(ax, ys, labels)
    _mark_explorative(ax)
    return _save(fig, path)


def _judge2_figure(block: dict, path: Path) -> Path | None:
    """Left: per strategy pair the difference under the human rater (his 24 questions), judge 1
    and judge 2 (48); right: RAG minus K0 per strategy under both judges. Whether the pattern and
    the main result depend on the judge."""
    j = block["judge2"]
    if j is None:
        return None
    level = _fig_level(block)
    raters = [r for r in RATERS if j["strategy"].get(r)]
    groups = [(_pair_label(a, b), [_rater_label(j, r) for r in raters]) for a, b in PAIRS]
    ys, labels, bottom = forest_layout(groups)
    judges = [r for r in ("judge1", "judge2") if (j.get("k0") or {}).get(r)]
    k0_groups = [(s, [RATERS[r] for r in judges]) for s in STRATEGY_IDS]  # models: left
    k0_ys, k0_labels, k0_bottom = forest_layout(k0_groups)
    rows = max(len(ys), len(k0_ys))
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(WIDTH, forest_height(rows, len(groups))),
        gridspec_kw={"width_ratios": FIGURE_JUDGE2_WIDTHS},
    )  # fmt: skip
    diff_frame(left, -FIGURE_EXPLORE_ROW_PAD, bottom, level)
    value_ys = iter(y for y, (_, heading) in zip(ys, labels, strict=True) if not heading)
    for a, b in PAIRS:
        for r in raters:
            entry = j["strategy"][r]["pairs"].get(pair_key(a, b))
            diff_row(left, next(value_ys), entry, FIGURE_RATER_STYLES[r], label=False)
    forest_ticks(left, ys, labels)
    left.set_title("Strategiepaare", loc="left", fontsize=plt.rcParams["font.size"])
    # RAG minus K0: large and positive, so its own axis from 0 with the zero line at the edge
    right.axvline(0, color=FIGURE_MUTED, linewidth=FIGURE_EXPLORE_ZERO_WIDTH, zorder=1)
    right.set_xlim(0, RUBRIC_MAX_SCORE / 2)  # before the rows: diff_row marks what lies beyond
    value_ys = iter(y for y, (_, heading) in zip(k0_ys, k0_labels, strict=True) if not heading)
    for s in STRATEGY_IDS:
        for r in judges:
            diff_row(right, next(value_ys), j["k0"][r]["strategies"].get(s),
                     FIGURE_RATER_STYLES[r], label=False)  # fmt: skip
    right.xaxis.set_major_locator(MultipleLocator(FIGURE_K0_TICK))
    _de_axis(right.xaxis, FIGURE_EXPLORE_AXIS_DECIMALS)
    right.set_ylim(k0_bottom, -FIGURE_EXPLORE_ROW_PAD)
    right.set_xlabel(f"RAG {MINUS} K0 (Punkte)")  # one line: a second one breaks the IU gap
    right.tick_params(axis="y", length=0)
    right.spines["left"].set_visible(False)
    forest_ticks(right, k0_ys, k0_labels)
    right.set_title(f"RAG gegen K0 ({level}-%-Intervall)", loc="left",
                    fontsize=plt.rcParams["font.size"])  # fmt: skip
    _mark_explorative(left)  # the right title is long
    return _save(fig, path)


def _rater_label(j: dict, rater: str) -> str:
    """The rater with its model and number of questions, e.g. "Richter 2 (gpt-4.1, 48)"."""
    n = (j["strategy"].get(rater) or {}).get("n")
    model = {"judge1": LLM_RATER_MODEL, "judge2": JUDGE2_MODEL}.get(rater)
    inside = ", ".join(x for x in (short_model(model) if model else None,
                                   None if n is None else str(n)) if x)  # fmt: skip
    return f"{RATERS[rater]} ({inside})" if inside else RATERS[rater]


def _c3tok_figure(block: dict, path: Path) -> Path | None:
    """C3 token-matched minus C1, C2 and C3 at k = 5 with their intervals, one panel per
    generator, in the common frame of the difference figures."""
    runs = {n: r for n, r in block["c3tok"].items() if r is not None}
    if not runs:
        return None
    level = _fig_level(block)
    keys = [f"{C3TOK}-{s}" for s in STRATEGY_IDS]
    labels = [f"{C3TOK_STRATEGY} tokengleich {MINUS} {s}" for s in STRATEGY_IDS]
    height = FIGURE_EXPLORE_PANEL_HEIGHT_CM * CM
    fig, grid = plt.subplots(1, len(runs), sharey=True, figsize=(WIDTH, height), squeeze=False)
    bottom = len(keys) - FIGURE_EXPLORE_MARGIN_LABEL_ROOM
    for ax, run in zip(grid[0], runs.values(), strict=True):
        diff_frame(ax, -FIGURE_EXPLORE_FOREST_TOP_PAD, bottom, level)
        for y, key in enumerate(keys):
            diff_row(ax, y, run["pairs"].get(key))
        ax.set_title(short_model(run["generator"]), loc="left", fontsize=plt.rcParams["font.size"])
    grid[0][0].set_yticks(range(len(keys)), labels)
    _mark_explorative(grid[0][-1])
    return _save(fig, path)


def _embedding_figure(block: dict, path: Path) -> Path | None:
    """Recall@k over k per strategy (K1 dashed), one panel per embedding model, shared y axis,
    the main run's k marked: whether a weaker embedding separates the strategies."""
    e = block["embedding"]
    models = [(m, e[m], e[f"{m}_model"]) for m in ("large", "small") if e.get(m)]
    if not models:
        return None
    fig, grid = plt.subplots(1, len(models), sharey=True, squeeze=False)
    for ax, (_, view, model) in zip(grid[0], models, strict=True):
        ks = view["ks"]
        ax.axvline(TOP_K, color=FIGURE_MUTED, linewidth=FIGURE_EXPLORE_REFERENCE_WIDTH,
                   linestyle=FIGURE_EXPLORE_REFERENCE_DASH, zorder=1)  # fmt: skip
        ax.annotate(f"k = {TOP_K}", (TOP_K, 1.0), xytext=FIGURE_EXPLORE_REFERENCE_LABEL_OFFSET,
                    textcoords="offset points", ha="left", va="top",
                    color=FIGURE_MUTED)  # fmt: skip
        for s in EMBED_STRATEGIES:
            _line(ax, ks, [view["means"][s][k]["recall"] for k in ks], s)
        _log_ticks(ax, ks, [str(k) for k in ks])
        _unit_axis(ax)
        ax.set_xlabel("k (logarithmische Achse)")
        ax.set_title(model, loc="left", fontsize=plt.rcParams["font.size"])
    grid[0][0].set_ylabel("Recall@k (Mittelwert)")
    for ax in grid[0][1:]:
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
    grid[0][-1].legend(loc=FIGURE_EXPLORE_LEGEND_LOC, ncols=FIGURE_EXPLORE_LEGEND_COLUMNS)
    _mark_explorative(grid[0][-1])
    return _save(fig, path)


def write_runs_figures(block: dict, out_dir: Path, notes: list[str]) -> list[Path]:
    """The four figures of the robustness runs; one without any data is skipped with a note and
    its old PDF (from an earlier run into ``out_dir``) removed."""
    _style(notes)
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = [_noise_figure, _judge2_figure, _c3tok_figure, _embedding_figure]
    paths = []
    for name, build in zip(RUNS_FIGURE_NAMES, builders, strict=True):
        path = build(block, out_dir / name)
        if path is None:  # no stale PDF beside tables that report the data as missing
            (out_dir / name).unlink(missing_ok=True)
            notes.append(f"Abbildung {name.removesuffix('.pdf')} entfällt: keine Werte")
        else:
            paths.append(path)
    return paths
