"""The versioned data reproduce the versioned `output/` byte for byte (tables, CSV, JSON).

Runs the main analysis (`analyse.run`) and the five offline modes of `explore.py` into a temporary
folder and compares every file with the committed `output/` (read from git `HEAD`, so a local run
that overwrote the working copy cannot make the test pass). Figures (PDF) are compared by name
only: their bytes are identical only with Arial (`PAPERLAB_FONTS`,
docs/how-to/reproduce-the-results.md). Without Arial the JSON files differ by exactly one note,
which is removed before the comparison.
"""

import json
import os
import subprocess
from pathlib import Path

import pytest

import analyse
import analysis_data
import explore
import report_figures
from config import EXPLORE_OUTPUT_DIR, OUTPUT_DIR, ROOT

EXPLORE_MODES = ("reanalyse", "analyse", "classes", "robustness", "runs-analyse")
ARIAL_NOTE = "Arial nicht gefunden (PAPERLAB_FONTS): Abbildungen in DejaVu Sans"


def _without_arial_note(value):
    if isinstance(value, dict):
        return {k: _without_arial_note(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_without_arial_note(v) for v in value if v != ARIAL_NOTE]
    return value


def _files(root: Path) -> list[Path]:
    return sorted(p.relative_to(root) for p in root.rglob("*") if p.is_file())


def _versioned_files() -> list[Path]:
    rel = OUTPUT_DIR.relative_to(ROOT).as_posix()
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", rel], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode()
    return sorted(Path(name).relative_to(rel) for name in listed.split("\0") if name)


def _versioned_bytes(rel: Path) -> bytes:
    path = (OUTPUT_DIR / rel).relative_to(ROOT).as_posix()
    return subprocess.run(
        ["git", "show", f"HEAD:{path}"], cwd=ROOT, capture_output=True, check=True
    ).stdout


@pytest.fixture(scope="module")
def regenerated(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("repro") / OUTPUT_DIR.name
    try:
        data = analysis_data.load_main()
    except FileNotFoundError as missing:
        # The derived, ignored inputs (scores, scoring items) come from scripts/reproduce.sh.
        # CI runs it first, so a missing file there is a failure, locally a hint.
        if os.environ.get("CI"):
            raise
        pytest.skip(f"run scripts/reproduce.sh first ({missing})")
    analyse.run(data, out)
    explore_out = out / EXPLORE_OUTPUT_DIR.relative_to(OUTPUT_DIR)
    for mode in EXPLORE_MODES:
        assert explore.main(["--mode", mode, "--out", str(explore_out)]) == 0
    return out


def test_same_files_as_versioned_output(regenerated):
    assert _files(regenerated) == _versioned_files()


@pytest.mark.parametrize("rel", [p for p in _versioned_files() if p.suffix != ".pdf"], ids=str)
def test_file_is_reproduced(regenerated, rel):
    new, old = (regenerated / rel).read_bytes(), _versioned_bytes(rel)
    if new == old:
        return
    assert rel.suffix == ".json" and report_figures.font_path() is None, f"{rel} differs"
    assert _without_arial_note(json.loads(new)) == _without_arial_note(
        json.loads(old)
    ), f"{rel} differs beyond the Arial note"
