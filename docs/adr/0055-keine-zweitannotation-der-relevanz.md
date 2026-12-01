# 0055. Keine Zweitannotation der Relevanz

## Status

Angenommen (01.12.2026, von Jonas entschieden); ersetzt den
[Nachtrag 01.12.2026 von ADR 0046](0046-zweitbewertung.md#nachtrag-01122026-zweitannotation-der-relevanz-als-llm-gegenprobe)
(LLM-Gegenprobe der Relevanz), bevor etwas davon umgesetzt war.

## Kontext

- Die relevanten Abschnitte je Frage (`relevant_section_ids`) hat nur Jonas annotiert. Sie bestimmen alle
  Retrieval-Werte (Recall, MRR und die Kurven über k), nicht aber die Antwortqualität, die gegen die eingefrorenen
  Kernpunkte bewertet wird.
- ADR 0046 hatte die Zweitannotation nur vorgemerkt; der Nachtrag vom 01.12.2026 sah eine LLM-Gegenprobe über alle
  48 Fragen vor. Sie hätte Code, einen bezahlten Lauf und Zeit nach den Klausuren gekostet, die für das Schreiben fehlt.
- Die Labels sind für C1–C3 dieselben, wurden auf Abschnittsebene ohne Kenntnis der Chunks gesetzt und vor jedem
  Ergebnis eingefroren ([ADR 0017](0017-fragenkatalog.md)). Ein Annotationsfehler kann eine Frage trotzdem ungleich
  treffen, wenn nur manche Strategien den betroffenen Abschnitt finden; er wirkt als Rauschen, nicht als Verzerrung
  zugunsten einer Strategie. Rauschen kann einen kleinen Unterschied verdecken.
- Die Retrieval-Vergleiche sind schon anders abgesichert: mehrere Relevanzregeln, Kontrolle K1, kleineres
  Embedding-Modell und k = 1 bis 10 ([ADR 0052](0052-explorative-auswertung-und-stresstest.md),
  [ADR 0053](0053-explorative-robustheitslaeufe.md)); der Hauptbefund der Antwortqualität hängt nicht an der Relevanz.

## Entscheidung

Wir werden die Relevanz nicht zweitannotieren, weder durch eine Person noch durch ein Sprachmodell. Die Ground Truth
bleibt Jonas' eingefrorene Annotation.

## Konsequenzen

- Positiv: Der praktische Teil ist abgeschlossen; keine Kosten, kein Code.
- Negativ: Für die Relevanz gibt es kein Übereinstimmungsmaß. Die Arbeit nennt die Annotation durch eine Person als
  Grenze der Retrieval-Werte und ihres Vergleichs (Kap. 3.6): Annotationsfehler wirken als Rauschen und können kleine
  Unterschiede verdecken.
- Neutral: Die Zweitbewertung der Antworten (ADR 0046, ADR 0051) bleibt unberührt.
