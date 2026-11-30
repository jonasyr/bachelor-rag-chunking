"""Robustness of the exploratory analysis (explorativ, ADR 0052, addendum 30.11.2026).

No API, no new data: H2 within the questions (does the answer follow the retrieval, question by
question and pair by pair?), the judge's validity per check and per strategy on the answers both
raters scored, and a finer answer measure (key-point coverage, decline rate, exact sign test).
Inputs come from the checked loaders only (`explore.load_robustness`). The check rows carry the
blinded codes; nothing here copies a code into the block, only question IDs and strategy names.
"""

from __future__ import annotations

from scipy.stats import binomtest

from config import ANALYSIS_BOOTSTRAP_REPS, ANALYSIS_SEED, EXPLORE_TOST_LEVEL, STRATEGY_IDS, TOP_K
from explore_classes import _ZERO, judge_effect, totals
from explore_report import PAIRS, pair_key
from explore_retrieval import LABEL, curves
from scoring_rules import CHECKS
from stats import mean_diff_ci, spearman

SIGNS = ("-", "0", "+")
SHARES = ("follows", "same_answer", "opposite")
# the critical event of each check, dichotomised (spec, decisions after review): "yes" for the
# yes/no checks; the three-level checks count everything but their best level
NOT_EVENT = {"grounded": "all", "hallucination": "none"}
POINT_EVENT = "missing"  # key points, pooled over every point of every paired answer
# the events as explore.json and explore_judge_checks.tex name them (German, like the thesis)
EVENT_LABELS = {"grounded": "nicht voll belegt", "hallucination": "vorhanden"}
YES_EVENT_LABEL = "ja"
POINT_EVENT_LABEL = "fehlt"
NULL_SHARE = 0.5  # the sign test's null hypothesis: a win as likely as a loss
MISSING_CELL_NOTE = "fehlt, in H2 innerhalb der Fragen leer"
JUDGE_CHECKS_NOTE = "Prüffragen beider Bewerter fehlen: Vierfeldertafeln je Prüffrage entfallen"
JUDGE_STRATEGY_NOTE = (
    "Gesamtwerte von Mensch oder Sprachmodell fehlen: Bewerter und Strategie entfällt"
)


def _sign(x: float) -> str:
    """'-', '0' or '+'; within ``_ZERO`` of 0 is 0 (totals are multiples of 0.2, recall a
    fraction: equal values differ only by float rounding)."""
    return "+" if x > _ZERO else "-" if x < -_ZERO else "0"


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


# ---------------------------------------------------------------- H2 within the questions


def _summary(diffs: list[tuple[float, float]]) -> dict:
    """Sign table (retrieval sign -> answer sign -> count) of (Δrecall, Δtotal) pairs, and among
    the pairs with differing retrieval (the denominator) how often the answer follows (same
    direction), stays the same or goes the opposite way; shares None without such a pair."""
    signs: dict[str, dict[str, int]] = {r: dict.fromkeys(SIGNS, 0) for r in SIGNS}
    for dr, dt in diffs:
        signs[_sign(dr)][_sign(dt)] += 1
    follows = signs["-"]["-"] + signs["+"]["+"]
    same = signs["-"]["0"] + signs["+"]["0"]
    opposite = signs["-"]["+"] + signs["+"]["-"]
    differing = follows + same + opposite
    counts = {"follows": follows, "same_answer": same, "opposite": opposite}
    return {
        "signs": signs,
        "n_pairs": len(diffs),
        "differing": differing,
        **counts,
        "shares": {k: (v / differing if differing else None) for k, v in counts.items()},
        # descriptive only: the three pairs of a question are dependent, so no p (spec)
        "rho": spearman([d[0] for d in diffs], [d[1] for d in diffs])["rho"],
    }


def h2_within(retrieval: dict[str, dict[str, float]], answers: dict[str, dict[str, float]]) -> dict:
    """Per strategy pair (``PAIRS``, a - b) and question with both values in both maps: Δrecall
    and Δtotal, with their `_summary` per pair; the same summary pooled over every pair and
    question (``n_pairs`` = number of question pairs)."""
    pairs, pooled = {}, []
    for a, b in PAIRS:
        qids = sorted(set(retrieval[a]) & set(retrieval[b]) & set(answers[a]) & set(answers[b]))
        differences = {
            q: {"recall": retrieval[a][q] - retrieval[b][q], "total": answers[a][q] - answers[b][q]}
            for q in qids
        }
        diffs = [(d["recall"], d["total"]) for d in differences.values()]
        pooled += diffs
        pairs[pair_key(a, b)] = {"differences": differences, **_summary(diffs)}
    return _summary(pooled) | {"pairs": pairs}


# ---------------------------------------------------------------- judge validity


def _event(check: str, value: str) -> bool:
    return value != NOT_EVENT[check] if check in NOT_EVENT else value == "yes"


def _two_by_two(pairs: list[tuple[bool, bool]]) -> dict:
    """Counts of (human, LLM) events and the positive agreement 2·both / (human + LLM), None
    when neither rater ever saw the event (undefined, not 0)."""
    both = sum(h and m for h, m in pairs)
    human_only = sum(h and not m for h, m in pairs)
    llm_only = sum(m and not h for h, m in pairs)
    denominator = 2 * both + human_only + llm_only
    return {
        "both": both,
        "human_only": human_only,
        "llm_only": llm_only,
        "neither": len(pairs) - both - human_only - llm_only,
        "n": len(pairs),
        "positive_agreement": 2 * both / denominator if denominator else None,
    }


def judge_checks(paired: list[dict]) -> dict:
    """Per check (``scoring_rules.CHECKS`` order) the 2x2 table of human and LLM on the critical
    event (yes; ``grounded`` not "all"; ``hallucination`` not "none"), and the key points pooled
    (event "missing"), from ``data.llm_rating["paired"]`` (first = human, second = LLM)."""
    checks = {
        c: _two_by_two([(_event(c, p["checks"][c][0]), _event(c, p["checks"][c][1]))
                        for p in paired])
        | {"event": EVENT_LABELS.get(c, YES_EVENT_LABEL)}
        for c in CHECKS
    }  # fmt: skip
    points = [(h == POINT_EVENT, m == POINT_EVENT) for p in paired for h, m in p["points"]]
    return {
        "n_answers": len(paired),
        "checks": checks,
        "points": _two_by_two(points) | {"event": POINT_EVENT_LABEL},
    }


def _ci(a: list[float], b: list[float]) -> dict:
    return mean_diff_ci(a, b, ANALYSIS_BOOTSTRAP_REPS, EXPLORE_TOST_LEVEL, ANALYSIS_SEED)


def judge_strategy(
    human: dict[str, dict[str, float]] | None, llm: dict[str, dict[str, float]] | None
) -> dict | None:
    """On the questions the author rated (every strategy rated by both): per strategy the mean
    total LLM minus human with the bootstrap CI, and per pair (``PAIRS``) the difference of the
    strategy differences, LLM minus human (`explore_classes.judge_effect`). None without a set
    or a common question."""
    if human is None or llm is None:
        return None
    qids = sorted(set.intersection(*(set(human[s]) & set(llm[s]) for s in STRATEGY_IDS)))
    if not qids:
        return None
    human = {s: {q: human[s][q] for q in qids} for s in STRATEGY_IDS}
    llm = {s: {q: llm[s][q] for q in qids} for s in STRATEGY_IDS}
    pairs = judge_effect(human, llm, PAIRS)
    if pairs is None:
        return None
    return {
        "n_questions": len(qids),
        "strategies": {
            s: _ci([llm[s][q] for q in qids], [human[s][q] for q in qids]) for s in STRATEGY_IDS
        },
        "pairs": pairs,
    }


# ---------------------------------------------------------------- finer answer measure


def _coverage(key: tuple[str, str], row: dict) -> float:
    """Share of covered key points; a declined answer covers nothing (0). An error names the
    question and strategy, never the blinded code."""
    if row["declines"] == "yes":
        return 0.0
    if not row["points"]:
        raise ValueError(f"{key[0]}/{key[1]}: no key point marks")
    return row["points"].count("covered") / len(row["points"])


def sign_test(a: list[float], b: list[float]) -> dict:
    """Exact two-sided binomial test of the wins (a > b) among the untied pairs; p None if every
    pair is tied."""
    wins = sum(_sign(x - y) == "+" for x, y in zip(a, b, strict=True))
    losses = sum(_sign(x - y) == "-" for x, y in zip(a, b, strict=True))
    n = wins + losses
    p = binomtest(wins, n, NULL_SHARE, alternative="two-sided").pvalue if n else None
    return {"wins": wins, "losses": losses, "ties": len(a) - n, "n": n,
            "p": None if p is None else float(p)}  # fmt: skip


def finer(checks: dict[tuple[str, str], dict], scores: dict[str, dict[str, float]]) -> dict:
    """Per strategy the mean key-point coverage (`_coverage`) and the decline rate over its
    rated answers; per pair the exact sign test of the totals over the questions both have."""
    strategies = {}
    for s in STRATEGY_IDS:
        keys = [key for key in sorted(checks) if key[1] == s]
        rows = [checks[key] for key in keys]
        declines = sum(r["declines"] == "yes" for r in rows)
        strategies[s] = {
            "coverage": _mean([_coverage(key, checks[key]) for key in keys]),
            "declines": declines,
            "decline_rate": declines / len(rows) if rows else None,
            "n": len(rows),
        }
    pairs = {}
    for a, b in PAIRS:
        qids = sorted(set(scores[a]) & set(scores[b]))
        pairs[pair_key(a, b)] = sign_test(
            [scores[a][q] for q in qids], [scores[b][q] for q in qids]
        )
    return {"strategies": strategies, "pairs": pairs}


# ---------------------------------------------------------------- the robustness block


def _complete(checks: dict | None, qids: list[str]) -> bool:
    return checks is not None and all((q, s) in checks for q in qids for s in STRATEGY_IDS)


def _finer_set(
    name: str, checks: dict | None, scores: dict | None, qids: list[str], notes: list[str]
) -> dict | None:
    """`finer` of one score set, or None with a note when its checks or totals are missing or
    do not cover every answer of C1 to C3 (never estimated from a part)."""
    if checks is None or scores is None:
        notes.append(
            f"{name}: Prüfzeilen oder Gesamtwerte fehlen, Kernpunkte und Vorzeichentest entfallen"
        )
        return None
    if not _complete(checks, qids):
        notes.append(
            f"{name}: Prüfzeilen unvollständig (nicht alle {len(qids)} Fragen mal "
            f"{len(STRATEGY_IDS)} Strategien), Kernpunkte und Vorzeichentest entfallen"
        )
        return None
    return finer({k: v for k, v in checks.items() if k[1] in STRATEGY_IDS}, scores)


def build_robustness(inputs: dict) -> dict:
    """The ``robustness`` block of ``explore.json`` (`explore.load_robustness`): H2 within the
    questions for the mixed set at k = ``TOP_K`` and for every stress cell at its k (recall of
    the main ranking's prefix; a missing cell ``None`` and noted), the judge's 2x2 tables per
    check and its effect per strategy, the finer answer measure of the mixed and the LLM set."""
    notes = list(inputs["notes"])
    answers = inputs["answers"]
    cells = {name: int(name.split("-k")[1]) for name in answers}
    ks = tuple(sorted({TOP_K, *cells.values()}))
    by_k = curves(inputs["ranked"], inputs["wanted"], ks)
    qids = sorted({q for q, _ in inputs["ranked"]})  # the order of the curves' lists
    recall = {
        k: {s: dict(zip(qids, by_k[s][k]["recall"], strict=True)) for s in STRATEGY_IDS} for k in ks
    }
    h2_cells = {}
    for name, k in cells.items():
        if answers[name] is None:
            notes.append(f"{name}: {MISSING_CELL_NOTE}")
            h2_cells[name] = None
        else:
            h2_cells[name] = h2_within(recall[k], totals(answers[name])) | {"k": k}
    mixed, llm = inputs["scores"]["hybrid"], inputs["scores"]["llm"]
    paired = inputs["paired"]
    if paired is None:
        notes.append(JUDGE_CHECKS_NOTE)
    judge = judge_strategy(inputs["human"], llm)
    if judge is None:
        notes.append(JUDGE_STRATEGY_NOTE)
    answer_qids = sorted(set().union(*(set(mixed[s]) for s in STRATEGY_IDS)))
    return {
        "label": LABEL,
        "ci_level": EXPLORE_TOST_LEVEL,
        "generators": inputs["generators"],
        "h2_within": {
            "mixed": h2_within(recall[TOP_K], mixed) | {"k": TOP_K},
            "cells": h2_cells,
        },
        "judge_checks": None if paired is None else judge_checks(paired),
        "judge_strategy": judge,
        "finer": {
            "hybrid": _finer_set("Gemischter Satz", inputs["checks"], mixed, answer_qids, notes),
            "llm": _finer_set("Nur Sprachmodell", inputs["checks_llm"], llm, answer_qids, notes),
        },
        "sources": inputs["sources"],
        "notes": notes,
    }
