# Entwurf: Robustheit der explorativen Auswertung (30.11.2026)

## Absicht

Ein simuliertes Vorab-Gutachten zur Methodik (30.11.2026, PaperLab
`scientific-papers/thesis/thesis-semester-7-rag-chunking_jonas/planning/review/gutachten-methodik-2026-11-30.md`) hat in
der explorativen Auswertung ([ADR 0052](../../adr/0052-explorative-auswertung-und-stresstest.md)) Stellen gefunden, an
denen ein Prüfer einen konstruierten oder zu stark formulierten Befund finden würde, und Aussagen, die sich mit den
vorhandenen Daten genauer und ehrlicher belegen lassen. Jonas hat am 30.11.2026 alle vier vorgeschlagenen kostenlosen
Verbesserungen gewählt. Ziel ist, dass jede explorative Zahl, die in Kapitel 4 und 5 steht, einer kritischen Prüfung
standhält. Keine API-Kosten, keine neuen Daten.

Von Claude nachgerechnet und bestätigt (30.11.2026):

- **Budget-Artefakt:** `explore_retrieval.within_budget` nimmt Chunks nur ganz. Bei 10 von 48 Fragen ist schon der
  erste C3-Chunk länger als 500 Tokens (`C3_MAX_TOKENS` = 800); dort bleibt der Kontext leer und Recall zählt 0. C1 und
  C2 (500 Tokens) passen immer. Der Befund „Recall bei 500 Tokens, Friedman p = 0,008“ ist damit konstruktionsbedingt.
- **Richter × Strategie:** Auf Jonas' 24 Fragen bewertet das Sprachmodell C3 gegenüber C1 um +0,075 Punkte günstiger
  als Jonas (90-%-Bootstrap-Intervall [+0,025; +0,133]); C3 − C2 +0,050 [0,000; +0,100]; C2 − C1 +0,025 [−0,009;
  +0,067].

## Ziele

1. **Faire Budget-Regel.** Neben der bisherigen Regel „ganze Chunks“ eine Regel „gekürzt“: Passt der nächste Chunk
   nicht mehr ganz, wird er auf das Restbudget gekürzt (Token-Spanne `[start_token, start_token + Rest)` im
   Token-Raum von `src/tokens.py`), und seine Relevanz wird nur über diese Spanne geprüft (dieselbe Regel
   `RELEVANCE_MIN_OVERLAP` wie sonst). Beide Regeln stehen in Tabelle und JSON; die Abbildung `explore_budget` zeigt
   die gekürzte Regel (fair), die Quellenzeile nennt die andere. Dazu je Strategie und Budget die Zahl der Fragen, bei
   denen schon der erste Chunk das Budget übersteigt.
2. **Korrektur je Testfamilie.** Holm-korrigierte p-Werte (wie ADR 0044) neben den unkorrigierten für jede explorative
   Familie: Retrieval-Kurven (alle Metriken × alle k), Budget (je Regel), Stresstest (Friedman über die sechs Zellen).
   In `explore.json` und als Spalte in den Tabellen, die heute ein p zeigen. Text in der Quellenzeile: welche
   Familie, wie viele Tests.
3. **Kleinste tragbare Äquivalenzgrenze.** Für jedes Paar und jeden Satz (gemischt, nur Sprachmodell) die kleinste
   Grenze, bei der die Gleichwertigkeit noch gilt: max(|untere|, |obere|) des 90-%-Intervalls. Spalte in
   `explore_equivalence.tex`, Wert in JSON. Begründung der gewählten Grenze ±0,2 in ADR und Quellenzeile: eine
   Rubrikstufe in einem der fünf Kriterien (Gesamtwert = Mittel der fünf).
4. **H2 innerhalb der Fragen.** Für jede Frage und jedes Strategiepaar die Differenz im Retrieval (Recall bei dem k
   der Zelle) und im Gesamtwert. Berichtet wird eine Vorzeichentafel (Retrieval −/0/+ × Antwort −/0/+), daraus der
   Anteil „Antwort folgt dem Retrieval“ unter den Paaren mit unterschiedlichem Retrieval, und Spearmans ρ der
   Differenzen rein beschreibend (ohne p, die drei Paare einer Frage sind abhängig). Für den gemischten Satz (k = 5)
   und die sechs Zellen des Stresstests (k = 1, 3, 5; Recall der Präfixe). Tabelle `explore_h2_within.tex`.
5. **Gültigkeit des Richters genauer.** Auf den 72 von Jonas und vom Sprachmodell bewerteten Antworten:
   je Prüffrage die Vierfeldertafel (beide ja, nur Jonas, nur Sprachmodell, beide nein) und die
   Positivübereinstimmung 2·beide / (Jonas + Sprachmodell); je Strategie das Mittel Sprachmodell minus Jonas im
   Gesamtwert und je Paar die Differenz der Strategiedifferenzen (Sprachmodell minus Jonas) mit Bootstrap-Intervall.
   Tabellen `explore_judge_checks.tex` und `explore_judge_strategy.tex`. Damit steht der Richter-Effekt, auf den
   sich die Klassenanalyse (Paket 1) und der zweite Richter (Paket 3) beziehen, beziffert in der Arbeit.
6. **Feineres Antwortmaß.** Je Antwort der Anteil abgedeckter Kernpunkte (feiner als die dreistufige
   Vollständigkeit) und die Ablehnungsquote je Strategie, auf dem gemischten Satz und nur Sprachmodell; je Paar der
   exakte Vorzeichentest über die nicht gebundenen Fragen des Gesamtwerts (`explore_winloss` zählt sie schon).
   Tabelle `explore_finer.tex`.
7. ADR-Nachtrag zu ADR 0052, Doku (Evaluation, Datenformate, Konfiguration, How-to, Werkzeuge), Tests, PR mit Codex.

## Nicht-Ziele und Grenzen

- Keine Änderung an `analyse.py` und seinen Ausgaben (konfirmatorisch, ADR 0044). Die Richter-Tabellen gehören zur
  explorativen Auswertung, nicht zu `agreement_llm.tex`.
- Keine API-Aufrufe, keine neuen Daten; Fragen, Ground Truth, Kernpunkte bleiben eingefroren.
- Die vorhandenen explorativen Ausgaben dürfen sich ändern, wo dieses Paket es verlangt (Budget, Holm-Spalten,
  Grenze); alles andere bleibt byte-gleich.
- **Anti-Ziel:** Korrekturen, die Befunde verschwinden lassen, ohne es zu sagen. Jede geänderte Zahl steht mit ihrer
  alten Fassung im ADR-Nachtrag (Budget-500: alt und neu), damit der Text sie richtig übernimmt.

## Wege (erwogen)

- **In den vorhandenen Modulen und ein neuer Modus `--mode robustness` (gewählt):** Budget, Holm und Grenze sind
  Korrekturen der vorhandenen Rechnungen und gehören dorthin (`explore_retrieval`, `explore_report`, `explore_stats`);
  H2 innerhalb, Richter und feineres Maß sind neue Auswertungen über Hauptlauf und Zellen des Stresstests und bekommen
  einen eigenen Modus wie `classes`, damit `reanalyse` und `analyse` überschaubar bleiben.
- Alles in `reanalyse`: verworfen, weil H2 innerhalb die Zellen des Stresstests braucht und `reanalyse` sie nicht lädt.
- In `analyse.py`: verworfen (konfirmatorisch).

## Wie es gebaut wird (festgelegt)

- **Budget:** `within_budget` bekommt eine Regel (`"whole"` wie bisher, `"truncate"`); `budget_recall` rechnet beide;
  der gekürzte Chunk ist eine Kopie mit verkürztem `end_token` (das Original bleibt unverändert). Konfig:
  `EXPLORE_BUDGET_RULES = ("whole", "truncate")`, `EXPLORE_BUDGET_FIGURE_RULE = "truncate"`.
- **Holm:** `stats.holm` je Familie; Familien und Schlüssel in `explore.json` unter `p_holm` neben `p`.
- **Grenze:** in `explore_stats` als `smallest_margin(ci: dict) -> float`.
- **Modus `--mode robustness`** in `src/explore.py`: lädt mit den vorhandenen, prüfenden Ladern (`load_inputs`,
  `load_stress`, `analysis_data.load` für die Prüffragen beider Bewerter); neues Modul `src/explore_robust.py`
  (Rechnung) und `src/explore_robust_report.py` (Tabellen); Schlüssel `robustness` in `explore.json`.
- **Prüffragen:** aus den geprüften Rahmen von `analysis_data` (Jonas' `scoring_checks.csv` und
  `llm_rater/scoring_checks.csv`), zugeordnet über die Codes so, wie `agreement.pair` es tut; der Code liest die
  Zuordnung zur Strategie nur über die geprüften Lader, nie über einen eigenen Weg zu `scoring_key.csv`.
- **Vorzeichentest:** exakter zweiseitiger Binomialtest (`scipy.stats.binomtest`) über die nicht gebundenen Fragen.
- **Bootstrap:** `stats.mean_diff_ci` mit den Parametern der explorativen Auswertung (90 %, `ANALYSIS_BOOTSTRAP_REPS`,
  `ANALYSIS_SEED`).
- Form und Regeln der Tabellen wie in Paket 1 (Titel ≤ `MAX_TITLE`, Ende „(explorativ)“, kein Umlaut am Anfang),
  Abbildung `explore_budget` nach `paperlab check` geprüft.

## Entscheidungen nach der Prüfung des Entwurfs (Claude, 30.11.2026)

- **Prüffragen je Antwort und Strategie:** Die vorhandenen Lader liefern sie nicht (nur `answers_question` wird über
  den Schlüssel zugeordnet, in `analysis_data._load_answers_question`). `analysis_data` bekommt deshalb einen
  allgemeinen Lader für alle Prüfzeilen (Kernpunkte, `declines`) je (Frage, Strategie), für den gemischten Satz und für
  das Sprachmodell über alle 144 Antworten, als neue Felder von `AnalysisData`; `_load_answers_question` nutzt ihn.
  Ein Test sichert, dass `analyse.py` dabei byte-gleiche Ausgaben behält. Der Schlüssel wird nur dort gelesen, wo es
  heute schon geschieht.
- **Dreistufige Prüffragen** in der Vierfeldertafel: dichotomisiert auf das kritische Ereignis, `grounded` ≠ „all“
  (nicht voll belegt) und `hallucination` ≠ „none“ (Halluzination vorhanden); die Quellenzeile nennt die Regel.
- **Reihenfolge:** Paket 1 wird zuerst gemergt; dieser Branch wird danach auf `main` neu aufgesetzt (rebase vor dem
  Bau). Die Konsistenztests von Paket 1 vergleichen Mittel und Differenzen, nicht das Label `p_values`.
- **Holm-Familien:** Retrieval-Kurven `reanalysis.retrieval.tests[metric][k]` (der Eintrag `friedman[k]` übernimmt
  denselben Wert für Recall), Budget je Regel, Stresstest `stress.conditions[cell].friedman` (sechs Tests) und
  RAGAS im Stresstest je Metrik über die Zellen. Das Label `p_values` wird zu „unkorrigiert; Holm je Familie in
  `p_holm`“; die Tests, die das alte Label prüfen, werden angepasst. Die Effekt-Abbildung füllt ihre Marker weiter nach
  dem unkorrigierten p; ihre Quellenzeile sagt das.
- **H2 innerhalb, Gleichstände:** Unter den Paaren mit unterschiedlichem Retrieval werden drei Anteile berichtet:
  Antwort folgt (gleiche Richtung), Antwort gleich, Antwort gegenläufig; der Nenner sind alle Paare mit
  unterschiedlichem Retrieval. Die volle Vorzeichentafel steht in JSON und Tabelle.
- **Budget-Tests:** `"whole"` bleibt Standard von `within_budget`; die beiden vorhandenen Tests bleiben gültig, neue
  Tests decken `"truncate"` ab. Alte Werte für den Nachtrag: Budget 500, W 0,101449, p 0,007677.

## Was dem Bauenden bleibt

Aufteilung der Funktionen, Namen der Konfig-Schlüssel außer den oben festgelegten, Anordnung der Tabellenspalten.

## Risiken, die Tests abdecken müssen

- Budget: ein Chunk länger als das Budget an Rang 1 (gekürzt statt leer), ein gekürzter Chunk, dessen Rest die
  relevante Spanne nicht mehr trifft (nicht relevant), ein Budget genau auf einer Chunkgrenze (nichts gekürzt).
- Holm: monoton, ≤ 1, Reihenfolge der Eingabe bleibt; untestbare Tests (p = None) bleiben draußen.
- H2 innerhalb: Paare ohne Retrieval-Unterschied, eine Zelle fehlt.
- Richter: eine Prüffrage, die nie „ja“ ist (Positivübereinstimmung nicht definiert → None, nicht 0).
- Byte-gleich bei zwei Läufen; alle übrigen explorativen Ausgaben unverändert.
