# Plan und offene Entscheidungen

*[Doku-Index](README.md) · Planung · Verwandt: [Experiment durchführen](how-to/run-the-experiment.md), [Fragenkatalog erstellen](how-to/build-the-question-catalogue.md), [ADRs](adr/README.md)*

## Stand

Dieser Plan schließt mit der Abgabe der Arbeit (Upload 24.12.2026) und wird danach nicht mehr fortgeschrieben.

Stand 24.12.2026. **Experiment, Auswertung und Code abgeschlossen, Release v1.0.2 für die Abgabe.** Hauptlauf mit hybrider Bewertung
([ADR 0051](adr/0051-hybride-bewertung.md)), RAGAS und vorregistrierte Auswertung (PR #74, #75); explorativ
([ADR 0052](adr/0052-explorative-auswertung-und-stresstest.md)): Neuauswertung (PR #76), Stresstest mit k = 1 und 3
und `gpt-4o-mini` (PR #77–#80), Fragegruppen (H3) und Router (PR #83), Robustheit der Auswertung mit der fairen
Budgetregel „gekürzt“ (PR #84), bezahlte Robustheitsläufe ([ADR 0053](adr/0053-explorative-robustheitslaeufe.md),
PR #85), Ergebnisdaten (PR #86), Abbildungen mit Unsicherheit ([ADR 0054](adr/0054-abbildungen-mit-unsicherheit.md),
PR #87), Effizienz (PR #88), Ähnlichkeitskurve und feste Schwelle (PR #96, #97). Danach nur noch Doku, Rundung und
Beschriftung der Ausgaben (PR #89–#95, #98) und die Entscheidung gegen eine Zweitannotation der Relevanz
([ADR 0055](adr/0055-keine-zweitannotation-der-relevanz.md)). Zahlen, Kosten und Commits:
[Experiment-Protokoll](reference/experiment-record.md).

**Ergebnis:** C1–C3 unterscheiden sich in keinem der drei konfirmatorischen Tests (R@5, MRR, Gesamtwert; alle p nach
Holm = 1). Explorativ sind sie innerhalb von ±0,2 Punkten praktisch gleichwertig (Grenze nachträglich gewählt); ihre
Unterschiede liegen im Rauschen zweier Läufe, und das Bild hält bei einem zweiten Richter, bei weniger Kontext
(k = 1 und 3) und mit einem kleineren Embedding-Modell. C3 erreicht dieselbe Qualität mit 16–17 % weniger
Kontext-Tokens ([Effizienz](reference/experiment-record.md#abbildungen-und-effizienz-30112026)). RAG liegt weit über
K0. Tabellen und Abbildungen liegen in `output/` und `output/explore/`; die Arbeit bindet sie aus dem Submodul ein.

**Letzte Schritte:** Endbereinigung des Repos vor der Veröffentlichung erledigt (21.12.2026, PR #99: Doku,
Reproduktionsskript [`scripts/reproduce.sh`](how-to/reproduce-the-results.md), Zitierangaben). Release erledigt
(22.12.2026): v1.0.1 ist bei Zenodo archiviert, DOI [10.5281/zenodo.25542720](https://doi.org/10.5281/zenodo.25542720) (Konzept-DOI über alle Versionen [10.5281/zenodo.25542719](https://doi.org/10.5281/zenodo.25542719)).
v1.0.0 hat denselben Code; Zenodo lehnte seine Zitierangaben ab (Lizenzliste in `CITATION.cff`, behoben in PR #100).
v1.0.2 (24.12.2026) ergänzt nur Dokumentation: Nachprüfung der Literatursuche, KI-Angaben, Versionsangaben.
Lauf-Tags `run-*` gesetzt ([Zitierbare Lauf-Commits](how-to/reproduce-the-results.md#zitierbare-lauf-commits)). Offen:
Upload der Arbeit 24.12.2026 (Fristende, [ADR 0004](adr/0004-zeitraum-und-abgabe.md)).

## Zeitplan

Neu geplant am 13.10.2026: Pipeline und Fragenkatalog zuerst, dann Experimente, dann Schreiben. Abgabe 24.12.2026
([ADR 0004](adr/0004-zeitraum-und-abgabe.md)). Einzelheiten zu erledigten Phasen: [Verlauf](#verlauf).

| Zeitraum | Phase | Schwerpunkte | Ergebnis | Status |
|----------|-------|--------------|----------|--------|
| 13.–19.10. | Korpus | Snapshot, `ingest.py`, `preprocess.py`, Korpusmanifest; Wechsel zu e2e ([ADR 0038](adr/0038-korpus-e2e.md)) | `documents.jsonl`, `corpus_manifest.csv`, Token-Zahl im Experiment-Protokoll | erledigt 18.10. |
| 20.10.–02.11. | Pipeline | Chunking C1–C3 und K1, Embedding, Chroma, Retrieval, Generierung, Kontrolle K0 ([ADR 0041](adr/0041-kontrolle-k0.md)); Pilot auf e2e als Vortest von Prompt und Rubrik | lauffähige Pipeline, Modellversionen dokumentiert | erledigt 20.10. |
| 23.10.–16.11. | Fragenkatalog | 48 Fragen in sechs Blöcken zu 8, ab 06.11. ein Block je Tag, nach jedem Block KI-Durchsicht ([ADR 0031](adr/0031-stichprobenplan-und-ki-durchsicht.md)) und Closed-Book-Prüfung ([ADR 0040](adr/0040-closed-book-pruefung.md)); Referenzantworten, `relevant_section_ids` (blind, [ADR 0027](adr/0027-blinde-annotation.md)); Ablauf: [Fragenkatalog erstellen](how-to/build-the-question-catalogue.md) | `questions.csv`, `ground_truth.csv`, `closed_book_screen.csv` | erledigt 16.11. (48/48) |
| 03.–09.11. | Auswertungsskripte | Statistik, Tabellen und Abbildungen ([ADR 0044](adr/0044-statistische-auswertung.md)), RAGAS-Lauf ([ADR 0047](adr/0047-ragas-als-triangulation.md)), Zweitbewertung und Übereinstimmung ([ADR 0046](adr/0046-zweitbewertung.md)) | `analyse.py`, `ragas_eval.py`, `second_rater.py` getestet | erledigt 22.10. |
| **16.11.** | **Meilenstein** | **Ground Truth eingefroren** ([ADR 0017](adr/0017-fragenkatalog.md)): am 06.11. vom 09.11. auf den 13.11., am 16.11. vom 13.11. auf den 16.11. verschoben; C4 entfällt damit ([ADR 0028](adr/0028-c4-bedingung.md#nachtrag-06112026-c4-entfällt)) | Commit-Hash im Experiment-Protokoll ([Fragenkatalog](reference/experiment-record.md#fragenkatalog-eingefroren-16112026)) | erledigt 16.11. |
| 17.–18.11. | Experimente | direkt nach dem Einfrieren und vor jeder eigenen Bewertung die Ziehung der Zweitbewertung ([ADR 0046](adr/0046-zweitbewertung.md)); volle Läufe C1–C3, Kontrolle K1 (nur Retrieval), Sensitivitätsprüfung ([ADR 0026](adr/0026-c3-vergleichbarkeit.md)), Kontrolle K0 (im selben Generierungslauf); Ergebnisse nach jedem Schritt committen ([ADR 0045](adr/0045-retrieval-ergebnisse-versioniert.md)) | `retrieved_results.csv`, `retrieved_results_control.csv` (K1), `generated_answers.csv`, `generated_answers_control.csv` (K0) | erledigt 16.11. ([Hauptlauf](reference/experiment-record.md#hauptlauf-16112026)) |
| 19.11.–Anfang 12. | Bewertung und Analyse | Kernpunkte eingefroren 26.11.; hybride Bewertung ([ADR 0051](adr/0051-hybride-bewertung.md)): Jonas 72 Antworten (24 Fragen × C1–C3), das Sprachmodell alle 144 und K0; Übereinstimmung auf 72 Antworten; RAGAS nach dem Zusammenführen; Statistik, Tabellen, Abbildungen ([Experiment durchführen](how-to/run-the-experiment.md)) | `scores.csv`, `scores_control.csv`, `ragas_scores.csv`, `output/tables/` (mit `agreement_llm.tex`), `output/figures/` | erledigt 29.11. |
| 29.–30.11. | Explorative Auswertung | Neuauswertung ohne API-Kosten (Recall über k, Budget, Äquivalenztest, Gewinne und Verluste), Stresstest mit k = 1 und 3 und schwächerem Generator ([ADR 0052](adr/0052-explorative-auswertung-und-stresstest.md)); Fragegruppen (H3), Robustheit, bezahlte Robustheitsläufe ([ADR 0053](adr/0053-explorative-robustheitslaeufe.md)), Abbildungen mit Unsicherheit und Effizienz ([ADR 0054](adr/0054-abbildungen-mit-unsicherheit.md)) | `data/explore/` (mit `robust/`), `output/explore/` | erledigt 30.11. (PR #76–#88) |
| 26.11.–13.12. | Schreibphase | Methodik, Implementierung, Ergebnisse, Diskussion, Fazit; Prüfungen 02.–04.12. | Rohfassung komplett | erledigt (Gesamtgutachten 10.12.) |
| 14.–20.12. | Überarbeitung | Sprache, Argumentation, roter Faden, `./paperlab check` | Endfassung | läuft (PaperLab) |
| 21.–23.12. | Puffer | Korrektorat, Formatierung, Zitation, `./paperlab final`; Endbereinigung des Code-Repos, Release | Abgabe-PDF, Release mit DOI | läuft (Endbereinigung 21.12. erledigt, Release v1.0.1 mit DOI 22.12. erledigt) |
| 24.12. | Abgabe | Einreichung (Upload geplant 23.12.) | | geplant 23.12. |

> **Risiko Schreibphase (erledigt):** Vom 30.11. bis zur Rohfassung am 13.12. blieben zwei Wochen, davon gingen die
> Prüfungen vom 02.–04.12. ab; die Rohfassung lag vor dem Gesamtgutachten vom 10.12. vor.

> **Risiko Fragenkatalog (erledigt 16.11.):** Am 06.11. lag eine Frage vor; das Einfrieren rutschte vom 13.11. auf
> den 16.11., weil Block 6 noch fehlte. Eingefroren mit 48 Fragen, ohne Kürzung.

> **Puffer-Regel:** Rutscht der Meilenstein, entfallen zuerst C4 (am 06.11. angewandt, [ADR 0028](adr/0028-c4-bedingung.md#nachtrag-06112026-c4-entfällt))
> und RAGAS-Feinheiten, nicht die Schreibphase; der RAGAS-Lauf selbst ist fest ([ADR 0047](adr/0047-ragas-als-triangulation.md)).

Der ursprüngliche Phasenplan (Juni 2026, Abgabe 15.12.) steht in der Git-Historie.

## Backlog

Keine offenen Punkte (Stand 21.12.2026); erledigte und entfallene Punkte stehen im [Verlauf](#verlauf).

## Offene Entscheidungen

Keine (Stand 21.12.2026).

Entschiedenes mit Begründung: [ADRs](adr/README.md).

## Verlauf

- 13.10.2026: Codex-Review-Stellvertreter, Lizenzhinweise; Snapshot bis Retrieval auf Vue.js umgesetzt und getestet
  (PR #1–#5).
- 14.10.2026: Korpus Vue.js auf Guide, API-Referenz und Style Guide erweitert
  ([ADR 0025](adr/0025-korpus-guide-api-styleguide.md), später ersetzt durch [ADR 0038](adr/0038-korpus-e2e.md));
  Kontrolle K1 ([ADR 0026](adr/0026-c3-vergleichbarkeit.md)); Katalogwerkzeuge und Einfrieren
  ([ADR 0029](adr/0029-fragetypen-und-konstruktionsklassen.md), [ADR 0030](adr/0030-einfrieren-des-fragenkatalogs.md))
  (PR #6–#8).
- 15.10.2026: Stichprobenplan (Vue.js, inzwischen archiviert), Editor und protokollierte KI-Durchsicht
  ([ADR 0031](adr/0031-stichprobenplan-und-ki-durchsicht.md)) (PR #9–#11).
- 16.10.2026: `evaluate_retrieval.py` und `evaluate_answers.py` (blinde Bewertung,
  [ADR 0032](adr/0032-blinde-rubrik-bewertung.md)); Editor auf iOS Safari (PR #12, #13).
- 17.10.2026: Antwortmodell `gpt-6-luna` ([ADR 0033](adr/0033-antwortmodell.md)), `generate.py`; Bewertung in der App,
  regelbasiert ([ADR 0034](adr/0034-bewertung-in-der-app.md)–[0036](adr/0036-regelbasierte-bewertung-verpflichtend.md))
  (PR #14–#19).
- 18.10.2026: Pilot `data/pilot/hard` (Vue.js) von einem Agenten als Entwicklungshilfe bewertet (zählt nicht); daraus
  präzisierte Prüfregeln ([ADR 0037](adr/0037-praezisierte-pruefregeln-und-vorbefuellte-kernpunkte.md)). Das
  Antwortmodell kennt Vue.js ([Korpusauswahl](reference/corpus-selection.md)): Korpuswechsel zu e2e beschlossen
  ([ADR 0038](adr/0038-korpus-e2e.md)); Snapshot, Preprocessing, Chunks und Embeddings auf e2e (PR #20–#23).
- 19.10.2026: Stichprobenplan auf e2e, Closed-Book-Prüfung, Kontrolle K0
  ([ADR 0039](adr/0039-stichprobenplan-e2e.md)–[0041](adr/0041-kontrolle-k0.md)); die Regeln der MDX-Umwandlung
  nachträglich festgehalten ([ADR 0042](adr/0042-mdx-umwandlung.md)); Doku-Audit nach dem Korpuswechsel (PR #24–#27).
- 20.10.2026: Pilot `data/pilot/e2e` (16 Fragen außerhalb des Stichprobenplans, ganze Pipeline mit K0;
  [Experiment-Protokoll](reference/experiment-record.md#pilot-e2e-1920102026)); Regel zu `direct` und Teilantworten
  präzisiert ([ADR 0043](adr/0043-praezisierung-direct-und-teilantworten.md)); Auswertungsskripte (`analyse.py`):
  Testplan, Tabellen und Abbildungen ([ADR 0044](adr/0044-statistische-auswertung.md)) (PR #28–#30).
- 21.10.2026: Backlog angelegt; Ground-Truth-Prüfung weist doppelte `relevant_doc_ids` ab
  ([Datenformate](reference/data-formats.md)); Tabellen nach IU-Regeln; Probelauf des Hauptlaufs
  ([Experiment-Protokoll](reference/experiment-record.md#probelauf-hauptlauf-21102026)); Retrieval-Ergebnisse
  versioniert ([ADR 0045](adr/0045-retrieval-ergebnisse-versioniert.md)); Zweitbewertung
  ([ADR 0046](adr/0046-zweitbewertung.md)) und RAGAS als feste Triangulation
  ([ADR 0047](adr/0047-ragas-als-triangulation.md)) entschieden; RAGAS-Lauf (`src/ragas_eval.py`) umgesetzt und auf
  dem Pilot e2e erprobt, zwei Läufe, 4,05 USD
  ([Experiment-Protokoll](reference/experiment-record.md#ragas-pilot-e2e-21102026)) (PR #31–#37).
- 22.10.2026: Kapitel 4 gestrafft, Tests und RAGAS-Effekte als Anhangstabellen (PR #38); Nachträge aus dem
  Methodik-Faktenblatt zu ADR 0009, 0013, 0035 und 0046 (PR #39); Zweitbewertung umgesetzt (Ziehung, R2-Modus der App,
  Abschluss, Übereinstimmung als Anhangstabelle; Nachtrag zum Maß der geordneten Prüffragen in ADR 0046) mit
  Nachtrag zu ADR 0033 (PR #40). Doku-Audit; Entscheidungen von Jonas: die Tests von R@5, MRR und Gesamtwert sind
  konfirmatorisch, alle übrigen p-Werte explorativ ([ADR 0044](adr/0044-statistische-auswertung.md#nachtrag-22102026-konfirmatorische-tests)); C4 nur beschreibend ([ADR 0028](adr/0028-c4-bedingung.md#nachtrag-22102026-c4-nur-deskriptiv)); Forschungslücke Säule 2 auf
  Prosa-Entwicklerdokumentation eingegrenzt, Pesl et al. (2026) als nächste verwandte Arbeit ([ADR 0011](adr/0011-forschungsluecke.md#nachtrag-22102026-zweite-säule-eingeengt)); Ziehung und Bootstrap der
  Zweitbewertung und Mischung der Bewertung mit `random`/NumPy akzeptiert, weil die gespeicherten Artefakte gelten ([ADR 0046](adr/0046-zweitbewertung.md#nachtrag-22102026-zufallszahlen)); Notebook-Gerüst und `plotly` entfallen;
  Lizenzspalte für die Korpusproben; Vue-Archiv `embedding_runs.jsonl` und die Hauptlauf-Ausgaben
  `analysis.json` und `second_rater_disagreements.csv` werden versioniert; eigene Bewertung erst nach dem
  Abschluss der Zweitbewertung pushen; Fragenkatalog mit drei Blöcken je Woche ab 23.10., Einfrieren 06.11.;
  Code-Befunde in einem eigenen PR (am 23.10.); Doku-Audit (PR #41).
- 23.10.2026: Code-Befunde des Audits (PR #42): Schlüssel von K1 und K0 nur aus `config`, Ausgabeordner der Pilot-Sets
  aus `config`, `difficulty_probe.py` verlangt das Set, RAGAS-Block als eigener Abschnitt in `config.py`, Testtabelle
  „konfirmatorisch“, Notebook-Gerüst und `plotly` entfernt, Regelversion im Einfrier-Eintrag
  ([ADR 0035](adr/0035-regelbasierte-bewertung.md)), `catalogue.py check` meldet H1-Abschnitte ohne Begründung
  ([ADR 0022](adr/0022-h1-abschnitte-in-ground-truth.md)); `jupyter` und `ipykernel` entfernt (PR #43).
- 26.10.2026: Doku-Audit; Entscheidungen von Jonas: Korpus-Snapshot und Chunk-Vektoren versioniert, damit
  Begutachtende und ein zweiter Rechner Retrieval und Auswertung ohne API nachrechnen
  ([ADR 0048](adr/0048-korpus-und-chunk-vektoren-versioniert.md), PR #45); der Hauptlauf läuft auf dem Branch
  `run/hauptlauf`; Taiwo (2026) belegt die Forschungslücke nicht mehr
  ([ADR 0011](adr/0011-forschungsluecke.md#nachtrag-26102026-taiwo-kein-beleg-der-lücke)); Pesl et al. (2026)
  vorläufig bis zur Volltextprüfung; Nachträge zur NaN-Regel von RAGAS
  ([ADR 0047](adr/0047-ragas-als-triangulation.md#nachtrag-26102026-fehlende-werte)) und zur Holm-Familie
  ([ADR 0044](adr/0044-statistische-auswertung.md#nachtrag-26102026-holm-über-die-testbaren-metriken));
  toter Code und Platzhalter-App entfernt (PR #44); Doku-Audit (PR #46).
- 06.11.2026: Zeitplan neu getaktet: Fragenkatalog mit 1 von 48 Fragen, Einfrieren auf den 13.11. verschoben,
  Experimente 14.–15.11., Bewertung ab 16.11.; die Schreibphase bleibt. C4 entfällt nach der Puffer-Regel
  ([ADR 0028](adr/0028-c4-bedingung.md#nachtrag-06112026-c4-entfällt)).
- 11.–16.11.2026: Typverteilung des Restkatalogs gesteuert. Nach 16 Fragen (8 `factual`, 4 `procedural`,
  2 `conceptual`, 1 `comparative`, 1 `limitation`) fehlten 10 `conceptual`, 5 `comparative`, 5 `limitation`,
  8 `procedural` und 4 `factual` (Quoten: [ADR 0029](adr/0029-fragetypen-und-konstruktionsklassen.md)). Die Abschnitte
  sind gezogen und nicht wählbar ([ADR 0031](adr/0031-stichprobenplan-und-ki-durchsicht.md)); gesteuert wurde über die
  Frage, die ein Abschnitt trägt, nie über einen künstlichen Typ; das Vorbereitungsblatt prüfte je Slot die
  Typ-Eignung ([ADR 0049](adr/0049-schreibhilfen-im-editor.md#nachtrag-10112026-typ-eignung-im-vorbereitungsblatt)).
  Ziel und Ergebnis je Block (conceptual/comparative/limitation/procedural/factual): Block 3 Ziel 4/1/1/2/0 (ein
  zweites `comparative` trug kein Slot), erreicht 3/1/2/2/0 (S22 als `limitation`); Block 4 Ziel 2/2/1/2/1, erreicht
  1/2/1/1/3 (S25 nach drei Durchsichtsrunden und S31 als `factual`); Block 5 Ziel 2/1/1/3/1 (das dritte `conceptual`
  trug kein Slot sauber, [Vorbereitungsblatt](../data/evaluation/catalogue_prep_block5.md)), erreicht 2/1/1/3/1 (S37
  nach dem Sprung auf D051#outbound-connections als `factual`); Block 6 Ziel und Ergebnis 4/1/1/2/0
  ([Vorbereitungsblatt](../data/evaluation/catalogue_prep_block6.md)).
- 16.11.2026: Einfrieren vom 13.11. auf den 16.11. verschoben, weil Block 6 (S41–S48) noch fehlte; Experimente
  17.–18.11., Bewertung und Analyse 19.–25.11. (drei Tage kürzer); die Schreibphase bleibt (Puffer-Regel).
- 16.11.2026: Fragenkatalog eingefroren (48 Fragen, 35 retrieval-abhängig) nach der Gesamtdurchsicht (Runde 9);
  Freeze-Datensatz und Hashes im [Experiment-Protokoll](reference/experiment-record.md#fragenkatalog-eingefroren-16112026).
- 16.11.2026: Generalprobe des Hauptlaufs mit Störungen und zwei Code-Durchsichten; Generierung und RAGAS journalisieren
  jede API-Antwort und setzen nach einem Abbruch fort, Laufeinträge nennen Commit und Umgebung
  ([ADR 0050](adr/0050-journal-und-fortsetzen-der-api-schritte.md),
  [Generalprobe](reference/experiment-record.md#generalprobe-hauptlauf-16112026)).
- 16.11.2026: Hauptlauf Schritte 0–4 (Ziehung, Retrieval, Generierung, Retrieval-Metriken, Scaffold)
  ([Hauptlauf](reference/experiment-record.md#hauptlauf-16112026)).
- 17.11.2026: keine zweite bewertende Person, Ersatzverfahren ausgelöst
  ([ADR 0046](adr/0046-zweitbewertung.md#nachtrag-17112026-ersatzverfahren-ausgelöst)).
- 26.11.2026: Kernpunkte eingefroren; hybride Bewertung beschlossen und die 12 Zusatzfragen gezogen
  ([ADR 0051](adr/0051-hybride-bewertung.md), PR #68).
- 27.11.2026: Code der hybriden Bewertung gemergt (PR #69): K0 durch das Sprachmodell, Zusammenführen mit Spalte
  `rater`, Sensitivitätsanalysen, RAGAS nach `hybrid_summarise`; Hauptlauf im
  [Experiment-Protokoll](reference/experiment-record.md#hauptlauf-16112026) dokumentiert. Gestrichen (Jonas): Übungsbewertung des Pilots und Probe-Bewertung R2, beide durch den
  Hauptlauf und die hybride Bewertung überholt.
- 29.11.2026: Jonas' 72 Antworten bewertet; Zusammenführen, K0 durch das Sprachmodell, RAGAS (Rundungsfix PR #74) und
  Auswertung; Ergebnisse gemergt (PR #75). Explorative Neuauswertung beschlossen und umgesetzt
  ([ADR 0052](adr/0052-explorative-auswertung-und-stresstest.md), PR #76).
- 30.11.2026: Stresstest gelaufen (PR #77, #78, #80; 17,28 USD,
  [Protokoll](reference/experiment-record.md#explorativer-stresstest)); Abbildungen nach `paperlab check` korrigiert
  (PR #79, #81).
- 30.11.2026: Stand nach Hauptlauf und Stresstest dokumentiert (PR #82). Fragegruppen (H3) nach Fragetyp und
  Konstruktionsklasse mit adaptiver Strategie (Router) ohne API
  ([ADR 0052, Nachtrag](adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-h3-nach-fragetyp-und-konstruktionsklasse),
  PR #83, [Protokoll](reference/experiment-record.md#fragegruppen-h3-30112026)); Robustheit der explorativen
  Auswertung mit der fairen Budgetregel „gekürzt“, die das 500-Token-Artefakt behebt
  ([Nachtrag](adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-30112026-robustheit-der-explorativen-auswertung),
  PR #84, [Protokoll](reference/experiment-record.md#robustheit-der-explorativen-auswertung-30112026)); bezahlte
  Robustheitsläufe A/B/C/E ([ADR 0053](adr/0053-explorative-robustheitslaeufe.md), PR #85,
  [Protokoll](reference/experiment-record.md#robustheitsläufe-30112026)); Ergebnisdaten aus `run/hauptlauf` gemergt
  (PR #86); Abbildungen mit Unsicherheit ([ADR 0054](adr/0054-abbildungen-mit-unsicherheit.md), PR #87) und Effizienz
  ([ADR 0054, Nachtrag](adr/0054-abbildungen-mit-unsicherheit.md#nachtrag-30112026-effizienz), PR #88;
  [Protokoll](reference/experiment-record.md#abbildungen-und-effizienz-30112026)).
- 30.11.2026: Audit der gepflegten Doku gegen den Code (PR #89); Abbildungsgrößen aus `config.py`, Ruff-Regel F401
  wieder aktiv (PR #90).
- 01.12.2026: Modellseiten der explorativen Läufe online geprüft (PR #91). Zweitannotation der Relevanz als
  LLM-Gegenprobe beschlossen ([ADR 0046, Nachtrag 01.12.2026](adr/0046-zweitbewertung.md#nachtrag-01122026-zweitannotation-der-relevanz-als-llm-gegenprobe),
  PR #92) und vor jeder Umsetzung wieder verworfen ([ADR 0055](adr/0055-keine-zweitannotation-der-relevanz.md), PR #93).
  Beschriftungen der Tabellen und Abbildungen an die Begriffe der Arbeit angeglichen (PR #94); eine Rundungsregel für
  alle Tabellen (PR #95, ändert einzelne Tabellenwerte).
- 09.12.2026: Ähnlichkeitskurve zweier per Regel gewählter Beispielfragen (PR #96) und feste Kosinus-Schwelle statt
  Top-k (PR #97), beide explorativ
  ([ADR 0052, Nachtrag 09.12.2026](adr/0052-explorative-auswertung-und-stresstest.md#nachtrag-09122026-ähnlichkeitskurve-und-feste-schwelle),
  [Protokoll](reference/experiment-record.md#ähnlichkeitskurve-und-feste-schwelle-09122026)).
- 10.12.2026: Deutsche Namen der Fragegruppen und Intervallköpfe in den Ausgaben (PR #98).
- 21.12.2026: Backlog geschlossen: Lizenzen der Korpusproben erledigt (die
  [Lizenztabelle](reference/corpus-selection.md#lizenzen) nennt für alle 24 Dokumentationen eine Lizenz, die die Weitergabe
  erlaubt; die README verweist darauf); Ergebnisse-Seite in der App entfällt (Abgabe); echte Beispielfragen je Typ im
  [Fragenkatalog](reference/question-catalogue.md). Endbereinigung vor der Veröffentlichung (Repo-Audit, Doku,
  `scripts/reproduce.sh`, Zitierangaben; PR #99).
- 22.12.2026: Release v1.0.0 (`4bde68c`); Zenodo lehnte die Zitierangaben ab (mehrere Lizenzen in `CITATION.cff`).
  v1.0.1 (`9bf7d6d`, PR #100, eine Lizenz) archiviert: DOI 10.5281/zenodo.25542720, Konzept-DOI 10.5281/zenodo.25542719;
  DOI in README und `CITATION.cff` (PR #101). Lauf-Tags `run-*` auf die Lauf-Commits gesetzt.
- 24.12.2026: Nachprüfung der Literatursuche vom 22.12.2026 dokumentiert (PR #104), KI-Angaben an Anhang F der Arbeit
  angeglichen, Release v1.0.2 vorbereitet. Code, Daten und Ergebnisse wie in v1.0.1.
