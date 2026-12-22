# 0052. Explorative Auswertung und Stresstest

## Status

Angenommen (29.11.2026; Stresstest mit k = 1 und 3 und einem schwächeren Generator, Bewertung nur durch das
Sprachmodell, RAGAS „voll, ohne Doppelungen“ und das Bedingungsraster von Jonas entschieden am 29.11.2026; Wahl des
schwachen Modells und des Ersatzmodells, k als Präfixe der vorhandenen Rangliste, K0 mit dem schwachen Modell,
TOST-Grenzen, Messinstrument je Vergleich, Regel bei Modellwechsel und die Ausnahme beim Fingerabdruck sind Vorschläge
von Claude); ergänzt [ADR 0033](0033-antwortmodell.md) (Ausnahme beim Fingerabdruck nur für das schwache Modell),
[ADR 0044](0044-statistische-auswertung.md) (explorative Analysen neben den konfirmatorischen),
[ADR 0047](0047-ragas-als-triangulation.md) (RAGAS-Umfang im Stresstest), [ADR 0050](0050-journal-und-fortsetzen-der-api-schritte.md)
und [ADR 0051](0051-hybride-bewertung.md) (Instrument der explorativen Vergleiche). Entwurf:
[Spec](../superpowers/specs/2026-11-29-explorative-stress-test-design.md). Umsetzung des Stresstests:
[Nachtrag 29.11.2026](#nachtrag-29112026-umsetzung-des-stresstests); Fragegruppen (H3):
[Nachtrag 30.11.2026](#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse); Robustheit:
[Nachtrag 30.11.2026](#nachtrag-30112026-robustheit-der-explorativen-auswertung); Ähnlichkeitskurve und feste
Schwelle: [Nachtrag 09.12.2026](#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle). Ergänzt durch [ADR 0053](0053-explorative-robustheitslaeufe.md)
(Robustheitsläufe). Abbildungen geändert durch [ADR 0054](0054-abbildungen-mit-unsicherheit.md): `explore_stress_effect` zeigt Paardifferenzen statt
Kendalls W (damit entfällt `FIGURE_STRESS_DODGE` aus dem Nachtrag 29.11.2026), der Mechanismus der Fragegruppen eine
einheitliche Kodierung.

## Kontext

- Der Hauptlauf zeigt in den drei konfirmatorischen Tests keinen Unterschied zwischen C1, C2 und C3 (Friedman über
  48 Fragen; Kendalls W 0,004 für R@5, 0,015 für MRR, 0,009 für den Gesamtwert; Holm-korrigiert p = 1,0). Die
  Antworten liegen nahe der Decke (Gesamtwert 1,73 bis 1,77 von 2). Testplan und Tests standen vor dem Lauf fest
  ([ADR 0044](0044-statistische-auswertung.md)) und bleiben unverändert.
- Ein nicht signifikanter Test belegt keine Gleichwertigkeit. Ob die Strategien gleichwertig sind oder die Stichprobe
  zu klein ist, beantwortet erst ein Äquivalenztest mit einer Sensitivitätsanalyse (Lakens et al., 2018).
- Erste Rechnungen ohne API-Kosten auf den Daten des Hauptlaufs zeigen, dass sich die Strategien bei k = 1 im
  Retrieval trennen (Recall@1 C2 0,47, C1 0,38, C3 0,31; Friedman p = 0,047, unkorrigiert und nach Sicht der Daten),
  bei k = 5 nicht mehr. Antworten gibt es nur mit k = 5 und dem starken Antwortmodell `gpt-6-luna`; ob ein
  Unterschied im Retrieval auf die Antworten durchschlägt, wenn der Kontext knapp oder das Modell schwächer ist, ist
  offen.
- Die Literatur findet keinen durchgängigen Vorteil einer Chunking-Strategie; Unterschiede hängen von Datensatz,
  Fragetyp, Chunk-Größe und Embedding-Modell ab (Qu et al., 2025; Bhat et al., 2025). Ein knapper Kontext (kleines k)
  und ein Generator, der fehlende Information weniger ausgleicht, sind deshalb naheliegende Randbedingungen, unter
  denen ein Unterschied sichtbar werden könnte.
- Analysen, die erst nach Sicht der Ergebnisse geplant werden, sind nicht konfirmatorisch; sie dürfen berichtet
  werden, wenn sie als explorativ gekennzeichnet und von den vorab festgelegten getrennt sind (Nosek et al., 2018).
- Mensch und Sprachmodell (`gpt-6-sol`) stimmen auf Jonas' 72 Antworten hoch überein (`agreement_llm.tex`: Gwets
  AC1/AC2 der acht Prüffragen 0,96–0,99, der Kernpunkte 0,91, der fünf Kriterien 0,86–0,99;
  [ADR 0051](0051-hybride-bewertung.md)).
- Erwogen wurden: die Pilot-Set-Mechanik von `generate.py`, `llm_rater.py`, `ragas_eval.py` und `analyse.py` um k und
  Modell je Set zu erweitern (greift in die Invarianten des Hauptlaufs ein, `config.TOP_K` ist dort bewusst konstant),
  ein Notebook außerhalb des Repos (ohne Tests, Journal und Nachvollziehbarkeit) und ein eigenes Modul neben dem
  Hauptlauf (gewählt).

## Entscheidung

Wir werden den Hauptlauf explorativ nachauswerten und einen explorativen Stresstest durchführen, beide getrennt von
den konfirmatorischen Tests, die unverändert bleiben. Alles läuft über `src/explore.py` mit eigenen Ordnern
(`config.EXPLORE_DIR` = `data/explore/`, `config.EXPLORE_OUTPUT_DIR` = `output/explore/`); `config.TOP_K`,
`config.LLM_MODEL`, Prompt, Fragen, Ground Truth, Kernpunkte, die Dateien des Hauptlaufs und die Ausgaben von
`analyse.py` bleiben unberührt. Jede Tabelle, Abbildung und jeder JSON-Block trägt „explorativ“; p-Werte stehen
unkorrigiert und als solche benannt.

- **Nachauswertung ohne API-Kosten** auf den Daten des Hauptlaufs: Recall, Hit, MRR und nDCG über k aus
  `config.EXPLORE_KS` (die Kurven rechnen lokal über die vorhandenen Frage- und Chunk-Vektoren, mit derselben
  Relevanzregel wie `evaluate_retrieval.py`; bei k = 5 reproduzieren sie `analysis.json`); Recall bei festem
  Kontextbudget (`config.EXPLORE_TOKEN_BUDGETS`, Tokens von `src/tokens.py`, Chunks in Rangfolge, solange die Summe
  das Budget nicht übersteigt); Gewinne, Verluste und Gleichstände je Strategiepaar; Fallbeispiele (Fragen mit der
  größten Streuung des Gesamtwerts, mit dem Rang des ersten relevanten Chunks).
- **Äquivalenztest** (TOST) über die gepaarten Differenzen des Gesamtwerts je Paar: Gleichwertigkeit gilt, wenn das
  Bootstrap-Intervall zum Niveau `config.EXPLORE_TOST_LEVEL` (90 %, entspricht zwei einseitigen Tests bei α = 0,05)
  ganz innerhalb von ±0,2 bzw. ±0,25 Punkten liegt (`config.EXPLORE_TOST_MARGINS`, Skala 0–2). Die Grenzen sind
  **nachträglich gewählt**, nach Sicht der Ergebnisse, und werden so benannt; vorab festgelegte Grenzen wären
  vorzuziehen (Lakens et al., 2018). Dazu eine **Sensitivitätsanalyse**: der kleinste mit n = 48 gepaarten Fragen,
  α = `config.ANALYSIS_ALPHA` und Teststärke `config.EXPLORE_POWER` nachweisbare mittlere Unterschied.
- **Stresstest:** fünf neue Bedingungen mit je 144 Antworten (48 Fragen × C1–C3):

  | Generator | k = 1 | k = 3 | k = 5 |
  |---|---|---|---|
  | `gpt-6-luna` (`config.LLM_MODEL`) | neu | neu | Hauptlauf, wiederverwendet |
  | `gpt-4o-mini-2024-07-18` (`config.STRESS_WEAK_MODEL`) | neu | neu | neu |

  Dazu K0 (closed-book, [ADR 0041](0041-kontrolle-k0.md)) mit dem schwachen Modell (48 Antworten), um den
  Deckeneffekt einzuordnen; K0 mit `gpt-6-luna` liegt aus dem Hauptlauf vor. Innerhalb einer Bedingung gelten für
  C1–C3 derselbe Generator, dasselbe k, derselbe Prompt und dieselben Fragen; nur das Chunking unterscheidet sich
  ([ADR 0006](0006-nur-chunking-variiert.md)). k = 1 und k = 3 (`config.STRESS_TOP_KS`) sind die ersten Treffer der
  vorhandenen Top-5-Rangliste (`retrieved_results.csv`); es gibt keinen neuen Retrieval-Lauf und keine neuen
  Embeddings.
- **Schwaches Modell:** `gpt-4o-mini-2024-07-18`, ein datierter Snapshot (reproduzierbar), kein Reasoning-Modell
  (der Client schickt ihm kein `reasoning_effort`), Temperatur 0, eigener Seed `config.STRESS_SEED`,
  `max_completion_tokens` = `config.LLM_MAX_TOKENS`, ein verbreiteter Vergleichspunkt in der RAG-Literatur; sein
  Trainingsstand liegt vor dem 2026 erschienenen e2e. **Ersatzmodell, vorab festgelegt:** Ist es nicht verfügbar, gilt
  `gpt-4.1-mini-2025-04-14` (`config.STRESS_WEAK_MODEL_FALLBACK`, ebenfalls datiert, kein Reasoning-Modell); am
  29.11.2026 listet die API beide. Preise: `config.STRESS_WEAK_PRICE_*` und `STRESS_WEAK_FALLBACK_PRICE_*`.
- **Bewertung nur durch das Sprachmodell:** `llm_rater.py` mit `config.LLM_RATER_MODEL` und denselben Einstellungen,
  Regeln und eingefrorenen Kernpunkten wie im Hauptlauf ([ADR 0046, Nachtrag 17.11.2026](0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst),
  [ADR 0051](0051-hybride-bewertung.md)); Jonas bewertet keine weitere Antwort von Hand. Begründung: die hohe
  Übereinstimmung mit Jonas auf 72 Antworten (Kontext).
- **Messinstrument je Vergleich:** Alle Vergleiche des Stresstests (Mittel je Bedingung, Kendalls W, Paardifferenzen)
  nutzen durchgehend die Werte des Sprachmodells; die Zelle `gpt-6-luna`, k = 5 liest
  `data/evaluation/llm_rater/scores.csv`, nicht den gemischten Satz, damit jede Zelle dasselbe Instrument hat. TOST
  und Sensitivitätsanalyse laufen auf dem gemischten Satz `data/evaluation/scores.csv`, der das konfirmatorische
  Ergebnis trägt, und als Gegenprobe auf den Werten des Sprachmodells.
- **RAGAS ohne Doppelungen** (Richter, Einstellungen und Rundungsregel wie in [ADR 0047](0047-ragas-als-triangulation.md)):
  Faithfulness und Response Relevancy (`config.STRESS_RAGAS_ANSWER_METRICS`) für alle fünf neuen Bedingungen;
  Context Precision und Context Recall (`config.STRESS_RAGAS_CONTEXT_METRICS`) nur einmal je neuem k (in den
  Bedingungen `gpt-6-luna`, k = 1 und k = 3), weil sie nur vom Retrieval abhängen und bei gleichem k für beide
  Generatoren dieselben Kontexte bewerten. Nicht gemessene Metriken bleiben leere Zellen mit Begründung.
- **Auswertung des Stresstests:** je Bedingung Mittel je Kriterium und Gesamtwert, Friedman-Test mit Kendalls W,
  Bootstrap-Intervalle der Paardifferenzen, RAG gegen K0 je Generator, RAGAS-Mittel und W. Kernfrage: Wächst der
  Strategieeffekt (W, Paardifferenzen), wenn k kleiner oder der Generator schwächer wird?
- **Modellwechsel:** Vor jedem API-Schritt prüft `explore.py` kostenlos die Erstellzeit von `gpt-6-luna`, `gpt-6-sol`
  und dem schwachen Modell gegen die Laufeinträge des Hauptlaufs. Weicht `gpt-6-luna` ab, wird die Zelle k = 5 neu
  erzeugt (sechste Bedingung); weicht `gpt-6-sol` ab, bewertet der aktuelle Richter auch die Zelle k = 5 neu (und
  RAGAS für sie), damit kein Vergleich über zwei Richterstände läuft. Beides wird vor dem Ausgeben gemeldet. Innerhalb
  eines Laufs gelten die bestehenden Prüfungen je Bedingung unverändert (gemeldetes Modell, Erstellzeit;
  [ADR 0033](0033-antwortmodell.md)); jeder API-Schritt läuft einmal mit Journal, setzt nach einem Abbruch dort fort
  und überschreibt nie ([ADR 0050](0050-journal-und-fortsetzen-der-api-schritte.md)).
- **Ausnahme beim Fingerabdruck:** Für das schwache Modell werden wechselnde `system_fingerprint`-Werte je Antwort
  protokolliert, statt den Lauf abzubrechen. `gpt-4o-mini` meldet erfahrungsgemäß je Anfrage wechselnde Werte
  (mehrere Backend-Konfigurationen), so dass die Regel von [ADR 0033](0033-antwortmodell.md) jeden Lauf beenden würde.
  Die Ausnahme verzerrt den Strategievergleich nicht systematisch: Die Antworten werden je Frage für C1, C2 und C3
  nacheinander erzeugt, ein Wechsel trifft also keine Strategie gezielt, und die Protokollierung macht ihn sichtbar.
  Für `gpt-6-luna` gilt die Regel von ADR 0033 unverändert.
- **Reihenfolge**, falls die Zeit knapp wird: zuerst die Nachauswertung ohne API-Kosten mit Abbildungen (eigener PR),
  danach der Stresstest (Generierung, Bewertung, RAGAS, Auswertung) als zweiter PR. Die bezahlten Schritte brauchen
  Jonas' Freigabe; das geplante Budget beträgt etwa 30 USD, die Vorabprüfung schätzt die Kosten vor dem ersten Aufruf.

## Konsequenzen

- Positiv: Die konfirmatorischen Ergebnisse bleiben bitgenau reproduzierbar, der Stresstest ist sauber als Zusatz
  abgegrenzt. Beide Ausgänge sind verwertbar: Wächst der Unterschied unter knappem Kontext oder schwachem Generator,
  ist das ein Befund über die Randbedingungen; bleibt er aus, stützt das die Robustheit des Nullergebnisses. Der
  Äquivalenztest und die Sensitivitätsanalyse machen aus „kein signifikanter Unterschied“ eine quantitative Aussage
  darüber, welche Unterschiede die Daten noch zulassen.
- Negativ: Alle Befunde sind explorativ und dürfen die konfirmatorischen Tests weder ersetzen noch umdeuten; die
  p-Werte sind nicht korrigiert, und die Wahl der Analysen erfolgte nach Sicht der Ergebnisse. Die TOST-Grenzen sind
  nachträglich gewählt; ein Leser kann andere Grenzen für relevant halten, deshalb stehen die Intervalle selbst in der
  Tabelle. Der Stresstest misst nur mit dem Sprachmodell; dessen Gültigkeit ist auf Antworten von `gpt-6-luna` mit
  k = 5 belegt, nicht auf Antworten des schwachen Modells oder mit knapperem Kontext. Wechselnde Fingerabdrücke des
  schwachen Modells schwächen die Reproduzierbarkeit seiner Antworten; die Antworten werden deshalb einmal erzeugt
  und versioniert.
- Neutral: Neuer Code in `src/explore*.py`; bestehende Schritte bekommen nur zusätzliche Schlüsselwortparameter, deren
  Standardwerte das Verhalten des Hauptlaufs unverändert lassen. Die Arbeit berichtet die Ergebnisse in eigenen,
  als explorativ gekennzeichneten Abschnitten von Kapitel 4 und 5. Formate:
  [Datenformate](../reference/data-formats.md#explorative-auswertung-outputexplore), Verfahren:
  [Evaluation](../reference/evaluation.md#explorative-auswertung), Parameter:
  [Konfiguration](../reference/configuration.md#explorative-auswertung-und-stresstest).

## Nachtrag 29.11.2026: Umsetzung des Stresstests

Beim Bau des Stresstests (PR B) festgelegt; Vorschläge von Claude, die die Entscheidung oben präzisieren, nicht ändern.
Ablauf: [Experiment durchführen](../how-to/run-the-experiment.md#explorativer-stresstest); Formate:
[Datenformate](../reference/data-formats.md#explorative-auswertung-outputexplore).

- **Vorabprüfung als Datei:** `explore.py --mode preflight` speichert ihr Ergebnis in `data/explore/preflight.json`
  (`config.STRESS_PREFLIGHT_FILE`): Zeitpunkt, Erstellzeiten je Modell im Hauptlauf und jetzt, `luna_changed`,
  `judge_changed`, `rerate_main_k5`, das gewählte schwache Modell (auch das Ersatzmodell) und die Bedingungen. Jeder
  bezahlte Schritt verweigert ohne diese Datei und nimmt das schwache Modell aus ihr; so ist die Wahl des Ersatzmodells
  festgehalten, nicht bei jedem Schritt neu getroffen. Eine neue Vorabprüfung benennt die alte Datei um, statt sie zu
  überschreiben.
- **Budget und Kostenprüfung:** Das Budget ist `config.STRESS_BUDGET_USD` = 30 USD (aufgeladene Credits). Die
  Vorabprüfung schätzt mit den Antwortlängen des Hauptlaufs; das ist für die Bewertung keine Obergrenze, weil das
  schwache Modell längere Antworten schreiben kann. Deshalb schätzt jeder Richter-Schritt (`rate`, `ragas`) vor dem
  ersten bezahlten Aufruf neu, aus den tatsächlichen Antwortlängen des Sets (`completion_tokens` in
  `generated_answers.csv`), und bricht ab, wenn die Neuschätzung × `config.STRESS_COST_MARGIN` plus das bisher
  Ausgegebene das Budget übersteigt. Vor jeder Generierung gilt dieselbe Prüfung mit der Generierungszeile der
  Schätzung für diese Bedingung (`explore_sets.generation_estimate`). Nach einem Abbruch planen Generierung und
  Bewerter nur die Antworten, die ihr Journal noch nicht hält (`generation_done`, `rater_done`; RAGAS anteilig nach den
  offenen Zeilen): die journalisierten sind schon im Ausgegebenen, nichts zählt doppelt. Ausgegeben ist die `cost_usd` aller Laufeinträge der Sets und jedes Journal ohne deckenden Eintrag
  (ein abgebrochener Lauf), nichts doppelt.
- **Grenzen der Kostenprüfung:** Die Prüfung steht vor einem Schritt, nicht in ihm. Ein einzelner Schritt kann seine
  Schätzung deshalb um bis zur Marge überschreiten, bevor die nächste Prüfung das sieht; das Budget ist eine Grenze für
  den Beginn eines Schritts, keine harte Obergrenze der Rechnung. Ausgaben zählen nur, solange ihr Set unter
  `data/explore/` liegt: direkt als Bedingungsordner oder, beiseitegelegt (z. B. ein Set mit einem älteren
  Modellstand), unter `data/explore/superseded/<name>/` (`config.STRESS_SUPERSEDED_DIR_NAME`). Ein Set, das woandershin
  verschoben wird, zählt nicht mehr zum Ausgegebenen.
- **Über dem Budget und Verzichtsreihenfolge:** Die Vorabprüfung vergleicht ihre Schätzung (mit Aufschlag) mit
  `STRESS_BUDGET_USD`, gibt eine Urteilszeile aus („Schätzung über Budget: X USD > Y USD …“ oder „Schätzung im Budget“)
  und speichert `over_budget`, `estimate_usd`, `budget_usd` und `dropped` in `preflight.json`. Solange `over_budget`
  wahr ist, verweigern `prepare` und alle bezahlten Schritte. Jonas entscheidet dann: entweder Guthaben aufladen,
  `STRESS_BUDGET_USD` erhöhen und die Vorabprüfung wiederholen, oder die Vorabprüfung mit `--drop N` wiederholen. Das
  verwirft die ersten N Bedingungen von `config.STRESS_DROP_ORDER` = (`mini-k3`, `luna-k3`, `mini-k1`), schätzt den
  Rest neu und hält die verworfenen in `preflight.json` fest; `prepare`, `generate`, `rate` und `ragas` verweigern sie,
  die Auswertung meldet sie als „nicht durchgeführt (Budget)“ (bei `luna-k3` auch die Kontextmetriken für k = 3),
  liest und prüft ihre Dateien nie (auch wenn sie aus einem früheren Lauf vorliegen) und lässt ihre Zellen leer. Die
  gespeicherte Vorabprüfung ist für die Auswertung maßgeblich: ihre Schalter wählen Bedingungen und Quellen der
  Zelle k = 5, nur ihre nicht verworfenen Bedingungen werden gelesen (übrige Sets sind keine Eingabe), jedes Set muss
  mit dem Modell erzeugt sein, das sie für die Bedingung nennt, und eine Vorabprüfung über dem Budget wird nicht
  ausgewertet.
  Begründung der Reihenfolge: Die Kernvergleiche sind der Effekt von k beim Antwortmodell (`luna-k1` gegen die Zelle
  k = 5) und der Effekt des Generators bei k = 5 (`mini-k5` mit eigenem K0 gegen die Zelle k = 5); dazu kommt jede
  wegen eines Modellwechsels neu bewertete Zelle k = 5 (`luna-k5`, `main-k5`), ohne die kein Vergleich gültig ist.
  Diese werden nie verworfen. Die Zwischenstufe k = 3 sagt am wenigsten Neues (zwischen k = 1 und k = 5), zuerst beim
  schwachen Modell (`mini-k3`), dann beim Antwortmodell (`luna-k3`, die teuerste Bedingung, mit Kontextmetriken);
  zuletzt `mini-k1`, die Kombination aus schwachem Generator und knappstem Kontext. Schätzungen am 29.11.2026 (mit
  Aufschlag) für `--drop` 0/1/2/3: nichts geändert 27,49/23,29/15,25/11,07 USD; nur `gpt-6-luna` 31,85/27,65/19,60/
  15,43; nur der Richter 36,92/32,71/24,67/20,49; beide 37,08/32,88/24,84/20,66. Bei 30 USD reicht also ohne Wechsel
  `--drop 0`, bei geändertem `gpt-6-luna` `--drop 1`, bei geändertem Richter `--drop 2`.
- **Aufschlag `config.STRESS_COST_MARGIN` = 1,25:** Die Schätzungen rechnen mit Mittelwerten je Antwort (Prompt-,
  Antwort- und Begründungslängen des Hauptlaufs, für RAGAS die Aufrufe je Antwort); die Streuung darum und, vor der
  Erzeugung, längere Antworten des schwachen Modells erfassen sie nicht. 25 % sind eine Sicherheitsmarge nach Augenmaß,
  keine gemessene Größe; mit ihr lag die Schätzung am 29.11.2026 bei 27,49 USD (roh 21,99 USD) unter dem Budget.
- **Modellwechsel, vier Fälle** (Rangfolge in `explore_sets.k5_cell_scores_file`, `k0_cell_scores_file` und
  `k5_cell_ragas_files`):

  | Vorabprüfung | Zelle `gpt-6-luna`, k = 5 (C1–C3 und K0) | RAGAS dieser Zelle |
  |---|---|---|
  | nichts geändert | Hauptlauf: `llm_rater/scores.csv`, `scores_control.csv` | `ragas_scores.csv` des Hauptlaufs |
  | nur der Richter (`rerate_main_k5`) | Set `main-k5`: bytegleiche Kopien der Antworten C1–C3 und K0 des Hauptlaufs, vom jetzigen Richter neu bewertet | alle vier Metriken in `main-k5` |
  | nur `gpt-6-luna` | Set `luna-k5`: C1–C3 und K0 neu erzeugt mit dem jetzigen Modell | Faithfulness und Response Relevancy in `luna-k5`, Kontextmetriken aus dem Hauptlauf (gleiche Kontexte, gleicher Richter) |
  | beide | Set `luna-k5` (ersetzt `main-k5`, das es dann nicht gibt) | alle vier Metriken in `luna-k5` |

  Solange der Richter geändert und `main-k5` nicht angelegt ist, verweigert jeder Richter-Schritt. Jede Bedingung mit
  demselben Modell muss mit derselben Erstellzeit laufen; sonst verweigern die Schritte, damit kein Vergleich zwei
  Modellstände mischt. Die Auswertung prüft das bei der Generierung erneut über alle Sets (und gegen die Erstellzeit
  der Vorabprüfung), weil sie die Sets so liest, wie sie jetzt liegen. Vor `rate` und `ragas` muss zudem der Eintrag,
  der die Antworten des Sets erzeugt hat (`generate`; bei `main-k5` `source_model_created` von
  `explore_main_answers`), Modell und Erstellzeit der aktuellen Vorabprüfung tragen; sonst verweigern beide und nennen
  das neu zu erzeugende Set, nichts wird bewertet. K0 wird immer mit dem Stand bewertet, der auch die RAG-Zellen bewertet.
- **Fingerabdruck:** Die Ausnahme oben gilt nur für Bedingungen des schwachen Modells (`strict_fingerprint` aus);
  ihr Laufeintrag zählt die Antworten je gemeldetem `system_fingerprint` (`system_fingerprints`). Für `gpt-6-luna`
  bricht ein Wechsel weiter ab.
- **Laufeinträge der Sets** (in `runs.jsonl` jedes Sets, im Format des Hauptlaufs): der `key_points`-Eintrag des
  Hauptlaufs, übernommen mit dem Zusatzfeld `"copied_from": "main"` (das Einfrieren geschah einmal, im Hauptlauf),
  `explore_copy` (bytegleiche
  Kopien von Fragen, Ground Truth, Kernpunkten und Einfrieren), `explore_prefix` (die ersten k Treffer der Rangliste
  des Hauptlaufs, mit dem Hash der Quelle), `explore_main_answers` (nur `main-k5`: kopierte Antworten des Hauptlaufs
  statt `generate`), `generate`, `llm_rater`, `explore_scores` (die `scores.csv` des Sets: nur Werte des
  Sprachmodells), K0-Einträge und `ragas`. Nicht gemessene RAGAS-Metriken stehen als leere Zelle mit
  `config.STRESS_RAGAS_NOT_MEASURED` als Grund.
- **Auswertung** (`--mode analyse`, ohne API): liest jede Datei nur so, wie ihr Laufeintrag sie gehasht hat, und
  verweigert ein Set eines anderen Richterstands als der Vorabprüfung. Eine fehlende Bedingung wird in `explore.json`
  vermerkt, die übrigen werden ausgewertet. Der Vergleich mit K0 ist je k über die Fragen mit Werten aller drei
  Strategien und K0 gepaart, damit ein n für C1 bis C3 gilt. In der Abbildung zu Kendalls W sind die Punkte der
  beiden Generatoren waagerecht leicht versetzt (`FIGURE_STRESS_DODGE`), damit sie sich bei gleichem k nicht
  verdecken. Die Heatmap färbt über die Spannweite der Werte, nicht über die Skala 0–2
  (sonst wären die Unterschiede nahe der Decke unsichtbar); die Farbleiste nennt die Spannweite, und jede Zelle trägt
  ihren Wert.

## Nachtrag 30.11.2026: H3 nach Fragetyp und Konstruktionsklasse

Entwurf: [Spec](../superpowers/specs/2026-11-30-h3-question-classes-design.md); Vorschläge von Claude, Umfang (C3 gegen
C1 und C2, ein globaler Test, Mechanismus als Abbildung und Tabellen, adaptive Strategie, Instrument) entschieden von
Jonas am 30.11.2026.

**Kontext.** Im Mittel unterscheiden sich die Strategien nicht, je Frage oft in beide Richtungen
(`explore_winloss`). H3 des [Forschungsdesigns](../explanation/research-design.md) sagt vorab eine Richtung voraus:
strukturbasiertes Chunking begünstige konzeptuelle, abschnittsübergreifende Fragen, größenbasierte Verfahren genügten
für eng umgrenzte faktische Fragen. Bisher gab es dazu nur die beschreibende Tabelle `breakdown.tex` des Hauptlaufs.
Rechnungen ohne API-Kosten zeigten das Muster überwiegend in der vorhergesagten Richtung (am deutlichsten bei
`conceptual`; einzelne Gruppen und Zellen weichen ab), statistisch aber nicht gesichert; der deutlichste Unterschied
einer Konstruktionsklasse liegt bei `single` (Frage aus einem Abschnitt), die H3 nicht eigens nennt. Die Länge des
relevanten Abschnitts allein erklärte nichts.

**Entscheidung.** `explore.py --mode classes` (ohne API) wertet die Differenzen C3 − C1 und C3 − C2 je Fragetyp und
Konstruktionsklasse aus:

- **Instrument:** die sechs vom Sprachmodell bewerteten Zellen des Stresstests (wie oben, „Messinstrument je
  Vergleich“); der gemischte Satz des Hauptlaufs nur als Referenzspalte.
- **Beschreibend je Gruppe** (ADR 0044: Aufteilungen ohne p-Werte): Mittel der Differenz je Zelle, Bootstrap-Intervall
  in der Hauptzelle (`gpt-6-luna`, k = 5) und im gemischten Satz, Zahl der Zellen, in denen C3 vorn oder hinten liegt.
- **Ein globaler Test je Gliederung und Vergleich** (vier Tests): Kruskal-Wallis über die Gruppen, Einheit die Frage
  (Mittel ihrer Differenz über die verfügbaren Zellen, damit die Zellen nicht als unabhängige Beobachtungen zählen),
  p aus einem Permutationstest (`config.EXPLORE_CLASS_PERMUTATIONS`, Seed `config.EXPLORE_CLASS_SEED`), Effektstärke
  ε² = H/(n − 1), unkorrigiert und Holm über die vier.
- **Mechanismus:** Recall@1/3/5 und Tokens der ersten k Chunks je Gruppe (Rangliste des Hauptlaufs) und die fünf
  Kriterien je Gruppe, gemittelt über die Zellen.
- **Adaptive Strategie:** je Zelle ein Router, der für jede Frage die Strategie wählt, die bei den anderen Fragen
  desselben Typs (bzw. derselben Klasse) am besten war (Leave-one-question-out), verglichen mit der besten
  Einzelstrategie (Bootstrap-Intervall), dazu das Orakel (beste Strategie je Frage) als Grenze.
- **Richtereffekt:** Auf den 24 von Jonas bewerteten Fragen wird die Differenz der Strategiedifferenzen (Sprachmodell
  minus Jonas) aus den Werten berechnet und in der Tabelle genannt, weil ein Teil eines C3-Vorsprungs in den Zellen
  des Sprachmodells vom Richter stammen kann. Die Gültigkeit des Richters je Strategie beziffert die
  Robustheitsauswertung ([Spec](../superpowers/specs/2026-11-30-explore-robustness-design.md)), einen zweiten Richter
  prüfen die Robustheitsläufe ([Spec](../superpowers/specs/2026-11-30-explore-robustness-runs-design.md)).
- **Literatur:** Die Richtung entspricht einem bekannten Zielkonflikt der Granularität (große Einheiten für breite,
  kleine für eng umgrenzte Fragen; Zhong et al., 2025; Sarthi et al., 2024); Glaubwürdigkeit von Analysen nach
  Gruppen: Schandelmaier et al. (2020), Brookes et al. (2004: Wechselwirkungen brauchen etwa die vierfache
  Stichprobe). Die Einträge kommen beim Schreiben in PaperLabs `main.bib`.

**Konsequenzen.** Positiv: Die Fragegruppen des Katalogs ([ADR 0029](0029-fragetypen-und-konstruktionsklassen.md))
werden für H3 genutzt; das Muster, der Mechanismus und die Unsicherheit stehen nebeneinander. Negativ: Die Auswertung
nach Gruppen wurde nach Sicht der Daten gerechnet; vorab fest stand nur die Richtung in H3. Mit 6 bis 12 Fragen je
Gruppe sind nur große Unterschiede nachweisbar, die Zellen teilen dieselben Fragen, und der Router ist optimistisch,
weil der Fragetyp aus dem Katalog bekannt ist; die beste Einzelstrategie, mit der er verglichen wird, ist
dagegen auf allen Fragen gewählt, was den Vergleich zugunsten der Einzelstrategie verschiebt. Die Arbeit berichtet H3 daher als „Muster in der vorhergesagten
Richtung, statistisch nicht belastbar“. Neutral: neue Module `src/explore_classes.py` und
`src/explore_classes_report.py`; die übrigen Ausgaben bleiben bytegleich.

## Nachtrag 30.11.2026: Robustheit der explorativen Auswertung

Entwurf: [Spec](../superpowers/specs/2026-11-30-explore-robustness-design.md); Anlass: ein simuliertes Vorab-Gutachten
zur Methodik (PaperLab, `planning/review/gutachten-methodik-2026-11-30.md`); Umfang von Jonas am 30.11.2026 gewählt.

**Kontext.** Zwei Stellen der Auswertung hätten einen Befund vorgetäuscht oder zu stark formuliert:

- Die Budget-Regel nahm nur ganze Chunks. Bei 10 von 48 Fragen ist schon der erste C3-Chunk länger als 500 Tokens
  (`config.C3_MAX_TOKENS` = 800); dort blieb der Kontext leer, Recall 0. Das ergab „C3 bei 500 Tokens am
  schlechtesten“ (Recall 0,258; Friedman W 0,101, p 0,0077), ein Artefakt der Regel.
- Die p-Werte der Kurven und Budgets waren unkorrigiert, obwohl es 32 bzw. 4 Tests je Familie sind.

Dazu kamen Aussagen, die die Daten genauer tragen: H2 innerhalb der Fragen statt nur zwischen ihnen, die Gültigkeit des
Richters je Prüffrage und je Strategie, ein feineres Antwortmaß.

**Entscheidung.**

- **Budget:** zweite Regel „gekürzt“: Passt der nächste Chunk nicht mehr ganz, wird er auf das Restbudget gekürzt, und
  seine Relevanz zählt nur über die verbleibende Spanne (gleiche Relevanzregel). Beide Regeln stehen in Tabelle und
  JSON, die Abbildung zeigt „gekürzt“ (`config.EXPLORE_BUDGET_FIGURE_RULE`); je Strategie und Budget steht die Zahl
  der Fragen, deren erster Chunk das Budget übersteigt.
- **Holm je Familie** neben den unkorrigierten p: Retrieval-Kurven (Metrik × k), Budget je Regel, Friedman des
  Stresstests über die sechs Zellen, RAGAS des Stresstests je Metrik über die Zellen, Kontextmetriken je Metrik über k.
  Die Effekt-Abbildung füllt ihre Marker weiter nach dem unkorrigierten p.
- **Äquivalenz:** Gleichwertig heißt, das 90-%-Intervall liegt *strikt* innerhalb von ±m; die Grenzen werden vor dem
  Vergleich auf `config.JSON_DECIMALS` gerundet, damit Rundungsfehler bei Werten auf dem 0,2-Raster nicht entscheiden.
  Neue Spalte „kleinste Grenze“: max(|untere|, |obere|) der gerundeten Intervallenden, auf drei Stellen abgerundet
  (`config.EXPLORE_MARGIN_DECIMALS`); das Paar ist für jede größere Grenze gleichwertig. Die Grenze
  ±0,2 entspricht einer Stufe in einem der fünf Kriterien (Gesamtwert = Mittel der fünf); ein Test hält das fest.
- **`--mode robustness`** (ohne API): H2 innerhalb der Fragen (Vorzeichentafel ΔRecall × ΔGesamtwert je Paar, Anteile
  „folgt“, „gleich“, „gegenläufig“ unter den Paaren mit unterschiedlichem Retrieval, ρ ohne p), im gemischten Satz bei
  k = 5 und in den sechs Zellen des Stresstests; die Vierfeldertafel je Prüffrage für Mensch und Sprachmodell mit
  Positivübereinstimmung (dreistufige Prüffragen auf das kritische Ereignis dichotomisiert: nicht voll belegt,
  Halluzination vorhanden); Sprachmodell minus Mensch je Strategie und je Paar; Anteil abgedeckter Kernpunkte und
  Ablehnungsquote je Strategie mit exaktem Vorzeichentest je Paar. `analysis_data` liefert dafür alle Prüfzeilen je
  Frage und Strategie (`checks`, `checks_llm`); die Ausgaben von `analyse.py` bleiben bytegleich (Test).

**Ergebnis auf den Daten des Hauptlaufs (30.11.2026).**

| Größe | vorher | jetzt |
|---|---|---|
| Recall bei 500 Tokens, C1/C2/C3 | 0,375 / 0,474 / 0,258 („ganz“) | 0,396 / 0,495 / 0,559 („gekürzt“) |
| Friedman bei 500 Tokens | „ganz“: W 0,101, p 0,0077 (Holm 0,031) | „gekürzt“: W 0,084, p 0,0175, Holm über vier Budgets 0,070 |
| Recall@1, Friedman | p 0,047 | Holm über 32 Tests 1,0 |
| Kleinste Grenze der Gleichwertigkeit (C1–C2 / C1–C3 / C2–C3) | – | gemischter Satz ±0,075 / ±0,133 / ±0,108; nur Sprachmodell ±0,091 / ±0,175 / ±0,133 |

Bei 500 Tokens gewinnt C3 mit „gekürzt“ bei 20 der 48 Fragen Recall hinzu; bei 15 davon stammt der Treffer nur aus dem
gekürzten letzten Chunk, dessen Rest dreimal kurz ist (5, 52, 98 Tokens) und sonst mindestens 133 Tokens lang. Weil
die Relevanzregel schon einen gemeinsamen Token zählt (`config.RELEVANCE_MIN_OVERLAP` = 1), zählt auch der
5-Token-Rest. Mit fairer Regel liegt C3 bei knappem Budget beschreibend vorn statt hinten (nicht signifikant nach
Holm). Nach Holm-Korrektur ist unter der fairen Regel kein Retrieval-Unterschied signifikant; nur die alte Regel
„ganz“ bleibt bei 500 Tokens signifikant (Holm 0,031), und genau dieser Unterschied ist das Artefakt der Regel.

**Konsequenzen.** Positiv: Kein explorativer Befund der Arbeit beruht mehr auf einer Regel, die eine Strategie
konstruktionsbedingt benachteiligt; jede p-Angabe der Nachauswertung und des Stresstests hat ihre korrigierte Fassung daneben (die
sechs Vorzeichentests von `explore_finer` bleiben unkorrigiert und sind so benannt); H2 und die Gültigkeit des
Richters sind so belegt, wie ein Prüfer sie fragen würde. Negativ: Die Vorab-Rechnungen, auf die sich der Anfang
dieses ADR stützt (Recall@1 p = 0,047), sind nach Korrektur nicht signifikant; der Text der Arbeit nennt beide Werte.

## Nachtrag 09.12.2026: Ähnlichkeitskurve und feste Schwelle

Von Jonas am 09.12.2026 entschieden (PR #96, #97); nachgetragen am 21.12.2026 bei der Endbereinigung, weil beide
Analysen bis dahin nur in Konfiguration, Datenformaten und Werkzeugliste standen.

**Kontext.** Für Kapitel 4 der Arbeit war offen, *warum* der Zuschnitt der Chunks das Ranking so wenig
verschiebt, und ob eine feste Ähnlichkeitsschwelle statt der festen Zahl `TOP_K` die Unterschiede zwischen den
Strategien vergrößert hätte. Beides lässt sich ohne API-Aufruf aus den vorhandenen Vektoren beantworten.

**Entscheidung.** Zwei Analysen kommen zu `--mode reanalyse` hinzu, beide explorativ und als solche benannt;
Hauptlauf, `TOP_K` und die Ausgaben von `analyse.py` bleiben unverändert. Verfahren:
[Evaluation](../reference/evaluation.md#explorative-auswertung).

- **Ähnlichkeitskurve** `explore_similarity` (PR #96, Illustration, keine Prüfung): Die Beispielfragen wählt eine
  Regel, nicht der Blick auf die Kurven: je Strategie des Paars `config.EXPLORE_SIMILARITY_PAIR` = (C1, C3) die
  Frage, bei der ihr reziproker Rang@`TOP_K` den der anderen am weitesten übertrifft, bei Gleichstand die kleinere ID.
  Gezeigt wird die Kosinus-Ähnlichkeit der ersten `config.EXPLORE_SIMILARITY_DEPTH` = 40 Ränge beider Strategien.
- **Feste Schwelle** `explore_threshold` (PR #97, Gedankenexperiment, keine Prüfung): je Strategie die AUC relevanter
  gegen irrelevante Chunks je Frage und gepoolt über alle Fragen, die Schwelle als Median der Ähnlichkeit auf Rang
  `TOP_K` und je Frage die Zahl der Chunks über ihr; gezählt werden Fragen ohne Chunk und mit mehr als
  `config.EXPLORE_THRESHOLD_MANY` = 2 · `TOP_K` Chunks.

**Ergebnis auf den Daten des Hauptlaufs (09.12.2026).** Die Regel wählt Q003 (erster relevanter Chunk unter C1 auf
Rang 1, unter C3 auf Rang 12) und Q007 (umgekehrt). Die AUC je Frage liegt bei 0,90–0,94, gepoolt nur bei 0,81–0,85;
die Ähnlichkeit auf Rang 5 reicht je nach Frage von etwa 0,34 bis 0,58. Mit der Schwelle aus dem Median (0,46–0,47)
bekämen 4–11 Fragen keinen Chunk und 11–12 Fragen mehr als 10. Eine feste Schwelle wäre also kein besseres
Abrufkriterium als `TOP_K`. Werte: [Experiment-Protokoll](../reference/experiment-record.md#ähnlichkeitskurve-und-feste-schwelle-09122026).

**Konsequenzen.** Positiv: Kapitel 4 kann den Mechanismus (dicht beieinanderliegende Ähnlichkeiten) zeigen, ohne die
Beispiele nach Sicht auszuwählen. Negativ: zwei weitere explorative Ausgaben; die Schwelle ist aus denselben Daten
abgeleitet, die sie beurteilt, und deshalb nur ein Gedankenexperiment.

## Literatur

- Bhat, S. R., Rudat, M., Spiekermann, J., & Flores-Herr, N. (2025). *Rethinking chunk size for long-document
  retrieval: A multi-dataset analysis* [Preprint]. arXiv. https://doi.org/10.48550/arXiv.2505.21700
- Lakens, D., Scheel, A. M., & Isager, P. M. (2018). Equivalence testing for psychological research: A tutorial.
  *Advances in Methods and Practices in Psychological Science, 1*(2), 259–269.
  https://doi.org/10.1177/2515245918770963
- Nosek, B. A., Ebersole, C. R., DeHaven, A. C., & Mellor, D. T. (2018). The preregistration revolution.
  *Proceedings of the National Academy of Sciences, 115*(11), 2600–2606. https://doi.org/10.1073/pnas.1708274114
- Qu, R., Tu, R., & Bao, F. S. (2025). Is semantic chunking worth the computational cost? In *Findings of the ACL:
  NAACL 2025* (S. 2155–2177). https://doi.org/10.18653/v1/2025.findings-naacl.114 (Preprint 2024:
  arXiv:2410.13070)
