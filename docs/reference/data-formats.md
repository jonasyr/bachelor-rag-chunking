# Datenartefakte und Formate

*[Doku-Index](../README.md) · Referenz · Verwandt: [Konfiguration](configuration.md), [Evaluation](evaluation.md), [Experiment-Protokoll](experiment-record.md)*

Dateinamen und Pfade kommen aus [`src/config.py`](../../src/config.py) ([Konfiguration](configuration.md)); welche
Dateien versioniert sind und wo jedes Format steht: [Versioniert und ignoriert](#versioniert-und-ignoriert).

Herkunft der Beispiele: Korpus-Beispiele und der `embed.py`-Eintrag sind echte Datensätze auf `ef977f4`
([Korpus](corpus.md)); der `retrieve.py`-Eintrag und die Zeile von `ragas_scores.csv` sind echt und stammen aus dem
Pilot-Set `e2e` ([Pilot-Sets](#pilot-sets)), der `generate.py`-Eintrag ist der des Hauptlaufs vom 16.11.2026.
Katalog- und übrige Ergebnisbeispiele nutzen echte e2e-IDs aus `sections.jsonl` mit Platzhaltern (`…`) für Texte;
ihre Zahlen zeigen nur die Form (Ergebnisse des Hauptlaufs: [Plan](../plan.md#stand)). Texte gekürzt (`...`),
Prüfsummen und Commits gekürzt (`…`); JSON-Zeilen kompakt dargestellt (die Dateien haben ein Leerzeichen nach `:` und
`,`).

## Konventionen

- CSV: UTF-8, Zeilenende LF, immer mit Kopfzeile, Anführungszeichen nur wo nötig (Python-Modul `csv`).
  `atomic_csv.write_csv` schreibt über eine temporäre Datei im selben Ordner und ersetzt die alte in einem Schritt.
- JSONL: ein JSON-Objekt je Zeile, UTF-8 ohne ASCII-Escapes. Laufprotokolle werden nur angehängt (einzige Ausnahme:
  ein erneuter Export der Zweitbewertung beginnt `second_rater/runs.jsonl` neu, [Zweitbewertung](#zweitbewertung)).

## Korpus

**`docs/corpus_snapshot.txt`** (geschrieben von `snapshot.py`): Kopfzeilen `schlüssel: wert`, eine Leerzeile, dann je
Datei `SHA-256  pfad` (zwei Leerzeichen; Pfad relativ zum Dokumentationsordner `docs/` des e2e-Repositorys,
`config.CORPUS_ROOT`; sortiert; Seiten und die beiden mitkopierten Dateien `docs.json` und
`snippets/model-provider.jsx`). Eine vorhandene Datei schreibt `snapshot.py` nie neu: es prüft Commit und Prüfsummen
gegen sie und bricht bei einer Abweichung ab.

```text
repository: https://github.com/tester-army/e2e.git
commit: ef977f4856da009cac26d78d2e9bb14e5991ee41
commit_date: 2026-10-17T16:12:13+02:00
snapshot_date: 2026-10-18
root: docs
files: 62

2b64177a…f8671c8  agent-steps.mdx
```

**`data/raw/e2e_docs_snapshot/`** (`config.DATA_RAW`, geschrieben von `snapshot.py`): die Seiten (`*.mdx`) und die
beiden mitkopierten Dateien mit denselben relativen Pfaden wie unter `docs/` im e2e-Repository; `snapshot.py` leert
den Ordner vorher (bis auf Dateien, die mit `.` beginnen, z. B. `.gitkeep`). Versioniert und byte-gleich zu
`docs/corpus_snapshot.txt`; kein pre-commit-Hook verändert ihn ([ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)).

**`docs/corpus_manifest.csv`** (geschrieben von `preprocess.py`): Spalten und Beispielzeilen in
[Korpus](corpus.md#korpusmanifest-corpus_manifestcsv).

**`documents.jsonl`** (`area` = Gruppe der Navigation, [Korpus](corpus.md#bereiche); `text` nach `ingest.py` das
rohe MDX, nach `preprocess.py` das umgewandelte Markdown)
```json
{"doc_id":"D031","path":"migrate/detox.mdx","title":"From Detox","area":"Migrate","text":"# From Detox\n\nUse your existing app build and testIDs with s...","tokens":2409}
```

- `doc_id` = Position der Seite in der nach Pfad sortierten Seitenliste (`D001` = `agent-steps.mdx`, `D002` =
  `agents.mdx`, …). Jede Änderung der Seitenmenge nummeriert die folgenden Seiten um; Annotationen eines anderen
  Korpusstands werden dann über Pfad und Anker umgeschrieben, nie von Hand (einziger Fall bisher, auf dem Vue-Korpus:
  [Experiment-Protokoll Vue](experiment-record-vue.md#korpuserweiterung-14102026-prüfungen)).
- `preprocess.py` schreibt `documents.jsonl` an Ort und Stelle neu und bricht ab, wenn die Datei schon umgewandelt
  ist; vor einem zweiten Lauf erst `ingest.py` ausführen.

**`sections.jsonl`** (ein Eintrag je H1–H3-Abschnitt; Spanne in Tokens des bereinigten `text`, Ende exklusiv; ein
Abschnitt reicht bis zur nächsten Überschrift gleicher oder höherer Ebene; [ADR 0019](../adr/0019-korpus-ausschnitt.md),
Anker nach [ADR 0042](../adr/0042-mdx-umwandlung.md))
```json
{"section_id":"D013#let-the-agent-use-the-app","doc_id":"D013","anchor":"let-the-agent-use-the-app","title":"Let the agent use the app","level":2,"start_token":639,"end_token":710}
```

`chunking.py` bricht ab, wenn `sections.jsonl` nicht zum Text in `documents.jsonl` passt (etwa nach `ingest.py` ohne
anschließendes `preprocess.py`).

## Chunks

**`chunks_c1.jsonl`** (analog `chunks_c2.jsonl`, `chunks_c3.jsonl`)
```json
{"chunk_id":"C1_D001_0001","doc_id":"D001","strategy":"fixed_500_no_overlap","text":"...","start_token":0,"end_token":500}
```

- `chunk_id` = `{Strategie}_{doc_id}_{laufende Nummer, vierstellig}`; `strategy` = Wert aus `config.STRATEGY_IDS`.
- `text` ist genau der Ausschnitt `[start_token, end_token)` des Dokumenttexts.
- `start_token`/`end_token` von Chunks und Abschnitten zählen beide über `src/tokens.py` (`cl100k_base`) und sind
  daher direkt vergleichbar ([ADR 0019](../adr/0019-korpus-ausschnitt.md), [ADR 0021](../adr/0021-c3-grenzen.md)).

**`chunks_k1.jsonl`** (Kontrolle K1, [ADR 0026](../adr/0026-c3-vergleichbarkeit.md)): gleiches Schema, `chunk_id`
`K1_…`, `strategy` aus `config.CONTROL_STRATEGIES` (`fixed_<K1_CHUNK_SIZE>_no_overlap`).

## Vektoren

**`embeddings_c1.npz`** (analog c2/c3 und `embeddings_k1.npz`; `data/processed/`;
[ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md); versioniert, [ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)): Arrays `model` (Embedding-Modell), `ids` (Chunk-IDs in
Dateireihenfolge), `texts` (Chunk-Texte), `vectors` (float32, n × `EMBEDDING_DIMENSIONS`). Wiederverwendet nur, wenn
Modell, IDs und Texte unverändert sind; sonst bricht der Lauf ab, bis die Datei bewusst gelöscht wird.

**`query_embeddings.npz`** (`data/evaluation/` bzw. je Pilot-Set): Arrays `model`, `ids` (Frage-IDs), `texts`
(Fragen), `vectors`.

**`chroma_db/`** (`config.CHROMA_DIR`, Chroma-Index): je Strategie eine Collection aus `config.CHROMA_COLLECTIONS`
(`rag_c1`–`rag_c3`) bzw. `config.CONTROL_COLLECTIONS` (`rag_k1`), die `embed.py` aus den Vektoren der `.npz`-Datei
aufbaut; Metadaten je Chunk `doc_id`, `start_token`, `end_token`. `retrieve.py` bricht ab, wenn eine Collection nicht
so viele Einträge hat wie die Chunk-Datei.

## Fragen und Ground Truth

**`questions.csv`** (der Editor schreibt sie sortiert nach `question_id`)
```csv
question_id,question,type,difficulty,notes
Q001,"How do I …?",procedural,single,
```

`type` und `difficulty` nehmen nur die Werte aus [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md) an (`config.QUESTION_TYPES`,
`config.QUESTION_CLASSES`); die Pilot-Sets sind davon ausgenommen: `data/pilot/` hat `difficulty` `easy`/`medium`/`hard`
(3/4/1) und `notes` = `pilot`, `hard` und `e2e` tragen in `difficulty` die Klasse bzw. `hard` und in `notes`
`pilot <Klasse>`.

**`ground_truth.csv`** (sortiert nach `question_id`)
```csv
question_id,expected_answer,relevant_doc_ids,relevant_section_ids
Q001,"…",D013,D013#install-the-skill
```

Mehrere IDs in `relevant_doc_ids` bzw. `relevant_section_ids` werden durch `config.ID_SEPARATOR` (`;`) getrennt.

`retrieve.py` prüft beide Dateien vor jedem Lauf und bricht bei Verstößen ab:

- Datei vorhanden und nicht leer; Kopfzeilen exakt wie oben, jede Zeile mit genau dieser Feldanzahl, keine doppelte
  `question_id`.
- Pflichtfelder nicht leer: in `questions.csv` alle außer `notes`, in `ground_truth.csv` alle.
- Jede Frage hat eine Ground-Truth-Zeile und umgekehrt; jede Frage hat mindestens eine `relevant_section_id`, und alle
  existieren in `sections.jsonl`; keine Abschnitts-ID steht in einer Zeile doppelt.
- `relevant_doc_ids` liegen im Korpus, keine steht in einer Zeile doppelt, und sie sind genau die Dokumente der
  `relevant_section_ids`.
- Nur für den Hauptkatalog: Der Freeze-Datensatz existiert und die Prüfsummen von `questions.csv`, `ground_truth.csv`,
  `sections.jsonl` und `documents.jsonl` passen ([ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md)).

**`section_index.md`** (`data/processed/`, geschrieben von `catalogue.py sections`): Überschrift `# Section index`,
eine Zeile mit Herkunft und Zahl der Abschnitte („Generated by … do not edit. 571 sections.“), dann eine
Markdown-Tabelle mit einer Zeile je Abschnitt in der Reihenfolge von `sections.jsonl`:
```markdown
| section_id | area | path | heading path | tokens |
|---|---|---|---|---:|
| `D001#agent-steps` | Deep dive | agent-steps.mdx | How agent steps work | 1176 |
```
`area` ist der Bereich der Seite (Feld `area` in `documents.jsonl`); `heading path` verbindet die Überschriften mit
`config.CATALOGUE_HEADING_SEPARATOR` (` › `); `tokens` = `end_token − start_token` des Abschnitts.

**`catalogue_freeze.json`** (`data/evaluation/`, geschrieben von `catalogue.py freeze`; [ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md)):
```json
{
  "date": "…",
  "rules_version": "2026-10-20",
  "questions": 48,
  "types": {"factual": 12, "procedural": 12, "conceptual": 12, "comparative": 6, "limitation": 6},
  "classes": {"single": 12, "multi-section": 12, "detail": 12, "paraphrase": 12},
  "closed_book": {"dependent": 35, "known": 13},
  "sha256": {"questions.csv": "…", "ground_truth.csv": "…", "sections.jsonl": "…", "documents.jsonl": "…",
             "catalogue_plan.csv": "…", "catalogue_review.csv": "…", "closed_book_screen.csv": "…",
             "catalogue_overlap.csv": "…"}
}
```

Plan-, Durchsichts-, Closed-Book- und Überschneidungsdatei werden nur aufgezeichnet, und nur, sofern sie vorhanden sind; die Sperre
(`freeze.require_frozen`, in jedem Schritt ab `retrieve.py`) prüft die vier übrigen Dateien. `closed_book` = Zahl der
retrieval-abhängigen (`miss`) und -unabhängigen (`hit`) Fragen. `rules_version` = `config.RUBRIC_RULES_VERSION` beim
Einfrieren; Scaffold und Zusammenfassung des Hauptkatalogs (auch K0) brechen ab, wenn die Regeln seither geändert wurden
(`freeze.require_rules_version`, [ADR 0035](../adr/0035-regelbasierte-bewertung.md),
[ADR 0043](../adr/0043-praezisierung-direct-und-teilantworten.md)).

**`catalogue_plan.csv`** (`data/evaluation/`, einmal geschrieben von `catalogue.py plan`, danach ändert
der Editor nur Status, Sprunggrund und Frage-ID sowie bei einem Sprung Slot und Klasse der nachrückenden Reservezeile;
[ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md), [ADR 0039](../adr/0039-stichprobenplan-e2e.md)): eine
Zeile je gezogenem Abschnitt, je Bereich erst die Slots, dann die Reserve in Ziehungsreihenfolge. Der unbenutzte
Vue-Plan liegt unverändert in `data/evaluation/archive_vue/catalogue_plan.csv`
([Experiment-Protokoll](experiment-record.md#stichprobenplan-e2e)).
```csv
area,draw,section_id,slot_id,class,status,skip_reason,question_id
Get started,1,D013#install-the-skill,S01,single,used,,Q001
Get started,2,D037#use-a-subscription-or-api-key,S02,multi-section,skipped,code-or-links,
Get started,3,D014#assertions,S02,multi-section,open,,
Get started,4,D037#add-an-agent-step,,,reserve,,
```
`status` ∈ `config.CATALOGUE_PLAN_STATUSES` (`open`, `used`, `skipped`, `reserve`); `skip_reason` ∈
`config.CATALOGUE_SKIP_REASONS`. `check` vergleicht den Plan mit einer frischen Ziehung und meldet jede andere
Abweichung als Fehler.

**`catalogue_review.csv`** (`data/evaluation/`; Claude hängt Zeilen mit `decision = open` an, die
Entscheidung trifft Jonas im Editor; [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md)):
```csv
round,question_id,kind,suggestion,section_id,decision,reason,date
1,Q001,missing_section,…,D006#install-the-skill,accepted,,…
1,Q002,wording,…,,rejected,…,…
```
`round` = Durchsichtsrunde (ganze Zahl), `date` = Tag der Entscheidung; `kind` ∈ `config.CATALOGUE_REVIEW_KINDS`,
`decision` ∈ `config.CATALOGUE_REVIEW_DECISIONS`; `section_id` nur bei `missing_section`, `reason` Pflicht bei
`rejected`.

**`catalogue_overlap.csv`** (`data/evaluation/`; einmal von Claude erstellt, versioniert; [ADR 0049](../adr/0049-schreibhilfen-im-editor.md)): je Zeile ein
Abschnitt mit gleichem Inhalt wie ein Plan- oder Reserveabschnitt, gerichtet (gilt nur für `section_id`).
```csv
section_id,related_section_id,note
D037#use-a-subscription-or-api-key,D055#subscriptions,Both list the npx e2e login command for each subscription plan.
```
`note` = ein neutraler Satz, was beide Abschnitte gemeinsam haben (nie eine Frageidee); leere `note`, Selbstbezug und
doppelte Paare sind Fehler (`catalogue_overlap.read_overlap`); `catalogue.py check` meldet sie und unbekannte
Abschnitts-IDs als `ERROR`, der Freeze verweigert dann. Fehlt die Datei, zeigt der Editor nur wörtliche
Doppelungen.

**`closed_book_screen.csv`** (`data/evaluation/`, nur für den Hauptkatalog; `catalogue.py screen` schreibt Antworten,
Jonas die Urteile im Editor; [ADR 0040](../adr/0040-closed-book-pruefung.md)): eine Zeile je Katalogfrage, sortiert
nach ID.
```csv
question_id,question_sha256,reference_sha256,answer,model,core_point,note,date
Q001,5d1f…,a90c…,…,gpt-6-luna,miss,,…
```
`question_sha256` = SHA-256 des Fragetexts, zu dem die Antwort gehört (geänderte Frage: `screen` fragt neu, das Urteil
wird geleert); `reference_sha256` = SHA-256 der Referenzantwort, zu der das Urteil gehört (geänderte Referenz: Urteil
offen). `answer` ohne führende und folgende Leerzeichen; `model` = das von der API gemeldete Modell. `core_point` ∈
`config.CLOSED_BOOK_VERDICTS`: leer = offen, `hit` = trifft den Kernpunkt (Frage retrieval-unabhängig), `miss` = trifft
ihn nicht oder nur teilweise; `note` = freie Notiz, `date` = Tag des Urteils.

## Retrieval-Ergebnisse

**`retrieved_results.csv`** (`retrieve.py` läuft über alle Strategien C1–C3 und schreibt die Datei vollständig neu,
sortiert nach `question_id`, Strategie und Rang; [ADR 0024](../adr/0024-referenzvektoren-und-exakte-suche.md)).
`score` = Kosinus-Ähnlichkeit mit sechs Nachkommastellen; `is_relevant` = `1`/`0` nach der Hauptregel
([Evaluation](evaluation.md#relevanz-eines-chunks)).
```csv
question_id,strategy,rank,chunk_id,score,is_relevant
Q001,C1,1,C1_D013_0001,0.840000,1
```

**`retrieved_results_control.csv`** (`retrieve.py --control`): gleiche Spalten, `strategy` immer `K1`.

**`retrieval_scores.csv`** (`evaluate_retrieval.py`, wird vollständig neu geschrieben; `retrieval_scores_control.csv`
mit `--control` für K1): eine Zeile je Frage, Strategie und Relevanzregel (`rule` = `main` oder `sensitivity`,
[Evaluation](evaluation.md#relevanz-eines-chunks)), sortiert nach `question_id`, Strategie, Regel. `hit` = `1`/`0`;
`reciprocal_rank`, `precision`, `recall` mit sechs Nachkommastellen; `context_tokens` = summierte Länge der k
abgerufenen Chunks (Kontext@k).
```csv
question_id,strategy,rule,hit,reciprocal_rank,precision,recall,context_tokens
Q001,C1,main,1,0.333333,0.600000,1.000000,610
```

## Antworten

**`generated_answers.csv`** (`generate.py`, alle Strategien C1–C3 in einem Lauf, sortiert nach `question_id` und
Strategie; wird nie überschrieben, [ADR 0033](../adr/0033-antwortmodell.md)). `answer` = Text der API unverändert;
`sources` = die top-k Chunk-IDs in Rangfolge, getrennt durch `config.ID_SEPARATOR` (`;`; genau die Passagen des
Prompts); `prompt_tokens`/`completion_tokens` = Abrechnung der API (`usage`).
```csv
question_id,strategy,answer,sources,prompt_tokens,completion_tokens
Q001,C1,"...",C1_D013_0001;…,1200,180
```

**`generated_answers_control.csv`** (Kontrolle K0, im selben Lauf von `generate.py` mit dem Closed-Book-Prompt; Format
wie `generated_answers.csv`, `strategy` = `K0`, `sources` leer; wird nie überschrieben;
[ADR 0041](../adr/0041-kontrolle-k0.md)).

**`generation_journal.jsonl`** (`generate.py`, neben `generated_answers.csv`, `config.GENERATION_JOURNAL_FILE`;
[ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)): jede API-Antwort, sobald sie eintrifft, eine JSON-Zeile je Eintrag, nie gekürzt. Arten (`kind`):

Jeder Eintrag trägt `kind` und `time` (UTC, ISO 8601).

- `start` (erste Zeile): `step` (`generate`), `strategy`, die gepinnten Einstellungen und `openai_sdk` wie im
  Laufeintrag, `prompts_sha256`, `model_created`, `inputs_sha256`. Ein Neustart setzt nur fort, wenn alle Felder außer
  `time` gleich sind.
- `session`: ein Aufruf von `generate.py`; `resumed_entries` = Zahl der übernommenen Einträge, dazu `git_commit`,
  `git_dirty`, `python` und `uv_lock_sha256` dieses Aufrufs.
- `item`: `question_id`, `strategy` (`C1`–`C3`, `K0`), `messages_sha256` (Prüfsumme des gesendeten Prompts), die Felder
  von `llm_client.Completion` (`text`, `model`, `finish_reason`, `prompt_tokens`, `completion_tokens`,
  `system_fingerprint`), `response` (die vollständige API-Antwort) und `http_errors` (Fehlerantworten vor dieser
  Antwort, je `status` und `path`).
- `abort`: `error`, `answers_received` (in dieser Sitzung neu bezahlte Antworten), `http_errors`.

## Bewertung

Blinde Bewertung ([ADR 0032](../adr/0032-blinde-rubrik-bewertung.md)): `evaluate_answers.py --mode scaffold` schreibt
aus `generated_answers.csv` vier Dateien (Lesepaket, Bogen, Schlüssel, `scoring_items.jsonl`), je Frage die drei
Antworten in der mit `config.SCORING_SEED` gemischten Reihenfolge unter den Codes `<question_id>-A`, `-B`, `-C`; Bogen
und Schlüssel werden nie überschrieben (liegen beide vor, stimmt der Schlüssel und sind die neuen Einträge byte-gleich
zur Prüfsumme im Laufprotokoll, schreibt ein erneuter Aufruf nur Lesepaket und `scoring_items.jsonl` neu).

**`scoring_packet.md`** (Lesepaket, nur Lesekopie; bewertet wird in der App über die Prüffragen): Hinweis, dann je
Frage `## Q001` mit Frage und Referenzantwort, je Code `### Q001-A` mit der Antwort und den Passagen, die das Modell
sah (`[Excerpt N]`, getrennt durch `---`, ohne Chunk-IDs), jeweils in einem eigenen Code-Block, dessen Zaun länger ist
als jede Backtick-Folge im Text.

**`scoring_sheet.csv`** (Bewertungsbogen: Kriterien ganze Zahlen 0–2, `notes` frei). Die Bewertungsseite schreibt die
Werte, abgeleitet aus den Prüffragen in `scoring_checks.csv`; `--mode summarise` lehnt jeden Wert ab, der von dieser
Ableitung abweicht ([ADR 0035](../adr/0035-regelbasierte-bewertung.md),
[ADR 0036](../adr/0036-regelbasierte-bewertung-verpflichtend.md)). Von Hand eingetragene Werte gelten nur für ein
Scaffold vor ADR 0036 ohne Kernpunkte und Prüffragen. Im hybriden Hauptlauf ([ADR 0051](../adr/0051-hybride-bewertung.md)) hat der Bogen alle
144 Zeilen C1–C3, ausgefüllt sind nur die 72 Zeilen der 24 Fragen von Jonas; die übrigen Werte kommen aus
[`llm_rater/`](#zweitbewertung).
```csv
code,question_id,correctness,completeness,groundedness,no_hallucination,clarity,notes
Q001-A,Q001,2,1,2,2,2,…
```

**`scoring_key.csv`** (Schlüssel; erst `--mode summarise` entblindet mit ihm; ein erneutes `--mode scaffold` liest ihn
nur, um ihn maschinell mit dem berechneten zu vergleichen)
```csv
code,question_id,strategy
Q001-A,Q001,C3
```

**`scoring_items.jsonl`** (Daten der Bewertungsseite, [ADR 0034](../adr/0034-bewertung-in-der-app.md)): eine Zeile je
Code in der Reihenfolge des Lesepakets mit `code`, `question_id`, `question`, `reference_answer`, `answer` und
`excerpts` (Texte der Passagen in Rangfolge, ohne Chunk-IDs); keine Strategie.

**`key_points.csv`** (Kernpunkte je Frage, von Jonas vor der Bewertung geschrieben und eingefroren,
[ADR 0035](../adr/0035-regelbasierte-bewertung.md)): eine Zeile je Punkt, sortiert nach `question_id` und `point`;
`point` ab 1 ohne Lücken (1 = Kernaussage), höchstens `config.KEY_POINTS_MAX` je Frage, `text` einzeilig. Das
Einfrieren schreibt den Eintrag `key_points` ins Laufprotokoll ([Laufprotokoll](#laufprotokoll)); er gilt nur für das
Scaffold mit dieser `scoring_items.jsonl`. Nach einem neuen Scaffold werden die Kernpunkte erneut eingefroren; das
Einfrieren verweigert, solange eine `scoring_checks.csv` eines früheren Scaffolds vorliegt.
```csv
question_id,point,text
Q001,1,"…"
```

**`scoring_checks.csv`** (Antworten auf die Prüffragen je bewertetem Code, in der Reihenfolge des Bogens,
[ADR 0035](../adr/0035-regelbasierte-bewertung.md)): `rules_version` = `config.RUBRIC_RULES_VERSION` (Zeilen mit
einer anderen Version lehnt `--mode summarise` ab); `points` = Markierungen der Kernpunkte in Punktreihenfolge, durch
`;` getrennt; übrige Spalten und Optionen nach [Evaluation](evaluation.md#regelbasierte-bewertung). Im hybriden
Hauptlauf hat die Datei nur die 72 Zeilen der 24 Fragen von Jonas, in der Reihenfolge des Bogens.
```csv
code,rules_version,points,declines,core_wrong,other_error,grounded,hallucination,answers_question,direct,wordy
Q001-A,2026-10-20,covered;missing,no,no,no,all,none,yes,yes,no
```

**`scores.csv`** (abgeleitet von `--mode summarise` aus Bogen und Schlüssel, wird neu geschrieben; sortiert nach
`question_id` und Strategie; Kriterien-Spalten = `config.RUBRIC_CRITERIA`, `total_score` = Mittel der Kriterien mit
einer Nachkommastelle, nach [Evaluation](evaluation.md#antwort-evaluation-rubrik-02))
```csv
question_id,strategy,correctness,completeness,groundedness,no_hallucination,clarity,total_score
Q001,C1,2,2,2,2,2,2.0
```

Im hybriden Hauptlauf ([ADR 0051](../adr/0051-hybride-bewertung.md)) schreibt `hybrid.py --mode summarise`
`scores.csv` mit einer zusätzlichen letzten Spalte `rater` (`human` für Jonas' 24 Fragen, sonst `llm`;
`evaluate_answers.HYBRID_SCORES_HEADER`), dieselbe Sortierung, und `llm_rater/scores.csv` im Format ohne `rater` mit den
Werten des Sprachmodells für alle Antworten (`config.LLM_RATER_SCORES_FILE`). Wer nur Werte braucht (K0-Scaffold,
`summarise_control`), liest beide Formen (`evaluate_answers.read_scores`).
```csv
question_id,strategy,correctness,completeness,groundedness,no_hallucination,clarity,total_score,rater
Q001,C1,2,2,2,2,2,2.0,human
```

### Kontrolle K0

[ADR 0041](../adr/0041-kontrolle-k0.md), Verfahren: [Evaluation](evaluation.md#kontrolle-k0).
`evaluate_answers.py --mode scaffold --control` schreibt erst nach `scores.csv`, für deren Fragen, die ersten beiden
Dateien; die Bewertungsseite schreibt die Prüfungen und die abgeleiteten Werte in den Bogen.

**`scoring_items_control.jsonl`**: Einträge wie `scoring_items.jsonl`, Code `<question_id>-K0` (z. B. `Q001-K0`),
`excerpts` leer; versioniert, da es kein Wiederherstellen gibt.

**`scoring_sheet_control.csv`** (Kriterien = `config.CONTROL_CRITERIA`, ohne `groundedness`)
```csv
code,question_id,correctness,completeness,no_hallucination,clarity,notes
Q001-K0,Q001,1,0,2,2,…
```

**`scoring_checks_control.csv`**: Kopf von `scoring_checks.csv` ohne `grounded`.

**`scores_control.csv`** (`--mode summarise --control`; Gesamtwert = Mittel der vier Kriterien mit zwei
Nachkommastellen)
```csv
question_id,strategy,correctness,completeness,no_hallucination,clarity,total_score
Q001,K0,1,0,2,2,1.25
```

## RAGAS

**`ragas_scores.csv`** (`ragas_eval.py`, [ADR 0047](../adr/0047-ragas-als-triangulation.md); schreibt die Datei einmal
und nie über eine vorhandene; Pilot-Sets: `ragas_scores.csv` im Set-Ordner): eine Zeile je Frage und Strategie
C1–C3 (K0 bekommt kein RAGAS), sortiert nach `question_id`, dann Strategie in der Reihenfolge `config.STRATEGY_IDS`. Die
Spalten sind `config.RAGAS_METRICS` in dieser Reihenfolge, Werte von 0 bis 1 mit `config.RAGAS_DECIMALS` = 6
Nachkommastellen. Eine Metrik, die selbst NaN meldet (Verfahren: [Evaluation](evaluation.md#triangulation)), steht als
**leere Zelle**; `nan_reasons` nennt dann je leerer Zelle `<Metrik>: <Grund>`, mehrere durch `; ` getrennt, sonst leer.
Ein leerer Wert ohne Grund, ein Wert außerhalb 0–1 oder eine fehlende Zeile bricht den Lauf ohne Schreiben ab.
```csv
question_id,strategy,faithfulness,response_relevancy,context_precision,context_recall,nan_reasons
E01,C1,1.000000,0.776339,0.833333,1.000000,
```

**`ragas_scores_repeat.csv`** (`ragas_eval.py --repeat`, nur Pilot-Sets): gleiche Spalten, Zeilen und Sortierung; der
zweite Lauf über dieselben Antworten, nur für die Stabilität der Werte. Er steht unter dem Schritt `ragas_repeat` im
[Laufprotokoll](#laufprotokoll), der Eintrag `ragas` bleibt der der ersten Datei.

**`ragas_scores_journal.jsonl`** (neben der Ergebnisdatei, Name = Ergebnisdatei ohne Endung plus
`config.RAGAS_JOURNAL_SUFFIX`, also auch `ragas_scores_repeat_journal.jsonl`; [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)): `kind`, `time`
und `session` wie im [Generierungsjournal](#antworten); `start` mit `step`, `strategy`, den Richter-Einstellungen von
`run_log.ragas_settings`, `model_created` und `inputs_sha256` (ohne `prompts_sha256`). Je Block
von `config.RAGAS_JOURNAL_BATCH` Antworten ein Eintrag `batch`: `items` (je `question_id`, `strategy` und `values` = je
Metrik `[Wert, Grund]`, Wert `null` oder NaN bei fehlendem Wert) und `calls` (jeder Aufruf des Blocks: `job` =
`<question_id>/<strategy>/<Metrik>`, `path`, `status`, `request` = gesendeter JSON-Körper, `response` = Antwort; bei
Embeddings ohne die Vektoren). `abort` trägt nur `error` und die `calls` des abgebrochenen Blocks.

## Zweitbewertung

[ADR 0046](../adr/0046-zweitbewertung.md), Verfahren: [Evaluation](evaluation.md#zweitbewertung). Im Pilot-Set liegen
die Dateien im Set-Ordner (`DIR/second_rater_sample.csv`, `DIR/second_rater/`, `DIR/intra_rater/`, `DIR/llm_rater/`,
Einträge in `DIR/runs.jsonl`). Das Ersatzverfahren ([ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)) legt die Ordner `intra_rater/` und `llm_rater/` an; im
Hauptlauf entstand nur `data/evaluation/llm_rater/`, die Wiederholung entfiel ([ADR 0051](../adr/0051-hybride-bewertung.md)).
`second_rater/` und `intra_rater/` gibt es im Hauptlauf nicht (keine zweite Person, ADR 0046 Nachtrag 17.11.2026; keine
Wiederholung, ADR 0051); ihre Formate unten gelten für die Pilot-Sets und den Rückfallweg.

**`second_rater_sample.csv`** (`data/evaluation/`, `second_rater.py --mode draw`): die gezogenen Fragen, sortiert nach
`question_id`.
```csv
question_id,type,difficulty
Q004,factual,detail
```

**`hybrid_extra_sample.csv`** (`data/evaluation/`, `hybrid.py --mode draw`, [ADR 0051](../adr/0051-hybride-bewertung.md)):
die 12 Zusatzfragen der hybriden Bewertung, gezogen aus den Fragen außerhalb von `second_rater_sample.csv`; Format
wie dort.

**`second_rater/`** (`data/evaluation/second_rater/`, `--mode export`; im Hauptlauf nicht angelegt): der Bewertungssatz der zweiten Person (nur das
Pseudonym R2): `scoring_items.jsonl` (die Zeilen der gezogenen Fragen aus Jonas' Item-Datei, unverändert),
`key_points.csv` (die eingefrorenen Kernpunkte dieser Fragen), `scoring_sheet.csv` (Format wie oben, anfangs je Code
eine Zeile ohne Werte), `runs.jsonl` (Einträge `scaffold` und `key_points` für die App, danach `second_rater_close`;
ein erneuter Export beginnt die Datei neu); die App schreibt `scoring_checks.csv` dazu. Kein Schlüssel, keine
Prüfantworten von Jonas.

**`intra_rater/`** (`data/evaluation/intra_rater/`, `second_rater.py --mode repeat`; im Hauptlauf nicht angelegt): der Wiederholungssatz von Jonas
(Pseudonym `R1W`) in genau den Formaten von `second_rater/`: `scoring_items.jsonl` (dieselben Antworten der Stichprobe,
aber unter neuen Codes und in neuer Fragenreihenfolge), `key_points.csv`, `scoring_sheet.csv`, `runs.jsonl` (`scaffold`,
`key_points`, danach `intra_rater_close`); die App schreibt `scoring_checks.csv` dazu (`SCORING_RATER=R1W`). Dazu die
**Schlüsseldatei** `intra_rater_key.csv` (`config.INTRA_RATER_KEY_FILE_NAME`): neuer Code → ursprünglicher Code, nur
die Auswertung liest sie, Jonas öffnet sie nie vor dem Abschluss.
```csv
code,original_code
Q004-C,Q004-A
```

**`llm_rater/`** (`data/evaluation/llm_rater/`, `llm_rater.py`): die Prüfungen des Modells in den Formaten von Jonas'
Dateien und in derselben Codereihenfolge: `scoring_checks.csv` (Format wie [Bewertung](#bewertung)), `scoring_sheet.csv`
(Werte nach den Regeln aus den Prüfungen abgeleitet, `notes` leer) und `llm_rater_journal.jsonl`
(`config.LLM_RATER_JOURNAL_FILE_NAME`, [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)). Mit
`--control` ([ADR 0051](../adr/0051-hybride-bewertung.md)) bewertet es die K0-Items und schreibt daneben
`scoring_checks_control.csv` und `scoring_sheet_control.csv` (Formate wie [Kontrolle K0](#kontrolle-k0), ohne
`grounded`, Werte nach `derive_control`) und `llm_rater_control_journal.jsonl`
(`config.LLM_RATER_CONTROL_JOURNAL_FILE_NAME`, gleicher Aufbau). `hybrid.py --mode summarise` legt hier
`scores.csv` ab (nur Sprachmodell, nicht versioniert, siehe [Bewertung](#bewertung)). Das Journal
hat die Einträge `start` (Schritt, Strategie, Einstellungen, `prompts_sha256`, `model_created`, `inputs_sha256`),
`session` (Umgebung), je Antwort `item` (`code`, `question_id`, `request_sha256` über Nachrichten und Schema, die
Felder der Antwort, die vollständige Rohantwort `response` samt Begründung `reason`, `http_errors`) und `abort`. Der
Lauf schreibt nie über vorhandene Ausgaben (`FileExistsError`); löscht man Prüfungen und Bogen, baut er sie ohne
API-Aufruf aus dem Journal neu.

**`second_rater_disagreements.csv`** (`output/`, im Set `DIR/output/`; `analyse.py`, nur mit abgeschlossener
Zweitbewertung, sonst löscht `analyse.py` eine ältere Datei): je abweichender Prüffrage, Kernpunkt-Markierung oder
Kriterium eine Zeile, ohne Strategie.
```csv
code,question_id,field,first,second
Q004-B,Q004,direct,yes,no
```

`intra_rater_disagreements.csv` und `llm_rater_disagreements.csv` (`output/`, im Set `DIR/output/`; je nur mit
abgeschlossener Wiederholung bzw. vorhandenem Laufeintrag `llm_rater`, sonst löscht `analyse.py` eine ältere Datei) haben
dasselbe Format; `first` ist Jonas' Erstbewertung, `second` die Wiederholung bzw. das Modell, `code` der Code der
Erstbewertung.

## Laufprotokoll

Jeder Schritt mit Ergebnisdatei hängt einen Eintrag (eine JSON-Zeile) an ein Laufprotokoll an; ein späterer Schritt
prüft mit `run_log.require_run`, dass er auf genau den Dateien des letzten passenden Eintrags (gleicher `step` und
`strategy`) aufbaut. Drei Dateien:

- **`embedding_runs.jsonl`** (`data/processed/`, `config.EMBEDDING_RUNS_FILE`; Kosten nach
  [ADR 0008](../adr/0008-kosten-als-variable.md)): Schritte `embed`, `retrieve`, `evaluate_retrieval`.
- **`generation_runs.jsonl`** (`data/evaluation/`, `config.GENERATION_RUNS_FILE`;
  [ADR 0033](../adr/0033-antwortmodell.md)): alle übrigen Schritte außer `second_rater_close` und
  `intra_rater_close`.
- **`second_rater/runs.jsonl`** (`config.PILOT_RUNS_FILE_NAME` im R2-Ordner): `scaffold`, `key_points` und
  `second_rater_close` des R2-Satzes; ebenso **`intra_rater/runs.jsonl`** mit `intra_rater_close` für den
  Wiederholungssatz.

Pilot-Sets schreiben ihre Einträge in `DIR/runs.jsonl` ([Pilot-Sets](#pilot-sets)): `retrieve` (über
`scripts/difficulty_probe.py`), `evaluate_retrieval` und die Schritte aus `generation_runs.jsonl`; `embed` läuft nur
auf dem Hauptkorpus. Jeder Eintrag beginnt mit `date`; Einträge mit API-Aufrufen tragen danach die gepinnten
Einstellungen und enden mit Tokens und Kosten: `generate` und `closed_book_screen` mit `cost_usd`, `embed` und
`retrieve` danach mit `canary_input_tokens`, `canary_cost_usd` und `api_called`, `ragas` zuletzt mit
`outputs_sha256`. Die übrigen lokalen Schritte ohne API schreibt `run_log.append_step_run`: `date`, `step`, `strategy`, `inputs_sha256`,
`outputs_sha256`, dann die eigenen Felder; `scaffold` und `key_points` tragen nur `date`, `step`, `strategy`, ihre
Felder und `outputs_sha256`.

| `step` | Datei | `strategy` | geschrieben von | eigene Felder | geprüft von |
|---|---|---|---|---|---|
| `embed` | `embedding_runs.jsonl` | eine Strategie (`C1` … `K1`) | `embed.py`, ein Eintrag je Strategie | `model`, `openai_sdk`, `chromadb`, `dimensions`, `vectors`, `vector_bytes`, `inputs_sha256` (Chunk-Datei), `canary_*`, `input_tokens`, `cost_usd`, `api_called` | `analyse.py` liest je Strategie den letzten Eintrag mit Tokens über die aktuelle Chunk-Datei (Indexgröße, Embedding-Kosten); ein späterer Neuaufbau ohne API zählt nicht |
| `retrieve` | `embedding_runs.jsonl` | `C1,C2,C3` bzw. `K1` (`--control`) | `retrieve.py`; Pilot-Sets über `scripts/difficulty_probe.py` | wie `embed` ohne `vector_bytes`, `vectors`/`dimensions` der Fragen, `inputs_sha256` (Fragen, Ground Truth nach [ADR 0017](../adr/0017-fragenkatalog.md), Abschnitte, Vektor- und Chunk-Dateien), seit 17.10.2026 `outputs_sha256` | `generate.py` (Ergebnisdatei, Fragen, Ground Truth, Chunk-Dateien; ältere Pilot-Einträge ohne `outputs_sha256` nur an den Eingaben) |
| `evaluate_retrieval` | `embedding_runs.jsonl` | `C1,C2,C3` bzw. `K1` | `evaluate_retrieval.py` | `inputs_sha256` (`retrieved_results*.csv`, Fragen, Ground Truth, `sections.jsonl`, Chunk-Dateien), `outputs_sha256` (`retrieval_scores*.csv`) | `analyse.py` |
| `generate` | `generation_runs.jsonl` | `C1,C2,C3` | `generate.py`, nur nach einem erfolgreichen Lauf | siehe unten | `evaluate_answers.py --mode scaffold` (Fragen, Ground Truth, Chunk-Dateien, `generated_answers.csv`), `--mode scaffold --control` (Fragen, Ground Truth, `generated_answers_control.csv`), `ragas_eval.py`, `analyse.py` (nur die Antwortdateien, für die Kosten) |
| `scaffold` | `generation_runs.jsonl` | `C1,C2,C3` | `evaluate_answers.py --mode scaffold`, nur bei neu erzeugtem Bogen | `scoring` (`config.SCORING_METHOD`, [ADR 0036](../adr/0036-regelbasierte-bewertung-verpflichtend.md); ältere Einträge ohne), `codes` (Zahl), `outputs_sha256` (`scoring_items.jsonl`) | erneutes `--mode scaffold`, `--mode summarise` (`scoring`), Bewertungsseite beim Einfrieren der Kernpunkte |
| `scaffold` | `generation_runs.jsonl` | `K0` | `evaluate_answers.py --mode scaffold --control` ([ADR 0041](../adr/0041-kontrolle-k0.md)) | wie oben, `outputs_sha256` (`scoring_items_control.jsonl`) | – |
| `key_points` | `generation_runs.jsonl` | `C1,C2,C3` | Bewertungsseite beim Einfrieren | `outputs_sha256` (`key_points.csv`, `scoring_items.jsonl`) | Bewertungsseite, `--mode summarise`, K0-Scaffold und `--control`-Summarise, `second_rater.py --mode export` |
| `summarise` | `generation_runs.jsonl` | `C1,C2,C3` | `evaluate_answers.py --mode summarise` (auch mit `--set`) | `inputs_sha256` (Bogen, Schlüssel und, sofern vorhanden, `scoring_checks.csv`, `key_points.csv`), `outputs_sha256` (`scores.csv`) | `ragas_eval.py` (jedes Set mit `summarise`-Eintrag; Pilot-Sets ohne Eintrag mit Hinweis), `analyse.py` (Pilot-Sets ohne Eintrag mit Hinweis, [ADR 0044](../adr/0044-statistische-auswertung.md)) |
| `summarise_control` | `generation_runs.jsonl` | `K0` | `evaluate_answers.py --mode summarise --control`; im hybriden Lauf `hybrid.py --mode summarise-control` | `inputs_sha256` (Bogen und Prüfungen von K0, die eingefrorene `key_points.csv` von C1–C3, `scores.csv`; im hybriden Lauf Bogen und Prüfungen K0 aus `llm_rater/`, `key_points.csv` und `llm_rater/scores.csv` unter dem Namen `scores.csv`), `outputs_sha256` (`scores_control.csv`) | `analyse.py` |
| `ragas` | `generation_runs.jsonl` | `C1,C2,C3` | `ragas_eval.py` ([ADR 0047](../adr/0047-ragas-als-triangulation.md)), nur nach einem erfolgreichen Lauf | siehe unten | `ragas_eval.py --repeat`, `analyse.py` |
| `ragas_repeat` | `generation_runs.jsonl` | `C1,C2,C3` | `ragas_eval.py --repeat` (nur Pilot-Sets) | wie `ragas`, `outputs_sha256` (`ragas_scores_repeat.csv`) | `analyse.py` |
| `second_rater_draw` | `generation_runs.jsonl` | `C1,C2,C3` | `second_rater.py --mode draw` ([ADR 0046](../adr/0046-zweitbewertung.md)) | `inputs_sha256` (`questions.csv`), `outputs_sha256` (`second_rater_sample.csv`), `seed`, `questions` (Zahl) | `second_rater.py --mode export` |
| `hybrid_draw` | `generation_runs.jsonl` | `C1,C2,C3` | `hybrid.py --mode draw` ([ADR 0051](../adr/0051-hybride-bewertung.md)) | `inputs_sha256` (`questions.csv`, `second_rater_sample.csv`), `outputs_sha256` (`hybrid_extra_sample.csv`), `seed`, `questions` (Zahl) | – |
| `second_rater_export` | `generation_runs.jsonl` | `C1,C2,C3` | `second_rater.py --mode export` | `inputs_sha256` (Ziehung, `scoring_items.jsonl`, `key_points.csv`), `outputs_sha256` (Items und Kernpunkte im R2-Ordner) | – |
| `second_rater_close` | `second_rater/runs.jsonl` | `C1,C2,C3` | `second_rater.py --mode close` | `inputs_sha256` (Items, Kernpunkte), `outputs_sha256` (`scoring_checks.csv`, `scoring_sheet.csv`), `rater` (`R2`), `rules_version` | `analyse.py`; danach verweigern Export und Close, die App zeigt den Satz schreibgeschützt |
| `intra_rater_mark` | `generation_runs.jsonl` | `C1,C2,C3` | `second_rater.py --mode mark` ([Nachtrag](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)) | `inputs_sha256` (Ziehung, Item-Datei), `outputs_sha256` (leer), `time` (UTC, ISO; ab hier zählen `config.INTRA_RATER_MIN_DAYS`), `sample_sha256` (Prüfungen und Bogenzeilen der Stichprobe, mit `notes`) | `second_rater.py --mode repeat` |
| `intra_rater_export` | `generation_runs.jsonl` | `C1,C2,C3` | `second_rater.py --mode repeat` | `inputs_sha256` (Ziehung, Item-Datei, Kernpunkte), `outputs_sha256` (Items, Kernpunkte und Schlüsseldatei im Ordner `intra_rater/`), `seed` | – |
| `intra_rater_close` | `intra_rater/runs.jsonl` | `C1,C2,C3` | `second_rater.py --mode close --repeat` | wie `second_rater_close`, `inputs_sha256` zusätzlich mit der Schlüsseldatei; `rater` (`R1W`), `rules_version` | `analyse.py`; danach verweigern Wiederholung und Close, die App zeigt den Satz schreibgeschützt |
| `llm_rater` | `generation_runs.jsonl` (Pilot: `DIR/runs.jsonl`) | `C1,C2,C3` | `llm_rater.py` ([Nachtrag](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)), nur nach einem erfolgreichen Lauf | siehe unten | `analyse.py` (Jonas' Items und Kernpunkte unverändert) |
| `llm_rater_control` | `generation_runs.jsonl` (Pilot: `DIR/runs.jsonl`) | `K0` | `llm_rater.py --control` ([ADR 0051](../adr/0051-hybride-bewertung.md)), nur nach einem erfolgreichen Lauf | wie `llm_rater`, dazu `control` (`true`); `inputs_sha256` (K0-Items, deren `scaffold`-Eintrag `K0` vorliegen muss, Kernpunkte), `outputs_sha256` (Prüfungen und Bogen K0, Journal) | `hybrid.py --mode summarise-control` |
| `hybrid_summarise` | `generation_runs.jsonl` (Pilot: `DIR/runs.jsonl`) | `C1,C2,C3` | `hybrid.py --mode summarise` ([ADR 0051](../adr/0051-hybride-bewertung.md)) | `inputs_sha256` (Jonas' Bogen und Prüfungen, Schlüssel, `key_points.csv`, `second_rater_sample.csv`, `hybrid_extra_sample.csv`), `outputs_sha256` (`scores.csv`, gemischt), `llm_inputs_sha256` (Bogen und Prüfungen in `llm_rater/`), `llm_outputs_sha256` (`llm_rater/scores.csv`), `answers` (`human`, `llm`: Zahl der Antworten). Die Dateien des Sprachmodells stehen in eigenen Feldern, weil die Prüfsummen nach Dateinamen geführt werden und beide Seiten dieselben Namen haben; geprüft wird über `hybrid.require_summarise` | `hybrid.py --mode summarise-control`, `ragas_eval.py` (statt `summarise`), `analyse.py` (erkennt daran den hybriden Lauf) |
| `closed_book_screen` | `generation_runs.jsonl` | (kein Feld) | `catalogue.py screen` ([ADR 0040](../adr/0040-closed-book-pruefung.md)) | siehe unten | – |

Die R2-Einträge `scaffold` und `key_points` schreibt `--mode export` in derselben Form wie oben; `--mode close` prüft
den `scaffold`-Eintrag gegen die exportierte Item-Datei. `--mode repeat` schreibt sie für `intra_rater/` ebenso.

Die Schritte der Sets von `explore.py` (`explore_copy`, `explore_prefix`, `explore_main_answers`, `explore_scores`,
`explore_context`, `embed_small`) stehen nur in deren `runs.jsonl`: [Explorative
Auswertung](#explorative-auswertung-outputexplore), [Robustheitsläufe](#robustheitsläufe-dataexplorerobust).

**`llm_rater`**, Eintrag der LLM-Gegenprobe: `date`, dann die gepinnten Einstellungen (`model`, `reasoning_effort`,
`temperature`, `seed`, `max_completion_tokens`, `scope`, `rules_version`, `openai_sdk`), die Umgebung (`git_commit`,
`git_dirty`, `python`, `uv_lock_sha256`), `step`, `strategy`, `model_reported`, `model_created`, `system_fingerprint`,
`prompts_sha256` (System-Prompt, drei Vorlagen und Aufbau des Schemas), `answers`, `sessions`, `session_commits`,
`aborts`, `http_errors`, `inputs_sha256` (Items, Kernpunkte; bei `scope` `sample` auch die Ziehung, deren Eintrag
`second_rater_draw` dann vorliegen muss), `outputs_sha256` (Prüfungen, Bogen, Journal), `prompt_tokens`,
`completion_tokens`, `reasoning_tokens`, `cached_tokens` und `cost_usd`. Die Kosten zählen alle Eingabe-Tokens zum
vollen Eingabepreis des Richtermodells (`RAGAS_JUDGE_PRICE_*`), auch die zwischengespeicherten
(`cached_tokens`): eine leichte Überschätzung, wie bei `generate`.

**`embed`**, Lauf C2 vom 18.10.2026 (alle Läufe im [Experiment-Protokoll](experiment-record.md#embedding-e2e)).
`input_tokens`/`cost_usd` zählen nur die eigenen Texte des Schritts (Chunks einer Strategie bzw. Fragen); `canary_*`
ist die Modellstand-Prüfung getrennt davon (`canary_min_cosine` = niedrigste Kosinus-Ähnlichkeit, `null`, wenn keine
Prüfung nötig war), damit sie die Kosten einer Strategie nicht verfälscht; `api_called` ist `false`, wenn gespeicherte
Vektoren wiederverwendet wurden.
```json
{"date":"2026-10-18","model":"text-embedding-3-large","openai_sdk":"2.44.0","chromadb":"1.5.9","step":"embed","strategy":"C2","dimensions":3072,"vectors":642,"vector_bytes":7888896,"inputs_sha256":{"chunks_c2.jsonl":"5c65075b…"},"canary_min_cosine":0.9999860525131226,"input_tokens":308580,"cost_usd":0.0401154,"canary_input_tokens":1499,"canary_cost_usd":0.00019487,"api_called":true}
```

**`retrieve`**, erster Lauf des Pilot-Sets `e2e` vom 19.10.2026 ([ADR 0033](../adr/0033-antwortmodell.md) für
`outputs_sha256`, Pflicht für den Hauptlauf):
```json
{"date":"2026-10-19","model":"text-embedding-3-large","openai_sdk":"2.44.0","chromadb":"1.5.9","step":"retrieve","strategy":"C1,C2,C3","dimensions":3072,"vectors":16,"inputs_sha256":{"questions.csv":"65971a0a…","ground_truth.csv":"094d0f81…","sections.jsonl":"e2e72242…","query_embeddings.npz":"8d8c6de0…","chunks_c1.jsonl":"74138039…","chunks_c2.jsonl":"5c65075b…","chunks_c3.jsonl":"bce0598f…","embeddings_c1.npz":"68b72f7f…","embeddings_c2.npz":"8f9243e1…","embeddings_c3.npz":"a3b849d9…"},"canary_min_cosine":0.9999375343322754,"outputs_sha256":{"retrieved_results.csv":"a9a95978…"},"input_tokens":460,"cost_usd":5.98e-05,"canary_input_tokens":3388,"canary_cost_usd":0.00044044,"api_called":true}
```

**`generate`**:

- `model`, `reasoning_effort`, `temperature`, `seed`, `max_completion_tokens`: die gepinnten Einstellungen; `model_reported`:
  das Modell, das die API für alle Antworten des Laufs gemeldet hat; `model_created`: Erstellungszeitpunkt des
  Modellobjekts (ISO 8601, UTC), vor und nach dem Lauf gleich; `system_fingerprint`: die gemeldete
  Backend-Konfiguration (`null`, wenn die API keine meldet).
- `openai_sdk`, `date`, `step` (`generate`), `strategy` (`C1,C2,C3`), `answers` (Zahl der Antworten C1–C3),
  `control_answers` (Zahl der K0-Antworten, [ADR 0041](../adr/0041-kontrolle-k0.md)).
- `git_commit`, `git_dirty` (ungespeicherte Änderungen außerhalb von `data/` und `output/`), `python`,
  `uv_lock_sha256` (alle Paketversionen); dieselben vier Felder tragen `embed`, `retrieve`, `ragas`, `llm_rater` und
  `closed_book_screen` ([ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md); Einträge von vor ADR 0050,
  etwa die `embed`-Läufe vom 18.10.2026 und die `closed_book_screen`-Einträge, haben sie nicht).
  `prompts_sha256`: Prüfsumme der [Prompts](prompts.md); `sessions`, `aborts`, `http_errors`: Zahl der Sitzungen,
  Abbrüche und Fehlerantworten laut Journal; `session_commits`: die verschiedenen Commits der Sitzungen in ihrer
  Reihenfolge (mehr als einer heißt: nach einem Abbruch auf geändertem Code fortgesetzt).
- `inputs_sha256`: `retrieved_results.csv`, Fragen, Ground Truth und Chunk-Dateien; `outputs_sha256`:
  `generated_answers.csv`, `generated_answers_control.csv` und `generation_journal.jsonl`. `retrieved_results.csv` prüft `generate.py` schon vor
  dem Lauf gegen den `retrieve`-Eintrag; hier ist die Prüfsumme nur aufgezeichnet.
- `prompt_tokens`, `completion_tokens`, `cost_usd` für den Lauf, `by_strategy` dieselben drei je Strategie und für K0
  ([ADR 0008](../adr/0008-kosten-als-variable.md)), dort zusätzlich `reasoning_tokens` und `cached_tokens` aus den
  vollständigen Antworten.

Beispiel: Lauf des Hauptexperiments vom 16.11.2026 (`data/evaluation/generation_runs.jsonl`). Die Pilot-Einträge vom
19.10.2026 haben noch die Form vor ADR 0050 (ohne die vier Umgebungsfelder, `prompts_sha256`, die Journal-Zähler,
`generation_journal.jsonl` und `reasoning_tokens`/`cached_tokens`); der ältere Eintrag in `data/pilot/hard/runs.jsonl`
(17.10.2026) hat zudem die Form vor K0: ohne `control_answers`, ohne `generated_answers_control.csv`, `by_strategy`
ohne K0.
```json
{"date":"2026-11-16","model":"gpt-6-luna","reasoning_effort":"none","temperature":0.0,"seed":20261017,"max_completion_tokens":1024,"openai_sdk":"2.44.0","git_commit":"a188374…","git_dirty":false,"python":"3.13.7","uv_lock_sha256":"d5ec9be3…","step":"generate","strategy":"C1,C2,C3","model_reported":"gpt-6-luna","model_created":"2026-09-14T17:15:02+00:00","system_fingerprint":null,"prompts_sha256":"e4d0876e…","answers":144,"control_answers":48,"sessions":1,"session_commits":["a188374…"],"aborts":0,"http_errors":0,"inputs_sha256":{"retrieved_results.csv":"8ca6d8f9…","questions.csv":"7e1cb42c…","ground_truth.csv":"18f0b757…","chunks_c1.jsonl":"74138039…","chunks_c2.jsonl":"5c65075b…","chunks_c3.jsonl":"bce0598f…"},"outputs_sha256":{"generated_answers.csv":"9f40a1de…","generated_answers_control.csv":"cb4b163c…","generation_journal.jsonl":"b4b8603e…"},"by_strategy":{"C1":{"prompt_tokens":120442,"completion_tokens":4173,"reasoning_tokens":0,"cached_tokens":0,"cost_usd":0.0141307},"C2":{"prompt_tokens":122483,"completion_tokens":4156,"reasoning_tokens":0,"cached_tokens":0,"cost_usd":0.0143263},"C3":{"prompt_tokens":102213,"completion_tokens":4094,"reasoning_tokens":0,"cached_tokens":0,"cost_usd":0.0122683},"K0":{"prompt_tokens":3416,"completion_tokens":2512,"reasoning_tokens":0,"cached_tokens":0,"cost_usd":0.0015976}},"prompt_tokens":348554,"completion_tokens":14935,"cost_usd":0.0423229}
```

**`scaffold`** (Form):
```json
{"date":"…","step":"scaffold","strategy":"C1,C2,C3","scoring":"rules","codes":…,"outputs_sha256":{"scoring_items.jsonl":"…"}}
```

**`ragas`** und **`ragas_repeat`** (`run_log.ragas_record`, Felder in der Reihenfolge, in der sie geschrieben werden;
Pilot-Beispiel im [Experiment-Protokoll](experiment-record.md#ragas-pilot-e2e-21102026)):

- `date`, `judge_model`, `embedding_model`, `reasoning_effort`, `temperature`, `seed`, `strictness`: die gepinnten
  Einstellungen aus `config.py` ([Konfiguration](configuration.md#ragas)); `ragas_version`, `openai_sdk`: installierte
  Versionen; danach die vier Umgebungsfelder wie bei `generate` (in den Sets von `explore.py` dann `condition` und
  `label`).
- `step` (`ragas` oder `ragas_repeat`), `strategy` (`C1,C2,C3`).
- `model_reported`: das Modell, das die API für alle Richteraufrufe gemeldet hat; `model_created`: Erstellungszeitpunkt
  des Modellobjekts (ISO 8601, UTC), vor und nach dem Lauf gleich; `system_fingerprint`: die gemeldete
  Backend-Konfiguration (`null`, wenn die API keine meldet). Meldet die API mehrere Modelle oder Fingerabdrücke, bricht
  der Lauf ohne Schreiben ab ([ADR 0033](../adr/0033-antwortmodell.md)).
- `rows` (Zahl der Zeilen der Ergebnisdatei); `nan_counts`: je Metrik die Zahl der Zeilen mit leerer Zelle (Gründe in
  `nan_reasons` der Ergebnisdatei).
- `inputs_sha256`: `generated_answers.csv`, `retrieved_results.csv`, Fragen, Ground Truth und die drei Chunk-Dateien;
  auf dem Hauptkatalog zusätzlich `scores.csv` (RAGAS läuft erst nach `summarise`, im hybriden Lauf nach
  `hybrid_summarise`).
- `judge_prompt_tokens`, `judge_completion_tokens`, `embedding_tokens` (die Embeddings der Response Relevancy, nur sie
  gehen an das Embedding-Modell).
- `sessions`, `session_commits`, `aborts`, `api_calls`, `http_errors` laut Journal; Tokens und Kosten zählen auch die Aufrufe
  abgebrochener Blöcke ([ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)); in den Sets von
  `explore.py` bei einer Teilmenge der Metriken dann `metrics` und `not_measured`.
- `judge_cost_usd` (nach `RAGAS_JUDGE_PRICE_*`), `embedding_cost_usd` (nach `EMBEDDING_PRICE_PER_MTOK`) und
  `cost_usd` (Summe) in USD.
- zuletzt `outputs_sha256`: die Ergebnisdatei des Schritts und ihr Journal.

`ragas_eval.py --repeat` verlangt, dass der `ragas`-Eintrag zur aktuellen `ragas_scores.csv` passt; `analyse.py` prüft
beide Dateien gegen ihren Eintrag (`analysis_data._load_ragas`).

**`closed_book_screen`** hat die gepinnten Einstellungen und `openai_sdk` wie `generate`, dann `answers` (Zahl
der abgerechneten Antworten dieses Aufrufs), `model_reported` und `system_fingerprint` als **sortierte Listen** aller
gemeldeten Werte (fehlender Fingerprint als `""`), `outputs_sha256` mit `closed_book_screen.csv`; er hat weder
`strategy` noch `inputs_sha256`. `screen` schreibt ihn, sobald mindestens eine Antwort abgerechnet wurde, auch nach
einem Abbruch (API-Fehler, abgeschnittene oder leere Antwort).
```json
{"date":"…","model":"gpt-6-luna","reasoning_effort":"none","temperature":0.0,"seed":20261017,"max_completion_tokens":1024,"openai_sdk":"2.44.0","step":"closed_book_screen","answers":…,"model_reported":["…"],"system_fingerprint":["…"],"outputs_sha256":{"closed_book_screen.csv":"…"},"prompt_tokens":…,"completion_tokens":…,"cost_usd":…}
```

## Auswertung (`output/`)

`analyse.py` ([ADR 0044](../adr/0044-statistische-auswertung.md)) schreibt bei jedem Lauf alle Dateien neu; Ordner und
Namen: `config.OUTPUT_DIR`, `TABLES_DIR`, `FIGURES_DIR`, `ANALYSIS_FILE`; die Dateinamen der Tabellen und Abbildungen
stehen in `report_tables.TABLE_NAMES` und `report_figures.FIGURE_NAMES`. Ein Pilot-Set (`--set DIR`) schreibt
dieselbe Struktur nach `DIR/output/`, nie nach `output/`. Was entfällt, nennt `notes` in `analysis.json`; eine
entfallene Tabelle löscht `analyse.py` aus einem früheren Lauf, eine entfallene Abbildung `chunk_lengths.pdf` nicht;
die ersetzten Abbildungen `recall.pdf` und `mrr.pdf` (`report_figures.SUPERSEDED_FIGURES`) entfernt jeder Lauf.

**Tabellen** (`output/tables/<Name>.tex`): je eine `table`-Umgebung nach den IU-Regeln mit kurzem Titel ohne
Schlusspunkt, Label `tab:<Name>`, darunter nur `\source{Eigene Darstellung.}` (ZL S. 19: Erstellungsart, Kurzbeleg,
Lizenz) und direkt danach `\anmerkung{…}` (Klasse iupaper) mit Legenden, Verfahren und Abkürzungen, ohne Semikolons;
Verweise auf andere Tabellen als `\cref{tab:…}`, Modellnamen in `\texttt` ohne Datum des Snapshots; Ausrichtung aus der
Klasse; negative Werte mit typografischem Minus, Tausenderpunkt ab 1.000, Differenzen als „C3 − C1“.

| Name | Inhalt | entfällt wenn |
|---|---|---|
| `retrieval` | Retrieval-Metriken je Strategie (Hauptregel) | – |
| `retrieval_sensitivity` | dieselben nach der Sensitivitätsregel | – |
| `answers` | Rubrik-Kriterien und Gesamtwert je Strategie | – |
| `tests` | nur die konfirmatorischen Tests | – |
| `tests_descriptive` | W und r der Maße ohne Test | – |
| `differences` | mittlere Differenz und Bootstrap-Intervall je Paar der Hauptmetriken | – |
| `control_k0` | K0 gegen C1–C3 | keine K0-Bewertung |
| `correlation` | Rangkorrelation zwischen Retrieval- und Antwortqualität (H2) | – |
| `efficiency` | Chunks, Längen, Kontext-Tokens, Indexgröße, Kosten | Chunk-Dateien oder `embed`-Einträge fehlen |
| `breakdown` | nach Fragetyp, Konstruktionsklasse und Closed-Book-Urteil | – |
| `ragas` | Mittel der vier RAGAS-Metriken je Strategie, Kendalls W | `ragas_scores.csv` fehlt |
| `ragas_effects` | paarweise r, Median-Differenz und n′ | `ragas_scores.csv` fehlt |
| `ragas_agreement` | Spearmans ρ mit dem regelbasierten Gegenstück ([Evaluation](evaluation.md#triangulation)) | `ragas_scores.csv` fehlt |
| `agreement` | Erst- gegen Zweitbewertung ([Evaluation](evaluation.md#zweitbewertung)) | keine abgeschlossene Zweitbewertung |
| `agreement_intra` | Erst- gegen Wiederholungsbewertung | keine abgeschlossene Wiederholung |
| `agreement_llm` | Erstbewertung gegen LLM-Gegenprobe (im hybriden Lauf nur Jonas' 72 Antworten) | kein Laufeintrag `llm_rater` |
| `hybrid_sensitivity` | Gesamtwert je Strategie gemischt, nur manuell bewertete Fragen, nur LLM, mit p (Friedman; gemischt nach Holm) und n ([ADR 0051](../adr/0051-hybride-bewertung.md)) | kein Laufeintrag `hybrid_summarise` |

**Abbildungen** (`output/figures/<Name>.pdf`, in Endgröße; Inhalte: [Evaluation](evaluation.md#visualisierungen)):

| Name | Inhalt | entfällt wenn |
|---|---|---|
| `retrieval` | Recall@5 und MRR je Strategie nebeneinander, mit Intervall, K1 als Kontrolle | – |
| `answers_distribution` | Verteilung der Gesamtwerte | – (im hybriden Lauf ohne K0, mit Hinweis) |
| `heatmap` | Gesamtwert je Frage und Strategie | – |
| `scatter_retrieval_answer` | Retrieval gegen Antwortqualität | – |
| `catalogue_composition` | Zusammensetzung des Katalogs | – |
| `chunk_lengths` | Histogramme der Chunk-Längen | Chunk-Dateien fehlen (eine ältere Datei bleibt liegen) |
| `cost` | Kosten je Strategie | – (ohne `embed`-Einträge nur die Generierungskosten) |

**`output/analysis.json`**: alle Kennzahlen und Testergebnisse, sortierte Schlüssel, zwei Leerzeichen Einzug,
Gleitkommazahlen auf `config.JSON_DECIMALS` gerundet. Oberste Schlüssel:

- `n_questions`, `alpha`.
- `retrieval`: Mittel je Relevanzregel (`main`, `sensitivity`) und Strategie, einschließlich K1.
- `answers`: `means` je Strategie und Kriterium, dazu `total_score` und `total_four` (Gesamtwert über die vier
  Kriterien ohne Quellenbezug, für den Vergleich mit K0), einschließlich K0.
- `confirmatory`: je Metrik aus `config.ANALYSIS_PRIMARY` `label`, Friedman-Test (`statistic`, `p`, `kendalls_w`,
  `n`, `testable`), `p_adj` (Holm) und `significant`; paarweise Wilcoxon-Tests (`pairs`, je Paar mit `p_adj` und
  `significant`) nur für eine Metrik mit signifikantem Friedman-Test (`stats.confirmatory`).
- `differences`: je Metrik aus `config.ANALYSIS_PRIMARY` `label` und `pairs`, je Paar (`C1-C2`, `C1-C3`, `C2-C3`)
  `mean_diff` (erste minus zweite Strategie), `low`, `high` und `n`.
- `bootstrap`: `reps` und `level` der Intervalle in `differences`.
- `descriptive_effects`: Effektstärken ohne p-Werte, getrennt nach Regel und `answers`; je Maß `label`, `kendalls_w`,
  `n` und `pairs`.
- `control_k0`: je Strategie C1–C3 `diff` (Differenz zu K0 je gemeinsamem Kriterium und `total_four`), `r`,
  `median_diff`, `n_nonzero`; `null` ohne K0-Bewertung.
- `correlation`: je Retrieval-Metrik (`recall`, `reciprocal_rank`) Spearmans ρ zum Gesamtwert je Strategie (`rho`,
  `p`, `n`, `testable`) und `pooled` (dieses ohne `p`).
- `efficiency`: je Strategie `chunks`, `length_mean`, `length_median`, `context_tokens`, `index_mb`,
  `embedding_tokens`, `embedding_cost_usd`, `prompt_tokens_per_answer`, `completion_tokens_per_answer`,
  `cost_per_answer_usd`, `recall` und `answer_total`; K1 ohne Generierung, K0 nur mit Generierung und `answer_total`;
  `null`, wenn Chunk-Dateien oder `embed`-Einträge fehlen.
- `breakdown`: `type`, `difficulty` (Konstruktionsklasse) und `verdict` (Closed-Book-Urteil), je Gruppe `n`,
  `recall` und `total_score`.
- `ragas`: `means` und `nan_counts` je Strategie und Metrik; `effects` je Metrik mit `label`, `kendalls_w`, `n` und
  `pairs` (paarweise r), über die Fragen mit Wert in allen Strategien, ohne p-Werte.
- `ragas_agreement`: Schlüssel `<Metrik>~<Gegenstück>`, je Strategie und `pooled` mit `rho`, `n`, `testable`, ohne
  `p`; `rho` ist `null`, wenn eine Seite konstant ist.
- `ragas_stability`: je Metrik `n`, `mean_abs_diff`, `rho`, `share_equal`; nur wenn `ragas_scores_repeat.csv`
  vorliegt, also bei Pilot-Sets.
- `agreement`: `rows` (je Prüffrage, Kernpunkte und Kriterium mit `group`, `label`, `n`, `agreement`, `measure`, `ac`,
  `ac_ci`, `alpha`, `alpha_ci`, `dropped`), `n_codes`, `n_questions`, `reps`, `level` (Niveau der Intervalle,
  `config.AGREEMENT_CI_LEVEL`); `null` ohne abgeschlossene Zweitbewertung. `agreement_intra` und `agreement_llm` haben
  dieselbe Form (`agreement_llm` zusätzlich `model`), `null` ohne ihre Quelle.
- `hybrid`: `null` außerhalb des hybriden Laufs; sonst `n_human_questions`, `n_llm_questions`, `raters` (Antworten je
  `human`, `llm`) und `sensitivity` mit `human` (nur menschlich bewertete Fragen) und `llm` (alle Fragen, nur Sprachmodell), je
  `n_questions`, `descriptive` (`true`), `means` je Strategie und Kriterium, `test` (Friedman des Gesamtwerts als
  eigene Familie, Form wie in `confirmatory` ohne `label`; beschreibend, die p-Werte sind explorativ) und
  `differences` (je Paar des Gesamtwerts `mean_diff`, `low`, `high`, `n` wie in `differences`). Im hybriden Lauf vergleicht `control_k0` K0 mit den Werten des Sprachmodells für C1–C3.
- `notes`: entfallene Teile, Hinweise.

Fehlt `ragas_scores.csv`, sind `ragas` und `ragas_agreement` `null`, und die drei Tabellen `ragas`, `ragas_effects`,
`ragas_agreement` entfallen mit Hinweis.

`second_rater_disagreements.csv`, `intra_rater_disagreements.csv` und `llm_rater_disagreements.csv` liegen ebenfalls in
`output/` ([Zweitbewertung](#zweitbewertung)).

## Explorative Auswertung (`output/explore/`)

Modi (`reanalyse`, `preflight`, `prepare`, `generate`, `rate`, `ragas`, `analyse`, `classes`, `robustness`; [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md);
dazu für die [Robustheitsläufe](#robustheitsläufe-dataexplorerobust) `runs-preflight`, `runs-prepare`,
`runs-generate`, `runs-rate`, `runs-embed`, `runs-analyse`, [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md)); Verfahren:
[Evaluation](evaluation.md#explorative-auswertung). `src/explore.py` schreibt nur nach `config.EXPLORE_OUTPUT_DIR` =
`output/explore/` und nie in die Ordner von `analyse.py`; die Ausgaben von `analyse.py` bleiben bytegleich. Tabellen
und Abbildungen folgen den Regeln von [Auswertung](#auswertung-output) (Endgröße, IU-Tabellen, `\source{…}` und `\anmerkung{…}`), und
jeder Titel oder jede Anmerkung enthält „explorativ“ (Abbildungen tragen es klein oben rechts).

**Tabellen** (`output/explore/tables/<Name>.tex`):

| Name | Inhalt | Modus |
|---|---|---|
| `explore_retrieval_k` | Retrieval-Metriken je Strategie über `config.EXPLORE_KS`, Friedman mit p und p (Holm über alle Metriken und k) | `reanalyse` |
| `explore_budget` | Recall bei Kontextbudget je Strategie, beide Regeln („ganz“, „gekürzt“) in Zeilengruppen, Friedman mit p und p (Holm), Zahl der Fragen, deren erster Chunk das Budget übersteigt | `reanalyse` |
| `explore_equivalence` | TOST je Paar: mittlere Differenz, 90-%-Intervall, „kleinste Grenze“ (max(|untere|, |obere|), auf drei Stellen abgerundet; gleichwertig für jede größere Grenze), Urteil je Grenze (Intervall strikt innerhalb, an gerundeten Grenzen); Zeilen gemischter Satz und nur Sprachmodell | `reanalyse` |
| `explore_winloss` | Gewinne, Verluste und Gleichstände je Paar | `reanalyse` |
| `explore_cases` | Fallbeispiele mit Gesamtwert und Rang des ersten relevanten Chunks je Strategie | `reanalyse` |
| `explore_efficiency` | je Paar a − b die Zahlen von `reanalysis.efficiency` (siehe unten): Differenz der Kontext-Tokens und relativ, je mit 95-%-Intervall, Anteil „a kürzer“, Differenz des Gesamtwerts mit 90-%-Intervall | `reanalyse` |
| `explore_threshold` | je Strategie C1–C3 die Zahlen von `reanalysis.threshold` (siehe unten): AUC je Frage (Mittel) und gepoolt, Spannweite der Ähnlichkeit des besten relevanten Chunks und auf Rang k = 5, die Schwelle (Median auf Rang 5) und die Zahl der Fragen ohne Chunk oder mit mehr als `config.EXPLORE_THRESHOLD_MANY` Chunks darüber | `reanalyse` |
| `explore_stress_answers` | je Generator und k: Gesamtwert je Strategie, Kendalls W, p und p (Holm über die Zellen), Paardifferenzen mit 95-%-Intervall (zweite Zeile), n; nur Werte des Sprachmodells | `analyse` |
| `explore_stress_ragas` | Faithfulness und Response Relevancy je Generator und k (Mittel je Strategie, W); darunter Context Precision und Context Recall einmal je k | `analyse` |
| `explore_stress_k0` | je Generator und k: Strategie minus K0 über die vier gemeinsamen Kriterien mit 95-%-Intervall, n; Mittel von K0 in der Gruppenzeile | `analyse` |
| `explore_classes` | je Fragetyp und Konstruktionsklasse (n): C3 − C1 und C3 − C2 in der Hauptzelle und im gemischten Satz mit 90-%-Intervall, vorn/hinten über die sechs Zellen; Anmerkung mit den vier globalen Tests und dem Bewertereffekt | `classes` |
| `explore_classes_retrieval` | Langformat je Gruppe und Strategie: R@1, R@3, R@5, Tokens bei k = 1 und k = 5 | `classes` |
| `explore_classes_criteria` | Langformat je Gruppe und Strategie: die fünf Kriterien und der Gesamtwert, Mittel über die Zellen | `classes` |
| `explore_h2_within` | je Bedingung (gemischter Satz k = 5, sechs Zellen): Vorzeichentafel ΔRecall × ΔGesamtwert über alle Paare, Anteile folgt/gleich/gegenläufig bei ΔRecall ≠ 0, ρ | `robustness` |
| `explore_judge_checks` | je Prüffrage: Ereignis, beide/nur manuell/nur LLM/keiner, Positivübereinstimmung, n (72 Antworten); Kernpunkte gepoolt | `robustness` |
| `explore_judge_strategy` | Sprachmodell minus Mensch je Strategie und Differenz der Strategiedifferenzen je Paar mit 90-%-Intervall | `robustness` |
| `explore_finer` | je Satz: Anteil abgedeckter Kernpunkte und Ablehnungsquote je Strategie; je Paar Gewinne, Verluste, Gleichstände und exakter Vorzeichentest | `robustness` |
| `explore_router` | je Zelle und gemischter Satz: C1, C2, C3, Router nach Typ und nach Klasse, Orakel, Router minus beste Einzelstrategie mit 90-%-Intervall | `classes` |

**Abbildungen** (`output/explore/figures/<Name>.pdf`):

| Name | Inhalt | Modus |
|---|---|---|
| `explore_recall_k` | Recall@k je Strategie (C1–C3, K1 gestrichelt), k = 5 markiert | `reanalyse` |
| `explore_budget` | Recall bei Kontextbudget je Strategie nach der Regel `config.EXPLORE_BUDGET_FIGURE_RULE` („gekürzt“, in der Achsenbeschriftung genannt) | `reanalyse` |
| `explore_equivalence` | Paardifferenzen mit 90-%-Intervall und den Grenzen ±0,2/±0,25, der Mittelwert über dem Punkt (die Grenzen des Intervalls in der Tabelle); gemischter Satz und nur Sprachmodell; gemeinsame x-Spanne ±`config.FIGURE_DIFF_LIMIT` aller Paardifferenz-Abbildungen | `reanalyse` |
| `explore_winloss` | gestapelte Balken Gewinne/Gleichstände/Verluste je Paar | `reanalyse` |
| `explore_efficiency` | je Paar a − b (`config.EXPLORE_EFFICIENCY_PAIRS`): links die Differenz des Gesamtwerts (gemischter Satz, TOST-Intervall, Rahmen der Differenz-Abbildungen), rechts die Kontext-Tokens der ersten k = 5 Chunks relativ zur zweiten Strategie mit 95-%-Intervall; entfällt ohne Kontext-Tokens mit Hinweis ([ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md#nachtrag-30112026-effizienz)) | `reanalyse` |
| `explore_similarity` | Kosinus-Ähnlichkeit über den Rang (1 bis `config.EXPLORE_SIMILARITY_DEPTH`) für die Beispielfragen von `reanalysis.similarity`, ein Panel je Frage, C1 und C3 als Linien, relevante Chunks als offene Kreise, Top-5 des Hauptlaufs gestrichelt; entfällt ohne Beispielfrage mit Hinweis | `reanalyse` |
| `explore_stress_heatmap` | Gesamtwert je Strategie (Zeilen) und k (Spalten), ein Panel je Generator (Modellname ohne Snapshot-Datum), Werte beschriftet (Ziffernfarbe nach WCAG-Kontrast), eine Farbe über die Spannweite der Werte (`config.FIGURE_STRESS_HEAT_STEP`), fehlende Bedingung als Strich | `analyse` |
| `explore_stress_effect` | Paardifferenzen des Gesamtwerts (C1 − C2, C1 − C3, C2 − C3) je k mit dem gespeicherten 95-%-Intervall (`conditions.<Zelle>.pairs`), ein Panel je Generator, Gruppen je Paar, k von oben nach unten aufsteigend, Grenzen ±0,2/±0,25 zur Orientierung, fehlende Bedingung als Strich; ersetzt Kendalls W (30.11.2026, [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md)) | `analyse` |
| `explore_classes` | zwei Heatmaps (C3 − C1, C3 − C2), Zeilen Fragetypen und Konstruktionsklassen mit n, Spalten die sechs Zellen nach Generator; divergierende Farbe (Farbe der verglichenen Strategie bis Farbe von C3, Grau bei 0, Grenzen ±`config.FIGURE_CLASSES_HEAT_LIMIT`), Wert in jeder Zelle, fehlende Zelle weiß mit Strich | `classes` |
| `explore_classes_mechanism` | drei Felder je Gruppe, C3 − C1, je bei k = 1 (hohl) und k = 5 (gefüllt): Recall, Tokens der ersten k Chunks, Gesamtwert (Mittel über die Zellen der Generatoren mit diesem k, die Werte der Heatmap); die fünf Kriterien stehen in `explore_classes_criteria`; Nulllinien | `classes` |

`reanalysis.efficiency` ([ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md#nachtrag-30112026-effizienz); `null` ohne Kontext-Tokens, mit Hinweis): `pairs` je Paar `a-b` mit `tokens` (gepaarte
Differenz der Kontext-Tokens, `mean_diff`/`low`/`high`/`n`, 95 %), `relative` (`mean` = Verhältnis der Mittel minus eins,
`low`/`high` Bootstrap 95 %), `fewer` (Anteil der Fragen, bei denen a weniger braucht), `mean_tokens` (je Strategie)
und `quality` (Differenz a − b im Satz `score_set` mit dem TOST-Intervall); dazu `score_set`, `token_level`,
`quality_level`.

`reanalysis.similarity` (Illustration, keine Prüfung): `pair` (`config.EXPLORE_SIMILARITY_PAIR`), `depth`, `k`
(`config.TOP_K`) und `examples`, je Strategie des Paars höchstens eine Frage: die, bei der ihr reziproker Rang@k den der
anderen am weitesten übertrifft (bei Gleichstand die kleinere ID), mit `question_id`, `lead` und je Strategie `curves`
(`scores` Kosinus der ersten `depth` Chunks in Rangfolge, `relevant` nach der Relevanzregel des Hauptlaufs,
`first_relevant` 1-basiert oder `null`).

`reanalysis.threshold` (Gedankenexperiment, keine Prüfung; `null` ohne Rangfolgen): `k`, `many` und je Strategie in
`strategies` über jeden Chunk der vollen Rangfolge: `auc` (`per_question` für Fragen mit relevanten und irrelevanten
Chunks, `mean`, `median`, `n`, `pooled` über alle Fragen zusammen; Bindungen zählen halb), `best_relevant` und `at_k`
(`min`/`median`/`max` der Kosinus-Ähnlichkeit), `threshold` (Median von `at_k`) und `chunks_at_threshold`
(`per_question`, `zero`, `many`, `min`, `max`: Zahl der Chunks mit Ähnlichkeit mindestens `threshold`). Verfahren
beider Blöcke: [Evaluation](evaluation.md#explorative-auswertung); Entscheidung:
[ADR 0052, Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle).

**`output/explore/explore.json`**: sortierte Schlüssel, Gleitkommazahlen auf `config.JSON_DECIMALS` gerundet wie
`analysis.json`. Oberste Schlüssel: `reanalysis` (Retrieval-Kurven, Budget, TOST, Sensitivität, Gewinne/Verluste,
Fallbeispiele; `--mode reanalyse`) und `stress` (je Bedingung Mittel, Friedman mit W, p und n, Paardifferenzen, RAG
gegen K0, RAGAS; `--mode analyse`), `classes` (Fragegruppen, `--mode classes`), `robustness` (`--mode robustness`)
und `robust_runs` (`--mode runs-analyse`); jeder Block kennzeichnet sich als explorativ, fehlende Bedingungen stehen als
Hinweis darin. Ein Modus ersetzt nur seinen eigenen Schlüssel.

`reanalysis` im Einzelnen: `label` (`"explorativ"`), `p_values` (`"unkorrigiert; Holm je Familie in p_holm"`); `retrieval` mit `label`, `question_ids`, `n_questions`, `ks`, `budgets`,
`means` (Strategie → k → `recall`/`hit`/`reciprocal_rank`/`ndcg`), `budget` (Strategie → Budget → Recall, Regel „ganz“), `budget_rules` (Regel `whole` = „ganz“, `truncate` = „gekürzt“, `config.EXPLORE_BUDGET_RULES` → `means`, `friedman` je Budget mit `p_holm`), `first_over_budget` (Strategie → Budget → Zahl der Fragen, deren erster Chunk das Budget übersteigt), `holm` (Größe je Familie `retrieval`, `budget`),
`friedman` (je k, Recall), `friedman_budget` (je Budget) und `tests` (Metrik → k → `kendalls_w`, `p` unkorrigiert, `p_holm` (Holm über alle Metriken und k),
`n`; Friedman über C1–C3, `null` wenn nicht testbar); `first_rank` (Strategie → Frage → Rang des ersten relevanten
Chunks in der vollständigen Rangliste, `null` ohne relevanten Chunk); `answers` mit `hybrid` (gemischter Satz
`scores.csv`) und `llm` (`llm_rater/scores.csv`; fehlt mit Hinweis, wenn die Datei fehlt), je mit `label` und
`pairs`, je Paar `C1-C2`, `C1-C3`, `C2-C3`: `tost` (`mean_diff`, `low`, `high`, `n`, `equivalent` je Grenze, an den gerundeten Grenzen strikt geprüft, `smallest_margin` = max(|low|, |high|) der gerundeten Grenzen), `min_detectable` (`single`,
`bonferroni`), `win_loss` (`wins`, `losses`, `ties`); `cases` (die `config.EXPLORE_CASES` Fragen mit der größten
Spannweite: `question_id`, `range`, `scores`, `recall` (R@5), `first_rank` je Strategie) mit `cases_source`;
`notes`.

`stress` im Einzelnen (`--mode analyse`): `label` (`"explorativ"`), `p_values` (`"unkorrigiert; Holm je Familie in p_holm"`), `ci_level`
(`config.ANALYSIS_CI_LEVEL`), `rater` (`config.LLM_RATER_MODEL`), `preflight` (`time`, `luna_changed`,
`judge_changed`, `rerate_main_k5`, `weak_model` und `dropped` der gespeicherten Vorabprüfung), `generators` (`luna` →
`config.LLM_MODEL`, `mini` → das schwache Modell), `ks`; `conditions` je Zelle `luna-k1` … `mini-k5` (die Zelle
`luna-k5` immer, aus der Quelle, die die Vorabprüfung festlegt): `generator`, `model`, `k`, `source` (`scores` und
`ragas` je Metrik: Pfad relativ zum Checkout, z. B. `data/evaluation/llm_rater/scores.csv` oder
`data/explore/main-k5/scores.csv`; bei einer mit `--drop` verworfenen Bedingung `{"dropped": true}`), `missing`
(`true`, wenn die Bewertung fehlt oder die Bedingung verworfen ist; dann ohne Kennzahlen), `n`
(gepaarte Fragen), `means` (Strategie → Kriterien, `total_score`, `total_four`), `friedman` (`statistic`,
`kendalls_w`, `p`, `n`, `testable`), `pairs` (`C1-C2`, `C1-C3`, `C2-C3`: `mean_diff`, `low`, `high`, `n`), `ragas`
(Faithfulness und Response Relevancy: `n`, `means` je Strategie, `friedman`); `context` (k → Context Precision und
Context Recall wie `ragas`) mit `context_sources`; `k0` je Generator: `missing`, `source`, `n`, `means` (Kriterien,
`total_score`, `total_four`), `rag_minus_k0` (k → Strategie → `mean_diff`, `low`, `high`, `n` über `total_four`)
und `criteria_diff` (k → Strategie → Kriterium → mittlere Differenz); `effect` (Generator → k → Kendalls W, `null`
bei fehlender Bedingung); `holm` (Größe je Familie: `answers`, `ragas` je Metrik, `context` je Metrik); jedes `friedman`
der Zellen, ihrer RAGAS-Metriken und der Kontextmetriken trägt `p_holm`; `notes` (fehlende Dateien je Bedingung, RAGAS oder K0).

`classes` im Einzelnen (`--mode classes`): `label`, `p_values` („unkorrigiert; Holm über die vier globalen Tests“),
`ci_level`, `cells` (die sechs Zellen), `generators`, `groups` (Gliederung → Gruppe → n), `differences` (Gliederung →
Gruppe → `n`, `comparisons` → `C3-C1`/`C3-C2` → `cells` (Zelle → Mittel oder `null`), `ahead`, `behind`,
`available`), `main_ci` und `mixed_ci` (Gliederung → Gruppe → Vergleich → `mean_diff`, `low`, `high`, `n`),
`interaction` (`type/C3-C1` usw. → `h`, `epsilon_sq`, `p`, `p_holm`, `n`, `groups`, `testable`), `retrieval`
(Gliederung → Gruppe → Strategie → `recall@k`, `tokens@k`), `criteria` (Gliederung → Gruppe → Strategie → Kriterium,
`cells_used`), `router` und `router_by_class` (Zelle bzw. `mixed` → `best_single`, `means`, `router`, `oracle`,
`choices`, `router_minus_best`, `oracle_minus_best`, `n`; `null` bei fehlender Zelle), `judge_effect` (Vergleich →
`mean_diff`, `low`, `high`, `n`; `null` ohne Werte beider Bewerter), `sources` (Dateien des Stresstests und unter
`main` die des Hauptlaufs, relativ zum Checkout), `notes`.

`robustness` im Einzelnen (`--mode robustness`): `label`, `ci_level`, `generators`; `h2_within` mit `mixed`
(gemischter Satz, k = 5) und `cells` (Zelle → dasselbe oder `null`): `k`, `n_pairs`, `signs` (ΔRecall `-`/`0`/`+` →
ΔGesamtwert `-`/`0`/`+` → Zahl), `differing`, `follows`, `same_answer`, `opposite`, `shares`, `rho`, `pairs` (je Paar
dasselbe); `judge_checks` mit `n_answers`, `checks` (Prüffrage → `event`, `both`, `human_only`, `llm_only`,
`neither`, `positive_agreement`, `n`) und `points` (gepoolt); `judge_strategy` mit `n_questions`, `strategies`
(Strategie → Sprachmodell minus Mensch: `mean_diff`, `low`, `high`, `n`) und `pairs` (Differenz der
Strategiedifferenzen); `finer` je Satz (`hybrid`, `llm`): `strategies` (Strategie → `coverage` = Kernpunkt-Anteil,
`declines`, `decline_rate`, `n`) und `pairs` (`wins`, `losses`, `ties`, `n`, `p` des exakten Vorzeichentests); `sources`,
`notes`. Kein Eintrag enthält einen verblindeten Code.

`robust_runs` im Einzelnen (`--mode runs-analyse`, [ADR 0053](../adr/0053-explorative-robustheitslaeufe.md)): `label`, `p_values`, `ci_level`, `judge`;
ein fehlender Lauf ist in seinem Block `null` und steht als Hinweis in `notes`; `noise` (je Vergleich
in `config.ROBUST_NOISE_COMPARISONS`, Schlüssel `<Lauf>-vs-<Lauf>`: `runs` (die beiden Läufe), `n` (gepaarte Fragen), je Strategiepaar die Änderung der gepaarten Differenz mit 90-%-Intervall (`pairs`), die Differenz selbst im zweiten Lauf (`reference`) und im ersten (`compared`, für `explore_noise.pdf`; seit 30.11.2026), `strategies` (je Strategie erster minus zweiter Lauf), `band` (Rauschband = größter Betrag eines Intervallendes in `pairs`), `within_margin` (je TOST-Grenze, ob das Band darunter liegt), dazu
`retest` je Antwort: `equal` (Anteil gleicher Gesamtwerte), `mean_abs_diff`, `ac2` (Gwets AC2) mit `ac2_ci`, `n`, `n_questions`), `c3tok` (je Lauf `c3tok-luna`/`c3tok-mini`: `generator`, `n`, `means`, `pairs` C3
tokengleich gegen C1, C2 und C3 bei k = 5 derselben Zelle, `tokens` als Tokenkontrolle, `groups` je Fragegruppe), `judge2` (`model`; `agreement` mit `judge1_human`, `judge2_human`, `judge2_judge1` in der Form wie
`agreement_llm` in `analysis.json`; `strategy` und `judge_vs_human` mit den Strategie-Differenzen je Richter; `groups` je Fragegruppe; `k0` RAG gegen K0), `embedding`
(`large` und `small`, je Retrieval-Kurven und Budget in der Form von `reanalysis.retrieval` ohne `budget_rules` und `first_over_budget`, mit `config.EMBED_SMALL_MODEL` neben dem großen Modell, Friedman mit Holm; `large_model`, `small_model`), `groups` (Gliederung → Gruppe → Zahl der Fragen), `sources`,
`notes`.

**Tabellen der Robustheitsläufe** (`output/explore/tables/`, Modus `runs-analyse`): `explore_noise` (Rauschband je
Vergleich und Paar, Test-Retest), `explore_c3tok` (C3 tokengleich gegen C1/C2), `explore_judge2` (Übereinstimmung
Richter 2), `explore_judge2_strategy` (Strategie-Differenzen je Richter), `explore_embedding` (Retrieval mit dem kleinen
Embedding).

**Abbildungen der Robustheitsläufe** (`output/explore/figures/`, Modus `runs-analyse`, [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md));
eine Abbildung ohne Werte entfällt mit Hinweis in `notes`:

| Name | Inhalt |
|---|---|
| `explore_noise` | je Strategiepaar die Differenz des Gesamtwerts im Hauptlauf, in der Wiederholung der Bewertung und in der Wiederholung der Generierung nebeneinander, je mit 90-%-Intervall, im gemeinsamen Rahmen der Differenz-Abbildungen |
| `explore_judge2` | links je Strategiepaar die Differenz unter dem Menschen (24 Fragen), Richter 1 und Richter 2 (48); rechts RAG − K0 je Strategie unter beiden Richtern, eigene Achse ab 0 |
| `explore_c3tok` | C3 tokengleich minus C1, C2 und C3 (k = 5) mit 90-%-Intervall, ein Panel je Generator |
| `explore_embedding` | Recall@k über k je Strategie (K1 gestrichelt), ein Panel je Embedding-Modell, gemeinsame y-Achse, k = 5 markiert |

**Set-Ordner des Stresstests** (`config.EXPLORE_DIR` = `data/explore/<Bedingung>/`, Bedingungen `luna-k1`, `luna-k3`,
`mini-k1`, `mini-k3`, `mini-k5`; `luna-k5` nur, wenn die Vorabprüfung ein geändertes `gpt-6-luna` meldet, `main-k5`
nur, wenn sie allein einen geänderten Richter meldet): je
Bedingung ein Ordner im Aufbau eines [Pilot-Sets](#pilot-sets) mit denselben Dateinamen und Formaten. Veraltete Sets
(etwa mit einem früheren Modellstand erzeugt) gehören nach `data/explore/superseded/`
(`config.STRESS_SUPERSEDED_DIR_NAME`): die Auswertung liest sie nie, ihre Einträge zählen aber weiter zum Ausgegebenen.
`explore.py --mode prepare` legt ihn einmal an (ein vorhandener Ordner wird verweigert; gebaut in einem temporären
Ordner und erst am Ende umbenannt) und prüft vorher, dass Fragen und Ground Truth des Hauptlaufs dem Einfrieren
(`catalogue_freeze.json`), `key_points.csv` dem `key_points`-Eintrag und `retrieved_results.csv` dem letzten
`retrieve`-Eintrag entsprechen. Inhalt nach `prepare`:

- `questions.csv`, `ground_truth.csv`, `key_points.csv`, `catalogue_freeze.json`: bytegleiche Kopien aus dem
  Hauptlauf;
- `retrieved_results.csv`: je Frage und Strategie die Zeilen mit Rang 1 bis k der Top-5-Liste des Hauptlaufs, in
  dessen Reihenfolge und Format (kein neues Retrieval; bei k = 5 bytegleich);
- `runs.jsonl`: (1) der `key_points`-Eintrag des Hauptlaufs unverändert übernommen (das Einfrieren geschah einmal,
  dort; er hasht `key_points.csv` und die `scoring_items.jsonl` des Hauptlaufs); (2) `explore_copy` mit den Hashes
  der Quellen (`inputs_sha256`) und der Kopien (`outputs_sha256`), die gleich sind; (3) `explore_prefix` mit
  `inputs_sha256` (Fragen und Ground Truth des Sets, Chunk-Dateien C1–C3), `outputs_sha256`
  (`retrieved_results.csv` des Sets), `condition`, `k` und `source_sha256` (die `retrieved_results.csv` des
  Hauptlaufs). Einen `retrieve`- oder `generate`-Eintrag gibt es nicht: diese Schritte liefen für das Set nicht.

`explore.py --mode generate --condition NAME` schreibt `generated_answers.csv` (nur `mini-k5` auch
`generated_answers_control.csv` mit K0, Closed-Book-Prompt), `generation_journal.jsonl` und einen `generate`-Eintrag
in `runs.jsonl`, im Format des Hauptlaufs ([Laufprotokoll](#laufprotokoll)); `sources` nennt die k Chunks des Präfixes.
Kopf des Journals und Eintrag tragen das tatsächlich verwendete `model`, `reasoning_effort` (`null` beim schwachen
Modell: das Feld wird nicht gesendet) und `seed`, `cost_usd` zum Preis des Modells der Bedingung, und zusätzlich
`top_k`, `retrieval_step` (`explore_prefix`), `with_control`, `strict_fingerprint`, `price_per_mtok` (Eingabe, Ausgabe
in USD je 1 Mio. Tokens), `condition` und `label` (`explorativ`); beim schwachen Modell (`strict_fingerprint`
`false`) zählt `system_fingerprints` die Antworten je gemeldetem Fingerprint (`system_fingerprint` ist dann `null`,
sobald es mehrere gab). Diese Felder fehlen im Eintrag des Hauptlaufs; mit den Standardwerten schreibt `generate.py`
Journal und Eintrag unverändert (der Hauptlauf verweigert andere Werte, ebenso Laufprotokolle des Hauptlaufs als
Ziel; `strict_fingerprint` `false` nur für das schwache Modell). Vor dem ersten bezahlten Aufruf prüft `generate`:
sauberer Arbeitsbaum (der Eintrag nennt genau den gelaufenen Code, ADR 0050); `preflight.json` liegt vor, nennt
die Bedingung, ist nicht über dem Budget und hat sie nicht verworfen; die Generierungszeile der Schätzung für die
Bedingung × `STRESS_COST_MARGIN` plus das bisher Ausgegebene bleibt unter `STRESS_BUDGET_USD`; das Modell hat dieselbe Erstellzeit wie dort; jede schon erzeugte Bedingung mit demselben Modell lief
mit derselben Erstellzeit (`model_created`; sonst sind diese Sets neu zu erzeugen); das `source_sha256` des
`explore_prefix`-Eintrags gleicht der Ausgabe des letzten `retrieve`-Eintrags des Hauptlaufs (fehlt sie, bricht
`generate` ab); alle Bedingungen des schwachen Modells laufen mit demselben Modell.

`preflight.json` (`config.STRESS_PREFLIGHT_FILE`, im Ordner der Sets; `explore.py --mode preflight` ersetzt es und
benennt das vorige in `preflight.<Zeitpunkt>.json` um):
`label` (`explorativ`), `time` (UTC, ISO 8601), `luna_changed`, `judge_changed`, `weak_model` (das schwache Modell
oder das Ersatzmodell, das alle `mini-*`-Bedingungen verwenden), `estimate_usd` (mit Aufschlag), `budget_usd`
(`STRESS_BUDGET_USD` zur Zeit der Prüfung), `over_budget` (`estimate_usd` > `budget_usd`: `prepare` und alle
bezahlten Schritte verweigern), `dropped` (mit `--drop N` verworfene Bedingungen, die ersten N von
`STRESS_DROP_ORDER`; sonst leer), `conditions` (ohne die verworfenen), `rerate_main_k5`, `created` (je Modell
Erstellzeit im Hauptlauf und jetzt) und `estimate` (Zeilen je Bedingung, `raw_usd`, `total_usd`). Der übernommene
`key_points`-Eintrag in `runs.jsonl` jedes Sets trägt zusätzlich `"copied_from": "main"`.

`explore.py --mode rate --condition NAME` bewertet die Antworten des Sets allein mit dem Sprachmodell (dieselben
Einstellungen, Prompts und Regeln wie `llm_rater.py`, Umfang `all`) und schreibt, in den Formaten des Hauptlaufs:
`scoring_sheet.csv`, `scoring_key.csv`, `scoring_packet.md`, `scoring_items.jsonl` und einen `scaffold`-Eintrag
(Blindgerüst, `evaluate_answers.scaffold`; Paket und Item-Datei wie im Hauptlauf nicht versioniert);
`llm_rater/scoring_checks.csv`, `llm_rater/scoring_sheet.csv`, `llm_rater/llm_rater_journal.jsonl` und einen
`llm_rater`-Eintrag; `scores.csv` im Format von `data/evaluation/llm_rater/scores.csv` (`SCORES_HEADER`, abgeleitet
wie dort mit `hybrid.llm_scores`: jede Zeile des Bogens gleich dem, was ihre Prüfungen ergeben) und einen
`explore_scores`-Eintrag (`inputs_sha256`: Bogen und Prüfungen des Sprachmodells, Schlüssel, Kernpunkte;
`outputs_sha256`: `scores.csv`; `condition`, `rater` `llm`, `label` `explorativ`). Nur `mini-k5`, `luna-k5` und `main-k5` zusätzlich K0:
`scoring_items_control.jsonl`, `scoring_sheet_control.csv` und `scaffold`-Eintrag über K0
(`control_k0.scaffold_control`), `llm_rater/scoring_checks_control.csv`, `llm_rater/scoring_sheet_control.csv`,
`llm_rater/llm_rater_control_journal.jsonl` und `llm_rater_control`-Eintrag, `scores_control.csv` und
`summarise_control`-Eintrag (`hybrid.llm_control_scores`, wie `hybrid.py --mode summarise-control`).
Die Kernpunkte gelten als eingefroren, wenn der übernommene `key_points`-Eintrag die `scoring_items.jsonl` des
Hauptlaufs (unter `--root`, per Pfad, keine Kopie) und die `key_points.csv` des Sets so hasht, wie sie jetzt sind
(`freeze_items_file`; Hauptlauf und Pilot-Sets prüfen weiter ihre eigene Item-Datei). Vor dem ersten bezahlten
Aufruf prüft `rate`: sauberer Arbeitsbaum; `preflight.json` nennt die Bedingung; ein `generate`-Eintrag liegt vor
und trägt Modell und Erstellzeit der Vorabprüfung (bei `main-k5` das `source_model_created` von
`explore_main_answers`);
der Richter hat die Erstellzeit der Vorabprüfung und jedes schon bewertete Set lief mit ihr; die Neuschätzung aus den
Antwortlängen des Sets (`completion_tokens` in `generated_answers.csv` gegen den Mittelwert des Hauptlaufs) ×
`config.STRESS_COST_MARGIN` plus das bisher Ausgegebene bleibt unter `config.STRESS_BUDGET_USD`. Ausgegeben ist
die `cost_usd` aller Einträge der Sets und dazu jedes Journal, das kein Eintrag deckt (ein abgebrochener, nicht
wiederholter Lauf; gedeckt heißt: ein Eintrag hasht das Journal in `outputs_sha256`, seine `cost_usd` zählt dann
jede journalisierte Antwort, also nichts doppelt). Ein Schritt mit Eintrag läuft nach einem Abbruch nicht noch
einmal; deckt der Eintrag seine Dateien nicht oder passt er nicht (etwa ein `llm_rater`-Eintrag mit anderem
`scope`), bricht `rate` ab; ein fertig bewertetes Set wird verweigert.

**Neubewertung der Zelle k = 5** (`config.STRESS_MAIN_K5_CONDITION` = `main-k5`): findet die Vorabprüfung den
Richter seit dem Hauptlauf geändert, das Antwortmodell aber nicht (`rerate_main_k5`), gehört `main-k5` zu ihren
Bedingungen. `prepare` legt das Set nur dann an (sonst Abbruch) und kopiert zusätzlich bytegleich
`generated_answers.csv` (C1–C3), `generated_answers_control.csv` (K0 von `gpt-6-luna`) und `retrieved_results.csv`
des Hauptlaufs, nachdem es geprüft hat, dass beide Antwortdateien die Ausgabe des letzten `generate`-Eintrags des
Hauptlaufs sind. Statt `explore_prefix` steht in
`runs.jsonl` ein Eintrag `explore_main_answers`: `inputs_sha256` wie bei `generate` (Fragen und Ground Truth des
Sets, Chunk-Dateien), `outputs_sha256` (die drei Kopien), `condition`, `k`, `source_sha256` (die Dateien des
Hauptlaufs nach Name) und `source_model_created` (Erstellzeit des Antwortmodells im Hauptlauf). Einen
`generate`-Eintrag gibt es nicht; `generate` verweigert `main-k5`, das Blindgerüst prüft diesen Eintrag
(`evaluate_answers.scaffold(answers_step=…)`, für K0 `control_k0.scaffold_control(answers_step=…)`). `rate`
bewertet es wie jede Bedingung und dazu K0 wie in `mini-k5` (`scores_control.csv`), damit RAG gegen K0 für
`gpt-6-luna` nie zwei Richter mischt. Solange `main-k5` fehlt,
verweigert jeder Richter-Schritt jeder Bedingung (`explore_sets.require_main_k5`). Welche Datei die Zelle k = 5
der Auswertung liefert, sagt `explore_sets.k5_cell_scores_file(preflight)`, für K0
`explore_sets.k0_cell_scores_file(preflight)`, in dieser Rangfolge: bei geändertem Antwortmodell `luna-k5/scores.csv`
und `luna-k5/scores_control.csv` (`luna-k5` erzeugt C1–C3 und K0 mit dem jetzigen `gpt-6-luna`, bewertet vom
jetzigen Richter, auch wenn sich der Richter mitgeändert hat; dann gibt es kein `main-k5`); bei nur geändertem
Richter `main-k5/scores.csv` und `main-k5/scores_control.csv`; sonst `data/evaluation/llm_rater/scores.csv` und
`data/evaluation/scores_control.csv`. Letztere ist allein vom Sprachmodell bewertet (ADR 0051): `hybrid.py --mode
summarise-control` leitet sie aus `llm_rater/scoring_sheet_control.csv` und `llm_rater/scoring_checks_control.csv`
gegen `llm_rater/scores.csv` ab, und ihr `summarise_control`-Eintrag hasht genau diese Dateien und `key_points.csv`.
`prepare` ohne `--condition` legt die Bedingungen der gespeicherten Vorabprüfung an.

`explore.py --mode ragas --condition NAME` bewertet die Antworten C1–C3 des Sets mit RAGAS (dieselben Einstellungen
wie `ragas_eval.py`, Kontexte aus `sources`) und schreibt `ragas_scores.csv` im Format des Hauptlaufs (alle vier
Spalten), `ragas_scores_journal.jsonl` und einen `ragas`-Eintrag. Gemessen werden nur die Metriken der Bedingung
(`ragas_metrics`): `config.STRESS_RAGAS_ANSWER_METRICS` überall, `config.STRESS_RAGAS_CONTEXT_METRICS` nur in
`luna-k1`, `luna-k3` und `main-k5` (dort alle vier, es ersetzt die RAGAS-Zelle k = 5) sowie in `luna-k5`, wenn auch
der Richter sich geändert hat. Eine nicht gemessene Metrik ist eine leere Zelle mit `<Metrik>: nicht gemessen (ADR
0052)` (`config.STRESS_RAGAS_NOT_MEASURED`) in `nan_reasons`; `nan_counts` zählt sie nicht. Bei einer Teilmenge hat
der Eintrag zusätzlich `metrics` (die gemessenen) und `not_measured`, der Start des Journals `metrics`; dazu immer
`condition` und `label` (`explorativ`), und `scores.csv` steht in `inputs_sha256`. Mit den Standardwerten schreibt
`ragas_eval.py` Datei, Journal und Eintrag unverändert; der Hauptlauf verweigert die Parameter der Sets. Vor dem
ersten bezahlten Aufruf prüft `ragas`: sauberer Arbeitsbaum; `preflight.json` nennt die Bedingung; der Eintrag der
Antworten (`generate`, bei `main-k5` `explore_main_answers`: er muss Antworten und Rangliste als Ausgaben so hashen,
wie sie jetzt sind, und Modell und Erstellzeit der Vorabprüfung tragen) und der `explore_scores`-Eintrag über die jetzige `scores.csv` liegen vor (RAGAS nach der
Bewertung, statt des Hinweises der Pilot-Sets); `main-k5` ist angelegt, wenn der Richter sich geändert hat; der
RAGAS-Richter hat die Erstellzeit der Vorabprüfung und jedes schon mit RAGAS bewertete Set lief mit ihr; die
Neuschätzung (`explore_sets.ragas_estimate`, nur für die noch nicht journalisierten Antworten) × Aufschlag plus das
bisher Ausgegebene bleibt unter `config.STRESS_BUDGET_USD`. Ein Neustart nimmt jede journalisierte Bewertung und ruft
die API für keine davon; eine vorhandene `ragas_scores.csv` wird verweigert.

## Pilot-Sets

Pilotproben liegen in `config.PILOT_DIR` = `data/pilot/`; sie sind **nicht** Teil des Fragenkatalogs. Ein Set ist ein
Ordner mit den Dateien der Evaluation unter denselben Namen und Formaten. Das Retrieval eines Sets läuft über
`scripts/difficulty_probe.py DIR` (schreibt auch K1); die übrigen Schritte nehmen `--set DIR`, `evaluate_answers.py`
dazu `--limit N` für die ersten N Fragen. Das Laufprotokoll heißt `config.PILOT_RUNS_FILE_NAME` = `runs.jsonl` und
hat die Einträge von `embedding_runs.jsonl` und `generation_runs.jsonl` ([Laufprotokoll](#laufprotokoll)); die
Auswertung liegt in `DIR/output/`. Eine Closed-Book-Prüfung gibt es für Pilot-Sets nicht.

| Set | Zweck | IDs | Korpus |
|---|---|---|---|
| `data/pilot/e2e/` | aktueller Vortest der ganzen Pipeline; nur Abschnitte außerhalb des Stichprobenplans | `E01`–`E16` | e2e |
| `data/pilot/e2e_jonas/` | Übungskopie von `e2e` (alle Fragen und Antworten); bewertet mit `--limit 3` (9 Codes, dieselben wie in `e2e`) | `E01`–`E16` | e2e |
| `data/pilot/` | Probe 1, historisch | `P01`–`P08` | Vue |
| `data/pilot/hard/` | Probe 2, historisch; blinde Annotation ([ADR 0027](../adr/0027-blinde-annotation.md)) | `H01`–`H16` | Vue |
| `data/pilot/hard_posthoc/` | dieselben Fragen mit nachträglich ergänzter Annotation, nur Sensitivität | `H01`–`H16` | Vue |
| `data/pilot/hard/history/` | `ground_truth_b75d188.csv`: blinde Annotation mit den IDs des älteren Vue-Korpus | `H01`–`H16` | Vue (`b75d188`) |

Die Vue-Sets entstanden vor [ADR 0038](../adr/0038-korpus-e2e.md); ihre Abschnitts- und Chunk-IDs gibt es im
e2e-Korpus nicht, sie lassen sich darauf nicht neu ausführen und bleiben als Aufzeichnung erhalten. Vorhandene Dateien
und gelaufene Schritte je Set: [Experiment-Protokoll](experiment-record.md#pilot-sets); Ergebnisse:
[Pilot e2e](experiment-record.md#pilot-e2e-1920102026), Vue-Proben im
[Experiment-Protokoll Vue](experiment-record-vue.md#pilotproben-auf-dem-erweiterten-korpus-14102026).

## Versioniert und ignoriert

Einzige vollständige Liste der Datenartefakte nach `.gitignore`; alles, was hier nicht als ignoriert steht, ist
versioniert, sobald es existiert. Ignoriert sind Dateien, die sich aus versionierten Daten neu erzeugen lassen;
versioniert sind Primärdaten, die kein Lauf exakt wiederholt (Antworten, [ADR 0033](../adr/0033-antwortmodell.md);
Fragevektoren und Retrieval-Ergebnisse des Hauptlaufs, [ADR 0045](../adr/0045-retrieval-ergebnisse-versioniert.md)),
und alles, was Jonas schreibt oder entscheidet.

| Pfad | Inhalt | Format | Status |
|---|---|---|---|
| `docs/corpus_snapshot.txt`, `docs/corpus_manifest.csv` | Snapshot-Datensatz, Korpusmanifest | [Korpus](#korpus) | versioniert |
| `data/raw/e2e_docs_snapshot/` | Rohseiten des Snapshots | [Korpus](#korpus) | versioniert ([ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)) |
| übrige Ordner in `data/raw/` (z. B. `vue_docs_snapshot/`) | alter Vue-Snapshot, nur lokal | – | ignoriert (`data/raw/*`) |
| `data/processed/` | `documents.jsonl`, `sections.jsonl`, `section_index.md`, `chunks_*.jsonl` | [Korpus](#korpus), [Fragen](#fragen-und-ground-truth), [Chunks](#chunks) | ignoriert (entstehen bitgleich neu); versioniert sind `.gitkeep`, das Laufprotokoll `embedding_runs.jsonl` ([ADR 0045](../adr/0045-retrieval-ergebnisse-versioniert.md)) und die Chunk-Vektoren `embeddings_c1.npz`, `embeddings_c2.npz`, `embeddings_c3.npz`, `embeddings_k1.npz` ([Vektoren](#vektoren), [ADR 0048](../adr/0048-korpus-und-chunk-vektoren-versioniert.md)) |
| `data/processed/archive_vue_2026-10-18/` | Vue-Chunks, -Vektoren, -Laufprotokoll und alter Chroma-Index ([Experiment-Protokoll Vue](experiment-record-vue.md#embedding-vuejs)) | [Laufprotokoll](#laufprotokoll) | ignoriert; versioniert nur `embedding_runs.jsonl` (Kosten der Vue-Läufe) |
| `chroma_db/` (auch `*.chroma`) | Chroma-Index; `embed.py` baut ihn aus den versionierten Vektoren ohne API-Aufruf | [Vektoren](#vektoren) | ignoriert (ganzer Ordner, kein `.gitkeep`) |
| `data/evaluation/questions.csv`, `ground_truth.csv`, `catalogue_plan.csv`, `catalogue_review.csv`, `closed_book_screen.csv`, `catalogue_overlap.csv`, `catalogue_freeze.json` | Fragenkatalog und seine Aufzeichnungen | [Fragen](#fragen-und-ground-truth) | versioniert |
| `data/evaluation/catalogue_prep_block1.md` … `catalogue_prep_block6.md`, `data/evaluation/scoring_cheatsheet.md` | offengelegte KI-Hilfen von Claude: Vorbereitungsblätter je Schreibblock des Katalogs ([Katalog bauen](../how-to/build-the-question-catalogue.md), [ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md)) und Spickzettel der Bewertungsregeln (ohne Fragen, Antworten und Kernpunkte) | Markdown, frei | versioniert |
| `data/evaluation/archive_vue/catalogue_plan.csv` | unbenutzter Vue-Plan ([ADR 0039](../adr/0039-stichprobenplan-e2e.md)) | [Fragen](#fragen-und-ground-truth) | versioniert |
| `data/evaluation/query_embeddings.npz`, `retrieved_results.csv`, `retrieved_results_control.csv`, `retrieval_scores.csv`, `retrieval_scores_control.csv` | Fragevektoren und Retrieval-Ergebnisse des Hauptlaufs | [Vektoren](#vektoren), [Retrieval](#retrieval-ergebnisse) | versioniert ([ADR 0045](../adr/0045-retrieval-ergebnisse-versioniert.md)) |
| `data/evaluation/generated_answers.csv`, `generated_answers_control.csv`, `generation_runs.jsonl`, `generation_journal.jsonl` | Antworten C1–C3 und K0, Laufprotokoll, Journal der API-Antworten | [Antworten](#antworten), [Laufprotokoll](#laufprotokoll) | versioniert ([ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)) |
| `data/evaluation/scoring_sheet.csv`, `scoring_key.csv`, `key_points.csv`, `scoring_checks.csv` | Primärdaten der Bewertung C1–C3 | [Bewertung](#bewertung) | versioniert |
| `data/evaluation/scoring_items_control.jsonl`, `scoring_sheet_control.csv`, `scoring_checks_control.csv` | Bewertung K0 | [Kontrolle K0](#kontrolle-k0) | versioniert |
| `data/evaluation/scoring_packet.md`, `scoring_items.jsonl`, `scores.csv`, `scores_control.csv`, `llm_rater/scores.csv` | Lesepaket, Daten der Bewertungsseite (vom Scaffold wiederherstellbar), entblindete Werte | [Bewertung](#bewertung) | ignoriert |
| `data/evaluation/ragas_scores.csv`, `ragas_scores_journal.jsonl` | RAGAS-Werte der Antworten C1–C3, einmal erzeugt ([ADR 0047](../adr/0047-ragas-als-triangulation.md)), und ihr Journal mit allen Richteraufrufen | [RAGAS](#ragas) | versioniert ([ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)) |
| `data/evaluation/second_rater_sample.csv`, `data/evaluation/hybrid_extra_sample.csv`, `data/evaluation/second_rater/` (alle Dateien; im Hauptlauf nicht angelegt) | Zweitbewertung, Zusatzfragen der hybriden Bewertung (die Items von R2 sind nach dem Bewerten nicht mehr neu erzeugbar) | [Zweitbewertung](#zweitbewertung) | versioniert |
| `data/evaluation/intra_rater/` (alle Dateien; im Hauptlauf nicht angelegt), `data/evaluation/llm_rater/` (alle Dateien außer `scores.csv`) | Wiederholungssatz mit Schlüsseldatei und LLM-Gegenprobe mit Journal | [Zweitbewertung](#zweitbewertung) | versioniert (der Schlüssel erst nach `--mode close --repeat`, [Ablauf](../how-to/run-the-experiment.md#zweitbewertung)) |
| `data/pilot/**/` | Dateien der Pilot-Sets, auch `ragas_scores*.csv`, `second_rater_sample.csv`, `second_rater/`, `intra_rater/`, `llm_rater/` | [Pilot-Sets](#pilot-sets) | versioniert, außer den zwei folgenden Zeilen |
| `data/pilot/**/query_embeddings.npz`, `scoring_packet.md`, `scoring_items.jsonl`, `scores.csv`, `scores_control.csv` | dieselben Dateien wie im Hauptlauf | [Vektoren](#vektoren), [Bewertung](#bewertung) | ignoriert, außer `data/pilot/**/second_rater/scoring_items.jsonl` |
| `data/pilot/**/output/` | Auswertung eines Pilot-Sets (`analyse.py --set`), auch die Abweichungslisten | [Auswertung](#auswertung-output) | ignoriert |
| `output/tables/*.tex`, `output/analysis.json`, `output/llm_rater_disagreements.csv` (`second_rater_disagreements.csv` und `intra_rater_disagreements.csv` nur, wenn es die Ordner gibt; im Hauptlauf nicht) | Tabellen, Kennzahlen und Abweichungslisten der Auswertung | [Auswertung](#auswertung-output), [Zweitbewertung](#zweitbewertung) | versioniert (nicht in `.gitignore`) |
| `output/figures/*.pdf` | Abbildungen der Auswertung | [Auswertung](#auswertung-output) | versioniert (Ausnahme von `*.pdf`) |
| `output/explore/` | explorative Tabellen, Abbildungen und `explore.json` ([ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md)) | [Explorative Auswertung](#explorative-auswertung-outputexplore) | versioniert wie `output/`; `.gitignore` nimmt `output/explore/figures/*.pdf` von `*.pdf` aus |
| `data/explore/<Bedingung>/`, `data/explore/superseded/` | Set-Ordner des Stresstests, veraltete Sets | [Explorative Auswertung](#explorative-auswertung-outputexplore) | versioniert außer `scoring_packet.md` und `scoring_items.jsonl` (wie in `data/evaluation/`: das Blindgerüst baut sie neu, sein Eintrag hasht sie) |
| `data/explore/preflight.json` (auch frühere `preflight.<Zeitpunkt>.json`) | Vorabprüfung des Stresstests | [Explorative Auswertung](#explorative-auswertung-outputexplore) | versioniert |
| `data/explore/robust/` | Ordner der Robustheitsläufe mit `preflight.json`, `spending.jsonl` und den Vektoren von `embed-small/` | [Robustheitsläufe](#robustheitsläufe-dataexplorerobust) | versioniert außer `scoring_packet.md` und `scoring_items.jsonl` (wie oben); Ausnahme `judge2-main/scoring_items.jsonl`, die `runs-analyse` liest und die ohne API nicht neu entsteht (byte-gleich mit der Item-Datei des Hauptlaufs) |
| `data/corpus_probe/docs/`, `probes/`, `sources/`, `questions/*-sections.json` | nachgebaute Seiten, Proben mit Abschnittstext, Klone der Kandidaten | [Korpusauswahl](corpus-selection.md#dateien-und-befehle) | ignoriert; übrige Dateien in `data/corpus_probe/` versioniert |
| `*.pdf` | erzeugte Dokumente | – | ignoriert, außer `output/figures/*.pdf` und `output/explore/figures/*.pdf` (siehe oben) |
| `.env`, `.venv/`, `venv/`, `env/`, `__pycache__/`, `*.py[cod]`, `*.pyo`, `.vscode/`, `.DS_Store` | Geheimnisse, Umgebung, Editor | – | ignoriert |

Die Vue-Verarbeitungsdateien, die nicht im Archivordner liegen (`documents.jsonl`, `sections.jsonl`), entstehen neu
aus `vuejs/docs` auf Commit `40aa88a` mit dem Code vor ADR 0038
([Experiment-Protokoll Vue](experiment-record-vue.md#snapshot-vuejs-bis-18102026)).

## Robustheitsläufe (`data/explore/robust/`)

[ADR 0053](../adr/0053-explorative-robustheitslaeufe.md). Je Lauf ein Ordner im Aufbau eines [Pilot-Sets](#pilot-sets): `repeat-rate` und `judge2-main` (bytegleiche Kopien
der Antworten des Hauptlaufs C1–C3, bei `judge2-main` auch K0, mit Kernpunkten und Einfrier-Eintrag), `repeat-gen`
(Kontexte der Top-5 des Hauptlaufs), `c3tok-luna` und `c3tok-mini` (nur C3, `c3tok_context.csv`: `question_id`, `k`,
`c3_tokens`, `c1_tokens`), `embed-small/` (Chunk- und Fragevektoren von `config.EMBED_SMALL_MODEL` mit Modellname,
`embedding_journal.jsonl`, Laufeintrag `embed_small`). Daneben `preflight.json` (`explore.py --mode runs-preflight`;
ein früheres wird wie beim Stresstest in `preflight.<Zeitpunkt>.json` umbenannt): `label`, `time`, `luna_changed`,
`judge_changed`, `runs` (noch zu schätzende Läufe), `done` (erledigte), `dropped` (mit `--drop` verworfen, aus
`config.ROBUST_DROP_ORDER`), `dropped_models` (Lauf → Grund, wegen eines geänderten Modells), `created` (je Modell
Erstellzeit im Hauptlauf und jetzt), `estimate`, `estimate_usd`, `spent_usd`, `budget_usd` (`config.ROBUST_BUDGET_USD`),
`over_budget`, `within_budget`. `spending.jsonl` (`config.ROBUST_LEDGER_FILE_NAME`, nur angehängt): je bezahltem
Schritt `time`, `run`, `step`, `strategy`, `cost_usd`, `outputs_sha256`.

Laufeinträge wie im Stresstest, mit `label` „explorativ“ und `run` (Name des Laufs) statt `condition`; Abweichungen:

- `explore_context` (statt `explore_prefix`; `repeat-gen`, `c3tok-*`): `inputs_sha256`, `outputs_sha256`
  (`retrieved_results.csv` des Sets, bei `c3tok-*` auch `c3tok_context.csv`), `run`, `context`
  (`config.ROBUST_CONTEXT_MAIN` oder `config.ROBUST_CONTEXT_C3TOK`), bei `c3tok-*` `k`, `source_sha256` (die
  `retrieved_results.csv` des Hauptlaufs).
- `explore_main_answers` (`repeat-rate`, `judge2-main`): wie im Stresstest, mit `run` statt `condition`.
- `generate` zusätzlich `strategies`, `run`, `context`, `reasked` (Zahl erneut gestellter Anfragen); `llm_rater` und
  `llm_rater_control` zusätzlich `reasked`, `run`, beim zweiten Richter `system_fingerprints`; `explore_scores`
  zusätzlich `judge`.
- `embed_small` (`embed-small/runs.jsonl`): `date`, die vier Umgebungsfelder, `step`, `strategy`, `run`, `label`,
  `model`, `dimensions`, `model_created`, `price_per_mtok`, `input_tokens`, `by_file` (Tokens je Vektordatei),
  `vectors` (Zahl je Datei), `canary_min_cosine`, `sessions`, `session_commits`, `aborts`, `http_errors`,
  `inputs_sha256`, `outputs_sha256` (Vektoren und Journal), `cost_usd`. Im Journal tragen `item`-Einträge `file`,
  `inputs`, `prompt_tokens`, `completion_tokens`, `http_errors`.

Journale nach [ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md), große Journale und die Vektoren von
`embed-small` sind vom Größen-Hook ausgenommen.
