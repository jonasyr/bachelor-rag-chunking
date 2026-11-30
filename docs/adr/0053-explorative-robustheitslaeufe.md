# 0053. Explorative Robustheitsläufe

## Status

Angenommen (30.11.2026; Läufe A (Wiederholung von Antworten und Bewertung), B (C3 tokengleich mit `gpt-6-luna` und
`gpt-4o-mini`), C (zweiter Richter auf Hauptlauf und K0) und E (Embedding-Prüfung), Budget und Abgleich je Frage von
Jonas entschieden am 30.11.2026; Rauschband auf der Skala der Strategiedifferenzen, Weglass-Regeln bei Modellwechsel,
eigene Kostenrechnung unter `data/explore/robust/` und das Ausgaben-Protokoll sind Vorschläge von Claude); ergänzt
[ADR 0052](0052-explorative-auswertung-und-stresstest.md) (explorative Auswertung), [ADR 0033](0033-antwortmodell.md)
(Fingerabdruck beim zweiten Richter), [ADR 0048](0048-korpus-und-chunk-vektoren-versioniert.md) (Vektoren des kleinen
Embedding-Modells) und [ADR 0050](0050-journal-und-fortsetzen-der-api-schritte.md) (Journal der neuen Schritte).
Entwurf: [Spec](../superpowers/specs/2026-11-30-explore-robustness-runs-design.md). Abbildungen der Läufe ergänzt durch
[ADR 0054](0054-abbildungen-mit-unsicherheit.md).

## Kontext

- Die explorative Auswertung (ADR 0052) und ein simuliertes Vorab-Gutachten zur Methodik (30.11.2026, PaperLab
  `planning/review/gutachten-methodik-2026-11-30.md`) lassen drei Fragen offen, die nur neue API-Aufrufe beantworten:
  - **Rauschen:** Es gibt je Frage und Strategie genau eine Antwort und eine Bewertung. Ob die Strategie-Unterschiede
    (≤ 0,16 Punkte) über dem Unterschied zweier identischer Läufe liegen, ist unbekannt.
  - **Kontextmenge:** C3 bekommt bei k = 5 rund 16 % weniger Tokens (`efficiency.tex`). Ob Struktur oder Menge wirkt,
    ist offen; die Klassenanalyse (ADR 0052, Nachtrag 30.11.2026) zeigt C3 bei Detailfragen mit kleinem ersten Chunk
    im Nachteil.
  - **Richter:** `gpt-6-sol` bewertet C3 gegenüber C1 um +0,075 Punkte günstiger als Jonas (90-%-Intervall [+0,025;
    +0,133], 24 Fragen, `explore_judge_strategy.tex`). Ein zweiter Richter zeigt, ob Muster vom Richter abhängen.
- Die Literatur erwartet größere Chunking-Effekte mit schwächeren Embeddings (Bhat et al., 2025); das Embedding wurde
  bisher nicht variiert.
- Restguthaben laut Jonas: 9,57 USD; der Stresstest kostete 17,28 USD.
- Erwogen wurden eigene Skripte je Lauf (umgehen die Schutzmechanismen) und das Erweitern der Bedingungen des
  Stresstests (bricht dessen Vorabprüfung und Tests); gewählt sind neue Codepfade neben der Mechanik des Stresstests.

## Entscheidung

Wir werden fünf kleine bezahlte Läufe und einen Retrieval-Lauf durchführen, alle explorativ und getrennt vom Hauptlauf,
dessen Dateien nur gelesen werden:

| Lauf | Was | Richter |
|---|---|---|
| `repeat-rate` (A2) | Antworten C1–C3 des Hauptlaufs, kopiert, neu bewertet | `gpt-6-sol` |
| `repeat-gen` (A1) | Antworten C1–C3 bei k = 5 neu erzeugt (Prompt, Seed, Kontexte des Hauptlaufs) und bewertet | `gpt-6-sol` |
| `c3tok-luna`, `c3tok-mini` (B) | nur C3, je Frage so viele Chunks, dass die Tokensumme der von C1s Top-5 am nächsten kommt (Gleichstand: weniger Chunks; höchstens `config.C3TOK_MAX_K`), mit `gpt-6-luna` bzw. `gpt-4o-mini` | `gpt-6-sol` |
| `judge2-main` (C) | Antworten C1–C3 und K0 des Hauptlaufs, kopiert | `gpt-4.1-2025-04-14` (`config.JUDGE2_MODEL`) |
| `embed-small` (E) | Chunks C1–C3 und K1 und die 48 Fragen mit `text-embedding-3-small`, nur Retrieval | – |

- **Budget:** `config.ROBUST_BUDGET_USD` = 9,0 USD mit dem Aufschlag des Stresstests (1,25); gezählt werden nur die
  Läufe unter `data/explore/robust/`, über deren Laufeinträge und ein Ausgaben-Protokoll, an das nur angehängt wird
  (`robust/spending.jsonl`), so dass ein verschobener oder gelöschter Ordner die Ausgaben nicht senkt.
- **Vorabprüfung** (kostenlos) vor dem ersten Aufruf: Erstellzeit von Antwortmodell, Richter, schwachem Modell und
  zweitem Richter, Kostenschätzung je Lauf, Urteil gegen das Budget. Weglass-Regeln: Ist `gpt-6-luna` geändert,
  entfallen `repeat-gen` und `c3tok-luna`; ist `gpt-6-sol` geändert, laufen nur `judge2-main` und `embed-small`; ist
  das schwache Modell geändert, entfällt `c3tok-mini`. Jeder bezahlte Schritt prüft Budget und Modellstand vor dem
  ersten Aufruf erneut, setzt aus dem Journal fort und überschreibt nie (ADR 0050). Jonas gibt nach der Vorabprüfung
  frei.
- **Zweiter Richter:** dieselben Regeln, Prüffragen, Kernpunkte und Einstellungen wie `llm_rater.py`, ohne
  `reasoning_effort`, Temperatur 0, Seed `config.LLM_RATER_SEED`; wechselnde Fingerabdrücke werden protokolliert wie
  beim schwachen Generator (ADR 0052). Ein anderer Anbieter ist mit dem Guthaben nicht möglich.
- **Auswertung** (`explore.py --mode runs-analyse`, ohne API):
  - Rauschband (Hauptzahl) auf der Skala der Schlussfolgerung: je Strategiepaar die Änderung der gepaarten Differenz
    zwischen zwei Läufen mit Bootstrap-Intervall über die Fragen, für A2 gegen Hauptlauf, A1 gegen Hauptlauf und A1
    gegen A2; dazu Test-Retest je Antwort.
  - B: C3 tokengleich gegen C1 und C2 bei k = 5 derselben Zelle, mit Tokenkontrolle und je Fragegruppe.
  - C: Übereinstimmung Richter 2 mit Richter 1 und mit Jonas, Strategie-Differenzen je Richter, das Muster je
    Fragegruppe und RAG gegen K0 unter Richter 2.
  - E: Retrieval-Kurven und Budget mit dem kleinen Modell, Friedman mit Holm, neben dem großen.

## Konsequenzen

- Positiv: Die Arbeit kann sagen, wie groß das Rauschen eines identischen Laufs ist, ob C3 mit gleicher Kontextmenge
  anders abschneidet, ob die Ergebnisse am Richter hängen und ob ein schwächeres Embedding die Strategien trennt; jede
  Antwort darauf ist verwertbar.
- Negativ: Alles bleibt explorativ und nach Sicht der Ergebnisse geplant. Der zweite Richter stammt vom selben Anbieter;
  eine Wiederholung mit demselben Seed misst die Nichtdeterminiertheit des Dienstes, nicht die eines anderen Modells.
  B variiert k je Frage und weicht damit bewusst von der Invariante `TOP_K` ab (nur C3, nur explorativ).
- Bedienung: Eine unbrauchbare Antwort (abgeschnitten, leer, nicht im Schema des Richters) wird sofort nach ihrem
  Aufruf erkannt und beendet den Schritt; beim nächsten Start wird sie genau einmal neu angefragt. Vor einem Neustart
  nach einem Abbruch das teilweise Journal committen (sauberer Arbeitsbaum). Wiederholungen des SDK laufen innerhalb
  eines geprüften Aufrufs.
- Neutral: neue Module `src/explore_runs.py` und `src/explore_runs_report.py`, Sets unter `data/explore/robust/`;
  Formate: [Datenformate](../reference/data-formats.md), Ablauf: [Experiment durchführen](../how-to/run-the-experiment.md).

## Literatur

- Bhat, S. R., Rudat, M., Spiekermann, J., & Flores-Herr, N. (2025). *Rethinking chunk size for long-document
  retrieval: A multi-dataset analysis* [Preprint]. arXiv. https://doi.org/10.48550/arXiv.2505.21700
