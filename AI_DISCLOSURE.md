# Nutzung KI-gestützter Werkzeuge

Diese Datei legt offen, welche KI-gestützten Werkzeuge beim Code und bei der Bachelorarbeit halfen. Sie gibt Anhang F
der Arbeit („Nutzung KI-gestützter Werkzeuge“) wieder und ergänzt die Fundstellen im Repo. Die Sprachmodelle, die im
Experiment Antworten erzeugen und bewerten, sind Teil der Methode und kein Hilfsmittel; sie stehen in
[`src/config.py`](src/config.py) und in der [Konfiguration](docs/reference/configuration.md).

## Grundsatz

KI-gestützte Werkzeuge dienten als Hilfsmittel und nicht als Informationsquelle. Jede Aussage über Fachliteratur in
der Arbeit ist am Original belegt. Die Pläne und Entwürfe zum Code liegen versioniert in
[`docs/superpowers/`](docs/superpowers/README.md); Vorschläge der Werkzeuge zur Methodik sind in den
[Entscheidungsprotokollen (ADR)](docs/adr/README.md) mit ihrer Herkunft vermerkt.

## Werkzeuge

### ChatGPT (OpenAI) mit dem Modell GPT-5.5 Thinking, Denkaufwand hoch

| Bereich | Unterstützung durch das Werkzeug | Eigene Leistung und Prüfung |
|---|---|---|
| Ideenfindung | Erste Ideen im Juni 2026 zu Thema, Forschungsfrage und Methodik (Herkunft „Chat“ in ADR 0001 bis 0018) | Thema, Forschungsfrage und Methodik aus den Vorschlägen selbst festgelegt |

### Claude Code 2.1 (Anthropic) mit dem Modell Claude Opus 5.5

| Bereich | Unterstützung durch das Werkzeug | Eigene Leistung und Prüfung |
|---|---|---|
| Code | Code des Experiments und der Auswertung nach schriftlichen Spezifikationen und Plänen, Abbildungen und Tabellen aus dem Code | Spezifikationen und Pläne freigegeben, ab dem 13.10.2026 jede Änderung per Pull Request erst nach bestandenen Tests und eigener Freigabe übernommen |
| Fragenkatalog | Durchsicht in 9 Runden mit 103 Vorschlägen ([`catalogue_review.csv`](data/evaluation/catalogue_review.csv), [ADR 0031](docs/adr/0031-stichprobenplan-und-ki-durchsicht.md)), Entwurf der Pilotfragen samt Referenzen und Kernpunkten, Diagnose des Korpus, Vorbereitungsblätter je Schreibblock ([`catalogue_prep_block1.md`](data/evaluation/catalogue_prep_block1.md) bis [`catalogue_prep_block6.md`](data/evaluation/catalogue_prep_block6.md)), Liste inhaltlicher Überschneidungen ([`catalogue_overlap.csv`](data/evaluation/catalogue_overlap.csv), [ADR 0049](docs/adr/0049-schreibhilfen-im-editor.md)) | Fragen, Referenzantworten und Relevanzurteile selbst verfasst, 80 Vorschläge angenommen und 23 mit Begründung abgelehnt, Treffer der Überschneidungsliste nur per eigenem Klick übernommen, Kernpunkte geprüft und eingefroren, Closed-Book-Urteil selbst gefällt ([ADR 0040](docs/adr/0040-closed-book-pruefung.md)), Pilotfragen nicht ausgewertet |
| Methodik | Vorschläge zu Übereinstimmungsmaß, Schichtung der Zusatzziehung, Vergleichsbasis von K0, zweiter Sensitivitätsanalyse und vielen Einzelheiten der explorativen Analysen, Spickzettel der Bewertung ([`scoring_cheatsheet.md`](data/evaluation/scoring_cheatsheet.md)) | jeden Vorschlag selbst entschieden und mit Status im ADR vermerkt (z. B. [ADR 0051](docs/adr/0051-hybride-bewertung.md)), die Antworten zu 24 Fragen selbst und verblindet bewertet |
| Text | Vorschläge zur Gliederung, Unterstützung bei der Literaturrecherche ([Protokoll der Literatursuche](docs/reference/literature-search.md)), Formulierungsentwürfe nach eigenen Vorgaben, Prüfung von Zitatstellen und Schreibregeln, Rückmeldungen zu Methodik und Text | Gliederung, Seitenbudget und Kernaussagen je Kapitel selbst festgelegt, Quellen selbst ausgewählt und Volltexte beschafft, Entwürfe nur als Ausgangspunkt genutzt und den gesamten Text selbst überarbeitet und in eigene Worte gefasst, jede Zitatstelle am Original nachgelesen, jede Rückmeldung selbst bewertet, volle Verantwortung für Inhalt und Fehler |
| Erweiterungen | Superpowers 7.0 für den Ablauf von Spezifikation über Plan zu getestetem Code (lokale Arbeitsdateien in `.superpowers/`, nicht versioniert), Academic Research Skills 3.24 zum Planen und Prüfen des Textes und für ein simuliertes Gutachten zur Methodik vom 30.11.2026, Serena 2.1 und codebase-memory-mcp 0.12 zur Navigation im Code, Context7 für aktuelle Dokumentation der Bibliotheken | Hilfsmittel innerhalb der übrigen Bereiche, Hinweise selbst angenommen oder verworfen |

### Codex (OpenAI)

| Bereich | Unterstützung durch das Werkzeug | Eigene Leistung und Prüfung |
|---|---|---|
| Code-Durchsicht | Durchsicht der Änderungen am Code vor der Übernahme, seit Beginn der Arbeit mit Pull Requests am 13.10.2026, alle Änderungen bis auf drei (57 von 60 Pull Requests mit Code; ohne Durchsicht: #55, #66, #67); `@codex review` auf GitHub, bei erschöpftem Kontingent der Ersatz-Agent [`.claude/agents/codex-reviewer.md`](.claude/agents/codex-reviewer.md) mit Codex' Rubrik | Hinweise selbst geprüft und angenommen oder verworfen |

Version bei ChatGPT zur Zeit der Nutzung, sonst zum Stand der Abgabe.

## Konfiguration der Agenten im Repo

- [`AGENTS.md`](AGENTS.md) (und [`CLAUDE.md`](CLAUDE.md), das nur `@AGENTS.md` enthält): Regeln für die Agenten,
  darunter die Code-Review-Regeln, die Codex und der Ersatz-Agent anwenden.
- [`.claude/`](.claude/settings.json) und [`.codex/`](.codex/config.toml): aktivierte Plugins
  (`.claude/settings.json`, `.codex/config.toml`) und der Ersatz-Agent für das Codex-Review
  ([`.claude/agents/codex-reviewer.md`](.claude/agents/codex-reviewer.md)). Die Plugins `deepeval` und
  `huggingface-skills` sind dort aktiviert, wurden für diese Arbeit aber nicht genutzt.
- [`.serena/`](.serena/memories/core.md): Projektkonfiguration und Arbeitsnotizen von Serena (Einstieg `core`).
- [`docs/superpowers/`](docs/superpowers/README.md): Spezifikationen und Pläne zum Code (historisch, nicht gepflegt).
