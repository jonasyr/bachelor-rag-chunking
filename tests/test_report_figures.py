from test_report_tables import QIDS, hybrid_data, make_data

from report_figures import FIGURE_NAMES, distribution_series, retrieval_intervals, write_figures
from report_tables import build_results


def _run(tmp_path, **kw):
    data = make_data(**kw)
    results = build_results(data, 0.05)
    return write_figures(data, results, tmp_path), results


def test_all_figures_written(tmp_path):
    paths, _ = _run(tmp_path)
    assert sorted(p.name for p in paths) == sorted(FIGURE_NAMES)
    for p in paths:
        assert p.read_bytes().startswith(b"%PDF")


def test_figures_are_byte_identical_on_rerun(tmp_path):
    outs = []
    for run in ("a", "b"):
        paths, _ = _run(tmp_path / run)
        outs.append({p.name: p.read_bytes() for p in paths})
    assert outs[0] == outs[1]


def test_missing_chunks_skips_histogram(tmp_path):
    paths, results = _run(tmp_path, chunks=False)
    assert "chunk_lengths.pdf" not in {p.name for p in paths}
    assert any("chunk_lengths" in n for n in results["notes"])


def test_missing_embedding_and_control_still_write(tmp_path):
    paths, results = _run(tmp_path, embedding=False, control=False)
    assert "cost.pdf" in {p.name for p in paths} and "answers_distribution.pdf" in {
        p.name for p in paths
    }
    assert any("Embedding" in n for n in results["notes"])


def test_score_axis_ticks_are_whole_halves():
    import matplotlib.pyplot as plt

    import report_figures

    fig, ax = plt.subplots()
    ax.set_ylim(0, 2)
    report_figures._score_axis(ax.yaxis)
    fig.canvas.draw()
    low, high = ax.get_ylim()
    labels = [
        t.get_text()
        for t, v in zip(ax.get_yticklabels(), ax.get_yticks(), strict=False)
        if low <= v <= high
    ]
    assert labels == ["0,0", "0,5", "1,0", "1,5", "2,0"]
    plt.close(fig)


def test_cost_decimals_fit_the_values():
    import report_figures

    assert report_figures._cost_decimals([0.00028, 0.0002]) == 5
    assert report_figures._cost_decimals([0.04, 0.0325]) == 3


def test_figures_use_the_paperlab_palette_and_final_width(tmp_path):
    from config import FIGURE_COLORS, FIGURE_WIDTH_CM

    assert FIGURE_COLORS["C1"] == "#184F95" and FIGURE_COLORS["C2"] == "#B8461A"
    paths, _ = _run(tmp_path)
    recall = next(p for p in paths if p.name == "retrieval.pdf").read_bytes()
    width_pt = float(recall.split(b"/MediaBox [ 0 0 ")[1].split(b" ")[0])
    assert abs(width_pt - FIGURE_WIDTH_CM / 2.54 * 72) < 0.5


def test_dot_offsets_centre_equal_values():
    import report_figures

    offsets = report_figures._dot_offsets([2.0, 2.0, 2.0, 1.0])
    assert offsets[3] == 0.0 and offsets[1] == 0.0 and offsets[0] == -offsets[2] != 0


def test_hybrid_distribution_leaves_out_k0(tmp_path):
    """ADR 0051: in the hybrid run K0 (LLM only) is not drawn next to the mixed C1-C3."""
    data = hybrid_data()
    assert [key for key, _, _ in distribution_series(data, QIDS)] == ["C1", "C2", "C3"]
    plain = make_data()
    assert [key for key, _, _ in distribution_series(plain, QIDS)][-1] == "K0"
    results = build_results(data, 0.05)
    write_figures(data, results, tmp_path)
    assert any("K0" in n and "answers_distribution" in n for n in results["notes"])


def test_answers_distribution_labels_its_x_axis(tmp_path, monkeypatch):
    """Without an axis label the tick labels C1-C3 (no descenders) leave their font descent as
    empty space under the figure, which PaperLab's check flags as figure-to-source gap."""
    import report_figures

    labels = {}
    save = report_figures._save

    def spy(fig, path):
        labels[path.name] = fig.axes[0].get_xlabel()
        return save(fig, path)

    monkeypatch.setattr(report_figures, "_save", spy)
    _run(tmp_path)
    assert labels["answers_distribution.pdf"] == "Strategie"


def test_retrieval_figure_replaces_the_bar_charts():
    assert "retrieval.pdf" in FIGURE_NAMES
    assert "recall.pdf" not in FIGURE_NAMES and "mrr.pdf" not in FIGURE_NAMES


def test_retrieval_interval_contains_the_mean():
    data = make_data()
    a, b = retrieval_intervals(data), retrieval_intervals(data)
    assert a == b  # seeded bootstrap
    assert set(a) == {"recall", "reciprocal_rank"}
    for metric in a.values():
        assert set(metric) == {"C1", "C2", "C3", "K1"}
        for v in metric.values():
            assert v["low"] <= v["mean"] <= v["high"]


def test_retrieval_marks_at_the_top_are_drawn_whole(monkeypatch, tmp_path):
    """A mean or interval end at 1.0 sits on the axis edge: drawn whole, not halved."""
    import report_figures

    data = make_data()
    data.retrieval["recall"] = 1.0  # every question fully recalled: the interval is [1, 1]
    figs = []
    monkeypatch.setattr(report_figures, "_save", lambda fig, path: figs.append(fig) or path)
    report_figures._style([])
    report_figures._retrieval(data, tmp_path / "retrieval.pdf")
    ax = figs[0].axes[0]
    at_top = [a for a in [*ax.lines, *ax.collections] if not a.get_clip_on()]
    assert at_top, "marks at the axis edge must not be clipped"
    assert all(not line.get_clip_on() for line in ax.lines)


def test_superseded_figures_are_removed(tmp_path):
    """recall.pdf and mrr.pdf were replaced by retrieval.pdf (ADR 0054): a rerun into an old
    output folder removes them, so the thesis can never include a stale figure."""
    from report_figures import SUPERSEDED_FIGURES

    assert SUPERSEDED_FIGURES == ["recall.pdf", "mrr.pdf"]
    tmp_path.mkdir(exist_ok=True)
    for name in SUPERSEDED_FIGURES:
        (tmp_path / name).write_bytes(b"%PDF old")
    _run(tmp_path)
    assert not any((tmp_path / name).exists() for name in SUPERSEDED_FIGURES)
    assert (tmp_path / "retrieval.pdf").exists()


def test_figure_sizes_come_from_config():
    """No figure size is hard-coded in report_figures.py (AGENTS.md: sizes live in config.py):
    every figsize argument is built from names, never from a number literal."""
    import ast
    from pathlib import Path

    import report_figures

    tree = ast.parse(Path(report_figures.__file__).read_text(encoding="utf-8"))
    literals = [
        f"{node.lineno}: {ast.unparse(kw.value)}"
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for kw in node.keywords
        if kw.arg == "figsize"
        and any(
            isinstance(n, ast.Constant) and isinstance(n.value, int | float)
            for n in ast.walk(kw.value)
        )
    ]
    assert not literals, literals
