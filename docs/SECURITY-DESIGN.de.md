# Chiffre: Sicherheitsaufbau

[English](SECURITY-DESIGN.md) | [Deutsch](SECURITY-DESIGN.de.md)

Dieses Dokument beschreibt, wie Chiffre deine Notizen schützt, was es bewusst nicht schützt und wie du die Aussagen selbst überprüfen kannst. Chiffre ist ein Ein-Personen-Projekt und wurde **nicht unabhängig geprüft**. Alles hier ist so geschrieben, dass du es am Quellcode nachprüfen kannst (`app/src/main/assets/index.html`, `app/src/main/assets/app.js` und `app/src/main/java/app/chiffre/`).

Schwachstellen melden: siehe [SECURITY.md](../SECURITY.md).

## 1. Was Chiffre schützen soll

Chiffre schützt **gespeicherte Notizen**, wenn jemand Zugriff auf das Gerät oder eine Kopie der App-Daten hat, aber dein Passwort nicht kennt. Mehr verspricht es nicht.

Angreifer:

| Angreifer | Geschützt? |
|---|---|
| Jemand, der das gesperrte Handy findet oder stiehlt | Ja, die Notizen sind verschlüsselt, der Schlüssel existiert nur bei entsperrter App |
| Jemand, der App-Daten oder eine Sicherungsdatei kopiert und Passwörter offline durchprobiert | Nur so stark wie dein Passwort (siehe 3) |
| Andere Apps auf demselben Handy | Ja, Android hält den App-Speicher privat; die App hat keine Internet-Berechtigung und gibt von sich aus nichts weiter |
| Schadsoftware auf dem entsperrten Gerät, Tastaturmitschnitt, bösartige Bedienungshilfen | **Nein** |
| Jemand, der dich zwingen kann, die App zu entsperren oder den Finger aufzulegen | **Nein** |
| Forensische Analyse von Arbeitsspeicher oder Speicher durch einen fähigen Angreifer | **Keine Garantie** |

## 2. Aufbau

- Die Android-App ist eine dünne Hülle (`MainActivity` und einige Hilfsklassen) um eine einzelne Webseite (`index.html`, der Programmcode steht in `app.js`), die in einer Android-WebView läuft. Seit 1.45.75 erlaubt die Content-Security-Policy Skripte nur aus den eigenen Dateien der App (`script-src 'self'`), nicht eingebettet; Notiztext wird immer als Text eingefügt, nie als HTML. Die Seite kommt aus den eigenen Assets der App unter der virtuellen Adresse `https://chiffre.invalid/`. Die Hülle blockiert alle anderen Anfragen, und die App hat keine `INTERNET`-Berechtigung.
- Die Verschlüsselung läuft mit der **Web Crypto API** (`crypto.subtle`) der WebView. Die einzige Ausnahme ist **Argon2id**: die offizielle Referenzimplementierung der Argon2-Autoren, unverändert, zu einem kleinen WebAssembly-Modul übersetzt, das in `app.js` steckt (Quelltext, Bauskript und Prüfung in `tools/argon2/`, siehe Abschnitt 3). Selbst geschriebenen Krypto-Code gibt es nicht.
- Dieselbe Seite läuft auch als Web-App (PWA) im Browser. Dieses Dokument betrifft die Android-App.

## 3. Kryptografie

| Punkt | Wert |
|---|---|
| Schlüsselableitung | **Argon2id** (RFC 9106): 64 MiB Speicher, 6 Durchläufe, 1 Spur, 32 Byte Ausgabe, zufälliges 16-Byte-Salz pro Tresor. Tresore mit 3 Durchläufen (Version 1.45.37 und 1.45.38) werden beim nächsten Entsperren automatisch auf 6 angehoben; ein stärkerer Tresor wird nie geschwächt. Tresore von vor Version 1.45.37 nutzten PBKDF2-HMAC-SHA-256 mit 600.000 Runden und werden beim nächsten Entsperren automatisch umgestellt. |
| Verschlüsselung | AES-256-GCM, zufälliger 12-Byte-IV bei jeder Verschlüsselung |
| Abgeleiteter Schlüssel | Nicht exportierbarer `CryptoKey` (aus JavaScript nicht auslesbar) |
| Passwortprüfung | Es wird nichts gespeichert. Ein falsches Passwort lässt die GCM-Prüfsumme scheitern. |
| Mindestlänge | 12 Zeichen (eine Stärke-Schätzung wird angezeigt, erzwungen wird nur die Länge) |

**Tresorformat.** Der Tresor liegt im `localStorage` der WebView unter dem Schlüssel `chiffre.vault` als JSON:

```
{ "v": 2, "kdf": "argon2id", "m": 65536, "t": 3, "p": 1, "salt": "<base64>", "iv": "<base64>", "ct": "<base64>" }
```

Das ältere Format (`v` 1) ist `{ "v": 1, "iter": 600000, "salt": …, "iv": …, "ct": … }` mit PBKDF2. Im Format 2 sind die Kopfwerte (`kdf`, `m`, `t`, `p`, `salt`) als zusätzliche beglaubigte Daten (AAD, `chiffre-vault-v2|kdf|m|t|p|salt`) an die AES-GCM-Verschlüsselung gebunden: Ändert jemand sie, schlägt die Entschlüsselung fehl.

`ct` ist die AES-GCM-Ausgabe (Chiffretext mit angehängter 16-Byte-Prüfsumme) des JSON-Arrays aller Notizen (Text, Titel, Etiketten, Farben, Zeichnungen, Zeitpunkte, Checklistenstatus). Das ganze Array wird als ein Block verschlüsselt und bei jedem Speichern mit neuem IV neu verschlüsselt.

**Bilder.** Bilder werden verkleinert (längste Seite 1280 px) und in IndexedDB (`chiffre-img`) abgelegt. Jedes Bild wird einzeln mit demselben Tresorschlüssel und eigenem zufälligem IV verschlüsselt. Seit 1.45.58 sind Kennung und Art des Bildes (Vorschau oder groß) als zusätzliche beglaubigte Daten gebunden (AAD `chiffre-img-v1|Art|Kennung`). Vertauschte Datensätze lassen sich nicht entschlüsseln. Ältere Bilder ohne Bindung bleiben lesbar und werden beim nächsten Öffnen umgestellt. Frühere Fassungen einer Notiz (bis zu 5, nur Text) und Verweise auf andere Notizen (Kennung und Titel) liegen als Teil der Notiz im verschlüsselten Tresor und in Sicherungen. Sie verschwinden mit der Notiz; Lese-und-weg-Notizen haben keinen Verlauf, und unter „Frühere Fassungen“ lässt er sich jederzeit löschen. Ein Kamerafoto liegt nur kurz unverschlüsselt im Cache der App: Chiffre löscht es, sobald es eingelesen ist, beim Sperren und spätestens beim nächsten Start. Zeichnungen gehören zur Notiz und liegen daher im Tresorblock. Beim Anhängen liest Chiffre zuerst die Maße aus der Datei (seit 1.45.84): bei JPEG, PNG, WebP und BMP aus dem Kopf, bei GIF aus allen Einzelbildern (Chromium vergrößert ein Bild auf ein überstehendes erstes Einzelbild), bei AVIF und HEIC aus dem Aufbau der Datei für das Hauptbild; dort darf auch keine andere Größenangabe über der Grenze liegen. Bilder über 64 Megapixel und Dateien, deren Maße sich nicht eindeutig lesen lassen, werden abgelehnt, ohne dekodiert zu werden. Das ist die eigentliche Speichergrenze: Der Browser dekodiert ein Bild immer erst in voller Größe und verkleinert danach, ein Bild kann also bis etwa 256 MB Arbeitsspeicher brauchen. Klappt das verkleinerte Dekodieren nicht, wird das Bild abgelehnt, statt es auf anderem Weg zu versuchen. Geteilte Bilder dekodiert dagegen Android selbst gleich verkleinert (siehe unten).

**PDFs.** Seit 1.45.75 lässt sich eine PDF anhängen (Erweitert). Die Web-App enthält keinen PDF-Leser: Androids eigener `PdfRenderer` (PDFium, wird mit dem System aktualisiert) wandelt bis zu 20 Seiten in JPEG-Bilder (längste Seite 2000 px) im selben kurzlebigen Cache wie Kamerafotos um. Von dort werden sie genau wie Fotos behandelt: verkleinert, einzeln mit AAD verschlüsselt, in IndexedDB abgelegt und gleich nach dem Einlesen und beim Sperren aus dem Cache gelöscht; als Sicherheitsnetz löscht sie ein Zeitgeber nach zwei Minuten. Beendet Android die App vorher, läuft dieser Zeitgeber nicht, dann werden sie beim nächsten Start gelöscht. Die Original-PDF wird nie kopiert. Die Notiz merkt sich, welche Bilder zu einer PDF gehören (eine Liste von Bildkennungen im verschlüsselten Tresor). Die PDF wird im App-Prozess vom Systemrenderer ausgewertet; eine absichtlich fehlerhafte PDF träfe also auf Androids PDFium. Hänge nur PDFs an, denen du vertraust. PDFs mit Passwort werden abgelehnt. Alle Seitenbilder einer PDF zusammen dürfen höchstens 40 MB groß sein, sonst kommt die PDF gar nicht dazu (seit 1.45.84, wie beim Teilen). Seit 1.45.84 lässt sich auch das Öffnen abbrechen, etwa wenn ein Cloud-Speicher hängt (Zeitlimit 30 Sekunden). 60 Sekunden nach dem Öffnen schließt Chiffre die PDF, und was der Renderer danach noch liefert, wird nicht übernommen. Hängt Androids Renderer selbst, lässt er sich von außen nicht beenden; dann gibt Chiffre 95 Sekunden nach dem Start auf, meldet das und verwirft, was später noch kommt. Eine neu gewählte PDF oder das Beenden der App bricht eine laufende ab. Höchstens zwei PDF-Vorgänge laufen gleichzeitig (Anhängen und Teilen zusammen); ein aufgegebener, der noch im Renderer hängt, zählt mit, bis er wirklich endet. Weitere PDFs würden ohnehin auf ihn warten, weil nach Androids Quellcode der Renderer in einer App nur an einer PDF gleichzeitig arbeitet; Chiffre bittet dann, es gleich noch einmal zu versuchen oder die App neu zu starten. Beim Aufgeben werden die schon erzeugten Seitenbilder sofort gelöscht, und danach entsteht keines mehr.

**Angefangener Entwurf.** Seit 1.45.82 bleibt ungespeicherter Text im Schreiben-Bildschirm (Text, Titel, Farbe, Ablauf, Erinnerung, Anheften) als ein Entwurf erhalten. Er ist mit dem Tresorschlüssel verschlüsselt (AES-GCM, eigene Bindung `chiffre-draft-v1`, aufgefüllt wie der Tresor) und liegt neben dem Tresor, nie im Klartext. Gespeichert wird kurz nach dem Tippen, wenn die App in den Hintergrund geht, und beim Sperren; nach dem Entsperren steht er wieder im Editor. Speichern der Notiz oder Verwerfen entfernt ihn, Löschen des Tresors ebenso. In Sicherungen ist er nicht enthalten. Bilder, Zeichnungen und Verweise einer ungespeicherten Notiz bleiben nicht erhalten.

**Bilder und PDFs aus anderen Apps teilen.** Seit 1.45.82 lassen sich Bilder und eine PDF aus anderen Apps an Chiffre teilen. Android gibt das geteilte Stück nur zum Lesen frei, solange der Teilen-Vorgang läuft, deshalb liest Chiffre es sofort, noch vor dem Entsperren. Bilder dekodiert Android, dreht sie nach ihrer Lage-Angabe, verkleinert sie auf höchstens 2560 px und kodiert sie neu als JPEG; dabei fallen alle Metadaten weg (etwa der GPS-Ort). Eine PDF läuft über denselben Renderer und dieselben Grenzen und Zeitlimits wie eine angehängte PDF. Dabei gelten feste Grenzen, auch wenn die andere App keine oder eine falsche Dateigröße nennt: Jede Datei wird genau einmal und höchstens 30 MB weit gelesen, alles Gelesene eines Teilens zusammen höchstens 120 MB (vor jedem Lesen auf den Rest begrenzt), und versucht werden höchstens 20 Dateien. Bilder über 100 Megapixel werden nicht dekodiert, dekodiert werden höchstens 12 Megapixel auf einmal (gespeichert werden ohnehin höchstens 1280 px), und alle erzeugten Bilder eines Teilens zusammen dürfen höchstens 40 MB groß sein (eine PDF ganz oder gar nicht); ist das fast erreicht, wird nichts mehr gelesen. Wird das Teilen verworfen oder durch ein neues ersetzt, schließt Chiffre die gerade gelesene Datei, sodass auch ein Lesen endet, das in der anderen App hängt; jede Datei hat außerdem ein Zeitlimit von 30 Sekunden. Schlägt es während des Lesens zu, gilt die Datei als gescheitert, auch wenn das Lesen danach scheinbar fertig wurde; je nach Datei endet ein unterbrochenes Lesen sonst wie ein normales Dateiende (seit 1.45.85). Laufen schon zwei Teilen-Vorgänge, startet kein dritter. Angenommen werden nur content-Adressen anderer Apps, nie `file://` und nie Dateien von Chiffre selbst. Das Ergebnis liegt nur im Arbeitsspeicher des App-Prozesses und wird nie in eine Datei geschrieben. Nach dem Entsperren übernimmt die Web-App die Bilder, behandelt sie genau wie angehängte (verschlüsselt beim Speichern der Notiz) und lässt Android seine Kopie sofort verwerfen. Text, den die andere App mitschickt (Bildunterschrift oder Link), wird wie geteilter Text behandelt: nur im Arbeitsspeicher, dann in der neuen Notiz, verschlüsselt beim Speichern. Holt sie niemand ab, werden sie nach zehn Minuten verworfen, ebenso beim Löschen des Tresors. Sperren verwirft sie nicht, weil sie kein Inhalt des Tresors sind: Es ist das, was eine andere App übergeben hat, und es wartet auf das Entsperren, zu dem das Teilen führen soll. Wie bei jeder PDF träfe eine absichtlich fehlerhafte Datei auf Androids Bild-Dekoder oder PDFium; teile nur, was du für vertrauenswürdig hältst.

Grenzen und Vollständigkeit: höchstens 20 Seiten und 30 MB; größere PDFs und PDFs, deren Größe Android nicht feststellen kann, werden als Ganzes abgelehnt, nie abgeschnitten. Jeder Import (Foto oder PDF) hat im Cache eine eigene Kennung; nach dem Einlesen löscht Chiffre genau die gelesenen Dateien, und die Aufräumung nach zwei Minuten betrifft nur diesen Import. Ein Import entfernt so nie die Dateien eines anderen, der gerade noch gelesen wird. Sperren und Starten leeren weiterhin den ganzen Cache. Eine PDF kommt ganz oder gar nicht dazu: Lässt sich eine Seite nicht lesen oder ist in der Notiz nicht mehr für alle Seiten Platz, wird nichts von ihr übernommen. Die Seiten werden erst beim Speichern der Notiz Teil des Tresors; bis dahin liegen sie nur im Arbeitsspeicher. Wird die App dazwischen beendet, räumt die regelmäßige Aufräumung nicht zugeordnete Bilddatensätze weg. Weder Dateiname noch Titel noch Text der PDF werden gespeichert, und es gibt keine Texterkennung (OCR). Die Zuordnung der Seiten ist Teil der verschlüsselten Notiz; Sicherungen enthalten daher alle Seiten samt Zuordnung. Außerhalb des Tresors sind wie bei Fotos nur Anzahl und Größe der verschlüsselten Bilddatensätze sichtbar.

**Passwort ändern.** Es wird ein neues zufälliges Salz erzeugt, Tresor und alle Bilder werden mit dem neuen Schlüssel neu verschlüsselt. Ältere Sicherungsdateien bleiben mit dem alten Passwort lesbar. Der neue Tresor wird in einem Schritt geschrieben, erst wenn alles neu verschlüsselt ist. Lässt sich dabei ein vorhandenes Bild nicht lesen, ist sein Eintrag unvollständig oder stimmt seine Prüfsumme beim Entschlüsseln nicht, bricht der Wechsel ab, auch wenn schon andere Bilder neu verschlüsselt waren: Diese werden wieder entfernt, nichts wird geschrieben, das alte Passwort gilt weiter (seit 1.45.85). Ein Lesefehler des Speichers wird als vorübergehend gemeldet („gleich noch einmal versuchen“); bei einem beschädigten Bild nennt Chiffre die Notiz, aus der es entfernt werden muss. Nur ein Bild, das es nicht mehr gibt, wird übersprungen.

**Sicherungsdateien.** Eine Sicherungsdatei enthält den verschlüsselten Tresor und die verschlüsselten Bilder im selben Format. Sie ist genauso sicher wie der Tresor selbst.

**Auffüllen.** Seit 1.45.65 wird der Klartext von Tresor und Sicherungen vor dem Verschlüsseln mit Leerzeichen auf das nächste Vielfache von 16 KiB aufgefüllt (mindestens 16 KiB). Die Größe des gespeicherten Tresors verrät damit nicht mehr ungefähr, wie viel Text er enthält, nur noch eine 16-KiB-Stufe. `JSON.parse` überliest Leerzeichen am Ende, deshalb öffnen sich ältere, nicht aufgefüllte Tresore (wie die Prüfvektoren unten) weiter, und ältere App-Versionen können aufgefüllte Tresore lesen. Bilder liegen getrennt; ihre Anzahl und Größe bleiben sichtbar.

**Reihenfolge beim Speichern.** Seit 1.45.65 verschlüsselt jedes Speichern die Notizen sofort, mit dem Schlüssel dieses Moments, geschrieben wird aber streng in der Reihenfolge der Aufrufe. Ein älterer, langsamerer Speichervorgang kann einen neueren damit nie überschreiben. Die Prüfung aus 1.45.60 bleibt: Wurde der Tresor inzwischen gelöscht, wird nichts wieder hingeschrieben. Ein Speichern, das vor einem Passwortwechsel begonnen hat, wird vor dem neu verschlüsselten Tresor geschrieben, danach wird nichts mehr mit dem alten Schlüssel geschrieben.

**Umlaute und Akzente im Passwort.** Zeichen wie „ü“ gibt es in zwei technischen Schreibweisen, die gleich aussehen (ein Zeichen oder „u“ plus Pünktchen). Aus manchen Quellen eingefügte Passwörter (Mac, Passwortmanager) haben die andere. Seit 1.45.65 leitet Chiffre den Schlüssel aus genau dem ab, was eingegeben wurde; nur wenn das den Tresor nicht öffnet, wird zusätzlich die andere Schreibweise desselben Passworts probiert. Das gilt beim Entsperren, beim Wiederherstellen und Hinzufügen aus einer Sicherung, bei der Abfrage des aktuellen Passworts und beim Einrichten des Fingerabdrucks. Passwörter ohne solche Zeichen sind nicht betroffen, ein Fehlversuch zählt weiter einmal, und das Tresorformat bleibt gleich. Dass beide Schreibweisen desselben sichtbaren Passworts gelten, senkt den Rateaufwand höchstens um ein Bit.

**Zum Argon2id-Code.** Web Crypto kennt kein Argon2, deshalb nutzt Chiffre die **offizielle Argon2-Referenzimplementierung** der Argon2-Autoren ([P-H-C/phc-winner-argon2](https://github.com/P-H-C/phc-winner-argon2), CC0/Apache-2.0). Ihre Dateien liegen unverändert in `tools/argon2/ref/` (mit SHA-256-Summen in `ref/README.md`). Eine dünne Hülle, `tools/argon2/glue.c`, enthält keinen Krypto-Code: Sie stellt nur die Ein- und Ausgabebereiche bereit, übergibt der Referenz den Arbeitsspeicher und ruft `argon2_ctx` auf, dazu die paar Speicherfunktionen, die ein Build ohne C-Bibliothek braucht. Alles wird mit `clang --target=wasm32` zu einem Modul von etwa 12 KB ohne Importe übersetzt, das als Base64 in `app.js` steht. `tools/argon2/build.sh` baut es neu und gibt die SHA-256-Summe aus (`41edacc1ba806f2b5de866107ae19e5c662e9806371adf74027c7d36fce8845c` seit 1.45.47, 1.45.46 hatte denselben Code mit langsamerem Löschen des Speichers; 1.45.37 bis 1.45.45 nutzten eine selbst geschriebene Umsetzung mit identischen Ergebnissen). `tools/argon2/verify.py` vergleicht es mit zwei unabhängigen Umsetzungen (`libargon2` und Pythons `cryptography`) an 68 festen und zufälligen Fällen, auch mit mehreren Spuren und Ausgabelängen; alle Ergebnisse müssen gleich sein. Bei jedem Start führt Chiffre außerdem einen kurzen Test mit bekanntem Ergebnis aus und benutzt das Modul nicht, wenn er scheitert. Die Referenz überschreibt ihre 64 MiB Arbeitsspeicher nach jeder Ableitung mit Nullen, und für jede Ableitung wird eine frische WebAssembly-Instanz benutzt, damit der Speicher danach wieder frei wird. Die Content-Security-Policy erlaubt WebAssembly (`'wasm-unsafe-eval'`), aber weiterhin kein `eval` von JavaScript. Die Ableitung läuft in einem eigenen Thread (`argon-worker.js`, ein Web Worker aus den eigenen Dateien der App), damit die Oberfläche beim Entsperren nicht einfriert. Der Thread bekommt nur das übersetzte Modul, die Passwort-Bytes und das Salz, hat keinen Zugriff auf Speicher und wird danach beendet; er enthält denselben Rechenkern wie `app.js`, und ein kurzer Test mit bekanntem Ergebnis prüft beim ersten Gebrauch, ob sein Ergebnis stimmt. Ist der Thread nicht verfügbar oder schlägt er fehl, rechnet die Seite den Schlüssel selbst. Nach einer Zeitüberschreitung (60 Sekunden) tut sie das seit 1.45.84 nicht mehr, sondern bricht mit einer Meldung ab, statt die Oberfläche genauso lange einzufrieren. Sicherungen nimmt Chiffre nur mit den Argon2-Werten an, die es selbst je geschrieben hat (64 MiB, 1 Spur, 6 oder 3 Durchläufe); eine Datei mit anderen Werten wird abgelehnt, bevor gerechnet wird. Ebenso geprüft werden seit 1.45.84 die Längen von Salz (8 bis 64 Byte) und IV (12 Byte), noch bevor etwas dekodiert wird, und alte PBKDF2-Sicherungen werden mit höchstens 600.000 Runden angenommen (mehr hat Chiffre nie geschrieben). Der Rechenkern prüft Salz und Passwortlänge (höchstens 4096 Byte) außerdem selbst, bevor er Speicher anlegt.

Seit 1.45.46 steckt in Chiffre kein selbst geschriebener Krypto-Code mehr: AES-GCM, SHA und PBKDF2 kommen aus Web Crypto, Argon2id aus der Referenzimplementierung. Die App als Ganzes hat kein Dritter geprüft.

**Grenzen der Schlüsselableitung.** Argon2id mit 64 MiB macht das Raten auf Grafikkarten deutlich teurer als PBKDF2, macht aber ein schwaches Passwort nicht stark. Dein Passwort entscheidet weiterhin. Empfohlen sind fünf bis sechs zufällige Wörter. Sicherungsdateien von vor 1.45.37 nutzen noch PBKDF2 und sind so leicht anzugreifen wie zuvor: ersetze sie durch neue Sicherungen.

### Testwert (Format 2, Argon2id)

Passwort `correct horse battery staple`, Salz-Bytes `00 01 02 … 0f`, IV-Bytes `a0 a1 … ab`, Argon2id mit 64 MiB, 3 Durchläufen, 1 Spur. Derselbe Klartext wie unten. Der abgeleitete Schlüssel (hex) ist:

```
0d1a3c6523c8f06e4e0af9c515aa5b5448cfebd6838f2d52c3d8b6ef8ddc3c2e
```

Der entstehende Tresor (zusätzliche beglaubigte Daten: `chiffre-vault-v2|argon2id|65536|3|1|AAECAwQFBgcICQoLDA0ODw==`) ist:

```json
{"v":2,"kdf":"argon2id","m":65536,"t":3,"p":1,"salt":"AAECAwQFBgcICQoLDA0ODw==","iv":"oKGio6Slpqeoqaqr","ct":"0Q36TRknoGQWv0axYZahDhJCwLeCXER9nNx2NEel0Tz4sKhGU/VZFM8LhK0OlYRNciRoFLCI+G3Ab/ZU9NA5QCNyO+44WtxseS2Q7l8g1VFTzhuhQZftYeGFl80lWl4NrUm0GA=="}
```

Dieser Wert wurde mit Pythons Paket `cryptography` erzeugt (`Argon2id` und `AESGCM`) und mit den eigenen Funktionen `keyFor` und `unseal` der App entschlüsselt; ändert man `m`, schlägt die Entschlüsselung fehl.

### Testwert (Format 1, PBKDF2)

Du kannst Format und Schlüsselableitung nachrechnen, ohne die App zu starten. Passwort `correct horse battery staple`, Salz-Bytes `00 01 02 … 0f`, IV-Bytes `a0 a1 … ab`, 600.000 Runden. Der Klartext ist:

```
[{"id":"n1","text":"Hallo Chiffre","created":1700000000000,"expires":1700600000000}]
```

Der abgeleitete Schlüssel (hex) ist:

```
ef177144eec9420cbc1093d2a8b344a92bc506d0d4ec9c028dd19f8324d8c1e6
```

Der daraus entstehende Tresor ist:

```json
{"v":1,"iter":600000,"salt":"AAECAwQFBgcICQoLDA0ODw==","iv":"oKGio6Slpqeoqaqr","ct":"8BWR6R8X/8pZGzCeJuFoy4x81RexfeXZNPJmgVdQR40347wM0DNBnjqeaIPoRxIY1qekOZ3sxOEVt2WJQ6l0c6T/IJdQLyW3C0fUeGO7Ke3K/qEI0Nt8tZTw3NqzE4oK2PPDYg=="}
```

Der Wert wurde mit dem Python-Paket `cryptography` erzeugt und mit den eigenen Funktionen `deriveKey` und `unseal` der App erfolgreich entschlüsselt. Zum Nachrechnen:

```python
import hashlib, json, base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

key = hashlib.pbkdf2_hmac("sha256", b"correct horse battery staple", bytes(range(16)), 600000, 32)
pt = b'[{"id":"n1","text":"Hallo Chiffre","created":1700000000000,"expires":1700600000000}]'
ct = AESGCM(key).encrypt(bytes(range(0xa0, 0xac)), pt, None)
print(key.hex()); print(base64.b64encode(ct).decode())
```

## 4. Entsperren per Fingerabdruck (optional)

- Standardmäßig aus. Schaltest du es ein, verschlüsselt Chiffre dein **Passwort** mit einem AES-256-GCM-Schlüssel im **Android Keystore** (Alias `chiffre_bio_v1`, bei den meisten Geräten in Sicherheits-Hardware). Das verschlüsselte Passwort und sein IV liegen in den privaten Einstellungen der App.
- Der Schlüssel verlangt bei jeder Benutzung eine Anmeldung mit **starker Biometrie** (Klasse 3) und wird **ungültig, sobald ein neuer Fingerabdruck hinzukommt**. Wer deine Geräte-PIN kennt und seinen eigenen Finger einträgt, kann ihn also nicht nutzen. Chiffre fragt dann wieder nach dem Passwort.
- Das Passwort funktioniert immer. Chiffre fragt außerdem in regelmäßigen Abständen danach (Voreinstellung alle 4 Wochen), damit du es nicht vergisst. Das ist eine Gedächtnisstütze und kein zusätzlicher Schutz.
- Ohne die Fingerabdruck-Funktion wird nichts gemerkt.
- Lässt Android den Schlüssel nicht benutzen, obwohl das Gerät entsperrt ist („User not authenticated“ schon beim Start), versucht Chiffre es nach 0,6 Sekunden still noch einmal. Bleibt es so, bittet Chiffre um das Passwort und richtet den Fingerabdruck danach neu ein, mit einer Abfrage und denselben Schlüssel-Einstellungen wie beim Einrichten von Hand (seit 1.45.84). Ist ein Code nach dem Fingerabdruck eingerichtet, geht das nicht von selbst, weil der Code fehlt; dann kommt ein Hinweis. Vorher wird nichts gelöscht.
- Seit 1.45.87 bleibt nur dein eigenes Abbrechen der Fingerabdruck-Abfrage ohne Meldung. Die automatische Abfrage beim Öffnen startet erst, wenn Chiffre wirklich im Vordergrund ist und das Fenster den Fokus hat; vorher lehnte Android das Fenster manchmal ab oder antwortete gar nicht. Bricht Android eine Abfrage selbst ab, während Chiffre zu sehen ist, versucht Chiffre es einmal still neu und zeigt danach einen Hinweis mit Fehlercode. Eine Abfrage, auf die Android nie antwortet, blockiert den Knopf „Mit Fingerabdruck entsperren“ nicht mehr: Nach zwei Sekunden gilt sie als hängend und wird beendet. Beim Verlassen der App wird eine offene Abfrage beendet. Die Schritte stehen in der Diagnose (nur im Arbeitsspeicher, ohne Passwort und Notizinhalt). An Schlüssel und gemerktem Passwort ändert sich dadurch nichts.
- Jede Fingerabdruck-Abfrage hat eine Kennung, jedes Einrichten eine eigene Nummer. Verspätete Rückmeldungen von Android, die zu einem abgelösten oder beim Verlassen der App beendeten Vorgang gehören, übergeben nie das gemerkte Passwort an die Seite (die Bytes werden gelöscht), speichern und löschen beim Einrichten nichts und frischen die Seite höchstens still auf, wenn gerade nichts anderes läuft. Ausschalten und Zerstörungscode machen laufende Einrichtungen ungültig.
- **Nicht geschützt:** Wer deinen Finger auf den Sensor zwingen kann. Schalte die Funktion ab oder sperre die App vorher, wenn das zu deinem Risiko gehört.
- Die Sicherheit dieser Funktion hängt am Gerät. Ohne Sicherheits-Hardware schützt der Keystore weniger.

## 4a. Ohne Passwort (optional, nur in der Android-App)

- Beim Einrichten oder später unter Sicherheit wählbar. Chiffre öffnet sich dann ohne Abfrage.
- Der Tresor bleibt unverändert verschlüsselt (Argon2id, AES-256-GCM). Als Passwort dient ein Zufallswert aus 32 Byte (`crypto.getRandomValues`), den niemand kennt. Er liegt mit einem AES-256-GCM-Schlüssel im **Android Keystore** verschlüsselt (Alias `chiffre_nolock`, ohne Anmeldung nutzbar) in den privaten Einstellungen der App.
- **Geschützt:** Wer die Dateien der App ausliest (Kopie des Speichers, Sicherung des Geräts), kann ohne den Keystore dieses Geräts nichts entschlüsseln. Chiffre ist außerdem von der Cloud-Sicherung und der Übertragung auf ein neues Gerät ausgenommen.
- **Nicht geschützt:** Wer dein **entsperrtes Handy** in der Hand hat, kann die Notizen lesen. Gegen diesen Fall hilft nur ein Passwort.
- Was ein Passwort voraussetzt, ist in diesem Modus aus: Sperre, Fingerabdruck, Code nach dem Fingerabdruck, Zerstörungscode, Löschen nach Fehlversuchen.
- **Sicherungen** werden mit einem eigenen **Sicherungspasswort** verschlüsselt, das du festlegst (eigener Salt, Argon2id wie der Tresor). Es liegt ebenfalls im Keystore, damit der Sicherungsordner ohne Abfrage schreiben kann. Ohne Sicherungspasswort gibt es keine Sicherung, denn eine mit dem Zufallswert verschlüsselte Sicherung wäre auf einem anderen Gerät unbrauchbar.
- Der Wechsel zurück zu einem Passwort verschlüsselt Notizen und Bilder neu und löscht beide Einträge im Keystore. Der Wechsel zu „ohne Passwort“ verlangt das aktuelle Passwort.
- „Tresor löschen“ steht in diesem Modus unter Sicherheit > Ohne Passwort (mit Bestätigung durch das Wort LÖSCHEN). Es löscht Notizen, Bilder und beide Einträge im Keystore, danach beginnt Chiffre wie beim ersten Start.

## 5. Schutz zur Laufzeit in der Android-App

- `FLAG_SECURE`: Screenshots, Bildschirmaufnahmen und die Vorschau in der App-Übersicht sind gesperrt.
- `allowBackup="false"` und `dataExtractionRules`, die alles ausschließen: keine Android-Cloud-Sicherung, keine ADB-Sicherung und ab Android 12 auch keine Übertragung von Gerät zu Gerät (`allowBackup` allein verhindert diese Übertragung seit Android 12 nicht; behoben in 1.45.42).
- Automatische Sperre beim Verlassen: sofort, nach 1 Minute (Standard) oder nach 5 Minuten. Beim Sperren werden der Schlüssel und die entschlüsselten Notizen und Bilder aus dem Arbeitsspeicher entfernt. Seit 1.45.76 werden Vorgänge, die in diesem Moment noch laufen (Hinzufügen aus einer Sicherung, Speichern einer neuen Notiz, Löschen mehrerer Notizen, Einlesen von Fotos oder PDF-Seiten), verworfen und legen nichts Entschlüsseltes zurück in den Speicher.
- Optional: Tresor nach 5, 10 oder 20 falschen Passwörtern in Folge löschen (standardmäßig aus). Das ist kein forensisches Löschen.
- Beim Kopieren wird die Zwischenablage als vertraulich markiert (ab Android 13) und nach 30 Sekunden geleert, außer du hast zwischendurch etwas anderes kopiert. Seit 1.45.87 gilt das auch für Kopieren und Ausschneiden über das Markieren-Menü von Android. Aus Passwortfeldern kopiert Chiffre nie.
- Tastatur-Inkognito (seit 1.45.87): Chiffre bittet die Tastatur bei jedem Textfeld, nichts zu lernen (`IME_FLAG_NO_PERSONALIZED_LEARNING`). Wörter aus Notizen landen so nicht im Wörterbuch der Tastatur und tauchen nicht als Vorschlag in anderen Apps auf. Das ist eine Bitte, die Gboard, die AOSP-Tastatur und die meisten anderen befolgen; erzwingen lässt sie sich nicht. Gegen eine bösartige Tastatur hilft das nicht (siehe Abschnitt 1).
- WebView: kein Zugriff auf Dateien (`setAllowFileAccess(false)`) und seit 1.45.87 auch keiner auf `content://`-Adressen (`setAllowContentAccess(false)`). Ausgewählte Bilder, Fotos und PDF-Seiten gibt die Hülle über die Dateiauswahl weiter, geteilte Bilder als Daten. Die Seite selbst kommt unter der virtuellen Adresse `https://chiffre.invalid/` aus den Assets der App (dieselbe Wirkung wie `WebViewAssetLoader`, ohne zusätzliche Bibliothek); alles andere blockiert die Hülle. `setSaveFormData` wirkt seit Android 8 nicht mehr, und Chiffre setzt Android 8 voraus.
- Benachrichtigungen enthalten nie Notiztext.
- Berechtigungen: Benachrichtigungen, genaue Alarme (für Erinnerungen), Start beim Hochfahren (um Alarme neu zu setzen), Biometrie. Kein Internet, keine Kamera, keine Speicherberechtigung.
- Argon2id prüft sich beim Start mit einem Testwert selbst. Schlägt das fehl, legt Chiffre keinen neuen Tresor, kein neues Passwort und keine Sicherung mit dem schwächeren PBKDF2 an, sondern meldet das (seit 1.45.58). Ältere Tresore im Format 1 lassen sich weiter öffnen.
- Schlüssel im Android-Keystore: Unter Sicherheit zeigt Chiffre an, wo der Schlüssel für Fingerabdruck oder „ohne Passwort“ tatsächlich liegt (StrongBox, TEE oder nur Software), so wie das Gerät es meldet. Neue Schlüssel für „ohne Passwort“ werden, wenn möglich, in StrongBox angelegt, sonst im TEE.

## 6. Was unverschlüsselt liegt

Das solltest du wissen. Es enthält Zeiten und Einstellungen, nie Notiztext, Passwörter oder Schlüssel:

- Ablauf-, Vorwarn- und Erinnerungszeiten der Notizen (damit Android den Alarm auch bei gesperrter App auslösen kann). Dieser Speicher bleibt leer, wenn du weder Erinnerungen noch Ablauf-Benachrichtigungen nutzt.
- Der Zeitpunkt der letzten Passworteingabe und der letzten Sicherung.
- Geteilter Text aus anderen Apps liegt nur im Arbeitsspeicher der App, bis du entsperrst und speicherst. Er wird nie unverschlüsselt abgelegt; wird die App vorher beendet, ist er weg. Wie geteilte Bilder wird er nach zehn Minuten verworfen, wenn ihn niemand abholt, und ebenso beim Löschen des Tresors (seit 1.45.84). Nach dem Übernehmen entfernt Chiffre Text und Dateiverweise auch aus dem Teilen-Auftrag von Android, und baut Android die App neu auf (etwa nach dem Wechsel auf dunkel) oder startet sie aus den zuletzt benutzten Apps, wird ein altes Teilen nicht noch einmal übernommen (seit 1.45.85).
- Die Symbole für Etiketten liegen mit dem Tresorschlüssel verschlüsselt (AES-256-GCM) im Speicher der App. Sie sind nicht Teil der Sicherung.
- Die Liste der eigenen Notizfarben (nur Farbwerte) liegt ebenso mit dem Tresorschlüssel verschlüsselt im Speicher der App und ist nicht Teil der Sicherung. Jede Notiz trägt ihre Farbe selbst im Tresor, deshalb kommen verwendete Farben mit der Sicherung mit.
- Für Knöpfe in der Erinnerungsmeldung („In 15 Min.“, „Morgen früh“, „Erledigt“): die Zeitpunkte der gerade gemeldeten Erinnerungen und, bis zum nächsten Öffnen, Paare „alter Termin → neuer Zeitpunkt“. Keine Texte, keine Kennungen der Notizen.
- Für den Morgen-Überblick: an/aus, Uhrzeit und gewählte Wochentage. Gezählt wird aus den Zeitpunkten oben, der Tresor bleibt zu; die Meldung zeigt nur Zahlen.
- Einstellungen wie Design, Sprache, Sperrzeit und Sortierung.
- Die ungefähre Größe des Tresors sowie Anzahl und ungefähre Größe der gespeicherten Bilder (Schlüssel und Größen in IndexedDB sind sichtbar, der Bildinhalt nicht).
- Ob ein Code nach dem Fingerabdruck oder ein Zerstörungscode (Panikcode) eingerichtet ist. Der Zerstörungscode liegt nur als gesalzener PBKDF2-Hash vor, aber ein Code aus 4 bis 8 Ziffern lässt sich offline erraten, wenn jemand die App-Daten hat.

Nur auf ausdrücklichen Wunsch verlässt etwas die App unverschlüsselt: Der Klartext-Export (Erweitert) schreibt alle Notizen, außer Bildern, Zeichnungen und Lese-und-weg-Notizen, in eine Markdown-Datei an einem Ort deiner Wahl. Er verlangt Passwort und Bestätigung und zählt nicht als Sicherung. Wo du die Datei ablegst, kann jeder sie lesen, der dort Zugriff hat.

## 7. Bekannte Grenzen

- Keine unabhängige Prüfung. Befunde aus eigenen und fremden Prüfungen stehen in [SECURITY-REVIEW.de.md](SECURITY-REVIEW.de.md); die automatischen Prüfungen liegen in [tests/](../tests/README.md).
- Offline raten: Wer die Tresordatei bekommt (Geräteabbild, Sicherungsdatei, Sicherungsordner), kann Passwörter unbegrenzt ausprobieren. Argon2id macht jeden Versuch teuer (64 MiB Speicher), aber ein kurzes oder gängiges Passwort fällt trotzdem. Sicherungen von vor 1.45.37 nutzen PBKDF2 und sind viel billiger anzugreifen. Das Passwort entscheidet. „Löschen nach falschen Passwörtern“ und die Sperrzähler wirken nur am Handy selbst und bremsen niemanden, der an einer Kopie arbeitet.
- Der Code nach dem Fingerabdruck (4 bis 8 Ziffern) und der Zerstörungscode schützen gegen jemanden, der dich zur Benutzung der App zwingt. Gegen einen Angreifer, der die durch den Keystore geschützten Daten herausholen kann, schützen sie nicht, denn 4 bis 8 Ziffern sind offline schnell erraten.
- Der Tresor hat keine Frischeprüfung: Wer in den Speicher schreiben kann, kann eine ältere Kopie des Tresors zurücklegen. Im älteren Format 1 sind die Kopfwerte (`iter`, `salt`, `iv`) nicht beglaubigt, ihre Änderung lässt die Entschlüsselung aber nur fehlschlagen. Im Format 2 sind sie beglaubigt (siehe oben).
- Auf einem gerooteten oder befallenen Gerät und bei entsperrter App kann Schadsoftware lesen, was du lesen kannst.
- JavaScript-Zeichenketten lassen sich nicht zuverlässig aus dem Speicher löschen. Der Schlüssel ist ein nicht exportierbarer `CryptoKey`, die entschlüsselten Notizen liegen aber im Arbeitsspeicher, solange die App entsperrt ist.
- Tresor löschen (von Hand, nach Fehlversuchen oder per Zerstörungscode) entfernt zuerst den Tresor, dann die Einträge im Keystore, alle Erinnerungszeitpunkte samt geschlummerten Erinnerungen und offenen Meldungen, noch nicht eingelesene Kamerafotos, die Bilder und die Einstellungen. Bricht die App mittendrin ab, ist der Tresor schon weg; übrig gebliebene Bilder sind ohne ihn nicht mehr zu entschlüsseln. Ein Speichervorgang, der vor dem Löschen begann, schreibt danach nichts mehr. Auch das ist kein forensisches Löschen (siehe nächster Punkt), und Sicherungsdateien außerhalb der App bleiben bestehen.
- Wiederherstellen entschlüsselt und prüft die ganze Sicherung samt Bildern, bevor etwas verändert wird. Seit 1.45.76 werden die Bilder zuerst unter neuen Kennungen neben den vorhandenen abgelegt; klappt das nicht vollständig (etwa zu wenig Speicher), wird alles Neue wieder entfernt und der bisherige Tresor bleibt samt Bildern unberührt. Erst dann wird der neue Tresor in einem einzigen Schritt geschrieben, die alten Bilder werden danach entfernt. Wird die App vor diesem Schritt beendet, ist der alte Stand vollständig, danach der neue; übrig gebliebene Bilddatensätze entfernt die regelmäßige Aufräumung. Während der Wiederherstellung brauchen die Bilder kurz doppelt so viel Platz. Nicht lesbare Bilder der Sicherung meldet Chiffre.
- Jede Notiz hat eine eigene Kennung und jedes Bild gehört zu genau einer Notiz. Enthält eine (präparierte) Sicherung doppelte Kennungen, bekommt die spätere Notiz eine neue, ihr Inhalt bleibt; Bilder, die schon eine andere Notiz benutzt, fallen bei ihr weg. Eine Sicherung mit mehr als 20.000 Notizen wird nicht übernommen, ebenso nichts, was zusammen mit den vorhandenen Notizen darüber läge (seit 1.45.84). Der eigene Tresor wird deshalb nie abgelehnt.
- Eingefügter Sicherungstext hat dieselbe Grenze wie eine Sicherungsdatei (48 MB) und wird vorher geprüft (seit 1.45.84).
- Der Sicherungsordner ersetzt die Sicherung so, dass dort zu jedem Zeitpunkt eine vollständige liegt (seit 1.45.84): Die neue Sicherung wird zuerst komplett als Sicherheitskopie geschrieben und geprüft, dann wird die eigentliche Datei überschrieben und geprüft, erst danach wird die Kopie gelöscht. Geprüft wird jede geschriebene Datei, indem Chiffre sie vollständig zurückliest und Byte für Byte vergleicht, gleich welche Größe der Speicherort meldet. Umbenennen ist dafür nicht nötig. Eine vorhandene Datei wird nie gelöscht oder überschrieben, bevor der ganze Austausch geklappt hat; Kopien früherer, gescheiterter Läufe verschwinden erst nach einem erfolgreichen. Schlägt etwas fehl, meldet Chiffre einen Fehler, und die Sicherheitskopie bleibt als vollständige Sicherung liegen.
- Bilder in Sicherungen (seit 1.45.85): Liefert der Speicher ein vorhandenes Bild nicht (Lesefehler), wird die Sicherung nicht verwendet: „Als Datei sichern“ speichert nichts und meldet das, der Sicherungsordner schreibt nichts, meldet einen Fehler und versucht es beim nächsten Mal erneut. Bilder, die es nicht mehr gibt, fehlen ohne Meldung; dort fehlt nichts, was noch da wäre. Ein beschädigtes Bild (Eintrag unvollständig, oder ohne Passwort: Prüfsumme stimmt nicht) fehlt in der Sicherung, alles andere wird gesichert, und die Sicherung ist als unvollständig gekennzeichnet: Die Datei heißt dann `…-unvollstaendig.json` und Chiffre nennt die betroffene Notiz; beim Sicherungsordner steht ein Hinweis oben und in den Einstellungen, bis das Bild entfernt ist, und eine unvollständige Sicherung gilt nie als „schon gesichert“. Abbrechen würde das Bild nicht retten, aber jede weitere Sicherung verhindern. Gemerkt werden dafür nur Bild-Kennungen, nie Notiztitel.
- Zwei Zeitpunkte (seit 1.45.85): Chiffre merkt sich die letzte vollständige Sicherung und getrennt davon die letzte unvollständige. Eine unvollständige Sicherung überschreibt die letzte vollständige nie; die Anzeige nennt beide („Letzte Sicherung: …, unvollständig. … Letzte vollständige Sicherung: …“). Wird die Erinnerung fällig, solange ein beschädigtes Bild bekannt ist, sagt sie, welches Bild zu entfernen ist, statt erneut zum Sichern aufzufordern. Die erste vollständige Sicherung danach setzt alles zurück. „Text kopieren“ kopiert die verschlüsselte Sicherung ohne Bilder: Sie zählt nur dann als vollständige Sicherung, wenn keine Notiz Bilder hat; sonst bleibt der Sicherungsstatus unverändert, und Chiffre weist darauf hin, dass Bilder nur in der Datei sind.
- Bilddatensätze gelten nur mit bekanntem Formatkennzeichen als gültig: an Kennung und Art gebunden (`a: 1`) oder älteres Format ohne Kennzeichen. Jeder andere Wert gilt als beschädigt, beim Öffnen, beim Passwortwechsel, in beiden Sicherungsarten und beim Wiederherstellen gleich (seit 1.45.85).
- Grenze bei Sicherungen mit Passwort: Die Bilder werden so kopiert, wie sie verschlüsselt im Speicher liegen. Das geht ohne Schlüssel, deshalb kann die Sicherung beim Sperren laufen. Geprüft wird dabei nur der Aufbau (Vorschau und großes Bild mit IV und Prüfsumme vorhanden), nicht ob der verschlüsselte Inhalt unversehrt ist; ein Bild mit beschädigtem Inhalt wird unverändert mitkopiert und fällt erst beim Öffnen oder Wiederherstellen auf. Ohne Passwort wird jedes Bild für die Sicherung entschlüsselt und dabei vollständig geprüft.
- Die Ordner-Sicherung wartet laufende Speichervorgänge ab und nimmt Tresor und die Kennung „schon gesichert“ vom selben Stand (seit 1.45.85). Gesetzt wird die Kennung nur, wenn die Sicherung vollständig ist und geschrieben und zurückgelesen wurde; jeder Fehler und jede unvollständige Sicherung löscht sie, damit der nächste Versuch nicht ausfällt, auch wenn bei vollem Speicher die Warnung nicht gespeichert werden konnte.
- „Als Datei sichern“ (seit 1.45.86): Baut Android Chiffre neu auf, während der Speichern-Dialog offen ist (etwa beim Wechsel auf dunkel oder bei knappem Speicher), ist der Inhalt im Arbeitsspeicher verloren. Chiffre entfernt dann die gerade angelegte leere Datei, meldet „Speichern unterbrochen“ und vermerkt keine Sicherung. Eine vorhandene Datei mit Inhalt, die im Dialog gewählt wurde, wird dabei nie gelöscht. Der Inhalt wird bewusst nicht zwischengespeichert, weil ein Klartext-Export sonst unverschlüsselt im App-Speicher läge.
- Im Android-Teil stehen alle Methoden, die Erinnerungszeitpunkte, geschlummerte Erinnerungen, den Meldungsstand oder Alarme lesen und schreiben, unter einer gemeinsamen Sperre (seit 1.45.86). Die Web-App und die Knöpfe der Meldung laufen auf verschiedenen Threads; vorher konnte etwa ein gerade per Knopf vorgemerktes Schlummern verloren gehen.
- Das Löschen nach Ablauf ist kein forensisches Löschen: Flash-Speicher kann alte Blöcke behalten, und ältere Sicherungsdateien enthalten gelöschte Notizen weiter.
- Das automatische Löschen geschieht erst beim nächsten Entsperren, denn nur dann kann Chiffre die Notizen lesen.
- Das Passwort lässt sich nicht zurücksetzen. Wer es vergisst, kommt nicht mehr an die Notizen. Lege Sicherungen an.

## 8. Einen Build prüfen

Chiffre soll sich von jedem gegen den Quellcode prüfen lassen. Stand: **reproduzierbar**. Für 1.45.41 und 1.45.43 ergab ein frischer Clone des Tags, gebaut unter macOS ohne Signaturschlüssel, eine APK, deren Inhalt Byte für Byte mit der GitHub-Veröffentlichung übereinstimmt (Signatur ausgenommen). Spätere Versionen prüfst du am besten selbst mit den Schritten unten.

1. Den Release-Tag (`v<Version>`) in einem sauberen Ordner auschecken und bauen (`./gradlew assembleRelease`, siehe [docs/RELEASE.md](RELEASE.md)).
2. Deine APK mit der aus dem GitHub-Release vergleichen: `tools/compare-apks.sh`. Das Skript ignoriert die Signatur (`META-INF`) und vergleicht alles andere Byte für Byte.
3. Das Signaturzertifikat der Release-APK mit `apksigner verify --print-certs` prüfen. Der SHA-256-Fingerabdruck steht in der [README](../README.md).

Unterschiede, die nicht von der Signatur kommen, sind ein Fehler im Build-Aufbau. Bitte melde sie.
