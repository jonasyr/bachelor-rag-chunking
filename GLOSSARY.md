# Glossar

*Begriffe des Repos und der Arbeit. Einzige Quelle der Werte: [`src/config.py`](src/config.py) bzw.
[Konfiguration](docs/reference/configuration.md); Definitionen der Metriken und der Bewertung:
[Evaluation](docs/reference/evaluation.md). Englische Bezeichnungen in Klammern, Code-Namen in `Code`.*

## Strategien und Kontrollen

- **Chunking-Strategie** (chunking strategy): Regel, nach der der Korpus in Chunks zerlegt wird; die einzige
  unabhängige Variable des Experiments ([ADR 0006](docs/adr/0006-nur-chunking-variiert.md)).
- **C1**: größenbasierte Fenster ohne Überlappung (`config.C1_CHUNK_SIZE`, ID `fixed_500_no_overlap`).
- **C2**: größenbasierte Fenster mit Überlappung, die starke Vergleichsbasis (`config.C2_CHUNK_SIZE`,
  `config.C2_OVERLAP`, ID `fixed_500_overlap_100`; [ADR 0010](docs/adr/0010-starke-baseline.md)).
- **C3**: strukturbasiert: Abschnitte zwischen Überschriften der Ebenen 1–3, kurze mit einem Nachbarn verschmolzen,
  lange am Absatzende geteilt (`config.C3_MIN_TOKENS`, `config.C3_MAX_TOKENS`, ID `structure_h2h3`;
  [ADR 0021](docs/adr/0021-c3-grenzen.md)). Die ID ist ein eingefrorener Datenwert; die Grenzen liegen an H1–H3.
- **K1** (Größenkontrolle, size control): größenbasierte Fenster in der mittleren Länge der C3-Chunks
  (`config.K1_CHUNK_SIZE`); nur im Retrieval, trennt Größen- von Struktureffekt
  ([ADR 0026](docs/adr/0026-c3-vergleichbarkeit.md)). Keine weitere Strategie, nicht in den Tests.
- **K0** (Closed-Book-Kontrolle): Antworten auf dieselben Fragen ohne Retrieval mit dem Closed-Book-Prompt; zeigt, ob
  Retrieval die Antworten überhaupt verbessert ([ADR 0041](docs/adr/0041-kontrolle-k0.md)).

## Korpus, Chunks, Abschnitte

- **Korpus-Snapshot** (corpus snapshot): die e2e-Dokumentation am festen Commit `config.CORPUS_COMMIT`, jede Datei
  mit SHA-256 in [`docs/corpus_snapshot.txt`](docs/corpus_snapshot.txt), unverändert versioniert in
  `data/raw/e2e_docs_snapshot/` ([ADR 0038](docs/adr/0038-korpus-e2e.md),
  [ADR 0048](docs/adr/0048-korpus-und-chunk-vektoren-versioniert.md)).
- **Token**: Einheit aller Längen, gezählt mit dem Encoding `cl100k_base` (`config.TOKEN_ENCODING`).
- **Token-Raum** (token space): gemeinsame Tokenfolge je Seite aus [`src/tokens.py`](src/tokens.py); Chunks und
  Abschnitte sind Spannen `[start, end)` darin, der Text eines Chunks ist der exakte Ausschnitt seiner Seite
  ([ADR 0019](docs/adr/0019-korpus-ausschnitt.md)).
- **Abschnitt** (section): Textstück unter einer Überschrift der Ebenen 1–3 (`config.SECTION_MAX_LEVEL`); Einheit der
  Relevanzurteile (`sections.jsonl`).
- **Chunk**: Stück einer Seite, das eingebettet und abgerufen wird; je Strategie in `chunks_<strategie>.jsonl`.
- **Kontext-Tokens** (context tokens): Summe der Tokens der fünf abgerufenen Chunks; Maß der Effizienz.

## Fragen und Ground Truth

- **Fragenkatalog** (question catalogue): 48 handgeschriebene englische Fragen nach Stichprobenplan
  ([ADR 0039](docs/adr/0039-stichprobenplan-e2e.md)), vor jeder Auswertung eingefroren
  ([ADR 0030](docs/adr/0030-einfrieren-des-fragenkatalogs.md)).
- **Fragetyp** (question type): `factual`, `procedural`, `conceptual`, `comparative`, `limitation`
  (`config.QUESTION_TYPES`).
- **Konstruktionsklasse** (construction class): `single`, `multi-section`, `detail`, `paraphrase`
  (`config.QUESTION_CLASSES`; [ADR 0029](docs/adr/0029-fragetypen-und-konstruktionsklassen.md)).
- **Ground Truth**: je Frage Referenzantwort und relevante Abschnitte (`relevant_section_ids`), in `questions.csv`
  und `ground_truth.csv`; final vor jeder Auswertung ([ADR 0017](docs/adr/0017-fragenkatalog.md)).
- **Relevanzregel** (relevance rule): Ein abgerufener Chunk ist relevant, wenn er einen relevanten Abschnitt derselben
  Seite um mindestens `config.RELEVANCE_MIN_OVERLAP` Token überlappt; Sensitivitätsprüfung mit
  `config.SENSITIVITY_MIN_OVERLAP` ([Evaluation](docs/reference/evaluation.md)).
- **Referenzantwort** (reference answer): von Jonas geschriebene Musterantwort je Frage.
- **Kernpunkt** (key point): eine bis vier prüfbare Aussagen je Frage, Punkt 1 ist die Kernaussage; am 26.11.2026
  vor jeder Bewertung eingefroren (`key_points.csv`).
- **Closed-Book-Prüfung** (closed-book screen): Das Antwortmodell beantwortet jede Frage ohne Kontext; Jonas urteilt,
  ob die Frage ohne Retrieval lösbar ist ([ADR 0040](docs/adr/0040-closed-book-pruefung.md)).

## Retrieval-Metriken (k = 5, `config.TOP_K`)

- **Hit@5**: 1, wenn unter den fünf abgerufenen Chunks mindestens ein relevanter ist.
- **MRR** (Mean Reciprocal Rank): Mittel des Kehrwerts des Rangs des ersten relevanten Chunks (0 ohne Treffer);
  Hauptmetrik.
- **P@5** (Precision@5): Anteil relevanter Chunks unter den fünf.
- **R@5** (Recall@5): Anteil der relevanten Abschnitte, die mindestens ein abgerufener Chunk abdeckt (zählt
  Abschnitte, nicht Chunks); Hauptmetrik.

## Antwortbewertung

- **Rubrik** (rubric): fünf Kriterien, je 0–2: Korrektheit (`correctness`), Vollständigkeit (`completeness`),
  Quellenbezug (`groundedness`), Halluzinationsfreiheit (`no_hallucination`), Verständlichkeit (`clarity`)
  (`config.RUBRIC_CRITERIA`; [ADR 0013](docs/adr/0013-antwort-rubrik.md)).
- **Gesamtwert** (overall score): ungewichtetes Mittel der fünf Kriterien (K0: vier, ohne Quellenbezug); Hauptmetrik.
- **Prüffragen** (checks): acht feste Fragen je Antwort plus Markierung der Kernpunkte; Wortlaut und
  Grenzfallregeln in `config.RUBRIC_CHECK_QUESTIONS` ([ADR 0035](docs/adr/0035-regelbasierte-bewertung.md)).
- **Regeltabelle** (rule table): leitet die Kriterienwerte ohne Ermessen aus den Prüffragen ab
  ([`src/scoring_rules.py`](src/scoring_rules.py)).
- **Verblindung** (blinding): Antworten C1–C3 mit neutralen Codes in gemischter Reihenfolge, Auszüge ohne Chunk-IDs,
  Schlüssel erst nach der Bewertung geöffnet ([ADR 0032](docs/adr/0032-blinde-rubrik-bewertung.md)).
- **LLM-Bewerter** (LLM rater): `config.LLM_RATER_MODEL` beantwortet dieselben Prüffragen mit Temperatur 0, verblindet;
  bewertet alle Antworten C1–C3 und allein K0.
- **Hybride Bewertung** (hybrid scoring): Jonas bewertet alle drei Antworten zu 24 geschichtet gezogenen Fragen, das
  LLM alle; in die Ergebnisse gehen für diese 24 Fragen Jonas' Werte, für die übrigen die des LLM ein; zwei
  Sensitivitätsanalysen ([ADR 0051](docs/adr/0051-hybride-bewertung.md)).
- **Übereinstimmung Mensch–LLM** (human–LLM agreement): Vergleich von Jonas' und den LLM-Werten auf denselben 72
  Antworten (24 Fragen × C1–C3), je Prüffrage und Kriterium; berichtet als Übereinstimmung mit einem automatischen
  Bewerter, nicht als Inter-Rater-Reliabilität (Tabelle `output/tables/agreement_llm.tex`, Liste
  `output/llm_rater_disagreements.csv`; [ADR 0051](docs/adr/0051-hybride-bewertung.md)). Die als Ersatzverfahren
  vorbereitete Wiederholungsbewertung durch Jonas entfiel im Hauptlauf mit ADR 0051.
- **AC1, AC2**: Agreement Coefficient 1 und 2 nach Gwet; AC1 für die Ja/Nein-Prüffragen und Kernpunkte, AC2 mit
  ordinalen Gewichten für geordnete Stufen; Maße der Übereinstimmung Mensch–LLM
  ([Evaluation](docs/reference/evaluation.md)).
- **RAGAS**: automatische Zweitsicht mit `faithfulness`, `response_relevancy`, `context_precision`, `context_recall`
  (`config.RAGAS_METRICS`; Triangulation, [ADR 0047](docs/adr/0047-ragas-als-triangulation.md)).

## Statistik ([ADR 0044](docs/adr/0044-statistische-auswertung.md))

- **Konfirmatorisch / explorativ** (confirmatory / exploratory): vor dem Hauptlauf festgelegte Tests der drei
  Hauptmetriken vs. erst nach Sicht der Ergebnisse geplante Analysen, getrennt berichtet
  ([ADR 0052](docs/adr/0052-explorative-auswertung-und-stresstest.md)).
- **Friedman-Test**: nichtparametrischer Test, ob sich C1, C2 und C3 innerhalb der Fragen unterscheiden.
- **Holm-Korrektur**: schrittweise Korrektur der p-Werte über die Hauptmetriken; Niveau `config.ANALYSIS_ALPHA`.
- **Kendalls W** (Kendall's W): Effektstärke aus der Friedman-Statistik, 0 bis 1.
- **Bootstrap-Intervall** (bootstrap interval): Perzentil-Konfidenzintervall der mittleren paarweisen Differenz,
  Fragen mit Zurücklegen neu gezogen (`config.ANALYSIS_CI_LEVEL`).
- **TOST** (Two One-Sided Tests): explorative Prüfung auf Gleichwertigkeit innerhalb einer nachträglich gewählten
  Grenze (`config.EXPLORE_TOST_MARGINS`, `config.EXPLORE_TOST_LEVEL`).
- **MDE** (Minimum Detectable Effect, kleinste nachweisbare Differenz): kleinste nachweisbare Differenz je Paar aus
  einer Normalnäherung (`config.EXPLORE_POWER`, `config.ANALYSIS_ALPHA`); für Friedman und Holm optimistisch.

## Läufe und Protokolle

- **Hauptlauf** (main run): Retrieval und Antworten am 16.11.2026 auf dem Branch `run/hauptlauf`
  ([Experiment durchführen](docs/how-to/run-the-experiment.md), [Experiment-Protokoll](docs/reference/experiment-record.md)).
- **Stresstest, Robustheitsläufe** (stress test, robustness runs): explorative Läufe mit schwächerem Modell, anderem
  k, zweitem Bewerter, kleinerem Embedding-Modell u. a. (`data/explore/`,
  [ADR 0052](docs/adr/0052-explorative-auswertung-und-stresstest.md),
  [ADR 0053](docs/adr/0053-explorative-robustheitslaeufe.md)).
- **Laufprotokoll** (run log): `embedding_runs.jsonl`, `generation_runs.jsonl`; je Schritt Datum, Modell, Commit,
  Python-Version, Hashes der Eingaben ([Datenformate](docs/reference/data-formats.md)).
- **Journal**: jede Antwort des API-Dienstes sofort gesichert, damit ein Abbruch fortgesetzt statt wiederholt wird
  ([ADR 0050](docs/adr/0050-journal-und-fortsetzen-der-api-schritte.md)).
- **ADR** (Architecture Decision Record): Entscheidungsprotokoll mit Datum, Kontext und Begründung
  ([Index](docs/adr/README.md)).
