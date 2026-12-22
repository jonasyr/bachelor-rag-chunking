"""Print the paths scripts/reproduce.sh needs as shell assignments, taken from src/config.py.

Paths and parameters live only in src/config.py (AGENTS.md); the shell script reads them through
this helper instead of keeping its own copies. Each line is `NAME=path`, the path relative to the
repo root and quoted for the shell. The score tolerance of the retrieval comparison is read by
scripts/compare_retrieval.py itself.
"""

import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402

NAMES = [
    "EMBEDDING_RUNS_FILE",
    "GENERATION_RUNS_FILE",
    "RETRIEVED_RESULTS_FILE",
    "CONTROL_RETRIEVED_FILE",
    "OUTPUT_DIR",
    "ANALYSIS_FILE",
    "EXPLORE_FILE",
]

for name in NAMES:
    path = Path(getattr(config, name)).relative_to(config.ROOT).as_posix()
    print(f"{name}={shlex.quote(path)}")
