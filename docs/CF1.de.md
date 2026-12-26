# CF1: eine Notiz als verschlüsselter QR-Code

*English: [CF1.md](CF1.md)*

CF1 ist das Austauschformat für eine einzelne Notiz, gedacht für einen QR-Code: von Gerät zu Gerät, auf Papier, ohne Netz, ohne Bluetooth und ohne Dienst dazwischen. Der Inhalt ist mit einer Passphrase aus fünf zufälligen Wörtern verschlüsselt. Den Aufbau hat das EU-Impfzertifikat (`HC1:`) angeregt. Anders als dieses ist CF1 verschlüsselt, aber nicht signiert (siehe „Grenzen“).

Seit 1.47.0, im Funktionsumfang Erweitert: Teilen über „Mehr“ in einer offenen Notiz, Öffnen über „Hinzufügen“ auf der Schreiben-Seite oder indem man einen Code an Chiffre teilt. Chiffre braucht dafür keine Kamera-Berechtigung: Den QR-Code liest die Kamera-App (bei GrapheneOS die eingebaute), ihr Text kommt über Einfügen oder Teilen herein.

## Code

```
CF1:<Base45(Nutzdaten)>
```

- Präfix `CF1:`, danach Base45 nach RFC 9285. Alle Zeichen liegen im QR-Alphanumerik-Modus. Das ist gegenüber Base64 im Byte-Modus rund ein Viertel kleiner.
- QR-Fehlerkorrektur: Stufe M.
- Base45 wird streng gelesen: nur die 45 Zeichen, keine Länge mit Rest 1 bei Division durch 3, kein Dreierblock über 65535 und kein Zweierblock über 255. Leerraum am Anfang und Ende wird entfernt, im Code nicht.

## Nutzdaten

| Bytes | Inhalt |
|---|---|
| 0 | Version, `0x01` |
| 1 | KDF-Preset, `0x01` |
| 2–17 | Salt, 16 zufällige Bytes |
| 18–29 | Nonce, 12 zufällige Bytes |
| ab 30 | Chiffrat, AES-256-GCM, mit 16-Byte-Tag am Ende |

- Die 30 Kopf-Bytes (0–29) sind die AAD. Version, Preset, Salt und Nonce lassen sich also nicht unbemerkt ändern. Salt und Nonce sind ohnehin an Schlüssel und Entschlüsselung gebunden.
- Salt und Nonce kommen bei jedem Erzeugen neu aus `crypto.getRandomValues`.
- Andere Versionen und Presets werden abgelehnt, bevor irgendetwas gerechnet wird.
- Fester Aufschlag: 46 Bytes (30 Kopf, 16 Tag).

## KDF-Preset 0x01

Argon2id, 64 MiB Speicher (m = 65536 KiB), 6 Durchläufe, 1 Thread, 32 Bytes Ausgabe. Das sind genau die Werte, mit denen Chiffre einen Tresor schützt. CF1 nutzt dieselbe Argon2-Referenzimplementierung (WebAssembly, im eigenen Thread) und dieselbe Funktion `argonKey`. An der vorhandenen Kryptografie ist nichts geändert.

## Passphrase

- Fünf Wörter, kryptografisch zufällig gezogen aus derselben Liste wie der Passphrase-Vorschlag beim Einrichten. Beide Listen (Deutsch und Englisch) haben genau 2048 Wörter, also 11 Bit je Wort und rund 55 Bit für fünf Wörter. Ein paar Wörter werden beim Ziehen übersprungen, das kostet weniger als 0,02 Bit.
- Normalform für die Schlüsselableitung: Unicode NFC, kleingeschrieben, die Wörter durch genau ein Leerzeichen getrennt, ohne Leerzeichen am Anfang und Ende. Diese Bytes (UTF-8) gehen in Argon2id.
- Beim Eingeben gelten Leerzeichen, Tabulatoren, Zeilenumbrüche, Binde- und Gedankenstriche, Unterstriche, Punkte, Kommas und Semikolons als Trenner. Groß und klein ist egal.
- Es müssen genau fünf Wörter aus einer der beiden Listen sein. Sonst wird nicht gerechnet. Frei gewählte Passphrasen gibt es nicht.

## Klartext

```
[Flags] [Rumpf]
Flags:  Bit 0 = Rumpf ist deflate-raw-komprimiert, Bit 1 = Titel vorhanden, andere Bits müssen 0 sein
Rumpf:  [Titellänge UInt16 big-endian][Titel UTF-8]   nur mit Bit 1, Länge 1 bis 1000 Bytes
        [Text UTF-8]                                  der Rest
```

- Komprimiert wird der ganze Rumpf mit `deflate-raw`, und nur, wenn er dadurch wirklich kleiner wird. Kurze Notizen bleiben deshalb meist unkomprimiert.
- Text und Titel werden als strenges UTF-8 gelesen. Ungültige Bytes und halbe Ersatzzeichen führen zur Ablehnung. Ein BOM am Anfang bleibt Teil des Textes.
- Titel und Text zusammen leer oder nur Leerraum: abgelehnt.
- Übertragen werden nur Titel und Text. Ablauf, Farbe, Erinnerung und Bilder kommen nicht mit. Die neue Notiz bekommt die üblichen Voreinstellungen.

## Grenzen

| Was | Grenze |
|---|---|
| Nutzdaten beim Erzeugen | Standard 800 Bytes, auf Wunsch bis 1.200 |
| Nutzdaten beim Einlesen | höchstens 1.200 Bytes (Code höchstens 1.804 Zeichen) |
| Rumpf nach dem Entpacken | höchstens 16.384 Bytes; das Entpacken bricht ab, sobald mehr entsteht |
| Titel | höchstens 1.000 Bytes |

800 Bytes Nutzdaten ergeben 1.204 Zeichen, nach der Kapazitätstabelle der QR-Norm etwa Version 23 (Stufe M). 1.200 Bytes ergeben 1.804 Zeichen, etwa Version 29. Das ist deutlich dichter als ein Impfzertifikat. Wie gut sich solche Codes vom Bildschirm und von Papier lesen lassen, wird mit der Oberfläche auf echten Geräten geprüft. Wird die Grenze beim Erzeugen überschritten, meldet Chiffre das mit Größe und Grenze, bevor Argon2 rechnet.

## Reihenfolge beim Einlesen

1. Präfix `CF1:` und Länge des Codes prüfen.
2. Base45 streng lesen, Länge der Nutzdaten prüfen (mindestens 47, höchstens 1.200 Bytes).
3. Version und KDF-Preset prüfen.
4. Passphrase in Normalform bringen und prüfen (genau fünf bekannte Wörter).
5. Schlüssel ableiten (Argon2id), entschlüsseln mit AES-256-GCM und dem Kopf als AAD. Schlägt das fehl, ist die Meldung immer dieselbe, ob die Passphrase falsch oder der Code verändert ist.
6. Flags, Titellänge, Kompression (mit Obergrenze) und UTF-8 prüfen.
7. Erst dann gibt es Titel und Text. Es wird nie ein Teil einer Notiz übernommen.

Fehler tragen einen Code (`e.cf1`): `kein-cf1`, `base45`, `zu-kurz`, `zu-gross`, `version`, `kdf`, `passphrase`, `entschluesseln`, `rahmen`, `utf8`, `kompression`, `kompression-fehlt`, `leer`. Weder Passphrase noch Inhalt landen im Diagnoseprotokoll. Der entschlüsselte Klartext wird nach dem Lesen mit Nullen überschrieben (soweit JavaScript das zulässt: Zeichenketten lassen sich nicht löschen).

## Grenzen der Sicherheit

- **Nicht signiert.** Wer die Passphrase kennt, kann einen gültigen Code bauen. CF1 belegt also, dass der Absender die Passphrase kennt, nicht, wer er ist. Eine Signatur hülfe erst, wenn Chiffre öffentliche Schlüssel von Kontakten kennt und diese einmal verglichen wurden.
- **Die Länge ist sichtbar.** Die Größe des Codes verrät ungefähr, wie lang die Notiz ist (nach der Kompression). Aufgefüllt wird nicht, weil jedes Byte den QR-Code dichter macht.
- **Der Schutz hängt am getrennten Weg.** Code und Passphrase sollten nicht zusammen reisen: etwa der Code auf Papier und die Passphrase im Kopf, oder der Code als Bild und die Wörter mündlich. Wer beides sieht oder hört, kann die Notiz lesen.
- 55 Bit mit Argon2id (64 MiB, 6 Durchläufe) machen Durchprobieren sehr teuer. Für Inhalte, die jahrzehntelang geheim bleiben müssen, ist ein QR-Code mit fünf Wörtern trotzdem nicht gedacht.

## Dateien und Prüfung

- `app/src/main/assets/cf1.js`: Format ohne Kryptografie (Base45, Kopf, Rahmen, Kompression mit Obergrenze, Passphrase-Normalform).
- `app/src/main/assets/app.js`, Abschnitt „CF1“: `cf1Export`, `cf1Open`, `cf1Phrase` und `cf1Seal` (nur für Testvektoren).
- `app/src/main/assets/qr.js`: QR-Erzeuger nur für diese Codes (Alphanumerik, Stufe M, Versionen 1 bis 40), ohne Abhängigkeiten. Jedes Bild wird in den Tests mit einem unabhängigen Leser (OpenCV) gelesen.
- `tools/cf1-vector.py`: unabhängiger Nachbau in Python (python-cryptography für Argon2id und AES-GCM, zlib, eigenes Base45). Er erzeugt die festen Testvektoren und öffnet Codes der App.
- `tests/test_chiffre.py`, Abschnitt „1.47.0: CF1“, 26 Prüfungen:
  - Base45 nach den Beispielen aus RFC 9285 und streng gelesen; Hin und zurück für alle Längen bis 1.201 Bytes.
  - Die App erzeugt Byte für Byte dieselben Codes wie der Python-Nachbau und öffnet dessen Codes, auch komprimierte. Der Python-Nachbau öffnet komprimierte Codes der App.
  - Unicode (Umlaute, Emoji, Zeichen außerhalb der Grundebene), Titel, Kompression, neue Zufallswerte bei jedem Erzeugen.
  - Abgelehnt werden: falsche, unvollständige oder fremde Passphrase; jedes veränderte Byte in Salt, Nonce, Chiffrat und Tag; gekürzter Code; unbekannte Version oder unbekanntes Preset; fremdes Präfix; kaputtes Base45; zu kurze und zu große Daten; unbekannte Flags; falsche Titellänge; ungültiges UTF-8; kaputte, abgeschnittene oder überlange Kompressionsdaten; eine Entpack-Bombe (1 MB aus 1.033 Bytes); leere Notizen. Bombe, kaputtes UTF-8 und fremde Flags auch durch die ganze Kette, also echt verschlüsselt.
  - Nichts davon im Diagnoseprotokoll.
