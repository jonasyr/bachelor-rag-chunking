"""LaTeX tables of the robustness analysis (explorativ, ADR 0052, addendum 30.11.2026).

Formats the ``robustness`` block of `explore_robust.build_robustness`; computes nothing new.
Tables follow `report_tables.latex_table` and the exploratory tables of `explore_report` (German
numbers, "explorativ" in title and source line, a dash for every missing value). The raters are
"manuell" (the manual rating) and "LLM", as in ``agreement_llm.tex``; no table names a person
or a code.
"""

from __future__ import annotations

from pathlib import Path

import report_tables
from config import ANALYSIS_BOOTSTRAP_REPS, EXPLORE_LEVEL_DECIMALS, RUBRIC_MAX_SCORE, STRATEGY_IDS
from explore_report import (
    EXPLORATIVE,
    PAIRS,
    SCORE_SET_SHORT,
    _ci,
    _f,
    _int_de,
    _two_level,
    pair_key,
)
from explore_robust import NOT_EVENT, SIGNS
from report_tables import CHECK_LABELS, DASH, MINUS, fmt_de, fmt_p, latex_table, model_name
from scoring_rules import CHECKS

ROBUST_TABLE_NAMES = [
    "explore_h2_within.tex", "explore_judge_checks.tex", "explore_judge_strategy.tex",
    "explore_finer.tex",
]  # fmt: skip
SIGN_LABELS = {"-": MINUS, "0": "0", "+": "+"}
POINTS_LABEL = "Kernpunkte (gepoolt)"
# heads of explore_judge_checks.tex that fit 17 cm (the older "Sprachmodell" forms overflowed)
RATER_SHORT = {"manuell": "manuell", "LLM": "LLM"}
AGREEMENT_SHORT = "PÜ"
MIXED_LABEL = "Hauptlauf, gemischter Satz"
# German names of the answer options of the three-level checks (Tab. "Prüffragen" of the thesis)
OPTION_LABELS = {"all": "alle", "some": "einige", "none": "keine"}


def _level(block: dict) -> str:
    return fmt_de(100 * block["ci_level"], EXPLORE_LEVEL_DECIMALS)


def _pair(a: str, b: str) -> str:
    return f"{a} {MINUS} {b}"


# ---------------------------------------------------------------- explore_h2_within.tex

H2_COLUMNS = 2 + len(SIGNS) ** 2 + 3 + 1


def _h2_row(label: str, h: dict | None) -> list[str]:
    if h is None:
        return [label, *[DASH] * (H2_COLUMNS - 1)]
    signs = [str(h["signs"][r][a]) for r in SIGNS for a in SIGNS]
    shares = [_f(h["shares"][k]) for k in ("follows", "same_answer", "opposite")]
    return [label, str(h["n_pairs"]), *signs, *shares, _f(h["rho"])]


def _h2_table(block: dict) -> str:
    h2 = block["h2_within"]
    groups = [(f"ΔRecall {op}", len(SIGNS)) for op in ("< 0", "= 0", "> 0")]
    header = _two_level(
        [("", 2), *groups, ("Anteil bei ΔRecall ≠ 0", 3), ("", 1)],
        ["Bedingung", "n", *[SIGN_LABELS[s] for s in SIGNS] * len(SIGNS), "folgt", "gleich",
         "gegen", "ρ"],
    )  # fmt: skip
    rows: list = [report_tables._group(MIXED_LABEL, H2_COLUMNS, True)]
    rows.append(_h2_row(f"k = {h2['mixed']['k']}", h2["mixed"]))
    for generator, model in block["generators"].items():
        rows.append(report_tables._group(model_name(model), H2_COLUMNS, False))
        for name, cell in h2["cells"].items():
            if name.split("-k")[0] == generator:
                rows.append(_h2_row(f"k = {name.split('-k')[1]}", cell))
    return latex_table(
        "explore_h2_within",
        "Retrieval und Antwort innerhalb der Fragen (explorativ)",
        header,
        rows,
        "l" + "r" * (H2_COLUMNS - 1),
        f"{EXPLORATIVE}. Je Frage und Strategiepaar ({len(PAIRS)} Paare je Frage, erste minus "
        "zweite Strategie) die Differenz im Recall bei dem k der Zeile (Präfix der Rangliste des "
        "Hauptlaufs) und im Gesamtwert. n: Zahl dieser Paare. Spalten "
        f"{MINUS}/0/+ unter ΔRecall: Vorzeichen der Differenz des Gesamtwerts (volle "
        "Vorzeichentafel). Anteile unter den Paaren mit unterschiedlichem Recall (Nenner: alle "
        "diese Paare): Antwort folgt dem Retrieval (gleiche Richtung), bleibt gleich oder geht "
        "gegenläufig. ρ: Spearmans Korrelation der beiden Differenzen, rein beschreibend, ohne p "
        "(die drei Paare einer Frage sind abhängig), nicht definiert bei konstanter Differenz. "
        "Ohne Paar mit unterschiedlichem Recall keine Anteile. Hauptlauf: gemischter Satz. "
        "Stresstest: nur Werte des LLM je Generator.",
    )


# ---------------------------------------------------------------- explore_judge_checks.tex

JUDGE_CHECK_COLUMNS = 8


def _check_row(label: str, event: str, t: dict | None) -> list[str]:
    if t is None:
        return [label, DASH, *[DASH] * (JUDGE_CHECK_COLUMNS - 2)]
    counts = [str(t[k]) for k in ("both", "human_only", "llm_only", "neither")]
    return [label, event, *counts, _f(t["positive_agreement"]), str(t["n"])]


def _judge_checks_table(block: dict) -> str:
    j = block["judge_checks"]
    rows: list = [
        _check_row(
            CHECK_LABELS[c],
            "" if j is None else j["checks"][c]["event"],
            None if j is None else j["checks"][c],
        )
        for c in CHECKS
    ]
    rows.append(
        _check_row(
            POINTS_LABEL,
            "" if j is None else j["points"]["event"],
            None if j is None else j["points"],
        )
    )
    m, sm = RATER_SHORT["manuell"], RATER_SHORT["LLM"]
    answers = DASH if j is None else str(j["n_answers"])
    return latex_table(
        "explore_judge_checks",
        "Prüffragen: manuelle Bewertung und LLM (explorativ)",
        ["Prüffrage", "Ereignis", "beide", f"nur {m}", f"nur {sm}", "keiner", AGREEMENT_SHORT,
         "n"],
        rows,
        "ll" + "r" * (JUDGE_CHECK_COLUMNS - 2),
        f"{EXPLORATIVE}. Auf den {answers} Antworten, die manuell und vom LLM "
        "bewertet wurden: Vierfeldertafel je Prüffrage auf ihrem Ereignis. Ereignis der "
        "Ja/Nein-Prüffragen: ja. Die dreistufigen Prüffragen sind auf das kritische Ereignis "
        f"verdichtet: {CHECK_LABELS['grounded']} nicht „{OPTION_LABELS[NOT_EVENT['grounded']]}“ "
        f"(nicht voll belegt), {CHECK_LABELS['hallucination']} nicht "
        f"„{OPTION_LABELS[NOT_EVENT['hallucination']]}“ (vorhanden). Kernpunkte über alle Punkte "
        "gepoolt, Ereignis „fehlt“ (n: Zahl der Punkte). "
        f"{AGREEMENT_SHORT}: Positivübereinstimmung, 2 · beide "
        "/ (Ereignisse laut manueller Bewertung + Ereignisse laut LLM), ohne Ereignis bei beiden "
        f"nicht definiert ({DASH}).",
    )  # fmt: skip


# ---------------------------------------------------------------- explore_judge_strategy.tex


def _ci_row(label: str, ci: dict | None) -> list[str]:
    if ci is None:
        return [label, DASH, DASH, DASH]
    return [label, _f(ci["mean_diff"]), _ci(ci), str(ci["n"])]


def _judge_strategy_table(block: dict) -> str:
    j = block["judge_strategy"]
    level = _level(block)
    rows: list = [report_tables._group("Je Strategie: LLM minus manuell", 4, True)]
    rows += [_ci_row(s, None if j is None else j["strategies"][s]) for s in STRATEGY_IDS]
    rows.append(report_tables._group("Je Paar: Differenz der Strategiedifferenzen", 4, False))
    rows += [
        _ci_row(_pair(a, b), None if j is None else j["pairs"][pair_key(a, b)]) for a, b in PAIRS
    ]
    return latex_table(
        "explore_judge_strategy",
        "Bewerter und Strategie (explorativ)",
        ["Strategie/Paar", "Differenz", f"{level}-%-Intervall", "n"],
        rows,
        "lrrr",
        f"{EXPLORATIVE}. Auf den Fragen, die manuell und vom LLM bewertet wurden (n). Je "
        f"Strategie: mittlerer Gesamtwert (Skala 0 bis {RUBRIC_MAX_SCORE}) laut LLM "
        "minus laut manueller Bewertung. Je Paar: Differenz erste minus zweite Strategie laut LLM "
        "minus dieselbe Differenz laut manueller Bewertung. Ein positiver Wert heißt, das LLM "
        "bewertet die erste Strategie günstiger als die manuelle Bewertung. "
        f"{level}-%-Bootstrap-Intervall über die Fragen "
        f"({_int_de(ANALYSIS_BOOTSTRAP_REPS)} Wiederholungen).",
    )


# ---------------------------------------------------------------- explore_finer.tex

FINER_COLUMNS = 8


def _finer_rows(f: dict | None) -> list:
    rows: list = []
    for s in STRATEGY_IDS:
        if f is None:
            rows.append([s, DASH, DASH, "", "", "", "", DASH])
            continue
        st = f["strategies"][s]
        rows.append([s, _f(st["coverage"]), _f(st["decline_rate"]), "", "", "", "", str(st["n"])])
    for a, b in PAIRS:
        if f is None:
            rows.append([_pair(a, b), "", "", DASH, DASH, DASH, DASH, DASH])
            continue
        t = f["pairs"][pair_key(a, b)]
        rows.append(
            [_pair(a, b), "", "", str(t["wins"]), str(t["losses"]), str(t["ties"]),
             fmt_p(t["p"]), str(t["n"])]
        )  # fmt: skip
    return rows


def _finer_table(block: dict) -> str:
    rows: list = []
    for i, (name, f) in enumerate(block["finer"].items()):
        rows.append(report_tables._group(SCORE_SET_SHORT[name], FINER_COLUMNS, i == 0))
        rows += _finer_rows(f)
    return latex_table(
        "explore_finer",
        "Kernpunkte, Ablehnungen und Vorzeichentest (explorativ)",
        ["Strategie/Paar", "Kernpunkte", "Ablehnungen", "Erste besser", "Zweite besser",
         "Gleich", "p", "n"],
        rows,
        "l" + "r" * (FINER_COLUMNS - 1),
        f"{EXPLORATIVE}. Kernpunkte: mittlerer Anteil abgedeckter Kernpunkte je Antwort, eine "
        "Ablehnung zählt 0. Ablehnungen: Anteil der Antworten mit Ablehnung. n: Zahl der "
        "Antworten. Je Paar der exakte zweiseitige Vorzeichentest (Binomialtest) des "
        "Gesamtwerts über die Fragen mit ungleichem Wert (n), Gleichstände bleiben draußen, p "
        "unkorrigiert. Gemischter Satz: Prüfzeilen hinter den Werten der Hauptauswertung. Nur "
        "LLM: Werte des LLM für alle Antworten.",
    )  # fmt: skip


def write_robust_tables(block: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = [_h2_table, _judge_checks_table, _judge_strategy_table, _finer_table]
    paths = []
    for name, build in zip(ROBUST_TABLE_NAMES, builders, strict=True):
        path = out_dir / name
        path.write_text(build(block), encoding="utf-8")
        paths.append(path)
    return paths
