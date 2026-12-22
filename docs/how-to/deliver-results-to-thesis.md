# Ergebnisse in die Bachelorarbeit übernehmen

*[Doku-Index](../README.md) · Anleitung · Verwandt: [Experiment durchführen](run-the-experiment.md), [Evaluation](../reference/evaluation.md#visualisierungen), [Datenformate](../reference/data-formats.md#auswertung-output)*

Das private Repo PaperLab bindet dieses Repo als Git-Submodul ein
(`scientific-papers/thesis/thesis-semester-7-rag-chunking_jonas/code/`); die Arbeit zitiert den dort festgehaltenen
Commit (Entscheidung im privaten, nicht öffentlichen Repo PaperLab: `docs/adr/0007-thesis-code-als-submodul.md`).

Voraussetzung: der Hauptlauf ist vollständig ([Experiment durchführen](run-the-experiment.md)); `analyse.py` bricht
sonst ab ([Skripte und Optionen](../reference/tooling.md#skripte-und-optionen)).

1. Ohne PaperLab-Checkout vorher `PAPERLAB_FONTS` setzen
   ([Umgebungsvariablen](../reference/tooling.md#umgebungsvariablen)).
2. `uv run python src/analyse.py` schreibt die Auswertung nach `output/`; die explorativen Modi von `src/explore.py`
   schreiben nach `output/explore/` ([Experiment durchführen](run-the-experiment.md#explorativer-stresstest)).
   Welche Dateien entstehen: [Datenformate](../reference/data-formats.md#auswertung-output) und
   [Explorative Auswertung](../reference/data-formats.md#explorative-auswertung-outputexplore).
3. Die geänderten Dateien unter `output/` auf einem eigenen Branch committen (`git switch -c <typ>/<thema>`, dann
   `git add output/` und `git commit`), pushen und einen Pull Request öffnen; Review und Merge nach den
   [Konventionen](../../AGENTS.md#conventions). Der Lauf-Branch `run/hauptlauf` ist seit PR #86 gemergt und nimmt
   keine Ausgaben mehr auf.
4. In PaperLab im Ordner der Arbeit (`scientific-papers/thesis/thesis-semester-7-rag-chunking_jonas/`) den
   Submodul-Zeiger auf den Merge-Commit setzen, den der Pull Request auf `main` erzeugt hat:
   `git -C code switch main && git -C code pull`, dann
   `git add code && git commit -m "chore(thesis): Code-Submodul auf <PR-Titel> (#<n>) angehoben"`.
5. Tabellen und Abbildungen in PaperLab einbinden (wie, regelt PaperLab: `sections/04_ergebnisse.tex`), danach
   `./paperlab check`.
