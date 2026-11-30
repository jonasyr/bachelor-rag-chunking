"""LaTeX tables and PDF figures of the question-class analysis (explorativ, ADR 0052, addendum
30.11.2026).

Formats the ``classes`` block of `explore_classes.build_classes`; computes nothing new. Tables
follow `report_tables.latex_table` and the exploratory tables of `explore_report` (German numbers,
"explorativ" in title and source line); every source line says the groups were analysed after
seeing the data, and no table or figure shows a p-value per group (ADR 0044).
"""

from __future__ import annotations

from pathlib import Path

import report_tables
from config import (
    ANALYSIS_BOOTSTRAP_REPS,
    EXPLORE_CLASS_COMPARISONS,
    EXPLORE_CLASS_JUDGE_DECIMALS,
    EXPLORE_CLASS_JUDGE_EFFECT,
    EXPLORE_CLASS_PERMUTATIONS,
    EXPLORE_CLASS_RECALL_KS,
    EXPLORE_CLASS_TOKEN_KS,
    EXPLORE_LEVEL_DECIMALS,
    LLM_RATER_MODEL,
    RUBRIC_CRITERIA,
    RUBRIC_MAX_SCORE,
    STRATEGY_IDS,
    TOP_K,
)
from explore_report import (
    EXPLORATIVE,
    _cell_name,
    _ci,
    _f,
    _int_de,
    _two_level,
    pair_key,
)
from report_tables import CRITERION_LABELS, DASH, MINUS, fmt_de, fmt_p, latex_table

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
POST_HOC = "Gruppen nach Sicht der Daten ausgewertet; Richtung vorab in H3"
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
    return "; ".join(parts)


def _judge_effect() -> str:
    e = EXPLORE_CLASS_JUDGE_EFFECT

    def num(x: float) -> str:
        return fmt_de(x, EXPLORE_CLASS_JUDGE_DECIMALS)

    level = fmt_de(100 * e["level"], EXPLORE_LEVEL_DECIMALS)
    return (
        f"Auf den {e['n']} vom Autor bewerteten Fragen bewertet das Sprachmodell C3 gegenüber C1 "
        f"um {num(e['mean'])} Punkte günstiger als der Autor ({level}-%-KI [{num(e['low'])}; "
        f"{num(e['high'])}]); ein Teil eines Vorsprungs von C3 in den Zellen des Sprachmodells "
        "kann also vom Richter kommen, daher der gemischte Satz als Referenz."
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
        values, intervals = [level], [f"n = {d['n']}"]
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
        "l" + "r" * (columns - 1),
        f"{EXPLORATIVE}; {POST_HOC}. Mittlere Differenz des Gesamtwerts (Skala 0 bis "
        f"{RUBRIC_MAX_SCORE}) je Frage, darunter das {level}-%-Bootstrap-Intervall über die "
        f"Fragen ({_int_de(ANALYSIS_BOOTSTRAP_REPS)} Wiederholungen). Hauptzelle: Werte des "
        f"Sprachmodells ({LLM_RATER_MODEL}) für {block['generators']['luna']} bei k = {TOP_K} "
        f"({_main_cell()}); Gemischt: gemischter Satz des Hauptlaufs, nur als Referenz. "
        f"vorn/hinten: in wie vielen der {cells} Zellen des Stresstests (zwei Generatoren, "
        "drei k, nur Werte des Sprachmodells) C3 im Mittel vorn bzw. hinten liegt, von den "
        f"verfügbaren Zellen. Keine p-Werte je Gruppe. {_judge_effect()} Globaler Test je "
        "Gliederung und Vergleich (Kruskal-Wallis über die Gruppen, Einheit Frage: Mittel ihrer "
        f"Differenz über die Zellen; p aus {_int_de(EXPLORE_CLASS_PERMUTATIONS)} Permutationen, "
        f"unkorrigiert und nach Holm über die vier Tests): {_global_tests(block)}.",
    )


# ---------------------------------------------------------------- mechanism tables


def _long_rows(block: dict, key: str, values) -> callable:
    """Long format: per level one row per strategy (C1-C3), the level and its n in the first."""

    def row(dimension: str, level: str) -> list:
        n = block["groups"][dimension][level]
        entry = block[key][dimension][level]
        return [
            [f"{level} ({n})" if i == 0 else "", s, *values(entry[s])]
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
        f"{EXPLORATIVE}; {POST_HOC}. Mittelwerte über die Fragen der Gruppe (n). R@k: Recall der "
        "ersten k Chunks der Rangliste des Hauptlaufs (Hauptregel der Relevanz); Tokens: Summe "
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
        f"{EXPLORATIVE}; {POST_HOC}. Je Zelle das Mittel über die Fragen der Gruppe mit Werten "
        f"aller drei Strategien, dann das Mittel über {_cells_used(block)}; nur Werte des "
        f"Sprachmodells ({LLM_RATER_MODEL}), Kriterien 0 bis {RUBRIC_MAX_SCORE}: {legend}; "
        "Gesamtwert: Mittel der fünf Kriterien.",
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
        rows.append(report_tables._group(model, columns, i == 0))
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
        f"{EXPLORATIVE}; {POST_HOC}. Mittlerer Gesamtwert je Zelle des Stresstests (nur Werte "
        f"des Sprachmodells, {LLM_RATER_MODEL}) und im gemischten Satz. Router: für jede Frage "
        "die Strategie, die bei den anderen Fragen desselben Fragetyps (bzw. derselben "
        "Konstruktionsklasse) im Mittel am besten war (Leave-one-question-out; Gleichstand: "
        "C1 vor C2 vor C3). Der Fragetyp ist hier aus dem Katalog bekannt; ein echter Router "
        "müsste ihn zur Laufzeit erkennen, der Wert ist also optimistisch. Orakel: je Frage die "
        "beste der drei Strategien, nur eine Grenze, nicht erreichbar. Router "
        f"{MINUS} beste: Router (Typ) minus beste Einzelstrategie der Zelle, darunter das "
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
