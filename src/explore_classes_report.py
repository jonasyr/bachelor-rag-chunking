"""LaTeX tables and PDF figures of the question-class analysis (explorativ, ADR 0052, addendum
30.11.2026).

Formats the ``classes`` block of `explore_classes.build_classes`; computes nothing new. Tables
follow `report_tables.latex_table` and the exploratory tables of `explore_report` (German numbers,
"explorativ" in title and source line); every source line says the groups were analysed after
seeing the data, and no table or figure shows a p-value per group (ADR 0044).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

import report_tables  # noqa: E402
from config import (  # noqa: E402
    ANALYSIS_BOOTSTRAP_REPS,
    EXPLORE_CLASS_COMPARISONS,
    EXPLORE_CLASS_JUDGE_DECIMALS,
    EXPLORE_CLASS_PERMUTATIONS,
    EXPLORE_CLASS_RECALL_KS,
    EXPLORE_CLASS_TOKEN_KS,
    EXPLORE_LEVEL_DECIMALS,
    FIGURE_CLASSES_AXIS_DECIMALS,
    FIGURE_CLASSES_CELL_DECIMALS,
    FIGURE_CLASSES_COLORBAR,
    FIGURE_CLASSES_DODGE,
    FIGURE_CLASSES_GENERATOR_GAP,
    FIGURE_CLASSES_HEAT_BASE_CM,
    FIGURE_CLASSES_HEAT_LIMIT,
    FIGURE_CLASSES_HEAT_MIDDLE,
    FIGURE_CLASSES_HEAT_ROW_CM,
    FIGURE_CLASSES_HEAT_TICK,
    FIGURE_CLASSES_K_STYLE,
    FIGURE_CLASSES_MECH_BASE_CM,
    FIGURE_CLASSES_MECH_BINS,
    FIGURE_CLASSES_MECH_KS,
    FIGURE_CLASSES_MECH_MARKER_SIZE,
    FIGURE_CLASSES_MECH_PAD,
    FIGURE_CLASSES_MECH_ROW_CM,
    FIGURE_COLORS,
    FIGURE_EXPLORE_AXIS_DECIMALS,
    FIGURE_EXPLORE_KNOCKOUT,
    FIGURE_EXPLORE_MARKER_EDGE_WIDTH,
    FIGURE_EXPLORE_TOP_LEGEND_LOC,
    FIGURE_EXPLORE_TOP_LEGEND_PAD,
    FIGURE_EXPLORE_ZERO_WIDTH,
    FIGURE_GRID,
    FIGURE_MUTED,
    FIGURE_STRESS_CELL_GAP,
    FIGURE_STRESS_NO_LINE,
    LLM_RATER_MODEL,
    REPORT_CLASSES_LABEL_WIDTH_CM,
    RUBRIC_CRITERIA,
    RUBRIC_MAX_SCORE,
    STRATEGY_IDS,
    TOP_K,
)
from explore_report import (  # noqa: E402
    EXPLORATIVE,
    MISSING_MARK,
    _cell_name,
    _ci,
    _f,
    _int_de,
    _mark_explorative,
    _two_level,
    pair_key,
    short_model,  # noqa: E402
)
from report_figures import CM, WIDTH, _de_axis, _save, _style  # noqa: E402
from report_figures import contrast as _contrast  # noqa: E402,F401  (tests)
from report_figures import digit_color as _digit_color  # noqa: E402
from report_tables import (  # noqa: E402
    CRITERION_LABELS,
    DASH,
    MINUS,
    fmt_de,
    fmt_p,
    latex_table,
    model_name,
)

CLASSES_TABLE_NAMES = [
    "explore_classes.tex", "explore_classes_retrieval.tex", "explore_classes_criteria.tex",
    "explore_router.tex",
]  # fmt: skip
# column heads of the criteria table: the full names (CRITERION_LABELS) overflow the page, so
# the source line spells each abbreviation out
CRITERION_SHORT = {
    "correctness": "Korr.", "completeness": "Vollst.", "groundedness": "Quell.",
    "no_hallucination": "Halluz.", "clarity": "Verst.",
}  # fmt: skip
DIMENSION_LABELS = {"type": "Fragetyp", "difficulty": "Konstruktionsklasse"}
POST_HOC = "Gruppen nach Sicht der Daten ausgewertet, Richtung vorab in H3"
MIXED = "mixed"  # key of the mixed set in the router blocks


def _level(block: dict) -> str:
    return fmt_de(100 * block["ci_level"], EXPLORE_LEVEL_DECIMALS)


def _comparison(a: str, b: str) -> str:
    return f"{a} {MINUS} {b}"


def _main_cell() -> str:
    """The main cell: the answer model at the main run's k (as `load_stress` resolves it)."""
    return _cell_name("luna", TOP_K)


def _rows_by_level(block: dict, columns: int, row) -> list:
    """Group heading per dimension ("Fragetyp", "Konstruktionsklasse"), then ``row(d, level)``'s
    rows per level in the block's (alphabetical) order."""
    rows: list = []
    for i, (dimension, levels) in enumerate(block["groups"].items()):
        rows.append(report_tables._group(DIMENSION_LABELS[dimension], columns, i == 0))
        for level in levels:
            rows += row(dimension, level)
    return rows


# ---------------------------------------------------------------- explore_classes.tex


def _diff(ci: dict | None) -> str:
    return DASH if ci is None else _f(ci["mean_diff"])


def _interval(ci: dict | None) -> str:
    return DASH if ci is None or ci["mean_diff"] is None else _ci(ci)


def _counts(c: dict) -> str:
    return f"{c['ahead']}/{c['behind']} (von {c['available']})"


def _global_tests(block: dict) -> str:
    """The four global tests as text: H, epsilon^2, p and p (Holm), or "nicht testbar"."""
    parts = []
    for dimension in block["groups"]:
        for a, b in EXPLORE_CLASS_COMPARISONS:
            r = block["interaction"][f"{dimension}/{pair_key(a, b)}"]
            name = f"{DIMENSION_LABELS[dimension]}, {_comparison(a, b)}"
            if not r["testable"]:
                parts.append(f"{name}: nicht testbar")
                continue
            parts.append(
                f"{name}: H = {_f(r['h'])}, ε² = {_f(r['epsilon_sq'])}, p = {fmt_p(r['p'])}, "
                f"p (Holm) = {fmt_p(r['p_holm'])}"
            )
    return ". ".join(parts)


def _judge_effect(block: dict) -> str:
    """The judge effect of the block as a sentence of the source line (empty without it)."""
    effect = block["judge_effect"]
    if effect is None:
        return ""

    def num(x: float) -> str:
        text = fmt_de(x, EXPLORE_CLASS_JUDGE_DECIMALS)
        return f"+{text}" if round(x, EXPLORE_CLASS_JUDGE_DECIMALS) > 0 else text

    def bound(x: float) -> str:
        return fmt_de(x, EXPLORE_CLASS_JUDGE_DECIMALS)

    level = _level(block)
    parts = []
    for a, b in EXPLORE_CLASS_COMPARISONS:
        e = effect[pair_key(a, b)]
        parts.append(
            f"{_comparison(a, b)} {num(e['mean_diff'])} Punkte ({level}-%-Bootstrap-Intervall "
            f"[{bound(e['low'])}; {bound(e['high'])}], n = {e['n']})"
        )
    return (
        "Bewertereffekt auf den manuell bewerteten Fragen (Differenz laut LLM minus laut "
        f"manueller Bewertung): {' und '.join(parts)}. Ein positiver Wert heißt, ein Teil "
        "eines Vorsprungs von C3 in den Zellen des LLM kann vom Bewerter kommen, daher der "
        "gemischte Satz als Referenz. "
    )


def _classes_table(block: dict) -> str:
    per = 3  # main cell, mixed set, ahead/behind
    columns = 1 + per * len(EXPLORE_CLASS_COMPARISONS)
    header = _two_level(
        [("", 1), *((_comparison(a, b), per) for a, b in EXPLORE_CLASS_COMPARISONS)],
        ["Gruppe", *["Hauptzelle", "Gemischt", "vorn/hinten"] * len(EXPLORE_CLASS_COMPARISONS)],
    )

    def row(dimension: str, level: str) -> list:
        # n sits below the level, on the interval row: a column of its own overflowed the page
        d = block["differences"][dimension][level]
        values, intervals = [report_tables.level_label(dimension, level)], [f"n = {d['n']}"]
        for a, b in EXPLORE_CLASS_COMPARISONS:
            key = pair_key(a, b)
            main = block["main_ci"][dimension][level][key]
            mixed = block["mixed_ci"][dimension][level][key]
            values += [_diff(main), _diff(mixed), _counts(d["comparisons"][key])]
            intervals += [_interval(main), _interval(mixed), ""]
        return [values, intervals]

    level = _level(block)
    cells = len(block["cells"])
    return latex_table(
        "explore_classes",
        "Unterschied von C3 je Fragegruppe (explorativ)",
        header,
        _rows_by_level(block, columns, row),
        rf">{{\raggedright\arraybackslash}}p{{{REPORT_CLASSES_LABEL_WIDTH_CM}cm}}"
        + "r" * (columns - 1),
        f"{EXPLORATIVE}. {POST_HOC}. Mittlere Differenz des Gesamtwerts (Skala 0 bis "
        f"{RUBRIC_MAX_SCORE}) je Frage, darunter das {level}-%-Bootstrap-Intervall über die "
        f"Fragen ({_int_de(ANALYSIS_BOOTSTRAP_REPS)} Wiederholungen). Hauptzelle: Werte des "
        f"LLM ({model_name(LLM_RATER_MODEL)}) für {model_name(block['generators']['luna'])} bei "
        f"k = {TOP_K}. Gemischt: gemischter Satz des Hauptlaufs, nur als Referenz. "
        f"vorn/hinten: in wie vielen der {cells} Zellen des Stresstests (zwei Generatoren, "
        "drei k, nur Werte des LLM) C3 im Mittel vorn beziehungsweise hinten liegt, von den "
        f"verfügbaren Zellen. Keine p-Werte je Gruppe. {_judge_effect(block)}Globaler Test je "
        "Gliederung und Vergleich: Kruskal-Wallis über die Gruppen, Einheit Frage ist das Mittel "
        f"ihrer Differenz über die Zellen, p aus {_int_de(EXPLORE_CLASS_PERMUTATIONS)} "
        f"Permutationen, unkorrigiert und nach Holm über die vier Tests. {_global_tests(block)}.",
    )


# ---------------------------------------------------------------- mechanism tables


def _long_rows(block: dict, key: str, values) -> callable:
    """Long format: per level one row per strategy (C1-C3), the level and its n in the first."""

    def row(dimension: str, level: str) -> list:
        n = block["groups"][dimension][level]
        entry = block[key][dimension][level]
        return [
            [
                f"{report_tables.level_label(dimension, level)} ({n})" if i == 0 else "",
                s,
                *values(entry[s]),
            ]
            for i, s in enumerate(STRATEGY_IDS)
        ]

    return row


def _tokens(x: float | None) -> str:
    return DASH if x is None else _int_de(round(x))


def _retrieval_table(block: dict) -> str:
    recall = [f"R@{k}" for k in EXPLORE_CLASS_RECALL_KS]
    tokens = [f"Tokens (k = {k})" for k in EXPLORE_CLASS_TOKEN_KS]
    columns = 2 + len(recall) + len(tokens)

    def values(m: dict) -> list[str]:
        return [
            *(_f(m[f"recall@{k}"]) for k in EXPLORE_CLASS_RECALL_KS),
            *(_tokens(m[f"tokens@{k}"]) for k in EXPLORE_CLASS_TOKEN_KS),
        ]

    return latex_table(
        "explore_classes_retrieval",
        "Retrieval und Kontext je Fragegruppe (explorativ)",
        ["Gruppe (n)", "Strategie", *recall, *tokens],
        _rows_by_level(block, columns, _long_rows(block, "retrieval", values)),
        "ll" + "r" * (columns - 2),
        f"{EXPLORATIVE}. {POST_HOC}. Mittelwerte über die Fragen der Gruppe (n). R@k: Recall der "
        "ersten k Chunks der Rangliste des Hauptlaufs (Hauptregel der Relevanz). Tokens: Summe "
        "der Token-Längen der ersten k Chunks, also der Kontext der Antwort bei diesem k.",
    )


def _cells_used(block: dict) -> str:
    """How many cells the criteria means cover: "die 6 Zellen" or the range when some miss."""
    used = sorted({lv["cells_used"] for d in block["criteria"].values() for lv in d.values()})
    total = len(block["cells"])
    if used == [total]:
        return f"die {total} Zellen des Stresstests"
    span = str(used[0]) if len(used) == 1 else f"{used[0]} bis {used[-1]}"
    return f"die verfügbaren Zellen des Stresstests ({span} von {total})"


def _criteria_table(block: dict) -> str:
    keys = [*RUBRIC_CRITERIA, "total_score"]
    labels = [*(CRITERION_SHORT[c] for c in RUBRIC_CRITERIA), "Gesamtwert"]
    legend = ", ".join(f"{CRITERION_SHORT[c]} = {CRITERION_LABELS[c]}" for c in RUBRIC_CRITERIA)
    columns = 2 + len(keys)

    def values(m: dict) -> list[str]:
        return [_f(m[k]) for k in keys]

    return latex_table(
        "explore_classes_criteria",
        "Antwortkriterien je Fragegruppe (explorativ)",
        ["Gruppe (n)", "Strategie", *labels],
        _rows_by_level(block, columns, _long_rows(block, "criteria", values)),
        "ll" + "r" * (columns - 2),
        f"{EXPLORATIVE}. {POST_HOC}. Je Zelle das Mittel über die Fragen der Gruppe mit Werten "
        f"aller drei Strategien, dann das Mittel über {_cells_used(block)}. Nur Werte des "
        f"LLM ({model_name(LLM_RATER_MODEL)}), Kriterien auf der Skala 0 bis {RUBRIC_MAX_SCORE}: "
        f"{legend}. Gesamtwert: Mittel der fünf Kriterien.",
    )


# ---------------------------------------------------------------- explore_router.tex


def _router_rows(label: str, by_type: dict | None, by_class: dict | None) -> list:
    if by_type is None or by_class is None:
        return [[label, *[DASH] * (len(STRATEGY_IDS) + 4)]]
    gain = by_type["router_minus_best"]
    return [
        [
            label,
            *(_f(by_type["means"][s]) for s in STRATEGY_IDS),
            _f(by_type["router"]),
            _f(by_class["router"]),
            _f(by_type["oracle"]),
            _f(gain["mean_diff"]),
        ],
        ["", *[""] * (len(STRATEGY_IDS) + 3), _ci(gain)],
    ]


def _router_table(block: dict) -> str:
    columns = 1 + len(STRATEGY_IDS) + 4
    rows: list = []
    for i, (g, model) in enumerate(block["generators"].items()):
        rows.append(report_tables._group(model_name(model), columns, i == 0))
        for cell in block["cells"]:
            if cell.startswith(f"{g}-k"):
                k = cell.removeprefix(f"{g}-k")
                rows += _router_rows(
                    f"k = {k}", block["router"].get(cell), block["router_by_class"].get(cell)
                )
    rows.append(report_tables._group("Gemischter Satz des Hauptlaufs", columns, False))
    rows += _router_rows(
        f"k = {TOP_K}", block["router"].get(MIXED), block["router_by_class"].get(MIXED)
    )
    level = _level(block)
    return latex_table(
        "explore_router",
        "Adaptive Strategie je Fragetyp (explorativ)",
        [
            "Zelle",
            *STRATEGY_IDS,
            "Router (Typ)",
            "Router (Klasse)",
            "Orakel",
            f"Router {MINUS} beste",
        ],
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. {POST_HOC}. Mittlerer Gesamtwert je Zelle des Stresstests (nur Werte "
        f"des LLM, {model_name(LLM_RATER_MODEL)}) und im gemischten Satz. Router: für jede Frage "
        "die Strategie, die bei den anderen Fragen desselben Fragetyps (beziehungsweise derselben "
        "Konstruktionsklasse) im Mittel am besten war (jeweils ohne die Frage selbst, bei "
        "Gleichstand C1 vor C2 vor C3). Der Fragetyp ist hier aus dem Katalog bekannt. Ein "
        "echter Router müsste ihn zur Laufzeit erkennen, der Wert ist also optimistisch. Orakel: "
        "je Frage die beste der drei Strategien, nur eine Grenze, nicht erreichbar. Router "
        f"{MINUS} beste: Router (Typ) {MINUS} beste Einzelstrategie der Zelle, darunter das "
        f"{level}-%-Bootstrap-Intervall.",
    )


def write_classes_tables(block: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = [_classes_table, _retrieval_table, _criteria_table, _router_table]
    paths = []
    for name, build in zip(CLASSES_TABLE_NAMES, builders, strict=True):
        path = out_dir / name
        path.write_text(build(block), encoding="utf-8")
        paths.append(path)
    return paths


# ---------------------------------------------------------------- figures

CLASSES_FIGURE_NAMES = ["explore_classes.pdf", "explore_classes_mechanism.pdf"]


def _row_layout(block: dict) -> list[tuple[str, str | None, str | None]]:
    """The shared rows of both figures, top to bottom: per dimension a heading row ("Fragetyp",
    "Konstruktionsklasse"; no values) and then its levels as ``(label "level (n)", dimension,
    level)``, in the block's order (as ``breakdown.tex``)."""
    rows: list[tuple[str, str | None, str | None]] = []
    for dimension, levels in block["groups"].items():
        rows.append((DIMENSION_LABELS[dimension], None, None))
        rows += [
            (f"{report_tables.level_label(dimension, level)} ({n})", dimension, level)
            for level, n in levels.items()
        ]
    return rows


def _row_ticks(ax, rows: list) -> None:
    """Row labels at the row centres; the block headings in italics."""
    ax.set_yticks(np.arange(len(rows)) + 0.5, [label for label, _, _ in rows])
    for tick, (_, dimension, _) in zip(ax.get_yticklabels(), rows, strict=True):
        if dimension is None:
            tick.set_fontstyle("italic")
    ax.tick_params(axis="y", length=0)


def _heat_cmap(b: str) -> LinearSegmentedColormap:
    """Diverging scale of the panel C3 - b: b's colour (C3 behind), the neutral middle (0), C3's
    colour (C3 ahead); one hue per arm, lightness monotone towards both ends."""
    a = EXPLORE_CLASS_COMPARISONS[0][0]  # C3
    colors = [FIGURE_COLORS[b], FIGURE_CLASSES_HEAT_MIDDLE, FIGURE_COLORS[a]]
    return LinearSegmentedColormap.from_list(f"{a}-{b}", colors)


def _columns(block: dict) -> list[tuple[str, str, float]]:
    """Heatmap columns ``(generator, cell, left edge)``, grouped by generator (as the stress
    heatmap) with a white gap between the groups."""
    out, x = [], 0.0
    for i, g in enumerate(block["generators"]):
        if i:
            x += FIGURE_CLASSES_GENERATOR_GAP
        for cell in block["cells"]:
            if cell.startswith(f"{g}-k"):
                out.append((g, cell, x))
                x += 1
    return out


def _heatmap(block: dict, path: Path) -> Path:
    """Mean total difference C3 - C1 and C3 - C2 per group (rows) and stress cell (columns),
    one panel per comparison; diverging colour clipped at +-FIGURE_CLASSES_HEAT_LIMIT, the
    exact value in every cell (colour is never alone), a missing cell white with a dash."""
    rows = _row_layout(block)
    columns = _columns(block)
    width = columns[-1][2] + 1
    norm = TwoSlopeNorm(0.0, -FIGURE_CLASSES_HEAT_LIMIT, FIGURE_CLASSES_HEAT_LIMIT)
    height = (FIGURE_CLASSES_HEAT_BASE_CM + len(rows) * FIGURE_CLASSES_HEAT_ROW_CM) * CM
    fig, grid = plt.subplots(
        1, len(EXPLORE_CLASS_COMPARISONS), sharey=True, figsize=(WIDTH, height), squeeze=False
    )
    axes = list(grid[0])
    for ax, (a, b) in zip(axes, EXPLORE_CLASS_COMPARISONS, strict=True):
        cmap = _heat_cmap(b)
        key = pair_key(a, b)
        for y, (_, dimension, level) in enumerate(rows):
            if dimension is None:
                continue
            cells = block["differences"][dimension][level]["comparisons"][key]["cells"]
            for _, cell, x in columns:
                v = cells.get(cell)
                if v is None:
                    ax.text(x + 0.5, y + 0.5, MISSING_MARK, ha="center", va="center",
                            color=FIGURE_MUTED)  # fmt: skip
                    continue
                fill = cmap(norm(v))
                ax.add_patch(Rectangle((x, y), 1, 1, facecolor=fill,
                                       edgecolor=FIGURE_EXPLORE_KNOCKOUT,
                                       linewidth=FIGURE_STRESS_CELL_GAP))  # fmt: skip
                ax.text(x + 0.5, y + 0.5, fmt_de(v, FIGURE_CLASSES_CELL_DECIMALS), ha="center",
                        va="center", color=_digit_color(fill))  # fmt: skip
        ax.set_xlim(0, width)
        ax.set_ylim(len(rows), 0)
        ax.set_xticks([x + 0.5 for _, _, x in columns],
                      [f"k = {c.rsplit('-k', 1)[1]}" for _, c, _ in columns])  # fmt: skip
        centres = {}
        for g, _, x in columns:
            centres.setdefault(g, []).append(x + 0.5)
        top = ax.secondary_xaxis("top")
        top.set_xticks([sum(v) / len(v) for v in centres.values()],
                       [short_model(block["generators"][g]) for g in centres])  # fmt: skip
        top.tick_params(length=0)
        top.spines["top"].set_visible(False)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_title(_comparison(a, b), loc="left", fontsize=plt.rcParams["font.size"])
        bar = fig.colorbar(ScalarMappable(norm, cmap), ax=ax, extend="both",
                           **FIGURE_CLASSES_COLORBAR)  # fmt: skip
        bar.set_label("Differenz (Punkte)")
        bar.outline.set_visible(False)
        steps = round(FIGURE_CLASSES_HEAT_LIMIT / FIGURE_CLASSES_HEAT_TICK)
        bar.set_ticks([i * FIGURE_CLASSES_HEAT_TICK for i in range(-steps, steps + 1)])
        _de_axis(bar.ax.xaxis, FIGURE_EXPLORE_AXIS_DECIMALS)
    _row_ticks(axes[0], rows)
    for ax in axes[1:]:
        ax.tick_params(axis="y", labelleft=False)
    _mark_explorative(axes[-1])
    return _save(fig, path)


def _offsets(n: int) -> list[float]:
    """Vertical offsets of n markers in one row (rows): FIGURE_CLASSES_DODGE apart, centred."""
    return [(i - (n - 1) / 2) * FIGURE_CLASSES_DODGE for i in range(n)]


def _delta(entry: dict, key: str) -> float | None:
    """C3 - C1 of one value in a level's strategy entry (``None`` if either is missing)."""
    a, b = EXPLORE_CLASS_COMPARISONS[0]
    x, y = entry[a][key], entry[b][key]
    return None if x is None or y is None else x - y


def _dot_panel(ax, rows: list, series: list[tuple[str, dict]], value) -> None:
    """One dot per row and series (``value(dimension, level, key)``), dodged within the row,
    a zero line and a symmetric x axis."""
    ax.axvline(0, color=FIGURE_MUTED, linewidth=FIGURE_EXPLORE_ZERO_WIDTH, zorder=1)
    # faint lines between the rows keep each row's dots together
    ax.hlines(range(1, len(rows)), 0, 1, transform=ax.get_yaxis_transform(), colors=FIGURE_GRID,
              linewidth=FIGURE_EXPLORE_ZERO_WIDTH, zorder=0)  # fmt: skip
    top = 0.0
    for offset, (key, style) in zip(_offsets(len(series)), series, strict=True):
        for y, (_, dimension, level) in enumerate(rows):
            v = None if dimension is None else value(dimension, level, key)
            if v is None:
                continue
            top = max(top, abs(v))
            ax.plot([v], [y + 0.5 + offset], linestyle=FIGURE_STRESS_NO_LINE, zorder=3,
                    markersize=FIGURE_CLASSES_MECH_MARKER_SIZE,
                    markeredgewidth=FIGURE_EXPLORE_MARKER_EDGE_WIDTH, **style)  # fmt: skip
    limit = top * FIGURE_CLASSES_MECH_PAD or FIGURE_CLASSES_MECH_PAD
    ax.set_xlim(-limit, limit)
    ax.xaxis.set_major_locator(MaxNLocator(FIGURE_CLASSES_MECH_BINS, symmetric=True))
    ax.set_ylim(len(rows), 0)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)


def _k_style(k: int) -> dict:
    s = FIGURE_CLASSES_K_STYLE[k]
    return {"color": s["color"], "marker": s["marker"], "markerfacecolor": s["fill"]}


def answer_delta(block: dict, dimension: str, level: str, k: int) -> float | None:
    """C3 - C1 of the total score of a group at ``k``: the mean over the generators' cells with
    that k (the heatmap's values), None if no such cell has a value."""
    key = pair_key(*EXPLORE_CLASS_COMPARISONS[0])
    cells = block["differences"][dimension][level]["comparisons"][key]["cells"]
    values = [v for c, v in cells.items() if c.endswith(f"-k{k}") and v is not None]
    return sum(values) / len(values) if values else None


def _mechanism(block: dict, path: Path) -> Path:
    """Why C3 differs from C1 per group, three dot panels on the heatmap's rows, each at k = 1
    and k = 5 in the same encoding: (a) Recall@k, (b) tokens of the first k chunks, (c) the
    answer's total score (mean over the generators' cells; the criteria are in the table, five
    markers per row were unreadable); dots, not bars, so small differences are not overweighted;
    a zero line in each; the legend (the two k) above the panels in a row of its own."""
    rows = _row_layout(block)
    a, b = EXPLORE_CLASS_COMPARISONS[0]
    height = (FIGURE_CLASSES_MECH_BASE_CM + len(rows) * FIGURE_CLASSES_MECH_ROW_CM) * CM
    fig, grid = plt.subplots(1, 3, sharey=True, figsize=(WIDTH, height), squeeze=False)
    retrieval, context, answer = grid[0]
    ks = [(k, _k_style(k)) for k in FIGURE_CLASSES_MECH_KS]

    def recall(d: str, lv: str, k: int) -> float | None:
        return _delta(block["retrieval"][d][lv], f"recall@{k}")

    def tokens(d: str, lv: str, k: int) -> float | None:
        return _delta(block["retrieval"][d][lv], f"tokens@{k}")

    def total(d: str, lv: str, k: int) -> float | None:
        return answer_delta(block, d, lv, k)

    diff = _comparison(a, b)
    # the difference once in each title; the axes name only their quantity (three labels of a
    # 17 cm figure must not run into each other)
    panels = [
        (retrieval, recall, f"Retrieval ({diff})", "Recall@k", "recall"),
        (context, tokens, f"Kontext ({diff})", "Tokens der ersten k Chunks", "tokens"),
        (answer, total, f"Antwort ({diff})", "Gesamtwert (Punkte)", "criteria"),
    ]
    for ax, value, title, label, decimals in panels:
        _dot_panel(ax, rows, ks, value)
        _de_axis(ax.xaxis, FIGURE_CLASSES_AXIS_DECIMALS[decimals])
        ax.set_title(title, loc="left", fontsize=plt.rcParams["font.size"])
        ax.set_xlabel(label)
    _row_ticks(retrieval, rows)
    for ax in (context, answer):
        ax.tick_params(axis="y", labelleft=False)
    _mark_explorative(answer)
    handles = [
        Line2D([], [], linestyle=FIGURE_STRESS_NO_LINE, markersize=FIGURE_CLASSES_MECH_MARKER_SIZE,
               label=f"k = {k}", **style)
        for k, style in ks
    ]  # fmt: skip
    fig.legend(handles=handles, loc=FIGURE_EXPLORE_TOP_LEGEND_LOC, ncols=len(handles),
               borderaxespad=FIGURE_EXPLORE_TOP_LEGEND_PAD,
               borderpad=FIGURE_EXPLORE_TOP_LEGEND_PAD)  # fmt: skip
    return _save(fig, path)


def write_classes_figures(block: dict, out_dir: Path, notes: list[str]) -> list[Path]:
    _style(notes)
    out_dir.mkdir(parents=True, exist_ok=True)
    heatmap, mechanism = (out_dir / name for name in CLASSES_FIGURE_NAMES)
    return [_heatmap(block, heatmap), _mechanism(block, mechanism)]
