# Fragenkatalog (Ground Truth)

*[Doku-Index](../README.md) · Referenz · Verwandt: [Fragenkatalog erstellen](../how-to/build-the-question-catalogue.md), [Datenformate](data-formats.md#fragen-und-ground-truth), [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md)*

**Eingefroren am 16.11.2026** (`data/evaluation/catalogue_freeze.json`): 48 Fragen, Quoten wie
unten erfüllt, Closed-Book-Prüfung 35 retrieval-abhängig, 13 bekannt
([ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md)).

Praktischer Schreibleitfaden mit Checkliste (englisch): [Question writing guide](question-writing-guide.md).

**Umfang:** 48 Fragen ([ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md), im Rahmen von [ADR 0017](../adr/0017-fragenkatalog.md): 30–60).

**Fragetypen (englisch):**

| Typ | Wert (`type`) | Anzahl | Beispiel aus `questions.csv` |
|-----|---------------|------:|----------|
| Faktisch | `factual` | 12 | Q011: What is the time limit for sending telemetry events when an e2e command finishes? |
| Prozedural | `procedural` | 12 | Q001: How do I install the e2e Claude Code plugin? |
| Konzeptuell | `conceptual` | 12 | Q015: Why would developers execute a script before a web page starts in an e2e test? |
| Vergleichend | `comparative` | 6 | Q005: How should developers configure e2e agent authentication for local development compared to CI environments? |
| Einschränkung/Fehler | `limitation` | 6 | Q022: What error does e2e throw when `locator.nth()` receives a negative or non-integer index? |

Je Typ eine Frage des eingefrorenen Katalogs; alle 48 stehen in `data/evaluation/questions.csv`.

**Konstruktionsklassen (`difficulty`, je 12 Fragen):**

| Wert | Regel |
|------|-------|
| `single` | genau ein relevanter Abschnitt; dessen Hauptinhalt ist die Antwort |
| `multi-section` | mindestens zwei relevante Abschnitte, alle für die Antwort nötig; ein Abschnitt innerhalb eines anderen angegebenen zählt nicht mit |
| `detail` | genau ein Abschnitt; die Antwort ist ein einzelnes Faktum (Referenzantwort höchstens 30 Wörter) |
| `paraphrase` | genau ein Abschnitt; die Frage teilt kein Inhaltswort mit dem Titel des Abschnitts oder seiner Seite |

Ein angegebener Abschnitt, der innerhalb eines anderen angegebenen liegt, ist in jeder Klasse ein Befund und vor dem
Einfrieren zu entfernen. Wortvergleich, Begründung und Umfang: [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md). **Bereiche:** je Bereich
mindestens so viele Fragen mit einem relevanten Abschnitt darin, wie der Bereich Slots hat (`config.AREA_MIN_QUESTIONS`,
[Konfiguration](configuration.md#fragenkatalog); Zahlen je Bereich: [Korpus](corpus.md#bereiche);
[ADR 0039](../adr/0039-stichprobenplan-e2e.md)); eine Frage zählt für jeden Bereich, den sie berührt.

**Felder:** zwei Dateien, Formate in [Datenartefakte und Formate](data-formats.md#fragen-und-ground-truth):

- `questions.csv`: `question_id`, `question`, `type`, `difficulty`, `notes`
- `ground_truth.csv`: `question_id`, `expected_answer`, `relevant_doc_ids`, `relevant_section_ids`

**Auswahl der Themen:** Je Slot zieht ein fester Stichprobenplan einen Ausgangsabschnitt (nach Textlänge, Seed
`config.CATALOGUE_SEED`) und eine Konstruktionsklasse; Jonas wählt den Typ und schreibt Frage, Antwort und Annotation.
Sprünge nur mit festem Grund, KI-Vorschläge werden protokolliert und von Jonas entschieden ([ADR 0031](../adr/0031-stichprobenplan-und-ki-durchsicht.md));
KI-Hilfen vor dem Schreiben (Überschneidungsliste, Leitfragen, Typvorschlag) legen nichts fest, Jonas übernimmt per Klick
([ADR 0049](../adr/0049-schreibhilfen-im-editor.md));
Slots und Reserve je Bereich nach [ADR 0039](../adr/0039-stichprobenplan-e2e.md) (`config.CATALOGUE_AREA_SLOTS`,
`config.CATALOGUE_RESERVE`).

Die Fragen werden mit `src/catalogue.py screen` ohne Kontext beantwortet ([ADR 0040](../adr/0040-closed-book-pruefung.md)),
mit `src/catalogue.py check` geprüft und mit `src/catalogue.py freeze` eingefroren
([ADR 0030](../adr/0030-einfrieren-des-fragenkatalogs.md)); Ablauf:
[Fragenkatalog erstellen](../how-to/build-the-question-catalogue.md).

## Regeln für Annotation und Aufbau

- Referenzantworten und relevante Abschnitte stehen fest, bevor irgendein Retrieval auf den Fragen läuft; spätere
  Ergänzungen nur als gekennzeichnete Sensitivitätsanalyse ([ADR 0017](../adr/0017-fragenkatalog.md),
  [ADR 0027](../adr/0027-blinde-annotation.md)).
- H2/H3-Abschnitte annotieren, einen H1-Abschnitt nur, wenn die ganze Seite die Antwort ist, mit Begründung in `notes`
  ([ADR 0022](../adr/0022-h1-abschnitte-in-ground-truth.md)); `catalogue.py check` meldet einen H1-Abschnitt ohne
  Begründung, das Einfrieren lehnt ihn ab.
- Relevante Abschnitte im ganzen Korpus suchen, auch im Tab Reference, nicht nur auf der naheliegenden Seite.
- Schwere Fragen haben einen festen Anteil: umgesetzt durch die Konstruktionsklassen oben (36 von 48 nicht `single`,
  [ADR 0029](../adr/0029-fragetypen-und-konstruktionsklassen.md)).

Die letzten beiden Regeln folgen aus den Pilotproben auf dem Vue-Korpus
([Experiment-Protokoll Vue](experiment-record-vue.md#pilotproben-auf-dem-erweiterten-korpus-14102026)); welche
Retrieval-Metriken deshalb neben Hit@5 berichtet werden, steht in [Evaluation](evaluation.md#retrieval-evaluation).

**Closed-Book-Prüfung.** Jede Frage wird ohne Kontext beantwortet; trifft die Antwort den Kernpunkt der
Referenzantwort, ist die Frage retrieval-unabhängig (`hit`) und bleibt im Katalog, markiert in
`closed_book_screen.csv` (Spalte `core_point`). Mindestens `ceil(2/3 × 48)` = 32 Fragen müssen retrieval-abhängig
sein (`config.CLOSED_BOOK_MIN_DEPENDENT_SHARE`); eingefroren wird erst, wenn jede Frage zu ihrem aktuellen Fragetext
beantwortet und zu ihrer aktuellen Referenzantwort beurteilt ist ([ADR 0040](../adr/0040-closed-book-pruefung.md)).

Jeder Befund (Quoten, Klassen, Bereiche, Dubletten, offene Vorschläge, Closed-Book-Prüfung) lässt die strenge
Prüfung scheitern und blockiert damit auch `freeze`; Ablauf: [Fragenkatalog
erstellen](../how-to/build-the-question-catalogue.md).
