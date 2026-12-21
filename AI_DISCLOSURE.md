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

| Werkzeug und Version | Zweck und betroffene Teile | Eigene Leistung und Prüfung |
|---|---|---|
| ChatGPT (OpenAI) mit dem Modell GPT-5.5 Thinking, Denkaufwand hoch | Erste Ideenfindung im Juni 2026 zu Thema, Forschungsfrage und Methodik (Herkunft „Chat“ in ADR 0001 bis 0018) | Thema, Forschungsfrage und Methodik aus den Vorschlägen selbst festgelegt |
| Claude Code 2.1 (Anthropic) mit dem Modell Claude Opus 5.5 | Code des Experiments und der Auswertung nach schriftlichen Spezifikationen und Plänen, Abbildungen und Tabellen aus dem Code | Spezifikationen und Pläne freigegeben, ab dem 13.10.2026 jede Änderung per Pull Request erst nach bestandenen Tests und eigener Freigabe übernommen, alle Änderungen am Code bis auf drei nach Durchsicht durch Codex (57 von 60 Pull Requests mit Code; ohne Durchsicht: #55, #66, #67) |
| Claude Code mit Claude Opus 5.5 | Fragenkatalog: Durchsicht in 9 Runden mit 103 Vorschlägen ([`catalogue_review.csv`](data/evaluation/catalogue_review.csv), [ADR 0031](docs/adr/0031-stichprobenplan-und-ki-durchsicht.md)), Entwurf der Pilotfragen samt Referenzen und Kernpunkten, Diagnose des Korpus, Vorbereitungsblätter je Schreibblock ([`catalogue_prep_block1.md`](data/evaluation/catalogue_prep_block1.md) bis [`catalogue_prep_block6.md`](data/evaluation/catalogue_prep_block6.md)), Liste inhaltlicher Überschneidungen ([`catalogue_overlap.csv`](data/evaluation/catalogue_overlap.csv), [ADR 0049](docs/adr/0049-schreibhilfen-im-editor.md)) | Fragen, Referenzantworten und Relevanzurteile selbst verfasst, 80 Vorschläge angenommen und 23 mit Begründung abgelehnt, Treffer der Überschneidungsliste nur per eigenem Klick übernommen, Kernpunkte geprüft und eingefroren, Closed-Book-Urteil selbst gefällt ([ADR 0040](docs/adr/0040-closed-book-pruefung.md)), Pilotfragen nicht ausgewertet |
| Claude Code mit Claude Opus 5.5 | Methodik: Vorschläge zu Übereinstimmungsmaß, Schichtung der Zusatzziehung, Vergleichsbasis von K0, zweiter Sensitivitätsanalyse und vielen Einzelheiten der explorativen Analysen, Spickzettel der Bewertung ([`scoring_cheatsheet.md`](data/evaluation/scoring_cheatsheet.md)) | jeden Vorschlag selbst entschieden und mit Status im ADR vermerkt (z. B. [ADR 0051](docs/adr/0051-hybride-bewertung.md)), die Antworten zu 24 Fragen selbst und verblindet bewertet |
| Claude Code mit Claude Opus 5.5 | Text: Vorschläge zur Gliederung, Recherche nach Literatur ([Protokoll der Literatursuche](docs/reference/literature-search.md)), Formulierungsentwürfe zu den Abschnitten nach eigenen Vorgaben, Prüfung von Zitatstellen und Schreibregeln, laufende Rückfragen und Rückmeldungen zu Methodik und Text | Gliederung, Seitenbudget und Kernaussagen je Kapitel selbst festgelegt, Quellen ausgewählt und Volltexte beschafft, jeden Entwurf geprüft und in eigenen Worten überarbeitet, Zitatstellen am Original nachgelesen, volle Verantwortung für Inhalt und Fehler |
| Erweiterungen von Claude Code: Superpowers 7.0, Academic Research Skills 3.24, Serena 2.1, codebase-memory-mcp 0.12, Context7 | Arbeitsablauf von Spezifikation über Plan zu getestetem Code (Superpowers; lokale Arbeitsdateien in `.superpowers/`, nicht versioniert), Planen und Prüfen des Textes sowie ein simuliertes Gutachten zur Methodik vom 30.11.2026 (Academic Research Skills), Navigation im Code (Serena, codebase-memory-mcp), aktuelle Dokumentation der Bibliotheken (Context7) | Hilfsmittel innerhalb der übrigen Zeilen, Hinweise selbst angenommen oder verworfen |
| Codex (OpenAI) | Durchsicht der Änderungen am Code vor der Übernahme, seit Beginn der Arbeit mit Pull Requests am 13.10.2026 (`@codex review` auf GitHub; bei erschöpftem Kontingent der Ersatz-Agent [`.claude/agents/codex-reviewer.md`](.claude/agents/codex-reviewer.md) mit Codex' Rubrik) | Hinweise selbst geprüft und angenommen oder verworfen |

Versionen zum Stand der Abgabe; im Verlauf der Arbeit wurden die Werkzeuge aktualisiert.

## Konfiguration der Agenten im Repo

- [`AGENTS.md`](AGENTS.md) (und [`CLAUDE.md`](CLAUDE.md), das nur `@AGENTS.md` enthält): Regeln für die Agenten,
  darunter die Code-Review-Regeln, die Codex und der Ersatz-Agent anwenden.
- [`.claude/`](.claude/settings.json) und [`.codex/`](.codex/config.toml): aktivierte Plugins
  (`.claude/settings.json`, `.codex/config.toml`) und der Ersatz-Agent für das Codex-Review
  ([`.claude/agents/codex-reviewer.md`](.claude/agents/codex-reviewer.md)). Die Plugins `deepeval` und
  `huggingface-skills` sind dort aktiviert, wurden für diese Arbeit aber nicht genutzt.
- [`.serena/`](.serena/memories/core.md): Projektkonfiguration und Arbeitsnotizen von Serena (Einstieg `core`).
- [`docs/superpowers/`](docs/superpowers/README.md): Spezifikationen und Pläne zum Code (historisch, nicht gepflegt).
