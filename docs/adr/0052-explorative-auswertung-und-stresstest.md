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
[Spec](../superpowers/specs/2026-11-29-explorative-stress-test-design.md).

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
