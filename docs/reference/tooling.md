# Werkzeuge und Repository

*[Doku-Index](../README.md) · Referenz · Verwandt: [Konfiguration](configuration.md), [Datenformate](data-formats.md), [Experiment durchführen](../how-to/run-the-experiment.md)*

## Tech-Stack

Entscheidungen: [ADR 0015](../adr/0015-tech-stack.md) (Stack), [ADR 0016](../adr/0016-modell-neutralitaet.md)
(Modellwahl), [ADR 0023](../adr/0023-embedding-modell.md) (Embedding-Modell und Pins). Parameterwerte:
[Konfiguration](configuration.md). Abhängigkeiten und Pins: `pyproject.toml`, `uv.lock`.

| Zweck | Werkzeug |
|-------|----------|
| Sprache | Python ≥ 3.11 |
| Paketverwaltung | **uv** + `pyproject.toml` (inkl. `uv.lock` für reproduzierbare Installs; Gruppe `dev`: pytest) |
| Dokumentverarbeitung | Standardbibliothek: `re`, `pathlib`, `csv`, `json` (`src/mdx.py`, `src/preprocess.py`) |
| Markdown-Darstellung | `markdown-it-py` (formatierte Ansicht in der App: `src/catalogue_store.py`, `src/scoring_store.py`) |
| Token-Zählung | `tiktoken` 0.13.0 (gepinnt), gekapselt in `src/tokens.py` ([ADR 0019](../adr/0019-korpus-ausschnitt.md)) |
| Embeddings | OpenAI API (`openai` 2.44.0, gepinnt), Modell `config.EMBEDDING_MODEL` ([ADR 0023](../adr/0023-embedding-modell.md)) |
| Vector Store | Chroma (`chromadb` 1.5.9, gepinnt, [ADR 0023](../adr/0023-embedding-modell.md); lokal, persistent; Kosinus, exakte Suche geprüft, [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md)) |
| Numerik | NumPy (Vektordateien `.npz`, exakter Kosinus) |
| Statistik | SciPy (`scipy` 1.17.1, gepinnt; Friedman-, Wilcoxon-Test, Spearman in `src/stats.py`, [ADR 0044](../adr/0044-statistische-auswertung.md)) |
| LLM | `config.LLM_MODEL` über die OpenAI Chat Completions API, `config.LLM_REASONING_EFFORT`, `config.LLM_TEMPERATURE` (`src/llm_client.py`, [ADR 0033](../adr/0033-antwortmodell.md)) |
| Umgebung | `python-dotenv` (`.env`) |
| Datenanalyse | Pandas |
| Diagramme | Matplotlib (PDF-Abbildungen der Auswertung, `src/report_figures.py`) |
| App/Dashboard | Streamlit (`app/catalogue_editor.py` mit den Seiten Catalogue und Scoring) |
| Evaluation | eigene Skripte (regelbasierte Bewertung, [ADR 0035](../adr/0035-regelbasierte-bewertung.md)); RAGAS als feste Triangulation nach der regelbasierten Bewertung ([ADR 0047](../adr/0047-ragas-als-triangulation.md)) |

RAGAS läuft in `src/ragas_eval.py` ([Pins](#ragas-pins)). Telemetrie: Chroma bleibt abgeschaltet
([ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md)); zu RAGAS siehe
[Umgebungsvariablen](#umgebungsvariablen).

### RAGAS-Pins

`ragas` 0.4.3 und `langchain-community` 0.4.1 sind in `pyproject.toml` exakt gepinnt. `ragas` bestimmt Prompts,
Rechenweg und die NaN-Fälle der Metriken (die Begründungen in `config.RAGAS_NAN_REASONS` nennen Stellen im Code dieser
Version), und `JudgeLLM` in `src/ragas_client.py` hängt an einer internen Methode; ein anderer Stand ändert die Werte
oder bricht den Aufbau (ein Test prüft die Bindung an die Version). `langchain-community` 0.4.2 hat ein Modul
entfernt, das `ragas` 0.4.3 noch importiert. Verfahren und Begründung der Einstellungen:
[Evaluation](evaluation.md#triangulation).

## Repository-Struktur

```
bachelor-rag-chunking/
├── README.md  AGENTS.md  CLAUDE.md     (Einstieg; CLAUDE.md enthält nur @AGENTS.md)
├── GLOSSARY.md  AI_DISCLOSURE.md  CITATION.cff  (Begriffe, KI-Offenlegung, Zitierangaben)
├── pyproject.toml  uv.lock  .python-version  .env.example  .pre-commit-config.yaml
├── LICENSE  LICENSES/                  (MIT; Apache-2.0, siehe README)
├── .github/workflows/ci.yml            (CI)
├── .github/dependabot.yml              (monatliche Updates der GitHub Actions)
├── .claude/  .codex/  .serena/         (Agenten-Einstellungen, codex-reviewer, Agenten-Notizen; versioniert)
├── src/                                (Pipeline; alle Parameter in config.py)
│   ├── snapshot.py ingest.py preprocess.py mdx.py    (Korpus)
│   ├── chunking.py embed.py retrieve.py               (Chunks, Vektoren, Retrieval)
│   ├── catalogue.py freeze.py closed_book.py          (Fragenkatalog, Einfrieren, Closed-Book-Prüfung)
│   ├── generate.py evaluate_retrieval.py evaluate_answers.py control_k0.py
│   ├── ragas_eval.py ragas_client.py                  (RAGAS, ADR 0047)
│   ├── second_rater.py agreement.py llm_rater.py      (Zweitbewertung, Übereinstimmung, LLM-Gegenprobe, ADR 0046)
│   ├── hybrid.py                                      (hybride Bewertung: Zusatzfragen, Zusammenführen, K0, ADR 0051)
│   ├── analyse.py analysis_data.py stats.py           (Auswertung, Tests und Effektstärken, ADR 0044)
│   ├── report_tables.py report_figures.py             (LaTeX-Tabellen, PDF-Abbildungen)
│   ├── explore.py explore_*.py                        (explorative Auswertung, Stresstest, Robustheitsläufe, ADR 0052–0054)
│   └── …                                              (Hilfsmodule, z. B. tokens.py, run_log.py, scoring_store.py)
├── app/                                (Streamlit: catalogue_editor.py = Router, Seiten Catalogue und Scoring)
├── .streamlit/config.toml              (Thema und localhost-Bindung der App)
├── scripts/                            (reproduce.sh, config_values.py, compare_retrieval.py, difficulty_probe.py, remap_pilot.py (historisch), corpus_probe/)
├── tests/                              (pytest, siehe Tests)
├── data/
│   ├── raw/e2e_docs_snapshot/          (Snapshot, versioniert, ADR 0048)
│   ├── processed/                      (documents, sections, chunks_* (neu erzeugt); embeddings_*, embedding_runs
│   │                                    (versioniert); archive_vue_2026-10-18/ (historisch))
│   ├── evaluation/                     (Katalog, Ground Truth, Ergebnisse, llm_rater/; archive_vue/)
│   ├── explore/                        (Sets des Stresstests; robust/: Robustheitsläufe; ADR 0052, 0053)
│   ├── pilot/                          (Pilot-Sets: e2e/ (aktuell), e2e_jonas/; ., hard/, hard_posthoc/
│   │                                    historisch, Vue-IDs)
│   └── corpus_probe/                   (Korpusauswahl: Kandidaten, Ergebnisse, Wertung)
├── chroma_db/                          (Chroma-Index, embed.py baut ihn aus den Vektoren)
├── output/                             (tables/, figures/, analysis.json; schreibt analyse.py;
│                                        explore/ schreibt explore.py, ADR 0052)
└── docs/                               (Index: docs/README.md)
```

Dateien in `data/` und ihre Formate: [Datenartefakte und Formate](data-formats.md); welche Dateien versioniert und
welche ignoriert sind: [Versioniert und ignoriert](data-formats.md#versioniert-und-ignoriert).

Module ohne eigenen Aufruf, die die Skripte oben nutzen:

| Modul | Aufgabe |
|---|---|
| `src/tokens.py` | Token-Zählung für Ingest, Preprocessing und Chunking ([ADR 0019](../adr/0019-korpus-ausschnitt.md)) |
| `src/mdx.py` | MDX-Seiten in Markdown umwandeln ([ADR 0042](../adr/0042-mdx-umwandlung.md)) |
| `src/embedding_client.py`, `src/canary.py` | Embeddings über die API; Modellstand-Prüfung, bevor neue Vektoren hinzukommen ([ADR 0023](../adr/0023-embedding-modell.md), [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md)) |
| `src/vector_index.py` | Chroma-Collections mit exakt nachgeprüfter Kosinus-Suche ([ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md)) |
| `src/relevance.py` | Relevanz eines Chunks über die Token-Überlappung mit annotierten Abschnitten ([ADR 0019](../adr/0019-korpus-ausschnitt.md), [ADR 0026](../adr/0026-c3-vergleichbarkeit.md)) |
| `src/llm_client.py`, `src/prompt.py` | Chat-Aufrufe und Prompts der Antwortgenerierung ([ADR 0033](../adr/0033-antwortmodell.md), [Prompts](prompts.md)) |
| `src/run_log.py`, `src/journal.py` | Laufprotokolle und ihre Prüfung ([Laufprotokoll](data-formats.md#laufprotokoll)); Journal der API-Schritte ([ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)) |
| `src/atomic_csv.py`, `src/catalogue_plan.py`, `src/catalogue_review.py`, `src/catalogue_store.py` | Katalogdateien streng lesen und atomar schreiben, Stichprobenplan, KI-Durchsicht, Datenzugriff des Editors ([ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md)) |
| `src/catalogue_aids.py`, `src/catalogue_overlap.py` | Schreibhilfen des Editors und Abschnitte mit gleichem Text oder Inhalt ([ADR 0049](../adr/0049-schreibhilfen-im-editor.md)) |
| `src/explore_sets.py`, `src/explore_runs.py`, `src/explore_retrieval.py`, `src/explore_classes.py`, `src/explore_robust.py`, `src/explore_stats.py` und die `*_report.py` dazu | Sets, Läufe, Auswertungen, Tabellen und Abbildungen von `explore.py` ([ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md), [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md), [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md)) |
| `src/scoring_rules.py`, `src/scoring_store.py` | Regeln der Bewertung, Datenzugriff der Bewertungsseite ([ADR 0034](../adr/0034-bewertung-in-der-app.md), [ADR 0035](../adr/0035-regelbasierte-bewertung.md)) |
| `app/catalogue_page.py`, `app/scoring_page.py`, `app/ui_theme.py` | die Seiten Catalogue und Scoring und ihr gemeinsames Aussehen; `app/catalogue_editor.py` leitet zu ihnen |
| `scripts/corpus_probe/common.py` | gemeinsame Pfade und Hilfen der Korpusauswahl |

## Skripte und Optionen

Alle Schritte laufen aus der Repo-Wurzel (`uv run python src/<schritt>.py` bzw. `scripts/<skript>.py`); Reihenfolge:
[Experiment durchführen](../how-to/run-the-experiment.md). `--help` zeigt die Optionen nur bei den Skripten mit
argparse (`chunking.py`, `embed.py`, `retrieve.py`, `catalogue.py`, `generate.py`, `evaluate_retrieval.py`,
`evaluate_answers.py`, `second_rater.py`, `hybrid.py`, `llm_rater.py`, `ragas_eval.py`, `analyse.py`, `explore.py`). `snapshot.py`, `ingest.py` und
`preprocess.py` lesen keine Argumente: auch mit `--help` führen sie den Schritt aus, und `snapshot.py` lädt den Korpus
(flacher `git fetch`) und ersetzt den Inhalt von `data/raw/e2e_docs_snapshot/`.

| Skript | Optionen |
|---|---|
| `snapshot.py`, `ingest.py`, `preprocess.py` | keine (siehe oben); `preprocess.py` verweigert eine schon aufbereitete `documents.jsonl` (vorher `ingest.py`), und `chunking.py` bricht ab, wenn `sections.jsonl` nicht zu `documents.jsonl` passt ([Korpus-Snapshot erstellen](../how-to/create-corpus-snapshot.md)) |
| `chunking.py`, `embed.py` | `--strategy C1\|C2\|C3\|K1\|all` (Standard `all` = C1–C3, dann die Kontrolle K1; [ADR 0026](../adr/0026-c3-vergleichbarkeit.md)) |
| `retrieve.py` | ohne Option alle Strategien C1–C3 ([ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md)); `--control` nur die Kontrolle K1; bricht auf dem Hauptkatalog ohne passenden Freeze-Datensatz ab ([ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md)) |
| `catalogue.py` | `plan` (Stichprobenplan einmal ziehen, [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md)), `sections` (Nachschlageliste schreiben), `find TERM` (wörtliche Suche, Groß-/Kleinschreibung egal, nur der innerste Abschnitt), `show SECTION_ID`, `check [--draft]` (Abdeckungsprüfung; `--draft` scheitert nur an Fehlern), `screen` (Closed-Book-Antworten neuer oder geänderter Fragen nach `closed_book_screen.csv`; ruft die API; verweigert nach dem Einfrieren; [ADR 0040](../adr/0040-closed-book-pruefung.md)), `freeze` (strenge Prüfung einschließlich Closed-Book-Prüfung: jede Frage geprüft und beurteilt, Anteil `config.CLOSED_BOOK_MIN_DEPENDENT_SHARE` retrieval-abhängig; dann Freeze-Datensatz); [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md), [ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md) |
| `app/catalogue_editor.py` | `uv run streamlit run app/catalogue_editor.py --server.address localhost` (die Option bindet unabhängig vom Arbeitsverzeichnis; `.streamlit/config.toml` gilt nur beim Start aus der Repo-Wurzel); zwei Seiten: „Catalogue“ (Reiter Write, Review und Closed-book, im letzten die Urteile `hit`/`miss`, [ADR 0040](../adr/0040-closed-book-pruefung.md); schreibgeschützt nach dem Einfrieren, [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md)) und „Scoring“ (blinde Bewertung, schreibgeschützt nach dem Entblinden, [ADR 0034](../adr/0034-bewertung-in-der-app.md)); mit `SCORING_RATER=R2` nur „Scoring“ mit dem Satz der zweiten Person ([ADR 0046](../adr/0046-zweitbewertung.md); siehe [Umgebungsvariablen](#umgebungsvariablen)) |
| `generate.py` | ohne Option alle Strategien C1–C3 und im selben Lauf die Kontrolle K0 ohne Retrieval (`generated_answers_control.csv`, [ADR 0041](../adr/0041-kontrolle-k0.md); K1 bekommt keine Antworten, [ADR 0026](../adr/0026-c3-vergleichbarkeit.md)); `--set DIR` ein Pilot-Set (z. B. `data/pilot/hard`); braucht `OPENAI_API_KEY`; überschreibt nie eine vorhandene `generated_answers.csv` oder `generated_answers_control.csv`, bricht vor dem ersten API-Aufruf ab, wenn die Ergebnisdatei nicht aus dem letzten Retrieval-Lauf über die aktuellen Fragen und Chunk-Dateien stammt, und ohne Schreiben bei abgeschnittener oder leerer Antwort, wechselndem Modell oder Fingerabdruck oder geänderter Erstellzeit des Modells hinter dem Alias; auf dem Hauptkatalog ohne passenden Freeze-Datensatz ([ADR 0033](../adr/0033-antwortmodell.md), [ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md)) |
| `evaluate_retrieval.py` | `--control` die Kontrolle K1; `--set DIR` ein Pilot-Set (Dateien und `runs.jsonl` im Set-Ordner); trägt einen Eintrag `evaluate_retrieval` ins Laufprotokoll ein ([Datenformate](data-formats.md#laufprotokoll)); k ist immer `config.TOP_K` ([ADR 0014](../adr/0014-temperatur-und-topk.md)); schreibt `retrieval_scores*.csv` und gibt die Mittel je Strategie, Fragetyp und Konstruktionsklasse für Haupt- und Sensitivitätsregel aus; bricht auf dem Hauptkatalog ohne passenden Freeze-Datensatz ab und wenn `is_relevant` nicht zur Ground Truth passt |
| `evaluate_answers.py` | `--mode scaffold\|summarise` (Pflicht): `scaffold` schreibt aus `generated_answers.csv` Lesepaket, Bewertungsbogen, Schlüssel und Einträge der Bewertungsseite (`scoring_items.jsonl`, [ADR 0034](../adr/0034-bewertung-in-der-app.md)) der blinden Bewertung ([ADR 0032](../adr/0032-blinde-rubrik-bewertung.md); nie über einen vorhandenen Bogen oder Schlüssel; nur, wenn Antworten und Chunk-Dateien die des letzten Generierungslaufs sind, [ADR 0033](../adr/0033-antwortmodell.md)); beide nur mit eingefrorenem Hauptkatalog ([ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md)) und nur, wenn jede Frage des Katalogs genau eine Zeile je Strategie C1–C3 hat; `summarise` prüft den Bogen gegen den Schlüssel und jede Bewertung (ganze Zahl 0–2), prüft mit `scoring_checks.csv` die eingefrorenen Kernpunkte und jede Bogenzeile gegen die aktuellen Regeln ([ADR 0035](../adr/0035-regelbasierte-bewertung.md), [ADR 0036](../adr/0036-regelbasierte-bewertung-verpflichtend.md)), schreibt `scores.csv` mit `total_score` und gibt Mittel, Median und Standardabweichung je Strategie, Fragetyp und Konstruktionsklasse aus; `--set DIR` ein Pilot-Set (Dateien im Set-Ordner, Antworten aus `generate.py --set`), `--limit N` nur mit `--set`: die ersten N Fragen nach ID (in beiden Modi gleich angeben; der Hauptkatalog wird immer vollständig bewertet); `--control` dieselben Modi für die Kontrolle K0 (`src/control_k0.py`, [ADR 0041](../adr/0041-kontrolle-k0.md)): `scaffold` erst, wenn `scores.csv` existiert, für deren Fragen; `summarise` schreibt `scores_control.csv` und vergleicht K0 mit C1–C3 über `config.CONTROL_CRITERIA`, auch nach Closed-Book-Urteil; nicht mit `--limit` |
| `second_rater.py` | Zweitbewertung ([ADR 0046](../adr/0046-zweitbewertung.md)): `--mode draw` zieht die 12 Fragen (nach dem Einfrieren, vor eigenen Werten; überschreibt nie), `--mode export` schreibt den Satz für R2 nach `data/evaluation/second_rater/` (der Ordner entsteht dabei), `--mode close` schließt R2s Bewertung ab; Ersatzverfahren: `--mode mark` hält fest, dass die Stichprobe in Jonas' Bewertung bewertet ist, `--mode repeat` schreibt frühestens `config.INTRA_RATER_MIN_DAYS` Tage danach den Wiederholungssatz nach `data/evaluation/intra_rater/`, `--mode close --repeat` schließt ihn ab; `--set DIR` ein Pilot-Set (die Prüfungen auf eigene Werte und `scores.csv` warnen dort nur), `--questions N` (Stichprobengröße; Pflicht mit `--mode draw --set`, sonst nicht erlaubt); Verfahren: [Evaluation](evaluation.md#zweitbewertung) |
| `hybrid.py` | Hybride Bewertung ([ADR 0051](../adr/0051-hybride-bewertung.md)): `--mode draw` zieht die 12 Zusatzfragen aus den Fragen außerhalb der Stichprobe (nach dem Einfrieren und der Ziehung der Stichprobe, vor eigenen Werten außerhalb der Stichprobe; überschreibt nie); `--mode summarise` führt Jonas' Werte (24 Fragen) und die des Sprachmodells (übrige) zu `scores.csv` mit Spalte `rater` zusammen und schreibt `llm_rater/scores.csv` (nach `llm_rater.py`); `--mode summarise-control` schreibt `scores_control.csv` aus der K0-Bewertung des Sprachmodells (nach `llm_rater.py --control`); `--set DIR` ein Pilot-Set (die Prüfung auf eigene Werte beim Ziehen warnt dort nur); Ablauf: [Experiment durchführen](../how-to/run-the-experiment.md#hybride-bewertung-ohne-zweite-person) |
| `llm_rater.py` | LLM-Gegenprobe der Prüffragen für die Antworten C1–C3 nach `data/evaluation/llm_rater/` ([ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)); `--control` für die K0-Antworten (nach `evaluate_answers.py --mode scaffold --control`, ohne `grounded`, [ADR 0051](../adr/0051-hybride-bewertung.md)); ruft die API nur bei committetem Code-Stand, einmal mit Journal, überschreibt nie; `--set DIR` ein Pilot-Set (nie der Hauptkatalog); Verfahren: [Evaluation](evaluation.md#zweitbewertung) |
| `ragas_eval.py` | ohne Option die Antworten C1–C3 des Hauptkatalogs nach `data/evaluation/ragas_scores.csv` ([ADR 0047](../adr/0047-ragas-als-triangulation.md)); `--set DIR` ein Pilot-Set (Dateien und `runs.jsonl` im Set-Ordner); `--repeat` (nur mit Pilot-Set) ein zweiter Lauf nach `ragas_scores_repeat.csv`, setzt den passenden `ragas`-Eintrag voraus; braucht `OPENAI_API_KEY`; überschreibt nie, bricht vor dem ersten API-Aufruf ab, wenn der Katalog nicht eingefroren ist, `generated_answers.csv` nicht aus dem letzten `generate`-Lauf stammt oder (Hauptkatalog) der `summarise`-Eintrag fehlt, und ohne Schreiben bei ungültigem Wert, Fehler des Richters oder wechselndem Modell, Fingerabdruck oder Erstellzeit; Formate: [Datenformate](data-formats.md#ragas), Verfahren: [Evaluation](evaluation.md#triangulation) |
| `analyse.py` | ohne Option die Auswertung des Hauptkatalogs nach `output/` (nur bei eingefrorenem Katalog und aktuellen Laufeinträgen von `evaluate_retrieval` und `summarise`, im hybriden Lauf `hybrid_summarise`; `summarise_control` nur, wenn `scores_control.csv` existiert, sonst Hinweis); `--set DIR` ein Pilot-Set, schreibt nach `DIR/output/` (fehlt einem Pilot ein Laufeintrag, mit Hinweis); gibt die Hinweise zu entfallenen Teilen aus; Verfahren: [Evaluation](evaluation.md#statistische-auswertung), [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `explore.py` | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md), explorativ, schreibt nur nach `output/explore/` und `data/explore/`, nie in die Dateien des Hauptlaufs: `--mode reanalyse` Nachauswertung des Hauptlaufs ohne API (Retrieval-Kurven, Kontextbudget, TOST, Sensitivität, Gewinne/Verluste, Fallbeispiele, Effizienz `explore_efficiency` nach dem Nachtrag zu [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md), Ähnlichkeitskurve `explore_similarity` zweier per Regel gewählter Beispielfragen, feste Kosinus-Schwelle statt Top-k `explore_threshold`); `--mode preflight` kostenlose Prüfung der Erstellzeit von Antwortmodell, Richter und schwachem Modell gegen den Hauptlauf mit Kostenschätzung und Urteil gegen `config.STRESS_BUDGET_USD` (gibt nichts aus, speichert das Ergebnis in `preflight.json` des Ordners der Sets; über dem Budget verweigern `prepare` und die bezahlten Schritte; `--drop N` verwirft die ersten N Bedingungen von `config.STRESS_DROP_ORDER` und hält sie fest); `--mode prepare`, `generate`, `rate`, `ragas` je `--condition NAME` (Set-Ordner anlegen, Antworten erzeugen, mit dem Sprachmodell bewerten, RAGAS; die drei letzten rufen die API, einmal mit Journal, überschreiben nie); `--mode analyse` Auswertung des Stresstests ohne API (nur Werte des Sprachmodells, Zelle k = 5 und K0 von `gpt-6-luna` nach der Vorabprüfung, schreibt `explore_stress_*` und den Schlüssel `stress` von `explore.json`; eine fehlende Bedingung wird vermerkt, eine geänderte Datei bricht ab); `--mode classes` Fragegruppen (H3) ohne API (Differenzen C3 − C1 und C3 − C2 je Fragetyp und Konstruktionsklasse über die Zellen des Stresstests, globaler Permutationstest, Mechanismus, adaptive Strategie, Richtereffekt; schreibt `explore_classes*`, `explore_router` und den Schlüssel `classes`); `--mode robustness` Robustheit ohne API (H2 innerhalb der Fragen, Vierfeldertafeln und Positivübereinstimmung je Prüffrage, Sprachmodell minus Mensch je Strategie, Kernpunkt-Anteil, Ablehnungen und Vorzeichentest; schreibt `explore_h2_within`, `explore_judge_*`, `explore_finer` und den Schlüssel `robustness`); Robustheitsläufe ([ADR 0053](../adr/0053-explorative-robustheitslaeufe.md)): `--mode runs-preflight [--drop N]` (kostenlose Vorabprüfung mit Schätzung und Urteil gegen `config.ROBUST_BUDGET_USD`), `--mode runs-prepare [--run NAME]`, die bezahlten `--mode runs-generate --run NAME`, `--mode runs-rate --run NAME`, `--mode runs-embed` (sauberer Arbeitsbaum, Budget und Modellstand vor jedem Aufruf, Journal) und `--mode runs-analyse` (ohne API, Schlüssel `robust_runs`); `--robust DIR` anderer Ordner der Läufe; `prepare` ohne `--condition` legt alle Bedingungen an, `generate`, `rate` und `ragas` brauchen `--condition`, `preflight.json` und einen sauberen Arbeitsbaum, `generate` eine Kostenprüfung seiner Generierungszeile unter `config.STRESS_BUDGET_USD`, `rate` zudem die erzeugten Antworten und eine Neuschätzung der Kosten unter `config.STRESS_BUDGET_USD`, `ragas` die Bewertung des Sets (`explore_scores`) und dieselbe Kostenprüfung und misst nur die Metriken der Bedingung, `--sets DIR` anderer Ordner der Sets (Standard `data/explore/`); `--out DIR` anderer Ausgabeordner (`reanalyse`, `analyse`, `classes`, `robustness`, `runs-analyse`), `--root DIR` liest die Daten eines anderen Checkouts (z. B. des Hauptlaufs) bei Code aus diesem; Verfahren: [Evaluation](evaluation.md#explorative-auswertung), Dateien: [Datenformate](data-formats.md#explorative-auswertung-outputexplore), Ablauf: [Experiment durchführen](../how-to/run-the-experiment.md#explorativer-stresstest) |
| `scripts/reproduce.sh` | keine Optionen; aus jedem Arbeitsverzeichnis aufrufbar (wechselt in die Repo-Wurzel): alle Schritte ohne API von `uv sync --frozen` bis `explore.py --mode runs-analyse`, danach Vergleich mit den versionierten Dateien; Exit-Code ≠ 0 bei einer Abweichung ([Ergebnisse reproduzieren](../how-to/reproduce-the-results.md)) |
| `scripts/config_values.py` | keine Optionen; gibt die Pfade, die `reproduce.sh` braucht, als `NAME=Pfad` (relativ zur Repo-Wurzel) aus `src/config.py` aus; das Skript übernimmt sie mit `eval`, statt eigene Pfade zu führen |
| `scripts/compare_retrieval.py` | `DATEI`, versionierte Fassung auf stdin; von `reproduce.sh` aufgerufen: nimmt eine neu erzeugte Retrieval-Datei nur an, wenn alle Zeilen außer dem Score gleich sind und jeder Score höchstens `config.REPRODUCE_SCORE_TOLERANCE` abweicht |
| `scripts/difficulty_probe.py` | `SET_DIR` (Pflicht): Pilot-Set relativ zur Repo-Wurzel, auf dem e2e-Korpus `data/pilot/e2e`; die Vue-Sets laufen nur gegen einen wiederhergestellten Vue-Korpus; läuft C1–C3 und K1, schreibt die Ergebnisdateien des Sets; Sets: [Datenformate](data-formats.md#pilot-sets) |
| `scripts/remap_pilot.py` | einmalig, historisch (Korpuswechsel innerhalb von Vue.js; gilt nicht für e2e): `OLD_DIR PILOT_DIR [PILOT_DIR …]` (Pfade relativ zum Arbeitsverzeichnis, also der Repo-Wurzel); bildet die Pilot-Ground-Truth über Pfad und Anker auf neue IDs ab und überschreibt sie ([ADR 0025](../adr/0025-korpus-guide-api-styleguide.md)) |
| `scripts/corpus_probe/` | `probe_corpus.sh NAME [--recorded]` (ein Kandidat aus `candidates.csv` auf seinem Commit; ruft die OpenAI-API; `--recorded` wiederholt die aufgezeichneten Proben), einzeln `to_docs.py NAME SOURCE`, `build_probes.py NAME [--recorded]`, `run_probes.py NAME "PRODUCT" [--recorded]`; `summarise.py` (Wertung aus den abgelegten Daten, ohne API); `question_probe.py sample NAME…`, `answer NAME…`, `blind BATCH NAME…`, `unblind`, `summary` (Closed-Book-Fragen, `answer` ruft die API); Verfahren: [Korpusauswahl](corpus-selection.md) |

## Umgebungsvariablen

| Variable | Wirkung |
|---|---|
| `OPENAI_API_KEY` | Aus der Umgebung oder `.env` (`python-dotenv`); gelesen nur, wenn ein Schritt die API aufruft: `src/embedding_client.py` für `embed.py` und `retrieve.py` (bei neuen Fragevektoren, auch über `scripts/difficulty_probe.py`), `src/llm_client.py` (Client aus `src/embedding_client.py`) für `generate.py`, `llm_rater.py` und `catalogue.py screen`, `src/ragas_client.py` für `ragas_eval.py`, `explore.py` in den Modi `preflight`, `generate`, `rate`, `ragas`, `runs-preflight`, `runs-generate`, `runs-rate` und `runs-embed`, außerdem `scripts/corpus_probe/run_probes.py` (auch über `probe_corpus.sh`) und `question_probe.py answer`. Fehlt er bei einem API-Aufruf, bricht der Schritt mit einer Meldung ab. Tests und alle übrigen Schritte brauchen ihn nicht. |
| `SCORING_RATER` | Name aus `config.SECOND_RATER_ENV`. Ungesetzt: die volle App. `R2`: nur die Seite „Scoring“ mit dem Satz der zweiten Person ([ADR 0046](../adr/0046-zweitbewertung.md)); `R1W`: dasselbe mit Jonas' Wiederholungssatz ([Ersatzverfahren](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)). Jeder andere Wert bricht ab (`scoring_store.rater_mode`), damit ein Tippfehler nie die eigenen Sätze zeigt. |
| `PAPERLAB_FONTS` | Ordner mit der Schrift `config.FIGURE_FONT_FILE` (Arial) für die Abbildungen von `analyse.py` und `explore.py`. Ungesetzt sucht `src/report_figures.py` im Ordner `fonts/` eines umgebenden PaperLab-Checkouts; ohne Fund zeichnet es in DejaVu Sans und gibt einen Hinweis aus. Nötig in einem eigenständigen Klon dieses Repos. |
| `RAGAS_DO_NOT_TRACK` | Wird nicht gelesen, sondern gesetzt: `src/ragas_client.py` setzt sie vor dem ersten RAGAS-Import aus `config.RAGAS_DO_NOT_TRACK` (`true`), `tests/conftest.py` beim Import. Das unterbindet nur das Senden der Nutzungsdaten; RAGAS 0.4.3 legt trotzdem eine zufällige Kennung unter `~/.local/share/ragas/uuid.json` an (keine personenbezogenen Daten, kein Netz). |

## Qualitätswerkzeuge

| Werkzeug | Was | Wo |
|---|---|---|
| ruff | Lint (E, F, W, I, B, UP) und Formatierung, Zeilenlänge 100; maßgeblich ist die in `.pre-commit-config.yaml` gepinnte Version (`uvx pre-commit run --all-files`), nicht ein freies `uvx ruff` mit neuester Version | `pyproject.toml` `[tool.ruff]` |
| pre-commit | ruff (mit `--fix`) und ruff-format, große Dateien (> 5 MB, außer den Chunk-Vektoren, den Journalen und `data/explore/robust/embed-small/`), private Schlüssel, Merge-Konflikte, YAML/TOML, Zeilenende am Dateiende und Leerzeichen am Zeilenende (beide nicht unter `data/`); `data/raw/` ist von allen Hooks ausgenommen, damit der Snapshot byte-gleich bleibt ([ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)). `pre-commit run --all-files` prüft nur versionierte Dateien: neue Dateien vorher mit `git add` aufnehmen | `.pre-commit-config.yaml` |
| pytest | siehe [Tests](#tests) | `tests/`, `pyproject.toml` `[tool.pytest.ini_options]` |
| Pyright (Editor) | Typprüfung mit uv-venv und `src/` als Importpfad | `pyproject.toml` `[tool.pyright]` |
| GitHub Actions | `uv sync --locked` (bricht bei einem `uv.lock` ab, das nicht zu `pyproject.toml` passt), alle pre-commit-Hooks, `compileall` für `src/`, `app/`, `scripts/` und `tests/`, `scripts/reproduce.sh` (alle Offline-Ergebnisse neu und gegen die versionierten Dateien verglichen), `pytest` (bei Push auf `main` und jedem Pull Request; Token nur mit Leserecht) | `.github/workflows/ci.yml` |
| Dependabot | monatlich ein gebündelter PR für die GitHub Actions der CI; die Python-Pakete (`uv.lock`) bleiben bis zur Abgabe fest, damit sich die Umgebung des Experiments nicht ändert. Bekannte Sicherheitslücken meldet GitHub als Dependabot-Alert (in den Repo-Einstellungen an) | `.github/dependabot.yml` |

## Tests

- Konfiguration: `pythonpath = ["src"]` (Tests importieren Module über den bloßen Namen, z. B. `import chunking`),
  `testpaths = ["tests"]`.
- Kein Netz: Tests rufen nie die OpenAI-API auf und erreichen kein Netz außer dem einmaligen Download der
  `tiktoken`-Kodierung `cl100k_base`; die Snapshot-Tests nutzen ein lokales Git-Repository, `test_ragas_client.py`
  einen `httpx.MockTransport`. Ein Test, der anderes erreichen kann, ist ein P1-Befund
  ([AGENTS.md](../../AGENTS.md#tests)).
- Fixture `fake_embedder` (`tests/conftest.py`): `FakeEmbedder` liefert deterministische 16-dimensionale
  Einheitsvektoren aus dem Text-Hash und zeichnet jeden Aufruf auf; ein anderer `salt` simuliert ein geändertes Modell
  hinter demselben Namen. LLM-Schritte bekommen in Tests eine Fake-Funktion statt des Clients.
- Autouse-Fixtures in `tests/conftest.py` (gelten für jeden Test):
  - `test_area_minimums` setzt `catalogue.AREA_MIN_QUESTIONS` auf die Mindestzahlen des kleinen Testkorpus
    (`TEST_AREA_MIN`).
  - `second_rater_isolation` lenkt `scoring_store.SECOND_RATER_DIR` in ein leeres temporäres Verzeichnis und entfernt
    `SCORING_RATER` aus der Umgebung: kein Test sieht `data/evaluation/second_rater/` oder einen R2-Modus der Shell.
  - `closed_book_file` lenkt `catalogue.CLOSED_BOOK_FILE` in eine temporäre Datei: kein Test liest
    `data/evaluation/closed_book_screen.csv`.
  - `overlap_file` lenkt `CATALOGUE_OVERLAP_FILE` (in `catalogue` und `catalogue_store`) in eine temporäre Datei: kein
    Test liest `data/evaluation/catalogue_overlap.csv`.
- Beim Import setzt `conftest.py` `RAGAS_DO_NOT_TRACK=true`.
- Helfer in `conftest.py` für Testdaten: `build_corpus`, Fixtures `corpus_files`/`corpus` und `pilot`,
  `write_catalogue`, `valid_rows`, `write_plan_for`, `fresh_plan_for`, `write_screen_for`, `write_scoring_set`,
  `write_control_set`, `log_scaffold`.
- Einfrieren in Tests: Tests, die einen eingefrorenen Katalog brauchen, setzen per `monkeypatch`
  `freeze.QUESTIONS_FILE` und `freeze.GROUND_TRUTH_FILE` auf ihre temporären Dateien (z. B. `tests/test_freeze.py`);
  den echten Freeze-Datensatz nie löschen, um eine Prüfung zu umgehen.
- Korpus-Integrationstests (`tests/test_corpus_integration.py`) werden übersprungen, solange (1) kein Snapshot in
  `data/raw/e2e_docs_snapshot/` liegt (`docs.json` fehlt), (2) `data/processed/sections.jsonl` fehlt (nicht
  vorverarbeitet), (3) die Vektordatei einer Strategie fehlt (nicht eingebettet) oder (4) ihre Chunk-Datei fehlt
  (nicht gechunkt). Snapshot und Vektoren sind versioniert ([ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md));
  die CI erzeugt die übrigen Dateien vor den Tests, dort wird also keiner übersprungen.
