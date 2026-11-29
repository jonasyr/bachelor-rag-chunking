"""Exploratory re-analysis of the main run (ADR 0052): numbers, LaTeX tables, PDF figures.

``build_reanalysis`` computes every number once (retrieval curves of ``explore_retrieval``,
equivalence, sensitivity and per-question views of ``explore_stats``); the table, figure and JSON
writers only format it. Everything here is exploratory and outside the pre-registered tests of
ADR 0044: every table and figure says "explorativ", p-values are uncorrected. Tables follow
``report_tables.latex_table`` (German, decimal comma), figures the style of ``report_figures``
(final size, Arial, class palette, controls grey and dashed, byte-reproducible PDFs).
"""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FixedLocator, MultipleLocator, NullLocator  # noqa: E402

import report_tables  # noqa: E402
from config import (  # noqa: E402
    ANALYSIS_ALPHA,
    CONTROL_STRATEGIES,
    EXPLORE_CASES,
    EXPLORE_KS,
    EXPLORE_LEVEL_DECIMALS,
    EXPLORE_PARAM_DECIMALS,
    EXPLORE_POWER,
    EXPLORE_TOKEN_BUDGETS,
    EXPLORE_TOST_LEVEL,
    EXPLORE_TOST_MARGINS,
    FIGURE_COLORS,
    FIGURE_CONTROL_DASH,
    FIGURE_EXPLORE_AXIS_DECIMALS,
    FIGURE_EXPLORE_BAR_EDGE_WIDTH,
    FIGURE_EXPLORE_BAR_HEIGHT,
    FIGURE_EXPLORE_DIFF_MARKER,
    FIGURE_EXPLORE_DIFF_PAD,
    FIGURE_EXPLORE_DIFF_TICK,
    FIGURE_EXPLORE_FOREST_TOP_PAD,
    FIGURE_EXPLORE_KNOCKOUT,
    FIGURE_EXPLORE_LEGEND_COLUMNS,
    FIGURE_EXPLORE_LEGEND_LOC,
    FIGURE_EXPLORE_LOG_PAD,
    FIGURE_EXPLORE_MARGIN_LABEL_GAP,
    FIGURE_EXPLORE_MARGIN_LABEL_ROOM,
    FIGURE_EXPLORE_MARKER_EDGE_WIDTH,
    FIGURE_EXPLORE_MIN_LABELLED_COUNT,
    FIGURE_EXPLORE_PANEL_HEIGHT_CM,
    FIGURE_EXPLORE_REFERENCE_DASH,
    FIGURE_EXPLORE_REFERENCE_LABEL_OFFSET,
    FIGURE_EXPLORE_REFERENCE_WIDTH,
    FIGURE_EXPLORE_ROW_PAD,
    FIGURE_EXPLORE_TOP_LEGEND_LOC,
    FIGURE_EXPLORE_TOP_LEGEND_PAD,
    FIGURE_EXPLORE_UNIT_TICK,
    FIGURE_EXPLORE_VALUE_LABEL_OFFSET,
    FIGURE_EXPLORE_VALUE_LABEL_PAD,
    FIGURE_EXPLORE_ZERO_WIDTH,
    FIGURE_GRID,
    FIGURE_INK,
    FIGURE_LINE_WIDTH,
    FIGURE_MARKER_SIZE,
    FIGURE_MARKERS,
    FIGURE_MUTED,
    RELEVANCE_MIN_OVERLAP,
    REPORT_DECIMALS,
    RUBRIC_MAX_SCORE,
    STRATEGY_IDS,
    TOP_K,
)
from explore_retrieval import LABEL, METRICS, Rankings, retrieval_block  # noqa: E402
from explore_stats import min_detectable_diff, paired, spread, tost, win_loss  # noqa: E402
from relevance import is_relevant  # noqa: E402
from report_figures import CM, WIDTH, _de_axis, _save, _style, _ygrid  # noqa: E402
from report_tables import DASH, MINUS, fmt_de, fmt_p, latex_table  # noqa: E402
from stats import friedman  # noqa: E402

(K1,) = CONTROL_STRATEGIES  # "K1"
STRATEGIES = [*STRATEGY_IDS, K1]
PAIRS = list(combinations(STRATEGY_IDS, 2))
TABLE_NAMES = [
    "explore_retrieval_k.tex", "explore_budget.tex", "explore_equivalence.tex",
    "explore_winloss.tex", "explore_cases.tex",
]  # fmt: skip
FIGURE_NAMES = [
    "explore_recall_k.pdf", "explore_budget.pdf", "explore_equivalence.pdf", "explore_winloss.pdf"
]  # fmt: skip
# score sets of the answers: the mixed set of the main analysis and the LLM-only cross-check
SCORE_SETS = {
    "hybrid": "Gemischter Satz (scores.csv)",
    "llm": "Nur Sprachmodell (llm_rater/scores.csv)",
}
SCORE_SET_SHORT = {"hybrid": "Gemischter Satz", "llm": "Nur Sprachmodell"}
METRIC_LABELS = {"recall": "Recall@k", "hit": "Hit@k", "reciprocal_rank": "MRR@k", "ndcg": "nDCG@k"}
EXPLORATIVE = "Explorativ, nicht vorregistriert (ADR 0052)"


def pair_key(a: str, b: str) -> str:
    return f"{a}-{b}"


# ---------------------------------------------------------------- computation


def first_relevant_rank(ranked: Rankings, wanted: dict[str, list[dict]]) -> dict:
    """Strategy -> question -> 1-based rank of the first relevant chunk (None if there is none),
    with the relevance rule of the main analysis."""
    result: dict[str, dict[str, int | None]] = {}
    for (qid, s), chunks in sorted(ranked.items()):
        rank = next(
            (
                i
                for i, c in enumerate(chunks, start=1)
                if is_relevant(c, wanted[qid], RELEVANCE_MIN_OVERLAP)
            ),
            None,
        )
        result.setdefault(s, {})[qid] = rank
    return result


def _answers(scores: dict[str, dict[str, float]]) -> dict:
    """TOST, minimum detectable difference and win/loss of every pair, on paired questions."""
    pairs = {}
    for a, b in PAIRS:
        x, y = paired(scores[a], scores[b])
        diffs = [u - v for u, v in zip(x, y, strict=True)]
        pairs[pair_key(a, b)] = {
            "tost": tost(x, y, EXPLORE_TOST_MARGINS, EXPLORE_TOST_LEVEL),
            "min_detectable": {
                "single": min_detectable_diff(diffs, EXPLORE_POWER, ANALYSIS_ALPHA),
                "bonferroni": min_detectable_diff(
                    diffs, EXPLORE_POWER, ANALYSIS_ALPHA, tests=len(PAIRS)
                ),
            },
            "win_loss": win_loss(x, y),
        }
    return {"label": LABEL, "pairs": pairs}


def _metric_tests(curves: dict) -> dict:
    """Friedman over C1-C3 per metric and k (retrieval_block tests recall only)."""
    out = {}
    for m in METRICS:
        out[m] = {}
        for k in next(iter(curves.values())):
            res = friedman({s: curves[s][k][m] for s in STRATEGY_IDS})
            out[m][k] = {"kendalls_w": res["kendalls_w"], "p": res.get("p"), "n": res["n"]}
    return out


def build_reanalysis(
    ranked: Rankings,
    wanted: dict[str, list[dict]],
    total: dict[str, int],
    score_sets: dict[str, dict[str, dict[str, float]] | None],
    notes: list[str] | None = None,
) -> dict:
    """The ``reanalysis`` block: retrieval curves and budgets (rankings over every chunk, so
    ``total`` guards the depth), first relevant rank, per score set TOST, sensitivity and
    win/loss, and the case questions of the mixed set (``config.EXPLORE_CASES``)."""
    notes = list(notes or [])
    block = retrieval_block(ranked, wanted, EXPLORE_KS, EXPLORE_TOKEN_BUDGETS, total)
    per_question = block.pop("per_question")
    curves = per_question["curves"]
    block["tests"] = _metric_tests(curves)
    qids = block["question_ids"]
    ranks = first_relevant_rank(ranked, wanted)
    answers = {}
    for name, scores in score_sets.items():
        if scores is None:
            notes.append(f"{SCORE_SET_SHORT[name]}: Werte fehlen, Gegenprobe entfällt")
            continue
        answers[name] = _answers(scores)
    cases = []
    first = next((score_sets[n] for n in SCORE_SETS if score_sets.get(n)), None)
    if first is not None:
        recall = {s: dict(zip(qids, curves[s][TOP_K]["recall"], strict=True)) for s in STRATEGY_IDS}
        cases = spread({s: first[s] for s in STRATEGY_IDS}, recall, EXPLORE_CASES)
        for row in cases:
            row["first_rank"] = {s: ranks[s][row["question_id"]] for s in STRATEGY_IDS}
    return {
        "label": LABEL,
        "retrieval": block,
        "first_rank": ranks,
        "answers": answers,
        "cases": cases,
        "cases_source": next((n for n in SCORE_SETS if score_sets.get(n)), None),
        "notes": notes,
    }


def write_json(block: dict, path: Path) -> None:
    """Set the ``reanalysis`` key of ``path`` (other blocks, e.g. ``stress``, stay)."""
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data["reanalysis"] = block
    report_tables.write_json(data, path)


# ---------------------------------------------------------------- tables


def _f(x: float | None) -> str:
    return DASH if x is None else fmt_de(x, REPORT_DECIMALS)


def _w(test: dict) -> str:
    return _f(test["kendalls_w"])


def _int_de(n: int) -> str:
    """An integer with the German thousands separator (1.000)."""
    return f"{n:,}".replace(",", ".")


def _retrieval_table(block: dict) -> str:
    r = block["retrieval"]
    columns = 3 + len(STRATEGIES)
    rows: list = []
    for i, m in enumerate(METRICS):
        rows.append(report_tables._group(METRIC_LABELS[m], columns, i == 0))
        for k in r["ks"]:
            test = r["tests"][m][k]
            label = f"{k} (Hauptlauf)" if k == TOP_K else str(k)
            rows.append(
                [label, *(_f(r["means"][s][k][m]) for s in STRATEGIES), _w(test), fmt_p(test["p"])]
            )
    return latex_table(
        "explore_retrieval_k",
        "Retrieval-Qualität über k je Strategie (explorativ)",
        ["k", *STRATEGIES, "W", "p"],
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. Mittelwerte über {r['n_questions']} Fragen, Hauptregel der Relevanz, "
        f"exakte Kosinus-Suche über alle Chunks; bei k = {TOP_K} dieselben Werte wie die "
        "Hauptauswertung. "
        "W: Kendalls W des Friedman-Tests über C1 bis C3, p unkorrigiert; K1 ist die Kontrolle.",
    )


def _budget_table(block: dict) -> str:
    r = block["retrieval"]
    rows = []
    for b in r["budgets"]:
        test = r["friedman_budget"][b]
        rows.append(
            [_int_de(b), *(_f(r["budget"][s][b]) for s in STRATEGIES), _w(test), fmt_p(test["p"])]
        )
    return latex_table(
        "explore_budget",
        "Recall bei festem Kontextbudget je Strategie (explorativ)",
        ["Budget (Tokens)", *STRATEGIES, "W", "p"],
        rows,
        "l" + "r" * (len(STRATEGIES) + 2),
        f"{EXPLORATIVE}. Chunks in Rangfolge, solange ihre Tokens zusammen höchstens das Budget "
        "ergeben; ist schon der erste Chunk größer, zählt kein Chunk. Mittelwerte über "
        f"{r['n_questions']} Fragen; W und p (unkorrigiert): Friedman über C1 bis C3.",
    )


def _ci(t: dict) -> str:
    return f"[{_f(t['low'])}; {_f(t['high'])}]"


def _yes(flag: bool) -> str:
    return "ja" if flag else "nein"


def _margin(m: float) -> str:
    return "±" + fmt_de(m, EXPLORE_PARAM_DECIMALS).rstrip("0").rstrip(",")


def _equivalence_table(block: dict) -> str:
    margins = EXPLORE_TOST_MARGINS
    columns = 4 + len(margins) + 2
    level = fmt_de(100 * EXPLORE_TOST_LEVEL, EXPLORE_LEVEL_DECIMALS)
    header = (
        rf"& & & \multicolumn{{{len(margins)}}}{{c}}{{Gleichwertig bei}} & "
        r"\multicolumn{2}{c}{MDE} & \\"
        "\n"
        rf"\cmidrule(lr){{4-{3 + len(margins)}}}\cmidrule(lr){{{4 + len(margins)}-"
        rf"{5 + len(margins)}}}"
        "\n"
        + " & ".join(
            report_tables.latex_escape(c)
            for c in [
                "Paar",
                "Differenz",
                f"{level}-%-KI",
                *map(_margin, margins),
                "einzeln",
                "Bonferroni",
                "n",
            ]
        )
        + r" \\"
    )
    rows: list = []
    for i, (name, answers) in enumerate(block["answers"].items()):
        rows.append(report_tables._group(SCORE_SETS[name], columns, i == 0))
        for a, b in PAIRS:
            p = answers["pairs"][pair_key(a, b)]
            t = p["tost"]
            rows.append(
                [
                    f"{a}–{b}",
                    _f(t["mean_diff"]),
                    _ci(t),
                    *(_yes(t["equivalent"][m]) for m in margins),
                    _f(p["min_detectable"]["single"]),
                    _f(p["min_detectable"]["bonferroni"]),
                    str(t["n"]),
                ]
            )
    power = fmt_de(EXPLORE_POWER, EXPLORE_PARAM_DECIMALS)
    alpha = fmt_de(ANALYSIS_ALPHA, EXPLORE_PARAM_DECIMALS)
    return latex_table(
        "explore_equivalence",
        "Gleichwertigkeitstest (TOST) des Gesamtwerts (explorativ)",
        header,
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. Differenz: Mittel der gepaarten Differenzen erste minus zweite Strategie "
        f"(Skala 0 bis {RUBRIC_MAX_SCORE}) mit {level}-%-Bootstrap-Intervall; gleichwertig, wenn "
        "das Intervall ganz innerhalb der Grenze liegt (zwei einseitige Tests bei α = "
        f"{alpha}; Grenzen nachträglich gewählt). MDE: kleinster nachweisbarer mittlerer "
        f"Unterschied bei Teststärke {power} und α = {alpha}, einzeln und mit Bonferroni über "
        f"{len(PAIRS)} Paare.",
    )


def _winloss_table(block: dict) -> str:
    columns = 5
    rows: list = []
    for i, (name, answers) in enumerate(block["answers"].items()):
        rows.append(report_tables._group(SCORE_SETS[name], columns, i == 0))
        for a, b in PAIRS:
            p = answers["pairs"][pair_key(a, b)]
            wl = p["win_loss"]
            rows.append(
                [
                    f"{a}–{b}",
                    str(wl["wins"]),
                    str(wl["ties"]),
                    str(wl["losses"]),
                    str(p["tost"]["n"]),
                ]
            )
    return latex_table(
        "explore_winloss",
        "Gewinne, Gleichstände und Verluste je Strategiepaar (explorativ)",
        ["Paar", "Erste besser", "Gleichstand", "Zweite besser", "n"],
        rows,
        "lrrrr",
        f"{EXPLORATIVE}. Zahl der Fragen, in denen die erste Strategie des Paars einen höheren, "
        "gleichen oder niedrigeren Gesamtwert hat.",
    )


def _cases_table(block: dict) -> str:
    n = len(STRATEGY_IDS)
    header = (
        rf"& & \multicolumn{{{n}}}{{c}}{{Gesamtwert}} & "
        rf"\multicolumn{{{n}}}{{c}}{{Rang erster relevanter Chunk}} \\"
        "\n"
        rf"\cmidrule(lr){{3-{2 + n}}}\cmidrule(lr){{{3 + n}-{2 + 2 * n}}}"
        "\n" + " & ".join(["Frage", "Spannweite", *STRATEGY_IDS, *STRATEGY_IDS]) + r" \\"
    )
    rows = [
        [
            c["question_id"],
            _f(c["range"]),
            *(_f(c["scores"][s]) for s in STRATEGY_IDS),
            *(
                DASH if c["first_rank"][s] is None else str(c["first_rank"][s])
                for s in STRATEGY_IDS
            ),
        ]
        for c in block["cases"]
    ]
    source = SCORE_SETS.get(block["cases_source"], DASH)
    return latex_table(
        "explore_cases",
        "Fallbeispiele mit der größten Spannweite des Gesamtwerts (explorativ)",
        header,
        rows,
        "l" + "r" * (1 + 2 * n),
        f"{EXPLORATIVE}. Die {len(rows)} Fragen mit der größten Spannweite (Maximum minus "
        f"Minimum) des Gesamtwerts über C1 bis C3, Werte aus: {source}; bei gleicher Spannweite "
        "nach Frage-ID. Rang: Position des ersten relevanten Chunks in der vollständigen "
        f"Rangliste (Hauptregel der Relevanz); Ränge über {TOP_K} lagen nicht im Kontext der "
        "Antwort.",
    )


def write_tables(block: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = [_retrieval_table, _budget_table, _equivalence_table, _winloss_table, _cases_table]
    paths = []
    for name, build in zip(TABLE_NAMES, builders, strict=True):
        path = out_dir / name
        path.write_text(build(block), encoding="utf-8")
        paths.append(path)
    return paths


# ---------------------------------------------------------------- figures


def _line(ax, xs: list, ys: list, key: str) -> None:
    """A strategy's curve: C1-C3 solid with their marker, the control K1 grey and dashed."""
    style = {"color": FIGURE_COLORS[key], "linewidth": FIGURE_LINE_WIDTH, "label": key, "zorder": 3}
    if key == K1:
        style |= {"linestyle": FIGURE_CONTROL_DASH, "label": "K1 (Kontrolle)", "zorder": 2}
    else:
        style |= {
            "marker": FIGURE_MARKERS[key], "markersize": FIGURE_MARKER_SIZE,
            "markeredgecolor": FIGURE_EXPLORE_KNOCKOUT,
            "markeredgewidth": FIGURE_EXPLORE_MARKER_EDGE_WIDTH,
        }  # fmt: skip
    ax.plot(xs, ys, **style)


def _log_ticks(ax, values: list, labels: list[str]) -> None:
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(values))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticks(values, labels)
    ax.set_xlim(values[0] / FIGURE_EXPLORE_LOG_PAD, values[-1] * FIGURE_EXPLORE_LOG_PAD)


def _mark_explorative(ax) -> None:
    """The word "explorativ" above the top right of a panel: never mistaken for the main run."""
    ax.set_title("explorativ", loc="right", fontsize=plt.rcParams["font.size"], color=FIGURE_MUTED)


def _unit_axis(ax) -> None:
    ax.set_ylim(0, 1.0)
    ax.yaxis.set_major_locator(MultipleLocator(FIGURE_EXPLORE_UNIT_TICK))
    _de_axis(ax.yaxis, FIGURE_EXPLORE_AXIS_DECIMALS)
    _ygrid(ax)


def _recall_k(block: dict, path: Path) -> Path:
    """Mean Recall@k over k per strategy, log scale (the small k are where they differ), the
    main run's k marked."""
    r = block["retrieval"]
    ks = r["ks"]
    fig, ax = plt.subplots()
    ax.axvline(
        TOP_K, color=FIGURE_MUTED, linewidth=FIGURE_EXPLORE_REFERENCE_WIDTH,
        linestyle=FIGURE_EXPLORE_REFERENCE_DASH, zorder=1,
    )  # fmt: skip
    ax.annotate(
        f"k = {TOP_K} (Hauptlauf)", (TOP_K, 1.0), xytext=FIGURE_EXPLORE_REFERENCE_LABEL_OFFSET,
        textcoords="offset points", ha="left", va="top", color=FIGURE_MUTED,
    )  # fmt: skip
    for s in STRATEGIES:
        _line(ax, ks, [r["means"][s][k]["recall"] for k in ks], s)
    _log_ticks(ax, ks, [str(k) for k in ks])
    _unit_axis(ax)
    ax.set_xlabel("k (Zahl der abgerufenen Chunks, logarithmische Achse)")
    ax.set_ylabel("Recall@k (Mittelwert)")
    _mark_explorative(ax)
    ax.legend(loc=FIGURE_EXPLORE_LEGEND_LOC, ncols=FIGURE_EXPLORE_LEGEND_COLUMNS)
    return _save(fig, path)


def _budget(block: dict, path: Path) -> Path:
    """Mean recall within a fixed context budget per strategy, log scale."""
    r = block["retrieval"]
    budgets = r["budgets"]
    fig, ax = plt.subplots()
    for s in STRATEGIES:
        _line(ax, budgets, [r["budget"][s][b] for b in budgets], s)
    _log_ticks(ax, budgets, [_int_de(b) for b in budgets])
    _unit_axis(ax)
    ax.set_xlabel("Kontextbudget (Tokens, logarithmische Achse)")
    ax.set_ylabel("Recall bei Budget (Mittelwert)")
    _mark_explorative(ax)
    ax.legend(loc=FIGURE_EXPLORE_LEGEND_LOC, ncols=FIGURE_EXPLORE_LEGEND_COLUMNS)
    return _save(fig, path)


def _pair_label(a: str, b: str) -> str:
    return f"{a} {MINUS} {b}"


def _equivalence(block: dict, path: Path) -> Path:
    """Forest plot: mean paired difference with its TOST interval per pair, inner margin as a
    band, outer margin dotted, both labelled directly; one panel per score set, side by side."""
    sets = list(block["answers"])
    inner, outer = min(EXPLORE_TOST_MARGINS), max(EXPLORE_TOST_MARGINS)
    level = fmt_de(100 * EXPLORE_TOST_LEVEL, EXPLORE_LEVEL_DECIMALS)
    height = FIGURE_EXPLORE_PANEL_HEIGHT_CM * CM
    fig, axes = plt.subplots(1, len(sets), sharey=True, figsize=(WIDTH, height), squeeze=False)
    limit = outer + FIGURE_EXPLORE_DIFF_PAD
    bottom = len(PAIRS) - FIGURE_EXPLORE_MARGIN_LABEL_ROOM  # room for the margin labels
    gap, rise = FIGURE_EXPLORE_MARGIN_LABEL_GAP
    for ax, name in zip(axes[0], sets, strict=True):
        ax.axvspan(-inner, inner, color=FIGURE_GRID, linewidth=0, zorder=0)
        for m in (-outer, outer):
            ax.axvline(m, color=FIGURE_MUTED, linewidth=FIGURE_EXPLORE_REFERENCE_WIDTH,
                       linestyle=FIGURE_EXPLORE_REFERENCE_DASH, zorder=1)  # fmt: skip
        ax.axvline(0, color=FIGURE_MUTED, linewidth=FIGURE_EXPLORE_ZERO_WIDTH, zorder=1)
        ax.text(inner - gap, bottom - rise, f"Grenze {_margin(inner)}", ha="right",
                va="bottom", color=FIGURE_MUTED)  # fmt: skip
        ax.text(outer + gap, bottom - rise, _margin(outer), ha="left", va="bottom",
                color=FIGURE_MUTED)  # fmt: skip
        for y, (a, b) in enumerate(PAIRS):
            t = block["answers"][name]["pairs"][pair_key(a, b)]["tost"]
            ax.plot([t["low"], t["high"]], [y, y], color=FIGURE_INK, linewidth=FIGURE_LINE_WIDTH,
                    solid_capstyle="butt", zorder=3)  # fmt: skip
            ax.plot([t["mean_diff"]], [y], marker=FIGURE_EXPLORE_DIFF_MARKER,
                    markersize=FIGURE_MARKER_SIZE, color=FIGURE_INK,
                    markeredgecolor=FIGURE_EXPLORE_KNOCKOUT,
                    markeredgewidth=FIGURE_EXPLORE_MARKER_EDGE_WIDTH, zorder=4)  # fmt: skip
            # the label box in the band's colour keeps the zero line from crossing the digits
            ax.annotate(
                f"{_f(t['mean_diff'])} [{_f(t['low'])}; {_f(t['high'])}]",
                (t["mean_diff"], y),
                xytext=FIGURE_EXPLORE_VALUE_LABEL_OFFSET,
                textcoords="offset points",
                ha="center",
                va="bottom",
                bbox={
                    "boxstyle": f"square,pad={FIGURE_EXPLORE_VALUE_LABEL_PAD}",
                    "facecolor": FIGURE_GRID,
                    "edgecolor": "none",
                },
            )
        ax.set_xlim(-limit, limit)
        ax.xaxis.set_major_locator(MultipleLocator(FIGURE_EXPLORE_DIFF_TICK))
        _de_axis(ax.xaxis, FIGURE_EXPLORE_AXIS_DECIMALS)
        ax.set_ylim(bottom, -FIGURE_EXPLORE_FOREST_TOP_PAD)
        ax.set_title(SCORE_SET_SHORT[name], loc="left", fontsize=plt.rcParams["font.size"])
        ax.set_xlabel(f"Differenz mit {level}-%-Intervall (Punkte)")
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)  # the pairs are categories, the zero line anchors
    axes[0][0].set_yticks(range(len(PAIRS)), [_pair_label(a, b) for a, b in PAIRS])
    _mark_explorative(axes[0][-1])
    return _save(fig, path)


def _winloss(block: dict, path: Path) -> Path:
    """Per pair a stacked bar: questions the first strategy wins (its colour), ties (grey),
    questions the second wins (its colour); counts in the segments; one panel per score set.
    The legend sits outside above the panels, so it never meets their titles, and flush with the
    top edge (no white band between caption and figure, IU 6 pt)."""
    sets = list(block["answers"])
    height = FIGURE_EXPLORE_PANEL_HEIGHT_CM * CM
    fig, grid = plt.subplots(1, len(sets), sharey=True, figsize=(WIDTH, height), squeeze=False)
    axes = list(grid[0])
    for ax, name in zip(axes, sets, strict=True):
        n_max = 0
        for y, (a, b) in enumerate(PAIRS):
            p = block["answers"][name]["pairs"][pair_key(a, b)]
            wl = p["win_loss"]
            n_max = max(n_max, p["tost"]["n"])
            left = 0
            for count, color, ink in (
                (wl["wins"], FIGURE_COLORS[a], FIGURE_EXPLORE_KNOCKOUT),
                (wl["ties"], FIGURE_GRID, FIGURE_INK),
                (wl["losses"], FIGURE_COLORS[b], FIGURE_EXPLORE_KNOCKOUT),
            ):
                ax.barh(y, count, left=left, height=FIGURE_EXPLORE_BAR_HEIGHT, color=color,
                        edgecolor=FIGURE_EXPLORE_KNOCKOUT,
                        linewidth=FIGURE_EXPLORE_BAR_EDGE_WIDTH)  # fmt: skip
                if count >= FIGURE_EXPLORE_MIN_LABELLED_COUNT:  # narrower: no room for a digit
                    ax.text(left + count / 2, y, str(count), ha="center", va="center", color=ink)
                left += count
        ax.set_xlim(0, n_max)
        ax.set_ylim(len(PAIRS) - FIGURE_EXPLORE_ROW_PAD, -FIGURE_EXPLORE_ROW_PAD)
        ax.xaxis.get_major_locator().set_params(integer=True)
        ax.set_title(SCORE_SET_SHORT[name], loc="left", fontsize=plt.rcParams["font.size"])
        ax.set_xlabel("Zahl der Fragen")
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
    axes[0].set_yticks(range(len(PAIRS)), [f"{a} gegen {b}" for a, b in PAIRS])
    for ax in axes[1:]:
        ax.tick_params(axis="y", labelleft=False)
    _mark_explorative(axes[-1])
    handles = [Patch(color=FIGURE_COLORS[s], label=f"{s} besser") for s in STRATEGY_IDS]
    handles.append(Patch(color=FIGURE_GRID, label="Gleichstand"))
    fig.legend(handles=handles, loc=FIGURE_EXPLORE_TOP_LEGEND_LOC, ncols=len(handles),
               borderaxespad=FIGURE_EXPLORE_TOP_LEGEND_PAD,
               borderpad=FIGURE_EXPLORE_TOP_LEGEND_PAD)  # fmt: skip
    return _save(fig, path)


def write_figures(block: dict, out_dir: Path, notes: list[str]) -> list[Path]:
    _style(notes)
    out_dir.mkdir(parents=True, exist_ok=True)
    recall_k, budget, equivalence, winloss = (out_dir / name for name in FIGURE_NAMES)
    paths = [_recall_k(block, recall_k), _budget(block, budget)]
    if block["answers"]:
        paths += [_equivalence(block, equivalence), _winloss(block, winloss)]
    else:
        notes.append("Abbildungen explore_equivalence/explore_winloss entfallen: keine Werte")
    return paths
