# Wortlisten für den Passphrase-Vorschlag

Chiffre schlägt beim Einrichten eines Tresors auf Wunsch eine Passphrase aus fünf zufälligen Wörtern vor. Die Wörter stammen aus diesen beiden Listen mit je genau 2048 Einträgen (11 Bit pro Wort). Die Listen liegen hier unverändert; in `app/src/main/assets/app.js` stehen sie als `WORDS_DE` und `WORDS_EN`.

| Datei | Quelle | Lizenz | SHA-256 |
|---|---|---|---|
| `de-2048-v1.txt` | [dys2p/wordlists-de](https://github.com/dys2p/wordlists-de), Commit `6ef31b9aefb8735a7b066592393d12843ec502cd` | CC0, Unlicense oder BSD-3 (frei wählbar, siehe `LICENSE-de-2048.txt`) | `7965dc8c6b413ccb635d3021043365e18df0367bf5413a50a069a98addfe4e1d` |
| `en-bip39-english.txt` | [BIP39, englische Wortliste](https://github.com/bitcoin/bips/blob/master/bip-0039/english.txt) | MIT | `2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda` |

Eigenschaften der deutschen Liste laut Quelle: vier bis acht Buchstaben, nach den ersten vier Buchstaben eindeutig, keine Umlaute und kein ß, Grundformen bekannter Wörter, keine Eigennamen, keine besonders negativ besetzten Wörter.

Ein paar Wörter werden beim Ziehen übersprungen (`GEN_SKIP` in `app.js`: blut, bombe, gift, abuse, blood, bomb, gun, knife, rifle, weapon), ebenso doppelte Wörter in einer Passphrase. Das senkt die Stärke um weniger als 0,02 Bit; fünf Wörter ergeben rund 55 Bit.

Die Tests prüfen, dass `WORDS_DE` und `WORDS_EN` genau diesen Dateien entsprechen.
