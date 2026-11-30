# Entwurf: Explorative Robustheitsläufe (30.11.2026)

## Absicht

Die explorative Auswertung ([ADR 0052](../../adr/0052-explorative-auswertung-und-stresstest.md)) und das Vorab-Gutachten
zur Methodik (30.11.2026, PaperLab `planning/review/gutachten-methodik-2026-11-30.md`) lassen drei Fragen offen, die
ein Prüfer stellen wird und die sich nur mit wenigen neuen API-Aufrufen beantworten lassen:

1. **Wie groß ist das Rauschen?** Es gibt je Frage und Strategie genau eine Antwort und eine Bewertung. Ob die
   beobachteten Strategie-Unterschiede (≤ 0,16 Punkte) über dem Unterschied zweier identischer Läufe liegen, ist
   unbekannt. Liegen sie darin, ist das der stärkste Beleg dafür, dass die Wahl der Strategie hier nachrangig ist; es
   zeigt auch, ob die Äquivalenzgrenze ±0,2 über dem Rauschen liegt.
2. **Hatte C3 einfach weniger Kontext?** C3 bekommt bei k = 5 rund 16 % weniger Tokens (`efficiency.tex`). Ob C3 mit
   gleich viel Kontext besser, gleich oder schlechter abschneidet, trennt Struktur von Kontextmenge; es prüft auch den
   Mechanismus der Klassenanalyse (C3 verliert bei `detail`, wo sein erster Chunk klein ist).
3. **Hängt das Ergebnis am Richter?** Das Sprachmodell `gpt-6-sol` bewertet C3 gegenüber C1 um +0,075 Punkte
   günstiger als Jonas (90-%-Intervall [+0,025; +0,133], 24 Fragen). Ein zweiter Richter zeigt, ob das Muster vom
   Richter abhängt.

Dazu ein sehr günstiger Retrieval-Lauf mit einem schwächeren Embedding (Literatur erwartet dort größere
Chunking-Effekte, Bhat et al. 2025). Jonas hat am 30.11.2026 entschieden: A (Wiederholung, Antworten **und** Richter),
B (C3 tokengleich, je Frage am nächsten an C1, mit `gpt-6-luna` und `gpt-4o-mini`), C (zweiter Richter auf Hauptlauf
und K0), E (Embedding-Prüfung). Restguthaben laut Jonas: 9,57 USD.

## Ziele

- **A1 Wiederholung der Generierung:** Die 144 Antworten C1–C3 des Hauptlaufs (k = 5, `gpt-6-luna`, Prompt, Seed und
  Einstellungen unverändert) ein zweites Mal erzeugen und vom Richter `gpt-6-sol` bewerten. Kein K0, kein RAGAS.
- **A2 Wiederholung der Bewertung:** Die Original-Antworten des Hauptlaufs C1–C3 vom selben Richter ein zweites Mal
  bewerten (Kopie wie `main-k5`, [ADR 0052](../../adr/0052-explorative-auswertung-und-stresstest.md)). Kein RAGAS.
- **Auswertung A:** Test-Retest je Antwort (Anteil gleicher Gesamtwerte, mittlere absolute Differenz, Gwets AC2 des
  Gesamtwerts), getrennt nach Quelle: nur Richter (A2 gegen Hauptlauf), Generierung und Richter (A1 gegen Hauptlauf);
  die Strategie-Differenzen in jedem Lauf; das „Rauschband“ = Bootstrap-Intervall der Differenz zweier identischer
  Läufe im Mittel, verglichen mit den Strategie-Differenzen und der Grenze ±0,2.
- **B C3 tokengleich:** Für jede Frage die kleinste Zahl k_q von C3-Chunks aus der vollständigen Rangliste, deren
  Tokensumme der Tokensumme der Top-5 von C1 derselben Frage am nächsten kommt (Gleichstand: kleineres k_q;
  höchstens `max(EXPLORE_KS)`). Nur C3 wird neu erzeugt (48 Antworten je Generator, `gpt-6-luna` und `gpt-4o-mini`),
  bewertet vom Richter `gpt-6-sol`; verglichen mit C1 und C2 bei k = 5 derselben Zelle (`luna-k5`: Werte des
  Sprachmodells des Hauptlaufs; `mini-k5`). Berichtet: Gesamtwert und Kriterien, Paardifferenzen mit Intervall,
  Tokens je Strategie (Kontrolle, dass der Abgleich hielt), dieselben Größen je Fragegruppe wie in der
  Klassenanalyse.
- **C Zweiter Richter:** `gpt-4.1-2025-04-14` (datierter Snapshot, anderer Modellstand als `gpt-6-sol`, gleicher Anbieter)
  bewertet die 144 Antworten C1–C3 und die 48 K0-Antworten des Hauptlaufs mit denselben Regeln, Prüffragen,
  Kernpunkten und Einstellungen wie `llm_rater.py`. Berichtet: Übereinstimmung Richter 2 mit Richter 1 und mit Jonas
  (72 Antworten; AC1/AC2 je Prüffrage und Kriterium wie `agreement_llm.tex`, Positivübereinstimmung), Strategie-Mittel
  und -Differenzen je Richter, Richter × Strategie gegen Jonas, das H3-Muster je Fragegruppe unter Richter 2, RAG
  gegen K0 unter Richter 2.
- **E Embedding-Prüfung:** Die Chunks C1–C3 und K1 und die 48 Fragen mit `text-embedding-3-small` einbetten
  (einmal, versioniert wie ADR 0048), Retrieval lokal mit derselben Relevanzregel; Recall/Hit/MRR über k und Budget,
  Friedman je k mit Holm (wie Paket 2), verglichen mit `text-embedding-3-large`. Keine Antworten.
- **Neue ADR 0053** „Explorative Robustheitsläufe“ vor dem ersten Aufruf; Doku, Experiment-Protokoll, Tests, PR.

## Nicht-Ziele und Grenzen

- Keine Änderung am Hauptlauf, an seinen Dateien und an den konfirmatorischen Ergebnissen; alles explorativ.
- Keine neue Bewertung durch Jonas (sein Wunsch vom 29.11.2026).
- Kein RAGAS (teuer, ADR 0047 zeigt nur mäßige Übereinstimmung mit der Rubrik).
- Ein anderer Anbieter als OpenAI ist mit dem Guthaben nicht möglich; der zweite Richter ist ein anderes Modell
  desselben Anbieters. Das bleibt eine Grenze und steht so in ADR 0053.
- **Anti-Ziel:** ein bezahlter Lauf, dessen Ergebnis man nicht auswerten kann (fehlende Laufeinträge, gemischte
  Modellstände) oder der das Budget überschreitet.

## Wege (erwogen)

- **Die Mechanik des Stresstests erweitern (gewählt):** neue Bedingungen in `explore_sets` (Ordner unter
  `data/explore/`), Vorabprüfung mit Kostenschätzung und Budget, Journal und Fortsetzen (ADR 0050), Laufeinträge, die
  vorhandenen Prüfungen von Modell und Erstellzeit. A1 entspricht der vorhandenen Bedingung „Antwortmodell bei k = 5 neu“
  (ohne K0 und RAGAS), A2 der Kopie `main-k5` (ohne RAGAS).
- Eigene Skripte je Lauf: verworfen, sie würden die Schutzmechanismen des Stresstests umgehen.

## Wie es gebaut wird (festgelegt)

- **Bedingungen** (Namen in `config`): `repeat-gen` (A1), `repeat-rate` (A2), `c3tok-luna`, `c3tok-mini` (B),
  `judge2-main` (C); E ist kein Antwort-Set, sondern ein Retrieval-Lauf mit eigenem Ordner
  `data/explore/robust/embed-small/` (Vektoren, Fragevektoren, Laufeintrag).
- **Budget:** eigener Schlüssel `ROBUST_BUDGET_USD = 9.0` (unter dem Guthaben von 9,57 USD), Aufschlag wie der
  Stresstest (`STRESS_COST_MARGIN` = 1,25); die Vorabprüfung schätzt alle fünf Läufe und E, schreibt
  `data/explore/robust/preflight.json` und verweigert jeden bezahlten Schritt über Budget (Weglass-Reihenfolge in
  `config`: C, dann B mini, dann B luna, dann A1, dann A2).
- **Preise:** `gpt-4.1-2025-04-14` 2,00 / 8,00 USD je 1 Mio. Tokens, `text-embedding-3-small` 0,02 USD (Werte am Tag
  des Laufs auf der OpenAI-Seite prüfen und mit Datum in `config` schreiben).
- **Zweiter Richter:** derselbe Aufruf wie `llm_rater.py` mit anderem Modell; der Client schickt ihm kein
  `reasoning_effort` (kein Reasoning-Modell), Temperatur 0, `LLM_RATER_SEED` wie Richter 1. Die Modellstand-Prüfung
  (Erstellzeit, gemeldetes Modell) gilt wie für `gpt-6-sol`; wechselnde Fingerabdrücke werden protokolliert wie beim
  schwachen Generator (ADR 0052).
- **B Kontext:** k_q aus der vollständigen Rangliste (`explore.rank_all`, exakte Kosinussuche über alle Chunks, bei
  k = 5 identisch mit `retrieved_results.csv`); die gewählten k_q und Tokensummen stehen in einer Datei des Sets
  (`c3tok_context.csv`), damit der Abgleich nachprüfbar ist.
- **Reihenfolge der Läufe:** E (≈ 0,03 USD), A2, A1, B luna, B mini, C. Nach jedem Lauf Commit der Daten auf
  `run/hauptlauf` (große Journale sind vom Größen-Hook ausgenommen, PR #78; Vektoren von E ebenso nach ADR 0048).
- **Freigabe:** Vor dem ersten bezahlten Aufruf zeigt Claude Jonas die Vorabprüfung (Schätzung, Modellstände) und
  wartet auf sein Ja.
- **Auswertung:** neuer Modus `--mode robust-analyse` mit Tabellen und, wo es hilft, Abbildungen nach den Regeln der
  übrigen explorativen Ausgaben; Schlüssel `robust_runs` in `explore.json`.

## Entscheidungen nach der Prüfung des Entwurfs (Claude, 30.11.2026)

- **Rauschband** auf der Skala der Schlussfolgerung: je Strategiepaar die Änderung der gepaarten Differenz zwischen
  zwei Läufen, z. B. (C3 − C1) im Wiederholungslauf minus (C3 − C1) im Hauptlauf, Bootstrap über die Fragen (90 %, wie
  die übrige explorative Auswertung). Das ist die Hauptzahl; ergänzend je Strategie die Differenz der Mittel und je
  Antwort die Test-Retest-Werte. Verglichen werden A2 gegen Hauptlauf (nur Richter), A1 gegen Hauptlauf (Generierung
  und Richter) und A1 gegen A2 (Generierung, beide vom heutigen Richter bewertet).
- **Modellwechsel:** Die Vorabprüfung vergleicht die Erstellzeit von `gpt-6-luna` und `gpt-6-sol` mit dem Hauptlauf
  (beide melden keinen Fingerabdruck, ADR 0033). Ist `gpt-6-luna` geändert, entfallen A1 und B luna; ist `gpt-6-sol`
  geändert, entfallen A1, A2, B luna und B mini (sie würden mit Werten des alten Richters verglichen). C und E laufen
  in jedem Fall. Die Vorabprüfung nennt das Ergebnis, bevor Jonas freigibt.
- **Eigene Kostenrechnung:** Die Sets liegen unter `data/explore/robust/`; das Budget zählt nur deren Laufeinträge und
  E, nicht die 17,28 USD des Stresstests.
- **Neue Codepfade statt Biegen der vorhandenen:** Generierung nur für C3 mit k je Frage, Richter mit anderem Modell,
  Preis und strikter Fingerabdruck je Richter, parametrisierte Embedding-Funktionen mit Modell und Dimension und eine
  ausdrückliche Prüfung, dass Frage- und Chunk-Vektoren vom selben Modell stammen. Die neuen Sets kommen nicht in
  `explore_sets.CONDITIONS` (sonst greifen Vorabprüfung und Tests des Stresstests).
- **Schätzung:** Die Kostenschätzung für B rechnet mit den tatsächlichen Kontextlängen je Frage (k_q), nicht mit
  k/TOP_K; die Schätzung des Richters skaliert mit der Länge der Auszüge.
- **Größen-Hook:** Das Muster in `.pre-commit-config.yaml` bekommt `data/explore/robust/embed-small/` dazu.

## Was dem Bauenden bleibt

Aufteilung der Funktionen; ob B und A1 dieselbe Generierungsfunktion mit Parametern nutzen; Form der Tabellen.

## Kosten (Schätzung aus den Läufen vom 30.11.2026)

| Lauf | Aufrufe | USD |
|---|---|---|
| E | Embedding ~1,1 Mio. Tokens | ~0,03 |
| A2 | Bewertung 144 | ~0,95 |
| A1 | Generierung 144 + Bewertung 144 | ~1,0 |
| B luna | Generierung 48 + Bewertung 48 | ~0,4 |
| B mini | Generierung 48 + Bewertung 48 | ~0,4 |
| C | Bewertung 144 + 48 K0 mit `gpt-4.1` | ~1,1 |
| zusammen | | ~3,9, mit Aufschlag ~4,9 |

## Risiken, die Tests abdecken müssen

- Budget: Schätzung über Budget verweigert jeden bezahlten Schritt; Weglassen nach Reihenfolge.
- Wiederholung: A1 nutzt exakt Prompt, Seed, Modell und Kontexte des Hauptlaufs (Hash-Vergleich der Eingaben).
- B: k_q-Wahl bei Gleichstand, bei einer Frage, deren C1-Tokensumme kleiner ist als der erste C3-Chunk (k_q = 1),
  und Obergrenze.
- C: anderes Modell ohne `reasoning_effort`; ein Richter-2-Lauf, der abbricht, setzt aus dem Journal fort.
- Kein Test ruft die API; alle bezahlten Schritte brauchen einen sauberen Arbeitsbaum.
