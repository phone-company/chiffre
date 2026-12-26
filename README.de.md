# Chiffre

[English](README.md) | [Deutsch](README.de.md) | Website: [chiffre.me](https://chiffre.me)

Verschlüsselte Notizen mit Ablaufdatum. Jede Notiz bekommt beim Anlegen ein Ablaufdatum. Läuft es ab, fragt die App, ob die Notiz bleiben oder gelöscht werden soll. Pro Notiz lässt sich auch festlegen, dass sie nach dem Ablauf ohne Nachfrage gelöscht wird. So sammelt sich nicht jahrelang an, was längst erledigt ist.

- Verschlüsselt mit deinem Passwort (AES-256-GCM, Schlüsselableitung per Argon2id mit 64 MiB Speicher)
- Kein Konto, keine Cloud, keine Werbung, keine Analyse
- Die Android-App hat keine Internet-Berechtigung
- Optional: neutrale Benachrichtigungen („Eine Notiz ist abgelaufen“, bei automatischem Löschen vorher „Eine Notiz wird bald gelöscht“, Vorwarnzeit von 1 Stunde bis 1 Tag einstellbar), ohne Notiztext, jederzeit abschaltbar
- Erinnerung an einzelne Notizen (Datum und Uhrzeit): Die App meldet sich ohne Inhalt, die Notiz steht beim Öffnen ganz oben und lässt sich mit „Erledigt“ oder „+1 Std.“ weiterschieben. Auf Wunsch wiederholt sie sich täglich, wöchentlich, monatlich, jährlich oder in einem eigenen Abstand („Erledigt“ springt dann zum nächsten Termin, und solange die Serie läuft, läuft die Notiz nicht ab). Die Meldung bleibt stehen, bis du reagierst, und hat die Knöpfe „In 15 Min.“, „Morgen früh“ und „Erledigt“. Sie vibriert kräftig (drei lange Stöße). Auf Wunsch klingelt sie wie ein Wecker, auch im Vibrationsmodus, bis du reagierst
- Fokus-Ansicht: höchstens vier Karten mit dem Wichtigsten (fällige Erinnerungen, Abgelaufenes, Erinnerungen und Ablauf in den nächsten 24 Stunden, Angeheftetes); ein Umschalter oben zeigt bei Bedarf alle Notizen. Erinnerungen zeigen ein ruhiges Zeit-Etikett: Bernstein für heute, Blau für diese Woche, Grau für später
- Farbschema „Papier“ (warmer Papierton, im Dunkeln weiches Anthrazit)
- Teilen aus anderen Apps: Artikel, Links oder Text, Bilder und PDFs aus dem Teilen-Menü landen nach dem Entsperren im Schreiben-Bildschirm
- Notiz als QR-Code (Erweitert): Titel und Text einer Notiz werden mit fünf zufälligen Wörtern verschlüsselt und als QR-Code angezeigt, ohne Netz und ohne Bluetooth. Auf dem anderen Gerät liest die Kamera den Code, Chiffre öffnet ihn mit den Wörtern. Bilder kommen nicht mit. Format: [docs/CF1.de.md](docs/CF1.de.md)
- Etiketten-Vorschläge beim Tippen von #; in Erweitert lässt sich ein Etikett in allen Notizen auf einmal umbenennen oder entfernen
- Angefangene Notizen gehen nicht verloren: Ungespeicherter Text im Schreiben-Bildschirm bleibt über Sperren und Neustart als verschlüsselter Entwurf erhalten
- Frühere Fassungen: bis zu 5 ältere Stände pro Notiz, verschlüsselt, wiederherstellbar
- Notizen verlinken (Modus Erweitert): der Verweis steht als „→ Titel“ an der Textstelle, die Ziel-Notiz zeigt „Verlinkt von“
- Morgen-Überblick: zur gewählten Uhrzeit und an gewählten Wochentagen eine Meldung wie „Heute: 2 Erinnerungen · 1 Notiz läuft ab“, ohne Inhalt
- Zeit erkennen beim Schreiben: Steht im Text „morgen 10 Uhr“, „Freitag 14 Uhr“ oder „in 2 Stunden“, schlägt Chiffre die Erinnerung mit einem Tipp vor (Deutsch und Englisch, nur auf dem Gerät)
- Screenshots und die Vorschau in der App-Übersicht sind gesperrt
- Sperrt sich im Hintergrund: sofort, nach 1 oder nach 5 Minuten (einstellbar, Standard 1 Minute)
- Optional: Entsperren per Fingerabdruck, zusätzlich zum Passwort. Im Funktionsumfang „Erweitert“ lässt sich nach dem Fingerabdruck ein Code (4 bis 8 Ziffern) als zweiter Schritt verlangen
- Der Code nach dem Fingerabdruck wird auf eigenen Zifferntasten getippt, nicht über eine Tastatur-App. Optional gemischt: Die Ziffern liegen bei jedem Öffnen und nach jedem falschen Code an anderer Stelle, damit die Bewegung der Finger den Code nicht verrät
- Optional, „Erweitert“: Zerstörungscode, ein zweiter Code (4 bis 8 Ziffern), der den Tresor sofort und ohne Rückfrage löscht, falls dich jemand zwingt, die App zu öffnen
- Verschlüsselte Sicherung als Datei, zum Wiederherstellen oder für den Umzug auf ein anderes Gerät, mit einstellbarer Erinnerung ans Sichern; im Modus Erweitert auf Wunsch automatisch in einen Ordner deiner Wahl (eine Datei, ohne Internet)
- Raus aus Chiffre, ohne die App: `tools/chiffre-export.py` öffnet eine Sicherungsdatei am Computer mit dem Passwort und legt Notizen (Markdown), Bilder, Zeichnungen und angehängte PDFs in einen Ordner. In der App selbst gibt es seit 1.47.0 keinen unverschlüsselten Export mehr
- Notizen, die sich nach dem Lesen selbst löschen (nach dem Schließen oder nach einer Stunde, Modus Erweitert)
- Optional, „Erweitert“: Tresor nach 5, 10 oder 20 falschen Passwörtern löschen (standardmäßig aus)
- Checklisten mit Kästchen, auch gemischt mit normalem Text in einer Notiz: Erledigtes rutscht nach unten und kehrt beim Entfernen des Hakens an seinen alten Platz zurück, „Alle Haken entfernen“ stellt die Ursprungsliste wieder her, Unterpunkte durch Einrücken, Punkte lassen sich im Modus „Erweitert“ per Pfeiltasten verschieben, erledigte auf einmal löschen. Jede Notiz mit eigenem Titel, Etiketten per #Stichwort
- Suche in den Notizen (nur im entsperrten Tresor, der Suchtext wird nicht gespeichert) und, im Funktionsumfang „Erweitert“, auch innerhalb einer Notiz; „Rückgängig“ nach dem Löschen, Sortierung nach Ablauf, Neueste oder Farbe
- Notizenliste als Liste, Kacheln oder kompakt (zwei Zeilen je Notiz)
- Notizfarben: sechs feste Farben, im Modus „Erweitert“ dazu bis zu 12 eigene (Farbrad, Helligkeit, Hex-Code)
- Wahlweise „Ohne Passwort“ (nur Android-App): Chiffre öffnet sich ohne Abfrage, die Notizen bleiben verschlüsselt, der Schlüssel liegt im Android-Keystore. Schützt gegen ausgelesene Dateien, nicht gegen jemanden mit deinem entsperrten Handy. Sicherungen bekommen ein eigenes Sicherungspasswort
- Funktionsumfang „Einfach | Erweitert“ ganz oben in den Einstellungen: Neue Tresore starten mit Einfach, das nur das Nötige zeigt. Erweitert blendet nach einer kurzen Rückfrage zusätzliche Funktionen ein, etwa Suche in der Notiz, Verweise zwischen Notizen, das Sperren einzelner Notizen und die Pfeile für Unterpunkte in Checklisten (in dieser Liste mit „Erweitert“ markiert). Zurück zu Einfach geht jederzeit ohne Rückfrage. Bestehende Tresore behalten alles
- Zeichnungen mit dem Finger, auch ohne Text; verschlüsselt wie die Notiz
- Bilder an Notizen: aus der Galerie oder direkt aufgenommen, verkleinert und verschlüsselt
- Bereich „Läuft bald ab“ oben in den Notizen für alles, was in den nächsten 24 Stunden abläuft, deutlich markiert
- Notizen ohne Ablaufdatum möglich („Ohne Ablauf“)
- PDFs anhängen (Erweitert): bis zu 20 Seiten und 30 MB, ganz oder gar nicht, verschlüsselt gespeichert als Bilder wie Fotos; Android wandelt die Seiten um, nichts wird irgendwohin geschickt
- Notizen sperren (Erweitert): schützt eine Notiz vor Änderungen und vor dem Löschen; nur die Punkte einer Checkliste lassen sich weiter abhaken, und Erinnerungen lassen sich weiter erledigen oder verschieben. Eine gesperrte Notiz löscht sich nie von selbst, weder nach Ablauf noch als Lese-und-weg-Notiz; nach Ablauf fragt die App wie bei jeder Notiz. Solange sie gesperrt ist, steht unten in der Notiz ein Schloss statt des Stifts, ein Tipp darauf hebt die Sperre auf. Tresor löschen und Zerstörungscode löschen weiterhin alles
- Kopieren (im Menü einer Notiz): Die Zwischenablage wird nach 30 Sekunden wieder geleert, Android blendet den Text dabei nicht in der Vorschau ein
- Hell und dunkel im Material-Stil, auf Wunsch mit echtem Schwarz für OLED-Bildschirme. Ab Android 12 passen sich die Farben dem Hintergrundbild an (Material You). Die Oberfläche gibt es auf Deutsch und Englisch (folgt dem Handy, im Menü umstellbar)

## Installieren

- **Android:** APK unter [Releases](../../releases) herunterladen und installieren. Vorher den Fingerabdruck des Signaturzertifikats prüfen (siehe unten). Mit [Obtainium](https://github.com/ImranR98/Obtainium) lässt sich die App direkt aus den Releases installieren und aktuell halten: Obtainium installieren, dort „App hinzufügen“ wählen, `https://github.com/phone-company/chiffre` eintragen und bestätigen.
- **Browser:** Die gleiche App läuft als Web-App, siehe `app/src/main/assets`. Dort ist sie als installierbare Seite (PWA) aufgebaut.

Voraussetzung: Android 8.0 (API 26) oder neuer.

**Fingerabdruck des Signaturzertifikats (SHA-256):**

```
30:62:23:26:8B:B1:1A:DF:8F:1C:16:6B:C1:CD:DB:27:3B:54:4E:F8:75:18:8A:BC:DA:EB:30:9D:ED:7A:FC:F9
```

Prüfen kannst du ihn mit `apksigner verify --print-certs chiffre-1.47.0.apk`. Dort steht derselbe Wert klein geschrieben und ohne Doppelpunkte:

```
306223268bb11adf8f1c166bc1cddb273b544ef875188abcdaeb309ded7afcf9
```

## Berechtigungen der Android-App

- **Benachrichtigungen:** Wird erst abgefragt, wenn du in der App unter Benachrichtigungen die Meldungen einschaltest.
- **Beim Start des Geräts ausführen:** Damit der Alarm nach einem Neustart wieder gestellt wird.
- **Alarme und Erinnerungen (USE_EXACT_ALARM):** Damit die Erinnerung zur genauen Zeit kommt. Ein ungenauer Alarm darf von Android um Stunden verspätet werden.
- **Biometrie (USE_BIOMETRIC):** Nur für das optionale Entsperren per Fingerabdruck.
- **Kamera:** keine Berechtigung nötig. „Foto“ startet die Kamera-App des Geräts. Sie schreibt in eine einzelne, kurzlebige Datei im privaten App-Cache (über einen nicht exportierten Provider). Das Foto landet nicht in der Galerie.
- **PDF:** keine Berechtigung nötig. Die Dateiauswahl des Systems gibt Chiffre eine PDF; Androids eigener PdfRenderer wandelt bis zu 20 Seiten in Bilder im selben kurzlebigen Cache um, Chiffre liest sie ein, verschlüsselt sie und löscht sie. Die PDF selbst wird nicht kopiert.
- **Geteilte Bilder und PDFs:** keine Berechtigung nötig. Die andere App gibt Chiffre nur das geteilte Stück zum Lesen frei. Chiffre liest es sofort, kodiert Bilder neu als JPEG ohne Metadaten (etwa den Ort) und wandelt PDFs mit denselben Grenzen um. Das Ergebnis liegt nur im Arbeitsspeicher, nie in einer Datei, bis Chiffre entsperrt ist und es verschlüsselt. Holt es niemand ab, wird es nach zehn Minuten verworfen.
- **Internet:** keine. Die App kann nichts senden oder laden.

## Was Chiffre schützt und was nicht

Chiffre schützt gespeicherte Notizen, wenn jemand Zugriff auf das Gerät oder seinen Speicher hat, aber dein Passwort nicht kennt. Mehr verspricht es nicht. Meldungen zu Schwachstellen: siehe [SECURITY.md](SECURITY.md). Der technische Aufbau steht in [docs/SECURITY-DESIGN.de.md](docs/SECURITY-DESIGN.de.md) ([English](docs/SECURITY-DESIGN.md)). Befunde aus Prüfungen und ihre Behebung stehen in [docs/SECURITY-REVIEW.de.md](docs/SECURITY-REVIEW.de.md). Vor jeder Veröffentlichung laufen über 2000 automatische Prüfungen; sie liegen in [tests/](tests/README.md), und jeder kann sie selbst starten.

- Die Verschlüsselung nutzt Standardverfahren aus dem Android-WebView (WebCrypto). Die eine Ausnahme ist Argon2id, das WebCrypto nicht anbietet: Chiffre nutzt dafür die offizielle Argon2-Referenzimplementierung (P-H-C/phc-winner-argon2, unverändert), zu einem kleinen WebAssembly-Modul übersetzt. Sie wurde Bit für Bit mit zwei unabhängigen Umsetzungen verglichen (libargon2 und Pythons `cryptography`) und wird von der App bei jedem Start getestet. Selbst geschriebenen Krypto-Code gibt es nicht. Die App als Ganzes wurde nicht unabhängig geprüft.
- Das Passwort lässt sich nicht zurücksetzen. Wer es vergisst, kommt nicht mehr an die Notizen. Lege deshalb Sicherungen an.
- Die Sicherheit hängt am Passwort. Argon2id macht Rateversuche teuer, ein schwaches Passwort rettet es aber nicht. Nimm eine lange Passphrase, zum Beispiel fünf zufällige Wörter. Neue Passwörter brauchen mindestens 12 Zeichen, eine Anzeige schätzt die Stärke. Unter Einstellungen > Passwort ändern vergibst du später ein neues; ältere Sicherungsdateien bleiben dann mit dem alten Passwort lesbar. Tresore aus früheren Versionen werden beim nächsten Entsperren automatisch auf Argon2id umgestellt.
- Chiffre schützt nicht vor Schadsoftware auf dem entsperrten Gerät, vor Mitlesen am Bildschirm oder vor Tastaturmitschnitt.
- Bilder werden verkleinert (längste Seite 1280 Pixel) und einzeln mit demselben Schlüssel verschlüsselt im Speicher der App abgelegt, nicht im Tresor-Text. Das Original in deiner Galerie bleibt unverändert und unverschlüsselt, bis du es selbst löschst. Eine Sicherung als Datei enthält die Bilder. Bis zu 12 Bilder pro Notiz, insgesamt 60.
- Das Ablaufdatum dient der Ordnung. Es ist kein forensisch sicheres Löschen.
- Das automatische Löschen geschieht erst beim nächsten Entsperren der App, denn nur dann kann Chiffre die Notizen lesen. Bis dahin liegt die Notiz weiter verschlüsselt auf dem Gerät. Eine automatisch gelöschte Notiz lässt sich nicht zurückholen, außer aus einer älteren Sicherung.
- Für die Erinnerung merkt sich die App die Ablaufzeitpunkte der Notizen (Ablauf, Vorwarnung und Erinnerung an eine Notiz, bei wiederholten Erinnerungen auch die nächsten Termine, nur Uhrzeiten, nie Text) unverschlüsselt im privaten App-Speicher. Tippst du in der Meldung auf „In 15 Min.“, „Morgen früh“ oder „Erledigt“, merkt sich Android bis zum nächsten Öffnen nur „Termin → neuer Zeitpunkt“; die App trägt das dann in die Notiz ein. Ohne die Erinnerung bleibt dieser Speicher leer. Der Alarm ist genau, sofern Android das erlaubt.
- Nach der Eingabe liegt der Schlüssel im Arbeitsspeicher, bis die App sich sperrt. Solange die App entsperrt ist, liegen dort auch die entschlüsselten Notizen. Beim Sperren entfernt Chiffre sie von der Seite, JavaScript kann Speicher aber nicht zuverlässig löschen: Kopien können bleiben, bis dieser Speicher wieder benutzt wird.
- Chiffre bittet die Tastatur, nichts aus deinen Eingaben zu lernen (Inkognito), damit Wörter aus Notizen nicht als Vorschläge in anderen Apps auftauchen. Gboard und die meisten Tastaturen halten sich daran, erzwingen lässt es sich nicht, und gegen eine bösartige Tastatur hilft es nicht.
- Mit Fingerabdruck merkt sich Android dein Passwort, verschlüsselt mit einem Schlüssel aus der Sicherheits-Hardware (Android Keystore). Der Schlüssel ist nur nach einem Fingerabdruck (starke Biometrie) nutzbar und wird ungültig, sobald auf dem Gerät ein Fingerabdruck hinzukommt. Wer dich zwingen kann, deinen Finger aufzulegen, kommt damit an die Notizen. Ohne Fingerabdruck-Funktion wird nichts gemerkt. Das Passwort funktioniert immer.
- Der optionale Code nach dem Fingerabdruck und der Zerstörungscode haben nur 4 bis 8 Ziffern. Sie helfen gegen jemanden, der dich am Sperrbildschirm zwingt, die App zu benutzen, aber nicht gegen einen Angreifer, der an einer Kopie der Daten arbeitet: 4 bis 8 Ziffern sind offline schnell erraten.
- Damit du das Passwort nicht vergisst, fragt Chiffre trotz Fingerabdruck regelmäßig danach: alle 4 Wochen (Voreinstellung), alle 2 Wochen, jede Woche oder nie. Das ist eine Gedächtnisstütze und kein zusätzlicher Schutz. Der Zeitpunkt der letzten Passwort-Eingabe steht unverschlüsselt im Speicher der App (nur die Uhrzeit, nie das Passwort).

## Bauen

Du brauchst Android Studio (aktuelle Version) oder ein JDK 17 oder neuer mit dem Android SDK.

```
./gradlew assembleRelease
```

Die APK liegt danach unter `app/build/outputs/apk/release/`. Ohne `keystore.properties` ist sie unsigniert. Wie du einen Schlüssel erzeugst und eine signierte APK baust, steht in [docs/RELEASE.md](docs/RELEASE.md).

Die App hat keine Abhängigkeiten außer dem Android-Plugin für Gradle. Die Web-App besteht aus der Seite `app/src/main/assets/index.html` mit dem Programmcode in `app.js` (Skripte nur aus eigenen Dateien, keine eingebetteten Skripte), dazu eine kleine Hilfsdatei für Argon2id, `argon-worker.js`. Die Android-Hülle besteht aus wenigen Java-Klassen unter `app/src/main/java/app/chiffre/`: `MainActivity` (Fenster und Brücke zur Web-App), `Biometrics` (Fingerabdruck), `Reminders` und `ReminderReceiver` (Alarme und Benachrichtigungen) sowie `CaptureProvider` (Kamera-Foto).

Ob eine APK zum Quellcode passt, prüfst du nach Abschnitt 8 im [Sicherheitsaufbau](docs/SECURITY-DESIGN.de.md) und mit `tools/compare-apks.sh`. `tools/check-release.sh` prüft vor der Veröffentlichung, ob ein Release in sich stimmig ist.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
