# numcheck auf dem eigenen Rechner ausführen

numcheck läuft vollständig auf Ihrem Rechner. Dokumente werden von der
Festplatte gelesen, der Bericht wird auf die Festplatte geschrieben, und nichts
wird irgendwohin gesendet. Diese Seite ist für Teams, die vertrauliche Entwürfe
(Nutzendossiers, Studienberichte, klinische Bewertungen) prüfen möchten, ohne
sie aus der Hand zu geben.

English version: [RUN_LOCALLY.md](RUN_LOCALLY.md).

## In drei Schritten

Voraussetzung ist Python 3.9 oder neuer.

**1. Installieren** (einmalig)

macOS oder Linux:

```bash
python3 -m venv numcheck-env
numcheck-env/bin/pip install "numcheck[pdf] @ git+https://github.com/joonalorenz-commits/numcheck"
```

Windows (PowerShell):

```powershell
py -m venv numcheck-env
numcheck-env\Scripts\pip install "numcheck[pdf] @ git+https://github.com/joonalorenz-commits/numcheck"
```

**2. Installation prüfen**

```bash
numcheck-env/bin/numcheck --selftest          # Windows: numcheck-env\Scripts\numcheck --selftest
```

Alle Fälle müssen bestehen.

**3. Ein Dokument prüfen**

```bash
numcheck-env/bin/numcheck entwurf.pdf --html bericht.html
```

`bericht.html` lässt sich in jedem Browser öffnen. Der Bericht listet jede
Zahl, die sich nicht aus den anderen Zahlen im Dokument ergibt, mit Seite,
gedrucktem und nachgerechnetem Wert und der Textstelle, sortiert nach
Sicherheit. Ein Modul 4 mit mehreren hundert Seiten dauert etwa 20 Sekunden.

Der Bericht ist deutsch, wenn das Dokument deutsche Zahlen schreibt
(„19,4 %“), sonst englisch; `--lang de` oder `--lang en` legt die Sprache
fest. Die Seitenzahl ist die im Dokument gedruckte („Seite 219 von 611“),
daneben steht die PDF-Seite, wo sie abweicht.
Deutsches Zahlenformat (Dezimalkomma, Tausenderpunkt) wird erkannt.

Nützliche Optionen:

| Option | Wirkung |
|---|---|
| `--min-confidence medium` | Hinweise mit niedriger Sicherheit weglassen (Rundungskonventionen, angenommene Gruppengrößen) |
| `--min-confidence high` | nur Hinweise, die man in Sekunden selbst nachprüfen kann |
| `--audit-log laeufe.jsonl` | je Lauf Version, Datei-Hash und einen Hash aller Ergebnisse festhalten |
| `--csv ergebnisse.csv` | alle Ergebnisse als Tabelle, auch für viele Dokumente auf einmal |
| `--second-reader` | markierte PDF-Seiten mit einer zweiten PDF-Bibliothek erneut lesen (`numcheck[pdf2]`) |

## Installation ohne Internetzugang

Auf einem Rechner mit Internet die zwei benötigten Dateien herunterladen:

```bash
pip wheel "numcheck[pdf] @ git+https://github.com/joonalorenz-commits/numcheck" -w numcheck-wheels
```

Das ergibt `numcheck-<version>-py3-none-any.whl` und `pypdf-<version>-py3-none-any.whl`.
Den Ordner auf den Zielrechner kopieren und von dort installieren:

```bash
python3 -m venv numcheck-env
numcheck-env/bin/pip install --no-index --find-links numcheck-wheels "numcheck[pdf]"
```

## Für die Prüfung durch IT und Rechtsabteilung

| Frage | Antwort |
|---|---|
| Werden Daten gesendet? | Nein. Der Befehl `numcheck` baut keine Netzwerkverbindung auf. Er liest die genannten Dateien und schreibt nur die angeforderten Berichtsdateien. (Die getrennten Befehle `numcheck-source` und `numcheck-mcp` nutzen das Netzwerk; sie werden für die Prüfung von Dokumenten nicht gebraucht.) |
| Wird etwas gespeichert? | Nur die angegebenen Ausgabedateien (`--html`, `--csv`, `--audit-log`). Kein Cache, keine Telemetrie, kein Konto. |
| Wird KI oder ein Sprachmodell verwendet? | Nein. Jede Prüfung ist eine feste Rechnung. Gleiche Eingabe und Version ergeben immer dasselbe Ergebnis. |
| Abhängigkeiten | Python-Standardbibliothek und `pypdf` (BSD-3-Clause) zum Lesen von PDFs. Optional `pdfplumber` (MIT) für `--second-reader`. |
| Lizenz | MIT. Kommerzielle Nutzung frei, der Quellcode ist vollständig einsehbar. |
| Ist ein Lauf später nachvollziehbar? | Ja. `--audit-log` speichert Version, SHA-256 der Eingabedatei und einen Hash aller Ergebnisse. |
| Validierung | Siehe [VALIDATION.md](VALIDATION.md): Zweckbestimmung, Anforderungen, Selbsttest, Messungen, Vorgehen bei Installation und Versionswechsel. |

Wer sichergehen will, dass nichts den Rechner verlässt, startet die Prüfung
bei abgeschaltetem Netzwerk: Die Ergebnisse sind dieselben.

## Was ein Hinweis bedeutet

Ein Hinweis heißt: Diese Zahl lässt sich nicht aus den anderen Zahlen auf der
Seite herleiten. Das ist eine Stelle zum Hinschauen, kein Urteil. Es kann einen
Grund geben, den das Dokument nicht nennt. Jeder Hinweis sollte von einer
Person am Dokument geprüft werden.
