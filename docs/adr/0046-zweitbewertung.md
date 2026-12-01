# 0046. Zweitbewertung der Antworten

## Status

Angenommen (21.10.2026; konkretisiert die Empfehlung aus [ADR 0007](0007-triangulation.md) und
[Evaluation](../reference/evaluation.md#zweitbewertung); ersetzt den Intra-Rater-Folgeschritt von
[ADR 0035](0035-regelbasierte-bewertung.md), die Intra-Rater-Wiederholung bleibt nur Ersatzverfahren); Person,
Stichprobe und Relevanz von Jonas entschieden, das Übereinstimmungsmaß ist ein Vorschlag von Claude. Ergänzt am
22.10.2026 um den [Datenschutz der zweiten Person](#nachtrag-22102026-datenschutz-der-zweiten-person) (Jonas).
Präzisiert am 22.10.2026: [Maß für die geordneten Prüffragen](#nachtrag-22102026-maß-für-die-geordneten-prüffragen)
(Jonas) und [Zufallszahlen](#nachtrag-22102026-zufallszahlen) (Jonas). Ziehung, Export, Abschluss und
Übereinstimmungsrechnung umgesetzt am 22.10.2026 (PR #40, `src/second_rater.py`, `src/agreement.py`); die Konsequenz
„noch umzusetzen“ ist erledigt. Am 17.11.2026 [Ersatzverfahren ausgelöst](#nachtrag-17112026-ersatzverfahren-ausgelöst)
(Jonas). Ersatzverfahren geändert durch [ADR 0051](0051-hybride-bewertung.md) (keine Wiederholung; die Werte der Arbeit sind hybrid). Am 01.12.2026
[Zweitannotation der Relevanz entschieden](#nachtrag-01122026-zweitannotation-der-relevanz-als-llm-gegenprobe) (Jonas),
am selben Tag [gestrichen](#nachtrag-01122026-relevanz-gegenprobe-gestrichen) (Jonas).

## Kontext

- Jonas bewertet alle 144 Antworten C1–C3 allein, blind ([ADR 0032](0032-blinde-rubrik-bewertung.md)) und regelbasiert
  ([ADR 0035](0035-regelbasierte-bewertung.md), [ADR 0036](0036-regelbasierte-bewertung-verpflichtend.md)), dazu die
  48 K0-Antworten regelbasiert, aber nicht blind ([ADR 0041](0041-kontrolle-k0.md)). Ohne
  zweite Bewertung bleibt offen, wie stark die Werte von der bewertenden Person abhängen.
- Die Werte sind stark ungleich verteilt: im Pilot e2e (48 Antworten) erhält je Kriterium 71–94 % die 2. Bei so hoher
  Prävalenz fällt Cohens Kappa auch bei fast vollständiger Übereinstimmung niedrig aus (Feinstein & Cicchetti, 1990);
  Gwets AC1 und seine gewichtete Form AC2 bleiben dagegen stabil (Gwet, 2008, 2014).
- Die App kann eine Zweitbewertung schon aufnehmen: eine Kopie des Sets ohne Schlüssel und ohne Prüfantworten
  ([Evaluation](../reference/evaluation.md#zweitbewertung)).

## Entscheidung

Wir werden eine zweite Person (Kommilitonin, Kollege) 12 Fragen × C1–C3 (36 der 144 Antworten, 25 %) blind und
unabhängig mit denselben Prüffragen und den eingefrorenen Kernpunkten in der App bewerten lassen. Die 12 Fragen werden
nach dem Einfrieren des Katalogs und vor der eigenen Bewertung mit festem Seed gezogen, geschichtet nach Fragetyp und
Konstruktionsklasse; die Ziehung kennt keine Ergebnisse.
Wir werden die Übereinstimmung je Prüffrage und je Kriterium berichten: einfache Übereinstimmung, Gwets AC1
(Prüffragen) bzw. AC2 mit ordinalen Gewichten (Kriterien 0–2) und zum Vergleich Krippendorffs α (ordinal; Hayes &
Krippendorff, 2007), jeweils mit Bootstrap-Konfidenzintervall über Fragen. Die Werte der Arbeit bleiben Jonas'
Bewertung; Abweichungen werden besprochen und berichtet, aber nicht nachträglich in `scores.csv` übernommen.
Wir werden, falls bis Mitte November keine Person gefunden ist, ersatzweise dieselbe Stichprobe frühestens zwei
Wochen nach der eigenen Bewertung erneut blind bewerten (Intra-Rater) und zusätzlich ein Sprachmodell, das nicht das
Antwortmodell ist, die Prüffragen beantworten lassen; beides wird als Konsistenz- bzw. Triangulationsprüfung
berichtet, nicht als Inter-Rater-Reliabilität (Zheng et al., 2023).
Die Zweitannotation der Relevanz (`relevant_section_ids`) bleibt vorgemerkt und wird nach dem Einfrieren entschieden.

## Konsequenzen

- Positiv: Die Arbeit kann die Abhängigkeit der Werte von der bewertenden Person beziffern, mit einem Maß, das bei
  fast nur 2en nicht irreführt; die Ziehung vor der Bewertung schließt eine Auswahl nach Ergebnissen aus.
- Negativ: Etwa 1,5–2 Stunden Arbeit für die zweite Person; bei 12 Fragen bleiben die Konfidenzintervalle breit.
  Ziehung und Übereinstimmungsrechnung sind noch umzusetzen (Parameter in `src/config.py`).
- Neutral: K0 bekommt keine Zweitbewertung; seine Werte sind ohne Auszüge nicht blind ([ADR 0041](0041-kontrolle-k0.md)).

## Nachtrag 22.10.2026: Datenschutz der zweiten Person

Von Jonas entschieden; ändert die Entscheidung oben nicht.

- Das Repo ist öffentlich. Die zweite Person erscheint darin nur über ihre Rolle („zweite bewertende Person“), in
  Dateien unter einem Pseudonym (z. B. `R2`); ihr Name und ihre Kontaktdaten stehen in keiner Datei, keinem Commit,
  keinem Log und keiner Ausgabe.
- Vor der Bewertung stimmt sie mündlich zu, dass ihre pseudonymen Werte in der Arbeit und im Repo ausgewertet werden;
  Jonas vermerkt die Zustimmung außerhalb des Repos.
- Ihre Werte liegen nur unter `data/evaluation/` (Dateien und Format legt die Umsetzung fest). Auf ihren Wunsch
  werden sie aus dem aktuellen Stand entfernt (die Git-Historie bleibt); die Arbeit berichtet dann das
  Ersatzverfahren.
- In der Danksagung erscheint sie nur mit ihrem Einverständnis.

## Nachtrag 22.10.2026: Maß für die geordneten Prüffragen

Von Jonas entschieden; präzisiert das Maß, ändert Umfang und Verfahren nicht. Die beiden dreistufigen, geordneten
Prüffragen `grounded` (none < some < all) und `hallucination` (substantive < minor < none) bekommen wie die Kriterien
Gwets AC2 mit ordinalen Gewichten statt AC1, so dass ein knappes Verfehlen als knapp zählt und AC2 und α derselben
Zeile dieselbe Ordnung nutzen. Die Ja/Nein-Prüffragen und die Kernpunkte behalten AC1 (AC2 ohne Gewichte ist AC1).
Umsetzung: [Design](../superpowers/specs/2026-10-22-second-rater-design.md).

## Nachtrag 22.10.2026: Zufallszahlen

Von Jonas entschieden; ändert die Entscheidung oben nicht. Die Ziehung der 12 Fragen nutzt `random.Random`
(`config.SECOND_RATER_SEED`), das Bootstrap-Intervall NumPys `default_rng` (`config.AGREEMENT_SEED`); die Reihenfolge
der blinden Bewertung ([ADR 0032](0032-blinde-rubrik-bewertung.md)) mischt ebenfalls mit `random.Random`
(`config.SCORING_SEED`). Diese Ströme sind nicht über Python- und NumPy-Versionen garantiert; deshalb wählte
[ADR 0031](0031-stichprobenplan-und-ki-durchsicht.md) für den Stichprobenplan SHA-256. Hier genügt der Seed trotzdem:
Stichprobe (`second_rater_sample.csv`), Schlüssel (`scoring_key.csv`) und Laufeinträge werden gespeichert, nie neu
gezogen und nie überschrieben; maßgeblich sind diese Dateien, nicht eine Wiederholung der Ziehung.

## Nachtrag 17.11.2026: Ersatzverfahren ausgelöst

Von Jonas entschieden; löst das Ersatzverfahren der Entscheidung oben aus und legt seine offenen Einzelheiten fest.

- Es gibt keine zweite Person: Der vorgesehene Kommilitone hat neben fünf parallelen Kursen keine Zeit. Es gilt das
  Ersatzverfahren; die Stichprobe (`second_rater_sample.csv`, gezogen vor jeder eigenen Bewertung) bleibt dieselbe.
  Sagt die Person doch noch zu, gilt zusätzlich der ursprüngliche Weg.
- **Intra-Rater-Wiederholung:** Jonas bewertet die 36 Antworten der Stichprobe als Erstes in seiner eigenen
  Bewertung und hält das mit einem Eintrag `intra_rater_mark` fest (Prüfsumme dieser Prüfantworten). Der
  Wiederholungssatz entsteht frühestens `config.INTRA_RATER_MIN_DAYS` (14) Tage danach und nur, wenn diese
  Prüfantworten seitdem unverändert sind; das prüft der Code. Die Wiederholung zeigt dieselben Antworten unter neu
  gemischten Codes in neu gemischter Fragenreihenfolge (`config.INTRA_RATER_SEED`); die Zuordnung zu den Codes der
  Erstbewertung liegt in einem eigenen Schlüssel, den erst die Auswertung liest. Sie folgt auf das Aufdecken der
  eigenen Bewertung, damit Analyse und Schreiben nicht zwei Wochen warten; die neuen Codes mildern das, die Arbeit
  nennt es als Grenze.
- **LLM-Gegenprobe:** `config.LLM_RATER_MODEL` (gpt-6-sol, der RAGAS-Richter, nicht das Antwortmodell) beantwortet
  dieselben Prüffragen mit Jonas' eingefrorenen Kernpunkten und dem Wortlaut und den Grenzfallregeln der App, blind
  (ohne Strategie), Temperatur 0, einmalig mit Journal
  ([ADR 0050](0050-journal-und-fortsetzen-der-api-schritte.md)). Umfang: `config.LLM_RATER_SCOPE` (alle 144 Antworten
  C1–C3, weil das bei unter 1 USD deutlich engere Intervalle gibt als die 36 der Stichprobe).
- **Bericht:** je eine Tabelle mit denselben Maßen wie für R2 (einfache Übereinstimmung, AC1/AC2, α mit
  Bootstrap-Intervall), als Konsistenz- bzw. Triangulationsprüfung, nicht als Inter-Rater-Reliabilität
  (Zheng et al., 2023). Die Werte der Arbeit bleiben Jonas' Erstbewertung.

## Nachtrag 01.12.2026: Zweitannotation der Relevanz als LLM-Gegenprobe

Von Jonas entschieden; schließt die oben vorgemerkte Entscheidung über die Zweitannotation der Relevanz.

- Die relevanten Abschnitte (`relevant_section_ids`) hat nur Jonas annotiert; eine zweite Person gibt es nicht
  (Nachtrag 17.11.2026). Eine Wiederholung durch Jonas selbst wäre nicht blind, weil er die Fragen kennt.
- **Entscheidung:** Ein Sprachmodell annotiert die relevanten Abschnitte aller 48 Fragen blind, einmalig mit Journal
  ([ADR 0050](0050-journal-und-fortsetzen-der-api-schritte.md)), wie die LLM-Gegenprobe der Antworten oben.
- **Bericht:** Übereinstimmung mit Jonas (je Abschnitt Gwets AC1, je Frage die Überlappung der Mengen) und eine
  Sensitivitätsanalyse: R@5 und MRR für C1–C3 mit den Labels des Modells neben den Hauptwerten. Explorativ, als
  Triangulation wie oben, nicht als Inter-Rater-Reliabilität.
- **Grenzen:** Die Ground Truth bleibt Jonas' eingefrorene Annotation ([ADR 0017](0017-fragenkatalog.md)); die Labels
  des Modells fließen in keine Frage, keinen Kernpunkt und keinen Hauptwert zurück.
- **Offen für den Entwurf:** Modell, Eingabe (welche Abschnitte das Modell je Frage sieht), Prompt und Maße im
  Einzelnen. Der bezahlte Lauf folgt erst nach einer Vorabprüfung mit Kostenschätzung und Jonas' Zustimmung,
  frühestens nach den Klausuren (05.12.2026).

## Nachtrag 01.12.2026: Relevanz-Gegenprobe gestrichen

Von Jonas entschieden; ersetzt den Nachtrag „Zweitannotation der Relevanz als LLM-Gegenprobe“ vom selben Tag, bevor
etwas davon umgesetzt war. Die Relevanz bekommt keine Zweitannotation.

- **Kein systematischer Vorteil einer Strategie:** Die relevanten Abschnitte (`relevant_section_ids`) sind für C1–C3
  dieselben, wurden auf Abschnittsebene ohne Kenntnis der Chunks gesetzt und vor jedem Ergebnis eingefroren
  ([ADR 0017](0017-fragenkatalog.md)). Ein Annotationsfehler kann eine Frage trotzdem ungleich treffen, wenn nur
  manche Strategien den betroffenen Abschnitt finden; er wirkt aber als Rauschen, nicht als Verzerrung zugunsten einer
  Strategie. Rauschen kann einen kleinen Unterschied verdecken; das bleibt eine Grenze der Retrieval-Vergleiche.
- **Antwortqualität unabhängig:** Die Antworten werden gegen die Kernpunkte bewertet, nicht gegen die Relevanz; der
  Hauptbefund ist dort durch zweiten Richter, Wiederholung und Stresstest abgesichert
  ([ADR 0052](0052-explorative-auswertung-und-stresstest.md), [ADR 0053](0053-explorative-robustheitslaeufe.md)).
- **Vorhandene Robustheit der Retrieval-Werte:** mehrere Relevanzregeln, Kontrolle K1, kleineres Embedding-Modell und
  k = 1 bis 10.
- **Folge:** Die Arbeit nennt die Annotation durch eine Person als Grenze der Retrieval-Werte und ihres Vergleichs
  (Kap. 3.6): Annotationsfehler wirken als Rauschen und können kleine Unterschiede verdecken.
  Keine Kosten, kein Code.

## Literatur

- Feinstein, A. R., & Cicchetti, D. V. (1990). High agreement but low kappa: I. The problems of two paradoxes.
  *Journal of Clinical Epidemiology, 43*(6), 543–549.
- Gwet, K. L. (2008). Computing inter-rater reliability and its variance in the presence of high agreement.
  *British Journal of Mathematical and Statistical Psychology, 61*(1), 29–48.
- Gwet, K. L. (2014). *Handbook of inter-rater reliability* (4. Aufl.). Advanced Analytics.
- Hayes, A. F., & Krippendorff, K. (2007). Answering the call for a standard reliability measure for coding data.
  *Communication Methods and Measures, 1*(1), 77–89.
- Zheng, L., Chiang, W.-L., Sheng, Y., et al. (2023). Judging LLM-as-a-judge with MT-Bench and Chatbot Arena.
  *Advances in Neural Information Processing Systems 36* (Datasets and Benchmarks Track).
