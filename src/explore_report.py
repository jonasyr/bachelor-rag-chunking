"""Exploratory re-analysis of the main run (ADR 0052): numbers, LaTeX tables, PDF figures.

``build_reanalysis`` computes every number once (retrieval curves of ``explore_retrieval``,
equivalence, sensitivity and per-question views of ``explore_stats``); the table, figure and JSON
writers only format it. Everything here is exploratory and outside the pre-registered tests of
ADR 0044: every table and figure says "explorativ"; p-values are uncorrected, with Holm per
exploratory test family beside them (``p_holm``, ``holm_family``). Tables follow
``report_tables.latex_table`` (German, decimal comma), figures the style of ``report_figures``
(final size, Arial, class palette, controls grey and dashed, byte-reproducible PDFs).
"""

from __future__ import annotations

import json
import math
import re
from itertools import combinations
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import patheffects  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FixedLocator, MultipleLocator, NullLocator  # noqa: E402

import report_tables  # noqa: E402
from config import (  # noqa: E402  # noqa: E402
    ANALYSIS_ALPHA,
    ANALYSIS_BOOTSTRAP_REPS,
    ANALYSIS_CI_LEVEL,
    ANALYSIS_SEED,
    CONTROL_CRITERIA,
    CONTROL_STRATEGIES,
    EXPLORE_BUDGET_FIGURE_RULE,
    EXPLORE_BUDGET_RULES,
    EXPLORE_CASES,
    EXPLORE_KS,
    EXPLORE_LEVEL_DECIMALS,
    EXPLORE_MARGIN_DECIMALS,
    EXPLORE_PARAM_DECIMALS,
    EXPLORE_POWER,
    EXPLORE_TOKEN_BUDGETS,
    EXPLORE_TOST_LEVEL,
    EXPLORE_TOST_MARGINS,
    FIGURE_COLORS,
    FIGURE_CONTROL_DASH,
    FIGURE_DIFF_BASE_CM,
    FIGURE_DIFF_GROUP_GAP,
    FIGURE_DIFF_LABEL_ROOM,
    FIGURE_DIFF_LIMIT,
    FIGURE_DIFF_ROW_CM,
    FIGURE_DIFF_VALUE_HALO,
    FIGURE_EXPLORE_AXIS_DECIMALS,
    FIGURE_EXPLORE_BAR_EDGE_WIDTH,
    FIGURE_EXPLORE_BAR_HEIGHT,
    FIGURE_EXPLORE_DIFF_MARKER,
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
    FIGURE_EXPLORE_ZERO_WIDTH,
    FIGURE_GRID,
    FIGURE_INK,
    FIGURE_LINE_WIDTH,
    FIGURE_MARKER_SIZE,
    FIGURE_MARKERS,
    FIGURE_MODEL_DATE,
    FIGURE_MUTED,
    FIGURE_STRESS_CELL_DECIMALS,
    FIGURE_STRESS_CELL_GAP,
    FIGURE_STRESS_COLORBAR,
    FIGURE_STRESS_HEAT_HEIGHT_CM,
    FIGURE_STRESS_HEAT_STEP,
    FIGURE_STRESS_HEAT_TICK,
    FIGURE_STRESS_MARKER_EDGE,
    FIGURE_STRESS_NO_LINE,
    JSON_DECIMALS,
    LLM_RATER_MODEL,
    RELEVANCE_MIN_OVERLAP,
    REPORT_DECIMALS,
    RUBRIC_CRITERIA,
    RUBRIC_MAX_SCORE,
    STRATEGY_IDS,
    STRESS_RAGAS_ANSWER_METRICS,
    STRESS_RAGAS_CONTEXT_METRICS,
    TOP_K,
)
from explore_retrieval import (  # noqa: E402
    LABEL,
    METRICS,
    Rankings,
    budget_block,
    first_over_budget,
    retrieval_block,
)
from explore_stats import (  # noqa: E402
    min_detectable_diff,
    paired,
    spread,
    tost,
    win_loss,
)
from relevance import is_relevant  # noqa: E402
from report_figures import (  # noqa: E402
    CM,
    SEQUENTIAL,
    WIDTH,
    _de_axis,
    _save,
    _style,
    _ygrid,
    digit_color,
)
from report_tables import DASH, MINUS, fmt_de, fmt_p, latex_table  # noqa: E402
from stats import friedman, holm, mean_diff_ci  # noqa: E402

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
P_VALUES = "unkorrigiert; Holm je Familie in p_holm"  # every exploratory p-value
BUDGET_RULE_LABELS = {"whole": "Nur ganze Chunks", "truncate": "Letzter Chunk gekürzt"}


def pair_key(a: str, b: str) -> str:
    return f"{a}-{b}"


# ---------------------------------------------------------------- computation


def holm_family(entries: list[dict]) -> int:
    """Holm (``stats.holm``) over one test family: every entry with a ``p`` gets ``p_holm``, an
    untestable one (``p`` None or absent) gets ``p_holm: None`` and stays out of the family.
    Returns the family size (the number of testable entries)."""
    testable = {str(i): e["p"] for i, e in enumerate(entries) if e.get("p") is not None}
    adjusted = holm(testable)
    for i, e in enumerate(entries):
        e["p_holm"] = adjusted.get(str(i))
    return len(testable)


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
    block["budget_rules"] = {
        rule: budget_block(ranked, wanted, EXPLORE_TOKEN_BUDGETS, total, rule)
        for rule in EXPLORE_BUDGET_RULES
    }
    block["first_over_budget"] = first_over_budget(ranked, EXPLORE_TOKEN_BUDGETS)
    ks, budgets = block["ks"], block["budgets"]
    block["holm"] = {
        "retrieval": holm_family([block["tests"][m][k] for m in METRICS for k in ks]),
        "budget": {
            rule: holm_family([values["friedman"][b] for b in budgets])
            for rule, values in block["budget_rules"].items()
        },
    }
    for k in ks:  # the recall test of retrieval_block is the one of the family
        block["friedman"][k]["p_holm"] = block["tests"]["recall"][k]["p_holm"]
    for b in budgets:
        block["friedman_budget"][b]["p_holm"] = block["budget_rules"]["whole"]["friedman"][b][
            "p_holm"
        ]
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
        "p_values": P_VALUES,
        "retrieval": block,
        "first_rank": ranks,
        "answers": answers,
        "cases": cases,
        "cases_source": next((n for n in SCORE_SETS if score_sets.get(n)), None),
        "notes": notes,
    }


def write_json(block: dict, path: Path, key: str = "reanalysis") -> None:
    """Set ``key`` of ``path`` (``reanalysis``, ``stress`` or ``classes``; the other blocks
    stay)."""
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[key] = block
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
    columns = 4 + len(STRATEGIES)
    rows: list = []
    for i, m in enumerate(METRICS):
        rows.append(report_tables._group(METRIC_LABELS[m], columns, i == 0))
        for k in r["ks"]:
            test = r["tests"][m][k]
            label = f"{k} (Hauptlauf)" if k == TOP_K else str(k)
            rows.append(
                [label, *(_f(r["means"][s][k][m]) for s in STRATEGIES), _w(test), fmt_p(test["p"]),
                 fmt_p(test["p_holm"])]
            )  # fmt: skip
    return latex_table(
        "explore_retrieval_k",
        "Retrieval-Qualität über k je Strategie (explorativ)",
        ["k", *STRATEGIES, "W", "p", "p (Holm)"],
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. Mittelwerte über {r['n_questions']} Fragen, Hauptregel der Relevanz, "
        f"exakte Kosinus-Suche über alle Chunks; bei k = {TOP_K} dieselben Werte wie die "
        "Hauptauswertung. "
        "W: Kendalls W des Friedman-Tests über C1 bis C3, p unkorrigiert; p (Holm): Holm über "
        f"die Familie aller Tests dieser Tabelle ({len(METRICS)} Metriken mal {len(r['ks'])} k, "
        f"davon {r['holm']['retrieval']} testbar); K1 ist die Kontrolle.",
    )


def _rule_lower(rule: str) -> str:
    label = BUDGET_RULE_LABELS[rule]
    return label[0].lower() + label[1:]


def _budget_table(block: dict) -> str:
    r = block["retrieval"]
    columns = 4 + len(STRATEGIES)
    rows: list = []
    for i, rule in enumerate(EXPLORE_BUDGET_RULES):
        rows.append(report_tables._group(BUDGET_RULE_LABELS[rule], columns, i == 0))
        values = r["budget_rules"][rule]
        for b in r["budgets"]:
            test = values["friedman"][b]
            rows.append(
                [_int_de(b), *(_f(values["means"][s][b]) for s in STRATEGIES), _w(test),
                 fmt_p(test["p"]), fmt_p(test["p_holm"])]
            )  # fmt: skip
    over = "Fragen, deren erster Chunk länger als das Budget ist"
    rows.append(report_tables._group(over, columns, False))
    for b in r["budgets"]:
        rows.append(
            [_int_de(b), *(str(r["first_over_budget"][s][b]) for s in STRATEGIES), "", "", ""]
        )
    whole, cut = (BUDGET_RULE_LABELS[rule] for rule in ("whole", "truncate"))
    holm_sizes = ", ".join(f"{_rule_lower(rule)} {n}" for rule, n in r["holm"]["budget"].items())
    return latex_table(
        "explore_budget",
        "Recall bei festem Kontextbudget je Strategie (explorativ)",
        ["Budget (Tokens)", *STRATEGIES, "W", "p", "p (Holm)"],
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. Chunks in Rangfolge, solange ihre Tokens zusammen höchstens das Budget "
        f"ergeben. {whole}: der erste Chunk, der nicht mehr passt, entfällt; ist schon der erste "
        f"Chunk länger, bleibt der Kontext leer. {cut}: dieser Chunk wird auf das Restbudget "
        "gekürzt und zählt als relevant, wenn sein gekürzter Teil die relevante Spanne trifft "
        f"(Abbildung: {_rule_lower(EXPLORE_BUDGET_FIGURE_RULE)}). Mittelwerte über "
        f"{r['n_questions']} Fragen; W und p (unkorrigiert): Friedman über C1 bis C3; p (Holm): "
        f"Holm je Regel über die Familie ihrer {len(r['budgets'])} Budgets (testbar: "
        f"{holm_sizes}). Letzter Block: Zahl der Fragen, bei denen der erste Chunk über dem "
        "Budget liegt.",
    )


def _ci(t: dict) -> str:
    return f"[{_f(t['low'])}; {_f(t['high'])}]"


def _yes(flag: bool) -> str:
    return "ja" if flag else "nein"


def _margin(m: float) -> str:
    return "±" + fmt_de(m, EXPLORE_PARAM_DECIMALS).rstrip("0").rstrip(",")


def _from(smallest: float | None) -> str:
    """The smallest margin the data support, rounded DOWN to EXPLORE_MARGIN_DECIMALS: the pair is
    equivalent at every margin strictly larger, so the shown value decides each margin column
    exactly like the verdict and agrees with the interval printed with fewer decimals."""
    if smallest is None:
        return DASH
    step = 10**EXPLORE_MARGIN_DECIMALS
    shown = math.floor(round(smallest * step, JSON_DECIMALS)) / step
    return "±" + fmt_de(shown, EXPLORE_MARGIN_DECIMALS)


def _equivalence_table(block: dict) -> str:
    margins = EXPLORE_TOST_MARGINS
    columns = 5 + len(margins) + 2
    level = fmt_de(100 * EXPLORE_TOST_LEVEL, EXPLORE_LEVEL_DECIMALS)
    header = (
        rf"& & & & \multicolumn{{{len(margins)}}}{{c}}{{Gleichwertig bei}} & "
        r"\multicolumn{2}{c}{MDE} & \\"
        "\n"
        rf"\cmidrule(lr){{5-{4 + len(margins)}}}\cmidrule(lr){{{5 + len(margins)}-"
        rf"{6 + len(margins)}}}"
        "\n"
        + " & ".join(
            report_tables.latex_escape(c)
            for c in [
                "Paar",
                "Differenz",
                f"{level}-%-KI",
                "kleinste Grenze",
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
                    _from(t["smallest_margin"]),
                    *(_yes(t["equivalent"][m]) for m in margins),
                    _f(p["min_detectable"]["single"]),
                    _f(p["min_detectable"]["bonferroni"]),
                    str(t["n"]),
                ]
            )
    power = fmt_de(EXPLORE_POWER, EXPLORE_PARAM_DECIMALS)
    alpha = fmt_de(ANALYSIS_ALPHA, EXPLORE_PARAM_DECIMALS)
    n_criteria = len(RUBRIC_CRITERIA)
    return latex_table(
        "explore_equivalence",
        "Gleichwertigkeitstest (TOST) des Gesamtwerts (explorativ)",
        header,
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. Differenz: Mittel der gepaarten Differenzen erste minus zweite Strategie "
        f"(Skala 0 bis {RUBRIC_MAX_SCORE}) mit {level}-%-Bootstrap-Intervall; gleichwertig, wenn "
        "das Intervall ganz innerhalb der Grenze liegt (zwei einseitige Tests bei α = "
        f"{alpha}; Grenzen nachträglich gewählt; Intervallenden auf {JSON_DECIMALS} Stellen "
        "gerundet, ein Ende genau auf der Grenze gilt als nicht gleichwertig). Kleinste Grenze: "
        "max(|untere|, |obere|) der gerundeten "
        f"Intervallenden, auf {EXPLORE_MARGIN_DECIMALS} Stellen abgerundet; gleichwertig für jede "
        "größere Grenze. Die Grenze "
        f"{_margin(min(margins))} ist eine Rubrikstufe in einem der {n_criteria} Kriterien (der "
        f"Gesamtwert ist ihr Mittel, eine Stufe also 1/{n_criteria} Punkt). MDE: kleinster "
        "nachweisbarer mittlerer "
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
    """Mean recall within a fixed context budget per strategy under
    ``EXPLORE_BUDGET_FIGURE_RULE``, log scale; the x label names the rule, the table has both."""
    r = block["retrieval"]
    budgets = r["budgets"]
    means = r["budget_rules"][EXPLORE_BUDGET_FIGURE_RULE]["means"]
    fig, ax = plt.subplots()
    for s in STRATEGIES:
        _line(ax, budgets, [means[s][b] for b in budgets], s)
    _log_ticks(ax, budgets, [_int_de(b) for b in budgets])
    _unit_axis(ax)
    rule = _rule_lower(EXPLORE_BUDGET_FIGURE_RULE)
    ax.set_xlabel(f"Kontextbudget (Tokens, logarithmische Achse; {rule})")
    ax.set_ylabel("Recall bei Budget (Mittelwert)")
    _mark_explorative(ax)
    ax.legend(loc=FIGURE_EXPLORE_LEGEND_LOC, ncols=FIGURE_EXPLORE_LEGEND_COLUMNS)
    return _save(fig, path)


def _pair_label(a: str, b: str) -> str:
    return f"{a} {MINUS} {b}"


def short_model(name: str) -> str:
    """A model name without its snapshot date (``gpt-4o-mini-2024-07-18`` -> ``gpt-4o-mini``):
    figures name the model, captions and tables keep the snapshot."""
    return re.sub(FIGURE_MODEL_DATE, "", name)


def diff_frame(ax, top: float, bottom: float, level: str, margins: bool = True) -> None:
    """The common frame of the paired-difference figures: x from -FIGURE_DIFF_LIMIT to +limit
    (one range for all, so they compare by eye), the inner equivalence margin as a grey band and
    the outer one dotted, each labelled at the bottom, a zero line, rows from ``top`` down to
    ``bottom`` (data units), the interval level on the x label."""
    inner, outer = min(EXPLORE_TOST_MARGINS), max(EXPLORE_TOST_MARGINS)
    if margins:
        ax.axvspan(-inner, inner, color=FIGURE_GRID, linewidth=0, zorder=0)
        for m in (-outer, outer):
            ax.axvline(m, color=FIGURE_MUTED, linewidth=FIGURE_EXPLORE_REFERENCE_WIDTH,
                       linestyle=FIGURE_EXPLORE_REFERENCE_DASH, zorder=1)  # fmt: skip
        gap, rise = FIGURE_EXPLORE_MARGIN_LABEL_GAP
        ax.text(inner - gap, bottom - rise, f"Grenze {_margin(inner)}", ha="right", va="bottom",
                color=FIGURE_MUTED)  # fmt: skip
        ax.text(outer + gap, bottom - rise, _margin(outer), ha="left", va="bottom",
                color=FIGURE_MUTED)  # fmt: skip
    ax.axvline(0, color=FIGURE_MUTED, linewidth=FIGURE_EXPLORE_ZERO_WIDTH, zorder=1)
    ax.set_xlim(-FIGURE_DIFF_LIMIT, FIGURE_DIFF_LIMIT)
    ax.xaxis.set_major_locator(MultipleLocator(FIGURE_EXPLORE_DIFF_TICK))
    _de_axis(ax.xaxis, FIGURE_EXPLORE_AXIS_DECIMALS)
    ax.set_ylim(bottom, top)
    ax.set_xlabel(f"Differenz mit {level}-%-Intervall (Punkte)")
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)  # the rows are categories, the zero line anchors


def diff_row(ax, y: float, entry: dict | None, style: dict | None = None,
             label: bool = True) -> None:  # fmt: skip
    """One paired difference at row ``y``: its interval as a line, the mean as a marker (ink and
    filled unless ``style`` says otherwise: color, marker, fill), the mean's value above it with
    a halo in the background colour, so the zero line or the band edge never crosses a digit. A
    missing entry (or interval) draws a dash at zero."""
    if entry is None or entry.get("low") is None or entry.get("mean_diff") is None:
        ax.text(0, y, MISSING_MARK, ha="center", va="center", color=FIGURE_MUTED)
        return
    base = {"color": FIGURE_INK, "marker": FIGURE_EXPLORE_DIFF_MARKER, "fill": None}
    style = base | (style or {})
    color = style["color"]
    edge = FIGURE_STRESS_MARKER_EDGE if style["fill"] else FIGURE_EXPLORE_MARKER_EDGE_WIDTH
    # never cut off silently: a value beyond the axis is drawn at its edge, a clipped interval
    # end gets an arrowhead there (forest-plot convention); the exact values are in the table
    left, right = ax.get_xlim()
    low, high = max(entry["low"], left), min(entry["high"], right)
    mean = min(max(entry["mean_diff"], left), right)
    ax.plot([low, high], [y, y], color=color, linewidth=FIGURE_LINE_WIDTH,
            solid_capstyle="butt", zorder=3)  # fmt: skip
    for clipped, x, head in ((entry["low"] < left, left, "<"), (entry["high"] > right, right, ">")):
        if clipped:
            ax.plot([x], [y], marker=head, markersize=FIGURE_MARKER_SIZE, color=color,
                    linestyle=FIGURE_STRESS_NO_LINE, zorder=3, clip_on=False)  # fmt: skip
    ax.plot([mean], [y], marker=style["marker"], markersize=FIGURE_MARKER_SIZE,
            color=color, markerfacecolor=style["fill"] or color,
            markeredgecolor=color if style["fill"] else FIGURE_EXPLORE_KNOCKOUT,
            markeredgewidth=edge,
            zorder=4)  # fmt: skip
    if label:
        inside = abs(entry["mean_diff"]) < min(EXPLORE_TOST_MARGINS)
        halo = FIGURE_GRID if inside else "white"
        ax.annotate(_f(entry["mean_diff"]), (mean, y),
                    xytext=FIGURE_EXPLORE_VALUE_LABEL_OFFSET, textcoords="offset points",
                    ha="center", va="bottom", zorder=5,
                    path_effects=[patheffects.withStroke(linewidth=FIGURE_DIFF_VALUE_HALO,
                                                         foreground=halo)])  # fmt: skip


def _equivalence(block: dict, path: Path) -> Path:
    """Forest plot: mean paired difference with its TOST interval per pair, in the common frame
    of the difference figures (`diff_frame`); one panel per score set, side by side."""
    sets = list(block["answers"])
    level = fmt_de(100 * EXPLORE_TOST_LEVEL, EXPLORE_LEVEL_DECIMALS)
    height = FIGURE_EXPLORE_PANEL_HEIGHT_CM * CM
    fig, axes = plt.subplots(1, len(sets), sharey=True, figsize=(WIDTH, height), squeeze=False)
    bottom = len(PAIRS) - FIGURE_EXPLORE_MARGIN_LABEL_ROOM  # room for the margin labels
    for ax, name in zip(axes[0], sets, strict=True):
        diff_frame(ax, -FIGURE_EXPLORE_FOREST_TOP_PAD, bottom, level)
        for y, (a, b) in enumerate(PAIRS):
            diff_row(ax, y, block["answers"][name]["pairs"][pair_key(a, b)]["tost"])
        ax.set_title(SCORE_SET_SHORT[name], loc="left", fontsize=plt.rcParams["font.size"])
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


# ---------------------------------------------------------------- stress test

STRESS_TABLE_NAMES = [
    "explore_stress_answers.tex", "explore_stress_ragas.tex", "explore_stress_k0.tex",
]  # fmt: skip
STRESS_FIGURE_NAMES = ["explore_stress_heatmap.pdf", "explore_stress_effect.pdf"]
MISSING_MARK = "\u2013"  # a missing cell in a figure (DASH is LaTeX's "--")
STRESS_P_VALUES = P_VALUES  # stress-test p-values: uncorrected, Holm per family in p_holm
TOTAL_COLUMNS = [*RUBRIC_CRITERIA, "total_score"]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _four(row: dict[str, float]) -> float:
    """The total over the criteria K0 and C1-C3 share (no groundedness), as in analyse.py."""
    return sum(row[c] for c in CONTROL_CRITERIA) / len(CONTROL_CRITERIA)


def _common(values: dict[str, dict]) -> list[str]:
    """The questions every strategy has a value for, sorted (the tests pair by question)."""
    return sorted(set.intersection(*(set(v) for v in values.values())))


def _ci_diff(a: list[float], b: list[float]) -> dict:
    return mean_diff_ci(a, b, ANALYSIS_BOOTSTRAP_REPS, ANALYSIS_CI_LEVEL, ANALYSIS_SEED)


def _answer_cell(scores: dict[str, dict[str, dict[str, float]]]) -> dict | None:
    """Means per criterion, total and four-criteria total, Friedman over C1-C3 on the total and
    the pairwise mean differences with their bootstrap CI, on the paired questions."""
    qids = _common({s: scores[s] for s in STRATEGY_IDS})
    if not qids:
        return None

    def col(s: str, c: str) -> list[float]:
        return [scores[s][q][c] for q in qids]

    means = {
        s: {c: _mean(col(s, c)) for c in TOTAL_COLUMNS}
        | {"total_four": _mean([_four(scores[s][q]) for q in qids])}
        for s in STRATEGY_IDS
    }
    totals = {s: col(s, "total_score") for s in STRATEGY_IDS}
    return {
        "n": len(qids),
        "means": means,
        "friedman": friedman(totals),
        "pairs": {pair_key(a, b): _ci_diff(totals[a], totals[b]) for a, b in PAIRS},
    }


def _ragas_cell(values: dict[str, dict[str, float]]) -> dict | None:
    """Means and Friedman over C1-C3 of one RAGAS metric, on the questions with a value of
    every strategy."""
    qids = _common(values)
    if not qids:
        return None
    lists = {s: [values[s][q] for q in qids] for s in STRATEGY_IDS}
    return {"n": len(qids), "means": {s: _mean(v) for s, v in lists.items()},
            "friedman": friedman(lists)}  # fmt: skip


def _ragas_cells(block: dict | None) -> dict:
    out = {}
    for metric, values in (block or {}).items():
        cell = _ragas_cell(values)
        if cell is not None:
            out[metric] = cell
    return out


def _k0_block(k0: dict[str, dict[str, float]], answers: dict, generator: str, ks: list) -> dict:
    """K0 of one generator: its means and, at every k with answers, RAG minus K0 per strategy on
    the four shared criteria (paired over the questions with values of all three strategies
    and K0, so one n holds for C1-C3 at that k; bootstrap CI), plus the per-criterion mean
    differences (descriptive, as the main K0 table)."""
    qids = sorted(k0)
    means = {c: _mean([k0[q][c] for q in qids]) for c in [*CONTROL_CRITERIA, "total_score"]}
    means["total_four"] = _mean([_four(k0[q]) for q in qids])
    diffs, criteria = {}, {}
    for k in ks:
        scores = answers.get(f"{generator}-k{k}")
        if scores is None:
            continue
        diffs[k], criteria[k] = {}, {}
        common = sorted(set(k0).intersection(*(scores[s] for s in STRATEGY_IDS)))
        for s in STRATEGY_IDS:
            diffs[k][s] = _ci_diff(
                [_four(scores[s][q]) for q in common], [_four(k0[q]) for q in common]
            )
            criteria[k][s] = {
                c: _mean([scores[s][q][c] - k0[q][c] for q in common]) for c in CONTROL_CRITERIA
            }
    return {"n": len(qids), "means": means, "rag_minus_k0": diffs, "criteria_diff": criteria}


def build_stress(inputs: dict) -> dict:
    """The ``stress`` block from `explore.load_stress`: per cell (generator x k) the LLM-only
    answer statistics and the RAGAS answer metrics, the context metrics once per k, K0 and RAG
    minus K0 per generator, Kendall's W over k per generator (the effect curve). A missing cell
    is marked ``missing`` and noted. Every p-value is uncorrected, with ``p_holm`` beside it
    (``p_values``): Holm over the cells' answer tests, per RAGAS answer metric over the cells,
    per context metric over k; ``holm`` holds the family sizes."""
    notes = list(inputs["notes"])
    ks = inputs["ks"]
    conditions = {}
    for name, scores in inputs["answers"].items():
        generator, k = name.split("-k")
        cell: dict = {"generator": generator, "model": inputs["generators"][generator],
                      "k": int(k), "source": inputs["sources"]["conditions"][name]}  # fmt: skip
        stats_cell = None if scores is None else _answer_cell(scores)
        if stats_cell is None:
            if scores is not None:
                notes.append(f"{name}: keine Frage mit Werten aller drei Strategien")
            cell["missing"] = True
        else:
            cell |= stats_cell | {"missing": False}
        cell["ragas"] = _ragas_cells(inputs["ragas"].get(name))
        conditions[name] = cell
    k0 = {}
    for generator, values in inputs["k0"].items():
        k0[generator] = (
            {"missing": True}
            if not values
            else _k0_block(values, inputs["answers"], generator, ks) | {"missing": False}
        )
        k0[generator]["source"] = inputs["sources"]["k0"][generator]
    contexts = {k: _ragas_cells(v) for k, v in inputs["context"].items()}
    holm_sizes = {
        "answers": holm_family([c["friedman"] for c in conditions.values() if not c["missing"]]),
        "ragas": {
            m: holm_family(
                [c["ragas"][m]["friedman"] for c in conditions.values() if m in c["ragas"]]
            )
            for m in STRESS_RAGAS_ANSWER_METRICS
        },
        "context": {
            m: holm_family([v[m]["friedman"] for v in contexts.values() if m in v])
            for m in STRESS_RAGAS_CONTEXT_METRICS
        },
    }
    effect = {
        g: {
            k: None
            if conditions[f"{g}-k{k}"]["missing"]
            else conditions[f"{g}-k{k}"]["friedman"]["kendalls_w"]
            for k in ks
        }
        for g in inputs["generators"]
    }
    return {
        "label": LABEL,
        "p_values": STRESS_P_VALUES,
        "holm": holm_sizes,
        "ci_level": ANALYSIS_CI_LEVEL,
        "rater": LLM_RATER_MODEL,
        "preflight": inputs["preflight"],
        "generators": inputs["generators"],
        "ks": ks,
        "conditions": conditions,
        "context": contexts,
        "context_sources": inputs["sources"]["context"],
        "k0": k0,
        "effect": effect,
        "notes": notes,
    }


# ---------------------------------------------------------------- stress tables


def _cell_name(generator: str, k: int) -> str:
    return f"{generator}-k{k}"


def _k5_source(block: dict) -> str:
    """Where the answer model's k = TOP_K cell comes from, for the source lines."""
    pre = block["preflight"]
    model = block["generators"]["luna"]
    if pre.get("luna_changed"):
        return (f"k = {TOP_K} bei {model}: Antworten neu erzeugt (luna-k{TOP_K}), weil sich das "
                "Modell seit dem Hauptlauf geändert hat")  # fmt: skip
    if pre.get("rerate_main_k5"):
        return (f"k = {TOP_K} bei {model}: Antworten des Hauptlaufs, vom heutigen Richter neu "
                "bewertet (main-k5)")  # fmt: skip
    return f"k = {TOP_K} bei {model}: Antworten und Werte des Hauptlaufs (llm_rater/scores.csv)"


def _two_level(groups: list[tuple[str, int]], columns: list[str]) -> str:
    """A header with group labels over column spans (an empty label spans nothing) and the
    column names below."""
    top, rules, start = [], [], 1
    for label, span in groups:
        top.append(rf"\multicolumn{{{span}}}{{c}}{{{report_tables.latex_escape(label)}}}"
                   if label else " & ".join([""] * span))  # fmt: skip
        if label:
            rules.append(rf"\cmidrule(lr){{{start}-{start + span - 1}}}")
        start += span
    names = " & ".join(report_tables.latex_escape(c) for c in columns)
    return " & ".join(top) + r" \\" + "\n" + "".join(rules) + "\n" + names + r" \\"


def _diff(d: dict) -> str:
    return _f(d["mean_diff"])


def _pct() -> str:
    return fmt_de(100 * ANALYSIS_CI_LEVEL, EXPLORE_LEVEL_DECIMALS)


def _stress_answers_table(block: dict) -> str:
    pair_names = [f"{a}{MINUS}{b}" for a, b in PAIRS]
    n = len(STRATEGY_IDS)
    columns = 1 + n + 3 + len(PAIRS) + 1
    header = _two_level(
        [("", 1), ("Gesamtwert", n), ("Friedman", 3), (f"Differenz ({_pct()}-%-KI)", len(PAIRS)),
         ("", 1)],
        ["k", *STRATEGY_IDS, "W", "p", "p (Holm)", *pair_names, "n"],
    )  # fmt: skip
    rows: list = []
    for i, (g, model) in enumerate(block["generators"].items()):
        rows.append(report_tables._group(model, columns, i == 0))
        for k in block["ks"]:
            c = block["conditions"][_cell_name(g, k)]
            if c["missing"]:
                rows.append([str(k), *[DASH] * (columns - 1)])
                continue
            test = c["friedman"]
            pairs = [c["pairs"][pair_key(a, b)] for a, b in PAIRS]
            rows.append(
                [str(k), *(_f(c["means"][s]["total_score"]) for s in STRATEGY_IDS), _w(test),
                 fmt_p(test.get("p")), fmt_p(test["p_holm"]), *map(_diff, pairs), str(c["n"])]
            )  # fmt: skip
            rows.append(["", *[""] * (n + 3), *map(_ci, pairs), ""])
    reps = _int_de(ANALYSIS_BOOTSTRAP_REPS)
    return latex_table(
        "explore_stress_answers",
        "Gesamtwert je Strategie und Bedingung im Stresstest (explorativ)",
        header,
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. Nur Werte des Sprachmodells ({block['rater']}), in jeder Zelle dasselbe "
        f"Messinstrument; Mittelwerte über n gepaarte Fragen (Skala 0 bis {RUBRIC_MAX_SCORE}). "
        "W: Kendalls W des Friedman-Tests über C1 bis C3; p unkorrigiert; p (Holm): Holm über die "
        f"Familie der {block['holm']['answers']} Bedingungen mit Test. Differenz: erste minus "
        "zweite Strategie mit "
        f"{_pct()}-%-Bootstrap-Intervall über die Fragen ({reps} Wiederholungen). "
        f"{_k5_source(block)}.",
    )


def _ragas_rows(cells: dict, metrics: tuple[str, ...], k: int) -> list[str]:
    row = [str(k)]
    for m in metrics:
        cell = cells.get(m)
        if cell is None:
            row += [DASH] * (len(STRATEGY_IDS) + 1)
        else:
            row += [*(_f(cell["means"][s]) for s in STRATEGY_IDS), _w(cell["friedman"])]
    return row


def _stress_ragas_table(block: dict) -> str:
    n = len(STRATEGY_IDS)
    columns = 1 + 2 * (n + 1)
    strategy_columns = [*STRATEGY_IDS, "W"] * 2

    def header(metrics: tuple[str, ...]) -> str:
        return _two_level(
            [("", 1), *((report_tables.RAGAS_LABELS[m], n + 1) for m in metrics)],
            ["k", *strategy_columns],
        )

    rows: list = []
    for i, (g, model) in enumerate(block["generators"].items()):
        rows.append(report_tables._group(model, columns, i == 0))
        for k in block["ks"]:
            cells = block["conditions"][_cell_name(g, k)]["ragas"]
            rows.append(_ragas_rows(cells, STRESS_RAGAS_ANSWER_METRICS, k))
    rows.append(r"\midrule")
    rows.append(header(STRESS_RAGAS_CONTEXT_METRICS))
    rows.append(r"\midrule")
    rows.append(report_tables._group("Kontext, für beide Generatoren gleich", columns, True))
    for k in block["ks"]:
        rows.append(_ragas_rows(block["context"].get(k, {}), STRESS_RAGAS_CONTEXT_METRICS, k))
    return latex_table(
        "explore_stress_ragas",
        "RAGAS-Werte je Strategie und Bedingung im Stresstest (explorativ)",
        header(STRESS_RAGAS_ANSWER_METRICS),
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. RAGAS mit dem Richter und den Einstellungen des Hauptlaufs (ADR 0047); "
        "Mittelwerte über die Fragen mit Werten aller drei Strategien. W: Kendalls W des "
        "Friedman-Tests über C1 bis C3 (p unkorrigiert und nach Holm je Metrik über die "
        "Bedingungen in explore.json). Die Kontextmetriken "
        f"hängen nur vom Retrieval ab und wurden je k einmal gemessen (mit "
        f"{block['generators']['luna']}). {_k5_source(block)}.",
    )


def _stress_k0_table(block: dict) -> str:
    columns = 2 + len(STRATEGY_IDS)
    header = ["k", *(f"{s} {MINUS} K0" for s in STRATEGY_IDS), "n"]
    rows: list = []
    for i, (g, model) in enumerate(block["generators"].items()):
        k0 = block["k0"][g]
        mean = DASH if k0["missing"] else _f(k0["means"]["total_four"])
        rows.append(report_tables._group(f"{model} (K0: {mean})", columns, i == 0))
        for k in block["ks"]:
            diffs = None if k0["missing"] else k0["rag_minus_k0"].get(k)
            if diffs is None:
                rows.append([str(k), *[DASH] * (columns - 1)])
                continue
            rows.append([str(k), *(_diff(diffs[s]) for s in STRATEGY_IDS),
                         str(diffs[next(iter(STRATEGY_IDS))]["n"])])  # fmt: skip
            rows.append(["", *(_ci(diffs[s]) for s in STRATEGY_IDS), ""])
    return latex_table(
        "explore_stress_k0",
        "Antwortqualität gegenüber der Kontrolle K0 im Stresstest (explorativ)",
        header,
        rows,
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}. Gesamtwert über die vier Kriterien, die K0 und C1 bis C3 teilen (ohne "
        "Quellenbezug); Mittel der gepaarten Differenzen Strategie minus K0 (Antwort ohne "
        f"Retrieval, für jedes k dieselbe) mit {_pct()}-%-Bootstrap-Intervall, deskriptiv, ohne "
        "p-Werte; gepaart über die Fragen mit Werten aller drei Strategien und K0 (n). In "
        "Klammern: Mittel von K0. Nur Werte des Sprachmodells "
        f"({block['rater']}). {_k5_source(block)}; K0 von {block['generators']['luna']}: "
        f"{block['k0']['luna']['source']}.",
    )


def write_stress_tables(block: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = [_stress_answers_table, _stress_ragas_table, _stress_k0_table]
    paths = []
    for name, build in zip(STRESS_TABLE_NAMES, builders, strict=True):
        path = out_dir / name
        path.write_text(build(block), encoding="utf-8")
        paths.append(path)
    return paths


# ---------------------------------------------------------------- stress figures


def _heat_range(values: list[float]) -> tuple[float, float]:
    """The colour range: the data's, rounded outward to FIGURE_STRESS_HEAT_STEP (never wider than
    the scale), so the small differences near the ceiling stay visible; the colour bar says it."""
    step = FIGURE_STRESS_HEAT_STEP
    if not values:
        return 0.0, float(RUBRIC_MAX_SCORE)
    low = max(math.floor(min(values) / step + 1e-9) * step, 0.0)
    high = min(math.ceil(max(values) / step - 1e-9) * step, float(RUBRIC_MAX_SCORE))
    return (low, high) if high > low else (max(low - step, 0.0), low + step)


def _k_label(block: dict, generator: str, k: int) -> str:
    main_answers = generator == "luna" and k == TOP_K and not block["preflight"].get("luna_changed")
    return f"k = {k} (Hauptlauf)" if main_answers else f"k = {k}"


def _stress_heatmap(block: dict, path: Path) -> Path:
    """Mean total score per strategy (rows) and k (columns), one panel per generator, one-hue
    sequential scale over the data range, the value in every cell (colour is never alone); a
    missing cell stays blank with a dash."""
    generators = list(block["generators"])
    ks = block["ks"]
    matrices = {}
    for g in generators:
        cells = [block["conditions"][_cell_name(g, k)] for k in ks]
        matrices[g] = np.array(
            [[np.nan if c["missing"] else c["means"][s]["total_score"] for c in cells]
             for s in STRATEGY_IDS]
        )  # fmt: skip
    finite = [float(v) for m in matrices.values() for v in m.flat if np.isfinite(v)]
    low, high = _heat_range(finite)
    height = FIGURE_STRESS_HEAT_HEIGHT_CM * CM
    fig, grid = plt.subplots(1, len(generators), sharey=True, figsize=(WIDTH, height),
                             squeeze=False)  # fmt: skip
    axes = list(grid[0])
    mesh = None
    for ax, g in zip(axes, generators, strict=True):
        matrix = matrices[g]
        mesh = ax.pcolormesh(np.ma.masked_invalid(matrix), cmap=SEQUENTIAL, vmin=low, vmax=high)
        rows, cols = matrix.shape
        ax.hlines(range(1, rows), 0, cols, colors=FIGURE_EXPLORE_KNOCKOUT,
                  linewidth=FIGURE_STRESS_CELL_GAP)  # fmt: skip
        ax.vlines(range(1, cols), 0, rows, colors=FIGURE_EXPLORE_KNOCKOUT,
                  linewidth=FIGURE_STRESS_CELL_GAP)  # fmt: skip
        ax.set_xlim(0, cols)
        ax.set_ylim(rows, 0)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        for (i, j), v in np.ndenumerate(matrix):
            if not np.isfinite(v):
                ax.text(j + 0.5, i + 0.5, MISSING_MARK, ha="center", va="center",
                        color=FIGURE_MUTED)  # fmt: skip
                continue
            ink = digit_color(SEQUENTIAL((v - low) / (high - low)))  # WCAG, never a fixed cut
            ax.text(j + 0.5, i + 0.5, fmt_de(v, FIGURE_STRESS_CELL_DECIMALS), ha="center",
                    va="center", color=ink)  # fmt: skip
        ax.set_xticks(np.arange(cols) + 0.5, [_k_label(block, g, k) for k in ks])
        ax.set_title(short_model(block["generators"][g]), loc="left",
                     fontsize=plt.rcParams["font.size"])  # fmt: skip
    axes[0].set_yticks(np.arange(len(STRATEGY_IDS)) + 0.5, list(STRATEGY_IDS))
    _mark_explorative(axes[-1])
    assert mesh is not None  # one panel per generator, at least one
    bar = fig.colorbar(mesh, ax=axes, **FIGURE_STRESS_COLORBAR)
    bar.set_label("Gesamtwert (Mittel)")  # the scale 0-2 is in the caption: 5 cm are short
    bar.outline.set_visible(False)
    bar.ax.yaxis.set_major_locator(MultipleLocator(FIGURE_STRESS_HEAT_TICK))
    _de_axis(bar.ax.yaxis, FIGURE_EXPLORE_AXIS_DECIMALS)
    return _save(fig, path)


def stress_effect_rows(block: dict) -> dict[str, list[tuple[str, int, dict | None]]]:
    """generator -> [(pair key, k, the condition's stored interval or None)], pairs in PAIRS
    order, k ascending: the rows of the stress effect figure."""
    out = {}
    for g in block["generators"]:
        rows = []
        for a, b in PAIRS:
            for k in block["ks"]:
                c = block["conditions"].get(_cell_name(g, k)) or {"missing": True}
                key = pair_key(a, b)
                rows.append((key, k, None if c.get("missing") else c["pairs"][key]))
        out[g] = rows
    return out


def forest_layout(groups: list[tuple[str, list[str]]]) -> tuple[list[float], list, float]:
    """Rows of a grouped forest plot: per group a heading row, then its rows, groups apart by
    FIGURE_DIFF_GROUP_GAP. Returns the y of every row in order (headings included), their
    labels as (text, is_heading) and the bottom edge, FIGURE_DIFF_LABEL_ROOM below the last row
    (the margin labels get a row of their own). Rows sit one unit apart: too close for a value
    above each mean, so grouped forests leave the values to their tables."""
    ys, labels, y = [], [], 0.0
    for i, (heading, rows) in enumerate(groups):
        if i:
            y += FIGURE_DIFF_GROUP_GAP
        ys.append(y)
        labels.append((heading, True))
        for row in rows:
            y += 1
            ys.append(y)
            labels.append((row, False))
        y += 1
    return ys, labels, y - 1 + FIGURE_DIFF_LABEL_ROOM


def forest_ticks(ax, ys: list[float], labels: list) -> None:
    """The row labels of `forest_layout`: headings in italics (as the class figures)."""
    ax.set_yticks(ys, [text for text, _ in labels])
    for tick, (_, heading) in zip(ax.get_yticklabels(), labels, strict=True):
        if heading:
            tick.set_fontstyle("italic")


def forest_height(rows: int, groups: int) -> float:
    """Figure height (inches) of a grouped forest plot with this many rows (headings included):
    every row, the gaps between groups and the room of the margin labels at the same row height."""
    units = rows + (groups - 1) * FIGURE_DIFF_GROUP_GAP + FIGURE_DIFF_LABEL_ROOM
    return (FIGURE_DIFF_BASE_CM + units * FIGURE_DIFF_ROW_CM) * CM


def _stress_effect(block: dict, path: Path) -> Path:
    """Paired differences of the answer total per strategy pair and k with the stored interval,
    one panel per generator, in the common frame of the difference figures (equivalence margins
    for orientation; the stress test has no equivalence test of its own). A missing cell is a
    dash. Replaces Kendall's W (30.11.2026): differences in points read on the scale of the
    thesis, W near zero said nothing a reader could place."""
    rows = stress_effect_rows(block)
    level = fmt_de(100 * block["ci_level"], EXPLORE_LEVEL_DECIMALS)
    # "k = 5" alone: only one generator's k = 5 is the main run, the rows are shared (caption)
    groups = [(_pair_label(a, b), [f"k = {k}" for k in block["ks"]]) for a, b in PAIRS]
    ys, labels, bottom = forest_layout(groups)
    fig, grid = plt.subplots(1, len(rows), sharey=True, squeeze=False,
                             figsize=(WIDTH, forest_height(len(ys), len(groups))))  # fmt: skip
    axes = list(grid[0])
    value_ys = [y for y, (_, heading) in zip(ys, labels, strict=True) if not heading]
    for ax, (g, entries) in zip(axes, rows.items(), strict=True):
        diff_frame(ax, -FIGURE_EXPLORE_ROW_PAD, bottom, level)
        for y, (_, _, entry) in zip(value_ys, entries, strict=True):
            diff_row(ax, y, entry, label=False)
        ax.set_title(short_model(block["generators"][g]), loc="left",
                     fontsize=plt.rcParams["font.size"])  # fmt: skip
    forest_ticks(axes[0], ys, labels)
    _mark_explorative(axes[-1])
    return _save(fig, path)


def write_stress_figures(block: dict, out_dir: Path, notes: list[str]) -> list[Path]:
    _style(notes)
    out_dir.mkdir(parents=True, exist_ok=True)
    heatmap, effect = (out_dir / name for name in STRESS_FIGURE_NAMES)
    return [_stress_heatmap(block, heatmap), _stress_effect(block, effect)]
