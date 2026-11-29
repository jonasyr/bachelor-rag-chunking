# Entwurf: Explorative Auswertung und Stresstest (29.11.2026)

## Absicht

Der Hauptlauf (Branch `run/hauptlauf`, Ergebnis-PR #75) zeigt in den drei konfirmatorischen Tests keinen Unterschied
zwischen C1, C2 und C3 (Friedman, Kendalls W < 0,02; Antworten nahe der Decke, etwa 1,75 von 2). Jonas will aus dem
Lauf für Kapitel 4 und 5 das Bestmögliche herausholen: echte Unterschiede finden, wo sie existieren, belastbare
Schlüsse ziehen und gute Abbildungen haben, ohne die Gültigkeit der Arbeit zu gefährden. Erste Analysen ohne
API-Kosten zeigen, wo Unterschiede liegen könnten: bei k = 1 trennen sich die Strategien im Retrieval (Recall@1
C2 0,47, C1 0,38, C3 0,31; Friedman p = 0,047 unkorrigiert), bei k = 5 nicht mehr. Ob das auf die Antworten
durchschlägt, ist offen, weil Antworten nur mit k = 5 und einem starken Modell erzeugt wurden.

Der Stresstest prüft das: Er macht den Kontext knapp (k = 1, 3) und das Modell schwach (`gpt-4o-mini-2024-07-18`),
also die Bedingungen, unter denen laut Literatur Chunking-Unterschiede auftreten (Qu et al. 2024; Bhat et al. 2025).
Beide Ausgänge sind für die Arbeit verwertbar: wächst der Unterschied, ist das ein Befund über die Randbedingungen;
bleibt er aus, stützt es die Robustheit des Nullergebnisses.

## Ziele

- **Neuauswertung ohne API-Kosten** auf dem Hauptlauf: Recall, Hit, MRR, nDCG über k = 1, 2, 3, 5, 8, 10, 15, 20;
  Recall bei festem Token-Budget (500, 1000, 2000, 4000 Tokens); Äquivalenztest (TOST über die gepaarten Differenzen
  des Gesamtwerts, Bootstrap-90-%-KI, Grenzen ±0,2 und ±0,25 Punkte); Sensitivitätsanalyse (kleinster nachweisbarer
  Effekt bei n = 48 gepaart); Gewinne, Verluste, Gleichstände je Strategiepaar; Fallbeispiele (Fragen mit der
  größten Streuung, mit Rang des ersten relevanten Chunks).
- **Stresstest**, fünf neue Bedingungen × 144 Antworten (48 Fragen × C1–C3):

  | Generator | k = 1 | k = 3 | k = 5 |
  |---|---|---|---|
  | `gpt-6-luna` (Hauptmodell) | neu | neu | Hauptlauf, wiederverwendet |
  | `gpt-4o-mini-2024-07-18` | neu | neu | neu |

  dazu K0 (closed-book) mit `gpt-4o-mini-2024-07-18` (48 Antworten), um den Deckeneffekt einzuordnen.
- **Bewertung nur durch das Sprachmodell** (`gpt-6-sol`, dieselben Einstellungen und Regeln wie `llm_rater.py`,
  dieselben eingefrorenen Kernpunkte). Jonas bewertet nichts mehr von Hand. Begründung: Übereinstimmung mit Jonas
  auf 72 Antworten, AC1 > 0,95 (`output/tables/agreement_llm.tex`).
- **RAGAS** für den Stresstest ohne Doppelungen: Faithfulness und Response Relevancy für alle fünf neuen
  Bedingungen; Context Precision und Context Recall nur einmal je neuem k (k = 1, k = 3), weil sie nur vom
  Retrieval abhängen und für beide Generatoren bei gleichem k identisch sind. Derselbe Richter, dieselben
  Einstellungen und dieselbe Rundungsregel wie im Hauptlauf (ADR 0047).
- **Auswertung des Stresstests:** je Bedingung Mittel je Kriterium und Gesamtwert, Friedman mit Kendalls W,
  Bootstrap-KI der Paardifferenzen; Kernfrage: wächst der Strategieeffekt (W, Paardifferenzen), wenn k kleiner oder
  der Generator schwächer wird. RAG gegen K0 je Generator.
- **Abbildungen und Tabellen** nach dem Dataviz-Skill, in Endgröße für die Arbeit (PDF, `PAPERLAB_FONTS` wie
  `analyse.py`): Recall@k-Kurve (C1–C3, K1), Recall bei Token-Budget, Äquivalenzdiagramm (Paardifferenzen mit
  90-%-KI und Grenzen), Heatmap Gesamtwert Strategie × Bedingung (Generator × k), Gewinne/Verluste je Paar;
  LaTeX-Tabellen im Stil von `output/tables/`.
- **ADR 0052** „Explorative Auswertung und Stresstest“; Experiment-Protokoll; Doku (Konfiguration, Werkzeuge,
  Datenformate, Ablauf).

## Nicht-Ziele

- Keine Änderung an den konfirmatorischen Tests, an `config.TOP_K`, `config.LLM_MODEL`, Prompt, Fragen, Ground
  Truth, Kernpunkten oder an den Dateien des Hauptlaufs. `analyse.py` und seine Ausgaben bleiben, wie sie sind.
- Kein neuer Retrieval-Lauf, keine neuen Embeddings: k = 1 und k = 3 sind die ersten Treffer der vorhandenen
  Top-5-Liste (`retrieved_results.csv`); die Kurven über k bis 20 rechnen lokal über `query_embeddings.npz`.
- Keine manuelle Bewertung, keine Zweit- oder Wiederholungsbewertung.
- Keine weitere Variable (anderer Prompt, andere Chunk-Größen, anderes Embedding-Modell).

## Anti-Ziele (Scheitern, auch wenn es technisch läuft)

- Ein explorativer Befund, der in Tabellen, Abbildungen oder Doku als konfirmatorisch erscheint oder die
  vorregistrierten Tests ersetzt. Jede Ausgabe trägt „explorativ“ in Titel oder Beschriftung; p-Werte des
  Stresstests stehen unkorrigiert und als solche benannt.
- Bedingungen, die sich zwischen den Strategien in mehr als dem Chunking unterscheiden: innerhalb einer Bedingung
  gelten für C1–C3 derselbe Generator, dasselbe k, derselbe Prompt, dieselben Fragen.
- Nichtdeterminismus oder überschreibbare Ergebnisse: jeder API-Schritt läuft einmal mit Journal (ADR 0050),
  überschreibt nie, prüft Modell, Erstellzeit und Fingerabdruck wie die bestehenden Schritte.
- Kosten deutlich über der Schätzung (Gesamtbudget etwa 30 USD).

## Randbedingungen

- Öffentliches Repo: keine Schlüssel, keine personenbezogenen Daten (AGENTS.md).
- Alle Parameter des Stresstests in `src/config.py` (`STRESS_TOP_KS = (1, 3)`, das schwache Modell mit Preisen und
  Seed, Budgets, TOST-Grenzen, k-Liste der Kurven); kein Wert hart im Skript.
- Tests rufen nie die API (Fakes wie bei `generate`, `llm_rater`, `ragas_eval`).
- Läuft auf `run/hauptlauf` nach dem Merge von PR #75 und dem Merge von `main` (der Code entsteht auf einem
  Feature-Branch mit PR, Codex-Review, Merge nach Jonas' Freigabe).
- Zeit: Bau bis 01.12. (Klausuren 02. und 04.12.); die Läufe brauchen Jonas' Freigabe und aufgeladene Credits.
- `gpt-4o-mini-2024-07-18` ist kein Reasoning-Modell: der Client darf ihm kein `reasoning_effort` schicken;
  Temperatur 0, Seed und `max_tokens` gelten wie beim Hauptmodell.

## Ansätze

- **A. Pilot-Set-Mechanik erweitern:** `generate.py`, `llm_rater.py`, `ragas_eval.py`, `analyse.py` bekommen
  Überschreibungen für k und Modell je Set. Nutzt alle Schutzprüfungen direkt, greift aber in Code und Invarianten
  des Hauptlaufs ein (`TOP_K` ist dort bewusst konstant; eine Überschreibung wäre ein Review-Befund P1).
- **B. Eigenes Modul, Hauptlauf unberührt (gewählt):** ein Skript `src/explore.py` mit eigenem Datenordner
  `data/explore/` und eigener Ausgabe `output/explore/`, das die Bausteine der bestehenden Schritte wiederverwendet
  (Prompt- und Kontextaufbau, `llm_client`, Journal, Run-Log, Bewertungsregeln, RAGAS-Scorer, Statistik und
  Zeichenstil von `analyse.py`) statt sie zu kopieren. Kostet etwas eigene Buchführung, schützt aber die Gültigkeit
  des Hauptlaufs.
- **C. Notebook/Skript außerhalb des Repos:** schnell, aber ohne Tests, Journal und Nachvollziehbarkeit; für eine
  öffentliche, zitierte Code-Basis ungeeignet, verworfen.

Gewählt: B (Claudes Entscheidung, Jonas hat das Wie übergeben: „mach das Beste“). Grund: Die konfirmatorischen
Ergebnisse bleiben bitgenau reproduzierbar, und der Stresstest ist sauber als Zusatz abgegrenzt.

## Entscheidungen von Jonas

- Stresstest mit k = 1, 3 und einem schwächeren Generator (29.11.2026).
- Keine manuelle Bewertung mehr; alles bewertet das Sprachmodell (29.11.2026).
- RAGAS „voll, ohne Doppelungen“ (29.11.2026).
- Aufbau der Bedingungstabelle oben (Antwort „ja“, 29.11.2026).

## Entscheidungen von Claude (korrigierbar)

- Schwaches Modell `gpt-4o-mini-2024-07-18`: datierter Snapshot (reproduzierbar), Temperatur 0, verbreiteter
  Vergleichspunkt in der RAG-Literatur, kennt das 2026 erschienene e2e sicher nicht.
- k = 1 und 3 als Präfixe der vorhandenen Top-5-Rangliste.
- K0 mit dem schwachen Modell ja; K0 mit `gpt-6-luna` liegt aus dem Hauptlauf vor.
- TOST-Grenzen ±0,2 und ±0,25 Punkte (Skala 0–2), explizit als nachträglich gewählt benannt (Lakens et al. 2018).
- Ausgaben unter `output/explore/` (Tabellen, Abbildungen, `explore.json`), versioniert wie `output/`.
- **Welche Werte wo:** Alle Vergleiche des Stresstests (Heatmap, W je Bedingung, Paardifferenzen) nutzen
  durchgehend die Werte des Sprachmodells; die Zelle `gpt-6-luna`, k = 5 liest `data/evaluation/llm_rater/scores.csv`,
  nicht den gemischten Satz, damit jede Zelle dasselbe Messinstrument hat. TOST und Sensitivitätsanalyse laufen auf
  dem gemischten Satz `data/evaluation/scores.csv` (er stützt das konfirmatorische Ergebnis), dieselben Rechnungen
  auf den Werten des Sprachmodells als Gegenprobe.
- **Modellwechsel:** Vor jedem API-Schritt eine kostenlose Vorabprüfung der Erstellzeit von `gpt-6-luna`,
  `gpt-6-sol` und dem schwachen Modell gegen die Laufeinträge des Hauptlaufs. Weicht `gpt-6-luna` ab, wird die Zelle
  k = 5 neu erzeugt (sechste Bedingung); weicht `gpt-6-sol` ab, bewertet der aktuelle Richter auch die Zelle k = 5
  (und RAGAS für sie) neu, damit kein Vergleich über zwei Richterstände läuft. Beides wird vor dem Ausgeben gemeldet.
  Innerhalb eines Laufs gelten die bestehenden Prüfungen unverändert (Erstellzeit, gemeldetes Modell), je Bedingung.
  Ausnahme: Für das schwache Modell werden wechselnde `system_fingerprint` je Antwort protokolliert statt abgebrochen,
  weil `gpt-4o-mini` dafür bekannt ist; Begründung in ADR 0052.
- **Ersatzmodell, vorab festgelegt:** Ist `gpt-4o-mini-2024-07-18` nicht verfügbar, gilt `gpt-4.1-mini-2025-04-14`
  (ebenfalls datiert, kein Reasoning-Modell). Am 29.11.2026 listet die API beide.
- **Reihenfolge, falls die Zeit knapp wird:** zuerst die Neuauswertung ohne API-Kosten mit Abbildungen als eigener
  PR (für die Arbeit in jedem Fall nutzbar), danach Stresstest (Generierung, Bewertung, RAGAS, Auswertung) als
  zweiter PR.

## Dem Bauenden überlassen

- Schnitt von `src/explore.py` in Modi (z. B. `retrieval`, `generate`, `rate`, `ragas`, `analyse`) und welche
  bestehenden Funktionen dafür öffentlich werden müssen.
- Dateinamen in `data/explore/<bedingung>/` und Laufeinträge; Format so nah wie möglich an den bestehenden
  (`docs/reference/data-formats.md`).
- Gestaltung der Abbildungen im Rahmen des Dataviz-Skills und des bestehenden Stils von `analyse.py`.
