# Konfiguration (`src/config.py`)

*[Doku-Index](../README.md) · Referenz · Verwandt: [Datenformate](data-formats.md), [Evaluation](evaluation.md), [Werkzeuge](tooling.md)*

Alle Parameter des Experiments stehen ausschließlich in [`src/config.py`](../../src/config.py); **die Datei ist
maßgeblich**, diese Seite beschreibt sie. Weicht ein Wert hier ab, gilt `config.py` und diese Seite ist zu
korrigieren. Andere Seiten dürfen einen Wert nur zusammen mit seinem Schlüssel (`config.X`) nennen und verlinken
hierher. Die Abschnitte folgen grob `config.py`, die Zeilen sind thematisch gruppiert; Pfade relativ zur Repo-Wurzel (`ROOT`). Spalte
„Entscheidung“: die ADR, unter der der Wert steht (dahinter die ADR, die ihn zuletzt geändert oder ergänzt hat);
setzt erst ein Design-Dokument die Zahl, folgt ein Link „Spec“ darauf. Umgebungsvariablen (`OPENAI_API_KEY`,
`SCORING_RATER`, `PAPERLAB_FONTS`; `RAGAS_DO_NOT_TRACK` setzt der Code aus dem gleichnamigen Schlüssel) stehen nicht hier, sondern in
[Werkzeuge](tooling.md#umgebungsvariablen).

## Pfade

Formate aller Dateien: [Datenformate](data-formats.md).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `ROOT` | `Path`, Repo-Wurzel | Basis aller Pfade | – |
| `DATA_RAW` | `data/raw/e2e_docs_snapshot` | Rohdateien des Snapshots | [ADR 0019](../adr/0019-korpus-ausschnitt.md), [ADR 0038](../adr/0038-korpus-e2e.md) |
| `DATA_PROCESSED` | `data/processed` | Zwischenstände (Dokumente, Abschnitte, Chunks, Vektoren) | – |
| `DATA_EVAL` | `data/evaluation` | Fragen, Ground Truth, Ergebnisse | – |
| `PILOT_DIR` | `data/pilot` | Pilotproben, nicht der Fragenkatalog (Pilot-Sets in `catalogue.py` und auf der Bewertungsseite der App) | – |
| `PILOT_RUNS_FILE_NAME` | `"runs.jsonl"` | Laufprotokoll je Pilot-Set; die übrigen Pilotdateien tragen die Namen der Evaluationsartefakte | – |
| `CHROMA_DIR` | `chroma_db` | Chroma-Index (lokal, persistent) | – |
| `DOCS_DIR` | `docs` | Dokumentation | – |
| `DOCUMENTS_FILE` | `data/processed/documents.jsonl` | Dokumente nach Ingest/Preprocessing | – |
| `SNAPSHOT_INFO_FILE` | `docs/corpus_snapshot.txt` | Snapshot-Datensatz: Commit, Daten, SHA-256 je Datei | [ADR 0038](../adr/0038-korpus-e2e.md), [Spec](../superpowers/specs/2026-10-18-e2e-snapshot-design.md) |
| `SECTIONS_FILE` | `data/processed/sections.jsonl` | H1–H3-Abschnitte mit Token-Spannen | [ADR 0019](../adr/0019-korpus-ausschnitt.md), [ADR 0022](../adr/0022-h1-abschnitte-in-ground-truth.md) |
| `SECTION_INDEX_FILE` | `data/processed/section_index.md` | Abschnitts-Nachschlageliste für die Annotation (`catalogue.py sections`) | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `CORPUS_MANIFEST_FILE` | `docs/corpus_manifest.csv` | Korpusmanifest | – |
| `CHUNKS_C1_FILE`, `CHUNKS_C2_FILE`, `CHUNKS_C3_FILE` | `data/processed/chunks_c1.jsonl`, `chunks_c2.jsonl`, `chunks_c3.jsonl` | Chunks je Strategie | [ADR 0005](../adr/0005-drei-chunking-strategien.md) |
| `QUESTIONS_FILE` | `data/evaluation/questions.csv` | Fragenkatalog | [ADR 0017](../adr/0017-fragenkatalog.md) |
| `GROUND_TRUTH_FILE` | `data/evaluation/ground_truth.csv` | Referenzantworten und relevante Abschnitte | [ADR 0017](../adr/0017-fragenkatalog.md) |
| `CATALOGUE_FREEZE_FILE` | `data/evaluation/catalogue_freeze.json` | Freeze-Datensatz des Katalogs (Datum, Anzahlen, SHA-256) | [ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md) |
| `CATALOGUE_PLAN_FILE` | `data/evaluation/catalogue_plan.csv` | Stichprobenplan der Slots | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md) |
| `CATALOGUE_OVERLAP_FILE` | `data/evaluation/catalogue_overlap.csv` | Abschnitte mit gleichem Inhalt je Plan-Abschnitt (KI-Vorauswahl) | [ADR 0049](../adr/0049-schreibhilfen-im-editor.md) |
| `CATALOGUE_REVIEW_FILE` | `data/evaluation/catalogue_review.csv` | Vorschläge und Entscheidungen der KI-Durchsicht | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md) |
| `CLOSED_BOOK_FILE` | `data/evaluation/closed_book_screen.csv` | Antworten ohne Kontext und Urteile | [ADR 0040](../adr/0040-closed-book-pruefung.md) |
| `RETRIEVED_RESULTS_FILE` | `data/evaluation/retrieved_results.csv` | Top-k je Frage und Strategie | – |
| `CONTROL_RETRIEVED_FILE` | `data/evaluation/retrieved_results_control.csv` | Top-k der Kontrolle K1 | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |
| `GENERATED_ANSWERS_FILE` | `data/evaluation/generated_answers.csv` | generierte Antworten (nie überschrieben) | [ADR 0033](../adr/0033-antwortmodell.md) |
| `GENERATED_ANSWERS_CONTROL_FILE` | `data/evaluation/generated_answers_control.csv` | Antworten der Kontrolle K0 (nie überschrieben) | [ADR 0041](../adr/0041-kontrolle-k0.md) |
| `GENERATION_JOURNAL_FILE` | `data/evaluation/generation_journal.jsonl` | Journal jeder API-Antwort der Generierung ([Antworten](data-formats.md#antworten)) | [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md) |
| `GENERATION_RUNS_FILE` | `data/evaluation/generation_runs.jsonl` | Laufprotokoll der Antwort-, Bewertungs-, RAGAS- und Zweitbewertungsschritte (einschließlich LLM-Gegenprobe und hybrider Bewertung) und der Closed-Book-Prüfung ([Schritte](data-formats.md#laufprotokoll)) | [ADR 0008](../adr/0008-kosten-als-variable.md), [ADR 0033](../adr/0033-antwortmodell.md) |
| `SCORES_FILE` | `data/evaluation/scores.csv` | Rubrik-Bewertungen mit Strategie (abgeleitet aus Bogen und Schlüssel) | [ADR 0013](../adr/0013-antwort-rubrik.md) |
| `SCORING_SHEET_FILE` | `data/evaluation/scoring_sheet.csv` | Bewertungsbogen der blinden Bewertung | [ADR 0032](../adr/0032-blinde-rubrik-bewertung.md) |
| `SCORING_PACKET_FILE` | `data/evaluation/scoring_packet.md` | Lesepaket der blinden Bewertung | [ADR 0032](../adr/0032-blinde-rubrik-bewertung.md) |
| `SCORING_KEY_FILE` | `data/evaluation/scoring_key.csv` | Schlüssel Code → Strategie | [ADR 0032](../adr/0032-blinde-rubrik-bewertung.md) |
| `SCORING_ITEMS_FILE` | `data/evaluation/scoring_items.jsonl` | blinde Einträge der Bewertungsseite | [ADR 0034](../adr/0034-bewertung-in-der-app.md) |
| `KEY_POINTS_FILE` | `data/evaluation/key_points.csv` | Kernpunkte je Frage, vor der Bewertung eingefroren | [ADR 0035](../adr/0035-regelbasierte-bewertung.md) |
| `SCORING_CHECKS_FILE` | `data/evaluation/scoring_checks.csv` | Antworten auf die Prüffragen je Code | [ADR 0035](../adr/0035-regelbasierte-bewertung.md) |
| `SCORING_ITEMS_CONTROL_FILE`, `SCORING_SHEET_CONTROL_FILE`, `SCORING_CHECKS_CONTROL_FILE`, `SCORES_CONTROL_FILE` | `data/evaluation/scoring_items_control.jsonl`, `…/scoring_sheet_control.csv`, `…/scoring_checks_control.csv`, `…/scores_control.csv` | Bewertungssatz der Kontrolle K0 | [ADR 0041](../adr/0041-kontrolle-k0.md) |
| `RETRIEVAL_SCORES_FILE` | `data/evaluation/retrieval_scores.csv` | Retrieval-Metriken je Frage, Strategie und Relevanzregel | [ADR 0012](../adr/0012-retrieval-metriken.md) |
| `CONTROL_RETRIEVAL_SCORES_FILE` | `data/evaluation/retrieval_scores_control.csv` | dasselbe für die Kontrolle K1 | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |

## Korpus

Umfang und Bereinigung des Korpus: [Korpus](corpus.md).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `CORPUS_REPO_URL` | `"https://github.com/tester-army/e2e.git"` | Quell-Repository | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_COMMIT` | `"ef977f4856da009cac26d78d2e9bb14e5991ee41"` | fester Commit (17.10.2026) | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_ROOT` | `"docs"` | Dokumentationswurzel im Repository; der Snapshot spiegelt sie unter `DATA_RAW` | – |
| `CORPUS_PAGE_SUFFIX` | `".mdx"` | Seitendateien unter `CORPUS_ROOT`; ihre Menge muss den Seiten der Navigation entsprechen | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_NAV_FILE` | `"docs.json"` | Navigation (Tabs, Gruppen, Seiten); liefert die Bereiche | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROVIDER_SNIPPET` | `"snippets/model-provider.jsx"` | Daten der Komponente `<ModelProvider>` (Anbieterliste) | [ADR 0038](../adr/0038-korpus-e2e.md), [Spec](../superpowers/specs/2026-10-18-e2e-snapshot-design.md) |
| `CORPUS_SUPPORT_FILES` | `(CORPUS_NAV_FILE, CORPUS_PROVIDER_SNIPPET)` | mit den Seiten kopiert und im Snapshot-Datensatz geprüft | – |
| `CORPUS_AREAS` | Tupel der 15 Navigationsgruppen in Reihenfolge (Get started … Engine contract, Examples) | Bereiche; `ingest.py` bricht ab, wenn die Navigation abweicht | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `TOKEN_ENCODING` | `"cl100k_base"` | Token-Kodierung (`tiktoken` 0.13.0, gepinnt in `pyproject.toml`) | [ADR 0019](../adr/0019-korpus-ausschnitt.md) |
| `SECTION_MAX_LEVEL` | `3` | H1–H3 werden Abschnitte (`sections.jsonl`, C3-Grenzen) | [ADR 0019](../adr/0019-korpus-ausschnitt.md), [ADR 0021](../adr/0021-c3-grenzen.md), [ADR 0022](../adr/0022-h1-abschnitte-in-ground-truth.md) |

## Chunking

Begründung der Strategien: [Forschungsdesign](../explanation/research-design.md#chunking-strategien). Die Kontrollen
haben eigene `CONTROL_*`-Zuordnungen, damit sie nie in die Schleifen über `STRATEGY_IDS` geraten.

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `C1_CHUNK_SIZE` | `500` | C1: Fenstergröße in Tokens | [ADR 0005](../adr/0005-drei-chunking-strategien.md) |
| `C1_OVERLAP` | `0` | C1: ohne Overlap | [ADR 0005](../adr/0005-drei-chunking-strategien.md) |
| `C2_CHUNK_SIZE` | `500` | C2: Fenstergröße in Tokens | [ADR 0005](../adr/0005-drei-chunking-strategien.md), [ADR 0010](../adr/0010-starke-baseline.md) |
| `C2_OVERLAP` | `100` | C2: Overlap in Tokens | [ADR 0005](../adr/0005-drei-chunking-strategien.md), [ADR 0010](../adr/0010-starke-baseline.md) |
| `C3_MAX_TOKENS` | `800` | C3: harte Obergrenze je Chunk; zu lange Abschnitte werden an Absätzen geteilt | [ADR 0005](../adr/0005-drei-chunking-strategien.md), [ADR 0021](../adr/0021-c3-grenzen.md) |
| `C3_MIN_TOKENS` | `50` | C3: Untergrenze; kürzere Segmente verschmelzen zuerst mit einem Nachbarn | [ADR 0021](../adr/0021-c3-grenzen.md) |
| `K1_CHUNK_SIZE` | `375` | Kontrolle K1: Fenstergröße = kaufmännisch gerundetes Mittel der C3-Chunklängen (gemessen 18.10.2026 auf `ef977f4`); `chunking.py` bricht ab, wenn der Wert nicht mehr der Regel entspricht | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |
| `K1_OVERLAP` | `0` | K1: ohne Overlap | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |
| `CONTROL_STRATEGIES` | `{"K1": "fixed_375_no_overlap"}` (aus `K1_CHUNK_SIZE` gebildet) | Schlüssel und `strategy`-Wert der Kontrolle; nur Retrieval, keine Generierung | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |
| `CONTROL_ANSWER_STRATEGIES` | `{"K0": "closed_book"}` | Kontrolle K0: Antworten ohne Retrieval (Closed-Book-Prompt); nicht in `STRATEGY_IDS` | [ADR 0041](../adr/0041-kontrolle-k0.md) |
| `STRATEGY_IDS` | `{"C1": "fixed_500_no_overlap", "C2": "fixed_500_overlap_100", "C3": "structure_h2h3"}` | Schlüssel und `strategy`-Werte des Experiments (C1–C3); K1 gehört nicht hinein. Der Name `structure_h2h3` stammt aus der ersten Fassung; C3 schneidet an H1–H3 (`SECTION_MAX_LEVEL`, [ADR 0021](../adr/0021-c3-grenzen.md)); der Wert bleibt, weil er in allen Datendateien steht | [ADR 0005](../adr/0005-drei-chunking-strategien.md) |
| `CHUNK_FILES` | `{"C1": CHUNKS_C1_FILE, "C2": …, "C3": …}` | Chunk-Datei je Strategie | – |
| `EMBEDDING_FILES` | `{"C1": data/processed/embeddings_c1.npz, …c2, …c3}` | gespeicherte Referenzvektoren je Strategie (versioniert) | [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md), [ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md) |
| `QUERY_EMBEDDINGS_FILE` | `data/evaluation/query_embeddings.npz` | gespeicherte Fragevektoren | [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `EMBEDDING_RUNS_FILE` | `data/processed/embedding_runs.jsonl` | Laufprotokoll von `embed.py`, `retrieve.py` und `evaluate_retrieval.py` ([Schritte](data-formats.md#laufprotokoll)) | [ADR 0008](../adr/0008-kosten-als-variable.md), [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `CHROMA_COLLECTIONS` | `{"C1": "rag_c1", "C2": "rag_c2", "C3": "rag_c3"}` | Chroma-Collection je Strategie | [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `CONTROL_CHUNK_FILES` | `{"K1": data/processed/chunks_k1.jsonl}` | Chunk-Datei der Kontrolle | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |
| `CONTROL_EMBEDDING_FILES` | `{"K1": data/processed/embeddings_k1.npz}` | Vektordatei der Kontrolle | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |
| `CONTROL_COLLECTIONS` | `{"K1": "rag_k1"}` | Chroma-Collection der Kontrolle | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |

## Retrieval

Metriken und Relevanzregel: [Evaluation](evaluation.md).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `TOP_K` | `5` | abgerufene Chunks je Frage; konstant, nie variieren | [ADR 0014](../adr/0014-temperatur-und-topk.md) |
| `SCORE_TOLERANCE` | `1e-5` | erlaubte Abweichung zwischen Chromas Score und exaktem NumPy-Kosinus (float32) | [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `HNSW_MIN_BREADTH` | `100` | HNSW `ef_search` und `ef_construction` = max(Collection-Größe, Wert); ≥ Größe heißt erschöpfende Suche (100 = Chroma-Standard) | [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `CHROMA_SPACE` | `"cosine"` | Distanzmaß; Ähnlichkeit = 1 − Distanz | [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `CANARY_MIN_COSINE` | `0.999` | Schwelle der Modellstand-Prüfung; darunter Abbruch (gemessen 13.10.2026: gleiches Modell ≥ 0,99996, verschiedene Chunks ≤ 0,84) | [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `CANARY_PROBE_POSITIONS` | `(0.0, 0.5, 1.0)` | relative Positionen der erneut eingebetteten Texte je Vektordatei (erster, mittlerer, letzter) | [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `ID_SEPARATOR` | `";"` | Trennzeichen mehrerer IDs in einem Feld von `ground_truth.csv` und in `sources` von `generated_answers*.csv` | – |
| `RELEVANCE_MIN_OVERLAP` | `1` | Hauptregel: Chunk relevant bei mindestens so vielen Tokens Überlappung mit einem relevanten Abschnitt (jede Überlappung) | [ADR 0019](../adr/0019-korpus-ausschnitt.md) |
| `SENSITIVITY_MIN_OVERLAP` | `100` | Sensitivitätsprüfung: benötigt werden min(100, Chunk-Länge) Tokens, mindestens 1 (`relevance.is_relevant`); von `evaluate_retrieval.py` als Regel `sensitivity` ausgewertet | [ADR 0019](../adr/0019-korpus-ausschnitt.md), [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |

## Fragenkatalog

Regeln des Katalogs: [Fragenkatalog](question-catalogue.md).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `QUESTION_TYPES` | `{"factual": 12, "procedural": 12, "conceptual": 12, "comparative": 6, "limitation": 6}` | erlaubte Werte von `type` mit Quote | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `QUESTION_CLASSES` | `{"single": 12, "multi-section": 12, "detail": 12, "paraphrase": 12}` | erlaubte Werte von `difficulty` (Konstruktionsklasse) mit Quote; Summe 48 | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `AREA_MIN_QUESTIONS` | 15 Bereiche, gleich den Slots ([Korpus](corpus.md#bereiche)) | Mindestzahl Fragen mit einem relevanten Abschnitt im Bereich | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md), [ADR 0039](../adr/0039-stichprobenplan-e2e.md) |
| `DETAIL_MAX_ANSWER_WORDS` | `30` | `detail`: Referenzantwort höchstens so viele Wörter | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `MULTI_SECTION_MIN_SECTIONS` | `2` | `multi-section`: mindestens so viele unabhängige relevante Abschnitte (ein Abschnitt innerhalb eines anderen angegebenen zählt nicht) | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `SINGLE_CLASS_SECTIONS` | `1` | `single`, `detail`, `paraphrase`: genau so viele relevante Abschnitte | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `CATALOGUE_REPORT_MIN_PAGES` | `2` | Bericht von `check`: Anzahl der `multi-section`-Fragen mit Abschnitten auf mindestens so vielen Seiten (nur Anzeige, keine Regel) | – |
| `CATALOGUE_EXCERPT_CHARS` | `60` | `catalogue.py find`: Zeichen Kontext vor und nach einem Treffer (nie über den Abschnitt hinaus) | – |
| `CATALOGUE_HEADING_SEPARATOR` | `" › "` | Trenner im Überschriftenpfad (`section_index.md`, `find`, `show`) | – |
| `CORPUS_SITE_URL` | `"https://e2e.tester.army/docs"` | Editor, formatierte Ansicht: seitenrelative Links der Doku zeigen auf die öffentliche Seite | – |
| `CATALOGUE_SEED` | `20261014` | Seed des Stichprobenplans (Tag der Entscheidung; nie angepasst) | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md) |
| `CATALOGUE_AREA_SLOTS` | 15 Bereiche nach Tokenanteil, mindestens 1 ([Korpus](corpus.md#bereiche)) | Slots je Bereich (Summe 48) | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md), [ADR 0039](../adr/0039-stichprobenplan-e2e.md) |
| `CATALOGUE_RESERVE` | gleich `CATALOGUE_AREA_SLOTS` | Reserveabschnitte je Bereich für Sprünge | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md), [ADR 0039](../adr/0039-stichprobenplan-e2e.md) |
| `CATALOGUE_SKIP_REASONS` | `("code-or-links", "too-short", "duplicate-topic", "no-answerable-content", "content-elsewhere")` | erlaubte Gründe für einen Sprung | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md), [Nachtrag 11.11.2026](../adr/0031-stichprobenplan-und-ki-durchsicht.md#nachtrag-11112026-sprunggrund-content-elsewhere) |
| `CATALOGUE_SKIP_MIN_TOKENS` | `50` | `too-short` nur für Abschnitte unter so vielen Tokens | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md) |
| `CATALOGUE_PLAN_STATUSES` | `("open", "used", "skipped", "reserve")` | Werte von `status` in `catalogue_plan.csv` | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md) |
| `CATALOGUE_SLOT_FORMAT` | `"S{:02d}"` | Format der Slot-IDs im Plan (S01 … S48) | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md) |
| `CATALOGUE_REVIEW_KINDS`, `CATALOGUE_REVIEW_DECISIONS` | `("missing_section", "wording", "fact", "class")`, `("open", "accepted", "rejected")` | Arten und Entscheidungen der KI-Durchsicht | [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md) |
| `CLOSED_BOOK_VERDICTS` | `("", "hit", "miss")` | Urteil: offen, trifft den Kernpunkt, trifft ihn nicht | [ADR 0040](../adr/0040-closed-book-pruefung.md) |
| `CLOSED_BOOK_MIN_DEPENDENT_SHARE` | `Fraction(2, 3)` | Mindestanteil retrieval-abhängiger Fragen (auf ganze Fragen aufgerundet: 32 von 48); `catalogue.py freeze` verweigert darunter | [ADR 0038](../adr/0038-korpus-e2e.md), [ADR 0040](../adr/0040-closed-book-pruefung.md) |
| `QUESTION_ID_PATTERN`, `QUESTION_ID_FORMAT` | `r"Q\d+"`, `"Q{:03d}"` | Muster vorhandener und Format neuer Frage-IDs (Editor) | – |
| `CATALOGUE_WORD_PATTERN` | `r"[a-z0-9]+"` | Wörter für den Paraphrase-Vergleich (nach Kleinschreibung) | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `CATALOGUE_CAMEL_BOUNDARY` | `r"(?<=[a-z0-9])(?=[A-Z])"` | camelCase-Grenze; Bezeichner zählen auch mit ihren Teilen | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `CATALOGUE_FOLD_MIN_LENGTH` | `4` | ab dieser Länge auch ohne `s`/`es`, mit `ies` → `y` | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `CATALOGUE_PREFIX_MIN`, `CATALOGUE_PREFIX_SLACK` | `4`, `3` | gleicher Anfang von mindestens max(4, kürzere Länge − 3) Zeichen gilt als gleiches Wort | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) |
| `CATALOGUE_DUPLICATE_MIN_WORDS`, `CATALOGUE_DUPLICATE_EXCERPT_WORDS` | `8`, `24` | Editor: geteilte Wortfolge ab so vielen Wörtern gilt als wörtliche Doppelung; Länge des Ausschnitts | [ADR 0049](../adr/0049-schreibhilfen-im-editor.md) |
| `CATALOGUE_DUPLICATE_MAX_SECTIONS` | `8` | eine Wortfolge in mehr Abschnitten gilt als Vorlage, nicht als Doppelung | [ADR 0049](../adr/0049-schreibhilfen-im-editor.md) |
| `CATALOGUE_DUPLICATE_SKIP_FENCES` | `("ts", "tsx", "js", "jsx", "mjs", "cjs", "typescript", "javascript")` | Wortfolgen ganz in Codeblöcken dieser Sprachen zählen nicht als Doppelung (Beispiele); Shell-Befehle zählen | [ADR 0049](../adr/0049-schreibhilfen-im-editor.md) |
| `CATALOGUE_DUPLICATE_VISIBLE` | `10` | Treffer im Kasten „Also covered elsewhere“ vor „Show all“ | [ADR 0049](../adr/0049-schreibhilfen-im-editor.md) |
| `QUESTION_TYPE_HINTS` | geordnete Paare (Typ, Regex) | Typvorschlag aus dem Wortlaut der Frage; erster Treffer gilt, Jonas bestätigt | [ADR 0049](../adr/0049-schreibhilfen-im-editor.md) |
| `CATALOGUE_CLASS_GUIDE` | je Klasse `rule` und 2–3 `prompts` | Leitfragen über dem Formular, für jeden Abschnitt gleich | [ADR 0049](../adr/0049-schreibhilfen-im-editor.md) |
| `CATALOGUE_STOPWORDS` | Tupel englischer Funktions- und Fragewörter plus `e2e` (Produktname) | beim Vergleich ignoriert | [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md), [ADR 0039](../adr/0039-stichprobenplan-e2e.md) |

## LLM und Embedding

Konstante Einstellungen der Antwortgenerierung: [Prompts](prompts.md).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `EMBEDDING_MODEL` | `"text-embedding-3-large"` | Embedding-Modell (nur als Alias angeboten, daher Vektoren einmal speichern); auch für Response Relevancy in RAGAS ([ADR 0047](../adr/0047-ragas-als-triangulation.md)) | [ADR 0023](../adr/0023-embedding-modell.md), [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md) |
| `EMBEDDING_DIMENSIONS` | `3072` | Vektordimension (Modellstandard) | [ADR 0023](../adr/0023-embedding-modell.md) |
| `EMBEDDING_BATCH_SIZE` | `100` | Texte je API-Anfrage (API-Grenze: ≤ 2.048 Eingaben, ≤ 300.000 Tokens) | – |
| `EMBEDDING_PRICE_PER_MTOK` | `0.13` | USD je 1 Mio. Eingabe-Tokens (OpenAI-Modellseite, abgerufen 13.10.2026); Grundlage von `cost_usd` | [ADR 0008](../adr/0008-kosten-als-variable.md), [ADR 0023](../adr/0023-embedding-modell.md) |
| `LLM_MODEL` | `"gpt-6-luna"` | Antwortmodell, gepinnt 17.10.2026 (nur als Alias angeboten, daher Antworten einmal erzeugen) | [ADR 0016](../adr/0016-modell-neutralitaet.md), [ADR 0033](../adr/0033-antwortmodell.md) |
| `LLM_REASONING_EFFORT` | `"none"` | einzige Stufe, bei der die API eine Temperatur annimmt | [ADR 0033](../adr/0033-antwortmodell.md) |
| `LLM_TEMPERATURE` | `0.0` | konstant für Reproduzierbarkeit | [ADR 0014](../adr/0014-temperatur-und-topk.md) |
| `LLM_SEED` | `20261017` | fester `seed` jeder Anfrage (OpenAI: Beta, nur „best effort“); fest, nie getunt | [ADR 0033](../adr/0033-antwortmodell.md) |
| `LLM_MAX_TOKENS` | `1024` | Obergrenze der Antwortlänge (`max_completion_tokens`); eine dort abgeschnittene Antwort bricht den Lauf ab | [ADR 0033](../adr/0033-antwortmodell.md) |
| `LLM_PRICE_INPUT_PER_MTOK`, `LLM_PRICE_OUTPUT_PER_MTOK` | `0.10`, `0.50` | USD je 1 Mio. Ein- bzw. Ausgabe-Tokens (OpenAI-Modellseite, abgerufen 17.10.2026); Grundlage von `cost_usd` | [ADR 0008](../adr/0008-kosten-als-variable.md), [ADR 0033](../adr/0033-antwortmodell.md) |
| `OPENAI_MAX_RETRIES` | `8` | Wiederholungen je Anfrage im SDK (Generierung, Embeddings; SDK-Standard 2) mit wachsender Wartezeit; jede erscheint auf der Konsole | [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md) |
| `OPENAI_TIMEOUT_S` | `120` | Zeitgrenze je Anfrage in Sekunden (SDK-Standard 600) | [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md) |

### Prompts

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `SYSTEM_PROMPT`, `USER_PROMPT_TEMPLATE`, `CONTEXT_SEPARATOR` | Texte | Prompt der Generierung: die beiden Texte wörtlich wie in [Prompts](prompts.md) (ein Test vergleicht sie), `CONTEXT_SEPARATOR` (`"\n---\n"`) wie dort beschrieben | [ADR 0006](../adr/0006-nur-chunking-variiert.md) |
| `CLOSED_BOOK_SYSTEM_PROMPT`, `CLOSED_BOOK_USER_TEMPLATE` | Texte | Prompt der Closed-Book-Prüfung und von K0, wörtlich wie in [Prompts](prompts.md#closed-book-prompt-prüfung-und-k0) | [ADR 0040](../adr/0040-closed-book-pruefung.md) |

## RAGAS

Richter und Einstellungen sind für alle vier Metriken gleich und gepinnt ([ADR 0047](../adr/0047-ragas-als-triangulation.md));
Verfahren: [Evaluation](evaluation.md#triangulation), Dateien: [Datenformate](data-formats.md#ragas).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `RAGAS_JUDGE_MODEL` | `"gpt-6-sol"` | Richtermodell, nicht das Antwortmodell | [ADR 0047](../adr/0047-ragas-als-triangulation.md), [Spec](../superpowers/specs/2026-10-21-ragas-design.md) |
| `RAGAS_REASONING_EFFORT` | `"none"` | einzige Stufe, bei der die API eine Temperatur annimmt | [ADR 0033](../adr/0033-antwortmodell.md), [ADR 0047](../adr/0047-ragas-als-triangulation.md) |
| `RAGAS_TEMPERATURE` | `0.0` | Temperatur der Richteraufrufe (RAGAS 0.4.3 würde 1,0 senden, siehe [Werkzeuge](tooling.md#ragas-pins)) | [ADR 0047](../adr/0047-ragas-als-triangulation.md), [Spec](../superpowers/specs/2026-10-21-ragas-design.md) |
| `RAGAS_SEED` | `20261021` | fester `seed` jeder Richteranfrage (nur „best effort“); fest, nie getunt | [ADR 0047](../adr/0047-ragas-als-triangulation.md), [Spec](../superpowers/specs/2026-10-21-ragas-design.md) |
| `RAGAS_STRICTNESS` | `1` | Zahl der Fragen, die Response Relevancy je Antwort erzeugt; bei Temperatur 0 wiederholt jede weitere denselben Prompt | [ADR 0047](../adr/0047-ragas-als-triangulation.md), [Spec](../superpowers/specs/2026-10-21-ragas-design.md) |
| `RAGAS_METRICS` | `("faithfulness", "response_relevancy", "context_precision", "context_recall")` | die vier Metriken = Spalten von `ragas_scores.csv` (Context Precision und Recall mit Referenz) | [ADR 0047](../adr/0047-ragas-als-triangulation.md), [Spec](../superpowers/specs/2026-10-21-ragas-design.md) |
| `RAGAS_DECIMALS` | `6` | Nachkommastellen der Werte in `ragas_scores*.csv` | [ADR 0047](../adr/0047-ragas-als-triangulation.md), [Spec](../superpowers/specs/2026-10-21-ragas-design.md) |
| `RAGAS_RANGE_TOLERANCE` | `1e-9` | Rundungstoleranz an den Grenzen 0 und 1; ein Wert innerhalb wird auf die Grenze gesetzt, darüber hinaus bricht der Lauf ab | [ADR 0047, Nachtrag 29.11.2026](../adr/0047-ragas-als-triangulation.md#nachtrag-29112026-rundung-an-den-grenzen) |
| `RAGAS_SCORES_FILE` | `data/evaluation/ragas_scores.csv` | Ergebnisdatei des Hauptlaufs | [ADR 0047](../adr/0047-ragas-als-triangulation.md) |
| `RAGAS_REPEAT_FILE_NAME` | `"ragas_scores_repeat.csv"` | Name der Wiederholungsdatei neben der Ergebnisdatei (`--repeat`, nur Pilot-Sets) | [ADR 0047](../adr/0047-ragas-als-triangulation.md) |
| `RAGAS_JUDGE_PRICE_INPUT_PER_MTOK`, `RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK` | `2.0`, `10.0` | USD je 1 Mio. Ein- bzw. Ausgabe-Tokens des Richters (abgerufen 17.10.2026); Grundlage von `judge_cost_usd` | [ADR 0008](../adr/0008-kosten-als-variable.md), [ADR 0033](../adr/0033-antwortmodell.md) |
| `RAGAS_TIMEOUT_S` | `120` | Zeitgrenze je Anfrage in Sekunden | [ADR 0047](../adr/0047-ragas-als-triangulation.md) |
| `RAGAS_MAX_RETRIES` | `5` | Wiederholungen je Anfrage im SDK | [ADR 0047](../adr/0047-ragas-als-triangulation.md) |
| `RAGAS_CONCURRENCY` | `8` | gleichzeitige Bewertungsaufträge (eine Antwort mit einer Metrik) | [ADR 0047](../adr/0047-ragas-als-triangulation.md) |
| `RAGAS_JOURNAL_SUFFIX` | `"_journal.jsonl"` | Namensendung des Journals neben der Ergebnisdatei (`ragas_scores_journal.jsonl`) | [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md) |
| `RAGAS_JOURNAL_BATCH` | `8` | Antworten, die zusammen bewertet und journalisiert werden; ein Neustart verliert höchstens einen Block | [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md) |
| `RAGAS_DO_NOT_TRACK` | `True` | unterbindet das Senden der RAGAS-Telemetrie ([Umgebungsvariablen](tooling.md#umgebungsvariablen)) | [ADR 0047](../adr/0047-ragas-als-triangulation.md) |
| `RAGAS_MAX_TOKENS` | `4096` | `max_completion_tokens` eines Richteraufrufs; eine abgeschnittene Ausgabe ist ein Fehler | [ADR 0047](../adr/0047-ragas-als-triangulation.md) |
| `RAGAS_NAN_REASONS` | Text je Metrik | feste Begründung, wenn RAGAS 0.4.3 ein NaN ohne eigenen Grund liefert (Faithfulness, Context Recall, Context Precision; Response Relevancy hat keinen Eintrag) | [ADR 0047](../adr/0047-ragas-als-triangulation.md), [Spec](../superpowers/specs/2026-10-21-ragas-design.md) |

## Evaluation

Rubrik und Statistik: [Evaluation](evaluation.md). Die Dateinamen der Tabellen und Abbildungen
(`report_tables.TABLE_NAMES`, `report_figures.FIGURE_NAMES`, explorativ `explore_report.TABLE_NAMES`,
`explore_report.FIGURE_NAMES`) stehen nicht in `config.py`: Sie sind Namen von
Artefakten, keine Parameter des Experiments, und sind in [Datenformate](data-formats.md#auswertung-output)
beschrieben.

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `RUBRIC_CRITERIA` | `["correctness", "completeness", "groundedness", "no_hallucination", "clarity"]` | Rubrik-Kriterien = Spalten in `scores.csv` | [ADR 0013](../adr/0013-antwort-rubrik.md) |
| `CONTROL_CRITERIA` | `["correctness", "completeness", "no_hallucination", "clarity"]` | Kriterien, die K0 und C1–C3 teilen (ohne Quellenbezug) | [ADR 0041](../adr/0041-kontrolle-k0.md) |
| `RUBRIC_MAX_SCORE` | `2` | Höchstwert je Kriterium (Skala 0–2) | [ADR 0013](../adr/0013-antwort-rubrik.md) |
| `KEY_POINTS_MAX` | `4` | höchstens so viele Kernpunkte je Frage; Punkt 1 = Kernaussage | [ADR 0035](../adr/0035-regelbasierte-bewertung.md) |
| `RUBRIC_COMPLETENESS_PARTIAL` | `0.5` | Anteil enthaltener Kernpunkte für Vollständigkeit 1 | [ADR 0035](../adr/0035-regelbasierte-bewertung.md) |
| `RUBRIC_RULES_VERSION` | `"2026-10-20"` | Version der Regeln in `src/scoring_rules.py`; steht in jeder Zeile von `scoring_checks.csv` und im Einfrier-Eintrag (`catalogue_freeze.json`), danach gesperrt | [ADR 0035](../adr/0035-regelbasierte-bewertung.md), [ADR 0037](../adr/0037-praezisierte-pruefregeln-und-vorbefuellte-kernpunkte.md), [ADR 0043](../adr/0043-praezisierung-direct-und-teilantworten.md) |
| `SCORING_METHOD` | `"rules"` | Kennzeichen eines Scaffolds, das nur regelbasiert bewertet werden darf (`scoring` im `scaffold`-Eintrag) | [ADR 0036](../adr/0036-regelbasierte-bewertung-verpflichtend.md) |
| `RUBRIC_CHECK_QUESTIONS` | Englischer Wortlaut der acht Prüffragen (`declines` … `wordy`) | Wortlaut des Bewertungsformulars und der LLM-Gegenprobe ([Evaluation](evaluation.md#regelbasierte-bewertung)); früher in `app/scoring_page.py` | [ADR 0035](../adr/0035-regelbasierte-bewertung.md), [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `RUBRIC_CONTROL_QUESTIONS` | wie oben, `declines` und `hallucination` ohne Quellenbezug | Wortlaut für K0 | [ADR 0041](../adr/0041-kontrolle-k0.md) |
| `RUBRIC_POINT_HELP`, `RUBRIC_CHECK_HELP` | Text, Text je Prüffrage (`grounded`, `hallucination`, `direct`, `declines`) | Grenzfallregeln zu Kernpunkten und Prüffragen, im Formular und im Prompt der LLM-Gegenprobe | [ADR 0037](../adr/0037-praezisierte-pruefregeln-und-vorbefuellte-kernpunkte.md), [ADR 0043](../adr/0043-praezisierung-direct-und-teilantworten.md) |
| `SCORING_SEED` | `20261016` | Reihenfolge der verblindeten Antworten je Frage; fest, nie angepasst | [ADR 0032](../adr/0032-blinde-rubrik-bewertung.md) |
| `OUTPUT_DIR` | `output` | Ausgabe der Auswertung (Tabellen, Abbildungen, `analysis.json`) | [ADR 0044](../adr/0044-statistische-auswertung.md), [Spec](../superpowers/specs/2026-10-20-analysis-design.md) |
| `TABLES_DIR` | `output/tables` | Tabellen der Auswertung | [ADR 0044](../adr/0044-statistische-auswertung.md), [Spec](../superpowers/specs/2026-10-20-analysis-design.md) |
| `FIGURES_DIR` | `output/figures` | Abbildungen der Auswertung | [ADR 0044](../adr/0044-statistische-auswertung.md), [Spec](../superpowers/specs/2026-10-20-analysis-design.md) |
| `ANALYSIS_FILE` | `output/analysis.json` | Kennzahlen und Testergebnisse der Auswertung | [ADR 0044](../adr/0044-statistische-auswertung.md), [Spec](../superpowers/specs/2026-10-20-analysis-design.md) |
| `ANALYSIS_ALPHA` | `0.05` | Signifikanzniveau der konfirmatorischen Tests (Holm-korrigiert) | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `ANALYSIS_DIFF_DECIMALS` | `12` | Rundung der Differenzen im Wilcoxon-Test, damit gleiche Differenzen gebrochener Metriken trotz Gleitkommafehler eine Bindungsgruppe bilden | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `ANALYSIS_PRIMARY` | `{"recall": "R@5", "reciprocal_rank": "MRR", "total_score": "Gesamtwert"}` | konfirmatorische Metriken: Spalte → Anzeigename | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `ANALYSIS_RULE` | `"main"` | Relevanzregel der Retrieval-Metriken in der Auswertung | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `ANALYSIS_BOOTSTRAP_REPS` | `2000` | Wiederholungen des Bootstraps über die Fragen für die Intervalle der mittleren Differenzen | [ADR 0044](../adr/0044-statistische-auswertung.md#nachtrag-26102026-konfidenzintervalle-der-differenzen) |
| `ANALYSIS_CI_LEVEL` | `0.95` | Niveau dieser Perzentil-Intervalle | [ADR 0044](../adr/0044-statistische-auswertung.md#nachtrag-26102026-konfidenzintervalle-der-differenzen) |
| `ANALYSIS_SEED` | `20261026` | Seed dieses Bootstraps; vor dem Hauptlauf fest, nie getunt | [ADR 0044](../adr/0044-statistische-auswertung.md#nachtrag-26102026-konfidenzintervalle-der-differenzen) |
| `REPORT_DECIMALS` | `2` | Nachkommastellen von Werten, Kennzahlen, Teststatistiken und Effektstärken in den Tabellen | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `REPORT_P_DECIMALS` | `3` | Nachkommastellen der p-Werte; kleinere erscheinen als `<0,001` | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `REPRODUCE_SCORE_TOLERANCE` | `1.5e-6` | `scripts/reproduce.sh`: größte Abweichung eines Retrieval-Scores zwischen versionierter und neu erzeugter Datei, die angenommen wird (die Vektorsuche rundet die 6. Stelle auf anderer CPU anders); Ränge, Chunks und Relevanz müssen gleich sein | [Ergebnisse reproduzieren](../how-to/reproduce-the-results.md) |
| `REPORT_W_DECIMALS` | `3` | Nachkommastellen von Kendalls W in den Tabellen (wie im Text der Arbeit) | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `REPORT_COST_DECIMALS` | `5` | Nachkommastellen der Kosten (USD) in der Effizienztabelle | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `REPORT_CLASSES_LABEL_WIDTH_CM` | `2.3` | Breite der umbrechenden Gruppenspalte in `explore_classes.tex` (Gruppennamen deutsch, die Tabelle bleibt im Satzspiegel) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `BYTES_PER_MB` | `1000000` | Indexgröße in MB (dezimal) | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `JSON_DECIMALS` | `6` | Rundung der Gleitkommazahlen in `analysis.json` | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_WIDTH_CM`, `FIGURE_HEIGHT_CM` | `17.0`, `6.5` | Abbildungen in Endgröße (Breite des Satzspiegels; Standardhöhe, Panels und Heatmap wachsen mit ihren Zeilen) | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_FONT_SIZE` | `9` | Schriftgröße der Abbildungen | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_DPI` | `300` | Auflösung der Abbildungen | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_FONT_FILE` | `"arial282/Arial282-Regular.ttf"` | Arial unter `PAPERLAB_FONTS` ([Umgebungsvariablen](tooling.md#umgebungsvariablen)) oder `fonts/` von PaperLab (eine Schrift in der Arbeit, Prüfung `schrift`); fehlt sie, DejaVu Sans mit Hinweis | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_COLORS` | `C1` `#184F95`, `C2` `#B8461A`, `C3` `#11866A`, `K1` `#52514E`, `K0` `#8E8C87` | Farben der Strategien: Klassenfarben FigBlue und FigOrange, dritter Farbton auf Farbsehschwäche geprüft (alle Paare ΔE ≥ 10, geprüft mit dem Paletten-Validator des dataviz-Skills, Sitzung zu PR #87), Kontrollen grau | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_HATCHES`, `FIGURE_MARKERS` | Schraffur: `K1` `///`, `K0` `xxx`, C1–C3 ohne; Marker: `C1` `o`, `C2` `s`, `C3` `D`, `K1` `v` (hohl, `retrieval.pdf`), `K0` `^` | Farbe nie alleiniger Informationsträger | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_INK`, `FIGURE_MUTED`, `FIGURE_GRID` | `#0B0B0B`, `#52514E`, `#E4E3DF` | Text, Achsen, Gitterlinien | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_SEQUENTIAL` | `#F2F7FE` → `#CDE2FB` → `#184F95` | einfarbige Skala der Heatmaps (Hauptlauf, Stresstest) und der Zähltabelle | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_HISTOGRAM_BINS` | `20` | Klassen der Chunk-Längen-Histogramme | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_DISTRIBUTION_HEIGHT_CM` | `7.5` | Höhe von `answers_distribution.pdf` (cm) | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_HEATMAP_WIDTH_SHARE`, `FIGURE_HEATMAP_BASE_CM`, `FIGURE_HEATMAP_ROW_CM` | `0.6`, `2.5`, `0.42` | `heatmap.pdf`: Anteil der Satzspiegelbreite, Höhe außerhalb der Fragezeilen und je Frage (cm) | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_COMPOSITION_WIDTH_SHARE`, `FIGURE_COMPOSITION_BASE_CM`, `FIGURE_COMPOSITION_ROW_CM` | `0.75`, `2.5`, `0.9` | `catalogue_composition.pdf`: Anteil der Breite, Höhe außerhalb der Typzeilen und je Fragetyp (cm) | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_HISTOGRAM_BASE_CM`, `FIGURE_HISTOGRAM_PANEL_CM` | `2.2`, `2.6` | `chunk_lengths.pdf`: Höhe außerhalb der Panels und je Strategie-Panel (cm) | [ADR 0044](../adr/0044-statistische-auswertung.md) |
| `FIGURE_HISTOGRAM_HEADROOM` | `1.18` | y-Achse jedes Histogramm-Panels reicht bis zu diesem Vielfachen des höchsten Balkens, damit der Panel-Titel nie auf einem Balken sitzt | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_RETRIEVAL_METRICS` | `recall` „Recall@5“, `reciprocal_rank` „MRR“ | Panels von `retrieval.pdf` (Spalte → Titel) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_INTERVAL_CAP` | `4` | halbe Breite der Intervall-Enden in `retrieval.pdf` (pt) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_RETRIEVAL_X`, `FIGURE_RETRIEVAL_X_PAD` | `(0, 1, 2, 3.4)`, `(0.5, 0.7)` | x-Lage von C1, C2, C3 und K1 in `retrieval.pdf` (K1 abgesetzt) und Rand links/rechts | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_RETRIEVAL_MARKER`, `FIGURE_RETRIEVAL_LINE`, `FIGURE_RETRIEVAL_VALUE_OFFSET` | `7`, `1.2`, `(7, 0)` | Markergröße, Stärke von Intervall, Enden und hohlem K1-Rand (pt), Versatz des Werts rechts vom Marker (pt); Marker und Intervalle sind nicht beschnitten, ein Wert bei 1,0 bleibt ganz | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_MEAN_OFFSET` | `0.45` | Raute des Mittelwerts der Antwortverteilung rechts neben den Punkten (x-Einheiten) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_MEDIAN_OFFSET`, `FIGURE_MEDIAN_HALF_WIDTH`, `FIGURE_MEDIAN_WIDTH` | `-FIGURE_MEAN_OFFSET`, `0.07`, `2.0` | Medianstrich der Antwortverteilung: Mitte links neben den Punkten (x-Einheiten, Spiegel der Raute des Mittelwerts), halbe Länge (x-Einheiten), Stärke (pt); verdeckt keine Punktreihe | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_SCATTER_LEGEND_TEXTPAD`, `FIGURE_SCATTER_LEGEND_SPACING`, `FIGURE_SCATTER_LEGEND_BORDERPAD` | `1.0`, `1.6`, `0.8` | Größenlegende des Streudiagramms Retrieval–Antwort (Schriftgrößen): Abstand Marker–Text, Zeilenabstand, Innenrand; der größte Marker berührt seinen Text nicht | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_SCATTER_AREA` | `14` | Markerfläche je Frage im Streudiagramm Retrieval–Antwort (pt²); die Achsen reichen so weit, dass der größte Marker ganz bleibt | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_TOP_LABEL_PAD` | `6` | Abstand der oben stehenden Achsenbeschriftung („Konstruktionsklasse“) zu den Spaltennamen (pt) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_LINE_WIDTH` | `1.5` | Linienstärke der explorativen Linien- und Intervallabbildungen | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_MARKER_SIZE` | `5` | Markergröße derselben Abbildungen | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_CONTROL_DASH` | `(0, (4, 2))` | Strichmuster der Kontrolle K1 in explorativen Linienabbildungen | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_PANEL_HEIGHT_CM` | `6.0` | Höhe der zweiteiligen explorativen Abbildungen (Gleichwertigkeit, Gewinne/Verluste) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_KNOCKOUT` | `"white"` | Markerränder, Trennlinien der Balkensegmente und Ziffern auf farbigen Flächen | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_MARKER_EDGE_WIDTH` | `0.6` | Stärke des weißen Markerrands (pt) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_REFERENCE_WIDTH` | `0.8` | Stärke der gepunkteten Bezugslinien (k des Hauptlaufs, äußere TOST-Grenze; pt) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_REFERENCE_DASH` | `(0, (1, 2))` | Strichmuster dieser Bezugslinien | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_ZERO_WIDTH` | `0.6` | Stärke der Nulllinie der Gleichwertigkeitsabbildung (pt) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_REFERENCE_LABEL_OFFSET` | `(3, -2)` | Versatz der Beschriftung „k = 5 (Hauptlauf)“ vom oberen Ende ihrer Linie (pt) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_LOG_PAD` | `1.12` | Faktor, um den logarithmische x-Achsen über den ersten und letzten Wert hinausreichen | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_UNIT_TICK` | `0.2` | Schrittweite der y-Achse der Kennzahlen (0–1) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_AXIS_DECIMALS` | `1` | Nachkommastellen der Achsenbeschriftungen der explorativen Abbildungen | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_LEGEND_LOC`, `FIGURE_EXPLORE_LEGEND_COLUMNS` | `"lower right"`, `2` | Lage und Spalten der Legende der Linienabbildungen (Recall@k, Budget) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_DIFF_TICK` | `0.1` | Schrittweite der x-Achse der Gleichwertigkeitsabbildung (Punkte) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_MARGIN_LABEL_ROOM` | `0.15` | Platz unter dem letzten Paar für die Beschriftung der Grenzen (Zeilen) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_MARGIN_LABEL_GAP` | `(0.005, 0.05)` | diese Beschriftungen: Abstand zur Grenze (Punkte), Anhebung (Zeilen) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_FOREST_TOP_PAD` | `0.6` | Platz über dem ersten Paar der Gleichwertigkeitsabbildung (Zeilen) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_DIFF_MARKER` | `"o"` | Marker der mittleren Differenz | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_VALUE_LABEL_OFFSET` | `(0, 5)` | Versatz der Beschriftung (mittlere Differenz) über ihrem Marker (pt); die Intervallgrenzen stehen in der Tabelle | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_BAR_HEIGHT` | `0.62` | Balkenhöhe der Gewinne/Verluste-Abbildung (Zeilen) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_BAR_EDGE_WIDTH` | `1.0` | weiße Trennlinie zwischen ihren Segmenten (pt) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_ROW_PAD` | `0.5` | Platz über dem ersten und unter dem letzten Balken (Zeilen) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_MIN_LABELLED_COUNT` | `2` | Segmente mit weniger Fragen bleiben ohne Ziffer (zu schmal) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_EXPLORE_TOP_LEGEND_LOC`, `FIGURE_EXPLORE_TOP_LEGEND_PAD` | `"outside upper center"`, `0` | Legende über den Panels (Gewinne/Verluste, Mechanismus), bündig mit der Oberkante: kein weißer Streifen unter der Beschriftung (IU 6 pt, `paperlab check` „gleitobjekt“); der Abstand zu den Panel-Titeln ergibt das Layout (7 pt von der Unterkante der Legende bis zum Panel-Titel, gemessen am 30.11.2026 mit den Fensterausdehnungen von matplotlib) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_STRESS_HEAT_HEIGHT_CM` | `5.0` | Höhe der Heatmap des Stresstests (`explore_stress_heatmap`, je Generator ein Panel) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_STRESS_HEAT_STEP` | `0.1` | Farbskala der Heatmap: Spannweite der Werte, nach außen auf diesen Schritt gerundet (Punkte), damit die kleinen Unterschiede nahe der Decke sichtbar bleiben; die Farbleiste nennt sie | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_STRESS_CELL_GAP` | `1.5` | weißer Abstand zwischen den Zellen (pt) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_STRESS_CELL_DECIMALS` | `2` | Nachkommastellen des Werts in jeder Zelle | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_STRESS_COLORBAR` | `{"shrink": 0.8, "aspect": 15, "pad": 0.02}` | Maße der Farbleiste der Heatmap | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_STRESS_MARKER_EDGE` | `1.2` | Rand hohler Marker in den Differenz-Abbildungen (`diff_row` mit Füllung) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md), [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_STRESS_HEAT_TICK` | `0.2` | Schrittweite der Farbleiste der Stresstest-Heatmap (Punkte); Ziffernfarbe nach WCAG-Kontrast (`report_figures.digit_color`) statt fester Schwelle | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_DIFF_LIMIT` | `0.35` | eine x-Spanne ±0,35 Punkte für alle Paardifferenz-Abbildungen (Gleichwertigkeit, Stresstest, Rauschen, Richter, C3 tokengleich), damit sie direkt vergleichbar sind | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_DIFF_VALUE_HALO` | `2.5` | Kontur in Hintergrundfarbe hinter dem Wert einer mittleren Differenz (pt): keine Linie kreuzt eine Ziffer | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_DIFF_ROW_CM`, `FIGURE_DIFF_BASE_CM` | `0.42`, `2.0` | gruppierte Forest-Abbildungen: Höhe je Zeile, Höhe außerhalb der Zeilen (cm) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_DIFF_GROUP_GAP`, `FIGURE_DIFF_LABEL_ROOM` | `0.5`, `1.5` | Abstand zwischen zwei Gruppen, Raum unter der letzten Zeile für die Beschriftung der Grenzen (Zeilen) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_MODEL_DATE` | `-JJJJ-MM-TT` am Ende (regulärer Ausdruck) | Snapshot-Datum, das Abbildungen beim Modellnamen weglassen (`gpt-4o-mini`); Tabellen und Bildunterschriften nennen den Snapshot | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_EFFICIENCY_LIMIT`, `FIGURE_EFFICIENCY_TICK` | `0.3`, `0.1` | `explore_efficiency`: Token-Achse ±30 %, Schritt 10 % | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md#nachtrag-30112026-effizienz) |
| `FIGURE_RUN_STYLES` | `main` Tinte gefüllt `o`, `repeat-rate` Tinte hohl `o`, `repeat-gen` Grau gefüllt `s` | Kodierung der Läufe in `explore_noise` (Tinte und Grau, die Strategiefarben bleiben C1–C3 vorbehalten) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_RATER_STYLES` | `human` Tinte `D`, `judge1` Tinte hohl `o`, `judge2` Grau `s` | Kodierung der Bewerter in `explore_judge2` | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_JUDGE2_WIDTHS`, `FIGURE_K0_TICK` | `(3, 2)`, `0.2` | `explore_judge2`: Breitenverhältnis Strategiepaare zu RAG − K0, Schrittweite der x-Achse RAG − K0 (Punkte) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md) |
| `FIGURE_STRESS_NO_LINE` | `"none"` | Legendeneinträge nur mit Marker | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `FIGURE_SIMILARITY_RELEVANT_MARKER` | `"o"` | `explore_similarity`: Marker eines relevanten Chunks (offener Kreis) | [ADR 0052, Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle) |
| `FIGURE_SIMILARITY_LEGEND_LOC` | `"upper right"` | `explore_similarity`: Lage der Legende im letzten Panel | [ADR 0052, Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle) |
| `FIGURE_SIMILARITY_TICK` | `0.1` | `explore_similarity`: Abstand der Teilstriche der y-Achse (eine Nachkommastelle) | [ADR 0052, Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle) |
| `FIGURE_CLASSES_HEAT_LIMIT` | `0.4` | symmetrische Grenzen der Farbskala der Klassen-Heatmap (Punkte); größere Werte erreichen die Endfarbe, die Zahl bleibt exakt | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `FIGURE_CLASSES_HEAT_MIDDLE` | `FIGURE_GRID` | Farbe bei 0 (Grau), damit eine fehlende Zelle weiß bleibt | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `FIGURE_CLASSES_*` (übrige) | siehe `src/config.py` | Höhen je Zeile, Abstände, Marker, Legende, Nachkommastellen und Farbbalken der beiden Klassen-Abbildungen | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |

## Explorative Auswertung und Stresstest

Alles hier ist explorativ und lässt die Werte oben unberührt (`TOP_K`, `LLM_MODEL`, Prompt, Dateien des Hauptlaufs);
[ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md). Verfahren:
[Evaluation](evaluation.md#explorative-auswertung), Dateien:
[Datenformate](data-formats.md#explorative-auswertung-outputexplore).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `EXPLORE_DIR` | `data/explore` | je Bedingung des Stresstests ein Set-Ordner `data/explore/<Bedingung>/` | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_OUTPUT_DIR` | `output/explore` | explorative Tabellen, Abbildungen und `explore.json`, getrennt von den Ausgaben von `analyse.py` | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_FILE` | `output/explore/explore.json` | Ergebnisse von `explore.py` (Schlüssel der obersten Ebene `reanalysis`, `stress`, `classes`, `robustness`, `robust_runs`; [Format](data-formats.md#explorative-auswertung-outputexplore)); bei `--out DIR` derselbe Name in `DIR` | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_KS` | `(1, 2, 3, 5, 8, 10, 15, 20)` | k der Retrieval-Kurven (Recall, Hit, MRR, nDCG); enthält `TOP_K` | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_TOKEN_BUDGETS` | `(500, 1000, 2000, 4000)` | Kontextbudgets in Tokens (`src/tokens.py`) für Recall bei festem Budget | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_TOST_MARGINS` | `(0.2, 0.25)` | Äquivalenzgrenzen des TOST in Punkten (Skala 0–2), nachträglich gewählt | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_TOST_LEVEL` | `0.90` | Niveau des Bootstrap-Intervalls des TOST (zwei einseitige Tests bei `ANALYSIS_ALPHA`) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_POWER` | `0.80` | Teststärke der Sensitivitätsanalyse (kleinster nachweisbarer Unterschied) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_CASES` | `8` | Zahl der Fallbeispiele (Fragen mit der größten Spannweite des Gesamtwerts über C1–C3) in `explore_cases` | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_SIMILARITY_PAIR` | `("C1", "C3")` | Strategien der Ähnlichkeitskurve `explore_similarity`: je Strategie die Frage, bei der ihr reziproker Rang@`TOP_K` den der anderen am weitesten übertrifft (Regel, bei Gleichstand die kleinere ID) | [ADR 0052, Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle) |
| `EXPLORE_SIMILARITY_DEPTH` | `40` | Zahl der Ränge, deren Kosinus-Ähnlichkeit `explore_similarity` je Frage und Strategie zeigt | [ADR 0052, Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle) |
| `EXPLORE_THRESHOLD_MANY` | `2 * TOP_K` | `explore_threshold`: ab mehr als so vielen Chunks über der festen Schwelle zählt eine Frage als „mehr als“ | [ADR 0052, Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle) |
| `EXPLORE_PARAM_DECIMALS` | `2` | Nachkommastellen von Äquivalenzgrenzen, Teststärke und α in den explorativen Tabellen | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_MARGIN_DECIMALS` | `3` | Nachkommastellen der kleinsten noch haltbaren Äquivalenzgrenze; nach unten abgerundet, damit die angezeigte Grenze nie enger ist als das gedruckte Intervall erlaubt | [ADR 0052, Nachtrag „Robustheit“](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-robustheit-der-explorativen-auswertung) |
| `EXPLORE_PCT_DECIMALS` | `0` | Nachkommastellen von Anteilen in Prozent (Effizienz: „−16 %“) | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md#nachtrag-30112026-effizienz) |
| `EXPLORE_EFFICIENCY_PAIRS`, `EXPLORE_EFFICIENCY_SET` | `(("C3", "C1"), ("C3", "C2"), ("C1", "C2"))`, `"hybrid"` | Paare a − b der Effizienz (die sparende Strategie zuerst) und der Bewertungssatz ihrer Qualität | [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md#nachtrag-30112026-effizienz) |
| `EXPLORE_LEVEL_DECIMALS` | `0` | Nachkommastellen des TOST-Niveaus in Prozent („90-%-Intervall“) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_TOP_KS` | `(1, 3)` | neue k des Stresstests, Präfixe der Top-5-Rangliste des Hauptlaufs | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_WEAK_MODEL` | `"gpt-4o-mini-2024-07-18"` | schwacher Generator: datierter Snapshot, kein Reasoning-Modell (kein `reasoning_effort`), Temperatur `LLM_TEMPERATURE`, `max_completion_tokens` `LLM_MAX_TOKENS` | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_WEAK_MODEL_FALLBACK` | `"gpt-4.1-mini-2025-04-14"` | vorab festgelegtes Ersatzmodell, nur wenn die API das schwache Modell nicht listet | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_WEAK_PRICE_INPUT_PER_MTOK`, `STRESS_WEAK_PRICE_OUTPUT_PER_MTOK` | `0.15`, `0.60` | USD je 1 Mio. Ein- bzw. Ausgabe-Tokens des schwachen Modells (OpenAI-Preisseite, abgerufen 29.11.2026) | [ADR 0008](../adr/0008-kosten-als-variable.md), [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_WEAK_FALLBACK_PRICE_INPUT_PER_MTOK`, `STRESS_WEAK_FALLBACK_PRICE_OUTPUT_PER_MTOK` | `0.40`, `1.60` | dasselbe für das Ersatzmodell (gleiche Seite, gleiches Datum) | [ADR 0008](../adr/0008-kosten-als-variable.md), [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_SEED` | `20261129` | `seed` jeder Anfrage an das schwache Modell (nur „best effort“); fest, nie getunt | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_COST_MARGIN` | `1.25` | Aufschlag auf jede Kostenschätzung des Stresstests, die der Vorabprüfung (`explore.py --mode preflight`) und die Neuschätzung vor jeder Generierung und jedem Richter-Schritt (`generate`, `rate`, `ragas`): deckt, was die Schätzungen nur im Mittel erfassen (Streuung der Prompt- und Antwortlängen, Länge der Begründungen des Richters; vor der Erzeugung zudem längere Antworten des schwachen Modells) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_BUDGET_USD` | `30.0` | Ausgabengrenze des Stresstests in USD: die Vorabprüfung vergleicht ihre Schätzung damit (`over_budget` in `preflight.json`; darüber verweigern `prepare` und die bezahlten Schritte); vor jeder Generierung prüft `generate` die Generierungszeile der Schätzung (`explore_sets.generation_estimate`); vor jeder Ausgabe für den Richter (`explore.py --mode rate` und `ragas`) wird aus den tatsächlichen Antworten des Sets neu geschätzt (`explore_sets.rater_estimate`, `ragas_estimate`); Schätzung × `STRESS_COST_MARGIN` plus die `cost_usd` aller Einträge der Sets und die bezahlten Antworten jedes Journals ohne deckenden Eintrag (abgebrochener Lauf) muss darunter bleiben, sonst bricht der Schritt vor dem ersten bezahlten Aufruf ab | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_DROP_ORDER` | `("mini-k3", "luna-k3", "mini-k1")` | Geplante Reihenfolge, in der Bedingungen bei zu knappem Budget verworfen werden: `explore.py --mode preflight --drop N` verwirft die ersten N, schätzt den Rest neu und hält sie in `preflight.json` fest (`dropped`); nie `luna-k1`, `mini-k5` oder eine neu bewertete Zelle k = 5 (`luna-k5`, `main-k5`), die die Kernvergleiche tragen | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_DROPPED_NOTE` | `"nicht durchgeführt (Budget)"` | Vermerk der Auswertung und der Verweigerungen für eine verworfene Bedingung | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_SUPERSEDED_DIR_NAME` | `"superseded"` | Ordner unter `data/explore/` für beiseitegelegte, veraltete Sets (z. B. mit einem älteren Modellstand erzeugt): die Auswertung liest sie nicht, ihre Kosten zählen weiter zu den bisherigen Ausgaben; ein woandershin verschobenes Set zählt nicht mehr | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_MAIN_K5_CONDITION` | `"main-k5"` | Name des Sets, das die Zelle `gpt-6-luna`, k = 5 neu bewertet: nur wenn die Vorabprüfung einen seit dem Hauptlauf geänderten Richter findet (`rerate_main_k5`); bytegleiche Kopien der Antworten C1–C3 und K0 des Hauptlaufs, bewertet vom jetzigen Richter (LLM-Bewerter, K0 und alle vier RAGAS-Metriken) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_PREFLIGHT_FILE` | `data/explore/preflight.json` | Ergebnis der Vorabprüfung (schwaches Modell bzw. Ersatzmodell, Modellwechsel, Kostenschätzung, Zeitpunkt); `explore.py --mode generate` verweigert ohne diese Datei und nimmt das schwache Modell aus ihr, `--mode preflight` schreibt sie in den Ordner von `--sets` | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_RAGAS_ANSWER_METRICS` | `("faithfulness", "response_relevancy")` | RAGAS-Metriken jeder neuen Bedingung | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_RAGAS_CONTEXT_METRICS` | `("context_precision", "context_recall")` | RAGAS-Metriken, die nur vom Retrieval abhängen: einmal je neuem k (Bedingungen mit `LLM_MODEL`) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `STRESS_RAGAS_NOT_MEASURED` | `"nicht gemessen (ADR 0052)"` | Grund einer leeren Zelle in der `ragas_scores.csv` eines Sets für eine Metrik, die die Bedingung nicht misst (in `nan_reasons` als `<Metrik>: <Grund>`) | [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md) |
| `EXPLORE_BUDGET_RULES` | `("whole", "truncate")` | Regeln des Recalls bei Kontextbudget: ganze Chunks bzw. letzter Chunk auf das Restbudget gekürzt | [Nachtrag 30.11.2026 (Robustheit)](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-robustheit-der-explorativen-auswertung) |
| `EXPLORE_BUDGET_FIGURE_RULE` | `"truncate"` | Regel, die `explore_budget.pdf` zeigt | [Nachtrag 30.11.2026 (Robustheit)](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-robustheit-der-explorativen-auswertung) |
| `EXPLORE_CLASS_DIMENSIONS` | `("type", "difficulty")` | Gliederungen der Fragegruppen (`--mode classes`) | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `EXPLORE_CLASS_COMPARISONS` | `(("C3", "C1"), ("C3", "C2"))` | Vergleiche a − b der Klassenanalyse | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `EXPLORE_CLASS_PERMUTATIONS` | `10000` | Permutationen der Gruppenetiketten im globalen Test | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `EXPLORE_CLASS_SEED` | `20261130` | Seed dieser Permutationen, nie angepasst | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `EXPLORE_CLASS_RECALL_KS` | `(1, 3, 5)` | k des Recalls je Gruppe (Präfixe der Rangliste) | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `EXPLORE_CLASS_TOKEN_KS` | `(1, 5)` | k der Tokensumme der ersten Chunks je Gruppe | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `EXPLORE_CLASS_JUDGE_DECIMALS` | `3` | Nachkommastellen des Bewertereffekts in der Anmerkung von `explore_classes.tex` | [ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse) |
| `ROBUST_DIR` | `data/explore/robust` | Ordner der Robustheitsläufe; nur sie zählen für ihr Budget | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `ROBUST_BUDGET_USD` | `9.0` | Ausgabengrenze der Robustheitsläufe (Aufschlag `STRESS_COST_MARGIN`) | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `ROBUST_PREFLIGHT_FILE`, `ROBUST_LEDGER_FILE_NAME` | `data/explore/robust/preflight.json`, `"spending.jsonl"` | Vorabprüfung; Ausgaben-Protokoll (nur angehängt) | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `ROBUST_RUNS`, `ROBUST_DROP_ORDER` | siehe `src/config.py` | die fünf Läufe (Art, Strategien, Generator, Richter, Kontext); Reihenfolge beim Weglassen | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `ROBUST_EMBED_RUN` | `"embed-small"` | Ordner der Embedding-Prüfung | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `ROBUST_CONTEXT_MAIN`, `ROBUST_CONTEXT_C3TOK`, `ROBUST_MAIN_RUN`, `ROBUST_NOISE_COMPARISONS`, `ROBUST_EMBED_METRICS` | siehe `src/config.py` | Kontextarten, Vergleiche des Rauschbands, Metriken von E | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `JUDGE2_MODEL` | `"gpt-4.1-2025-04-14"` | zweiter Richter | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `JUDGE2_PRICE_INPUT_PER_MTOK`, `JUDGE2_PRICE_OUTPUT_PER_MTOK` | `2.0`, `8.0` | Preise des zweiten Richters (am Tag des Laufs prüfen) | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `EMBED_SMALL_MODEL`, `EMBED_SMALL_DIMENSIONS`, `EMBED_SMALL_PRICE_PER_MTOK`, `EMBED_SMALL_JOURNAL_FILE_NAME` | `"text-embedding-3-small"`, `1536`, `0.02`, `"embedding_journal.jsonl"` | kleines Embedding-Modell der Prüfung E | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `C3TOK_STRATEGY`, `C3TOK_REFERENCE`, `C3TOK_MAX_K`, `C3TOK_CONTEXT_FILE_NAME` | `"C3"`, `"C1"`, `max(EXPLORE_KS)`, `"c3tok_context.csv"` | C3 tokengleich: Strategie, Bezug, Obergrenze von k je Frage, Kontextdatei | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `REASK_LIMIT` | `2` | höchstens so viele bezahlte Antworten je Element: die erste und eine Neu-Anfrage einer unbrauchbaren | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |
| `UNUSABLE_SHOWN_CHARS` | `80` | Zeichen einer unbrauchbaren Antwort in der Abbruchmeldung | [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md) |

## Korpusauswahl

Einmalige Diagnose, kein Teil des Experiments; Verfahren: [Korpusauswahl](corpus-selection.md).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `CORPUS_PROBE_DIR` | `data/corpus_probe` | Kandidaten, Seitenstatistik, Ergebnisse, klassifizierte Fehltreffer, Wertung | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_SEED` | `20261018` | Reihenfolge der Kandidatensätze je Seite; fest, nie angepasst | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_PER_PAGE` | `12` | höchstens so viele Proben je Seite | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_SPAN_CHARS` | `(2, 40)` | Länge eines maskierbaren Inline-Code-Ausdrucks (Zeichen) | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_SENTENCE_CHARS` | `(40, 400)` | Länge eines verwendbaren Prosasatzes (Zeichen) | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_CONTEXT_CHARS` | `6000` | Abschnittstext im Open-Book-Lauf (Zeichen) | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_WORKERS` | `8` | parallele API-Anfragen | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_GUESS_CHARS` | `120` | gespeicherter Anfang der Closed-Book-Antwort in `misses/<name>.json` | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_WEIGHTS` | Unbekanntheit 35, Sauberkeit 15, Struktur 15, Qualität 15, Stabilität 10, Passung 10 | vorab festgelegte Gewichte der Wertung (Stufen 0–4 in `summarise.py`) | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_SENSITIVITY` | fünf Gewichtungen | Rangfolge je Gewichtung als Sensitivität | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_MIN_TOKENS` | `80000` | untere Größengrenze (Ausschlusskriterium 5) für die Sensitivität | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_TOP` | `5` | Kandidaten je Gewichtung in `summary.json` | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_PROBE_AI_RATING`, `CORPUS_PROBE_FEW_STARS` | `low` 4 … `high` 1; `100` | Stufe „Passung“ nach KI-Textanteil, minus 1 unter 100 GitHub-Sternen | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_QUESTIONS_PER_CORPUS` | `20` | Closed-Book-Diagnosefragen je Korpus, eine je gezogenem Abschnitt | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_QUESTIONS_MIN_WORDS` | `60` | Prosawörter (ab 3 Buchstaben, außerhalb von Code), die ein gezogener Abschnitt braucht | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_QUESTIONS_PER_PAGE` | `2` | höchstens so viele gezogene Abschnitte je Seite | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_QUESTIONS_SECTION_CHARS` | `5000` | Abschnittstext für Fragenschreiber und Open-Book-Lauf (Zeichen) | [ADR 0038](../adr/0038-korpus-e2e.md) |
| `CORPUS_QUESTIONS_JUDGE_SEEDS` | `{1: 7, 2: 8}` | Reihenfolge der verblindeten Antworten je Urteilslauf (1: fünf Korpora, 2: Angular) | [ADR 0038](../adr/0038-korpus-e2e.md) |

## Zweitbewertung

[ADR 0046](../adr/0046-zweitbewertung.md); Verfahren: [Evaluation](evaluation.md#zweitbewertung), Dateien:
[Datenformate](data-formats.md#zweitbewertung). Ersatzverfahren (`INTRA_RATER_*`, `LLM_RATER_*`): [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst).

| Schlüssel | Wert/Typ | Bedeutung | Entscheidung |
|---|---|---|---|
| `AGREEMENT_BOOTSTRAP_REPS` | `2000` | Bootstrap-Wiederholungen über Fragen für die Intervalle | [ADR 0046](../adr/0046-zweitbewertung.md), [Spec](../superpowers/specs/2026-10-22-second-rater-design.md) |
| `AGREEMENT_CI_LEVEL` | `0.95` | Niveau des Perzentil-Intervalls | [ADR 0046](../adr/0046-zweitbewertung.md) |
| `AGREEMENT_SEED` | `20261022` | Seed des Bootstraps; fest, nie getunt | [ADR 0046](../adr/0046-zweitbewertung.md), [Spec](../superpowers/specs/2026-10-22-second-rater-design.md) |
| `SECOND_RATER_QUESTIONS` | `12` | gezogene Fragen im Hauptkatalog (× C1–C3 = 36 Antworten) | [ADR 0046](../adr/0046-zweitbewertung.md) |
| `SECOND_RATER_DISAGREEMENTS_FILE_NAME` | `"second_rater_disagreements.csv"` | Abweichungsliste in `output/` | [ADR 0046](../adr/0046-zweitbewertung.md), [Spec](../superpowers/specs/2026-10-22-second-rater-design.md) |
| `SECOND_RATER_SEED` | `20261022` | Seed der geschichteten Ziehung; fest, nie getunt | [ADR 0046](../adr/0046-zweitbewertung.md) |
| `SECOND_RATER_MAX_DRAWS` | `100000` | Versuche, bis eine Ziehung beide Schichtungen trifft; sonst Abbruch | [ADR 0046](../adr/0046-zweitbewertung.md) |
| `SECOND_RATER_PSEUDONYM` | `"R2"` | einziger Name der zweiten Person in Dateien, Einträgen und Ausgaben | [ADR 0046, Nachtrag 22.10.2026 (Datenschutz)](../adr/0046-zweitbewertung.md#nachtrag-22102026-datenschutz-der-zweiten-person) |
| `SECOND_RATER_DIR_NAME`, `SECOND_RATER_DIR` | `"second_rater"`, `data/evaluation/second_rater` | Ordner des R2-Satzes (im Pilot-Set `DIR/second_rater`) | [ADR 0046](../adr/0046-zweitbewertung.md) |
| `SECOND_RATER_SAMPLE_FILE` | `data/evaluation/second_rater_sample.csv` | gezogene Fragen | [ADR 0046](../adr/0046-zweitbewertung.md) |
| `HYBRID_EXTRA_QUESTIONS` | `12` | Zusatzfragen, die Jonas neben der Stichprobe bewertet, geschichtet gezogen aus den übrigen Fragen | [ADR 0051](../adr/0051-hybride-bewertung.md) |
| `HYBRID_SEED` | `20261126` | Seed dieser Ziehung | [ADR 0051](../adr/0051-hybride-bewertung.md) |
| `HYBRID_EXTRA_SAMPLE_FILE` | `data/evaluation/hybrid_extra_sample.csv` | gezogene Zusatzfragen | [ADR 0051](../adr/0051-hybride-bewertung.md) |
| `SECOND_RATER_ENV` | `"SCORING_RATER"` | Umgebungsvariable für den R2- und den Wiederholungsmodus der App; nur die Werte `R2` und `R1W` erlaubt, sonst Abbruch ([Umgebungsvariablen](tooling.md#umgebungsvariablen)) | [ADR 0046](../adr/0046-zweitbewertung.md), [Spec](../superpowers/specs/2026-10-22-second-rater-design.md) |
| `INTRA_RATER_PSEUDONYM` | `"R1W"` | Name der Wiederholungsbewertung in Dateien und Einträgen; auch der Wert von `SCORING_RATER` für ihre App | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `INTRA_RATER_DIR_NAME`, `INTRA_RATER_DIR` | `"intra_rater"`, `data/evaluation/intra_rater` | Ordner des Wiederholungssatzes (im Pilot-Set `DIR/intra_rater`) | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `INTRA_RATER_MIN_DAYS` | `14` | Tage zwischen `--mode mark` und `--mode repeat` | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `INTRA_RATER_SEED` | `20261117` | Seed der Neumischung (Fragenreihenfolge, Buchstaben); fest, nie getunt | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `INTRA_RATER_KEY_FILE_NAME` | `"intra_rater_key.csv"` | Schlüsseldatei neuer Code → ursprünglicher Code; nur die Auswertung liest sie | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `INTRA_RATER_DISAGREEMENTS_FILE_NAME` | `"intra_rater_disagreements.csv"` | Abweichungsliste der Wiederholung in `output/` | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_MODEL` | `RAGAS_JUDGE_MODEL` | Modell der LLM-Gegenprobe (der RAGAS-Richter, nicht das Antwortmodell); Preise `RAGAS_JUDGE_PRICE_*` | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_REASONING_EFFORT` | `"none"` | einzige Stufe, bei der die API eine Temperatur annimmt ([ADR 0033](../adr/0033-antwortmodell.md)) | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_TEMPERATURE` | `0.0` | Temperatur der LLM-Gegenprobe | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_SEED` | `20261117` | Sampling-Seed (bestmöglich deterministisch); fest, nie getunt | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_MAX_TOKENS` | `1024` | `max_completion_tokens` je Antwort; eine abgeschnittene Ausgabe beendet den Lauf | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_SCOPE` | `"all"` | `all` = alle Antworten C1–C3, `sample` = nur die Fragen der Ziehung | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_DIR_NAME`, `LLM_RATER_DIR` | `"llm_rater"`, `data/evaluation/llm_rater` | Ordner ihrer Prüfungen und ihres Bogens (im Pilot-Set `DIR/llm_rater`) | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_SCORES_FILE` | `data/evaluation/llm_rater/scores.csv` | Werte nur des Sprachmodells über alle Antworten C1–C3 (`hybrid.py --mode summarise`; im Pilot-Set `DIR/llm_rater/scores.csv`), für Sensitivitätsanalyse und K0-Vergleich | [ADR 0051](../adr/0051-hybride-bewertung.md) |
| `LLM_RATER_JOURNAL_FILE_NAME` | `"llm_rater_journal.jsonl"` | Journal der Rohantworten in diesem Ordner | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst), [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md) |
| `LLM_RATER_CONTROL_JOURNAL_FILE_NAME` | `"llm_rater_control_journal.jsonl"` | Journal der Rohantworten der Gegenprobe über K0 (`llm_rater.py --control`) in `llm_rater/` | [ADR 0051](../adr/0051-hybride-bewertung.md), [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md) |
| `LLM_RATER_CONTROL_SYSTEM_PROMPT` | Text | System-Prompt der Gegenprobe über K0: ohne Auszüge, ohne `grounded`, Wortlaut `RUBRIC_CONTROL_QUESTIONS` | [ADR 0051](../adr/0051-hybride-bewertung.md) |
| `LLM_RATER_CONTROL_USER_TEMPLATE` | Text | Nutzernachricht der Gegenprobe über K0 (wie `LLM_RATER_USER_TEMPLATE`, aber ohne Abschnitt `## Excerpts`) | [ADR 0051](../adr/0051-hybride-bewertung.md) |
| `LLM_RATER_SCHEMA_NAME` | `"rubric_checks"` | Name des strikten JSON-Schemas der Antwort | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_DISAGREEMENTS_FILE_NAME` | `"llm_rater_disagreements.csv"` | Abweichungsliste der Gegenprobe in `output/` | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
| `LLM_RATER_SYSTEM_PROMPT`, `LLM_RATER_USER_TEMPLATE`, `LLM_RATER_POINT_TEMPLATE`, `LLM_RATER_EXCERPT_TEMPLATE` | Texte | Prompt der Gegenprobe, der System-Prompt aus `RUBRIC_*` zusammengesetzt; Wortlaut: [Prompts](prompts.md#prompt-der-llm-gegenprobe) | [ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst) |
