# Chiffre: Prüfprotokoll

*English: [SECURITY-REVIEW.md](SECURITY-REVIEW.md)*

Hier steht offen, welche Schwachstellen in Chiffre gefunden wurden, wie schwer sie waren und in welcher Version sie behoben sind. Chiffre ist ein Ein-Personen-Projekt und wurde **nicht unabhängig auditiert**. Die Einträge stammen aus eigenen Prüfungen und aus Hinweisen von außen; die Quelle steht jeweils dabei.

Wer etwas findet: Hinweise bitte wie in [SECURITY.md](../SECURITY.md) beschrieben melden.

## Wie geprüft wird

- **Prüfmethode:** statische Prüfung des Quellcodes durch ein KI-Werkzeug. Jede Korrektur ist durch automatisierte Tests abgesichert (JavaScript in Chromium und Java). Kein Penetrationstest, keine unabhängige Prüfung durch Dritte.
- **Automatische Prüfungen:** über 2000 Prüfungen vor jeder Veröffentlichung, offen im Ordner [`tests/`](../tests/README.md). Jeder behobene Fehler bekommt eine eigene Prüfung, damit er nicht wiederkommt.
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

## Prüfung nach 1.45.82 (Dezember 2026)

1.45.83 wurde nicht veröffentlicht. Die Korrekturen aus allen Prüfrunden dieses Abschnitts erscheinen zusammen mit 1.45.84; die Überschriften nennen den Stand, der jeweils geprüft wurde.

Quelle: statische Prüfung des Quellcodes von 1.45.82 durch eine weitere KI, ergänzt durch die eigene Prüfung mit Claude. Keine unabhängige Prüfung durch Menschen von außen. Ein Zugriff auf Notizinhalte wurde nicht festgestellt; betroffen waren Verfügbarkeit, Ressourcenverbrauch und die Verlässlichkeit von Sicherungen.

| Befund | Schwere | Behoben in |
|---|---|---|
| Sicherungen wurden mit Argon2-Werten bis 128 MiB, 10 Durchläufe und 4 Spuren angenommen, und nach einer Zeitüberschreitung des Rechen-Threads wurde auf der Seite selbst neu gerechnet. Eine manipulierte Datei hätte die App lange blockieren oder zum Absturz bringen können. Jetzt werden nur die Werte angenommen, die Chiffre selbst je geschrieben hat (64 MiB, 1 Spur, 6 oder 3 Durchläufe), und nach einer Zeitüberschreitung bricht Chiffre mit einer Meldung ab. | mittel | 1.45.84 |
| Sicherungsordner: Die alte Sicherung wurde gelöscht, bevor die neue umbenannt war; scheiterte das Umbenennen, meldete Chiffre trotzdem Erfolg. Konnte ein Speicherort nie umbenennen, löschte der nächste Lauf zuerst die Zwischendatei, also die einzige vollständige Sicherung. Jetzt wird ohne Umbenennen ersetzt: Sicherheitskopie schreiben und prüfen, Hauptdatei überschreiben und prüfen, dann erst die Kopie löschen. Fehler werden gemeldet, und es liegt immer eine vollständige Sicherung im Ordner. | mittel | 1.45.84 |
| Teilen: Die 40-MB-Grenze galt nur für übernommene Bilder. Bei vielen unlesbaren Dateien wurde jede versucht, insgesamt konnten bis zu 20 × 30 MB gelesen werden, ein Lesen konnte in einer fremden App hängen, und ein neues Teilen brach das alte erst beim nächsten Bild ab. Jetzt: höchstens 20 Versuche, höchstens 120 MB Gelesenes, kein Lesen mehr bei fast vollem Budget, Abbruch und ein Zeitlimit von 30 Sekunden schließen die gerade gelesene Datei, höchstens zwei Vorgänge gleichzeitig. | mittel | 1.45.84 |
| PDF anhängen: Die 40-MB-Grenze für alle Seitenbilder galt nur beim Teilen. Jetzt gilt sie auch hier, ganz oder gar nicht. | mittel | 1.45.84 |
| Eingefügter Sicherungstext hatte keine Größengrenze vor dem Einlesen. Jetzt gilt dieselbe Grenze wie für eine Datei (48 MB). | niedrig | 1.45.84 |
| Scheiterte die Umwandlung eines Bildes, blieb das dekodierte Bild bis zur nächsten Speicherbereinigung im Speicher. Jetzt wird es in jedem Fall sofort freigegeben. | niedrig | 1.45.84 |
| Beim Teilen wurden bis zu 16 statt der geplanten 12 Megapixel auf einmal dekodiert. Gedacht war das für volle Qualität; da Bilder ohnehin mit höchstens 1280 px gespeichert werden, brachte es nichts. Jetzt 12 Megapixel. | Hinweis | 1.45.84 |

Für jeden Befund gibt es eigene Prüfungen: in der Web-App (abgelehnte Argon2-Werte, Zeitüberschreitung ohne Neuberechnung, zu großer Text, Freigabe des Bildes, Meldungen) und im Java-Test der Grenzen (Versuche, Gesamtmenge, fast volles Budget, Abbruch und Zeitlimit bei einem hängenden Lesen). Den Austausch im Sicherungsordner prüft ein eigener Java-Test mit einem nachgebauten Speicherort, der Fehler einstreut; auf dem Gerät wird er mit einem USB-Stick getestet.

### Nachprüfung des Entwurfs von 1.45.83

Dieselbe weitere KI hat den Entwurf von 1.45.83 geprüft (statisch und mit dem Java-Test), dazu die eigene Prüfung mit Claude.

| Befund | Schwere | Behoben in |
|---|---|---|
| Die neue 120-MB-Grenze für alles Gelesene ließ sich überschreiten: Geprüft wurde erst nach dem Lesen eines ganzen Puffers. Im Test (110 MB verbraucht, Datei ohne Größenangabe mit 30 MB) wurden 126 MB gelesen. Jetzt wird jede Lesemenge vorher auf den Rest plus ein Byte begrenzt; über die Grenze hinaus wird höchstens ein Byte gelesen. | mittel | 1.45.84 |
| Sicherungsordner: Meldete der Speicherort keine Größe, wurde die geschriebene Sicherung nicht geprüft. Jetzt wird sie dann vollständig zurückgelesen und Byte für Byte verglichen, bevor die Kopie gelöscht wird. | mittel | 1.45.84 |
| Eigene Prüfung: Der Zufallstest des Austauschs fand einen Fall, in dem nach mehreren Fehlschlägen hintereinander (darunter eine Kopie, die sich nicht löschen ließ) keine vollständige Sicherung mehr übrig war, weil eine ältere Kopie vor dem Erfolg gelöscht wurde. Jetzt wird keine vorhandene Datei gelöscht oder überschrieben, bevor der ganze Austausch geklappt hat. | mittel | 1.45.84 |

### Prüfung des vollständigen Quellcodes von 1.45.83

Dieselbe weitere KI hat den vollständigen Quellcode des Entwurfs geprüft (statisch und mit den Java-Tests; Browser-Tests und Android-Build waren in ihrer Umgebung nicht möglich), dazu die eigene Prüfung mit Claude. Die beiden Nachbesserungen von oben wurden bestätigt. Ein Zugriff auf Notizinhalte wurde nicht festgestellt.

| Befund | Schwere | Behoben in |
|---|---|---|
| Sicherungen: Die Länge des Salzes wurde nicht begrenzt. Ein präpariertes Salz wurde erst dekodiert und in den Speicher des Rechenkerns kopiert, bevor die Referenz es ablehnte; danach wurde auf der Seite selbst noch einmal gerechnet. Jetzt werden Salz (8 bis 64 Byte) und IV (12 Byte) geprüft, bevor etwas dekodiert wird, und der Rechenkern prüft Salz und Passwortlänge selbst, bevor er Speicher anlegt. | mittel | 1.45.84 |
| PDFs: Das Öffnen hatte kein Abbruchsignal, die Datei hing nicht mit Zeitlimit am Vorgang, und beim Anhängen über die Dateiauswahl gab es keinen Abbruch. Jetzt öffnen beide Wege mit Abbruchsignal (30 Sekunden), nach 60 Sekunden wird die PDF geschlossen, und was danach noch gerendert wird, zählt nicht. Eine neue PDF und das Beenden der App brechen ab. Eigene Prüfung: Hängt Androids Renderer selbst, lässt er sich nicht von außen beenden; die Dateiauswahl wäre dann bis zum Neustart blockiert geblieben. Jetzt gibt Chiffre nach 95 Sekunden auf, meldet das und verwirft, was später noch kommt. | mittel | 1.45.84 |
| Normale Bildauswahl: Die 100-Megapixel-Grenze galt nur beim Teilen; ein Bild wurde ohne vorherige Prüfung dekodiert. Jetzt liest Chiffre die Maße vorher aus der Datei und lehnt zu große Bilder und Formate ohne lesbare Maße ab, ohne sie zu dekodieren. Eigene Prüfung: Der Browser wendet die Verkleinerung auf das laut EXIF gedrehte Bild an; ein gedrehter schmaler Streifen wäre dabei zusätzlich vergrößert worden. Das ist behoben. | niedrig | 1.45.84 |
| Sicherungsordner: Warf der Speicherort bei der Abfrage der Größe einen Fehler, wurde abgebrochen statt zurückgelesen. Jetzt wird dann ebenfalls vollständig zurückgelesen und verglichen. | Hinweis | 1.45.84 |
| Alte PBKDF2-Sicherungen wurden mit bis zu 2.000.000 Runden angenommen. Chiffre hat nie mehr als 600.000 geschrieben; das ist jetzt die Grenze. | Hinweis | 1.45.84 |

Für jeden Befund gibt es eigene Prüfungen: Salz mit 7, 65 und 100.000 Byte (abgelehnt, bevor der Rechenkern Speicher anlegt), Rundenzahl über 600.000, Bildmaße aus dem Dateikopf für alle unterstützten Formate, ein Bild über 100 Megapixel ohne Dekodieren, ein echtes JPEG mit EXIF-Drehung, die Größe beim Dekodieren in jeder Drehung, die Meldung bei einer hängenden PDF. Im Java-Test kommen hinzu: eine Datei zählt nach Abbruch oder Zeitlimit nicht mehr, und ein Speicherort, dessen Größenabfrage scheitert, wird zurückgelesen.

### Zweite Prüfung des vollständigen Quellcodes von 1.45.83

Dieselbe weitere KI hat die überarbeitete Fassung erneut geprüft (statisch und mit den Java-Tests; Browser-Tests und Android-Build waren in ihrer Umgebung wieder nicht möglich), dazu die eigene Prüfung mit Claude. Ein Zugriff auf Notizinhalte wurde nicht festgestellt.

| Befund | Schwere | Behoben in |
|---|---|---|
| AVIF/HEIC: Die Größe wurde gesucht statt gelesen, nämlich das größte „ispe“ in den ersten 256 KiB. Eine kleine, falsche Angabe vorn und die echte hinter den Bilddaten hätten die Pixelgrenze umgangen. Jetzt wird der Aufbau der Datei ausgewertet (meta, pitm, ipma, ispe) und die Größe des Hauptbildes genommen; liegt eine andere Größenangabe der Datei über der Grenze, wird ebenfalls abgelehnt. Ist etwas unklar, wird abgelehnt. | mittel | 1.45.84 |
| Eigene Prüfung: Ragt bei einem GIF das erste Einzelbild über die Angabe im Kopf hinaus, vergrößert Chromium das ganze Bild darauf (getestet: Kopf 10 × 10, dekodiert 3000 × 2000). Jetzt zählen alle Einzelbilder mit Versatz und Größe. | mittel | 1.45.84 |
| Bildauswahl: Scheiterte das verkleinerte Dekodieren, wurde ohne Verkleinern weiter versucht. Eigene Prüfung dazu: Chromium dekodiert auch beim Verkleinern erst das ganze Bild (gemessen: 144-MP-Bild, etwa 700 MB zusätzlich). Die Angabe im Entwurf, es würden höchstens 24 Megapixel auf einmal dekodiert, war deshalb falsch. Jetzt gibt es bei großen Bildern keinen Rückfall mehr, und die Grenze beim Anhängen liegt bei 64 statt 100 Megapixel (bis etwa 256 MB für ein Bild). | mittel | 1.45.84 |
| PDFs: Ein Faden, der in Androids Renderer hängt, lief nach dem Aufgeben weiter, und weitere PDFs konnten neue Fäden starten. Die schon erzeugten Seitenbilder wurden erst gelöscht, wenn der Faden zurückkam. Jetzt laufen höchstens zwei PDF-Vorgänge (Anhängen und Teilen zusammen); ein aufgegebener zählt weiter, bis sein Faden endet. Die Seitenbilder werden beim Aufgeben sofort gelöscht; Schreiben und Löschen laufen nie gleichzeitig, und danach entsteht keine Datei mehr. Beim Beenden der App werden alle PDF-Vorgänge abgebrochen. | mittel | 1.45.84 |
| Sicherungsordner: Meldete der Speicherort eine Größe, wurde nur sie verglichen; gleiche Länge mit falschem Inhalt wäre nicht aufgefallen. Jetzt wird jede geschriebene Datei vollständig zurückgelesen und verglichen. | Hinweis | 1.45.84 |

Für jeden Befund gibt es eigene Prüfungen: AVIF/HEIC mit der echten Größe hinter den Bilddaten und einer falschen vorn, mit 32-Bit-Kennungen, ohne Größe des Hauptbildes, mit doppeltem oder abgeschnittenem meta, mit widersprüchlichen Angaben und mit einem riesigen Zusatzbild, dazu zwei echte AVIF-Dateien; GIF mit überstehendem, animiertem und abgeschnittenem Einzelbild; die 64-MP-Grenze; ein scheiterndes verkleinertes Dekodieren ohne Rückfall. Im Java-Test bekommen von 50 gleichzeitigen Versuchen genau zwei einen PDF-Platz, ein aufgegebener Vorgang gibt seinen Platz nicht frei, und im Sicherungsordner wird verfälschter Inhalt bei richtiger Größe erkannt. Die Speichermessung in Chromium war eine einmalige Prüfung und gehört nicht zu den automatischen Tests.

## Prüfungen von 1.45.91 (Dezember 2026)

### Vor der Veröffentlichung

Quelle: statische Prüfung des Entwurfs von 1.45.91 durch eine weitere KI, ergänzt durch die eigene Prüfung mit Claude. Keine unabhängige Prüfung durch Menschen.

| Befund | Schwere | Behoben in |
|---|---|---|
| Sperren, während Notizen aus einer Sicherung hinzugefügt wurden: Die übrigen Bilder der Sicherung wurden nach dem Sperren noch entschlüsselt und erst dann verworfen; entschlüsselte Bilddaten lagen also kurz nach dem Sperren im Speicher. Das Entschlüsseln hört jetzt nach dem laufenden Bild auf. | niedrig | 1.45.91 |
| Erstes Wiederherstellen: Scheiterte das Speichern, blieben die Notizen aus der Sicherung im Arbeitsspeicher der App, obwohl nichts gespeichert war. Jetzt wird der vorherige Stand zurückgesetzt. | niedrig | 1.45.91 |
| Der Umschalter Einfach/Erweitert war als Optionsgruppe ausgezeichnet. Screenreader erwarten dann Pfeiltasten, die er nicht unterstützte. Jetzt sind es zwei Umschaltknöpfe, die melden, ob sie gedrückt sind. | Hinweis | 1.45.91 |

Für jeden Befund gibt es eigene Prüfungen: Sperren während des Hinzufügens hört vor dem nächsten Bild auf und gibt nichts zurück, ein gescheitertes erstes Wiederherstellen hinterlässt den vorherigen Stand, und der Umschalter meldet seinen Zustand auf Deutsch und Englisch.

### Nach der Veröffentlichung

Quelle: statische Prüfung des veröffentlichten Quellcodes von 1.45.91 durch eine weitere KI (ohne Testlauf, ohne Bauen, ohne Gerät), ergänzt durch die eigene Prüfung mit Claude. Keine unabhängige Prüfung durch Menschen. Eine Schwachstelle in der Verschlüsselung oder im Umgang mit dem Tresor wurde nicht gefunden.

| Befund | Schwere | Behoben in |
|---|---|---|
| Release-Prüfung: Die Prüfung der GitHub Actions schlug fehl, wenn es gar keine Workflow-Datei gab. In diesem Projekt gibt es `.github/workflows/ci.yml`, die Prüfung lief also durch; der geprüften Kopie fehlte offenbar der versteckte Ordner `.github`. Die Prüfung ist jetzt in zwei geteilt, mit klaren Meldungen: `ci.yml` muss da sein, und jeder vorhandene Workflow darf nur lesen. | Hinweis | 1.45.92 |
| Sicherheitsbeschreibung: Das Beispiel zum Tresorformat zeigte noch 3 Argon2id-Durchläufe, neue Tresore nutzen 6. Das Beispiel zeigt jetzt 6, und der Testwert, der bewusst 3 Durchläufe nutzt, ist als ältere Einstellung gekennzeichnet, die Chiffre weiterhin öffnet. | Hinweis | 1.45.92 |
| Testdokumentation: `tests/README.md` und diese Seite nannten noch „über 1900 Prüfungen“. Beide nennen jetzt über 2000. Protokolldateien (`*.log`) bleiben aus dem Repository, damit ein altes Protokoll nicht für ein aktuelles Ergebnis gehalten wird. | Hinweis | 1.45.92 |

## Prüfung von 1.45.93 (Dezember 2026)

Quelle: statische Prüfung des Quellcodes von 1.45.93 durch eine weitere KI in zwei Runden, ergänzt durch die eigene Prüfung mit Claude. Die prüfende KI hat die 132 Java-Prüfungen laufen lassen (alle bestanden), die Prüfungen der App nicht. Keine unabhängige Prüfung durch Menschen. Eine Schwachstelle in der Verschlüsselung oder im Umgang mit dem Tresor wurde nicht gefunden.

| Befund | Schwere | Behoben in |
|---|---|---|
| Speichern: Scheiterte das Ablegen des Tresors, etwa weil der Platz für den Tresortext voll war, behandelte die App das Speichern als gelungen. Eine neue Notiz verschwand aus dem Editor und ihr Entwurf wurde gelöscht; nach dem Löschen einer Notiz konnte die Bildaufräumung ihre Bilder entfernen, obwohl die Notiz noch gespeichert war und nach einem Neustart zurückkam; Änderungen galten als gespeichert. Jetzt wird ein gescheitertes Speichern gemeldet, die Notiz bleibt beim gespeicherten Stand, Text im Editor, Entwürfe und Bilder bleiben, und das Aufräumen von Bildern und Entwürfen wartet, bis ein Speichern wirklich gelungen ist. Der Hinweis nennt den vollen Tresor, nicht den Gerätespeicher, der dabei noch viel Platz haben kann. | mittel | 1.45.93 |
| Bilddatenbank: kein Handler für einen Versionswechsel, den eine zweite Verbindung verlangt. Die App öffnet nur eine Verbindung, es gibt also keine Auswirkung. | Hinweis | nicht geändert |
| Entwürfe: Beendet Android die App, während ein Entwurf verschlüsselt wird, kann der letzte Entwurf fehlen. Dieses Restrisiko lässt sich nicht ganz ausschließen. | Hinweis | nicht geändert |

Für die Behebung gibt es eigene Prüfungen mit simuliert vollem Speicher: neue Notiz, Bearbeiten, Löschen einer Notiz mit Bildern und Löschen der im Editor offenen Notiz, Abhaken, Farbe, Mehrfachauswahl, eine andere Art von Speicherfehler, Englisch, ein Neustart und normales Speichern, sobald wieder Platz ist.
