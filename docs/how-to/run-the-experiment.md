# Experiment durchführen

*[Doku-Index](../README.md) · Anleitung · Verwandt: [Fragenkatalog erstellen](build-the-question-catalogue.md), [Evaluation](../reference/evaluation.md), [Werkzeuge](../reference/tooling.md#skripte-und-optionen)*

Diese Seite ist die einzige Beschreibung der Reihenfolge aller Schritte. Voraussetzungen: [Einrichten](set-up.md),
Fragenkatalog und Ground Truth fertig und eingefroren ([Fragenkatalog erstellen](build-the-question-catalogue.md),
[ADR 0017](../adr/0017-fragenkatalog.md), [ADR 0027](../adr/0027-blinde-annotation.md)). Nur das Chunking variiert
([ADR 0006](../adr/0006-nur-chunking-variiert.md)). Welche Schritte schon gelaufen sind: [Plan](../plan.md#stand).
Optionen der Skripte: [Werkzeuge](../reference/tooling.md#skripte-und-optionen); Ausgabedateien:
[Datenformate](../reference/data-formats.md).

## Vorbereitung

Einmal je Korpus, vor dem Fragenkatalog. Snapshot und Vektoren des e2e-Korpus sind versioniert
([ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)); auf einem neuen Klon oder zweiten Rechner
entstehen Chunks und Index ohne API-Aufruf neu ([Auf zwei Rechnern arbeiten](work-on-two-machines.md)).

1. Snapshot, Ingest, Preprocessing: [Korpus-Snapshot erstellen](create-corpus-snapshot.md).
2. Chunking für C1–C3 und die Kontrolle K1: `uv run python src/chunking.py`
3. Embeddings und ein Chroma-Index je Strategie und für K1: `uv run python src/embed.py` (vorhandene Vektoren werden
   ohne API wiederverwendet; neue Vektoren brauchen `OPENAI_API_KEY`).

## Hauptlauf auf einen Blick

Der Hauptlauf beginnt mit dem eingefrorenen Katalog. Jeder Schritt ab `retrieve.py` prüft den Freeze-Datensatz vor
jedem API-Aufruf und bricht sonst ab. `retrieve.py` (bei jedem Lauf), `generate.py`, `llm_rater.py`,
`ragas_eval.py` und die bezahlten Modi von `explore.py` laufen außerdem nur bei committetem Code-Stand (Änderungen in
`data/` und `output/` zählen nicht), damit der Laufeintrag den Commit nennt
([ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)). Der ganze Lauf geschieht auf einem eigenen Branch `run/hauptlauf`, nie auf
`main` ([AGENTS.md](../../AGENTS.md#conventions)); nach Schritt 10 wird er per Pull Request zusammengeführt
([Ergebnisse in die Arbeit übernehmen](deliver-results-to-thesis.md)). Nach jedem Schritt die versionierten Dateien committen
([Datenformate](../reference/data-formats.md#versioniert-und-ignoriert)), auch Fragevektoren und Retrieval-Ergebnisse
([ADR 0045](../adr/0045-retrieval-ergebnisse-versioniert.md)). Im Hauptlauf gilt die hybride Bewertung
([ADR 0051](../adr/0051-hybride-bewertung.md)); Pushen (auf `run/hauptlauf`) ist jederzeit erlaubt. Die mit „nur mit
R2“ markierten Befehle gehören zum Rückfallweg mit zweiter Person (nur Pilot / Rückfallweg,
[ADR 0046](../adr/0046-zweitbewertung.md)); dort von Schritt 6 bis zum Abschluss in Schritt 9 nichts pushen
([Zweitbewertung](#zweitbewertung)).

```bash
# 0. Katalog eingefroren: der Freeze-Commit existiert; Lauf-Branch anlegen
git log -1 --oneline -- data/evaluation/catalogue_freeze.json
git switch -c run/hauptlauf

# 1. Zweitbewertung ziehen: direkt nach dem Einfrieren, vor jedem eigenen Wert
uv run python src/second_rater.py --mode draw
git add data/evaluation/second_rater_sample.csv data/evaluation/generation_runs.jsonl
git commit -m "chore(data): Stichprobe der Zweitbewertung gezogen"

# 2. Retrieval C1–C3 und K1 (Fragevektoren: zwei API-Aufrufe, Modellstand-Prüfung und Fragen;
#    danach aus data/evaluation/query_embeddings.npz)
uv run python src/retrieve.py
uv run python src/retrieve.py --control
git add data/evaluation/query_embeddings.npz data/evaluation/retrieved_results.csv \
  data/evaluation/retrieved_results_control.csv data/processed/embedding_runs.jsonl
git commit -m "chore(data): Retrieval des Hauptlaufs"

# 3. Antworten C1–C3 und K0, genau einmal (überschreibt nie), sofort committen
uv run python src/generate.py
git add data/evaluation/generated_answers.csv data/evaluation/generated_answers_control.csv \
  data/evaluation/generation_journal.jsonl data/evaluation/generation_runs.jsonl
git commit -m "chore(data): Antworten des Hauptlaufs"

# 4. Retrieval-Metriken C1–C3 und K1
uv run python src/evaluate_retrieval.py
uv run python src/evaluate_retrieval.py --control
git add data/evaluation/retrieval_scores.csv data/evaluation/retrieval_scores_control.csv \
  data/processed/embedding_runs.jsonl
git commit -m "chore(data): Retrieval-Metriken des Hauptlaufs"

# 5. Bewertungsbogen und Kernpunkte
uv run python src/evaluate_answers.py --mode scaffold
#    App, Seite „Scoring“, Schritt „Key points“: Kernpunkte prüfen und einfrieren (siehe Bewerten)
git add data/evaluation/scoring_sheet.csv data/evaluation/scoring_key.csv data/evaluation/key_points.csv \
  data/evaluation/generation_runs.jsonl
git commit -m "chore(data): Bewertungsbogen und Kernpunkte"
#    nur mit R2 (Rückfallweg, ADR 0046): Satz für R2 exportieren
uv run python src/second_rater.py --mode export
git add data/evaluation/second_rater/
git commit -m "chore(data): Satz der Zweitbewertung"

# 6. Eigene Bewertung C1–C3, hybrid (ADR 0051): zuerst die 12 Zusatzfragen ziehen und committen, vor jeder
#    eigenen Bewertung einer Frage außerhalb der Stichprobe (die Ziehung bricht sonst ab)
uv run python src/hybrid.py --mode draw
git add data/evaluation/hybrid_extra_sample.csv data/evaluation/generation_runs.jsonl
git commit -m "chore(data): Zusatzfragen der hybriden Bewertung gezogen"
#    App, Schritt „Score“: nur die 72 Antworten der 24 Fragen aus second_rater_sample.csv und
#    hybrid_extra_sample.csv bewerten, in beliebiger Reihenfolge; keine anderen Fragen
git add data/evaluation/scoring_sheet.csv data/evaluation/scoring_checks.csv
git commit -m "chore(data): eigene Bewertung (24 Fragen)"
# 7. Bewertung durch das Sprachmodell und Zusammenführen (ADR 0051): erst wenn alle 72 eigenen Antworten
#    bewertet sind. llm_rater bewertet alle 144 Antworten C1–C3 (ruft die API, einmal, überschreibt nie);
#    hybrid.py --mode summarise deckt auf: scores.csv mit Jonas' Werten für seine 24 Fragen und denen des
#    Sprachmodells für die übrigen (Spalte rater), dazu llm_rater/scores.csv nur mit den Werten des Sprachmodells
#    (beide nicht versioniert, wie scores.csv; versioniert ist der Laufeintrag)
uv run python src/llm_rater.py
git add data/evaluation/llm_rater/ data/evaluation/generation_runs.jsonl
git commit -m "chore(data): Bewertung des Hauptlaufs durch das Sprachmodell"
uv run python src/hybrid.py --mode summarise
git add data/evaluation/generation_runs.jsonl
git commit -m "chore(data): Werte des Hauptlaufs zusammengeführt (hybrid)"

#    Kontrolle K0: bewertet nur das Sprachmodell, verglichen mit dessen Werten für C1–C3
uv run python src/evaluate_answers.py --mode scaffold --control
uv run python src/llm_rater.py --control
uv run python src/hybrid.py --mode summarise-control
git add data/evaluation/scoring_items_control.jsonl data/evaluation/scoring_sheet_control.csv \
  data/evaluation/llm_rater/ data/evaluation/generation_runs.jsonl
git commit -m "chore(data): K0 durch das Sprachmodell bewertet"

# 8. RAGAS (erst nach dem Zusammenführen; ruft die API, einmal, überschreibt nie)
uv run python src/ragas_eval.py
git add data/evaluation/ragas_scores.csv data/evaluation/ragas_scores_journal.jsonl \
  data/evaluation/generation_runs.jsonl
git commit -m "chore(data): RAGAS des Hauptlaufs"

# 9. Nur mit R2 (Rückfallweg, ADR 0046): Zweitbewertung abschließen (R2 bewertet ab Schritt 5 an Jonas' Rechner)
SCORING_RATER=R2 uv run streamlit run app/catalogue_editor.py --server.address localhost
uv run python src/second_rater.py --mode close
git add data/evaluation/second_rater/
git commit -m "chore(data): Zweitbewertung abgeschlossen"
#    ab hier wieder pushen

# 10. Auswertung für die Arbeit
uv run python src/analyse.py
git add output/
git commit -m "chore(data): Auswertung des Hauptlaufs"
```

Danach Pull Request von `run/hauptlauf` und Submodul-Zeiger: [Ergebnisse in die Arbeit übernehmen](deliver-results-to-thesis.md).
Ohne zweite Person gilt die hybride Bewertung ([unten](#hybride-bewertung-ohne-zweite-person)); Export in Schritt 5
und Schritt 9 entfallen dann. Die Intra-Rater-Wiederholung (`second_rater.py --mode mark`, `--mode repeat`) gehört nicht mehr zum Hauptlauf
([ADR 0051](../adr/0051-hybride-bewertung.md)); der Code bleibt für Pilot-Sets.
Bricht ein Schritt ab, nennt die Meldung den Befehl, der den fehlenden oder veralteten Laufeintrag schreibt.
`retrieve.py` schreibt seine Ergebnisdateien bei jedem Lauf neu; weicht eine neue `retrieved_results.csv` von der ab,
auf der `generate` lief, bricht `ragas_eval.py` ab (der Scaffold prüft die Retrieval-Datei nicht). Nach Schritt 3
deshalb nicht neu retrieven. Der Probelauf dieser Befehlsfolge ist im
[Experiment-Protokoll](../reference/experiment-record.md#probelauf-hauptlauf-21102026) festgehalten, die Generalprobe
mit Störungen ebenda ([Generalprobe](../reference/experiment-record.md#generalprobe-hauptlauf-16112026)).

Gemessene Kosten des Hauptlaufs: [Experiment-Protokoll](../reference/experiment-record.md#hauptlauf-16112026).

## Wenn ein Schritt abbricht

Generierung und RAGAS schreiben jede API-Antwort sofort in ein Journal
([ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)); nichts Bezahltes geht verloren, und ein Neustart
erzeugt keine zweite Stichprobe.

- **Netz weg, Timeout, Ratenlimit:** Das SDK wiederholt eine Anfrage bis zu `config.OPENAI_MAX_RETRIES` Mal (RAGAS:
  `config.RAGAS_MAX_RETRIES`), jede Wiederholung steht als `INFO openai: Retrying …` auf der Konsole. Scheitert sie danach,
  bricht der Schritt ab, schreibt `abort` ins Journal und keine Ergebnisdatei. Denselben Befehl wieder ausführen,
  sobald das Netz wieder da ist: Er übernimmt alle journalisierten Antworten und fragt nur die fehlenden an.
- **Prozess getötet, Akku leer:** genauso; eine halb geschriebene letzte Journalzeile wird verworfen und diese eine
  Antwort neu angefragt.
- **Ergebnisdatei da, aber kein Laufeintrag** (Abbruch genau zwischen Schreiben und Eintrag: der Schritt meldet
  „exists“, der nächste einen fehlenden oder veralteten Eintrag): die Ergebnisdatei(en) des Schritts löschen, nie das
  Journal, und den Schritt erneut ausführen. Er baut sie aus dem Journal ohne einen Antwort-Aufruf neu.
- **„belongs to a run with other settings or inputs“:** Einstellungen, Prompts, Modellstand oder Eingaben weichen
  vom Journal ab. Nicht fortsetzen; mit Jonas klären, was sich geändert hat. Das Journal wird nie automatisch
  verworfen.
- **Abgeschnittene oder leere Antwort, ungültiger RAGAS-Wert, gewechseltes Modell:** Der Schritt bricht bei jedem
  Neustart erneut ab, weil das Journal die Antwort behält; Jonas entscheidet über das weitere Vorgehen
  ([ADR 0033](../adr/0033-antwortmodell.md)).
- **LLM-Gegenprobe, Antwort „leer“:** Verweigert das Modell die strukturierte Ausgabe (Refusal), erscheint das als
  „the answer is empty“; die Rohantwort mit der Verweigerung steht im Journal (`llm_rater_journal.jsonl`). Der Schritt
  bricht bei jedem Neustart erneut ab; Jonas entscheidet.
- **Gewechselter `system_fingerprint` zwischen Sitzungen:** Auch beim Fortsetzen vergleicht der Schritt mit den
  journalisierten Antworten; ein anderer Fingerprint (oder ein anderes Modell) beendet den Lauf, und Jonas entscheidet,
  wie bei der Generierung ([ADR 0033](../adr/0033-antwortmodell.md), [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)).
- **Zerrissene Zeile im Laufprotokoll** (`… line N is not JSON`): die genannte letzte Zeile prüfen und entfernen, wenn sie
  unvollständig ist; dann den Schritt erneut ausführen.

Abbrüche stehen mit Fehler und bezahlten Tokens im Journal; der Laufeintrag zählt `sessions`, `aborts` und
`http_errors`, die Kosten enthalten auch abgebrochene Aufrufe. Alles davon ins Experiment-Protokoll übernehmen.

## Bewerten (Schritte 5 und 6)

Blind ([ADR 0032](../adr/0032-blinde-rubrik-bewertung.md)) in der App
([ADR 0034](../adr/0034-bewertung-in-der-app.md)): `uv run streamlit run app/catalogue_editor.py --server.address
localhost`, Seite „Scoring“; Regeln: [Evaluation](../reference/evaluation.md#regelbasierte-bewertung).

- **Kernpunkte** (Schritt „Key points“): je Frage die aus der Referenzantwort vorbefüllten Kernpunkte prüfen, wo nötig
  weiter teilen, speichern und einfrieren; sichtbar sind nur Frage und Referenzantwort
  ([ADR 0037](../adr/0037-praezisierte-pruefregeln-und-vorbefuellte-kernpunkte.md)). Das Einfrieren gilt nur für
  dieses Scaffold; nach einem neuen Scaffold erneut einfrieren.
- **Bewerten** (Schritt „Score“): je Code die Prüffragen beantworten, die fünf Werte folgen aus den Regeln; `notes`
  frei, z. B. wenn eine Regel nicht passt. Die Excerpts stehen untereinander, die Prüffragen bleiben beim Scrollen
  sichtbar. Im hybriden Hauptlauf bietet der Satz „Main catalogue“ nur Jonas' 24 Fragen an (Stichprobe und
  Zusatzfragen, [ADR 0051](../adr/0051-hybride-bewertung.md)), sobald beide Ziehungen existieren
  (`scoring_store.own_questions`). Von Hand eingetragene Werte nimmt `summarise` nicht an
  ([ADR 0036](../adr/0036-regelbasierte-bewertung-verpflichtend.md)). Das Lesepaket
  `data/evaluation/scoring_packet.md` ist nur Lesekopie; `scoring_key.csv` nie öffnen.
- **Aufdecken:** `--mode summarise` schreibt `scores.csv` (nicht versioniert); danach ist der Satz in der App
  schreibgeschützt. Im hybriden Hauptlauf deckt `hybrid.py --mode summarise` auf (Schritt 7).
- Fehlt die nicht versionierte `scoring_items.jsonl` (neuer Klon, anderer Rechner), `--mode scaffold` mit denselben
  Optionen erneut ausführen: Er schreibt nur Lesepaket und Einträge neu, Bogen und Schlüssel bleiben unverändert.

- **Hybrid** ([ADR 0051](../adr/0051-hybride-bewertung.md)): Jonas bewertet nur die 24 Fragen aus
  `second_rater_sample.csv` und `hybrid_extra_sample.csv`, je alle drei Codes; die übrigen bewertet das Sprachmodell
  ([unten](#hybride-bewertung-ohne-zweite-person)).

**Kontrolle K0** (Schritt 7, [ADR 0041](../adr/0041-kontrolle-k0.md)): bewertet nur das Sprachmodell
([ADR 0051](../adr/0051-hybride-bewertung.md)), mit denselben eingefrorenen Kernpunkten und Prüffragen ohne
Quellenbezug: `llm_rater.py --control`, dann `hybrid.py --mode summarise-control`
([unten](#hybride-bewertung-ohne-zweite-person)). Was verglichen wird:
[Evaluation](../reference/evaluation.md#kontrolle-k0).

## Zweitbewertung

Eine zweite Person (Pseudonym R2) bewertet eine Stichprobe der Antworten C1–C3 nach denselben Regeln
([ADR 0046](../adr/0046-zweitbewertung.md)); was gemessen und wo es berichtet wird:
[Evaluation](../reference/evaluation.md#zweitbewertung). Nur Pilot / Rückfallweg (ADR 0046); im Hauptlauf hybride
Bewertung (ADR 0051, [unten](#hybride-bewertung-ohne-zweite-person)). Die Schritte mit R2:

1. **Ziehen** (Schritt 1, `--mode draw`): direkt nach dem Einfrieren und vor jedem eigenen Wert. Die Ziehung bricht ab,
   sobald Bogen oder Prüfantworten des Hauptlaufs Werte enthalten, und überschreibt keine vorhandene Stichprobe. Findet
   sie in `config.SECOND_RATER_MAX_DRAWS` Versuchen keine Stichprobe, die beide Schichtungen genau trifft, bricht sie
   ab.
2. **Exportieren** (Schritt 5, `--mode export`): nach Scaffold und eingefrorenen Kernpunkten, vor `summarise`. Der
   Export verweigert, sobald `scores.csv` existiert oder der R2-Ordner schon Werte hält. Er schreibt nach
   `data/evaluation/second_rater/` die Items, die Kernpunkte, einen leeren Bogen und ein Laufprotokoll, nie den
   Schlüssel und nie eigene Prüfantworten.
3. **R2 bewertet** an Jonas' Rechner, jederzeit nach dem Export:
   `SCORING_RATER=R2 uv run streamlit run app/catalogue_editor.py --server.address localhost` zeigt nur die Seite
   Scoring und nur den R2-Satz; die Kernpunkte sind dort nicht bearbeitbar. Jeder andere Wert von `SCORING_RATER`
   bricht ab. R2 sieht das Repo nicht. Jonas committet seine eigene Bewertung (Schritt 6), pusht `scoring_checks.csv`
   und `scoring_sheet.csv` aber erst nach dem Abschluss (Regel, nicht technisch erzwungen).
4. **Abschließen** (Schritt 9, `--mode close`): prüft, dass der Bogen alle exportierten Antworten in ihrer Reihenfolge
   nennt, die Kernpunkte die eingefrorenen sind und jeder Wert aus seinen Prüfantworten folgt; schreibt den Eintrag
   `second_rater_close` ins Laufprotokoll des R2-Ordners und macht den Satz schreibgeschützt. Ein abgeschlossener Satz
   lässt sich nicht erneut abschließen. Danach ist Pushen wieder erlaubt.
5. **Auswerten** (Schritt 10): `analyse.py` vergleicht beide Bewertungen und schreibt `output/tables/agreement.tex` und
   `output/second_rater_disagreements.csv`. Ohne Abschluss entfallen beide mit Hinweis; wurden R2-Dateien nach dem
   Abschluss geändert, bricht `analyse.py` ab.

### Hybride Bewertung (ohne zweite Person)

[ADR 0051](../adr/0051-hybride-bewertung.md) (ändert das Ersatzverfahren von
[ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)): Jonas
bewertet 24 Fragen, das Sprachmodell alle Antworten; der Export in Schritt 5, Schritt 9 und die Wiederholung
entfallen. Dieselbe Stichprobe
(Schritt 1).

1. **Zusatzfragen ziehen** (Schritt 6, `src/hybrid.py --mode draw`): 12 Fragen aus den 36 außerhalb der Stichprobe,
   geschichtet wie die Stichprobe, Seed `config.HYBRID_SEED`. Bricht ab, wenn der Katalog nicht eingefroren ist, die
   Stichprobe nicht die ihres Laufeintrags `second_rater_draw` ist, `hybrid_extra_sample.csv` schon existiert oder eine
   Frage außerhalb der Stichprobe schon eigene Werte hat. Sofort committen.
2. **Eigene Bewertung** (Schritt 6): die 72 Antworten dieser 24 Fragen in der App, in beliebiger Reihenfolge.
3. **Bewertung durch das Sprachmodell** (Schritt 7, `llm_rater.py`): erst wenn die 72 eigenen Antworten bewertet
   sind, nach den eingefrorenen Kernpunkten, bei committetem Code-Stand; Umfang `config.LLM_RATER_SCOPE` (alle 144).
   Ergebnis: `data/evaluation/llm_rater/` (Prüfungen, Bogen, Journal), Laufeintrag `llm_rater`. Ein Pilot-Set mit
   `--set DIR`. Abbrüche: [Wenn ein Schritt abbricht](#wenn-ein-schritt-abbricht).
4. **Zusammenführen** (Schritt 7, `src/hybrid.py --mode summarise`): prüft beide Ziehungen und den Laufeintrag
   `llm_rater` (Umfang `all`), prüft Jonas' Bogen nur auf seinen 72 Codes und den des Sprachmodells auf allen, und
   schreibt `scores.csv` (Spalte `rater`: `human` oder `llm`) und `llm_rater/scores.csv` (nur Sprachmodell),
   Laufeintrag `hybrid_summarise`. Bricht ab und schreibt nichts, wenn Jonas' Bogen Werte oder Prüfungen auf einer
   Frage außerhalb seiner 24 hat, eine seiner 72 Antworten unbewertet ist oder eine Datei des Sprachmodells nicht zu
   dessen Laufeintrag passt. `evaluate_answers.py --mode summarise` gilt im hybriden Hauptlauf nicht.
5. **K0** (Schritt 7): `evaluate_answers.py --mode scaffold --control` schreibt die K0-Items wie bisher;
   `llm_rater.py --control` bewertet sie ohne Ausschnitte und ohne `grounded` (Laufeintrag `llm_rater_control`);
   `hybrid.py --mode summarise-control` schreibt `scores_control.csv` und vergleicht K0 mit den Werten des
   Sprachmodells für C1–C3, nicht mit dem gemischten Satz.
6. **Auswerten** (Schritt 10): `analyse.py` erkennt den hybriden Lauf am Laufeintrag `hybrid_summarise`. Die
   konfirmatorischen Tests laufen auf dem gemischten Satz; dazu die Übereinstimmung auf Jonas' 72 Antworten
   (`output/tables/agreement_llm.tex`, `output/llm_rater_disagreements.csv`) und die beiden beschreibenden
   Sensitivitätsanalysen (`output/tables/hybrid_sensitivity.tex`, `analysis.json` unter `hybrid`).

## Auswertung (Schritt 10)

Als Letztes, wenn alle Ergebnisdateien zu den aktuellen Läufen gehören ([ADR 0044](../adr/0044-statistische-auswertung.md)).
`analyse.py` schreibt nach `output/` (Dateien: [Datenformate](../reference/data-formats.md#auswertung-output);
im hybriden Hauptlauf mit `llm_rater_disagreements.csv`, mit R2 stattdessen `second_rater_disagreements.csv`) und
bricht ab, wenn der Katalog nicht eingefroren ist oder eine Ergebnisdatei nicht zum letzten Laufeintrag passt (dann den
Schritt wiederholen); entfallene Teile meldet es als `note:`. Die Retrieval-Metriken aus Schritt 4 nur dann erneut berechnen, wenn sie älter sind als das letzte Retrieval.

## Explorativer Stresstest

Nach der Auswertung des Hauptlaufs, explorativ und getrennt von ihm
([ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md); Verfahren:
[Evaluation](../reference/evaluation.md#explorative-auswertung), Dateien:
[Datenformate](../reference/data-formats.md#explorative-auswertung-outputexplore)). Läuft auf `run/hauptlauf`, nachdem
der Code über `main` dort angekommen ist. Die bezahlten Schritte (`generate`, `rate`, `ragas`) brauchen Jonas'
Freigabe und aufgeladene Credits; jeder läuft einmal mit Journal, setzt nach einem Abbruch dort fort, überschreibt nie
und verlangt einen sauberen Arbeitsbaum für Code, Doku und Konfiguration (der Laufeintrag nennt genau den gelaufenen
Code; `data/` und `output/` hashen die Einträge selbst). Nach **jedem** Schritt committen, damit jedes bezahlte
Ergebnis sofort gesichert ist (`scoring_packet.md` und `scoring_items.jsonl` der Sets sind ignoriert, alles andere
versioniert).

```bash
# 00. Nachauswertung des Hauptlaufs ohne API (u. a. Effizienz, ADR 0054); Tabellen, Abbildungen, explore.json
uv run python src/explore.py --mode reanalyse
git add output/explore/
git commit -m "chore(output): exploratory re-analysis"

# 0. Vorabprüfung, kostenlos (nur Abfragen der Erstellzeit): gpt-6-luna, gpt-6-sol und das schwache Modell gegen
#    den Hauptlauf, dazu die Kostenschätzung; schreibt data/explore/preflight.json. Ausgabe Jonas zeigen: Schätzung
#    mit Aufschlag (config.STRESS_COST_MARGIN) gegen config.STRESS_BUDGET_USD, gemeldeter Modellwechsel,
#    gewähltes schwaches Modell (Ersatzmodell nur, wenn die API das erste nicht listet)
uv run python src/explore.py --mode preflight
# 0a. Entscheidung nach der Urteilszeile: "Schätzung im Budget" -> weiter mit Schritt 1. "Schätzung über Budget:
#    X USD > Y USD" -> prepare und generate verweigern; Jonas entscheidet:
#    (a) Credits aufladen, config.STRESS_BUDGET_USD per Pull Request erhöhen (Nachtrag in ADR 0052), danach die
#        Vorabprüfung erneut ausführen; oder
#    (b) die Vorabprüfung mit --drop N wiederholen: verwirft die ersten N Bedingungen von config.STRESS_DROP_ORDER
#        (mini-k3, luna-k3, mini-k1), schätzt neu und hält "dropped" in preflight.json fest. Kleinstes N wählen, bei
#        dem die Urteilszeile "im Budget" sagt (ADR 0052 nennt die Schätzungen je Fall).
#    Die alte Datei bleibt jeweils als preflight.<Zeitpunkt>.json erhalten.
uv run python src/explore.py --mode preflight --drop 1   # nur im Fall (b), N nach Jonas' Entscheidung
git add data/explore/   # preflight.json und archivierte preflight.<Zeitpunkt>.json
git commit -m "chore(data): stress-test preflight"

# 1. Set-Ordner aller Bedingungen der Vorabprüfung anlegen (ohne API)
uv run python src/explore.py --mode prepare
git add data/explore/
git commit -m "chore(data): stress-test sets prepared"

# 2. Je Bedingung aus "conditions" in preflight.json, main-k5 (falls vorhanden) zuerst; main-k5 hat kopierte
#    Antworten und überspringt generate. Verworfene Bedingungen ("dropped") stehen nicht in "conditions"; jeder
#    Schritt verweigert sie, analyse meldet sie als "nicht durchgeführt (Budget)"
C=luna-k1
uv run python src/explore.py --mode generate --condition "$C"
git add "data/explore/$C" && git commit -m "chore(data): stress-test answers $C"
uv run python src/explore.py --mode rate --condition "$C"
git add "data/explore/$C" && git commit -m "chore(data): stress-test LLM scores $C"
uv run python src/explore.py --mode ragas --condition "$C"
git add "data/explore/$C" && git commit -m "chore(data): stress-test RAGAS $C"
# ... dasselbe für luna-k3, mini-k1, mini-k3, mini-k5 (und luna-k5, wenn die Vorabprüfung es nennt)

# 3. Auswertung ohne API: Tabellen explore_stress_*, Abbildungen, Schlüssel stress in explore.json
uv run python src/explore.py --mode analyse
git add output/explore/
git commit -m "chore(data): exploratory stress-test analysis"

# 4. Fragegruppen (H3) ohne API: Tabellen explore_classes*, explore_router, zwei Abbildungen, Schlüssel classes
uv run python src/explore.py --mode classes
git add output/explore/
git commit -m "chore(output): exploratory question-class analysis"

# 5. Robustheit ohne API: H2 innerhalb der Fragen, Richter, feineres Maß (explore_h2_within, explore_judge_*,
#    explore_finer, Schlüssel robustness); nach Änderungen an der Nachauswertung vorher reanalyse und analyse neu
uv run python src/explore.py --mode reanalyse
uv run python src/explore.py --mode analyse
uv run python src/explore.py --mode robustness
git add output/explore/
git commit -m "chore(output): exploratory robustness analysis"
```

- **Abbruch mitten im Schritt** (Netz, Rate-Limit, Strg+C): denselben Befehl erneut ausführen; er nimmt alles aus
  dem Journal und bezahlt keine Antwort zweimal. Das Journal des abgebrochenen Laufs nicht löschen; committet wird
  nach dem erfolgreichen Neustart.
- **Budget verweigert** (`generate`, `rate` oder `ragas` bricht vor dem ersten bezahlten Aufruf ab und nennt
  Neuschätzung, bisherige Ausgaben, Summe und Budget): ausgegeben ist nichts. Anhalten und Jonas fragen. Entweder
  Credits aufladen und `config.STRESS_BUDGET_USD` per Pull Request erhöhen (mit Nachtrag in ADR 0052), oder die
  Bedingung weglassen: `analyse` wertet die übrigen aus und vermerkt die fehlende in `explore.json`. Nie die Prüfung
  umgehen. Die Prüfung steht vor einem Schritt: ein einzelner Schritt kann seine Schätzung um bis zur Marge
  überschreiten, bevor die nächste Prüfung das sieht.
- **Modellwechsel nach der Vorabprüfung** (`generate`, `rate` oder `ragas` meldet eine andere Erstellzeit als
  `preflight.json`): nichts ist ausgegeben. Jonas informieren, dann `--mode preflight` erneut ausführen (die alte
  Datei bleibt als `preflight.<Zeitpunkt>.json`) und committen. Meldet sie jetzt `luna_changed`, kommt `luna-k5` dazu
  (C1–C3 und K0 neu mit dem jetzigen `gpt-6-luna`); meldet sie nur `judge_changed`, kommt `main-k5` dazu (Antworten
  des Hauptlaufs, vom jetzigen Richter neu bewertet); neue Sets mit `--mode prepare --condition NAME` anlegen. Sets,
  die schon mit dem alten Stand erzeugt oder bewertet wurden, verweigern die Schritte (kein Vergleich über zwei
  Modellstände); dann nennt die Meldung, was neu zu erzeugen ist, oder der Stresstest beginnt neu (mit Jonas
  entscheiden). Veraltete Sets nach `data/explore/superseded/<name>.<Zeitpunkt>/` verschieben
  (`config.STRESS_SUPERSEDED_DIR_NAME`), nie aus `data/explore/` heraus: nur dort zählen ihre Kosten weiter zu den
  bisherigen Ausgaben der Budgetprüfung, die Auswertung liest sie nicht. Danach das Set mit `--mode prepare
  --condition NAME` neu anlegen.
- **Ergebnisse festhalten:** Werte je Schritt im
  [Experiment-Protokoll](../reference/experiment-record.md#explorativer-stresstest) eintragen.

## Explorative Robustheitsläufe

Nach Stresstest, Klassen- und Robustheitsauswertung, explorativ ([ADR 0053](../adr/0053-explorative-robustheitslaeufe.md); Dateien:
[Datenformate](../reference/data-formats.md#robustheitsläufe-dataexplorerobust)). Läuft auf `run/hauptlauf`,
nachdem der Code über `main` dort angekommen ist. Budget `config.ROBUST_BUDGET_USD` mit Aufschlag `config.STRESS_COST_MARGIN`
([Konfiguration](../reference/configuration.md)); es
zählen nur die Läufe unter `data/explore/robust/` und das Ausgaben-Protokoll `spending.jsonl`. Jeder bezahlte Schritt
verlangt einen sauberen Arbeitsbaum, prüft Budget und Modellstand vor dem ersten Aufruf und vor jedem weiteren, setzt
aus seinem Journal fort und überschreibt nie. Nach **jedem** Schritt committen. Einen kaputten Set-Ordner nie löschen,
sondern unter `robust/` beiseiteschieben (das Protokoll zählt seine Ausgaben weiter).

```bash
# 0. Preise der beiden neuen Modelle am Tag des Laufs prüfen (config.JUDGE2_PRICE_*, EMBED_SMALL_PRICE_PER_MTOK)
# 1. Vorabprüfung, kostenlos: Modellstände, Schätzung je Lauf, Urteil; Ausgabe Jonas zeigen, auf sein Ja warten
uv run python src/explore.py --mode runs-preflight
git add data/explore/robust/ && git commit -m "chore(data): robustness runs preflight"
# 2. Sets anlegen (ohne API)
uv run python src/explore.py --mode runs-prepare
git add data/explore/robust/ && git commit -m "chore(data): robustness sets prepared"
# 3. bezahlte Schritte in dieser Reihenfolge; nach jedem committen (ein Commit je Lauf, Konvention; Änderungen in
#    data/ halten den nächsten Schritt nicht auf):
#    git add data/explore/robust/ && git commit -m "chore(data): robustness <mode> <run>"
uv run python src/explore.py --mode runs-embed                        # E
uv run python src/explore.py --mode runs-rate --run repeat-rate       # A2
uv run python src/explore.py --mode runs-generate --run repeat-gen    # A1
uv run python src/explore.py --mode runs-rate --run repeat-gen
uv run python src/explore.py --mode runs-generate --run c3tok-luna    # B
uv run python src/explore.py --mode runs-rate --run c3tok-luna
uv run python src/explore.py --mode runs-generate --run c3tok-mini
uv run python src/explore.py --mode runs-rate --run c3tok-mini
uv run python src/explore.py --mode runs-rate --run judge2-main       # C
# 4. Auswertung ohne API: Tabellen und Abbildungen explore_noise, explore_c3tok, explore_judge2*,
#    explore_embedding, Schlüssel robust_runs
uv run python src/explore.py --mode runs-analyse
git add output/explore/ && git commit -m "chore(output): robustness runs analysis"
```

- **Unbrauchbare Antwort** (der Schritt bricht mit Modell, `finish_reason` und den ersten Zeichen ab): erst das
  teilweise Journal des Sets committen (der Schritt verlangt einen sauberen Arbeitsbaum), dann den Befehl erneut
  ausführen; die unbrauchbare Antwort wird genau einmal neu angefragt, alles andere kommt aus dem Journal; ist auch die
  Neu-Anfrage unbrauchbar, verweigert der nächste Start weitere Aufrufe (`config.REASK_LIMIT`).
  Scheitert schon der erste Aufruf eines Laufs, kostet das etwa 0,01 USD; dann anhalten und Jonas fragen.
- **Budget verweigert:** nichts ausgegeben; anhalten und Jonas fragen (Lauf weglassen mit `--drop N` in einer neuen
  Vorabprüfung, oder Budget per Pull Request mit Nachtrag in ADR 0053 erhöhen).
- Eintragen ins [Experiment-Protokoll](../reference/experiment-record.md) je Lauf: Modell, Erstellzeit, Tokens, USD,
  Commit.

## Vollständiger Neulauf durch Dritte

Für alle, die die Schritte mit API selbst wiederholen wollen (eigener `OPENAI_API_KEY` in `.env`). Die Auswertungen
ohne API reproduziert [Ergebnisse nachvollziehen](reproduce-the-results.md) bitgleich; ein Neulauf mit API ergibt
dagegen neue Antworten und Werte, die nur im Rahmen der Modellstreuung mit denen der Arbeit übereinstimmen
([ADR 0033](../adr/0033-antwortmodell.md)). Dieser Weg ist beschrieben, aber von außen nicht durchgespielt.

- **Kosten** (aus den Laufprotokollen `embedding_runs.jsonl`, `generation_runs.jsonl`, `data/explore/**/runs.jsonl`):
  Hauptlauf etwa 7,7 USD (Chunk-Vektoren 0,14, Generierung 0,04, Bewertung durch das Sprachmodell 1,02 für C1–C3 und
  0,11 für K0, RAGAS 6,41), mit Stresstest (17,28) und Robustheitsläufen (3,91) etwa 28,9 USD; Preise von Ende 2026
  ([Experiment-Protokoll](../reference/experiment-record.md)).
- **Modellstand:** Jeder bezahlte Schritt hält die Erstellzeit des Modells (`model_created`) im Journal und im
  Laufeintrag fest und bricht ab, wenn sie sich während des Laufs ändert. Ein vorhandenes Journal mit anderer
  Erstellzeit oder anderen Eingaben verweigert er („belongs to a run with other settings or inputs“,
  [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)); neue Embeddings prüft `src/canary.py` gegen
  die Referenzvektoren. Hat OpenAI `gpt-6-luna` oder `gpt-6-sol` geändert oder abgeschaltet, ist ein Neulauf mit
  demselben Modell nicht mehr möglich, nur einer mit geänderter Konfiguration und eigenem Laufeintrag.
- **Nicht wiederholbar:** Jonas' 72 Bewertungen (24 Fragen × C1–C3, [ADR 0051](../adr/0051-hybride-bewertung.md))
  gelten nur für die Antworten des Hauptlaufs. Zu neuen Antworten gibt es keine menschlichen Werte; die hybride
  Zusammenführung (`hybrid.py --mode summarise`) und damit `analyse.py` brauchen sie. Wiederholbar sind Retrieval,
  Antworten, die Bewertung aller 144 Antworten durch das Sprachmodell und RAGAS; wer die hybride Auswertung will,
  bewertet die 72 Antworten der Stichprobe selbst in der App ([Bewerten](#bewerten-schritte-5-und-6)).

Ablauf auf einem eigenen Branch (nie auf `main`), mit sauberem Code-Stand:

1. Die einmal erzeugten Ergebnisse und ihre Journale nach `data/evaluation/superseded/` (oder außerhalb des Repos)
   verschieben, weil `generate.py`, `llm_rater.py` und `ragas_eval.py` nie überschreiben und aus einem vorhandenen
   Journal ohne API „fortsetzen“ würden: `generated_answers.csv`, `generated_answers_control.csv`,
   `generation_journal.jsonl`, `scoring_sheet.csv`, `scoring_key.csv`, `scoring_checks.csv` (gehören zu den alten
   Antworten), `scoring_items_control.jsonl`, `scoring_sheet_control.csv`, den Ordner `llm_rater/`,
   `ragas_scores.csv` und `ragas_scores_journal.jsonl`. Neue Fragevektoren entstehen nur, wenn
   `query_embeddings.npz` fehlt; wer sie behält, bekommt bitgleiches Retrieval.
2. Die Schritte 2–8 von [Hauptlauf auf einen Blick](#hauptlauf-auf-einen-blick) ohne die Ziehungen
   (`second_rater_sample.csv`, `hybrid_extra_sample.csv` und die eingefrorenen Kernpunkte `key_points.csv` bleiben;
   ob die App die Kernpunkte für den neuen Bogen erneut einfrieren muss, meldet `llm_rater.py`). Schritt 6 entfällt,
   wenn niemand selbst bewertet; dann endet der Lauf nach `llm_rater.py` und `ragas_eval.py`, und verglichen werden
   die Prüfantworten in `llm_rater/scoring_checks.csv` und die RAGAS-Werte von Hand.
3. Explorative Läufe ([Stresstest](#explorativer-stresstest), [Robustheitsläufe](#explorative-robustheitsläufe)):
   die Set-Ordner unter `data/explore/` entsprechend beiseiteschieben; Vorabprüfung und Budget gelten wie dort.

## Vor jedem Evaluationslauf prüfen

Erzwungen durch den Freeze-Datensatz und die Laufeinträge: `questions.csv`, `ground_truth.csv`, `sections.jsonl` und
`documents.jsonl` unverändert seit dem Einfrieren; Bewertung nach der Regelversion des Freeze-Datensatzes
(`config.RUBRIC_RULES_VERSION`, sonst brechen Scaffold und Summarise ab); jede Ergebnisdatei passt zu ihrem
Laufeintrag. Von Hand prüfen:

- [ ] Snapshot-Commit in `docs/corpus_snapshot.txt` und im [Experiment-Protokoll](../reference/experiment-record.md)
- [ ] Exakte Modellversionen im Experiment-Protokoll eingetragen
- [ ] Jedes Zwischenartefakt gespeichert, nicht nur das Endergebnis (alle versionierten Dateien aus
      [Datenformate](../reference/data-formats.md#versioniert-und-ignoriert), auch `retrieved_results_control.csv` und
      die Laufprotokolle)
- [ ] Prompts in allen Strategieläufen unverändert, für K0 der Closed-Book-Prompt ([Prompts](../reference/prompts.md))
- [ ] `LLM_TEMPERATURE` und `TOP_K` in `src/config.py` unverändert ([Konfiguration](../reference/configuration.md),
      [ADR 0014](../adr/0014-temperatur-und-topk.md))
