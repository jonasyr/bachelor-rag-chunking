# Ergebnisse nachvollziehen

*[Doku-Index](../README.md) · Anleitung · Verwandt: [Einrichten](set-up.md), [Experiment durchführen](run-the-experiment.md), [Datenformate](../reference/data-formats.md#versioniert-und-ignoriert), [ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)*

Für Begutachtende und alle, die die Zahlen der Arbeit aus dem Repo nachrechnen wollen. Ohne API-Schlüssel entstehen
Korpusdateien, Index, Retrieval, Retrieval-Metriken und alle Tabellen und Abbildungen neu; `git` zeigt danach, ob sie
mit den versionierten Dateien übereinstimmen. Netz braucht nur `uv sync` (Schritt 1) und der einmalige Download der
tiktoken-Kodierung `cl100k_base` beim ersten `chunking.py` (Schritt 2); danach läuft alles offline. tiktoken legt die
Kodierung ohne `TIKTOKEN_CACHE_DIR` in einem temporären Ordner ab, der einen Neustart nicht immer übersteht; wer
dauerhaft offline arbeiten will, setzt `TIKTOKEN_CACHE_DIR` auf einen festen Ordner. Hauptlauf und explorative
Auswertung liegen vollständig im Repo ([Plan](../plan.md#stand)). Einen Neulauf mit API-Schlüssel beschreibt
[Experiment durchführen](run-the-experiment.md#vollständiger-neulauf-durch-dritte).

## Ein Befehl

```bash
git clone https://github.com/jonasyr/bachelor-rag-chunking.git
bachelor-rag-chunking/scripts/reproduce.sh
```

Das Skript läuft aus jedem Arbeitsverzeichnis (es wechselt in die Repo-Wurzel), verlangt einen sauberen Arbeitsbaum,
führt die Schritte 1–7 unten aus und vergleicht in Schritt 8 mit den versionierten Dateien. Exit-Code 0 heißt: alles
bitgleich, nur die beiden Laufprotokolle haben neue Zeilen am Ende. Ohne die Arial-Datei (Schritt 6) lässt es die
Abbildungen und die beiden JSON-Dateien mit der `notes`-Zeile aus dem Vergleich und meldet das. Auf einem anderen
Prozessor kann die Vektorsuche die 6. Nachkommastelle eines Ähnlichkeitswerts anders runden (auf GitHub Actions am
21.12.2026: 13 Werte um 0,000001, alle Ränge, Chunks und Relevanzurteile gleich). Das Skript akzeptiert genau das,
meldet es und rechnet mit den versionierten Retrieval-Ergebnissen weiter, deren Prüfsummen die Laufprotokolle
festhalten; jede andere Abweichung bricht ab. Dauer: auf einem
Rechner ohne uv-Cache etwa 8–12 Minuten, fast nur für `uv sync` (rund 0,9 GB Pakete); die Rechenschritte selbst
brauchen etwa 2 Minuten. Die Laufprotokolle setzt danach `git checkout -- data/processed/embedding_runs.jsonl
data/evaluation/generation_runs.jsonl` zurück.

Der Test `tests/test_reproduce_output.py` prüft dasselbe automatisch für `output/` (Tabellen, CSV, JSON; ohne
Abbildungen, die `notes`-Zeile zu Arial entfernt er vor dem Vergleich): `uv run pytest tests/test_reproduce_output.py`,
nachdem `scripts/reproduce.sh` gelaufen ist (die CI macht es so). Die Läufe nutzten Python 3.13.7; bitgleich geprüft auch mit 3.14.

## Was sich wiederholen lässt und was nicht

| Teil | Wiederholbar | Grund |
|---|---|---|
| Korpus, Abschnitte, Chunks | bitgleich | Snapshot versioniert, Aufbereitung deterministisch ([ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)) |
| Index und Retrieval, Retrieval-Metriken | Ränge, Chunks und Metriken bitgleich; Ähnlichkeitswerte auf anderen Prozessoren bis ±0,000001 (siehe oben) | Chunk- und Fragevektoren versioniert, exakte Suche ([ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md), [ADR 0045](../adr/0045-retrieval-ergebnisse-versioniert.md)) |
| Tabellen, Kennzahlen, Abbildungen (`output/`) | bitgleich (Abbildungen und die `notes`-Zeile in `analysis.json`/`explore.json` nur mit Arial, Schritt 6) | aus versionierten Primärdaten berechnet ([ADR 0044](../adr/0044-statistische-auswertung.md)) |
| Antworten, Bewertungen, Zweitbewertung, RAGAS-Werte | nein; die versionierten Dateien sind die Primärdaten | Sprachmodelle antworten auch bei Temperatur 0 nicht bitgleich, Bewertungen sind menschliche Urteile ([ADR 0033](../adr/0033-antwortmodell.md), [ADR 0032](../adr/0032-blinde-rubrik-bewertung.md), [ADR 0046](../adr/0046-zweitbewertung.md), [ADR 0047](../adr/0047-ragas-als-triangulation.md)); die Skripte überschreiben sie nie |

Jeder Schritt prüft die SHA-256 seiner Eingaben gegen das Laufprotokoll und bricht bei einer Abweichung mit dem Befehl
ab, der fehlt; ein stilles Abweichen gibt es nicht.

## Schritte von Hand

1. Klonen und einrichten: `git clone https://github.com/jonasyr/bachelor-rag-chunking.git`, darin `uv sync`
   ([Einrichten](set-up.md), Schritte 0–1; kein `.env` nötig).
2. Korpusdateien aus dem versionierten Snapshot neu erzeugen:

   ```bash
   uv run python src/ingest.py
   uv run python src/preprocess.py
   uv run python src/chunking.py
   ```

   `chunking.py` lädt beim ersten Lauf die tiktoken-Kodierung `cl100k_base` (Netz, einmalig; siehe oben).
   Danach meldet `git status` keine Änderung an `docs/corpus_manifest.csv`. Wer den Snapshot zusätzlich gegen das
   Original-Repository prüfen will: `uv run python src/snapshot.py` (braucht Netz; bricht ab, wenn der geholte Commit
   nicht zu `docs/corpus_snapshot.txt` passt).
3. Index aus den versionierten Vektoren aufbauen: `uv run python src/embed.py`. Erwartet je Strategie
   `0 tokens, USD 0.0000, api_called=False`.
4. Retrieval und Retrieval-Metriken wiederholen:

   ```bash
   uv run python src/retrieve.py
   uv run python src/retrieve.py --control
   uv run python src/evaluate_retrieval.py
   uv run python src/evaluate_retrieval.py --control
   ```

5. Die ignorierten Wertedateien (`scores.csv`, `scores_control.csv`, `llm_rater/scores.csv`) aus den versionierten
   Bögen, Prüfantworten und dem Schlüssel neu schreiben, ohne API
   ([Hybride Bewertung](run-the-experiment.md#hybride-bewertung-ohne-zweite-person)). Zuerst baut der Scaffold die
   ignorierte Item-Datei `scoring_items.jsonl` neu, die `hybrid.py` prüft; Bogen und Schlüssel bleiben dabei
   unverändert, und das Laufprotokoll bekommt keine Zeile:

   ```bash
   uv run python src/evaluate_answers.py --mode scaffold
   uv run python src/hybrid.py --mode summarise
   uv run python src/hybrid.py --mode summarise-control
   ```

6. Auswertung: `uv run python src/analyse.py`. Ohne PaperLab-Checkout vorher `PAPERLAB_FONTS` auf den Ordner setzen,
   der `arial282/Arial282-Regular.ttf` enthält (`config.FIGURE_FONT_FILE`,
   [Umgebungsvariablen](../reference/tooling.md#umgebungsvariablen)). Ohne genau diese Datei weichen die PDFs ab
   (ein anderes Arial ergibt andere Bytes), und `output/analysis.json` sowie `output/explore/explore.json` bekommen
   eine `notes`-Zeile „Arial nicht gefunden …“; alle Zahlen und Tabellen bleiben gleich.
7. Explorative Auswertung ohne API (`output/explore/`):

   ```bash
   uv run python src/explore.py --mode reanalyse
   uv run python src/explore.py --mode analyse
   uv run python src/explore.py --mode classes
   uv run python src/explore.py --mode robustness
   uv run python src/explore.py --mode runs-analyse
   ```

8. Vergleichen. Unverändert sein müssen `output/`, `data/evaluation/` und `data/explore/`; neue Zeilen sind nur in den
   Laufprotokollen `data/processed/embedding_runs.jsonl` (Schritte 3–4, acht Zeilen) und
   `data/evaluation/generation_runs.jsonl` (Schritt 5, zwei Zeilen) erwartet
   ([Laufprotokoll](../reference/data-formats.md#laufprotokoll)):

   ```bash
   git diff --exit-code --stat -- . ':!data/processed/embedding_runs.jsonl' ':!data/evaluation/generation_runs.jsonl'
   git diff -- data/processed/embedding_runs.jsonl data/evaluation/generation_runs.jsonl | grep '^-[^-]'  # keine Ausgabe
   git status --short --untracked-files=all  # nur die beiden Laufprotokolle
   ```

## Zitierbare Lauf-Commits

Die Läufe mit API liefen auf dem Branch `run/hauptlauf`; jeder Laufeintrag nennt den Commit, auf dem er lief
(`git_commit`, sauberer Arbeitsbaum, Python 3.13.7, dasselbe `uv.lock`). Nach `main` kamen ihre Ergebnisse per
Squash-Merge, die Lauf-Commits selbst liegen also nicht auf `main`. Damit sie erreichbar bleiben, auch wenn der Branch
einmal fehlt, zeigt je Teil ein Tag auf den letzten Lauf-Commit (gesetzt am 22.12.2026 und auf GitHub veröffentlicht); frühere Lauf-Commits desselben Teils sind seine
Vorfahren. Der `src/`-Baum jedes Lauf-Commits ist identisch (gleicher Git-Tree-Hash) mit dem genannten `main`-Commit.

| Tag | Lauf-Commit | Datum | Teil, erzeugt | Code identisch mit `main` |
|---|---|---|---|---|
| `run-2026-11-16-retrieval` | `2b4e26d756c80f79a8264dd064053218563f0cea` | 16.11.2026 | Retrieval C1–C3 und K1 (Fragevektoren): `query_embeddings.npz`, `retrieved_results*.csv` | `e28833a` (#66) |
| `run-2026-11-16-generation` | `a18837419184654851e066cf05f325790e1ea8b8` | 16.11.2026 | Antworten C1–C3 und K0: `generated_answers*.csv` | `e28833a` (#66) |
| `run-2026-11-27-llm-rater` | `97a62cd79cdd7c109dbbcbf1786ada0f9a0dec8d` | 27.11.2026 | Bewertung C1–C3 durch das Sprachmodell: `llm_rater/` | `1efa3ba` (#73) |
| `run-2026-11-29-llm-rater-k0` | `6d61be0d22c2be2ba623761398d37d1a993680ec` | 29.11.2026 | Bewertung K0 durch das Sprachmodell: `scoring_sheet_control.csv`, `llm_rater/*_control*` | `1efa3ba` (#73) |
| `run-2026-11-29-ragas` | `5ea5d6feb2c5ff321be35ee420bb7520c9acf6f7` | 29.11.2026 | RAGAS (erste Sitzung auf `2a349ba`, Vorfahre): `ragas_scores.csv` | `81c9fb0` (#74; erste Sitzung `1efa3ba`) |
| `run-2026-11-30-stresstest` | `db2940bed593641647f25927694d24370222ea15` | 30.11.2026 | Stresstest (davor `8987531`, `0a11888`): `data/explore/{luna,mini}-k*` | `36bbdd9` (#77) |
| `run-2026-11-30-robustness` | `255341982114d52807307346e043b83202e85c97` | 30.11.2026 | Robustheitsläufe (davor acht weitere Lauf-Commits): `data/explore/robust/` | `e37501d` (#85) |

Ohne Tag: Die Chunk-Vektoren vom 18.10.2026 (`embeddings_*.npz`) haben keinen Commit im Laufeintrag (das Feld kam
später); sie sind per SHA-256 an die Chunks gebunden, und Schritt 3 prüft das. Jonas' Bewertung (26.–29.11.2026) ist
keine Code-Ausführung; Kernpunkte und Werte nennt das [Experiment-Protokoll](../reference/experiment-record.md).
Ergebnisse auf `main`: PR #75 (Hauptlauf), PR #80 (Stresstest) und PR #86 (Robustheitsläufe). Die API-Schritte lassen sich mit neuerem
Code nicht bitgleich wiederholen (Modelle); alle Auswertungen ohne API (`output/`, `output/explore/`) erzeugt Version
1.0.2 (DOI aller Versionen [10.5281/zenodo.25542719](https://doi.org/10.5281/zenodo.25542719); 1.0.0 und 1.0.1 mit gleichem Code) aus den
versionierten Primärdaten bitgleich neu (Schritte oben).
