"""Compare a re-run retrieval file with its versioned copy (called by scripts/reproduce.sh).

The vector search can round the last decimal of a score differently on another CPU. The re-run
file is accepted only if every row is identical except for a score that differs by at most
config.REPRODUCE_SCORE_TOLERANCE; ranks, chunks and relevance flags must match exactly.

Usage: git show HEAD:<file> | python scripts/compare_retrieval.py <file>
Exit code 0: accepted; 1: the retrieval differs beyond score rounding.
"""

import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config import REPRODUCE_SCORE_TOLERANCE  # noqa: E402

SCORE = "score"  # the score column of retrieved_results*.csv (docs/reference/data-formats.md)


def same_but_scores(old: list[dict], new: list[dict]) -> bool:
    if len(old) != len(new):
        return False
    for o, n in zip(old, new, strict=True):
        if o.keys() != n.keys():
            return False
        if any(o[k] != n[k] for k in o if k != SCORE):
            return False
        if (
            o[SCORE] != n[SCORE]
            and abs(float(o[SCORE]) - float(n[SCORE])) > REPRODUCE_SCORE_TOLERANCE
        ):
            return False
    return True


def main() -> int:
    path = sys.argv[1]
    old = list(csv.DictReader(io.StringIO(sys.stdin.read())))
    with open(path, newline="", encoding="utf-8") as f:
        new = list(csv.DictReader(f))
    if not same_but_scores(old, new):
        print(f"{path}: retrieval differs beyond score rounding", file=sys.stderr)
        return 1
    diffs = sum(o != n for o, n in zip(old, new, strict=True))
    print(
        f"{path}: {diffs} score(s) differ by at most {REPRODUCE_SCORE_TOLERANCE}, ranks and "
        "relevance identical",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
