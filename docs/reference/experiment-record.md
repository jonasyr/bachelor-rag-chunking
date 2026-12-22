# Experiment-Protokoll

*[Doku-Index](../README.md) · Referenz · Verwandt: [Korpus](corpus.md), [Datenformate](data-formats.md), [Vue-Historie](experiment-record-vue.md)*

Gemessene Werte aller Läufe auf dem e2e-Korpus mit Datum; wird mit jedem Lauf fortgeschrieben und
ist die Quelle für das Methodik- und Implementierungskapitel. Ausschnitt und Umfang des Korpus: [Korpus](corpus.md)
([ADR 0038](../adr/0038-korpus-e2e.md)); Parameter: [Konfiguration](configuration.md). Die abgeschlossenen Werte des
Vue.js-Korpus (bis 18.10.2026) stehen in [Experiment-Protokoll: Vue.js](experiment-record-vue.md). Dateigrößen in
MB = 10⁶ Byte.

## Snapshot (e2e)

| Feld | Wert |
|---|---|
| Repository | `tester-army/e2e` (https://github.com/tester-army/e2e), Ordner `docs/` |
| Commit | `ef977f4856da009cac26d78d2e9bb14e5991ee41` (Commit-Datum 17.10.2026; [ADR 0038](../adr/0038-korpus-e2e.md)) |
| Datum des Snapshots | 18.10.2026 ([`corpus_snapshot.txt`](../corpus_snapshot.txt): Commit, Daten, SHA-256 je Datei) |
| Dateien, Tokens, Abschnitte | [Korpus](corpus.md#quelle-und-ausschnitt); je Bereich: [Korpus](corpus.md#bereiche) |
| K1-Fenster | 375 Tokens: 667 C3-Chunks, Mittel 375,38 → 375 ([ADR 0026](../adr/0026-c3-vergleichbarkeit.md)) |

## Modellversionen

| Komponente | Version | Datum der ersten Nutzung |
|---|---|---|
| LLM | `gpt-6-luna` (Modellobjekt erstellt 14.09.2026, 17:15:02 UTC; Wissensstand 18.05.2026), Effort `none`, Temperatur 0, `seed` 20261017, höchstens 1.024 Ausgabe-Tokens ([ADR 0033](../adr/0033-antwortmodell.md)) | 17.10.2026 ([Prüfaufruf](experiment-record-vue.md#antwortmodell-prüfaufruf-17102026), Vue-Korpus) |
| RAGAS-Richter | `gpt-6-sol` (Modellobjekt erstellt 14.09.2026, 17:12:17 UTC), Temperatur 0, Effort `none`, `seed` 20261021 ([ADR 0047](../adr/0047-ragas-als-triangulation.md)) | 21.10.2026 ([RAGAS-Pilot](#ragas-pilot-e2e-21102026)) |
| Embedding-Modell | `text-embedding-3-large`, 3.072 Dimensionen ([ADR 0023](../adr/0023-embedding-modell.md)) | 13.10.2026 |
| OpenAI Python SDK | 2.44.0 | 13.10.2026 |
| ChromaDB | 1.5.9 | 13.10.2026 |
| tiktoken | 0.13.0 | 13.10.2026 |
| `ragas` / `langchain-community` | 0.4.3 / 0.4.1 ([Pins](tooling.md#ragas-pins)) | 21.10.2026 |
| Schwacher Generator (explorativ, [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md)) | `gpt-4o-mini-2024-07-18` (Modellobjekt erstellt 16.07.2024, 23:31:57 UTC), Temperatur 0, `seed` 20261129 | 30.11.2026 ([Stresstest](#explorativer-stresstest)) |
| Zweiter Richter (explorativ, [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md)) | `gpt-4.1-2025-04-14` (Modellobjekt erstellt 10.04.2025, 20:09:06 UTC) | 30.11.2026 ([Robustheitsläufe](#robustheitsläufe-30112026)) |
| Kleines Embedding-Modell (explorativ, [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md)) | `text-embedding-3-small` (Modellobjekt erstellt 22.01.2024, 18:43:17 UTC) | 30.11.2026 ([Robustheitsläufe](#robustheitsläufe-30112026)) |

Die Pakete dieser Tabelle und `scipy` sind in `pyproject.toml` exakt gepinnt (`==`); die übrigen haben dort nur
Untergrenzen (`>=`). Alle installierten Stände hält `uv.lock` fest.

## Chunking (e2e)

Lauf am 18.10.2026 (`src/chunking.py`). Die Vektordateien sind versioniert ([ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)); die Chunk-Dateien entstehen aus dem Snapshot
bitgleich neu, ihre SHA-256 stehen als `inputs_sha256` im versionierten `data/processed/embedding_runs.jsonl`, so
lassen sich neu erzeugte Dateien gegen die eingebetteten prüfen.

| Strategie | Chunks | Tokens min / Mittel / max | Median |
|---|---:|---|---:|
| C1 | 529 | 6 / 473 / 500 | 500 |
| C2 | 642 | 102 / 481 / 500 | 500 |
| C3 | 667 | 50 / 375 / 800 | 283 |
| K1 (Kontrolle, [ADR 0026](../adr/0026-c3-vergleichbarkeit.md)) | 697 | 3 / 359 / 375 | 375 |

## Embedding (e2e)

Lauf am 18.10.2026 (`src/embed.py`, Modell und Pakete: [Modellversionen](#modellversionen); Protokoll
`data/processed/embedding_runs.jsonl`, enthält nur die e2e-Läufe; Vue-Läufe:
[Vue-Historie](experiment-record-vue.md#embedding-vuejs)). K1 hat einen
Eingabe-Token weniger als die Korpussumme: Wie beim Vue-Lauf trennt ein fester Fensterschnitt ein Token-Paar, das beim
erneuten Kodieren verschmilzt; Spannen und Relevanz bleiben unberührt.

| Strategie | Vektoren | Eingabe-Tokens | Kosten (USD) | Dateigröße `.npz`² | Modellstand-Prüfung (Kosinus) |
|---|---:|---:|---:|---:|---:|
| C1 | 529 | 250.380 | 0,0325 | 11,5 MB | –¹ |
| C2 | 642 | 308.580 | 0,0401 | 14,0 MB | 0,99999 |
| C3 | 667 | 250.380 | 0,0325 | 17,7 MB | 0,99996 |
| K1 | 697 | 250.379 | 0,0325 | 13,8 MB | 0,99994 |
| Summe | 2.535 | 1.059.719 | 0,1378 (+ 0,0010 Prüfung = 0,1387) | 56,9 MB | alle ≥ 0,999 |

¹ C1 wurde zuerst eingebettet; es gab keine gespeicherte Vektordatei zum Vergleich (die Vue-Dateien sind archiviert).
Die Prüfungen bei C2, C3 und K1 vergleichen mit den an diesem Tag gespeicherten e2e-Vektoren.
Kosten- und Größensummen aus den ungerundeten Werten in `embedding_runs.jsonl` bzw. den Dateigrößen.
² Größe der Datei mit Vektoren, IDs und Texten. Die Indexgröße in `efficiency.tex` ist dagegen `vector_bytes` aus
`embedding_runs.jsonl`, nur die float32-Vektoren (C1 529 × 3.072 × 4 B = 6,50 MB).

## Stichprobenplan (e2e)

| Feld | Wert |
|---|---|
| Gezogen | 19.10.2026 (Commit `a73674b`), `uv run python src/catalogue.py plan`, Seed `20261014` ([ADR 0039](../adr/0039-stichprobenplan-e2e.md)) |
| Datei | `data/evaluation/catalogue_plan.csv`, 48 Slots und 48 Reserveabschnitte, SHA-256 `0e348c317fe1a202a0a48a54ea7eed64f045be37aa01ce2f3c45580321dff8c9` |
| Slots je Bereich | nach Tokenanteil, mindestens 1: [Korpus](corpus.md#bereiche) |
| Vue-Plan | unverändert archiviert unter `data/evaluation/archive_vue/catalogue_plan.csv` (gezogen 15.10.2026, Commit `4b22a45`; nie benutzt; SHA-256 `5af20883e71b5deb9325bb559ee24a895821f454e767623c404d77218ff52d9c`) |

## Generalprobe Hauptlauf (16.11.2026)

Alle zehn Schritte aus [Experiment durchführen](../how-to/run-the-experiment.md#hauptlauf-auf-einen-blick) in einer
Wegwerfkopie des Repos mit dem eingefrorenen Katalog (48 Fragen), gegen einen nachgebauten OpenAI-Server
(`OPENAI_BASE_URL` auf `127.0.0.1`, Schlüssel ungültig, also kein Aufruf bei OpenAI und keine Kosten). Der Server gab für
gespeicherte Texte die gespeicherten Vektoren zurück (die Modellstand-Prüfung bestand), sonst feste Pseudovektoren,
Antworttexte und für RAGAS aus dem angefragten Schema gebaute JSON-Antworten. Bewertung und Kernpunkte setzte ein Skript
über dieselben Funktionen wie die App. Die Werte sind deshalb bedeutungslos; geprüft wurden Ablauf, Aufzeichnung und
Verhalten bei Störungen.

| Durchgang | Befund |
|---|---|
| 1 (Code vor [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)) | alle zehn Schritte liefen durch (192 Antworten, RAGAS mit 1.586 Aufrufen, `analyse.py` mit 14 Tabellen und 8 Abbildungen). Gefunden: die Vorbefüllung der Kernpunkte übernahm Zeilenumbrüche aus Referenzantworten mit Codeblock (Q001, Q005), Speichern in der App lehnte sie ab; ein fehlgeschlagener RAGAS-Auftrag verwarf den ganzen Lauf |
| 2 (Code mit ADR 0050) | Prüfung auf sauberen Code-Stand verweigerte das zweite `retrieve.py` der Anleitung, weil die Ergebnisse des ersten noch nicht committet waren; behoben (`data/` und `output/` zählen nicht) |
| 3, Generierung | Server nach 61 Antworten beendet: 8 sichtbare Wiederholungen in 37 s, dann Abbruch mit `abort` im Journal, keine Antwortdatei. Neustart, nach 50 weiteren Antworten Prozess per SIGKILL beendet: Journal mit 111 Antworten unversehrt. Dritter Start: nur die 81 fehlenden Antworten angefragt; Laufeintrag mit `sessions` 3, `aborts` 1, `git_dirty` false |
| 3, Fenster zwischen Schreiben und Eintrag | Antwortdateien gelöscht und Schritt erneut gestartet: 0 Antwort-Aufrufe (nur die zwei Modellabfragen), Dateien byteweise gleich |
| 3, RAGAS | Server nach 408 Aufrufen beendet: 4 Blöcke (32 Antworten) im Journal, Abbruch mit den 54 Aufrufen des laufenden Blocks. Neustart bewertete nur die übrigen 112 Antworten; Tokens und Kosten zählen alle 1.638 Aufrufe. Journal 12 MB |
| 3, Commits mit den pre-commit-Hooks | gefunden: `trailing-whitespace` und `end-of-file-fixer` liefen über `data/` und hätten gehashte Ergebnisdateien verändern können; die Größengrenze von 5 MB hätte das RAGAS-Journal abgewiesen. Behoben; danach alle Commits ohne Änderung durch einen Hook |

Unabhängig davon prüften zwei Durchsichten den Code auf Lücken in der Aufzeichnung und auf Verhalten bei Abbrüchen; ihre
Befunde sind in [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md) umgesetzt. Was ohne echte API nicht
prüfbar war, zeigte ein Prüfaufruf am selben Abend (Skript außerhalb des Repos, etwa 0,04 USD, nichts geschrieben):

- Modellobjekte unverändert seit dem Pinnen: `gpt-6-luna` erstellt 14.09.2026, 17:15:02 UTC, `gpt-6-sol` 17:12:17 UTC.
- Eine Closed-Book-Antwort von `gpt-6-luna` mit den gepinnten Einstellungen: `finish_reason` `stop`,
  `reasoning_tokens` 0 (Effort `none` ohne verdecktes Reasoning, [ADR 0033](../adr/0033-antwortmodell.md)),
  `system_fingerprint` nicht gemeldet, `service_tier` `default`; die vollständige Antwort kommt im Journal an.
- RAGAS auf einer Pilot-Antwort (E01/C1) über den neuen Recorder: 11 Aufrufe, alle mit Status 200 und ihrem Auftrag
  erfasst; `gpt-6-sol` nimmt Temperatur 0, Effort `none`, `seed` und `json_object` an, `reasoning_tokens` 0, kein
  Fingerabdruck. Werte 1,000 / 0,780 / 0,806 / 1,000 gegenüber 1,000 / 0,776 / 0,833 / 1,000 im
  [RAGAS-Pilot](#ragas-pilot-e2e-21102026): die bekannte Streuung des Richters.

## Fragenkatalog eingefroren (16.11.2026)

| Feld | Wert |
|---|---|
| Eingefroren | 16.11.2026, `uv run python src/catalogue.py freeze` nach strenger Prüfung ([ADR 0017](../adr/0017-fragenkatalog.md)); Commit `3cccc71` (PR #64) |
| Freeze-Datensatz | `data/evaluation/catalogue_freeze.json`, Regelversion der Bewertung `2026-10-20` |
| Fragen | 48: factual 12, procedural 12, conceptual 12, comparative 6, limitation 6; Klassen single, multi-section, detail, paraphrase je 12 |
| Closed-Book | 35 retrieval-abhängig, 13 bekannt (mindestens 32, [ADR 0040](../adr/0040-closed-book-pruefung.md)) |
| KI-Durchsicht | 9 Runden, 103 Vorschläge: 80 angenommen, 23 abgelehnt ([ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md)) |
| Slots | 48 benutzt, 2 übersprungen (`content-elsewhere`, S15 und S37) |
| SHA-256 `questions.csv` | `7e1cb42c185fae77804b3a9244aad4480cadb4dce1b93b20573e1c9e9332bf1c` |
| SHA-256 `ground_truth.csv` | `18f0b75799b802abb2e2255a7369547c99b52d9e87eeaa5ced1dbcfc35ed1552` |

## Hauptlauf (16.11.2026)

Schritte 0–4 aus [Experiment durchführen](../how-to/run-the-experiment.md#hauptlauf-auf-einen-blick) am Abend des
16.11.2026 auf Branch `run/hauptlauf`, direkt nach dem Einfrieren; Ergebnisse je Schritt committet (`2b4e26d` bis
`f23e5f1`, 23:42–23:49 Uhr). Werte aus den Laufeinträgen (`generation_runs.jsonl`, `embedding_runs.jsonl`).
Die Lauf-Commits aller API-Läufe sind über die Tags `run-*` erreichbar
([Zitierbare Lauf-Commits](../how-to/reproduce-the-results.md#zitierbare-lauf-commits)).

| Feld | Wert |
|---|---|
| Ziehung der Zweitbewertung | Seed 20261022, 12 Fragen (Commit `2b4e26d`) |
| Retrieval C1–C3 und K1 | `text-embedding-3-large` (3.072 Dimensionen), Chroma 1.5.9, 48 Fragevektoren; Modellstand-Prüfung bestanden (minimaler Kosinus 0,99994); Code-Commit `2b4e26d`, sauber; K1 ohne API-Aufruf; Ergebnisse Commit `a188374` |
| Generierung C1–C3 und K0 | `gpt-6-luna`, Effort `none`, Temperatur 0, Seed 20261017, max. 1.024 Tokens; 144 + 48 Antworten; Code-Commit `a188374`, sauber; 1 Sitzung, 0 Abbrüche, 0 HTTP-Fehler; Modellobjekt erstellt 14.09.2026, 17:15:02 UTC (unverändert); `system_fingerprint` nicht gemeldet; Ergebnisse Commit `8191f08` |
| Umgebung | Python 3.13.7, OpenAI SDK 2.44.0 |
| Kosten | Generierung 0,042 USD (348.554 Prompt-, 14.935 Antwort-Tokens), Retrieval 0,0006 USD (Anfragen und Modellstand-Prüfung) |
| Retrieval-Metriken, Bewertungsbogen | Commits `95224fd`, `f23e5f1` |

Am 17.11.2026 stand fest, dass es keine zweite bewertende Person gibt
([ADR 0046](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)); die Bewertung ist seit dem
26.11.2026 hybrid (nächster Abschnitt).

## Hybride Bewertung des Hauptlaufs (ab 26.11.2026)

Verfahren: [ADR 0051](../adr/0051-hybride-bewertung.md), Ablauf:
[Experiment durchführen](../how-to/run-the-experiment.md#hybride-bewertung-ohne-zweite-person). Branch `run/hauptlauf`.

| Feld | Wert |
|---|---|
| Kernpunkte eingefroren | 26.11.2026, 48 Fragen, 119 Kernpunkte; SHA-256 `key_points.csv` `e558ca0942864d95cf0c573ee961fb47df2cc3c96f68dbe59701640462307096` (Commit `046ad1f`) |
| Stichprobe (Schritt 1) | `second_rater_sample.csv`: Q001, Q004, Q006, Q008, Q009, Q010, Q011, Q015, Q017, Q036, Q038, Q042 |
| Zusatzfragen | 26.11.2026, `hybrid.py --mode draw`, Seed 20261126, Laufeintrag `hybrid_draw` (Commit `cffc5a6`): Q005, Q012, Q014, Q020, Q024, Q027, Q029, Q030, Q033, Q035, Q040, Q045 |
| Anteile beider Ziehungen | je 6 procedural, factual, conceptual, je 3 comparative und limitation; je 6 Fragen jeder Konstruktionsklasse |
| Jonas | 24 Fragen × C1–C3 = 72 Antworten |
| Sprachmodell | alle 144 Antworten C1–C3 (`llm_rater.py`) und 48 Antworten K0 (`llm_rater.py --control`) |
| Wiederholung | entfällt (ADR 0051) |
| Eigene Bewertung | 72 von 72 Antworten, keine Werte außerhalb der 24 Fragen; committet 29.11.2026 (Commit `62b0bf2`) |
| Sprachmodell C1–C3 | 27.11.2026, `gpt-6-sol`, Effort `none`, Temperatur 0, Seed 20261117, Regelversion `2026-10-20`; 144 Antworten; Code-Commit `97a62cd`, sauber; 1 Sitzung, 0 Abbrüche, 0 HTTP-Fehler; Modellobjekt erstellt 14.09.2026, 17:12:17 UTC; 441.454 Prompt-, 13.270 Antwort-Tokens, 1,016 USD (Commit `96ebf3f`) |
| Sprachmodell K0 | 29.11.2026, gleiche Einstellungen; 48 Antworten; Code-Commit `6d61be0`, sauber; 1 Sitzung, 0 Abbrüche, 0 HTTP-Fehler; 32.724 Prompt-, 4.518 Antwort-Tokens, 0,111 USD (Commit `2a349ba`) |
| Zusammenführen | 29.11.2026, `hybrid.py --mode summarise`: 72 Antworten `human`, 72 `llm` (Commit `6d61be0`); K0 mit `--mode summarise-control` (Commit `2a349ba`) |
| RAGAS | 29.11.2026, Richter `gpt-6-sol`, Embeddings `text-embedding-3-large`, RAGAS 0.4.3; 144 Zeilen, keine NaN; 2 Sitzungen, 1 Abbruch (unten), 0 HTTP-Fehler, 1.584 API-Aufrufe; 2.459.055 Prompt-, 149.335 Antwort-Tokens, 6,412 USD; Code-Commit des Abschlusses `5ea5d6f` (Commit `b4d6851`) |
| Auswertung | 29.11.2026, `analyse.py` (Commit `d11965f`); Tabellen `agreement` und `agreement_intra` entfallen (ADR 0051) |

Abweichungen vom Ablauf:

- **Reihenfolge Sprachmodell:** `llm_rater.py` lief am 27.11.2026 nach 36 der 72 eigenen Antworten (den 12
  Stichprobenfragen), nicht erst nach allen 72, wie es [Experiment durchführen](../how-to/run-the-experiment.md#hybride-bewertung-ohne-zweite-person)
  vorsieht. Die Blindheit bleibt gewahrt: Jonas sah bis zum Abschluss seiner 72 Antworten keine Werte des Sprachmodells
  (Fortschritt nur als Anzahl), und das Sprachmodell sieht keine Werte von Jonas.
- **RAGAS-Abbruch:** Der erste Lauf bewertete alle 144 Antworten und brach danach an der Bereichsprüfung ab, weil
  Response Relevancy für Q034/C1 `1.0000000000000002` lieferte (Rundung der Gleitkommarechnung). Korrigiert mit
  PR #74 ([ADR 0047, Nachtrag 29.11.2026](../adr/0047-ragas-als-triangulation.md#nachtrag-29112026-rundung-an-den-grenzen));
  der Neustart nahm alle Bewertungen aus dem Journal, ohne den Richter erneut zu rufen.

## Explorativer Stresstest

Explorativ, nicht vorregistriert ([ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md)); Ablauf:
[Experiment durchführen](../how-to/run-the-experiment.md#explorativer-stresstest). Gelaufen in der Nacht zum
30.11.2026 auf `run/hauptlauf`; die Werte stammen aus `data/explore/preflight.json` und den `runs.jsonl` der Sets.

| Feld | Wert |
|---|---|
| Freigabe durch Jonas | 30.11.2026, nach der Vorabprüfung |
| Vorabprüfung | 30.11.2026 00:23 MEZ, Commit `99ff22c`; `luna_changed` false, `judge_changed` false, `rerate_main_k5` false; schwaches Modell `gpt-4o-mini-2024-07-18` (Erstellzeit 16.07.2024 23:31:57 UTC); Schätzung 21,99 USD roh, 27,49 USD mit Aufschlag |
| Bedingungen | `luna-k1`, `luna-k3`, `mini-k1`, `mini-k3`, `mini-k5`; keine weggelassen |
| Sets angelegt | 30.11.2026, Commit `8987531` |
| Budget | `config.STRESS_BUDGET_USD` = 30 USD, Aufschlag `config.STRESS_COST_MARGIN` = 1,25 |

Je Bedingung 144 Antworten (48 Fragen × C1–C3), Bewertung durch `gpt-6-sol` (Erstellzeit 14.09.2026 17:12:17 UTC),
alle Schritte am 30.11.2026. `gpt-6-luna` (Erstellzeit 14.09.2026 17:15:02 UTC) meldet keinen Fingerprint;
`gpt-4o-mini` meldet 28 verschiedene je Lauf (erlaubt für das schwache Modell, ADR 0052). Kein Abbruch, kein
HTTP-Fehler; `luna-k1` lief in zwei Sitzungen (Neustart aus dem Journal, siehe unten). Tokens: Eingabe / Ausgabe.

| Bedingung | Generierung (Tokens, USD, Commit) | Bewertung C1–C3 und K0 (Tokens, USD, Commit) | RAGAS (Metriken, NaN, USD, Commit) |
|---|---|---|---|
| `luna-k1` | 78.802 / 9.431; 0,013; `0a11888` | 172.076 / 13.385; 0,478; `db2940b` | alle vier, 0 NaN; 2,930; `ccc4aa6` |
| `luna-k3` | 212.272 / 12.072; 0,027; `ca0117c` | 308.219 / 13.415; 0,751; `ca0117c` | alle vier, 0 NaN; 4,741; `ca0117c` |
| `mini-k1` | 78.946 / 13.373; 0,020; `21dcf02` | 176.450 / 14.166; 0,495; `21dcf02` | Faithfulness, Response Relevancy; 0 NaN; 1,567; `21dcf02` |
| `mini-k3` | 212.416 / 15.945; 0,041; `e21b299` | 312.524 / 13.992; 0,765; `e21b299` | Faithfulness, Response Relevancy; 0 NaN; 1,975; `e21b299` |
| `mini-k5` (mit K0) | 348.746 / 23.166 (davon K0 3.464 / 6.847); 0,066; `fcd3679` | C1–C3 445.782 / 13.930, 1,031; K0 37.203 / 4.485, 0,119; `fcd3679` | Faithfulness, Response Relevancy; 0 NaN; 2,265; `fcd3679` |
| `luna-k5` / `main-k5` | entfällt (kein Modellwechsel) | entfällt | entfällt |

Bei `mini-*` sind die Spalten Context Precision und Context Recall leer, wie vorgesehen: der Kontext ist dort derselbe
wie bei `luna-*` (ADR 0052).

| Feld | Wert |
|---|---|
| Ausgaben gesamt | 17,28 USD (Generierung 0,17, Bewertung 3,64, RAGAS 13,48), unter dem Budget von 30 USD und unter der Schätzung |
| Auswertung | 30.11.2026, Commit `e04d177` (`explore.py --mode analyse`); `stress.notes` leer |
| Gesamtwert C1–C3, Friedman je Bedingung | p 0,871 (`luna-k1`), 0,815 (`luna-k3`), 0,736 (`mini-k1`), 0,187 (`mini-k3`), 0,215 (`mini-k5`); Holm über sechs Zellen mit `luna-k5` (p 0,220) überall 1,0. RAGAS: kleinstes p 0,030 (Response Relevancy, `mini-k1`, Holm 0,179) |

Abweichungen vom Ablauf:

- Der Lauf lief zuerst als Hintergrundprozess der Sitzung und brach mit ihr ab; neu gestartet als eigener
  systemd-Dienst, `luna-k1` setzte aus dem Journal fort (zweite Sitzung, keine doppelten Aufrufe).
- Ab RAGAS `luna-k1` scheiterten die Commits nach jedem Schritt am Pre-Commit-Hook `check-added-large-files`
  (RAGAS-Journale 5,5 und 9 MB). Die Schritte liefen weiter, die Dateien blieben unverändert im Arbeitsbaum; committet
  nach PR #78 (Ausnahme für die Journale) je Bedingung am 30.11.2026 (`ccc4aa6` bis `e04d177`). Die Hashes in den
  `runs.jsonl` decken die Dateien.

## Fragegruppen (H3), 30.11.2026

Explorativ, ohne API ([ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse));
`explore.py --mode classes` auf `run/hauptlauf` nach dem Merge von PR #83, Ausgaben Commit `3c77d8e`. Eingaben: die sechs
Zellen des Stresstests (nur Werte des Sprachmodells) und der gemischte Satz des Hauptlaufs; keine Hinweise in
`classes.notes`.

| Feld | Wert |
|---|---|
| Globaler Test, Fragetyp | C3 − C1 p = 0,188, C3 − C2 p = 0,200 (Permutation, unkorrigiert); Holm über vier Tests 0,753 |
| Globaler Test, Konstruktionsklasse | C3 − C1 p = 0,750, C3 − C2 p = 0,294; Holm 0,753 |
| Router (Typ) gegen beste Einzelstrategie, Hauptzelle `luna-k5` | +0,04 Punkte, 90-%-Intervall [−0,01; +0,10] |
| Richtereffekt (Sprachmodell minus Autor, 24 Fragen) | C3 − C1 +0,075 [0,025; 0,133]; C3 − C2 +0,050 [0,000; 0,100] |
| Formatprüfung | Prüfkopie der Arbeit mit allen sechs Gleitobjekten: `gleitobjekt`, `gleitumfeld`, `beschriftung`, `quelle`, `links` bestanden |

## Robustheit der explorativen Auswertung, 30.11.2026

Explorativ, ohne API ([ADR 0052, Nachtrag „Robustheit“](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-robustheit-der-explorativen-auswertung));
nach dem Merge von PR #84 auf `run/hauptlauf` neu gerechnet: `--mode reanalyse`, `analyse`, `classes`, `robustness`,
Ausgaben Commit `9ee7dd9`. Geändert haben sich nur `explore_budget` (Tabelle und Abbildung), `explore_equivalence`,
`explore_retrieval_k`, `explore_stress_answers`, `explore_stress_ragas`; neu sind die vier Tabellen der Robustheit.

| Feld | Wert |
|---|---|
| Recall bei 500 Tokens (C1/C2/C3), Regel „gekürzt“ | 0,396 / 0,495 / 0,559 (Regel „ganz“: 0,375 / 0,474 / 0,258); Friedman „gekürzt“ p 0,0175, Holm 0,070 |
| Recall@1, Friedman | p 0,047, Holm über 32 Tests 1,0 |
| Kleinste Grenze der Gleichwertigkeit | gemischter Satz ±0,075 / ±0,133 / ±0,108; nur Sprachmodell ±0,091 / ±0,175 / ±0,133 (C1–C2 / C1–C3 / C2–C3) |
| H2 innerhalb der Fragen (Anteil „folgt“ bei ΔRecall ≠ 0) | gemischter Satz k = 5: 0,70; `gpt-6-luna` k = 1: 0,90 |
| Richter je Prüffrage (Positivübereinstimmung, 72 Antworten) | Ablehnung 0,92; nicht voll belegt 0,89; Halluzination 0,67; Kernpunkte 0,85; seltene Fehlerurteile nicht belegbar (0 gemeinsame) |
| Kernpunkt-Anteil (gemischter Satz, C1/C2/C3) | 0,70 / 0,72 / 0,70; kein Vorzeichentest signifikant |

## Robustheitsläufe, 30.11.2026

Explorativ und bezahlt ([ADR 0053](../adr/0053-explorative-robustheitslaeufe.md)); nach dem Merge von PR #85 auf
`run/hauptlauf`. Vorabprüfung Commit `01678da` (alle Modelle unverändert, Schätzung 4,04 USD, mit Aufschlag 5,05 USD,
Budget 9,00 USD), Freigabe durch Jonas am 30.11.2026; Läufe 16:20–16:56 nacheinander als `systemd`-Dienst, ein Commit je
Schritt (`25893c5` … `adfb60d`), Auswertung `--mode runs-analyse` Commit `2a705d8`. Kein Abbruch, keine erneute Frage
nach unbrauchbarer Antwort.

| Feld | Wert |
|---|---|
| Kosten (Ausgaben-Protokoll) | `embed-small` 0,021; `repeat-rate` 1,016; `repeat-gen` 1,057; `c3tok-luna` 0,368; `c3tok-mini` 0,379; `judge2-main` 1,068; Summe 3,909 USD |
| Rauschen, nur Neubewertung (A2 gegen Hauptlauf, 144 Antworten) | gleicher Gesamtwert 0,85; mittlere absolute Differenz 0,04; Gwets AC2 0,99 [0,98; 0,99]; Rauschband der Paardifferenzen 0,058 |
| Rauschen, neu generiert (A1 gegen Hauptlauf) | gleicher Gesamtwert 0,78; mittlere absolute Differenz 0,08; AC2 0,97 [0,95; 0,98]; Rauschband 0,129; C1 − C3 verschiebt sich um +0,054 [−0,008; 0,129] |
| A1 gegen A2 | gleicher Gesamtwert 0,79; AC2 0,97; Rauschband 0,113 |
| C3 tokengleich (je Frage im Mittel 6,44 Chunks, 2.391 Tokens; C1 2.362, C3 bei k = 5 1.987) | `gpt-6-luna`: C1/C2/C3/C3tok 1,700 / 1,742 / 1,779 / 1,688; C3tok − C3 −0,092 [−0,142; −0,046]. `gpt-4o-mini`: 1,333 / 1,396 / 1,492 / 1,492; C3tok − C1 +0,158 [0,046; 0,275], C3tok − C3 0,000 |
| Zweiter Richter `gpt-4.1-2025-04-14`, Mittel C1/C2/C3 | 1,754 / 1,771 / 1,738 (Richter 1: 1,700 / 1,742 / 1,779); C3 − C1 −0,017 [−0,100; 0,063] (Richter 1 +0,079, Mensch +0,050) |
| Zweiter Richter, Übereinstimmung | Korrektheit AC 0,93 mit Richter 1 und mit Jonas; Kernpunkte AC 0,80 mit Richter 1, 0,87 mit Jonas; Halluzination PÜ 0,21 mit Richter 1, 0,00 mit Jonas |
| RAG minus K0 je Richter | Richter 1: C1/C2/C3 +0,62 / +0,66 / +0,69; Richter 2: +0,64 / +0,65 / +0,59 (alle Intervalle über 0,41) |
| Embedding `text-embedding-3-small`, Recall@1/@5/@10 (C1/C2/C3) | 0,393/0,383/0,407; 0,711/0,664/0,717; 0,806/0,700/0,772 (groß: 0,376/0,474/0,313; 0,713/0,690/0,691; 0,784/0,787/0,787); kleinstes Holm-p über Retrieval@k 0,43, über die vier Budgets 0,068 (4.000 Tokens) |

## Abbildungen und Effizienz, 30.11.2026

Explorativ, ohne API. **Abbildungen** ([ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md), PR #87, Merge
`6e58784`): Unterschiede als Punkt mit Intervall auf gemeinsamer Skala; `retrieval.pdf` ersetzt `recall.pdf` und
`mrr.pdf`; neu gezeichnet `explore_equivalence`, `explore_stress_effect` (Paardifferenzen statt Kendalls W) und
`explore_stress_heatmap`. Die Tabellen in `main` sind byte-gleich mit dem Stand der Robustheitsauswertung (`9ee7dd9`,
[oben](#robustheit-der-explorativen-auswertung-30112026)). Auf
`run/hauptlauf` kamen danach die Abbildungen der Robustheitsläufe (`explore_noise`, `explore_judge2`, `explore_c3tok`,
`explore_embedding`) und die neu gezeichneten Klassenabbildungen hinzu (Commit `dc073ef`); mit allen Ergebnisdaten
seit dem Hauptlauf in `main` gemergt als PR #86 (`7de7ea7`).

**Effizienz** ([ADR 0054, Nachtrag](../adr/0054-abbildungen-mit-unsicherheit.md#nachtrag-30112026-effizienz), PR #88,
Merge `60875c6`; Ausgaben `explore_efficiency` als Tabelle und Abbildung, Werte in `explore.json`
`reanalysis.efficiency`). Kontext-Tokens der Top 5 je Frage (Hauptregel), Differenz a − b gepaart mit
95-%-Bootstrap-Intervall; Qualität: Differenz des Gesamtwerts im gemischten Satz mit dem 90-%-Intervall des
Gleichwertigkeitstests.

| Paar | Tokens je Frage | relativ | a kürzer | Gesamtwert (90-%-Intervall) |
|---|---|---|---:|---|
| C3 − C1 | −375 [−543; −206] | −16 % [−23; −9 %] | 75 % | +0,042 [−0,046; 0,133] |
| C3 − C2 | −420 [−585; −251] | −17 % [−24; −10 %] | 77 % | +0,013 [−0,083; 0,108] |
| C1 − C2 | −45 [−97; 5] | −2 % [−4; 0 %] | 29 % | −0,029 [−0,075; 0,008] |

Mittel je Frage: C1 2.362, C2 2.406, C3 1.987 Tokens. Alle drei Qualitätsintervalle liegen innerhalb ±0,2
(nachträglich gewählte Grenze, explorativ).

## Ähnlichkeitskurve und feste Schwelle, 09.12.2026

Explorativ, ohne API, Teil von `--mode reanalyse`
([ADR 0052, Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle);
Verfahren: [Evaluation](evaluation.md#explorative-auswertung)). **Ähnlichkeitskurve** (PR #96, Merge `0681f67`;
Abbildung `explore_similarity`, Werte in `explore.json` `reanalysis.similarity`): Die Regel wählt Q003 (C1 vorn:
erster relevanter Chunk unter C1 auf Rang 1, unter C3 auf Rang 12) und Q007 (C3 vorn: Rang 1 gegen 12 unter C1).
**Feste Schwelle** (PR #97, Merge `1fa28ee`; Tabelle `explore_threshold`, Werte in `reanalysis.threshold`), über
jeden Chunk der vollen Rangfolge, 48 Fragen:

| Strategie | AUC je Frage (Mittel) | AUC gepoolt | bester relevanter Chunk | Rang 5 | Schwelle | Fragen ohne Chunk | mehr als 10 |
|---|---:|---:|---|---|---:|---:|---:|
| C1 | 0,907 | 0,811 | 0,340–0,661 | 0,345–0,583 | 0,460 | 10 | 11 |
| C2 | 0,903 | 0,806 | 0,320–0,709 | 0,360–0,583 | 0,468 | 11 | 11 |
| C3 | 0,937 | 0,847 | 0,306–0,681 | 0,350–0,584 | 0,458 | 4 | 12 |

Innerhalb einer Frage trennt die Ähnlichkeit relevante von irrelevanten Chunks gut, über die Fragen hinweg deutlich
schlechter; eine feste Schwelle ließe einige Fragen leer und gäbe anderen mehr als doppelt so viele Chunks wie
`TOP_K`.

## Pilot e2e (19./20.10.2026)

Vortest der ganzen Pipeline auf dem e2e-Korpus vor dem [Fragenkatalog](question-catalogue.md); zählt nicht zur
Auswertung. Set `data/pilot/e2e/`, 16 Fragen `E01`–`E16`, je 4 der Klassen single, multi-section, detail,
paraphrase, alle fünf Fragetypen, 11 Bereiche, 18 Seiten. Fragen, Referenzantworten und Annotation schrieb ein Agent,
nur zu innersten H2/H3-Abschnitten, die weder Slot noch Reserve im [Stichprobenplan](#stichprobenplan-e2e) sind
(377 von 473 Kandidaten); keine annotierte Stelle liegt im Plan, so bleibt die blinde Annotation des Katalogs
gewahrt. Jede Zeile besteht die Klassenregeln (`catalogue.class_findings`).

**Retrieval** (`scripts/difficulty_probe.py data/pilot/e2e`, 19.10.2026; Fragevektoren 460 Tokens, 0,00006 USD,
Modellstand-Prüfung Kosinus 0,99994):

| Strategie | Hit@5 | MRR | P@5 | R@5 |
|---|---:|---:|---:|---:|
| C1 | 0,94 | 0,69 | 0,26 | 0,91 |
| C2 | 0,88 | 0,65 | 0,28 | 0,80 |
| C3 | 0,88 | 0,61 | 0,21 | 0,83 |
| K1 | 0,81 | 0,59 | 0,28 | 0,77 |

Kein Deckeneffekt; die Strategien trennen sich je Klasse unterschiedlich (single: C3 Hit@5 0,50 gegen 1,00 bei C1 und
C2; paraphrase: C3 1,00 gegen 0,75). Ohne Treffer in den Top 5: E03 bei C3, E04 bei C3 und K1, E10 bei C2 und K1,
E13 bei C1, C2 und K1.

**Generierung** (`generate.py --set data/pilot/e2e`, 19.10.2026): 48 Antworten C1–C3 und 16 K0-Antworten in einem Lauf,
105.207 Prompt- und 4.622 Antwort-Tokens, 0,0128 USD (C1 0,0045, C2 0,0045, C3 0,0032, K0 0,0006). `model_reported`
`gpt-6-luna`, Modellobjekt erstellt 14.09.2026 17:15:02 UTC (vor und nach dem Lauf gleich), kein `system_fingerprint`.

**Bewertung**: Kernpunkte E01–E03 von Jonas geprüft und eingefroren, E04–E16 von einem Agenten aus den Referenzantworten
(ohne Blick auf die Antworten); ein Agent bewertete alle Antworten regelbasiert und blind als Entwicklungshilfe
(`scores.csv`, `scores_control.csv`, nur lokal; nachrechenbar aus `scoring_sheet*.csv` und `scoring_key.csv`). Mittel über die vier gemeinsamen Kriterien
(`config.CONTROL_CRITERIA`, `evaluate_answers.py --mode summarise --control`; Regeln:
[Evaluation](evaluation.md#regelbasierte-bewertung), Regelversion `2026-10-18`):

| | Gesamt | Korrektheit | Vollständigkeit | Halluzinationsfreiheit | Verständlichkeit |
|---|---:|---:|---:|---:|---:|
| K0 | 0,92 | 0,94 | 0,38 | 0,38 | 2,00 |
| C1 | 1,84 | 1,88 | 1,69 | 1,88 | 1,94 |
| C2 | 1,80 | 1,81 | 1,62 | 1,88 | 1,88 |
| C3 | 1,72 | 1,75 | 1,50 | 1,75 | 1,88 |

Mit allen fünf Kriterien (C1–C3): C1 1,86, C2 1,82, C3 1,76; 34 der 48 Antworten erreichen überall 2. Die Abzüge sitzen
in wenigen Fragen: E06 (alle drei Strategien beantworten den Bitrise-Teil mit dem Abschnitt eines anderen
CI-Dienstes), E04 und E13 (Teilantworten bei allen drei), E05 (C1, C3), E03 (C3), E10 (C2), E16 (C3, unvollständig).

**Closed-Book-Probelauf**: Die K0-Antworten nutzen den Prompt der Closed-Book-Prüfung ([ADR 0040](../adr/0040-closed-book-pruefung.md)).
Sie treffen den Kernpunkt bei 5 von 16 Fragen (E06, E11, E13, E15, E16); E06 trifft nur Punkt 1 und ist im Übrigen
falsch, E13 und E16 nur bei großzügiger Lesart: streng 2–4 von 16. K0 lehnt nie ab, sondern antwortet sicher und oft
falsch (Korrektheit 0 bei 8 von 16).

**Befund** (Pilot, n = 16, keine ADR): K0 liegt weit unter C1–C3, das Retrieval trägt also den größten Teil der
Antwortqualität (Zweck von [ADR 0038](../adr/0038-korpus-e2e.md)); die Antwortbewertung liegt nahe der Obergrenze
(Mittel 1,7–1,9), Unterschiede zeigen sich vor allem im Retrieval und bei single- und multi-section-Fragen, die harten Klassen
([ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md)) bleiben also nötig; H2 ist auswertbar. Ohne Kontext
trifft das Modell auch Fragen außerhalb des Plans zu rund einem Viertel; die Grenze von höchstens 16 bekannten
Katalogfragen ist erreichbar, aber knapp, daher die Prüfung nach jedem Block. Die Regelfragen des Pilots (`direct` bei falscher
Kernaussage, Teilantworten mit Hinweis wie bei E04 und E13) klärt
[ADR 0043](../adr/0043-praezisierung-direct-und-teilantworten.md) (Regelversion `2026-10-20`); der Pilot ist unter
`2026-10-18` bewertet.

Jonas' Übungsbewertung der ersten 3 Fragen (Set `data/pilot/e2e_jonas/`) ist am 27.11.2026 gestrichen; der Hauptlauf
misst die Übereinstimmung Mensch–Sprachmodell auf 72 Antworten ([ADR 0051](../adr/0051-hybride-bewertung.md)).

## Probelauf Hauptlauf (21.10.2026)

Befehlsfolge aus [Experiment durchführen](../how-to/run-the-experiment.md#hauptlauf-auf-einen-blick) in einer
Wegwerfkopie des Repos, ohne API-Schlüssel (jeder API-Aufruf wäre gescheitert), die 16 Pilotfragen als Hauptkatalog,
der Freeze-Datensatz direkt geschrieben (die strenge Prüfung von `catalogue.py freeze` decken die Tests ab).

- `retrieve.py` und `retrieve.py --control` liefen aus den gespeicherten Fragevektoren ohne API-Aufruf; beide
  Ergebnisdateien sind byteweise gleich mit denen des Pilots (`scripts/difficulty_probe.py`).
- `generate.py` verweigert das Überschreiben vorhandener Antworten (ADR 0033); für die weiteren Schritte standen die
  Pilotantworten mit ihrem `generate`-Eintrag.
- `evaluate_retrieval.py` (beide), `evaluate_answers.py --mode scaffold` (48 verblindete Antworten) liefen durch;
  `--mode scaffold --control` bricht vor `scores.csv` ab, `analyse.py` vor dem `summarise`-Eintrag (beides gewollt).
  Die Bewertung selbst ist Handarbeit und war nicht Teil des Probelaufs; `analyse.py` ist auf dem Pilot-Set erprobt.
- Gefunden und behoben: Fehlte ein Laufeintrag, nannten die Meldungen `src/summarise.py` statt
  `evaluate_answers.py --mode summarise` (`run_log.step_command`).

## RAGAS-Pilot e2e (21.10.2026)

Zwei Läufe von `ragas_eval.py --set data/pilot/e2e` (und `--repeat`) über die 48 Antworten C1–C3 des Pilots e2e
(16 Fragen); Verfahren: [Evaluation](evaluation.md#triangulation), Dateien: [Datenformate](data-formats.md#ragas).
Richter und Pakete: [Modellversionen](#modellversionen); Strictness 1, kein Fingerabdruck gemeldet. Der Pilot zählt
nicht zur Auswertung; die Werte sind Erprobung.

| Lauf | Zeilen | NaN | Richter-Tokens (Eingabe / Ausgabe) | Embedding-Tokens | Kosten (USD) |
|---|---:|---:|---:|---:|---:|
| `ragas` | 48 | 0 | 779.606 / 46.299 | 2.471 | 2,02 |
| `ragas_repeat` | 48 | 0 | 779.722 / 46.777 | 2.486 | 2,03 |
| zusammen | 96 | 0 | 1.559.328 / 93.076 | 4.957 | 4,05 |

Kein Wert fehlt; die Embeddings kosten je Lauf unter 0,001 USD, der Rest ist der Richter.

**Mittel je Strategie** (Lauf `ragas`, 16 Fragen je Strategie):

| Strategie | Faithfulness | Response Relevancy | Context Precision | Context Recall |
|---|---:|---:|---:|---:|
| C1 | 0,98 | 0,73 | 0,76 | 0,97 |
| C2 | 0,94 | 0,72 | 0,78 | 0,85 |
| C3 | 0,96 | 0,71 | 0,75 | 0,83 |

**Übereinstimmung** mit dem Gegenstück (Spearmans ρ je Antwort; `ragas_agreement`):

| Paar | gesamt (n = 48) | C1 | C2 | C3 |
|---|---:|---:|---:|---:|
| Faithfulness ~ Quellenbezug | 0,43 | −0,07 | 0,62 | 0,62 |
| Faithfulness ~ Halluzinationsfreiheit | 0,35 | −0,07 | 0,62 | 0,36 |
| Response Relevancy ~ Frage beantwortet | nicht bestimmbar | nicht bestimmbar | nicht bestimmbar | nicht bestimmbar |
| Context Precision ~ P@5 | 0,11 | −0,21 | 0,10 | 0,41 |
| Context Recall ~ R@5 | 0,90 | 0,73 | 0,90 | 1,00 |

Bei Response Relevancy ~ Frage beantwortet ist eine Seite konstant (alle Antworten bestehen die Prüffrage), ρ ist dann
nicht definiert. **Befund** (ungeprüft, keine ADR): Context Precision stimmt kaum mit P@5 überein, Context Recall eng
mit R@5; RAGAS beurteilt die Relevanz eines Chunks mit dem LLM, P@5 per Tokenüberlappung
([Evaluation](evaluation.md#relevanz-eines-chunks)).

**Stabilität** (Lauf 2 gegen Lauf 1, je Metrik 48 Paare; `ragas_stability`; mittlere absolute Differenz mit drei
Nachkommastellen, weil sie sonst auf 0,00 oder 0,01 fällt):

| Metrik | gleiche Werte | mittlere abs. Differenz | ρ |
|---|---:|---:|---:|
| Faithfulness | 0,90 | 0,013 | 0,80 |
| Response Relevancy | 0,60 | 0,018 | 0,88 |
| Context Precision | 0,94 | 0,007 | 0,98 |
| Context Recall | 1,00 | 0,000 | 1,00 |

Trotz Temperatur 0 und festem `seed` sind die Werte nicht bitgleich wiederholbar; am wenigsten stabil ist Response
Relevancy. Folgerung: [ADR 0047](../adr/0047-ragas-als-triangulation.md).

Gefunden beim Aufbau: RAGAS 0.4.3 sendet an `gpt-6-sol` Temperatur 1,0 (behoben durch die Unterklasse), und seine
Telemetrie sendet an einen Server (abgeschaltet), siehe [RAGAS-Pins](tooling.md#ragas-pins) und
[Umgebungsvariablen](tooling.md#umgebungsvariablen).



## Zweitbewertung: Probe auf dem Pilot e2e (22.10.2026)

Verfahren: [ADR 0046](../adr/0046-zweitbewertung.md),
[Experiment durchführen](../how-to/run-the-experiment.md#zweitbewertung). `second_rater.py --mode draw --set
data/pilot/e2e --questions 4` zog mit Seed 20261022 (`config.SECOND_RATER_SEED`) E04 (single), E08 (multi-section),
E09 (detail) und E15 (paraphrase) in `second_rater_sample.csv` (SHA-256 `a7776306…7c292d7a`, Laufeintrag
`second_rater_draw`). `--mode export` legte den Satz der zweiten Person in `data/pilot/e2e/second_rater/` an: 12 Codes
(4 Fragen × C1–C3), 13 Kernpunkte, Bogen leer. Bewertet und mit `--mode close` abgeschlossen wurde nichts; die Zweitbewertung entfiel mangels zweiter Person
([ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)), es gilt die
hybride Bewertung ([ADR 0051](../adr/0051-hybride-bewertung.md)).

## Pilot-Sets

Vorhandene Dateien und gelaufene Schritte je e2e-Set, Stand 22.10.2026 (`git ls-files data/pilot/<set>`, `runs.jsonl`);
Zweck und Format eines Sets: [Datenformate](data-formats.md#pilot-sets), Vue-Sets:
[Vue-Historie](experiment-record-vue.md#vue-pilot-sets-dateien-und-laufschritte). Was versioniert ist, regelt
[Versioniert und ignoriert](data-formats.md#versioniert-und-ignoriert).

| Set | versionierte Dateien | nur lokal | Laufschritte (`runs.jsonl`) |
|---|---|---|---|
| `data/pilot/e2e/` | `questions.csv`, `ground_truth.csv`, `retrieved_results.csv`, `retrieved_results_control.csv`, `retrieval_scores.csv`, `retrieval_scores_control.csv`, `generated_answers.csv`, `generated_answers_control.csv`, `key_points.csv`, `scoring_sheet.csv`, `scoring_key.csv`, `scoring_checks.csv`, `scoring_items_control.jsonl`, `scoring_sheet_control.csv`, `scoring_checks_control.csv`, `ragas_scores.csv`, `ragas_scores_repeat.csv`, `second_rater_sample.csv`, `second_rater/` (`key_points.csv`, `scoring_items.jsonl`, `scoring_sheet.csv`, `runs.jsonl`), `runs.jsonl` | `query_embeddings.npz`, `scoring_items.jsonl`, `scoring_packet.md`, `scores.csv`, `scores_control.csv`, `output/` | 19.10.: `retrieve` (C1–C3, K1), `generate` (mit K0), `scaffold` (48 Codes), `key_points`, `scaffold` K0 (16 Codes); 20.10.: `evaluate_retrieval` (C1–C3, K1); 21.10.: `ragas`, `ragas_repeat`; 22.10.: `second_rater_draw`, `second_rater_export` (`second_rater/runs.jsonl`: `scaffold` 12 Codes, `key_points`) |
| `data/pilot/e2e_jonas/` | Übungskopie von `e2e` (alle 16 Fragen und 48 Antworten): `questions.csv`, `ground_truth.csv`, `generated_answers.csv`, `generated_answers_control.csv`, `key_points.csv` (E01–E03), `scoring_sheet.csv` (9 Zeilen, leer), `scoring_key.csv`, `runs.jsonl` | `scoring_items.jsonl`, `scoring_packet.md` | aus `e2e` übernommen: `retrieve`, `generate`, `scaffold` (48 Codes); 19.10.: `scaffold` mit `--limit 3` (9 Codes), `key_points` |
