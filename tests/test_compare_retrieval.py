"""scripts/compare_retrieval.py: accepts only score rounding within the configured tolerance."""

import importlib.util
from pathlib import Path

from config import REPRODUCE_SCORE_TOLERANCE

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "compare_retrieval.py"
spec = importlib.util.spec_from_file_location("compare_retrieval", SCRIPT)
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


def row(score: str, rank: str = "1", relevant: str = "1") -> dict:
    return {"question_id": "q1", "strategy": "C1", "rank": rank, "chunk_id": "c1",
            "score": score, "is_relevant": relevant}  # fmt: skip


def test_identical_rows_pass():
    assert compare.same_but_scores([row("0.5")], [row("0.5")])


def test_score_within_the_tolerance_passes():
    shifted = f"{0.5 + REPRODUCE_SCORE_TOLERANCE / 2:.9f}"
    assert compare.same_but_scores([row("0.5")], [row(shifted)])


def test_score_beyond_the_tolerance_fails():
    shifted = f"{0.5 + REPRODUCE_SCORE_TOLERANCE * 2:.9f}"
    assert not compare.same_but_scores([row("0.5")], [row(shifted)])


def test_other_columns_must_match_exactly():
    assert not compare.same_but_scores([row("0.5")], [row("0.5", rank="2")])
    assert not compare.same_but_scores([row("0.5")], [row("0.5", relevant="0")])
    assert not compare.same_but_scores([row("0.5")], [row("0.5"), row("0.4")])
