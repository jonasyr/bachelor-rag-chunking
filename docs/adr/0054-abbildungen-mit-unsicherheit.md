# 0054. Abbildungen zeigen Unterschiede mit Unsicherheit

## Status

Angenommen (30.11.2026; Umfang (alle Abbildungen prüfen, vier neue), die vier Formänderungen und kurze Modellnamen
von Jonas entschieden am 30.11.2026; Gestaltung im Einzelnen, gemeinsame x-Spanne und Werte nur ohne Gedränge sind
Vorschläge von Claude); ändert [ADR 0044](0044-statistische-auswertung.md) (`recall.pdf`/`mrr.pdf` ersetzt durch `retrieval.pdf`),
[ADR 0052](0052-explorative-auswertung-und-stresstest.md) (`explore_stress_effect`, Mechanismus der Fragegruppen);
ergänzt [ADR 0053](0053-explorative-robustheitslaeufe.md) (Abbildungen der Robustheitsläufe). Entwurf:
[Spec](../superpowers/specs/2026-11-30-figure-polish-design.md). Effizienz (Abbildung und Tabelle
`explore_efficiency`): [Nachtrag 30.11.2026](#nachtrag-30112026-effizienz).

## Kontext

- Eine Prüfung aller Abbildungen in Endgröße (30.11.2026) fand Überlappungen (Legende auf Panel-Titeln, sich
  überlagernde Achsenbeschriftungen), angeschnittene Marker, zu schwachen Kontrast von Ziffern auf Farbflächen und
  einen Kasten, der das Band der Äquivalenzgrenze anschnitt.
- Die Arbeit berichtet im Kern ein Null-Ergebnis. Balken der Mittelwerte (`recall.pdf`, `mrr.pdf`) und Kendalls W
  (`explore_stress_effect`) zeigen keine Unsicherheit und keine Unterschiede auf der Skala der Schlussfolgerung.
- Literatur: Effekte als Differenzen mit Intervall zeigen statt nur Gruppenwerte (Cumming, 2014; Gardner & Altman,
  1986; für IR Sakai, 2014); Äquivalenz als Intervall innerhalb ±Δ (Lakens, 2017); überlappende Einzelintervalle
  belegen keinen gepaarten Unterschied (Cumming & Finch, 2005); Messrauschen neben den Effekt stellen (Bland & Altman,
  1999); bei kleinem n die Rohdaten statt Balken (Weissgerber et al., 2015); Position auf gemeinsamer Skala ist die
  genaueste Kodierung (Cleveland & McGill, 1984); sparsam beschriften (Rougier et al., 2014).

## Entscheidung

Wir werden Unterschiede als Punkt mit Intervall auf einer gemeinsamen Skala zeigen:

- `retrieval.pdf` ersetzt `recall.pdf` und `mrr.pdf`: R@5 und MRR je Strategie als Punkt mit 95-%-Bootstrap-Intervall
  (Wiederholungen, Niveau und Seed der Analyse), K1 hohl und grau.
- Alle Paardifferenz-Abbildungen (`explore_equivalence`, `explore_stress_effect`, `explore_noise`, `explore_judge2`,
  `explore_c3tok`) teilen einen Rahmen (`explore_report.diff_frame`): x-Spanne ±`config.FIGURE_DIFF_LIMIT`, Nulllinie,
  Band ±0,2 und gepunktete ±0,25, beschriftet; das Intervall-Niveau steht an der Achse. Der Mittelwert steht nur dort
  über dem Punkt, wo die Zeilen Platz lassen; die Intervallgrenzen stehen in den Tabellen.
- `explore_stress_effect` zeigt die Paardifferenzen je k und Generator statt Kendalls W.
- Der Mechanismus der Fragegruppen zeigt in allen drei Feldern dieselbe Kodierung (k = 1 hohl, k = 5 gefüllt); im
  Antwortfeld den Gesamtwert statt fünf Kriterien (die stehen in `explore_classes_criteria`).
- Neue Abbildungen der Robustheitsläufe: `explore_noise`, `explore_judge2`, `explore_c3tok`, `explore_embedding`.
- Ziffern auf Farbflächen wählen Tinte oder Weiß nach dem höheren WCAG-Kontrast (`report_figures.digit_color`);
  Abbildungen nennen Modelle ohne Snapshot-Datum, Tabellen und Bildunterschriften mit.

## Konsequenzen

- Positiv: Leser sehen Unsicherheit und Rauschen auf derselben Skala wie die Äquivalenzgrenze; die Abbildungen sind
  direkt vergleichbar; keine Überlappung, kein Anschnitt, lesbare Ziffern.
- Negativ: In dichten Forest-Plots fehlen die Zahlen im Bild (Tabelle nötig); die Arbeit muss `recall`/`mrr` durch
  `retrieval` ersetzen; die Bildunterschrift von `retrieval.pdf` verweist auf die gepaarte Abbildung.
- Neutral: Zahlen, Tests und Tabellen bleiben unverändert (byte-gleiche Tabellen geprüft); `explore.json` bekommt nur
  `robust_runs.noise.<Vergleich>.compared`.

## Nachtrag 30.11.2026: Effizienz

Jonas wies darauf hin, dass C3 bei gleicher Qualität deutlich weniger Kontext braucht; Kosten sind eine geplante
Variable ([ADR 0008](0008-kosten-als-variable.md)). Wir werden diesen Befund als Abbildung `explore_efficiency`
(Entscheidung Jonas: zweiteilig im Rahmen der Differenz-Abbildungen) und Tabelle `explore_efficiency` zeigen: je Paar
links die Differenz des Gesamtwerts (TOST, gemischter Satz), rechts die Kontext-Tokens der Top 5 je Frage relativ zur
zweiten Strategie (Verhältnis der Mittel, 95-%-Bootstrap). Auf den Daten des Hauptlaufs: C3 − C1 −16 %
[−23; −9 %], C3 − C2 −17 % [−24; −10 %], bei 75 bzw. 77 % der Fragen weniger; die Qualität bleibt innerhalb ±0,2.
Der Lauf `c3tok-luna` ([ADR 0053](0053-explorative-robustheitslaeufe.md)) stützt die Deutung: Mit so viel Kontext wie
C1 wird C3 nicht besser. Grenzen: Die Äquivalenzgrenze ist nachträglich gewählt (explorativ); die absolute Ersparnis
ist klein (Kosten je Antwort in `efficiency`); C3 braucht mehr Chunks und einen größeren Index.

## Literatur

- Bland, J. M., & Altman, D. G. (1999). Measuring agreement in method comparison studies. *Statistical Methods in
  Medical Research, 8*(2), 135–160. https://doi.org/10.1177/096228029900800204
- Cleveland, W. S., & McGill, R. (1984). Graphical perception: Theory, experimentation, and application to the
  development of graphical methods. *Journal of the American Statistical Association, 79*(387), 531–554.
  https://doi.org/10.1080/01621459.1984.10478080
- Cumming, G. (2014). The new statistics: Why and how. *Psychological Science, 25*(1), 7–29.
  https://doi.org/10.1177/0956797613504966
- Cumming, G., & Finch, S. (2005). Inference by eye: Confidence intervals and how to read pictures of data.
  *American Psychologist, 60*(2), 170–180. https://doi.org/10.1037/0003-066X.60.2.170
- Gardner, M. J., & Altman, D. G. (1986). Confidence intervals rather than P values: Estimation rather than
  hypothesis testing. *BMJ, 292*(6522), 746–750. https://doi.org/10.1136/bmj.292.6522.746
- Lakens, D. (2017). Equivalence tests: A practical primer for t tests, correlations, and meta-analyses. *Social
  Psychological and Personality Science, 8*(4), 355–362. https://doi.org/10.1177/1948550617697177
- Rougier, N. P., Droettboom, M., & Bourne, P. E. (2014). Ten simple rules for better figures. *PLoS Computational
  Biology, 10*(9), e1003833. https://doi.org/10.1371/journal.pcbi.1003833
- Sakai, T. (2014). Statistical reform in information retrieval? *ACM SIGIR Forum, 48*(1), 3–12.
  https://doi.org/10.1145/2641383.2641385
- Weissgerber, T. L., Milic, N. M., Winham, S. J., & Garovic, V. D. (2015). Beyond bar and line graphs: Time for a new
  data presentation paradigm. *PLoS Biology, 13*(4), e1002128. https://doi.org/10.1371/journal.pbio.1002128
