# Entwurf: H3 nach Fragetyp und Konstruktionsklasse (30.11.2026)

## Absicht

Im Mittel unterscheiden sich C1, C2 und C3 nicht (konfirmatorische Tests, [ADR 0044](../../adr/0044-statistische-auswertung.md);
Stresstest, [ADR 0052](../../adr/0052-explorative-auswertung-und-stresstest.md)). Je Frage unterscheiden sie sich
aber oft, in beide Richtungen (`explore_winloss`). Jonas will die aufwendig gebauten Fragetypen und
Konstruktionsklassen ([ADR 0029](../../adr/0029-fragetypen-und-konstruktionsklassen.md)) nutzen, um zu zeigen, wo
welche Strategie vorne liegt und warum. Das Forschungsdesign hat dafür schon vor dem Lauf **H3** formuliert:
„Strukturbasiertes Chunking begünstigt insbesondere konzeptuelle, abschnittsübergreifende Fragen, während
größenbasierte Verfahren für eng umgrenzte faktische Fragen ausreichen“
([Forschungsdesign](../../explanation/research-design.md)). Bisher gibt es dazu nur die beschreibende Tabelle
`breakdown.tex` des Hauptlaufs (ein Antwortsatz, ohne Grafik, ohne Mechanismus).

Erste Rechnungen ohne API-Kosten (30.11.2026, Scratch, nicht im Repo) über die sechs vom Sprachmodell bewerteten
Zellen des Stresstests:

- Die Differenz C3 − C1 zeigt genau in die Richtung von H3: `conceptual` in 7 von 7 Antwortsätzen positiv (Mittel
  +0,18), `comparative`, `single` und `multi-section` in 6 von 7; `factual` und `detail` in 5 von 7 negativ,
  `limitation` in 6 von 7. Die Effekte heben sich im Mittel auf.
- Statistisch nicht gesichert: je Gruppe 6 bis 12 Fragen; Kruskal-Wallis der Differenzen je Frage über die Typen
  p ≈ 0,2; die Antwortsätze teilen dieselben 48 Fragen und sind keine unabhängigen Belege.
- Mechanismus mit zwei Seiten: C3 verliert bei `detail`, `factual` und `limitation` schon im Retrieval (Recall@1
  `detail` 0,17 gegen 0,33/0,58, `limitation` 0,00), und der erste C3-Chunk ist dort klein (bei `detail` im Mittel
  etwa 200 Tokens gegen 500). C3 gewinnt bei `conceptual` und `comparative` ohne besseres Retrieval (R@5 0,69 gegen
  0,71) und mit weniger Kontext (etwa 2.130 gegen 2.390 Tokens bei k = 5); der Gewinn liegt in Korrektheit und
  Verständlichkeit, bei `single` in der Vollständigkeit. Die Länge des relevanten Abschnitts allein erklärt nichts
  (Spearman ρ ≈ 0).

## Ziele

- **H3-Abbildung `explore_classes`:** zwei Heatmaps nebeneinander, C3 − C1 und C3 − C2. Zeilen: die fünf Fragetypen
  und die vier Konstruktionsklassen, je mit n, in zwei Blöcken wie `breakdown.tex`; Spalten: die sechs Zellen des
  Stresstests (Generator × k), gruppiert nach Generator wie `explore_stress_heatmap`. Zellwert: mittlere Differenz des
  Gesamtwerts, als Zahl in jeder Zelle.
- **H3-Tabelle `explore_classes`:** je Gruppe und Vergleich (C3 − C1, C3 − C2) die mittlere Differenz mit
  Bootstrap-Intervall in der Hauptzelle (`gpt-6-luna`, k = 5, Sprachmodell), dieselbe Differenz im gemischten Satz
  des Hauptlaufs als Referenz (mit Intervall), und „C3 vorn in x von 6 Zellen“ (dazu „hinten in y“).
- **Ein globaler Interaktionstest, explorativ:** Erklärt die Gruppe die Differenz überhaupt? Permutationstest je
  Gliederung (Fragetyp, Konstruktionsklasse) und Vergleich (C3 − C1, C3 − C2), also vier p-Werte, unkorrigiert und
  Holm-korrigiert über die vier, mit Effektstärke. Erwartung nach den Scratch-Rechnungen: nicht signifikant; er wird
  trotzdem berichtet, damit der Leser das Muster richtig gewichten kann.
- **Mechanismus-Abbildung `explore_classes_mechanism`:** je Gruppe (Zeilen wie oben), wie sich C3 von C1 unterscheidet
  in (a) Retrieval: Recall@1 und Recall@5; (b) Kontext: Tokens der ersten k Chunks bei k = 1 und k = 5; (c) Antwort:
  die fünf Kriterien, gemittelt über die sechs Zellen. Drei Felder nebeneinander mit gemeinsamer Zeilenachse.
- **Zwei Mechanismus-Tabellen** (Niveaus je Strategie, nicht nur Differenzen, damit Kapitel 4 sie nennen kann), im
  Langformat (je Gruppe drei Zeilen C1, C2, C3), damit sie in die Textbreite passen:
  `explore_classes_retrieval.tex` (Recall@1, @3, @5; Kontext-Tokens bei k = 1 und k = 5) und
  `explore_classes_criteria.tex` (die fünf Kriterien, gemittelt über die sechs Zellen).
- **Adaptive Strategie (Router), D:** Was brächte es, je Fragetyp die passende Strategie zu wählen? Je Zelle
  (a) die **Obergrenze** (Orakel: je Frage die beste der drei Strategien; nur als Grenze, nicht erreichbar) und
  (b) ein **kreuzvalidierter Router**: für jede Frage wird die Strategie gewählt, die bei den *anderen* Fragen
  desselben Fragetyps im Mittel am besten war (Leave-one-question-out, damit keine Frage ihre eigene Wahl
  bestimmt; Gleichstand: feste Reihenfolge C1, C2, C3). Verglichen mit der besten Einzelstrategie der Zelle:
  Differenz mit Bootstrap-Intervall. Zusätzlich derselbe Router nach Konstruktionsklasse, als zweite Zeile.
  Ausgabe: Tabelle `explore_router.tex` (Zellen als Zeilen; Einzelstrategien, Router nach Typ, Router nach Klasse,
  Orakel) und Schlüssel `router` unter `classes` in `explore.json`. Grenze, im ADR und in der Quellenzeile: Ein echter
  Router müsste den Fragetyp zur Laufzeit erkennen; hier ist er aus dem Katalog bekannt, der Wert ist also eine
  optimistische Schätzung.
- **ADR-Nachtrag** zu ADR 0052 und Doku (Evaluation, Datenformate, Konfiguration, How-to, Experiment-Protokoll,
  Plan), Tests, PR mit Codex-Review.

- **Richter-Abgleich als Grenze:** Auf Jonas' 24 Fragen bewertet das Sprachmodell C3 gegenüber C1 um +0,075 Punkte
  günstiger als Jonas (90-%-Intervall [+0,025; +0,133]; Vorab-Gutachten 30.11.2026, nachgerechnet). Ein Teil eines
  C3-Vorsprungs in den Zellen des Sprachmodells kann also vom Richter kommen. Deshalb steht der gemischte Satz als
  Referenzspalte in der Tabelle, und die Quellenzeile nennt den Effekt; die Bezifferung je Strategie selbst gehört zu
  Paket 2 (Richter-Validität), ein zweiter Richter zu Paket 3.

## Nicht-Ziele und Grenzen

- Keine neuen API-Aufrufe, keine neuen Antworten, keine neue Bewertung. Grundlage sind die vorhandenen Dateien.
- Keine Änderung an `analyse.py`, `breakdown.tex` oder anderen konfirmatorischen Ausgaben; keine Änderung an den
  vorhandenen Ausgaben von `explore.py` (Nachauswertung und Stresstest bleiben byte-gleich).
- Keine p-Werte je Gruppe (ADR 0044: Aufteilungen nur beschreibend). Die Tabelle zeigt Differenzen, Intervalle und
  Vorzeichenzählungen; der einzige Test ist der globale.
- Kein Umdeuten: Die Auswertung nach Gruppen wurde nach Sicht der Daten gerechnet; nur die **Richtung** stand mit H3
  vorher fest. Das steht im ADR-Nachtrag, in jeder Quellenzeile („explorativ“) und in Kapitel 5.
- **Anti-Ziel:** ein Ergebnis, das statistische Sicherheit vortäuscht (Sterne, „signifikant“ je Gruppe, eine
  Farbskala, die kleine Differenzen dramatisch aussehen lässt).

## Entscheidungen (Jonas, 30.11.2026)

- Adaptive Strategie (D) gehört dazu (Wahl vom 30.11.2026, kostenlos).

- Vergleich: C3 − C1 **und** C3 − C2 (zwei Felder), nicht C3 gegen das Mittel der größenbasierten.
- Ein globaler Interaktionstest, explorativ, statt rein beschreibend.
- Mechanismus als zweite Abbildung **und** Tabelle (als zwei Tabellen im Langformat: Entscheidung Claude, damit sie
  in die Textbreite passen).
- Messinstrument: die sechs vom Sprachmodell bewerteten Zellen (wie im Stresstest, ADR 0052 „Messinstrument je
  Vergleich“); der gemischte Satz des Hauptlaufs nur als Referenzspalte der Tabelle.

## Wege (erwogen)

- **In `src/explore.py` als neuer Modus, Nachtrag zu ADR 0052 (gewählt):** nutzt die geprüften Lader (`load_stress`,
  `load_inputs`, `explore_retrieval.curves`), Tests, Laufprotokoll und die Abbildungsregeln, ohne die vorhandenen
  Ausgaben zu berühren.
- In `analyse.py`: verworfen, die vorregistrierten Ausgaben dürfen sich nicht ändern (ADR 0044).
- Einmal-Skript oder Notebook: verworfen, ohne Tests und Prüfung der Eingaben nicht belastbar genug für die Arbeit.

## Wie es gebaut wird (festgelegt)

- **Neuer Modus `--mode classes`** von `src/explore.py`, ohne API, liest dieselben Eingaben wie `analyse` (gespeicherte
  Vorabprüfung, Zellen des Stresstests, Rangliste und Ground Truth des Hauptlaufs, gemischter Satz) über die
  vorhandenen, prüfenden Lader. Schreibt `output/explore/tables/explore_classes.tex`,
  `output/explore/tables/explore_classes_retrieval.tex`, `output/explore/tables/explore_classes_criteria.tex`,
  `output/explore/tables/explore_router.tex`, `output/explore/figures/explore_classes.pdf`,
  `output/explore/figures/explore_classes_mechanism.pdf` und den Schlüssel `classes` in `explore.json` (die anderen
  Schlüssel bleiben). Ein eigener Modus statt einer Erweiterung von `analyse`, damit dessen Ausgaben byte-gleich
  bleiben und der Schritt einzeln nachrechenbar ist.
- **Gruppen** aus `questions.csv` (`type`, `difficulty`), Reihenfolge und Bezeichnungen wie `breakdown.tex`
  (englische IDs, Blocküberschriften „Fragetyp“ und „Konstruktionsklasse“). `paraphrase` ist eine Konstruktionsklasse
  und bleibt drin, obwohl H3 nichts über sie sagt.
- **Zellen:** die sechs Zellen `luna-k1`, `luna-k3`, `luna-k5`, `mini-k1`, `mini-k3`, `mini-k5` so, wie `load_stress`
  sie auflöst (die Zelle `luna-k5` liest die Werte des Sprachmodells des Hauptlaufs bzw. die Neubewertung nach der
  Vorabprüfung). Eine fehlende oder weggelassene Zelle bleibt eine leere, beschriftete Zelle mit Hinweis in `notes`,
  nie geschätzt; die Vorzeichenzählung nennt dann „von 5“.
- **Differenz je Frage:** Gesamtwert C3 minus C1 bzw. C2 derselben Frage in derselben Zelle. Gruppenmittel über die
  Fragen der Gruppe.
- **Intervalle:** Bootstrap über Fragen mit dem vorhandenen Verfahren und Seed der explorativen Auswertung (Niveau
  `config.EXPLORE_TOST_LEVEL`, 90 %, wie die Äquivalenzabbildung), deterministisch.
- **Globaler Test:** Einheit ist die Frage. Je Frage das Mittel ihrer Differenz über die verfügbaren Zellen (eine Zahl
  je Frage, damit die sechs Zellen nicht als unabhängige Beobachtungen zählen). Statistik: Kruskal-Wallis-H über die
  Gruppen; p aus einem Permutationstest (Gruppenetiketten über die Fragen permutiert, feste Zahl an Permutationen und
  fester Seed aus `config`), weil die Differenzen stark gebunden sind und die Gruppen klein. Effektstärke ε² von
  Kruskal-Wallis. Holm über die vier Tests (`stats`-Funktion des Hauptlaufs, falls vorhanden). Beschriftung
  „explorativ, nach Sicht der Daten“.
- **Mechanismus:**
  - Retrieval: Recall@k je Frage aus `explore_retrieval.curves` für k = 1, 3, 5 (Präfixe wie im Stresstest), gleiche
    Relevanzregel; die Abbildung zeigt R@1 und R@5, die Tabelle alle drei.
  - Kontext: Summe der Token-Längen (`end_token − start_token`, Token-Raum von `src/tokens.py`) der ersten k Chunks
    der Rangliste, k = 1 und k = 5.
  - Antwort: je Kriterium (`config.RUBRIC_CRITERIA`) die Differenz C3 − C1, gemittelt über die sechs Zellen.
  - Die Abbildung zeigt C3 − C1 (H3 spricht von strukturbasiert gegen größenbasiert; C1 ist die starke Basis aus H1);
    die Tabelle führt C1, C2 und C3 als Niveaus.
- **Farben:** Die Heatmap ist divergierend mit 0 in der Mitte und symmetrischer Skala über beide Felder. Positive
  Werte (C3 vorn) im Farbton von C3, negative im Farbton der verglichenen Strategie (C1 bzw. C2), wie in
  `explore_winloss`; Grenzen der Skala aus `config`, so gewählt, dass ±0,1 deutlich, aber nicht dramatisch aussieht.
  Zahlen in jeder Zelle, Kontrast geprüft (Dataviz-Skill: Validator für die Palette). Die Mechanismus-Abbildung ist
  ein Punktdiagramm (Differenz je Gruppe, Nulllinie), keine Balken, damit kleine Differenzen nicht übergewichtet
  werden.
- **Form:** Endgröße `config.FIGURE_WIDTH_CM`, Schrift wie `analyse.py` (`PAPERLAB_FONTS`), Marke „explorativ“ wie die
  übrigen explorativen Abbildungen, Abstände nach `paperlab check` (Beschriftung → Objekt 7,8 ± 0,6 bp, Objekt →
  Quelle 8,2 ± 0,6 bp), keine umgebrochenen Titel im Verzeichnis, Titel ohne Umlaut am Anfang (Fehlalarm von
  `gleitumfeld`, Issue im PaperLab-Fork). Alle Darstellungsparameter in `src/config.py` (AST-Prüfung der vorhandenen
  Tests).
- **Tabellen:** LaTeX im Stil von `output/explore/tables/` (deutsche Zahlen, `latex_table`), Quellenzeile nennt
  „explorativ“, das Instrument und dass die Gruppen nach Sicht der Daten ausgewertet sind.
- **Herkunft:** wie bei `reanalyse` und `analyse` kein eigener Laufeintrag (Analyse-Modi schreiben keinen); die
  Herkunft steht in `explore.json` unter `classes` (`sources` mit den gelesenen Dateien wie bei `stress`, `notes`,
  Label „explorativ“). So bleiben die vorhandenen Modi unverändert und einheitlich (Entscheidung Claude nach der
  Prüfung des Entwurfs).
- **Seite der Arbeit:** außerhalb dieses Plans. Die Abstände und Verzeichnistitel prüft `paperlab check` an einer
  Wegwerf-Prüfkopie der Arbeit mit den vier Ausgaben (wie beim Stresstest); nach dem Merge folgen wie üblich
  „chore(run): merge main“ und „chore(output)“ auf `run/hauptlauf` und der Zeiger in PaperLab. Das Einbinden in
  Kapitel 4 geschieht beim Schreiben.

## Was dem Bauenden bleibt

Funktionsaufteilung zwischen `explore.py`, `explore_stats.py` und `explore_report.py` nach dem vorhandenen Muster;
Anordnung der Felder und Beschriftungen innerhalb der Vorgaben; Zahl der Permutationen (ausreichend für eine stabile
dritte Nachkommastelle, z. B. 10.000); Namen der neuen `config`-Schlüssel.

## Risiken, die Tests abdecken müssen

- Gruppen mit n = 6 (`comparative`, `limitation`) und Gruppen, in denen alle Differenzen 0 sind (Intervall und
  Kruskal-Wallis dürfen nicht abbrechen).
- Eine fehlende Zelle (weggelassene Bedingung oder fehlende Datei): leer und beschriftet, Zählung „von 5“.
- Determinismus: zwei Läufe ergeben byte-gleiche Tabellen, Abbildungen und JSON (Seeds, Sortierung).
- Die Differenzen des Hauptlaufs reproduzieren `breakdown.tex` (gemischter Satz) und die Werte des Stresstests
  `explore.json` (`stress`), damit nichts doppelt und abweichend gerechnet ist.
- Router: keine Frage bestimmt ihre eigene Wahl (Leave-one-out), Gleichstände fest aufgelöst, ein Typ mit nur
  einer Frage oder lauter Gleichständen bricht nicht ab.
- Kein API-Aufruf, keine Netzverbindung.

## Literatur (geprüft, 30.11.2026)

Eine Recherche mit geprüften DOIs und arXiv-IDs (Scratch, für Kapitel 2 und 5) stützt H3 als bekannten Zielkonflikt
der Granularität (Zhong et al., 2025, Mix-of-Granularity; Sarthi et al., 2024, RAPTOR; Luan et al., 2021) und als
qualitative Interaktion. Die Glaubwürdigkeit einer Untergruppen-Analyse bewerten ICEMAN (Schandelmaier et al., 2020)
und Brookes et al. (2004: Interaktionen brauchen etwa die vierfache Stichprobe); Gelman und Loken (2014) zu
Auswertungen nach Sicht der Daten. Die Einträge kommen beim Schreiben in PaperLabs `main.bib`, nicht in dieses Repo.
