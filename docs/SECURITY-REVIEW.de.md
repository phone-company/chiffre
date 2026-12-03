# Chiffre: Prüfprotokoll

*English: [SECURITY-REVIEW.md](SECURITY-REVIEW.md)*

Hier steht offen, welche Schwachstellen in Chiffre gefunden wurden, wie schwer sie waren und in welcher Version sie behoben sind. Chiffre ist ein Ein-Personen-Projekt und wurde **nicht unabhängig auditiert**. Die Einträge stammen aus eigenen Prüfungen und aus Hinweisen von außen; die Quelle steht jeweils dabei.

Wer etwas findet: Hinweise bitte wie in [SECURITY.md](../SECURITY.md) beschrieben melden.

## Wie geprüft wird

- **Automatische Prüfungen:** über 1600 Prüfungen vor jeder Veröffentlichung, offen im Ordner [`tests/`](../tests/README.md). Jeder behobene Fehler bekommt eine eigene Prüfung, damit er nicht wiederkommt.
- **Test auf echten Geräten** vor jeder Veröffentlichung, vor allem für die Android-Teile (Schlüsselspeicher, Fingerabdruck, Benachrichtigungen).
- **Sicherheitskonzept:** [SECURITY-DESIGN.de.md](SECURITY-DESIGN.de.md) beschreibt, was Chiffre schützt und was bewusst nicht.

Schweregrade (eigene Einschätzung): **hoch** = Notizen könnten ohne Passwort lesbar werden; **mittel** = gelöschte Daten könnten zurückbleiben oder Daten verloren gehen; **niedrig** = Reste ohne Notizinhalt, Bedienfehler mit Sicherheitsbezug.

## Prüfung vor 1.45.60 (November 2026)

Quelle: eigene Prüfung des Entwicklers mit KI-Unterstützung (Claude von Anthropic), dazu eine zweite Durchsicht mit einer weiteren KI. Keine unabhängige Prüfung durch Menschen von außen.

| Befund | Schwere | Behoben in |
|---|---|---|
| Beim Löschen des Tresors konnte ein gerade laufendes Speichern den Tresor danach wieder schreiben. Der Tresor wird jetzt zuerst entfernt, laufende Speichervorgänge werden verworfen. | mittel | 1.45.60 |
| Nach dem Löschen des Tresors blieben geschlummerte Erinnerungen und offene Benachrichtigungen im Android-Teil bestehen (ohne Notizinhalt). Sie werden jetzt mitgelöscht. | niedrig | 1.45.60 |
| Mit der Kamera aufgenommene, noch nicht eingelesene Fotos blieben nach dem Löschen des Tresors im App-Speicher. Sie werden jetzt mitgelöscht. | mittel | 1.45.60 |
| Wiederherstellen aus einer Sicherung konnte vorhandene Daten überschreiben, bevor die ganze Sicherung geprüft war, und fehlende Bilder gingen still verloren. Jetzt wird erst alles geprüft, dann geschrieben; fehlende Bilder werden gemeldet. | mittel | 1.45.60 |

Für alle Befunde gibt es seitdem eigene automatische Prüfungen.

## Prüfung vor 1.45.75 (Dezember 2026)

Quelle: eigene Prüfung des Entwicklers mit KI-Unterstützung (Claude von Anthropic), dazu eine statische Durchsicht des Quellcodes mit einer weiteren KI. Keine unabhängige Prüfung durch Menschen von außen. Die PDF-Befunde betrafen nur Testfassungen vor der Veröffentlichung.

| Befund | Schwere | Behoben in |
|---|---|---|
| Zwei Speichervorgänge kurz hintereinander konnten theoretisch in falscher Reihenfolge geschrieben werden. Geschrieben wird jetzt streng in Aufrufreihenfolge, die Absicherung beim Löschen bleibt. | niedrig | 1.45.75 |
| Die Größe des gespeicherten Tresors verriet ungefähr, wie viel Text er enthält. Er wird jetzt auf 16-KiB-Stufen aufgefüllt. | niedrig | 1.45.75 |
| Passwörter mit Umlauten in der anderen technischen Schreibweise (z. B. aus einem Passwortmanager eingefügt) wurden als falsch abgelehnt. Die andere Schreibweise desselben Passworts wird jetzt zusätzlich geprüft. | niedrig | 1.45.75 |
| PDF: Grenzen der Web-App und des Android-Teils für Sicherungen passten nicht zusammen, große Sicherungen hätten still scheitern können. Jetzt gilt überall dieselbe Grenze mit Meldung. | mittel | 1.45.75 |
| PDF: halb eingelesene oder abgeschnittene Dokumente waren möglich. Eine PDF kommt jetzt ganz oder gar nicht dazu. | niedrig | 1.45.75 |
| PDF: bei unbekannter Dateigröße griff die 30-MB-Grenze nicht. Solche PDFs werden jetzt abgelehnt. | niedrig | 1.45.75 |
| PDF und Fotos: ein Import konnte die Zwischendateien eines gleichzeitig laufenden Imports löschen (der Import scheiterte dann sauber). Jeder Import hat jetzt eine eigene Kennung und räumt nur seine Dateien auf. | niedrig | 1.45.75 |

Auch für diese Befunde gibt es eigene automatische Prüfungen. Den Android-Teil prüfen die Tests nicht direkt; er wird beim Bauen übersetzt und auf dem Gerät getestet.
