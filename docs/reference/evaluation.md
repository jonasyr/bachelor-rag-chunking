# Evaluation

*[Doku-Index](../README.md) · Referenz · Verwandt: [Datenformate](data-formats.md#auswertung-output), [Forschungsdesign](../explanation/research-design.md#warum-die-evaluation-so-angelegt-ist), [Experiment durchführen](../how-to/run-the-experiment.md)*

Diese Seite beschreibt die Maße; Ablauf und Befehle stehen in
[Experiment durchführen](../how-to/run-the-experiment.md), Parameterwerte (`TOP_K`, Überlappungsschwellen, Rubrik) in
[Konfiguration](configuration.md).

## Relevanz eines Chunks

Ein abgerufener Chunk *c* ist für Frage *q* relevant, wenn seine Token-Spanne die Spanne eines Abschnitts aus
`relevant_section_ids` derselben Seite um mindestens *m* Tokens überlappt (Spannen `[start, end)` im gemeinsamen
Token-Raum von `src/tokens.py`; `src/relevance.py`).

| Regel | Schwelle *m* | Verwendung | Entscheidung |
|---|---|---|---|
| Hauptregel | `RELEVANCE_MIN_OVERLAP` (jede Überlappung) | `is_relevant` in `retrieved_results*.csv`, alle Hauptwerte | [ADR 0019](../adr/0019-korpus-ausschnitt.md) |
| Sensitivität | min(`SENSITIVITY_MIN_OVERLAP`, Länge von *c*), mindestens 1 | Wiederholung der Retrieval-Auswertung; kurze Chunks, die ganz im Abschnitt liegen, bleiben relevant | [ADR 0026](../adr/0026-c3-vergleichbarkeit.md) |

Welche Abschnitte relevant sind, legt die Annotation fest: blind vor jedem Retrieval
([ADR 0027](../adr/0027-blinde-annotation.md)), H1-Abschnitte nur nach
[ADR 0022](../adr/0022-h1-abschnitte-in-ground-truth.md).

## Retrieval-Evaluation

Beantwortet: Findet das System die richtigen Dokumentstellen? Metriken nach
[ADR 0012](../adr/0012-retrieval-metriken.md), k = `TOP_K` ([ADR 0014](../adr/0014-temperatur-und-topk.md)).

Bezeichnungen je Frage *q*:

- S_q: die annotierten relevanten Abschnitte; c₁ … c_k: die k abgerufenen Chunks nach Rang.
- rel_s(c) = 1, wenn Chunk c den Abschnitt s ∈ S_q um mindestens die Schwelle *m* der gewählten Regel überlappt, sonst 0;
  rel(c) = 1, wenn rel_s(c) = 1 für mindestens ein s ∈ S_q. Alle vier Metriken hängen über *m* von der Relevanzregel ab.

| Metrik | Definition je Frage | zählt |
|---|---|---|
| **Hit@k** | 1, wenn ∃ i ≤ k: rel(cᵢ) = 1, sonst 0 | Chunks |
| **MRR** (Reciprocal Rank) | RR = 1 / min{i ≤ k : rel(cᵢ) = 1}, 0 ohne relevanten Chunk; MRR = Mittel von RR | Chunks |
| **Precision@k** | (1/k) · Σᵢ₌₁ᵏ rel(cᵢ) | Chunks |
| **Recall@k** | \|{s ∈ S_q : ∃ i ≤ k: rel_s(cᵢ) = 1}\| / \|S_q\| | Abschnitte |

Berichtet wird je Strategie und Relevanzregel das Mittel über alle Fragen, zusätzlich je Fragetyp (`type`) und je
Konstruktionsklasse (`difficulty`, [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md)); die Werte je Frage
stehen in `retrieval_scores*.csv` (`src/evaluate_retrieval.py`). Mehrere relevante Chunks können denselben Abschnitt
decken; deshalb sind P@k (Chunks) und R@k (Abschnitte) nicht direkt vergleichbar.

MRR, P@5 und R@5 werden immer neben Hit@5 berichtet (Befund dazu auf dem Vue-Korpus, 14.10.2026:
[Experiment-Protokoll Vue](experiment-record-vue.md#pilotproben-auf-dem-erweiterten-korpus-14102026)).

## Kontrolle K1

K1 (größengleiche Kontrolle, [ADR 0026](../adr/0026-c3-vergleichbarkeit.md)) durchläuft Chunking, Embedding und
Retrieval, aber keine Antwortgenerierung. Für K1 werden dieselben Retrieval-Metriken berechnet
(`retrieved_results_control.csv`, `evaluate_retrieval.py --control`) und als Kontrollanalyse berichtet, nicht als
vierte Strategie. Lesart: [Forschungsdesign](../explanation/research-design.md#chunking-strategien).

## Antwort-Evaluation (Rubrik 0–2)

Kurzfassung der Stufen ([ADR 0013](../adr/0013-antwort-rubrik.md)); verbindlich vergeben werden die Werte nach der
Ableitungstabelle unter [Regelbasierte Bewertung](#regelbasierte-bewertung).

| Kriterium | 0 | 1 | 2 |
|-----------|---|---|---|
| Korrektheit | falsch | teilweise korrekt | korrekt |
| Vollständigkeit | wesentliche Punkte fehlen | teilweise vollständig | vollständig |
| Quellenbezug | nicht belegt | teilweise belegt | klar durch Quellen gedeckt |
| Halluzinationsfreiheit | falsche/unbelegte Aussagen | kleine unbelegte Ergänzungen | keine Halluzinationen |
| Verständlichkeit | unklar | verständlich mit Schwächen | klar und präzise |

Kriterien in `scores.csv`: `config.RUBRIC_CRITERIA`.

**Gesamtscore:** Mittel der fünf Kriterien (`correctness`, `completeness`, `groundedness`, `no_hallucination`,
`clarity`), Spalte `total_score`, Wertebereich 0–2; alle Kriterien gleich gewichtet (ADR 0013).

## Regelbasierte Bewertung

Regeln nach [ADR 0035](../adr/0035-regelbasierte-bewertung.md) (`src/scoring_rules.py`, Version
`config.RUBRIC_RULES_VERSION`). Vor der Bewertung schreibt Jonas je Frage 1–`config.KEY_POINTS_MAX` Kernpunkte (Punkt 1 =
Kernaussage, die direkte Antwort auf die Frage) und friert sie ein. Die App befüllt sie aus der Referenzantwort vor:
getrennt an Semikolon und an Satzenden vor einem Großbuchstaben, Zeilenumbrüche und Codeblöcke einzeilig, Teile über
`KEY_POINTS_MAX` hinaus bleiben im letzten Punkt (`scoring_rules.split_reference`); Jonas prüft und teilt weiter
([ADR 0037](../adr/0037-praezisierte-pruefregeln-und-vorbefuellte-kernpunkte.md)). Je Antwort werden dann diese
Prüffragen beantwortet:

| Prüffrage | Frage | Optionen |
|---|---|---|
| Kernpunkt *n* (Spalte `points`: je Kernpunkt ein Eintrag, durch `;` getrennt) | Steht Kernpunkt *n* mit derselben Bedeutung in der Antwort, auch in anderen Worten? (nur teilweise = fehlt; eine Einschränkung in Klammern muss nicht enthalten sein) | `covered`, `missing` |
| `declines` | Sagt die Antwort, dass die Passagen die Antwort nicht enthalten, und gibt keine? (eine Teilantwort mit dem Hinweis, der Rest stehe nicht in den Passagen, ist keine Ablehnung: `no`, die fehlenden Teile sind fehlende Kernpunkte) | `yes`, `no` |
| `core_wrong` | Gibt die Antwort die Kernaussage falsch wieder oder widerspricht ihr? | `yes`, `no` |
| `other_error` | Ist eine andere Aussage sachlich falsch? | `yes`, `no` |
| `grounded` | Wie viele Aussagen der Antwort sind durch die Passagen belegt? | `all`, `some`, `none` |
| `hallucination` | Enthält die Antwort etwas, das weder Passagen noch Referenz decken? (`minor` = ändert die Antwort nicht, `substantive` = ändert sie oder widerspricht) | `none`, `minor`, `substantive` |
| `answers_question` | Geht die Antwort auf das Gefragte ein? | `yes`, `no` |
| `direct` | Steht die Kernaussage der Antwort in den ersten zwei Sätzen? (auch wenn sie falsch ist, das zählt unter Korrektheit, und auch wenn ein zweiter Teil der Frage später folgt; [ADR 0043](../adr/0043-praezisierung-direct-und-teilantworten.md)) | `yes`, `no` |
| `wordy` | Ist die Antwort wiederholend, aufgebläht oder verwirrend? | `yes`, `no` |

Den Wortlaut der Prüffragen und ihrer Grenzfallregeln (Englisch) halten `config.RUBRIC_CHECK_QUESTIONS`, für K0
`config.RUBRIC_CONTROL_QUESTIONS`, sowie `config.RUBRIC_POINT_HELP` und `config.RUBRIC_CHECK_HELP`
([Konfiguration](configuration.md#evaluation)); das Bewertungsformular (`app/scoring_page.py`) und die
LLM-Gegenprobe ([Zweitbewertung](#zweitbewertung)) lesen ihn von dort und fragen daher dasselbe. Wer eine Prüffrage oder
ihre Grenzfallregel ändert, ändert sie nur dort; die Regelversion `config.RUBRIC_RULES_VERSION` bleibt davon unberührt.

Ableitung der Werte, verbindlich ([ADR 0035](../adr/0035-regelbasierte-bewertung.md)):

| Kriterium | 2 | 1 | 0 |
|---|---|---|---|
| Korrektheit | nichts falsch | `other_error` = yes oder `declines` = yes | `core_wrong` = yes |
| Vollständigkeit | alle Kernpunkte enthalten | Anteil enthaltener ≥ `config.RUBRIC_COMPLETENESS_PARTIAL` | sonst |
| Quellenbezug | `grounded` = all | `grounded` = some | `grounded` = none |
| Halluzinationsfreiheit | `hallucination` = none | `hallucination` = minor | `hallucination` = substantive |
| Verständlichkeit | `answers_question` = yes, `direct` = yes, `wordy` = no | `answers_question` = yes, sonst | `answers_question` = no |

Korrektheit wird in dieser Reihenfolge geprüft: `core_wrong` = yes ergibt 0, sonst `other_error` oder `declines` 1,
sonst 2. Bei `declines` = yes werden Kernpunkte, `core_wrong`, `other_error`, `grounded` und `hallucination` nicht
gefragt und als `missing`/`no`/`no`/`all`/`none` gespeichert: Korrektheit 1, Vollständigkeit 0, Quellenbezug 2,
Halluzinationsfreiheit 2, Verständlichkeit nach ihren Prüffragen. Als Halluzination zählt, was weder die
Kontextpassagen noch die Referenzantwort decken oder was ihnen widerspricht. Eine wahre Aussage, die weder Passagen noch
Referenz decken, zählt als nicht belegt (`grounded`) und als Halluzination (`minor`, wenn sie die Antwort nicht
ändert); ein erfundener Beispielname zur Veranschaulichung ist keine Halluzination. Ein Nebensatz, der zählen soll,
wird ein eigener Kernpunkt. Ein manuelles Überschreiben gibt es nicht; passt eine Regel nicht, wird das in `notes`
vermerkt.

Die Antworten stehen in `scoring_checks.csv` ([Datenformate](data-formats.md#bewertung)). `--mode summarise` prüft,
dass die Kernpunkte die eingefrorenen des aktuellen Scaffolds sind, die Prüfantworten in der Reihenfolge des Bogens
stehen und unter der aktuellen `RUBRIC_RULES_VERSION` gegeben wurden, jede Zeile so viele Kernpunkte markiert, wie ihre
Frage hat, und jede Zeile des Bogens den abgeleiteten Werten entspricht. Auf dem Hauptkatalog brechen Scaffold und
Summarise zudem ab, wenn der Freeze-Datensatz eine andere Regelversion hält (`freeze.require_rules_version`): der
Hauptlauf wird nach den Regeln bewertet, die beim Einfrieren galten.

## Blinde Bewertung

Die Bewertung von C1–C3 sieht die Strategie nicht; die drei Antworten einer Frage stehen unter neutralen Codes in
gemischter Reihenfolge (`config.SCORING_SEED`), die Zuordnung liegt in einem Schlüssel, den erst die Auswertung liest
([ADR 0032](../adr/0032-blinde-rubrik-bewertung.md); Dateien: [Datenformate](data-formats.md#bewertung)).

## Kontrolle K0

K0 beantwortet dieselben Fragen ohne Retrieval mit dem Closed-Book-Prompt
([Prompts](prompts.md#closed-book-prompt-prüfung-und-k0); [ADR 0041](../adr/0041-kontrolle-k0.md)). Begründung:
[Forschungsdesign](../explanation/research-design.md#warum-closed-book-prüfung-und-k0).

- **Wer bewertet (Hauptlauf):** nur das Sprachmodell (`llm_rater.py --control`, [ADR 0051](../adr/0051-hybride-bewertung.md));
  K0 wird nicht blind bewertet. Der Vergleich K0 gegen C1–C3 nutzt deshalb auf beiden Seiten die Werte des
  Sprachmodells (`hybrid.py --mode summarise-control`, Tabelle `control_k0.tex`, siehe [Hybride Bewertung](#hybride-bewertung)).
- **Prüffragen:** dieselben eingefrorenen Kernpunkte und Prüffragen ohne `grounded` (`scoring_rules.CONTROL_CHECKS`).
  `declines` fragt, ob die Antwort sagt, dass sie die Antwort nicht weiß, und keine gibt (eine Teilantwort mit dem
  Hinweis, der Rest sei unbekannt, ist keine Ablehnung, [ADR 0043](../adr/0043-praezisierung-direct-und-teilantworten.md));
  `hallucination`, ob sie etwas enthält, das die Referenz nicht deckt (Wortlaut: `config.RUBRIC_CONTROL_QUESTIONS`).
- **Werte:** Korrektheit, Vollständigkeit, Halluzinationsfreiheit und Verständlichkeit nach den Regeln oben
  (`config.CONTROL_CRITERIA`); der Gesamtwert ist ihr Mittelwert. Die Gesamtwerte von C1–C3 werden für den Vergleich
  auf diesen vier Kriterien neu gemittelt.
- **Vergleich** (`src/control_k0.py`): über alle Fragen, je Fragetyp, je Konstruktionsklasse und getrennt nach dem
  Closed-Book-Urteil (retrieval-abhängig, bekannt, nicht beurteilt; [ADR 0040](../adr/0040-closed-book-pruefung.md));
  je Strategie die mittlere Differenz je Kriterium sowie r und Median-Differenz des Gesamtwerts über vier Kriterien
  gegen K0.
- **Ohne hybride Bewertung** (Pilot-Sets, Regel von ADR 0041): Jonas bewertet K0 als eigenen Satz nach C1–C3 mit
  denselben Prüffragen.

## Zweitbewertung

Entscheidung: [ADR 0046](../adr/0046-zweitbewertung.md); Ablauf und Befehle:
[Experiment durchführen](../how-to/run-the-experiment.md#zweitbewertung); Dateien:
[Datenformate](data-formats.md#zweitbewertung).

- **Stichprobe:** `config.SECOND_RATER_QUESTIONS` Fragen, mit festem Seed (`config.SECOND_RATER_SEED`) geschichtet
  nach Fragetyp und Konstruktionsklasse, proportional zum Katalog (bei 12 Fragen: je Klasse 3; factual, procedural, conceptual je 3; comparative und
  limitation zusammen 3, also 2 + 1, der Seed entscheidet). Die Ziehung kennt keine Ergebnisse: Sie zieht nur
  aus `questions.csv` und prüft lediglich, ob Bogen oder Prüfantworten schon Werte enthalten.
- **Satz:** R2 bewertet die Antworten C1–C3 dieser Fragen unter denselben Codes in derselben Reihenfolge, mit Jonas'
  eingefrorenen Kernpunkten und nach denselben Regeln.
- **Maße** (`src/agreement.py`, `src/stats.py`): je Prüffrage, für die Kernpunkt-Markierungen (gepoolt) und je
  Kriterium die einfache Übereinstimmung, Gwets AC1 (Ja/Nein-Prüffragen, Kernpunkte) bzw. AC2 mit ordinalen Gewichten
  (`grounded` none < some < all, `hallucination` substantive < minor < none, Kriterien 0–2) und Krippendorffs α
  (ordinal), jeweils mit Perzentil-Bootstrap-Intervall über die Fragen als Cluster (`config.AGREEMENT_*`); wie viele
  Wiederholungen entfallen, steht in der Anmerkung der Tabelle. Ist α nicht bestimmbar (nur eine Kategorie), steht
  „nicht bestimmbar“. Warum kein Cohens Kappa: ADR 0046.
- **Bericht:** Tabelle `agreement.tex` (Anhang B) mit den Bezeichnungen Ablehnung (`declines`), Kernaussage falsch
  (`core_wrong`), Anderer Fehler (`other_error`), Durch Passagen gestützt (`grounded`), Halluzination
  (`hallucination`), Frage beantwortet (`answers_question`), Direkt (`direct`), Wortreich (`wordy`); dazu
  `output/second_rater_disagreements.csv` zum Besprechen. Welche Werte die Arbeit nutzt: [Hybride Bewertung](#hybride-bewertung).
- **In `analyse.py`:** Fehlt die Zweitbewertung oder ist sie nicht abgeschlossen, entfallen Tabelle und CSV mit Hinweis
  (Dateien eines früheren Laufs werden entfernt); passen ihre Dateien nicht mehr zum Abschlusseintrag oder weichen
  Items und Kernpunkte von Jonas' Satz ab, bricht `analyse.py` ab.
- **Ersatzverfahren** ohne zweite Person ([ADR 0046, Nachtrag 17.11.2026](../adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst);
  im Hauptlauf geändert durch [ADR 0051](../adr/0051-hybride-bewertung.md): keine Wiederholung, das Sprachmodell liefert Werte der Arbeit), zwei Prüfungen mit denselben Maßen und derselben Tabellenform wie für R2, aber mit anderer Aussage:
  - **Wiederholung** (`second_rater.py --mode mark|repeat`, Pseudonym `config.INTRA_RATER_PSEUDONYM` = `R1W`): Jonas
    bewertet die 36 Antworten der Stichprobe zuerst in seiner eigenen Bewertung und markiert das (`--mode mark`, hält
    die Prüfsumme dieser Zeilen fest). Frühestens `config.INTRA_RATER_MIN_DAYS` Tage danach, und nur, wenn die
    Zeilen unverändert sind, entsteht der Wiederholungssatz: dieselben Antworten, neu gemischte Codes und Fragenreihenfolge
    (`config.INTRA_RATER_SEED`), die Zuordnung zu den ursprünglichen Codes in `intra_rater_key.csv`, die nur die
    Auswertung liest. Tabelle `agreement_intra.tex` (Intra-Rater-Konsistenz, nicht Inter-Rater-Reliabilität), Liste
    `output/intra_rater_disagreements.csv`. Grenze: Dieselbe Person erinnert sich; die neuen Codes und die
    Mindestfrist mildern das, die Arbeit nennt es als Grenze.
  - **LLM-Gegenprobe** (`llm_rater.py`): `config.LLM_RATER_MODEL` (der RAGAS-Richter, nicht das Antwortmodell)
    beantwortet dieselben Prüffragen blind (ohne Code und Strategie) mit Jonas' eingefrorenen Kernpunkten, dem
    Wortlaut und den Grenzfallregeln aus `config.RUBRIC_*` ([Prompt](prompts.md#prompt-der-llm-gegenprobe)), Temperatur
    0, einmalig mit Journal ([ADR 0050](../adr/0050-journal-und-fortsetzen-der-api-schritte.md)). Umfang
    `config.LLM_RATER_SCOPE`: `all` (alle 144 Antworten C1–C3, Standard) oder `sample` (die Fragen der Ziehung).
    Tabelle `agreement_llm.tex` (Konsistenz- bzw. Triangulationsprüfung, nicht Inter-Rater-Reliabilität; Zheng et al.,
    2023), Liste `output/llm_rater_disagreements.csv`. Seit ADR 0051 auch Quelle der Werte für die Fragen, die Jonas
    nicht bewertet ([Hybride Bewertung](#hybride-bewertung)).
  - **In `analyse.py`:** Wie bei R2 entfällt, was fehlt oder nicht abgeschlossen ist, mit Hinweis; passen die Dateien
    nicht mehr zum Abschlusseintrag (Wiederholung) bzw. zum Laufeintrag `llm_rater` (Items und Kernpunkte
    von Jonas' Satz geändert), bricht `analyse.py` ab.

## Hybride Bewertung

Entscheidung: [ADR 0051](../adr/0051-hybride-bewertung.md); Ablauf: [Experiment durchführen](../how-to/run-the-experiment.md#hybride-bewertung-ohne-zweite-person).

- **Wer bewertet:** Jonas die 24 Fragen aus `second_rater_sample.csv` und `hybrid_extra_sample.csv` (je C1–C3, 72
  Antworten), das Sprachmodell (`llm_rater.py`) alle 144 Antworten C1–C3 und alle 48 Antworten K0.
- **Zusatzfragen:** `config.HYBRID_EXTRA_QUESTIONS` Fragen aus den 36 außerhalb der Stichprobe, geschichtet wie die
  Stichprobe ([Zweitbewertung](#zweitbewertung)), Seed `config.HYBRID_SEED` (`src/hybrid.py --mode draw`). Beide
  Ziehungen zusammen bilden die Anteile des Katalogs genau ab: je 6 `procedural`, `factual`, `conceptual`, je 3
  `comparative` und `limitation`, je 6 Fragen jeder Konstruktionsklasse.
- **Werte der Arbeit:** je Frage die von Jonas, wenn er sie bewertet hat, sonst die des Sprachmodells; die Quelle steht
  in jeder Zeile. Alle Tests sind nach Frage gepaart, so dass innerhalb einer Frage nur ein Bewerter vorkommt.
- **Zusammenführen:** `hybrid.py --mode summarise` schreibt `scores.csv` mit der Spalte `rater` (`human`, `llm`) und
  `llm_rater/scores.csv` nur mit den Werten des Sprachmodells ([Datenformate](data-formats.md#bewertung)). Jonas' Werte
  gelten nur, wenn sie genau seine 72 Antworten abdecken; Werte auf einer anderen Frage brechen ab.
- **Konfirmatorisch** bleibt der gemischte Satz: Tests und beschreibende Auswertungen von
  [ADR 0044](../adr/0044-statistische-auswertung.md) laufen darauf unverändert.
- **Sensitivität** (beschreibend): Mittel, Friedman-Test des Gesamtwerts (je eine eigene Familie; die p-Werte sind
  explorativ) und mittlere Differenzen mit Bootstrap-Intervall, (a) nur auf Jonas' 24 Fragen, (b) auf allen 48 Fragen
  nur mit den Werten des Sprachmodells; Tabelle `hybrid_sensitivity.tex`, in `analysis.json` unter `hybrid`. Die
  Zeile „gemischt“ der Tabelle zeigt den Holm-korrigierten p-Wert wie `tests.tex`.
- **K0** bewertet nur das Sprachmodell (`llm_rater.py --control`, ohne `grounded`); der Vergleich K0 gegen C1–C3
  nutzt auf beiden Seiten dessen Werte (`hybrid.py --mode summarise-control`, Tabelle `control_k0.tex`). Die Mittel
  C1–C3 in `answers.tex` bleiben die des gemischten Satzes.
- **Übereinstimmung** Mensch–Sprachmodell auf Jonas' 72 Antworten mit den Maßen der [Zweitbewertung](#zweitbewertung),
  Tabelle `agreement_llm.tex`.

## Triangulation

Grundlage der Antwort-Evaluation ist die regelbasierte, referenzbasierte Bewertung oben
([ADR 0007](../adr/0007-triangulation.md)). RAGAS kommt als feste zweite, automatische Sicht hinzu
([ADR 0047](../adr/0047-ragas-als-triangulation.md)): Faithfulness, Response Relevancy, Context Precision und Context
Recall (beide mit Referenz) auf allen Antworten C1–C3, Richtermodell `config.RAGAS_JUDGE_MODEL` (nicht das
Antwortmodell), erst nach `summarise`, einmal ausgeführt und gespeichert. Es ist nie alleinige Grundlage und fließt
nie zurück ([ADR 0017](../adr/0017-fragenkatalog.md)); berichtet werden Mittel je Strategie und die Übereinstimmung
(Spearmans ρ) mit dem Gegenstück: Faithfulness mit Quellenbezug und Halluzinationsfreiheit, Response Relevancy mit
`answers_question`, Context Precision und Recall mit P@5 und R@5. Begründung:
[Forschungsdesign](../explanation/research-design.md#warum-die-evaluation-so-angelegt-ist).

**Eingaben** (`src/ragas_eval.py`, Optionen: [Werkzeuge](tooling.md#skripte-und-optionen), Dateien:
[Datenformate](data-formats.md#ragas)): Je Frage und Strategie C1–C3 bekommt der Richter die Frage, die
gespeicherte Antwort, die Chunk-Texte aus `sources` der Antwortzeile in dieser Reihenfolge (genau das, was das
Antwortmodell sah) und die eingefrorene Referenz. K0 hat keinen Kontext und wird nicht bewertet. Vor dem ersten Aufruf
wird geprüft, dass der Katalog eingefroren ist, die Antworten vom letzten `generate`-Lauf stammen und auf dem
Hauptkatalog `summarise` gelaufen ist.

- **Richter:** `RAGAS_JUDGE_MODEL`, `RAGAS_TEMPERATURE`, `RAGAS_REASONING_EFFORT`, `RAGAS_SEED`
  ([Konfiguration](configuration.md#ragas)); Response Relevancy vergleicht mit `config.EMBEDDING_MODEL`. RAGAS 0.4.3
  hält jedes Modell von gpt-5 bis gpt-19 für ein Reasoning-Modell und würde die Temperatur auf 1,0 setzen; eine dünne
  Unterklasse in `src/ragas_client.py` behält die konfigurierte Temperatur, aber nur bei `reasoning_effort` `none`,
  sonst gilt die Abbildung von RAGAS ([Pins](tooling.md#ragas-pins)).
- **Strictness:** Response Relevancy erzeugt aus der Antwort `RAGAS_STRICTNESS` Fragen und vergleicht deren Embeddings
  mit der echten Frage; Wert und Grund: [ADR 0047, Nachtrag](../adr/0047-ragas-als-triangulation.md#nachtrag-21102026-strictness-1).
- **NaN:** Meldet eine Metrik selbst NaN, ist das gültig: leere Zelle, der Grund in `nan_reasons`, gezählt und im Lauf
  berichtet. Liefert RAGAS 0.4.3 ein NaN ohne Grund, steht der feste Grund je Metrik aus `config.RAGAS_NAN_REASONS`
  (keine Aussagen oder Urteile bei Faithfulness, keine Klassifikationen bei Context Recall, NaN als mittlere Präzision
  bei Context Precision). Response Relevancy liefert 0,0 statt NaN, ein NaN dort wäre unerwartet, hat keinen Grund und
  bricht den Lauf. Ebenso brechen ein Wert außerhalb 0–1 (jenseits der Rundungstoleranz
  `config.RAGAS_RANGE_TOLERANCE`; ein Wert innerhalb wird auf die Grenze gesetzt,
  [Nachtrag 29.11.2026](../adr/0047-ragas-als-triangulation.md#nachtrag-29112026-rundung-an-den-grenzen)), ein Fehler des Richters, eine abgeschnittene Ausgabe
  (`RAGAS_MAX_TOKENS`) und ein wechselndes Modell oder mehrere System-Fingerabdrücke ab; dann wird nichts geschrieben.
  Mittel gelten über die Fragen mit Wert, Effektstärken über die Fragen mit Wert in allen Strategien
  ([ADR 0047, Nachtrag](../adr/0047-ragas-als-triangulation.md#nachtrag-26102026-fehlende-werte)).
- **Übereinstimmung** (`ragas_agreement`): Spearmans ρ je Antwort zwischen Metrik und Gegenstück, je Strategie und über
  alle Strategien (`gesamt`, jede Frage dreifach), beschreibend ohne p-Werte; eine Frage ohne RAGAS-Wert entfällt im
  Paar, ist eine Seite konstant, steht „nicht bestimmbar“ (in keiner Gruppe bestimmbar: eine Zeile für das ganze Paar).
- **Effekte** (`ragas_effects`): je Metrik paarweise r und Median-Differenz wie in der Statistik; neben jedem r steht
  n′, die Zahl der Fragen mit Differenz ungleich 0 ([ADR 0044](../adr/0044-statistische-auswertung.md)).
- **Stabilität:** Auf Pilot-Sets läuft `--repeat` ein zweites Mal; `ragas_stability` in `analysis.json` vergleicht
  beide Läufe je Metrik (Anteil gleicher Werte, mittlere absolute Differenz, ρ). Befund des Pilots:
  [Experiment-Protokoll](experiment-record.md#ragas-pilot-e2e-21102026). Der Hauptlauf läuft einmal.

## Effizienz/Kosten (abhängige Variable)

Nach [ADR 0008](../adr/0008-kosten-als-variable.md) und [ADR 0026](../adr/0026-c3-vergleichbarkeit.md), je Strategie;
für K1 ohne Generierung, für K0 ([ADR 0041](../adr/0041-kontrolle-k0.md)) nur die Generierungs-Tokens (kein Chunking,
kein Retrieval):

| Kennzahl | Definition | Quelle |
|---|---|---|
| Chunk-Anzahl | Zeilen in `chunks_*.jsonl` | Chunk-Dateien |
| Chunk-Länge | Median und Mittel von `end_token − start_token` | Chunk-Dateien |
| Kontext-Tokens je Antwort (Kontext@k) | Mittel über die Fragen der summierten Längen der k abgerufenen Chunks | Spalte `context_tokens` in `retrieval_scores*.csv` (aus `retrieved_results*.csv` und den Chunk-Dateien) |
| Indexgröße | Bytes der gespeicherten Vektoren (`vector_bytes` = n × Dimensionen × 4); in `efficiency.tex` in MB (dezimal) | `embedding_runs.jsonl` |
| Embedding-Tokens und -Kosten | `input_tokens`, `cost_usd` (Modellstand-Prüfung getrennt) | `embedding_runs.jsonl` |
| Generierungs-Tokens | `prompt_tokens` + `completion_tokens` je Antwort; Summen und Kosten je Strategie und K0 unter `by_strategy` im Laufprotokoll | `generated_answers.csv`, `generated_answers_control.csv` (K0), `generation_runs.jsonl` |

Die Kosten stehen neben den Qualitätswerten (Tabelle `efficiency.tex`, Abbildung `cost.pdf`, Generierung und Embedding
getrennt), ohne Verhältniszahl ([ADR 0008](../adr/0008-kosten-als-variable.md),
[ADR 0044](../adr/0044-statistische-auswertung.md)). Kosten und Tokens je Antwort in `efficiency.tex` sind die
Summen des Laufs geteilt durch die Zahl der Fragen.

## Statistische Auswertung

Entscheidung: [ADR 0044](../adr/0044-statistische-auswertung.md); `src/analyse.py` liest nur Ergebnisdateien mit
aktuellem Laufeintrag und schreibt `output/` ([Datenformate](data-formats.md#auswertung-output)). Rechnung in
`src/stats.py`, Tabellen in `src/report_tables.py`, Abbildungen in `src/report_figures.py`.

**Konfirmatorisch** sind nur die Tests der drei primären Metriken (`config.ANALYSIS_PRIMARY`): Der Plan stand vor dem
Hauptlauf fest, die Fehlerrate ist mit Holm kontrolliert
([ADR 0044, Nachtrag](../adr/0044-statistische-auswertung.md#nachtrag-22102026-konfirmatorische-tests)). Alle übrigen
p-Werte (H2-Korrelationen) sind explorativ.

| Schritt | Verfahren |
|---|---|
| Metriken | R@5, MRR (Hauptregel `config.ANALYSIS_RULE`) und Gesamtwert der Antworten |
| Omnibus | Friedman-Test über C1–C3 je Metrik, Holm-Korrektur über die p-Werte der testbaren Metriken (eine konstante Metrik hat kein p und fällt aus der Familie; [ADR 0044, Nachtrag](../adr/0044-statistische-auswertung.md#nachtrag-26102026-holm-über-die-testbaren-metriken)), Niveau `config.ANALYSIS_ALPHA` |
| Paare | nur für Metriken mit korrigiertem p < α Wilcoxon-Tests C1–C2, C1–C3, C2–C3: zweiseitig, Normalapproximation, Bindungskorrektur, ohne Stetigkeitskorrektur, Nulldifferenzen verworfen, Differenzen auf `config.ANALYSIS_DIFF_DECIMALS` Stellen gerundet; ein Paar mit einer Differenz ungleich 0 ist testbar; Holm über alle diese Paare |
| Effektstärken | Kendalls W = χ²_F / (n (k − 1)) aus dem bindungskorrigierten Friedman-Wert (voll gebundene Fragen zählen in n) und r = \|z\| / √n′ (n′ = Differenzen ungleich 0); die Richtung zeigt die Median-Differenz |
| Differenzen | für jede Metrik und jedes Paar, unabhängig vom Testergebnis: mittlere gepaarte Differenz (erste minus zweite Strategie) mit 95-%-Perzentil-Bootstrap-Intervall über die Fragen (`config.ANALYSIS_BOOTSTRAP_REPS`, `ANALYSIS_CI_LEVEL`, `ANALYSIS_SEED`); deskriptiv, zeigt bei nicht signifikantem Test, wie große Unterschiede die Daten noch zulassen ([ADR 0044, Nachtrag](../adr/0044-statistische-auswertung.md#nachtrag-26102026-konfidenzintervalle-der-differenzen)) |

**Beschreibend** (Mittel, Median, Effektstärken, keine p-Werte): nach der Hauptregel Hit@5, P@5 und Kontext@5, nach
der Sensitivitätsregel alle Retrieval-Metriken, die fünf Kriterien der Rubrik, K0 gegen C1–C3 über
`config.CONTROL_CRITERIA` und die Aufteilung nach Fragetyp, Konstruktionsklasse und Closed-Book-Urteil (je Strategie,
mit R@5 und Gesamtwert).

**Zusammenhang Retrieval und Antwort** (H2, [ADR 0009](../adr/0009-hypothesen.md)): Spearmans ρ zwischen R@5 bzw. MRR
und dem Gesamtwert, je Strategie und gepoolt (gepoolt nur ρ: jede Frage geht dreifach ein); „nicht bestimmbar“ bei
weniger als drei Fragen oder einer konstanten Seite.

Teile ohne Eingabedaten entfallen mit einem Hinweis in `notes` von `analysis.json`
([Datenformate](data-formats.md#auswertung-output)). Die Mittel der Einzelschritte (`evaluate_retrieval.py`,
`evaluate_answers.py --mode summarise`) bleiben Konsolenausgabe.

**Wo steht was** (Tabellen in `output/tables/`, Schlüssel in `output/analysis.json`):

| Maß | Tabelle | Schlüssel |
|---|---|---|
| Retrieval-Mittel, Hauptregel (mit K1) | `retrieval.tex` | `retrieval.main` |
| Retrieval-Mittel, Sensitivitätsregel | `retrieval_sensitivity.tex` | `retrieval.sensitivity` |
| Antwort-Mittel je Kriterium | `answers.tex` | `answers.means` |
| Konfirmatorische Tests | `tests.tex` | `confirmatory` |
| Mittlere Differenzen der Hauptmetriken mit Bootstrap-Intervall, alle Paare | `differences.tex` | `differences`, `bootstrap` (Einstellungen des Bootstraps) |
| Effektstärken ohne Test, Hauptregel und Kriterien | `tests_descriptive.tex` | `descriptive_effects.main`, `descriptive_effects.answers` |
| Effektstärken ohne Test, Sensitivitätsregel | keine (nur JSON) | `descriptive_effects.sensitivity` |
| K0 gegen C1–C3 | `control_k0.tex` | `control_k0` |
| H2-Korrelation | `correlation.tex` | `correlation` |
| Aufteilung nach Gruppen | `breakdown.tex` | `breakdown` |
| Effizienz und Kosten | `efficiency.tex` | `efficiency` |
| RAGAS-Mittel und Kendalls W | `ragas.tex` | `ragas` |
| RAGAS paarweise r, Median-Differenz, n′ | `ragas_effects.tex` | `ragas.effects` |
| RAGAS gegen regelbasierte Bewertung | `ragas_agreement.tex` | `ragas_agreement` |
| Zweitbewertung | `agreement.tex` | `agreement` |
| Wiederholungsbewertung | `agreement_intra.tex` | `agreement_intra` |
| LLM-Gegenprobe | `agreement_llm.tex` | `agreement_llm` |
| Hybride Bewertung: Sensitivität (nur Jonas, nur Sprachmodell) | `hybrid_sensitivity.tex` | `hybrid` |

## Visualisierungen

Umgesetzt in `src/report_figures.py` ([ADR 0044](../adr/0044-statistische-auswertung.md)); `src/analyse.py` schreibt
die sieben PDFs nach `output/figures/`:

| Datei | Zeigt | Zweck |
|---|---|---|
| `retrieval.pdf` | R@5 und MRR nebeneinander: Mittel je Strategie als Punkt mit 95-%-Bootstrap-Intervall über die Fragen (`ANALYSIS_BOOTSTRAP_REPS`, `ANALYSIS_SEED`), K1 hohl und grau als Kontrolle; seit 30.11.2026 anstelle von `recall.pdf`/`mrr.pdf`, die jeder Lauf aus dem Ausgabeordner entfernt (`report_figures.SUPERSEDED_FIGURES`; Grund: [ADR 0054](../adr/0054-abbildungen-mit-unsicherheit.md)). Getrennte Intervalle zeigen keinen gepaarten Unterschied; der steht in `explore_equivalence.pdf` und Tabelle `differences` | Retrieval-Vergleich und Rankingqualität |
| `answers_distribution.pdf` | Punktdiagramm des Gesamtwerts je Frage und Strategie mit Median und Mittel (statt Boxplot: die Werte sind stark gebunden); K0 über vier Kriterien als Kontrolle nur ohne hybride Bewertung; im Hauptlauf entfällt K0 mit Hinweis in `notes` (Vergleich in `control_k0.tex`) | Verteilung der Antwortqualität |
| `heatmap.pdf` | Gesamtwert je Frage × Strategie, einfarbige Skala, Werte in den Zellen | Wo funktioniert welche Strategie? |
| `scatter_retrieval_answer.pdf` | R@5 gegen Gesamtwert, ein Panel je Strategie (Small Multiples), Markerfläche = Zahl der Fragen (Legende 1, 5 und die größte Zahl), Achsen so weit, dass kein Marker angeschnitten wird, ρ im Panel | Entkopplung Retrieval/Antwort (H2) |
| `catalogue_composition.pdf` | Zähltabelle der Fragen nach Fragetyp × Konstruktionsklasse | Zusammensetzung des Katalogs |
| `chunk_lengths.pdf` | Histogramm der Chunk-Längen je Strategie und K1 (schraffiert), gemeinsame Klassen, Median markiert | Unterschiede der Strategien |
| `cost.pdf` | Generierungskosten je 1.000 Antworten (C1–C3, K0) neben den einmaligen Embedding-Kosten je Strategie (inkl. K1) | Effizienzbetrachtung ([ADR 0008](../adr/0008-kosten-als-variable.md)) |

Gestaltung nach den PaperLab-Regeln (Werte in `config.FIGURE_*`): Endgröße, Einbinden ohne Skalieren; volle Breite
17 cm, die Heatmap 0,6 und die Zähltabelle 0,75 davon. Arial (eingebettet; sonst DejaVu Sans mit Hinweis in `notes`),
kein Titel im Bild (Titel über `\caption`), deutsche Dezimalkommas, Klassenfarben FigBlue und FigOrange plus ein auf
Farbsehschwäche geprüfter dritter Farbton, Kontrollen grau und schraffiert, Werte der Heatmap beschriftet (Ziffernfarbe Tinte oder Weiß nach dem höheren WCAG-Kontrast zur Zelle, mindestens etwa 4,4:1). Die PDFs
sind byte-reproduzierbar.

## Explorative Auswertung

Entscheidung: [ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md); Parameter:
[Konfiguration](configuration.md#explorative-auswertung-und-stresstest), Dateien:
[Datenformate](data-formats.md#explorative-auswertung-outputexplore). Umgesetzt in `src/explore.py` mit diesen Modi
(Ablauf: [Experiment durchführen](../how-to/run-the-experiment.md#explorativer-stresstest)):

| Teil | Modi | Schlüssel in `explore.json` |
|---|---|---|
| Nachauswertung des Hauptlaufs, mit [Effizienz](#effizienz-der-strategien) | `reanalyse` | `reanalysis` |
| Stresstest | `preflight`, `prepare`, `generate`, `rate`, `ragas`, `analyse` | `stress` |
| [Fragegruppen (H3)](#fragegruppen-h3) | `classes` | `classes` |
| [Robustheit](#robustheit) der Auswertung | `robustness` | `robustness` |
| [Robustheitsläufe](#robustheitsläufe) | `runs-preflight`, `runs-prepare`, `runs-generate`, `runs-rate`, `runs-embed`, `runs-analyse` | `robust_runs` |

Alle Analysen dieses Abschnitts sind explorativ, nach Sicht der Ergebnisse des Hauptlaufs geplant (Begründung:
[Forschungsdesign](../explanation/research-design.md#warum-explorative-analysen)). Die
[Statistische Auswertung](#statistische-auswertung), `TOP_K`, Antwortmodell, Prompt, Fragen, Ground Truth und die
Ausgaben von `analyse.py` bleiben unverändert. Jede Tabelle, Abbildung und jeder Block in `explore.json` trägt
„explorativ“; p-Werte stehen unkorrigiert und als solche benannt.

**Nachauswertung des Hauptlaufs** (ohne API-Aufruf): Die Eingaben werden geprüft wie bei `analyse.py`; weil die Rangfolgen neu aus
den Vektoren berechnet werden, müssen zusätzlich Chunk-, Vektor- und Anfragedateien genau die sein, die der letzte
`retrieve`-Eintrag in `embedding_runs.jsonl` für `retrieved_results.csv` (C1–C3) und
`retrieved_results_control.csv` (K1) gehasht hat; sonst bricht der Lauf mit Dateiname und `src/retrieve.py` ab.

| Analyse | Verfahren |
|---|---|
| Retrieval-Kurven | Recall, Hit, MRR und nDCG (binäre Relevanz, log2-Diskont) über `config.EXPLORE_KS`, je Strategie C1–C3 und K1, mit derselben Relevanzregel wie [Retrieval-Evaluation](#retrieval-evaluation); bei k = 5 dieselben Werte wie `retrieval.main` in `analysis.json`; Friedman mit Kendalls W über C1–C3 je k |
| Recall bei Kontextbudget | zwei Regeln (`config.EXPLORE_BUDGET_RULES`): „ganz“ nimmt Chunks in Rangfolge, solange ihre Tokens zusammen höchstens das Budget (`config.EXPLORE_TOKEN_BUDGETS`) ergeben, ist schon der erste Chunk größer, zählt kein Chunk (Recall 0); „gekürzt“ kürzt den ersten Chunk, der nicht mehr passt, auf das Restbudget und prüft seine Relevanz nur über diese Spanne ([Nachtrag 30.11.2026 (Robustheit)](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-robustheit-der-explorativen-auswertung)) |
| Äquivalenztest (TOST) | gepaarte Differenzen des Gesamtwerts je Paar, Bootstrap-Intervall zum Niveau `config.EXPLORE_TOST_LEVEL`; gleichwertig, wenn es ganz innerhalb von ± jeder Grenze aus `config.EXPLORE_TOST_MARGINS` liegt (Grenzen nachträglich gewählt); auf dem gemischten Satz (`scores.csv`) und als Gegenprobe nur mit den Werten des Sprachmodells |
| Sensitivitätsanalyse | kleinster nachweisbarer mittlerer Unterschied bei n gepaarten Fragen, α = `config.ANALYSIS_ALPHA`, Teststärke `config.EXPLORE_POWER` (Normalapproximation des gepaarten t-Tests, auch mit Bonferroni über drei Paare) |
| Gewinne, Verluste, Gleichstände | je Strategiepaar die Zahl der Fragen, in denen die erste Strategie einen höheren, niedrigeren oder gleichen Gesamtwert hat |
| Fallbeispiele | Fragen mit der größten Spannweite des Gesamtwerts über C1–C3, mit dem Rang des ersten relevanten Chunks je Strategie |
| Ähnlichkeitskurve (Illustration, [Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle)) | je Strategie des Paars `config.EXPLORE_SIMILARITY_PAIR` (C1, C3) die Frage, bei der ihr reziproker Rang@`TOP_K` den der anderen am weitesten übertrifft (bei Gleichstand die kleinere ID); gezeigt wird die Kosinus-Ähnlichkeit zur Frage über die ersten `config.EXPLORE_SIMILARITY_DEPTH` Ränge beider Strategien, relevante Chunks nach der Relevanzregel markiert; keine Prüfung (`reanalysis.similarity`, Abbildung `explore_similarity`) |
| Feste Schwelle statt Top-k (Gedankenexperiment, [Nachtrag 09.12.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle)) | je Strategie C1–C3 über jeden Chunk der vollen Rangfolge: AUC relevanter gegen irrelevante Chunks je Frage (Mittel und Median über die Fragen mit beiden Arten) und gepoolt über alle Fragen (damit muss eine feste Schwelle auskommen; Bindungen zählen halb); Spannweite der Ähnlichkeit des besten relevanten Chunks und des Chunks auf Rang `TOP_K`; Schwelle = Median der Ähnlichkeit auf Rang `TOP_K`; je Frage die Zahl der Chunks mit Ähnlichkeit mindestens der Schwelle, gezählt „keiner“ und „mehr als `config.EXPLORE_THRESHOLD_MANY`“; keine Prüfung (`reanalysis.threshold`, Tabelle `explore_threshold`) |

### Effizienz der Strategien

Teil von `--mode reanalyse` ([ADR 0054, Nachtrag 30.11.2026](../adr/0054-abbildungen-mit-unsicherheit.md#nachtrag-30112026-effizienz);
Schlüssel `reanalysis.efficiency`, Tabelle und Abbildung `explore_efficiency`; Format:
[Datenformate](data-formats.md#explorative-auswertung-outputexplore)). Je Paar a − b aus
`config.EXPLORE_EFFICIENCY_PAIRS` (C3 − C1, C3 − C2, C1 − C2):

| Größe | Verfahren |
|---|---|
| Kontext-Tokens | Summe der Tokens der ersten `TOP_K` Chunks je Frage; gepaarte Differenz mit 95-%-Bootstrap-Intervall (`ANALYSIS_CI_LEVEL`, `ANALYSIS_BOOTSTRAP_REPS`, `ANALYSIS_SEED`) |
| Relative Ersparnis | Verhältnis der Mittel minus eins, 95-%-Bootstrap-Intervall; dazu der Anteil der Fragen, in denen a weniger Tokens braucht |
| Qualität | Differenz des Gesamtwerts im Satz `config.EXPLORE_EFFICIENCY_SET` (`hybrid` = gemischter Satz) mit dem TOST-Intervall (90 %, wie [Äquivalenztest](#explorative-auswertung)) |

Ohne Kontext-Tokens ist der Block `null` und die Abbildung entfällt, jeweils mit Hinweis.

**Stresstest** (bezahlte Schritte, nur mit Jonas' Freigabe): fünf neue Bedingungen aus Generator × k mit je 144
Antworten C1–C3 und K0 mit dem schwachen Modell; Raster, Modelle und Regeln in
[ADR 0052](../adr/0052-explorative-auswertung-und-stresstest.md). Innerhalb einer Bedingung unterscheidet sich nur das
Chunking.

| Analyse | Verfahren |
|---|---|
| Antwortqualität je Bedingung | Mittel je Kriterium und Gesamtwert, nur Werte des Sprachmodells (auch die Zelle `gpt-6-luna`, k = 5: `llm_rater/scores.csv` des Hauptlaufs, oder `main-k5`/`luna-k5`, wenn die Vorabprüfung einen Modellwechsel fand; `explore_sets.k5_cell_scores_file`); Friedman mit Kendalls W und n, p unkorrigiert; Paardifferenzen mit 95-%-Bootstrap-Intervall (`config.ANALYSIS_BOOTSTRAP_REPS`, `ANALYSIS_SEED`, wie [Statistische Auswertung](#statistische-auswertung)) |
| Effekt über die Bedingungen | Kendalls W und Paardifferenzen über k und Generator: wächst der Strategieeffekt bei kleinerem k oder schwächerem Generator? |
| RAG gegen K0 | je Generator und k: Mittel der gepaarten Differenzen Strategie minus K0 über `config.CONTROL_CRITERIA` (Gesamtwert der vier gemeinsamen Kriterien) mit 95-%-Bootstrap-Intervall, beschreibend; beide Seiten mit den Werten des Sprachmodells; K0 von `gpt-6-luna` aus `explore_sets.k0_cell_scores_file`, K0 des schwachen Modells aus `mini-k5` |
| RAGAS | Mittel und Kendalls W je Bedingung; Faithfulness und Response Relevancy für jede neue Bedingung, Context Precision und Context Recall einmal je neuem k |

Fehlende Werte (eine Frage ohne Wert in einer Strategie, ein RAGAS-NaN): Die gepaarten Rechnungen nutzen nur Fragen
mit Werten in allen verglichenen Strategien und nennen n.

`--mode analyse` liest jede Datei nur so, wie ihr Laufeintrag sie gehasht hat (`scores.csv` eines Sets:
`explore_scores`; `scores_control.csv`: `summarise_control`; `ragas_scores.csv`: `ragas`; `llm_rater/scores.csv` des
Hauptlaufs: die LLM-Ausgaben des letzten `hybrid_summarise`-Eintrags), und verweigert ein Set, dessen Richter
(`llm_rater`, `llm_rater_control`, `ragas`) eine andere Erstellzeit hat als die gespeicherte Vorabprüfung. Fehlt eine
Datei, weil eine Bedingung nicht lief, wird das als Hinweis in `explore.json` vermerkt und die übrigen Bedingungen
werden ausgewertet; eine geänderte Datei bricht ab.

### Robustheit

`--mode robustness` und Korrekturen der Nachauswertung ([Nachtrag 30.11.2026 (Robustheit)](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-robustheit-der-explorativen-auswertung)):

- **p-Werte:** neben jedem unkorrigierten p das Holm-korrigierte je Familie (`p_holm`): Retrieval-Kurven (Metrik × k),
  Budget je Regel, Friedman des Stresstests über die Zellen, RAGAS des Stresstests je Metrik über die Zellen,
  Kontextmetriken je Metrik über k.
- **Äquivalenz:** gleichwertig, wenn das 90-%-Intervall strikt innerhalb von ±m liegt, geprüft an den auf
  `config.JSON_DECIMALS` gerundeten Grenzen; „kleinste Grenze“ ist max(|untere|, |obere|) dieser Grenzen, auf
  `config.EXPLORE_MARGIN_DECIMALS` Stellen abgerundet; gleichwertig für jede größere Grenze. ±0,2 entspricht einer Stufe in einem der fünf Kriterien.
- **H2 innerhalb der Fragen:** je Frage und Paar ΔRecall (bei dem k der Zelle) und ΔGesamtwert; Vorzeichentafel; unter
  den Paaren mit ΔRecall ≠ 0 die Anteile „folgt“ (gleiche Richtung), „gleich“ (Antwort unverändert), „gegenläufig“;
  Spearmans ρ der Differenzen rein beschreibend (die drei Paare einer Frage sind abhängig). Gemischter Satz bei k = 5
  und die sechs Zellen des Stresstests.
- **Richter:** auf den 72 von beiden bewerteten Antworten je Prüffrage die Vierfeldertafel und die
  Positivübereinstimmung 2·beide/(Mensch + Sprachmodell) (`null`, wenn keiner das Ereignis meldet); dreistufige
  Prüffragen auf das kritische Ereignis (nicht voll belegt; Halluzination vorhanden), Kernpunkte gepoolt (Ereignis
  „fehlt“). Je Strategie Sprachmodell minus Mensch und je Paar die Differenz der Strategiedifferenzen, jeweils mit
  Bootstrap-Intervall auf den Fragen, die beide für alle Strategien bewertet haben.
- **Feineres Maß:** je Antwort der Anteil abgedeckter Kernpunkte (eine Ablehnung zählt 0) und die Ablehnungsquote je
  Strategie; je Paar der exakte zweiseitige Vorzeichentest über die Fragen mit unterschiedlichem Gesamtwert.

### Robustheitsläufe

`--mode runs-*` ([ADR 0053](../adr/0053-explorative-robustheitslaeufe.md)): fünf bezahlte Läufe und ein
Retrieval-Lauf, getrennt vom Hauptlauf (dessen Dateien nur gelesen werden) und vom Stresstest; Sets unter
`config.ROBUST_DIR` (`data/explore/robust/`), Budget `config.ROBUST_BUDGET_USD`, Läufe in `config.ROBUST_RUNS`.
Formate, Tabellen und Abbildungen: [Datenformate](data-formats.md#robustheitsläufe-dataexplorerobust) und
[Datenformate, `robust_runs`](data-formats.md#explorative-auswertung-outputexplore).

| Lauf | Was | Richter | Misst |
|---|---|---|---|
| `repeat-rate` (A2) | Antworten C1–C3 des Hauptlaufs, neu bewertet | `config.LLM_RATER_MODEL` | Rauschen der Bewertung |
| `repeat-gen` (A1) | Antworten C1–C3 bei k = `TOP_K` neu erzeugt (Prompt, Seed, Kontexte des Hauptlaufs) | `config.LLM_RATER_MODEL` | Rauschen von Generierung und Bewertung |
| `c3tok-luna`, `c3tok-mini` (B) | nur C3, je Frage k_q Chunks (1 … `config.C3TOK_MAX_K`), deren Tokensumme der von C1s Top-`TOP_K` am nächsten kommt (Gleichstand: kleineres k), mit `config.LLM_MODEL` bzw. `config.STRESS_WEAK_MODEL` | `config.LLM_RATER_MODEL` | Struktur oder Kontextmenge |
| `judge2-main` (C) | Antworten C1–C3 und K0 des Hauptlaufs | `config.JUDGE2_MODEL` | Abhängigkeit vom Richter |
| `embed-small` (E) | Chunks C1–C3, K1 und Fragen mit `config.EMBED_SMALL_MODEL`, nur Retrieval (exakt, Hauptregel der Relevanz) | – | Abhängigkeit vom Embedding |

Auswertung (`--mode runs-analyse`, ohne API; Intervalle 90 %, Bootstrap über die Fragen):

- **Rauschband:** je Vergleich aus `config.ROBUST_NOISE_COMPARISONS` (A2 gegen Hauptlauf, A1 gegen Hauptlauf, A1
  gegen A2) und Strategiepaar die Änderung der gepaarten Differenz des Gesamtwerts; dazu Test-Retest je Antwort
  (Anteil gleicher Gesamtwerte, mittlere absolute Differenz, Gwets AC2). Tabelle und Abbildung `explore_noise`.
- **C3 tokengleich (B):** gegen C1, C2 und C3 bei k = `TOP_K` derselben Zelle, mit Tokenkontrolle und je
  Fragegruppe. Tabelle und Abbildung `explore_c3tok`.
- **Zweiter Richter (C):** Übereinstimmung mit Richter 1 und mit Jonas (Maße wie `agreement_llm.tex`),
  Strategiedifferenzen je Richter, je Fragegruppe, RAG gegen K0. Tabellen `explore_judge2`,
  `explore_judge2_strategy`, Abbildung `explore_judge2`.
- **Embedding (E):** Retrieval-Kurven und Budget mit dem kleinen neben dem großen Modell, Friedman mit Holm
  (`config.ROBUST_EMBED_METRICS`). Tabelle und Abbildung `explore_embedding`.

Ein fehlender Lauf ist in seinem Block `null` und steht als Hinweis in `notes`.

### Fragegruppen (H3)

`--mode classes` ([ADR 0052, Nachtrag 30.11.2026](../adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse)):
Differenz des Gesamtwerts C3 − C1 und C3 − C2 je Fragetyp und Konstruktionsklasse ([ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md)),
in jeder der sechs Zellen des Stresstests (nur Werte des Sprachmodells) und als Referenz im gemischten Satz.

- **Je Gruppe beschreibend:** Mittel über die Fragen der Gruppe mit Werten aller drei Strategien; Bootstrap-Intervall
  (90 %, `config.ANALYSIS_BOOTSTRAP_REPS`, `config.ANALYSIS_SEED`) in der Hauptzelle und im gemischten Satz; Zahl der
  Zellen mit C3 vorn bzw. hinten. Keine p-Werte je Gruppe.
- **Globaler Test:** je Gliederung (Typ, Klasse) und Vergleich ein Kruskal-Wallis-Test über die Gruppen auf dem Mittel
  der Differenz je Frage über die Zellen; p aus `config.EXPLORE_CLASS_PERMUTATIONS` Permutationen der
  Gruppenetiketten (Seed `config.EXPLORE_CLASS_SEED`, p = (1 + Zahl der H ≥ H_beobachtet) / (1 + Permutationen)),
  Effektstärke ε² = H/(n − 1); unkorrigiert und Holm über die vier Tests.
- **Mechanismus:** Recall@k (`config.EXPLORE_CLASS_RECALL_KS`, Präfixe der Rangliste, Hauptregel der Relevanz) und
  Tokens der ersten k Chunks (`config.EXPLORE_CLASS_TOKEN_KS`) je Gruppe und Strategie; die fünf Kriterien je Gruppe,
  erst je Zelle gemittelt, dann über die Zellen.
- **Adaptive Strategie:** je Zelle für jede Frage die Strategie mit dem höchsten Mittel unter den *anderen* Fragen
  ihres Typs (Leave-one-question-out; allein in ihrem Typ: alle anderen Fragen; Gleichstand C1 vor C2 vor C3); dazu
  dasselbe nach Klasse, die beste Einzelstrategie, das Orakel (Maximum je Frage) und Router minus beste
  Einzelstrategie mit Bootstrap-Intervall. Der Typ ist aus dem Katalog bekannt, der Wert also optimistisch.
- **Richtereffekt:** auf den Fragen, die Jonas und das Sprachmodell bewertet haben, die Strategiedifferenz laut
  Sprachmodell minus die laut Jonas mit Bootstrap-Intervall.
