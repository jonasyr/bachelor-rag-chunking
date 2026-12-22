# Protokoll der Literatursuche

*[Doku-Index](../README.md) · Referenz · Verwandt: [Literaturbasis](literature.md), [Forschungsdesign](../explanation/research-design.md), [ADR 0018](../adr/0018-literaturbasis.md)*

Vollständiges Protokoll der Suche nach vergleichenden Studien zum Chunking, auf das Anhang A der Arbeit
(„Literatursuche“, Tabelle „Suchbegriffe und Treffer der Literatursuche“) verweist. Die Tabelle dort ist ein Auszug
dieser Seite. Kandidaten stehen unter ihrem BibTeX-Key in der Arbeit; vollständige Angaben im Literaturverzeichnis
der Arbeit, die Quellen bis zum 30.11.2026 auch in der [Literaturbasis](literature.md).

## Vorgehen

- **Suchtermine:** 26.10.2026 (erste Suche) und 01.12.2026 (Wiederholung mit denselben und erweiterten
  Suchbegriffen).
- **Datenbanken:** Semantic Scholar (Suche ohne Jahresfilter, sofern nicht anders vermerkt), arXiv (Feldsuche
  `all:`, `abs:`, `ti:`), ergänzend eine Websuche (u. a. ACL Anthology, Titelprüfung gegen Crossref). IEEE Xplore
  und die ACM Digital Library wurden nicht direkt durchsucht; ihre Beiträge wurden über Semantic Scholar erfasst.
  Nicht abgedeckt: Google Scholar.
- **Sichtung:** Titel und Kurzfassungen; bei Semantic Scholar am 26.10.2026 die ersten 20, am 01.12.2026 die ersten
  50 Treffer je Suche (am 01.12.2026 ausgewertet die Treffer ab 2024). Kandidaten wurden bibliografisch gegen Crossref
  geprüft, die engsten Treffer zusätzlich am Volltext, sofern zugänglich.
- **Ausfälle:** Einzelne Abfragen bei Semantic Scholar beantwortete der Dienst am 01.12.2026 wegen Überlastung nicht
  (HTTP 429); sie sind unten mit „–“ markiert.
- **Leitfrage:** Gibt es eine begutachtete Studie, die strukturbasiertes Chunking gegen größenbasiertes Chunking mit
  und ohne Überlappung auf Prosa-Entwicklerdokumentation vergleicht, die Antwortqualität misst und das Vorwissen des
  Antwortmodells kontrolliert?

## Suche am 26.10.2026

| Datenbank | Suchbegriffe | Treffer | gesichtet |
|---|---|---|---|
| Semantic Scholar | chunking strategies retrieval-augmented generation software documentation | 697 | 20 |
| Semantic Scholar | chunking RAG technical documentation | 296 | 20 |
| Semantic Scholar | chunking RAG developer documentation question answering | 778 | 20 |
| Semantic Scholar | chunking API documentation retrieval-augmented generation | 2421 | 20 |
| Semantic Scholar | chunking RAG Markdown documentation | 79 | 20 |
| arXiv | `all:chunking AND all:"retrieval-augmented" AND all:documentation` | 20 | alle |
| arXiv | `all:chunking AND all:RAG AND all:"API documentation"` / `Markdown` / `"software documentation"` | 2 / 5 / 0 | alle |
| arXiv | `abs:chunking AND abs:"developer documentation"` / `"technical documentation" AND RAG` / `"code documentation"` | 1 / 7 / 2 | alle |
| arXiv | `abs:chunking AND abs:documentation AND abs:software` | 12 | alle |
| Websuche (u. a. ACL Anthology) | chunking strategies RAG software documentation; Titelprüfungen | je ca. 9 | alle |

**Ergebnis:** keine Studie, die die Leitfrage erfüllt. Engste Treffer: Pham Doan und Luong Ngoc (2025;
überschriftenbasiertes Chunking auf AWS-Benutzerhandbüchern, am Volltext geprüft: keine größenbasierte Baseline,
Bewertung allein durch ein Sprachmodell), Dhakal et al. (2026; nur semantisches Chunking gegen ganzes Dokument, nur
Retrieval) und ein Preprint von Yang (2026, arXiv:2608.00824; strukturbewusstes Chunking, nur Retrieval).

## Wiederholung am 01.12.2026

| Datenbank | Suchbegriffe | Treffer | übernommen (Kandidaten) |
|---|---|---|---|
| Semantic Scholar | chunking strategies retrieval-augmented generation software documentation | 763 | – |
| Semantic Scholar | chunking RAG technical documentation | 334 | `demattos2026manuals` |
| Semantic Scholar | chunking RAG developer documentation question answering | 855 | `khamsepour2026ciena` |
| Semantic Scholar | chunking API documentation retrieval-augmented generation | 2680 | – |
| Semantic Scholar | chunking RAG Markdown documentation | 83 (nur 2024–2026; ohne Filter nicht beantwortet) | – |
| Semantic Scholar | structure-aware chunking retrieval-augmented generation | – (nicht beantwortet) | – |
| Semantic Scholar | heading-based chunking RAG | – (nicht beantwortet) | – |
| Semantic Scholar | chunk overlap retrieval-augmented generation | 1537 | – |
| Semantic Scholar | fixed-size chunking overlap evaluation RAG | 1026 | `bennani2026chunking`, `chauhan2026bottleneck`, `zhou2026chunking` |
| Semantic Scholar | chunking strategies RAG survey | – (nicht beantwortet) | – |
| Semantic Scholar | chunking benchmark retrieval-augmented generation | 5262 | – |
| Semantic Scholar | document chunking answer quality RAG evaluation | 5521 | `smigielski2026chunking`, `demoura2026adaptive` |
| arXiv | `all:chunking AND all:"retrieval-augmented" AND all:documentation` | 296 | – |
| arXiv | `all:chunking AND all:RAG AND all:"API documentation"` / `Markdown` / `"software documentation"` | 2 / 5 / 0 | – |
| arXiv | `abs:chunking AND abs:"developer documentation"` / `"technical documentation" AND RAG` / `"code documentation"` | 1 / 7 / 2 | – |
| arXiv | `abs:chunking AND abs:documentation AND abs:software` | 11 | – |
| arXiv | `abs:chunking AND abs:overlap AND abs:"retrieval-augmented"` | 28 | – |
| arXiv | `abs:chunking AND abs:"structure-aware" AND abs:retrieval` / `abs:heading AND abs:retrieval` | 25 / 29 | – |
| arXiv | `ti:chunking AND abs:RAG` / `ti:chunking AND abs:"retrieval-augmented"` | 65 / 67 | – |
| arXiv | `abs:chunking AND abs:survey AND abs:"retrieval-augmented"` | 0 | – |
| Websuche (u. a. ACL Anthology, Crossref-Titelprüfung) | survey chunking strategies RAG 2025 2026; Markdown heading-based chunking technical documentation; `site:aclanthology.org` chunking documentation; developer/software documentation chunking evaluation | je ca. 9–10, nicht gezählt | `zhou2026chunking`, `alshabrawi2026survey` |

Bei Semantic Scholar wurden je Suche die ersten 50 Treffer gesichtet. Die arXiv-Abfrage
`all:chunking AND all:"retrieval-augmented" AND all:documentation` lieferte am 26.10.2026 20, am 01.12.2026 296
Treffer, während die übrigen arXiv-Zahlen fast gleich blieben; vermutlich hat sich die Auswertung von `all:` geändert,
die Zahl ist deshalb nur bedingt vergleichbar.

**Ergebnis:** weiterhin keine Studie, die die Leitfrage erfüllt. Die neuen Kandidaten decken jeweils Teile ab und
schärfen die Formulierung der Forschungslücke ([Forschungsdesign](../explanation/research-design.md)):

- de Mattos et al. (2026, ICCE): größenbasiert (beide Varianten mit Überlappung) gegen strukturbasiert auf
  Benutzerhandbüchern, Antwortqualität nur über lexikalische und Ähnlichkeitsmaße.
- Khamsepour et al. (2026, SANER): Software-Spezifikationen, Sprachmodell als Bewerter mit Abgleich gegen
  Expertenurteile, kein überschriftenbasiertes Chunking.
- Bennani und Moslonka (2026, ECIR): Überlappung 0 % gegen 20 % auf Natural Questions, ohne messbaren Nutzen der
  Überlappung; kein strukturbasiertes Chunking.
- Chauhan und Hegde (2026, DATA): Chunking erklärt auf allgemeinsprachlichen Korpora kaum Varianz (Gegenposition).
- Zhou et al. (2026, SIGIR): Taxonomie der Chunking-Verfahren, nur Retrieval; zählt auch größenbasiertes Chunking zu
  „structure-based“, daher definiert die Arbeit „strukturbasiert“ als überschriftenbasiert.
- Alshabrawi et al. (2026, IEEE Access): Übersicht über 17 Primärstudien, Evaluation zersplittert.
- Śmigielski et al. (2026, Procedia Computer Science) und de Moura Júnior et al. (2026, LREC): verwandte Vergleiche auf
  anderen Korpora.

Geprüft und ohne Einfluss auf die Lücke (Preprints, andere Domäne oder anderer Gegenstand): u. a. Kuehlkamp et al.
(2026, arXiv:2610.10170), Bolognesi et al. (2026, arXiv:2605.07517), Shaukat et al. (2026, arXiv:2603.06976), Wu et al.
(2026, arXiv:2605.04763), Caspari et al. (2026; am Volltext geprüft: keine Variante ohne Überlappung, kein
strukturbasiertes Chunking). Zwei Quellen aus Zeitschriften mit nicht nachvollziehbarer Begutachtung wurden
verworfen.
