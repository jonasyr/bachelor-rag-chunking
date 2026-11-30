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
    assert (out / "figures" / "recall.pdf").exists()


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


# sha256 of every file analyse.py wrote from each fixture, taken from the code before the check
# rows were exposed (Task 4 of the robustness plan): that refactor must not change one byte
EXPECTED_OUTPUTS: dict[str, dict[str, str]] = {
    "paths": {
        "analysis.json": "240dde80263076c95ea7a6ff144e7b481232dc0a895500f95b20a9488f9365a5",
        "figures/answers_distribution.pdf": (
            "ab62a4d9c9d545dc8e8f62ac4579d6ef30da32de57b2b34a19e4c95f1c7a8aba"
        ),
        "figures/catalogue_composition.pdf": (
            "99be80f2e31cc7e166dcb2562b129ad7725c61bfe5946d95492ee86308b0e5a1"
        ),
        "figures/cost.pdf": "2d1aaa814a037591a1f27a20a6b1b02caf5bbdb6fcc4f5e737eb2bfead527f96",
        "figures/heatmap.pdf": "37f0cd840719d2aeb504e5fb43471e0a34a206a56eac31f5925c11c4a0e5d079",
        "figures/mrr.pdf": "9dd3153741145138963285bf116ca54be93b8ce3192d2241d342a8c64f7e58f9",
        "figures/recall.pdf": "b6c889354ba21761c51827cbccacf8bd7b8a46734a71e373b48d8b6952a29364",
        "figures/scatter_retrieval_answer.pdf": (
            "5047a0603d0c2c6ca91ef50ecc5cdeb1a5579e5fba39fbdc953455a3e6f660ec"
        ),
        "tables/answers.tex": "c282f193effcf7c228bc8c721219c3675d0560f118e9813e12d0aa57c3777380",
        "tables/breakdown.tex": (
            "fe437a9736b0b61dfa46898947f4b750b64ed2ed00cf623636f888c4f1781cd6"
        ),
        "tables/control_k0.tex": (
            "50dfc12f3950a8cf50df06809146c9041966884b4f54aa7e0f1cebfc4792496c"
        ),
        "tables/correlation.tex": (
            "5b50e4b940040f5269e0ae02f2a6541c6f537c2a70ba785dd2e709a5e48cddd3"
        ),
        "tables/differences.tex": (
            "1930f2541c14ec6ede32a4eb7b6c837e96f3f2ffa0e75369e5ff3ae454cebeee"
        ),
        "tables/retrieval.tex": (
            "b11bcdf52467034b4f36b2f8ced6ba19a88c4a5cc9c7ba0ea63de3441057a978"
        ),
        "tables/retrieval_sensitivity.tex": (
            "fb8150128b3a43daa5e3edf70b0d9806ad557e45d7c680ab7dbb43e0a53c8df0"
        ),
        "tables/tests.tex": "5bdf2d7fa5cd4bfafb820c1f27fee773399cb996bbe1042905b35a50a3690731",
        "tables/tests_descriptive.tex": (
            "d7e68c87f028acf137d22a3c9d2773c3ced6a113ff7376807223ad898d6dd05a"
        ),
    },
    "second": {
        "analysis.json": "453a7154d47e25606156fe2b80f0f66b8f843433fa272ea59fe56065852939f1",
        "figures/answers_distribution.pdf": (
            "ab62a4d9c9d545dc8e8f62ac4579d6ef30da32de57b2b34a19e4c95f1c7a8aba"
        ),
        "figures/catalogue_composition.pdf": (
            "99be80f2e31cc7e166dcb2562b129ad7725c61bfe5946d95492ee86308b0e5a1"
        ),
        "figures/cost.pdf": "2d1aaa814a037591a1f27a20a6b1b02caf5bbdb6fcc4f5e737eb2bfead527f96",
        "figures/heatmap.pdf": "37f0cd840719d2aeb504e5fb43471e0a34a206a56eac31f5925c11c4a0e5d079",
        "figures/mrr.pdf": "9dd3153741145138963285bf116ca54be93b8ce3192d2241d342a8c64f7e58f9",
        "figures/recall.pdf": "b6c889354ba21761c51827cbccacf8bd7b8a46734a71e373b48d8b6952a29364",
        "figures/scatter_retrieval_answer.pdf": (
            "5047a0603d0c2c6ca91ef50ecc5cdeb1a5579e5fba39fbdc953455a3e6f660ec"
        ),
        "second_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "tables/agreement.tex": (
            "574d9bde259091b64d60cc24cb5a528a13e70ccff370b4e8c7ee1e311312fdc5"
        ),
        "tables/answers.tex": "c282f193effcf7c228bc8c721219c3675d0560f118e9813e12d0aa57c3777380",
        "tables/breakdown.tex": (
            "fe437a9736b0b61dfa46898947f4b750b64ed2ed00cf623636f888c4f1781cd6"
        ),
        "tables/control_k0.tex": (
            "50dfc12f3950a8cf50df06809146c9041966884b4f54aa7e0f1cebfc4792496c"
        ),
        "tables/correlation.tex": (
            "5b50e4b940040f5269e0ae02f2a6541c6f537c2a70ba785dd2e709a5e48cddd3"
        ),
        "tables/differences.tex": (
            "1930f2541c14ec6ede32a4eb7b6c837e96f3f2ffa0e75369e5ff3ae454cebeee"
        ),
        "tables/retrieval.tex": (
            "b11bcdf52467034b4f36b2f8ced6ba19a88c4a5cc9c7ba0ea63de3441057a978"
        ),
        "tables/retrieval_sensitivity.tex": (
            "fb8150128b3a43daa5e3edf70b0d9806ad557e45d7c680ab7dbb43e0a53c8df0"
        ),
        "tables/tests.tex": "5bdf2d7fa5cd4bfafb820c1f27fee773399cb996bbe1042905b35a50a3690731",
        "tables/tests_descriptive.tex": (
            "d7e68c87f028acf137d22a3c9d2773c3ced6a113ff7376807223ad898d6dd05a"
        ),
    },
    "repeat": {
        "analysis.json": "9d78b0a57c98cfca836873b26ec0822b95df4961455fb5c7e69133a6c4ea0f4e",
        "figures/answers_distribution.pdf": (
            "ab62a4d9c9d545dc8e8f62ac4579d6ef30da32de57b2b34a19e4c95f1c7a8aba"
        ),
        "figures/catalogue_composition.pdf": (
            "99be80f2e31cc7e166dcb2562b129ad7725c61bfe5946d95492ee86308b0e5a1"
        ),
        "figures/cost.pdf": "2d1aaa814a037591a1f27a20a6b1b02caf5bbdb6fcc4f5e737eb2bfead527f96",
        "figures/heatmap.pdf": "37f0cd840719d2aeb504e5fb43471e0a34a206a56eac31f5925c11c4a0e5d079",
        "figures/mrr.pdf": "9dd3153741145138963285bf116ca54be93b8ce3192d2241d342a8c64f7e58f9",
        "figures/recall.pdf": "b6c889354ba21761c51827cbccacf8bd7b8a46734a71e373b48d8b6952a29364",
        "figures/scatter_retrieval_answer.pdf": (
            "5047a0603d0c2c6ca91ef50ecc5cdeb1a5579e5fba39fbdc953455a3e6f660ec"
        ),
        "intra_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "second_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "tables/agreement.tex": (
            "574d9bde259091b64d60cc24cb5a528a13e70ccff370b4e8c7ee1e311312fdc5"
        ),
        "tables/agreement_intra.tex": (
            "e9aca0124c4572e47c22fc166e6ef914a46b7b1d05e763c49f889318f8725835"
        ),
        "tables/answers.tex": "c282f193effcf7c228bc8c721219c3675d0560f118e9813e12d0aa57c3777380",
        "tables/breakdown.tex": (
            "fe437a9736b0b61dfa46898947f4b750b64ed2ed00cf623636f888c4f1781cd6"
        ),
        "tables/control_k0.tex": (
            "50dfc12f3950a8cf50df06809146c9041966884b4f54aa7e0f1cebfc4792496c"
        ),
        "tables/correlation.tex": (
            "5b50e4b940040f5269e0ae02f2a6541c6f537c2a70ba785dd2e709a5e48cddd3"
        ),
        "tables/differences.tex": (
            "1930f2541c14ec6ede32a4eb7b6c837e96f3f2ffa0e75369e5ff3ae454cebeee"
        ),
        "tables/retrieval.tex": (
            "b11bcdf52467034b4f36b2f8ced6ba19a88c4a5cc9c7ba0ea63de3441057a978"
        ),
        "tables/retrieval_sensitivity.tex": (
            "fb8150128b3a43daa5e3edf70b0d9806ad557e45d7c680ab7dbb43e0a53c8df0"
        ),
        "tables/tests.tex": "5bdf2d7fa5cd4bfafb820c1f27fee773399cb996bbe1042905b35a50a3690731",
        "tables/tests_descriptive.tex": (
            "d7e68c87f028acf137d22a3c9d2773c3ced6a113ff7376807223ad898d6dd05a"
        ),
    },
    "llm": {
        "analysis.json": "9fd85847ef627e0e8822fdf708b64239c00275783c938740d24cdd5a43386b50",
        "figures/answers_distribution.pdf": (
            "ab62a4d9c9d545dc8e8f62ac4579d6ef30da32de57b2b34a19e4c95f1c7a8aba"
        ),
        "figures/catalogue_composition.pdf": (
            "99be80f2e31cc7e166dcb2562b129ad7725c61bfe5946d95492ee86308b0e5a1"
        ),
        "figures/cost.pdf": "2d1aaa814a037591a1f27a20a6b1b02caf5bbdb6fcc4f5e737eb2bfead527f96",
        "figures/heatmap.pdf": "37f0cd840719d2aeb504e5fb43471e0a34a206a56eac31f5925c11c4a0e5d079",
        "figures/mrr.pdf": "9dd3153741145138963285bf116ca54be93b8ce3192d2241d342a8c64f7e58f9",
        "figures/recall.pdf": "b6c889354ba21761c51827cbccacf8bd7b8a46734a71e373b48d8b6952a29364",
        "figures/scatter_retrieval_answer.pdf": (
            "5047a0603d0c2c6ca91ef50ecc5cdeb1a5579e5fba39fbdc953455a3e6f660ec"
        ),
        "llm_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "second_rater_disagreements.csv": (
            "7584279df60913ba8fb3a667be683bfaed4793593bfa3b1023f652025b0e2749"
        ),
        "tables/agreement.tex": (
            "574d9bde259091b64d60cc24cb5a528a13e70ccff370b4e8c7ee1e311312fdc5"
        ),
        "tables/agreement_llm.tex": (
            "bf67d1f40f4dbe9a8db17d6abd2aadd2611f79be0aaf482d47e6bb6f51564816"
        ),
        "tables/answers.tex": "c282f193effcf7c228bc8c721219c3675d0560f118e9813e12d0aa57c3777380",
        "tables/breakdown.tex": (
            "fe437a9736b0b61dfa46898947f4b750b64ed2ed00cf623636f888c4f1781cd6"
        ),
        "tables/control_k0.tex": (
            "50dfc12f3950a8cf50df06809146c9041966884b4f54aa7e0f1cebfc4792496c"
        ),
        "tables/correlation.tex": (
            "5b50e4b940040f5269e0ae02f2a6541c6f537c2a70ba785dd2e709a5e48cddd3"
        ),
        "tables/differences.tex": (
            "1930f2541c14ec6ede32a4eb7b6c837e96f3f2ffa0e75369e5ff3ae454cebeee"
        ),
        "tables/retrieval.tex": (
            "b11bcdf52467034b4f36b2f8ced6ba19a88c4a5cc9c7ba0ea63de3441057a978"
        ),
        "tables/retrieval_sensitivity.tex": (
            "fb8150128b3a43daa5e3edf70b0d9806ad557e45d7c680ab7dbb43e0a53c8df0"
        ),
        "tables/tests.tex": "5bdf2d7fa5cd4bfafb820c1f27fee773399cb996bbe1042905b35a50a3690731",
        "tables/tests_descriptive.tex": (
            "d7e68c87f028acf137d22a3c9d2773c3ced6a113ff7376807223ad898d6dd05a"
        ),
    },
    "hybrid": {
        "analysis.json": "8ce8ab9391b5383fa2ec1a827b68ce868dd881da3d125d52695bd1da81de8d5d",
        "figures/answers_distribution.pdf": (
            "0cc66f3c4efa7f3b1a5ef5e71830824cdadf825d7e6346a8627fd55d178b281b"
        ),
        "figures/catalogue_composition.pdf": (
            "99be80f2e31cc7e166dcb2562b129ad7725c61bfe5946d95492ee86308b0e5a1"
        ),
        "figures/cost.pdf": "2d1aaa814a037591a1f27a20a6b1b02caf5bbdb6fcc4f5e737eb2bfead527f96",
        "figures/heatmap.pdf": "07fbde63ee75c96287b5ab3693330a97fdc7bb730800d131ea546d6c9e12a431",
        "figures/mrr.pdf": "9dd3153741145138963285bf116ca54be93b8ce3192d2241d342a8c64f7e58f9",
        "figures/recall.pdf": "b6c889354ba21761c51827cbccacf8bd7b8a46734a71e373b48d8b6952a29364",
        "figures/scatter_retrieval_answer.pdf": (
            "3b4efb92791aa0412c746c4f746cf9001b4e9722497ba570ca778c21ce085639"
        ),
        "llm_rater_disagreements.csv": (
            "caad6c4d37b7b1b3f110c6b4fabdadb371ab7c68c91dc9cebb0b5d992d725185"
        ),
        "tables/agreement_llm.tex": (
            "5231790b48f55184bfdbc538ec43765cbacaf61d64c3324d155f69762fd4ba0e"
        ),
        "tables/answers.tex": "fe75f692d533ac939837cd7a3d14b2cff7c72f25318f60873e7f295f2ed3dd4d",
        "tables/breakdown.tex": (
            "dc6ed392ff999f59b0b9430bc722dcf739b8f993cb2d6b14c64c47587ac45293"
        ),
        "tables/control_k0.tex": (
            "643e261e317195652ade8512384f8beea4fccfec474cb7ea76a4f156996acc96"
        ),
        "tables/correlation.tex": (
            "5b50e4b940040f5269e0ae02f2a6541c6f537c2a70ba785dd2e709a5e48cddd3"
        ),
        "tables/differences.tex": (
            "1930f2541c14ec6ede32a4eb7b6c837e96f3f2ffa0e75369e5ff3ae454cebeee"
        ),
        "tables/hybrid_sensitivity.tex": (
            "e2702e99a41373ef225522fb414af13390bcc9db013e5f981546e47792dad4bb"
        ),
        "tables/retrieval.tex": (
            "b11bcdf52467034b4f36b2f8ced6ba19a88c4a5cc9c7ba0ea63de3441057a978"
        ),
        "tables/retrieval_sensitivity.tex": (
            "fb8150128b3a43daa5e3edf70b0d9806ad557e45d7c680ab7dbb43e0a53c8df0"
        ),
        "tables/tests.tex": "5bdf2d7fa5cd4bfafb820c1f27fee773399cb996bbe1042905b35a50a3690731",
        "tables/tests_descriptive.tex": (
            "d7e68c87f028acf137d22a3c9d2773c3ced6a113ff7376807223ad898d6dd05a"
        ),
    },
}


def _digests(out) -> dict[str, str]:
    return {
        p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(out.rglob("*"))
        if p.is_file()
    }


@pytest.mark.parametrize("fixture", ["paths", "second", "repeat", "llm", "hybrid"])
def test_outputs_stay_byte_identical(fixture, request, monkeypatch, tmp_path):
    import agreement

    monkeypatch.setattr(agreement, "AGREEMENT_BOOTSTRAP_REPS", 50)
    data_paths = request.getfixturevalue(fixture)
    monkeypatch.setattr(analyse.analysis_data, "set_paths", lambda set_dir: data_paths)
    analyse.main(["--set", str(tmp_path / "run")])
    assert _digests(tmp_path / "run" / "output") == EXPECTED_OUTPUTS[fixture]
