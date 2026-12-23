# bachelor-rag-chunking

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25542719.svg)](https://doi.org/10.5281/zenodo.25542719)
[![CI](https://github.com/jonasyr/bachelor-rag-chunking/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/jonasyr/bachelor-rag-chunking/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](.python-version)

**Einfluss von Chunking-Strategien auf die Retrieval- und Antwortqualität eines Retrieval-Augmented-Generation-Systems für technische Projektdokumentation**

*The influence of chunking strategies on the retrieval and answer quality of a retrieval-augmented generation system
for technical project documentation*

| | |
|---|---|
| Type | Bachelor's thesis, B.Sc. Informatik (Computer Science), IU Internationale Hochschule |
| Author | Jonas Weirauch |
| Supervisor | Prof. Klaus Quibeldey-Cirkel |
| Submission | 24.12.2026 (thesis text in German, code and data in English) |
| Status | [`docs/plan.md`](docs/plan.md#stand) · documentation index: [`docs/README.md`](docs/README.md) |

## Research question

> How do different chunking strategies affect the retrieval and answer quality of a RAG system that answers
> project-specific questions on the basis of technical open-source documentation?

Three hypotheses, fixed before the experiment, concern structure versus overlap in retrieval (H1), how far retrieval
differences carry over to the answers (H2), and the role of the question type (H3)
([research design](docs/explanation/research-design.md)).

## Design at a glance

- **Corpus:** the documentation of the e2e testing framework, chosen because the answer model knew little about it
  ([ADR 0038](docs/adr/0038-korpus-e2e.md)); a pinned snapshot is versioned in this repository.
- **Questions:** 48 hand-written questions whose relevant sections were fixed and frozen before the first retrieval;
  every question was also asked without context.
- **Single factor:** only the chunking strategy (C1–C3) varies; corpus, embedding model, retriever, prompt, answer
  model, `temperature = 0` and `top_k = 5` are held constant.
- **Controls:** K0 answers without retrieval; K1, in retrieval only, uses fixed windows of the mean chunk length of C3.
- **Measures:** Recall@5, MRR and Hit@5 for retrieval; answers scored with a frozen rubric by hand on a sample and by
  an LLM rater on all answers, with measured agreement; RAGAS as a secondary view.
- **Reproducibility:** `scripts/reproduce.sh` rebuilds every table and number of the thesis byte for byte from the
  versioned data, without an API key; the figures match once the original font is available
  ([how-to](docs/how-to/reproduce-the-results.md)).

## Overview

Controlled comparison of chunking strategies in a RAG pipeline on the documentation of the e2e testing
framework ([ADR 0038](docs/adr/0038-korpus-e2e.md)). Only the chunking strategy
varies; every other component is held constant ([ADR 0006](docs/adr/0006-nur-chunking-variiert.md)).

| Strategy | Description |
|----------|-------------|
| C1 | Fixed-size windows, no overlap |
| C2 | Fixed-size windows with overlap (strong baseline) |
| C3 | Structure-based: sections between H1–H3 headings, with a size floor and ceiling |

Decisions: [ADR 0005](docs/adr/0005-drei-chunking-strategien.md), [ADR 0021](docs/adr/0021-c3-grenzen.md); parameter
values: [`docs/reference/configuration.md`](docs/reference/configuration.md) (set only in `src/config.py`). K1 is a
size-matched control for C3, used in retrieval only ([ADR 0026](docs/adr/0026-c3-vergleichbarkeit.md)); K0 answers the
same questions without retrieval ([ADR 0041](docs/adr/0041-kontrolle-k0.md)).

## Install

```bash
uv sync                  # dependencies + dev group into .venv
cp .env.example .env     # then add your OPENAI_API_KEY
```

Full setup (pre-commit, check): [`docs/how-to/set-up.md`](docs/how-to/set-up.md). To reproduce the results without an
API key: `scripts/reproduce.sh` (one command, compares with the versioned files; details in
[`docs/how-to/reproduce-the-results.md`](docs/how-to/reproduce-the-results.md)).

## How it runs

Scripts run from the repository root (`uv run python src/<step>.py`). The order of the steps, their checks and commit
points live in [`docs/how-to/run-the-experiment.md`](docs/how-to/run-the-experiment.md); the options of every script
in [`docs/reference/tooling.md`](docs/reference/tooling.md).

1. Corpus: snapshot of the e2e docs, conversion to sections ([how-to](docs/how-to/create-corpus-snapshot.md)).
2. Chunks and index: C1–C3 and the control K1, embeddings ([how-to](docs/how-to/run-the-experiment.md)).
3. Question catalogue: written by hand in the app, closed-book screen, frozen
   ([how-to](docs/how-to/build-the-question-catalogue.md)).
4. Runs: retrieval for C1–C3 and K1, answers for C1–C3 and K0 ([how-to](docs/how-to/run-the-experiment.md)).
5. Scoring: blind rule-based scoring, hybrid (Jonas on a sample, an LLM rater on all answers,
   [ADR 0051](docs/adr/0051-hybride-bewertung.md)), RAGAS
   ([how-to](docs/how-to/run-the-experiment.md), method: [`docs/reference/evaluation.md`](docs/reference/evaluation.md)).
6. Analysis for the thesis: tables and figures in `output/`, exploratory analysis in `output/explore/`
   ([ADR 0052](docs/adr/0052-explorative-auswertung-und-stresstest.md);
   [how-to](docs/how-to/deliver-results-to-thesis.md)).

Repository layout: [`docs/reference/tooling.md`](docs/reference/tooling.md#repository-struktur).

## Citation, glossary and AI use

- How to cite: [`CITATION.cff`](CITATION.cff) (GitHub: "Cite this repository"); archived on Zenodo: [10.5281/zenodo.25542719](https://doi.org/10.5281/zenodo.25542719)
  (all versions; v1.0.1: [10.5281/zenodo.25542720](https://doi.org/10.5281/zenodo.25542720)). v1.0.0 has the same
  code; Zenodo rejected its citation metadata.
- BibTeX:

  ```bibtex
  @software{weirauch2026code,
    author    = {Weirauch, Jonas},
    title     = {bachelor-rag-chunking},
    version   = {1.0.1},
    year      = {2026},
    publisher = {Zenodo},
    doi       = {10.5281/zenodo.25542720}
  }
  ```

- Terms and abbreviations of the repository and the thesis (German): [`GLOSSARY.md`](GLOSSARY.md).
- Which AI tools helped with the code and the thesis, and what was Jonas' own work (German):
  [`AI_DISCLOSURE.md`](AI_DISCLOSURE.md).
- Protocol of the literature search (German): [`docs/reference/literature-search.md`](docs/reference/literature-search.md).

## License

### This repository

Code and documentation: [MIT](LICENSE), © 2026 Jonas Weirauch.

### Third-party content in this repository

- `.claude/agents/codex-reviewer.md` contains the review rubric of [openai/codex](https://github.com/openai/codex)
  under the Apache License 2.0 ([copy](LICENSES/Apache-2.0.txt)); the file states its changes.
- e2e documentation (see below): derived artefacts such as `docs/corpus_manifest.csv` refer to it, and the pilot sets
  `data/pilot/e2e/` and `data/pilot/e2e_jonas/` quote short excerpts, under its licence.
- `data/corpus_probe/` quotes single sentences of the 24 candidate documentations of the corpus selection, each under
  its own licence (list: [`docs/reference/corpus-selection.md`](docs/reference/corpus-selection.md#lizenzen)).
- Until 18.10.2026 the corpus was the [Vue.js documentation](https://github.com/vuejs/docs) © Yuxi (Evan) You and Vue
  documentation contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); excerpts of it remain in the
  historical pilot sets `data/pilot/`, `data/pilot/hard/` and `data/pilot/hard_posthoc/`.

### Corpus

The [e2e documentation](https://github.com/tester-army/e2e/tree/main/docs) © 2026 TesterArmy, Inc., licensed under the
Apache License 2.0 ([copy](LICENSES/Apache-2.0.txt)). Its NOTICE reads: "This product includes software developed at
TesterArmy, Inc. (https://tester.army)." The pages of commit `ef977f4` (pinned in `src/config.py`) are redistributed
unchanged in `data/raw/e2e_docs_snapshot/`, together with the vectors computed from them
(`data/processed/embeddings_*.npz`), so that the runs can be reproduced without the original repository
([ADR 0048](docs/adr/0048-korpus-und-chunk-vektoren-versioniert.md)). The pipeline modifies them before use; the
conversion rules are listed in [`docs/reference/corpus.md`](docs/reference/corpus.md) (decisions: ADR 0019, ADR 0038).
