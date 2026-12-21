"""The versioned data reproduce the versioned `output/` byte for byte (tables, CSV, JSON).

Runs the main analysis (`analyse.run`) and the five offline modes of `explore.py` into a temporary
folder and compares every file with `output/`. Figures (PDF) are left out: they are byte-identical
only with Arial (`PAPERLAB_FONTS`, docs/how-to/reproduce-the-results.md). Without Arial the JSON
files differ by exactly one note, which is removed before the comparison.
"""

import json
from pathlib import Path

import pytest

import analyse
import analysis_data
import explore
import report_figures
from config import EXPLORE_OUTPUT_DIR, OUTPUT_DIR

EXPLORE_MODES = ("reanalyse", "analyse", "classes", "robustness", "runs-analyse")
ARIAL_NOTE = "Arial nicht gefunden (PAPERLAB_FONTS): Abbildungen in DejaVu Sans"


def _without_arial_note(value):
    if isinstance(value, dict):
        return {k: _without_arial_note(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_without_arial_note(v) for v in value if v != ARIAL_NOTE]
    return value


def _compared_files(root: Path) -> list[Path]:
    return sorted(
        p.relative_to(root) for p in root.rglob("*") if p.is_file() and p.suffix != ".pdf"
    )


@pytest.fixture(scope="module")
def regenerated(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("repro") / OUTPUT_DIR.name
    analyse.run(analysis_data.load_main(), out)
    explore_out = out / EXPLORE_OUTPUT_DIR.relative_to(OUTPUT_DIR)
    for mode in EXPLORE_MODES:
        assert explore.main(["--mode", mode, "--out", str(explore_out)]) == 0
    return out


def test_same_files_as_versioned_output(regenerated):
    assert _compared_files(regenerated) == _compared_files(OUTPUT_DIR)


@pytest.mark.parametrize("rel", _compared_files(OUTPUT_DIR), ids=str)
def test_file_is_reproduced(regenerated, rel):
    new, old = (regenerated / rel).read_bytes(), (OUTPUT_DIR / rel).read_bytes()
    if new == old:
        return
    assert rel.suffix == ".json" and report_figures.font_path() is None, f"{rel} differs"
    assert _without_arial_note(json.loads(new)) == _without_arial_note(
        json.loads(old)
    ), f"{rel} differs beyond the Arial note"
