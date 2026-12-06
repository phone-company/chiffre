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

## Prüfung nach 1.45.75 (Dezember 2026)

Quelle: statische Prüfung des veröffentlichten Quellcodes (Tag v1.45.75, Commit 87fc101) durch eine weitere KI, ergänzt durch die eigene Prüfung mit Claude. Keine unabhängige Prüfung durch Menschen von außen.

| Befund | Schwere | Behoben in |
|---|---|---|
| Wurde während des Hinzufügens aus einer Sicherung gesperrt, konnten die entschlüsselten Notizen danach wieder im Arbeitsspeicher landen. Dasselbe Muster gab es beim Speichern einer neuen Notiz mit Bildern und beim Löschen mehrerer Notizen. Diese Vorgänge prüfen jetzt nach jedem Wartepunkt, ob gesperrt wurde, und legen dann nichts zurück. | mittel | 1.45.76 |
| Wiederherstellen war bei den Bildern nicht atomar: Bei einem Schreibfehler (etwa zu wenig Speicher) war der alte Tresor schon ersetzt und Bilder fehlten. Die Bilder werden jetzt zuerst neben den alten Bestand gelegt; klappt das nicht vollständig, bleibt der bisherige Tresor samt Bildern unverändert. | mittel | 1.45.76 |
| Beim Wiederherstellen wurde der Sperrzähler erst nach dem Einlesen der Datei gemerkt. Eine Sperre genau in diesem Moment wurde übersehen, und die Wiederherstellung hätte die App danach entsperrt. Der Zähler wird jetzt vor dem ersten Wartepunkt gemerkt und nach jedem Schritt geprüft (Nachprüfung vor dem Push). | niedrig | 1.45.76 |
| Wurde während des Einlesens einer PDF gesperrt, blieben schon erzeugte Vorschaubilder im Arbeitsspeicher der WebView. Jeder Ausgang räumt jetzt auf. | niedrig | 1.45.76 |
| Die Beschreibung „spätestens nach zwei Minuten“ für temporäre Dateien war zu absolut: Beendet Android die App vorher, wird erst beim nächsten Start gelöscht. Die Sicherheitsbeschreibung sagt das jetzt so. | Doku | 1.45.76 |
| Nebenbei: Der Service Worker (nur Browser-Version) holt Aktualisierungen jetzt ohne den HTTP-Speicher des Browsers. | Hinweis | 1.45.76 |

Für die Befunde gibt es eigene automatische Prüfungen, die während der Vorgänge sperren beziehungsweise Schreibfehler des Bildspeichers nachstellen.

## Prüfung vor 1.45.82 (Dezember 2026)

Quelle: Hinweis einer weiteren KI zum Teilen aus anderen Apps (neu in 1.45.82), ergänzt durch die eigene Prüfung mit Claude. Keine unabhängige Prüfung durch Menschen von außen. Betroffen war die Verfügbarkeit der App, kein Zugriff auf Notizinhalte.

| Befund | Schwere | Behoben in |
|---|---|---|
| Geteilte Bilder: Nannte die andere App keine Dateigröße, griff die 30-MB-Grenze nicht. Außerdem fehlten Grenzen für die Bildpunkte und für die Summe aller erzeugten Bilder; ein manipuliertes Bild oder viele große Bilder hätten Speicher und Zeit binden können. Jetzt wird jede Datei höchstens 30 MB weit gelesen, auch ohne Größenangabe. Bilder über 100 Megapixel werden nicht dekodiert, dekodiert werden höchstens 16 Megapixel auf einmal, und alle Bilder eines Teilens zusammen dürfen höchstens 40 MB groß sein (vor jedem Bild in einem Schritt geprüft). Eine PDF, deren Seiten zusammen mehr ergäben, wird ganz abgelehnt. | niedrig | 1.45.82 |
| Eigene Prüfung: Maße und Bild wurden in zwei getrennten Lesevorgängen geholt. Eine andere App hätte dazwischen ein anderes, viel größeres Bild liefern und so die Verkleinerung umgehen können. Jetzt wird jede Datei genau einmal gelesen. | niedrig | 1.45.82 |
| Eigene Prüfung: Ein verworfenes oder durch ein neues ersetztes Teilen lief im Hintergrund bis zum Ende weiter. Jetzt bricht es beim nächsten Bild oder der nächsten Seite ab und gibt alles frei. Zwischenbilder werden auch bei Fehlern freigegeben. | Hinweis | 1.45.82 |

Für die Grenzen gibt es einen eigenen Java-Test ohne Android (`tests/java`), der echte Zahlen prüft: unbekannte Größe, genau 30 MB und ein Byte mehr, über und knapp unter 100 Megapixel, 20 Bilder über 40 MB, PDF über dem restlichen Budget, Bilder und PDF zusammen, Abbruch während des Imports. Die automatischen Prüfungen der App stellen zusätzlich sicher, dass abgelehnte Teilvorgänge bestehende Notizen und verschlüsselte Bilder nicht verändern.
