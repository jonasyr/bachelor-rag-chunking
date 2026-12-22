import hashlib
import json

import pytest
from test_analysis_data import hybrid, llm, paths, repeat, second  # noqa: F401 (fixtures)

import analyse


def test_set_run_writes_into_the_set(paths, monkeypatch, tmp_path):  # noqa: F811 (fixture)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: paths)
    assert analyse.main(["--set", str(tmp_path)]) == 0
    out = tmp_path / "output"
    assert (out / "analysis.json").exists()
    assert (out / "tables" / "retrieval.tex").exists()
    assert (out / "figures" / "retrieval.pdf").exists()


def test_set_without_optional_inputs_skips_parts(paths, monkeypatch, tmp_path):  # noqa: F811 (fixture)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: paths)
    analyse.main(["--set", str(tmp_path)])
    notes = json.loads((tmp_path / "output" / "analysis.json").read_text(encoding="utf-8"))["notes"]
    assert any("closed-book" in n for n in notes)
    assert any("Chunk" in n for n in notes)
    assert not (tmp_path / "output" / "figures" / "chunk_lengths.pdf").exists()


def test_run_writes_disagreements_when_second_rating_present(second, monkeypatch, tmp_path):  # noqa: F811 (fixture)
    import agreement

    monkeypatch.setattr(agreement, "AGREEMENT_BOOTSTRAP_REPS", 50)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: second)
    analyse.main(["--set", str(tmp_path)])
    out = tmp_path / "output"
    assert (out / "tables" / "agreement.tex").exists()
    lines = (out / "second_rater_disagreements.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "code,question_id,field,first,second"
    assert any(",direct,yes,no" in line for line in lines)


def test_run_without_second_rating_writes_no_disagreements(paths, monkeypatch, tmp_path):  # noqa: F811 (fixture)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: paths)
    analyse.main(["--set", str(tmp_path)])
    assert not (tmp_path / "output" / "second_rater_disagreements.csv").exists()
    assert not (tmp_path / "output" / "tables" / "agreement.tex").exists()


def test_run_without_second_rating_removes_stale_disagreements(paths, monkeypatch, tmp_path):  # noqa: F811 (fixture)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: paths)
    stale = tmp_path / "output" / "second_rater_disagreements.csv"
    stale.parent.mkdir(parents=True)
    stale.write_text("stale", encoding="utf-8")
    analyse.main(["--set", str(tmp_path)])
    assert not stale.exists()


def test_set_output_folder_name_comes_from_config(paths, monkeypatch, tmp_path):  # noqa: F811 (fixture)
    root = tmp_path / "elsewhere" / "results"
    monkeypatch.setattr(analyse, "OUTPUT_DIR", root)
    monkeypatch.setattr(analyse, "TABLES_DIR", root / "tables")
    monkeypatch.setattr(analyse, "FIGURES_DIR", root / "figures")
    monkeypatch.setattr(analyse, "ANALYSIS_FILE", root / "analysis.json")
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: paths)
    analyse.main(["--set", str(tmp_path)])
    assert (tmp_path / "results" / "analysis.json").exists()


def test_run_writes_intra_outputs_and_removes_them_again(repeat, monkeypatch, tmp_path):  # noqa: F811 (fixture)
    import agreement

    monkeypatch.setattr(agreement, "AGREEMENT_BOOTSTRAP_REPS", 50)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: repeat)
    analyse.main(["--set", str(tmp_path)])
    out = tmp_path / "output"
    assert (out / "tables" / "agreement_intra.tex").exists()
    lines = (out / "intra_rater_disagreements.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "code,question_id,field,first,second"
    assert any(",direct,yes,no" in line for line in lines)
    assert (out / "tables" / "agreement.tex").exists()  # the R2 path is untouched
    repeat["intra_rater_dir"].joinpath("runs.jsonl").unlink()  # not closed any more
    analyse.main(["--set", str(tmp_path)])
    assert not (out / "intra_rater_disagreements.csv").exists()
    assert not (out / "tables" / "agreement_intra.tex").exists()
    notes = json.loads((out / "analysis.json").read_text(encoding="utf-8"))["notes"]
    assert any("Wiederholungsbewertung fehlt" in n for n in notes)


def test_only_some_sources_present(llm, repeat, monkeypatch, tmp_path):  # noqa: F811 (fixtures)
    """None / only LLM / only repeat / both: only the matching outputs, a note for each missing
    source, and no stale file of an earlier run."""
    import agreement

    monkeypatch.setattr(agreement, "AGREEMENT_BOOTSTRAP_REPS", 50)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: both)
    both = llm | {"intra_rater_dir": repeat["intra_rater_dir"]}
    out = tmp_path / "output"
    intra = ("agreement_intra.tex", "intra_rater_disagreements.csv")
    llm_files = ("agreement_llm.tex", "llm_rater_disagreements.csv")

    def produced() -> set[str]:
        return {
            n for n in (*intra, *llm_files) if (out / n).exists() or (out / "tables" / n).exists()
        }

    def notes() -> list[str]:
        return json.loads((out / "analysis.json").read_text(encoding="utf-8"))["notes"]

    analyse.main(["--set", str(tmp_path)])  # both
    assert produced() == {*intra, *llm_files}
    assert not any("fehlt" in n and ("LLM" in n or "Wiederholung" in n) for n in notes())

    intra_dir = both["intra_rater_dir"]
    (intra_dir / "runs.jsonl").rename(intra_dir / "runs.off")  # only LLM
    analyse.main(["--set", str(tmp_path)])
    assert produced() == set(llm_files)
    assert any("Wiederholungsbewertung fehlt" in n for n in notes())

    (intra_dir / "runs.off").rename(intra_dir / "runs.jsonl")  # only repeat
    runs = both["generation_runs_file"]
    with_llm = runs.read_text(encoding="utf-8")
    runs.write_text(
        "".join(x + "\n" for x in with_llm.splitlines() if '"llm_rater"' not in x),
        encoding="utf-8",
    )  # no run record of the cross-check
    analyse.main(["--set", str(tmp_path)])
    assert produced() == set(intra)
    assert any("LLM-Gegenprobe fehlt" in n for n in notes())

    both["intra_rater_dir"] = intra_dir / "gone"  # none
    analyse.main(["--set", str(tmp_path)])
    assert produced() == set()
    assert any("LLM-Gegenprobe fehlt" in n for n in notes())
    assert any("Wiederholungsbewertung fehlt" in n for n in notes())


# sha256 of every table, CSV and analysis.json analyse.py wrote from each fixture, taken from the
# code before the check rows were exposed (Task 4 of the robustness plan): that refactor must not
# change one byte; updated for the German group names and interval headers (review S6, S9) and for
# the note line below the source line with the German table wording (22.12.2026)
EXPECTED_OUTPUTS: dict[str, dict[str, str]] = {
    "paths": {
        "analysis.json": ("240dde80263076c95ea7a6ff144e7b481232dc0a895500f95b20a9488f9365a5"),
        "tables/answers.tex": ("629a82434a8f742ad3e4b3cf96e34c2039600fb84c7302498892f990ad19fb13"),
        "tables/breakdown.tex": (
            "4f8ca181fa3ed2dde54b9b8fef3552035da8cb94493ee4d92f7cfa24e439fd2b"
        ),
        "tables/control_k0.tex": (
            "d24859834fdbff44fc05da986a26f5c42bad817a6d2cc3e4e951745c6e999e37"
        ),
        "tables/correlation.tex": (
            "48515fc2cc76b829dbc86e72a80b3dfe90b331f219a28d2db793d3c192e51f93"
        ),
        "tables/differences.tex": (
            "d9a74204ba2381c89245bf83758c4844594a5b3a7bbddda2c1baf393481fe0a9"
        ),
        "tables/retrieval.tex": (
            "a29097b333c0688c2e5584dca8bd4713dd56ea88c228839a0a6644530684269e"
        ),
        "tables/retrieval_sensitivity.tex": (
            "a939d9cd2abd39ce02066d5b0db34e98f509730672066973106a3169c24fc629"
        ),
        "tables/tests.tex": ("007633394c4a4277b88e1bdf9113afb63f92f86df4d46c6bc3f692823e81cea6"),
        "tables/tests_descriptive.tex": (
            "a314e803cc8060fd5db35aab8b376b840c4961ac97c4753fa73e38c3225fa6ff"
        ),
    },
    "second": {
        "analysis.json": ("453a7154d47e25606156fe2b80f0f66b8f843433fa272ea59fe56065852939f1"),
        "second_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "tables/agreement.tex": (
            "5bd583c35eb8feef3d5ff8f957292275baa41ce64a1029e6ac6ee62ebffdb396"
        ),
        "tables/answers.tex": ("629a82434a8f742ad3e4b3cf96e34c2039600fb84c7302498892f990ad19fb13"),
        "tables/breakdown.tex": (
            "4f8ca181fa3ed2dde54b9b8fef3552035da8cb94493ee4d92f7cfa24e439fd2b"
        ),
        "tables/control_k0.tex": (
            "d24859834fdbff44fc05da986a26f5c42bad817a6d2cc3e4e951745c6e999e37"
        ),
        "tables/correlation.tex": (
            "48515fc2cc76b829dbc86e72a80b3dfe90b331f219a28d2db793d3c192e51f93"
        ),
        "tables/differences.tex": (
            "d9a74204ba2381c89245bf83758c4844594a5b3a7bbddda2c1baf393481fe0a9"
        ),
        "tables/retrieval.tex": (
            "a29097b333c0688c2e5584dca8bd4713dd56ea88c228839a0a6644530684269e"
        ),
        "tables/retrieval_sensitivity.tex": (
            "a939d9cd2abd39ce02066d5b0db34e98f509730672066973106a3169c24fc629"
        ),
        "tables/tests.tex": ("007633394c4a4277b88e1bdf9113afb63f92f86df4d46c6bc3f692823e81cea6"),
        "tables/tests_descriptive.tex": (
            "a314e803cc8060fd5db35aab8b376b840c4961ac97c4753fa73e38c3225fa6ff"
        ),
    },
    "repeat": {
        "analysis.json": ("9d78b0a57c98cfca836873b26ec0822b95df4961455fb5c7e69133a6c4ea0f4e"),
        "intra_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "second_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "tables/agreement.tex": (
            "5bd583c35eb8feef3d5ff8f957292275baa41ce64a1029e6ac6ee62ebffdb396"
        ),
        "tables/agreement_intra.tex": (
            "74e89d3f5afcdd89899f7e5d6fed56b33f44aee8ce3b2d589f5a46848bd7a9e6"
        ),
        "tables/answers.tex": ("629a82434a8f742ad3e4b3cf96e34c2039600fb84c7302498892f990ad19fb13"),
        "tables/breakdown.tex": (
            "4f8ca181fa3ed2dde54b9b8fef3552035da8cb94493ee4d92f7cfa24e439fd2b"
        ),
        "tables/control_k0.tex": (
            "d24859834fdbff44fc05da986a26f5c42bad817a6d2cc3e4e951745c6e999e37"
        ),
        "tables/correlation.tex": (
            "48515fc2cc76b829dbc86e72a80b3dfe90b331f219a28d2db793d3c192e51f93"
        ),
        "tables/differences.tex": (
            "d9a74204ba2381c89245bf83758c4844594a5b3a7bbddda2c1baf393481fe0a9"
        ),
        "tables/retrieval.tex": (
            "a29097b333c0688c2e5584dca8bd4713dd56ea88c228839a0a6644530684269e"
        ),
        "tables/retrieval_sensitivity.tex": (
            "a939d9cd2abd39ce02066d5b0db34e98f509730672066973106a3169c24fc629"
        ),
        "tables/tests.tex": ("007633394c4a4277b88e1bdf9113afb63f92f86df4d46c6bc3f692823e81cea6"),
        "tables/tests_descriptive.tex": (
            "a314e803cc8060fd5db35aab8b376b840c4961ac97c4753fa73e38c3225fa6ff"
        ),
    },
    "llm": {
        "analysis.json": ("9fd85847ef627e0e8822fdf708b64239c00275783c938740d24cdd5a43386b50"),
        "llm_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "second_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "tables/agreement.tex": (
            "5bd583c35eb8feef3d5ff8f957292275baa41ce64a1029e6ac6ee62ebffdb396"
        ),
        "tables/agreement_llm.tex": (
            "78fbaf0ed0085b99ba57750f855db86bd0e6511e109834bcf00178d20afbc93c"
        ),
        "tables/answers.tex": ("629a82434a8f742ad3e4b3cf96e34c2039600fb84c7302498892f990ad19fb13"),
        "tables/breakdown.tex": (
            "4f8ca181fa3ed2dde54b9b8fef3552035da8cb94493ee4d92f7cfa24e439fd2b"
        ),
        "tables/control_k0.tex": (
            "d24859834fdbff44fc05da986a26f5c42bad817a6d2cc3e4e951745c6e999e37"
        ),
        "tables/correlation.tex": (
            "48515fc2cc76b829dbc86e72a80b3dfe90b331f219a28d2db793d3c192e51f93"
        ),
        "tables/differences.tex": (
            "d9a74204ba2381c89245bf83758c4844594a5b3a7bbddda2c1baf393481fe0a9"
        ),
        "tables/retrieval.tex": (
            "a29097b333c0688c2e5584dca8bd4713dd56ea88c228839a0a6644530684269e"
        ),
        "tables/retrieval_sensitivity.tex": (
            "a939d9cd2abd39ce02066d5b0db34e98f509730672066973106a3169c24fc629"
        ),
        "tables/tests.tex": ("007633394c4a4277b88e1bdf9113afb63f92f86df4d46c6bc3f692823e81cea6"),
        "tables/tests_descriptive.tex": (
            "a314e803cc8060fd5db35aab8b376b840c4961ac97c4753fa73e38c3225fa6ff"
        ),
    },
    "hybrid": {
        "analysis.json": ("8ce8ab9391b5383fa2ec1a827b68ce868dd881da3d125d52695bd1da81de8d5d"),
        "llm_rater_disagreements.csv": (
            "caad6c4d37b7b1b3f110c6b4fabdadb371ab7c68c91dc9cebb0b5d992d725185"
        ),
        "tables/agreement_llm.tex": (
            "9dfc5e77ef4bc771af1434439df37779dc21b3a31ebc3a4eb5be514c74638954"
        ),
        "tables/answers.tex": ("5aa14e2685f7da6b7976f3c4fbc2d5bd96bf1a0e05bac57853963c937d631bb0"),
        "tables/breakdown.tex": (
            "4bed725018a4360889221951ecb2672827ad2ea395dc7ec8c7fee39ae04dd98e"
        ),
        "tables/control_k0.tex": (
            "9b52b646bcb343bc48675df95ef972c7274f6d0717710d48349046280b866332"
        ),
        "tables/correlation.tex": (
            "48515fc2cc76b829dbc86e72a80b3dfe90b331f219a28d2db793d3c192e51f93"
        ),
        "tables/differences.tex": (
            "d9a74204ba2381c89245bf83758c4844594a5b3a7bbddda2c1baf393481fe0a9"
        ),
        "tables/hybrid_sensitivity.tex": (
            "861b21194346c8cb7490e5d28b9925f4126a549afb29cb3adbbd8800d574edcd"
        ),
        "tables/retrieval.tex": (
            "a29097b333c0688c2e5584dca8bd4713dd56ea88c228839a0a6644530684269e"
        ),
        "tables/retrieval_sensitivity.tex": (
            "a939d9cd2abd39ce02066d5b0db34e98f509730672066973106a3169c24fc629"
        ),
        "tables/tests.tex": ("007633394c4a4277b88e1bdf9113afb63f92f86df4d46c6bc3f692823e81cea6"),
        "tables/tests_descriptive.tex": (
            "a314e803cc8060fd5db35aab8b376b840c4961ac97c4753fa73e38c3225fa6ff"
        ),
    },
}
# the figures are compared by name only: their bytes depend on the font found, matplotlib
# and the platform, none of which the loader touches
EXPECTED_FIGURES: dict[str, list[str]] = {
    "paths": [
        "figures/answers_distribution.pdf",
        "figures/catalogue_composition.pdf",
        "figures/cost.pdf",
        "figures/heatmap.pdf",
        "figures/retrieval.pdf",
        "figures/scatter_retrieval_answer.pdf",
    ],
    "second": [
        "figures/answers_distribution.pdf",
        "figures/catalogue_composition.pdf",
        "figures/cost.pdf",
        "figures/heatmap.pdf",
        "figures/retrieval.pdf",
        "figures/scatter_retrieval_answer.pdf",
    ],
    "repeat": [
        "figures/answers_distribution.pdf",
        "figures/catalogue_composition.pdf",
        "figures/cost.pdf",
        "figures/heatmap.pdf",
        "figures/retrieval.pdf",
        "figures/scatter_retrieval_answer.pdf",
    ],
    "llm": [
        "figures/answers_distribution.pdf",
        "figures/catalogue_composition.pdf",
        "figures/cost.pdf",
        "figures/heatmap.pdf",
        "figures/retrieval.pdf",
        "figures/scatter_retrieval_answer.pdf",
    ],
    "hybrid": [
        "figures/answers_distribution.pdf",
        "figures/catalogue_composition.pdf",
        "figures/cost.pdf",
        "figures/heatmap.pdf",
        "figures/retrieval.pdf",
        "figures/scatter_retrieval_answer.pdf",
    ],
}


def _digests(out) -> dict[str, str]:
    return {
        p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(out.rglob("*"))
        if p.is_file() and p.suffix != ".pdf"
    }


@pytest.mark.parametrize("fonts", ["absent", "found"])
@pytest.mark.parametrize("fixture", ["paths", "second", "repeat", "llm", "hybrid"])
def test_outputs_stay_byte_identical(fixture, fonts, request, monkeypatch, tmp_path):
    """Also where PaperLab's Arial is found (Jonas' checkout; a stand-in font file under
    PAPERLAB_FONTS takes its place): the font is pinned to the DejaVu fallback, so its note in
    analysis.json is the same everywhere, and the PDFs are compared by name only."""
    import shutil

    from matplotlib import font_manager

    import agreement
    from config import FIGURE_FONT_FILE

    monkeypatch.delenv("PAPERLAB_FONTS", raising=False)
    if fonts == "found":
        planted = tmp_path / "fonts" / FIGURE_FONT_FILE
        planted.parent.mkdir(parents=True)
        shutil.copy(font_manager.findfont("DejaVu Sans"), planted)
        monkeypatch.setenv("PAPERLAB_FONTS", str(tmp_path / "fonts"))
    monkeypatch.setattr(analyse.report_figures, "font_path", lambda: None)
    monkeypatch.setattr(agreement, "AGREEMENT_BOOTSTRAP_REPS", 50)
    data_paths = request.getfixturevalue(fixture)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: data_paths)
    analyse.main(["--set", str(tmp_path / "run")])
    out = tmp_path / "run" / "output"
    assert _digests(out) == EXPECTED_OUTPUTS[fixture]
    figures = sorted(p.relative_to(out).as_posix() for p in out.rglob("*.pdf"))
    assert figures == EXPECTED_FIGURES[fixture]
