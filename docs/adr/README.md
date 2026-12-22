# Architekturentscheidungen (ADR)

*[Doku-Index](../README.md) · Entscheidungen*

Verbindliche Entscheidungen der Bachelorarbeit, je Datei eine. ADR 0001–0018 sind aus dem Decision Log des früheren
Ground-Truth-Leitfadens übertragen (D1–D18, Stand Juni 2026); ADR 0019–0055 sind seit der Umsetzung hinzugekommen, ab
0019 ist Dn = ADR n. Der Leitfaden lag als `docs/Ground_Truth_Projektleitfaden.md` im Repo, zuletzt auf Commit
`15304d6^` (`git show 15304d6^:docs/Ground_Truth_Projektleitfaden.md`); „Leitfaden §N“ in ADR 0001–0018 meint seine
Abschnitte, die Links führen zur heutigen Seite des Themas.
Hintergrund: [Forschungsdesign](../explanation/research-design.md); offene Entscheidungen: [Plan](../plan.md).

## Regeln

- Format: Michael Nygard (Status, Kontext, Entscheidung, Konsequenzen); Nummern und Dateinamen bleiben fest. Kontext,
  Entscheidung und Konsequenzen einer angenommenen ADR werden nie geändert; ausgenommen sind Linkziele, wenn eine
  verlinkte Seite umzieht.
- Eine neue oder geänderte Entscheidung bekommt eine neue Datei mit der nächsten Nummer. Die ältere ADR bekommt in
  ihrer Statuszeile die Beziehung mit Link; ist sie ganz abgelöst, beginnt die Statuszeile mit „Ersetzt durch …“.
- Nachträge bleiben Teil der ADRs: Ein Nachtrag hält eine spätere Entscheidung fest, die eine ADR erweitert oder
  einengt (präzisiert, korrigiert, Folgeentscheidung). Er ist ein datierter Abschnitt `## Nachtrag TT.MM.JJJJ: Thema`
  am Ende (vor `## Literatur`) und nennt den Entscheider im ersten Satz; die Statuszeile der ADR nennt jeden Nachtrag
  mit Link. Betrifft er weitere ADRs, verweisen deren Statuszeilen aufeinander. Ersetzt er die Entscheidung, ist eine
  neue ADR nötig.
- Jede Beziehung steht in beiden Statuszeilen (neuere ADR: „ergänzt 0033“, ältere: „ergänzt durch 0052“) und in beiden
  Zeilen des Index.
- Die Statuszeile enthält nur Status, Beziehungen und kurze Hinweise mit Link; alles mit eigenem Inhalt steht in einem
  Nachtrag.

## Beziehungen

| Begriff | Bedeutung |
|---|---|
| ersetzt (durch) | Die ganze Entscheidung gilt nicht mehr; die Statuszeile der alten ADR beginnt mit „Ersetzt durch …“. |
| teilweise ersetzt | Einzelne Teile gelten nicht mehr (genannt), der Rest gilt weiter. |
| geändert durch / ändert | Eine Regel der alten Entscheidung gilt in geänderter Form; der Rest bleibt. |
| gegenstandslos durch | Die Regel hängt an etwas Abgelöstem (meist dem Vue-Korpus) und hat keinen Anwendungsfall mehr. |
| ergänzt / erweitert | Fügt etwas hinzu, ohne Bestehendes zu ändern. |
| präzisiert / konkretisiert | Legt fest, was die ältere ADR offen ließ (Wert, Verfahren, Bedingung). |
| umgesetzt durch | Setzt die Entscheidung technisch oder mit konkreten Werten um. |
| Nachtrag | Datierter Abschnitt in derselben ADR (siehe Regeln). |
| Hinweis | Kurze Anmerkung in der Statuszeile: Korrektur eines Belegs im Kontext, geänderter Stand (z. B. Korpus), Verweis. |

## Index

Spalte „Titel“ = Überschrift der Datei; „Status“ = Status und Beziehungen, Kurzform der Statuszeile.

| ADR | Titel | Status |
|---|---|---|
| [0001](0001-korpus-vuejs.md) | Dokumentkorpus: Vue.js-Dokumentation | Ersetzt durch 0038 (e2e); vorher konkretisiert durch 0019, 0025 |
| [0002](0002-zitierstil-apa.md) | Zitierstil: biblatex + biber, APA 7, `\parencite` | Angenommen |
| [0003](0003-kein-praxispartner.md) | Kein Praxispartner | Angenommen; Hinweis: Korpus seit 0038 e2e |
| [0004](0004-zeitraum-und-abgabe.md) | Bearbeitungszeitraum Juli–Dezember 2026, Abgabe 24.12.2026 | Angenommen |
| [0005](0005-drei-chunking-strategien.md) | Drei Chunking-Strategien C1–C3, C4 optional | Angenommen; konkretisiert durch 0021; ergänzt durch 0026; C4-Bedingung präzisiert durch 0028; Hinweis: Korpus seit 0038 e2e |
| [0006](0006-nur-chunking-variiert.md) | Nur das Chunking variiert | Angenommen; Hinweis: Kontrollen K1 (0026) und K0 (0038, 0041) sind keine Strategien |
| [0007](0007-triangulation.md) | Evaluation als Triangulation: manuell primär, RAGAS sekundär | Angenommen; konkretisiert durch 0046; RAGAS konkretisiert und Metriken geändert durch 0047; primäre Bewertung geändert durch 0051 |
| [0008](0008-kosten-als-variable.md) | Kosten/Effizienz als eigene abhängige Variable | Angenommen; ergänzt durch 0044 |
| [0009](0009-hypothesen.md) | Drei geschärfte Hypothesen H1–H3, explorativ | Angenommen; Auswertungsart geändert durch 0044; Nachtrag 22.10.2026 |
| [0010](0010-starke-baseline.md) | Fixed-size mit Overlap ist eine starke Baseline | Angenommen; Hinweis: Autorenreihenfolge Qu, Tu & Bao |
| [0011](0011-forschungsluecke.md) | Forschungslücke: entwicklerorientierte Open-Source-Dokumentation | Angenommen; Hinweis: Domäne im Wortlaut des Exposés; Nachträge 22.10.2026 (zweite Säule nach Pesl et al. (2026) eingeengt), 26.10.2026 (Taiwo kein Beleg), 26.10.2026 (Blogbeitrag entfällt, erste Säule neu) |
| [0012](0012-retrieval-metriken.md) | Retrieval-Metriken: Recall@k, Precision@k, MRR (+ Hit@k) | Angenommen; ergänzt durch 0044 |
| [0013](0013-antwort-rubrik.md) | Antwort-Rubrik: Skala 0–2, fünf Kriterien, gleich gewichtet | Angenommen; ergänzt durch 0032, 0044; Stufen operationalisiert durch 0035; Hinweis: Normierung 0–100 nicht umgesetzt |
| [0014](0014-temperatur-und-topk.md) | Temperatur 0 und top-k 5 konstant | Angenommen; umgesetzt in 0033 |
| [0015](0015-tech-stack.md) | Tech-Stack | Angenommen; konkretisiert durch 0023, 0024; „optional RAGAS“ geändert durch 0047; ergänzt durch 0044 (SciPy) |
| [0016](0016-modell-neutralitaet.md) | Modell-Neutralität | Angenommen; konkretisiert durch 0023 (Embedding-Modell) und 0033 (Antwortmodell) |
| [0017](0017-fragenkatalog.md) | Fragenkatalog: etwa 40 Fragen mit Referenzantworten | Angenommen; präzisiert durch 0027, 0029; technisch umgesetzt durch 0030; ergänzt durch 0022, 0040 |
| [0018](0018-literaturbasis.md) | Literaturbasis: 15 verifizierte Quellen | Angenommen; Hinweis: Literaturbasis seitdem erweitert |
| [0019](0019-korpus-ausschnitt.md) | Korpus-Ausschnitt: ganzes `src/guide/`, nur Composition API | Teilweise ersetzt durch 0025, 0038 (Ausschnitt, Commit) und 0042 (Anker); konkretisierte 0001; ergänzt durch 0020 (gegenstandslos), 0022; Sensitivitätsregel geändert durch 0026 |
| [0020](0020-playground-urls-kuerzen.md) | Kodierte Playground-URLs beim Preprocessing kürzen | Gegenstandslos durch 0038; ergänzte 0019 |
| [0021](0021-c3-grenzen.md) | C3: Untergrenze 50 Tokens, Verschmelzen vor dem Teilen | Angenommen; konkretisiert 0005; ergänzt durch 0026 (auch Begründung der Obergrenze) |
| [0022](0022-h1-abschnitte-in-ground-truth.md) | H1-Abschnitte in der Ground Truth nur, wenn die ganze Seite die Antwort ist | Angenommen; ergänzt 0017, 0019; Hinweis: H1-Anker seit 0042 aus dem Seitenpfad |
| [0023](0023-embedding-modell.md) | Embedding-Modell: text-embedding-3-large mit 3.072 Dimensionen | Angenommen; konkretisiert 0015, 0016 |
| [0024](0024-referenzvektoren-und-exakte-suche.md) | Referenzvektoren speichern und exakt suchen | Angenommen; konkretisiert 0015; Versionierung geändert durch 0045; Archivierung geändert durch 0048 |
| [0025](0025-korpus-guide-api-styleguide.md) | Korpus: Guide, API-Referenz (Composition) und Style Guide auf `40aa88a` | Ersetzt durch 0038; ersetzte Ausschnitt und Commit von 0019 und konkretisierte damit 0001 |
| [0026](0026-c3-vergleichbarkeit.md) | C3-Vergleichbarkeit: Größenkontrolle K1 und faire Sensitivitätsregel | Angenommen; ergänzt 0005, 0021; ändert die Sensitivitätsregel von 0019; Hinweis: Zahlen vom Vue-Korpus (0025), K1-Wert korpusabhängig |
| [0027](0027-blinde-annotation.md) | Relevanz-Annotation blind vor jedem Retrieval; nachträgliche Ergänzungen nur als Sensitivität | Angenommen; präzisiert 0017; technisch umgesetzt durch 0030 |
| [0028](0028-c4-bedingung.md) | C4 nur, wenn der Meilenstein 09.11.2026 (Ground Truth eingefroren) planmäßig erreicht ist | Angenommen; präzisiert 0005; Nachträge 22.10.2026 (C4 nur deskriptiv), 06.11.2026 (C4 entfällt) |
| [0029](0029-fragetypen-und-konstruktionsklassen.md) | Fragetypen, Konstruktionsklassen und Quoten des Fragenkatalogs | Angenommen; präzisiert 0017; ergänzt durch 0031; Bereichsuntergrenzen ersetzt und Stoppwörter angepasst durch 0039; Hinweis: Zahlen vom Vue-Korpus (0025), Quelle des Verhältnisses 2:2:2:1:1 |
| [0030](0030-einfrieren-des-fragenkatalogs.md) | Einfrieren des Fragenkatalogs als technische Sperre | Angenommen; setzt 0017, 0027 technisch um; erweitert durch 0031; ergänzt durch 0040 |
| [0031](0031-stichprobenplan-und-ki-durchsicht.md) | Zufälliger Stichprobenplan und protokollierte KI-Durchsicht des Fragenkatalogs | Angenommen; ergänzt 0029; erweitert 0030; Slotzahlen ersetzt durch 0039; ergänzt durch 0040, 0049; Hinweis: Zahlen vom Vue-Korpus (0025); Nachträge 11.11.2026 (Sprunggrund `content-elsewhere`; Beleg für Slots ohne Frage) |
| [0032](0032-blinde-rubrik-bewertung.md) | Blinde Rubrik-Bewertung der Antworten | Angenommen; ergänzt 0013; ergänzt durch 0034, 0035; Hinweis: Mischen mit Seed (Nachtrag in 0046) |
| [0033](0033-antwortmodell.md) | Antwortmodell und einmalige Generierung | Angenommen; konkretisiert 0016; setzt 0014 um; ergänzt durch 0041, 0050, 0052, 0053; Hinweis: Korpus seit 0038 e2e; Nachtrag 22.10.2026 (Belege) |
| [0034](0034-bewertung-in-der-app.md) | Bewertung in der App | Angenommen; ergänzt 0032; ergänzt durch 0035 |
| [0035](0035-regelbasierte-bewertung.md) | Regelbasierte Rubrik-Bewertung mit Kernpunkten | Angenommen; operationalisiert die Stufen von 0013; ergänzt 0032, 0034; präzisiert durch 0036 (verpflichtend für neue Scaffolds), 0037, 0043 (zwei Regelanpassungen); für K0 ergänzt durch 0041; Intra-Rater-Folgeschritt ersetzt durch 0046; wer bewertet, geändert durch 0051 |
| [0036](0036-regelbasierte-bewertung-verpflichtend.md) | Regelbasierte Bewertung verpflichtend für neue Scaffolds | Angenommen; präzisiert 0035 |
| [0037](0037-praezisierte-pruefregeln-und-vorbefuellte-kernpunkte.md) | Präzisierte Prüfregeln und vorbefüllte Kernpunkte | Angenommen; präzisiert 0035; präzisiert durch 0043 |
| [0038](0038-korpus-e2e.md) | Korpus: e2e-Dokumentation statt Vue.js; Closed-Book-Prüfung und Kontrolle K0 | Angenommen; ersetzt 0001, 0025 und den Vue-Ausschnitt von 0019; macht 0020 gegenstandslos; Stichprobenplan 0039; Beurteilung festgelegt durch 0040; K0 umgesetzt durch 0041; Bereinigungsregel geändert durch 0042 |
| [0039](0039-stichprobenplan-e2e.md) | Stichprobenplan und Bereichsquoten auf e2e | Angenommen; ersetzt die Slotzahlen von 0031 und die Bereichsuntergrenzen von 0029; folgt aus 0038 |
| [0040](0040-closed-book-pruefung.md) | Closed-Book-Prüfung des Fragenkatalogs | Angenommen; legt die offene Beurteilung aus 0038 fest; ergänzt 0017, 0030, 0031; Prompt auch für K0 (0041) |
| [0041](0041-kontrolle-k0.md) | Kontrolle K0: Erzeugung und Bewertung | Angenommen; setzt K0 aus 0038 um; Prompt aus 0040; ergänzt 0033, 0035; Bewertung geändert durch 0051 |
| [0042](0042-mdx-umwandlung.md) | MDX-Umwandlung: eigene Anker, Agent-Prompts und Video-Karten bleiben | Angenommen; ersetzt die Ankerregel von 0019; ändert die Bereinigungsregel von 0038 |
| [0043](0043-praezisierung-direct-und-teilantworten.md) | Präzisierte Prüfregeln: `direct` bei falscher Kernaussage, Teilantworten | Angenommen; präzisiert 0035, 0037 |
| [0044](0044-statistische-auswertung.md) | Statistische Auswertung und Abbildungen | Angenommen; ergänzt 0008, 0012, 0013, 0015 (SciPy); ändert die Auswertungsart von 0009; Nachträge 22.10.2026 (konfirmatorische Tests, Tabellennotiz korrigiert in PR #42), 26.10.2026 (Holm-Familie), 26.10.2026 (Konfidenzintervalle der Differenzen); Instrument des Gesamtwerts geändert durch 0051; ergänzt durch 0052 (explorative Analysen); Abbildungen `recall.pdf`/`mrr.pdf` durch `retrieval.pdf` ersetzt in 0054 |
| [0045](0045-retrieval-ergebnisse-versioniert.md) | Retrieval-Ergebnisse des Hauptlaufs versioniert | Angenommen; ändert die Versionierung von 0024; Chunk-Vektoren geändert durch 0048 |
| [0046](0046-zweitbewertung.md) | Zweitbewertung der Antworten | Angenommen; konkretisiert 0007; ersetzt den Intra-Rater-Folgeschritt von 0035; umgesetzt (PR #40); Nachträge 22.10.2026 (Datenschutz, Maß, Zufallszahlen), 17.11.2026 (Ersatzverfahren ausgelöst), 01.12.2026 (Relevanz: LLM-Gegenprobe, ersetzt durch 0055); Ersatzverfahren geändert durch 0051 |
| [0047](0047-ragas-als-triangulation.md) | RAGAS als feste Triangulation | Angenommen; konkretisiert 0007 und ändert dessen Metriken; ändert 0015; umgesetzt (PR #37); Nachträge 21.10.2026 (Strictness), 26.10.2026 (fehlende Werte), 29.11.2026 (Rundung an den Grenzen); ergänzt durch 0050, 0052 |
| [0048](0048-korpus-und-chunk-vektoren-versioniert.md) | Korpus-Snapshot und Chunk-Vektoren versioniert | Angenommen; ändert die Archivierung von 0024 und die Versionierung von 0045; ergänzt durch 0053 |
| [0049](0049-schreibhilfen-im-editor.md) | Schreibhilfen im Katalog-Editor | Angenommen; ergänzt 0031; Nachtrag 09.11.2026 (Vorbereitungsblätter für jeden Block), 10.11.2026 (Typ-Eignung im Vorbereitungsblatt) |
| [0050](0050-journal-und-fortsetzen-der-api-schritte.md) | Journal und Fortsetzen der API-Schritte | Angenommen; ergänzt 0033 und 0047; ergänzt durch 0052, 0053 |
| [0051](0051-hybride-bewertung.md) | Hybride Bewertung: Jonas bewertet 24 Fragen, das Sprachmodell alle Antworten | Angenommen; ändert 0007, 0035, 0041, 0044, 0046; ergänzt durch 0052 |
| [0052](0052-explorative-auswertung-und-stresstest.md) | Explorative Auswertung und Stresstest | Angenommen; ergänzt 0033 (Fingerabdruck des schwachen Modells), 0044, 0047, 0050, 0051; Nachträge 29.11.2026 (Umsetzung des Stresstests), 30.11.2026 (H3 nach Fragetyp und Konstruktionsklasse), 30.11.2026 (Robustheit), 09.12.2026 (Ähnlichkeitskurve und feste Schwelle); ergänzt durch 0053; Abbildungen `explore_stress_effect` und Mechanismus geändert durch 0054 |
| [0053](0053-explorative-robustheitslaeufe.md) | Explorative Robustheitsläufe | Angenommen; ergänzt 0033 (zweiter Richter), 0048, 0050, 0052; Abbildungen ergänzt durch 0054 |
| [0054](0054-abbildungen-mit-unsicherheit.md) | Abbildungen zeigen Unterschiede mit Unsicherheit | Angenommen; ändert 0044 (`recall.pdf`/`mrr.pdf` ersetzt durch `retrieval.pdf`), 0052 (Stresstest-Effekt, Mechanismus); ergänzt 0053; Nachtrag 30.11.2026 (Effizienz) |
| [0055](0055-keine-zweitannotation-der-relevanz.md) | Keine Zweitannotation der Relevanz | Angenommen; ersetzt den Nachtrag 01.12.2026 von 0046 (LLM-Gegenprobe der Relevanz) |
