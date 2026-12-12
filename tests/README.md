# Tests

*Deutsch weiter unten.*

Chiffre comes with an automated test suite of more than 1900 checks. It runs before every release. It loads the real app (`app/src/main/assets/index.html` with `app.js`) in Chromium and uses it like a person would: setting up a vault, writing and editing notes, locking and unlocking, wrong passwords, wipe after failed attempts, backups and restore, images, reminders, links, settings, both themes, German and English. A smaller part checks the Android sources (manifest, permissions, Java code) for agreed rules, for example that the app has no internet permission.

The tests only use a small server on `127.0.0.1`. Nothing goes to the network, and no real data is touched.

## Running the tests

You need Python 3 and Playwright:

```
python3 -m pip install playwright
python3 -m playwright install chromium
```

Then, from the project folder:

```
bash tests/run.sh
```

A full run takes about 15 to 20 minutes. At the end it prints the number of passed checks and lists any failures; the full log is kept in a temporary file. The exit code is 0 if everything passed.

The port of the local server can be changed with `CHIFFRE_TEST_PORT=8800 bash tests/run.sh`.

The limits for files shared from other apps (`ShareLimits.java`), the replacement of the backup in the backup folder (`BackupSwap.java`, with injected faults) and the rules for fingerprint prompts (`BioGate.java`) also have plain Java tests that need no Android: `bash tests/java/run.sh` (a JDK is enough). The full run starts it automatically if `javac` is installed.

## What the tests do not cover

The tests run the web part of the app in a desktop Chromium. Android itself (the system keystore, fingerprint, notifications, the backup folder) is replaced by a small stand-in, so those parts are checked on a real phone before each release. The tests are not a security audit; findings from reviews are listed in [docs/SECURITY-REVIEW.md](../docs/SECURITY-REVIEW.md).

---

# Tests (Deutsch)

Chiffre hat eine automatische Prüfsammlung mit über 1900 Prüfungen. Sie läuft vor jeder Veröffentlichung. Sie lädt die echte App (`app/src/main/assets/index.html` mit `app.js`) in Chromium und bedient sie wie ein Mensch: Tresor einrichten, Notizen schreiben und bearbeiten, sperren und entsperren, falsche Passwörter, Löschen nach Fehlversuchen, Sicherung und Wiederherstellen, Bilder, Erinnerungen, Verweise, Einstellungen, helles und dunkles Design, Deutsch und Englisch. Ein kleinerer Teil prüft die Android-Quellen (Manifest, Berechtigungen, Java-Code) auf feste Regeln, zum Beispiel dass die App keine Internet-Berechtigung hat.

Die Tests nutzen nur einen kleinen Server auf `127.0.0.1`. Nichts geht ins Netz, echte Daten werden nicht angefasst.

## Tests starten

Nötig sind Python 3 und Playwright:

```
python3 -m pip install playwright
python3 -m playwright install chromium
```

Dann im Projektordner:

```
bash tests/run.sh
```

Ein vollständiger Durchlauf dauert etwa 15 bis 20 Minuten. Am Ende stehen die Zahl der bestandenen Prüfungen und gegebenenfalls die Fehler; das ganze Protokoll liegt in einer temporären Datei. Der Rückgabewert ist 0, wenn alles bestanden ist.

Den Port des lokalen Servers ändert `CHIFFRE_TEST_PORT=8800 bash tests/run.sh`.

Die Grenzen für Dateien, die andere Apps teilen (`ShareLimits.java`), der Austausch der Sicherung im Sicherungsordner (`BackupSwap.java`, mit eingestreuten Fehlern) und die Regeln für Fingerabdruck-Abfragen (`BioGate.java`) haben zusätzlich reine Java-Tests, die ohne Android auskommen: `bash tests/java/run.sh` (ein JDK genügt). Der vollständige Lauf startet ihn selbst, wenn `javac` installiert ist.

## Was die Tests nicht abdecken

Die Tests führen den Web-Teil der App in einem Desktop-Chromium aus. Android selbst (Schlüsselspeicher, Fingerabdruck, Benachrichtigungen, Sicherungsordner) wird durch einen kleinen Platzhalter ersetzt; diese Teile werden vor jeder Veröffentlichung auf einem echten Handy geprüft. Die Tests sind kein Sicherheits-Audit; Befunde aus Prüfungen stehen in [docs/SECURITY-REVIEW.de.md](../docs/SECURITY-REVIEW.de.md).
