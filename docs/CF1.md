# CF1: a note as an encrypted QR code

*Deutsch: [CF1.de.md](CF1.de.md)*

CF1 is the exchange format for a single note, meant for a QR code: from device to device or on paper, with no network, no Bluetooth and no service in between. The content is encrypted with a passphrase of five random words. The layout was inspired by the EU vaccination certificate (`HC1:`). Unlike that, CF1 is encrypted but not signed (see "Limits").

Since 1.47.0, in the Advanced feature set: share via “More” in an open note, open via “Add” on the Write page or by sharing a code to Chiffre. Chiffre needs no camera permission for this: the camera app reads the QR code (on GrapheneOS the built-in one), and its text comes in by pasting or sharing.

## Code

```
CF1:<Base45(payload)>
```

- Prefix `CF1:`, then Base45 as in RFC 9285. Every character is in the QR alphanumeric mode, which is about a quarter smaller than Base64 in byte mode.
- QR error correction: level M.
- Base45 is read strictly: only the 45 characters, no length that leaves a remainder of 1 when divided by 3, no three-character block above 65535 and no two-character block above 255. Whitespace at the start and end is removed, none inside the code.

## Payload

| Bytes | Content |
|---|---|
| 0 | version, `0x01` |
| 1 | KDF preset, `0x01` |
| 2–17 | salt, 16 random bytes |
| 18–29 | nonce, 12 random bytes |
| from 30 | ciphertext, AES-256-GCM, with the 16-byte tag at the end |

- The 30 header bytes (0–29) are the AAD, so version, preset, salt and nonce cannot be changed unnoticed. Salt and nonce are bound to the key and the decryption anyway.
- Salt and nonce come fresh from `crypto.getRandomValues` every time a code is made.
- Other versions and presets are rejected before anything is computed.
- Fixed overhead: 46 bytes (30 header, 16 tag).

## KDF preset 0x01

Argon2id, 64 MiB of memory (m = 65536 KiB), 6 passes, 1 thread, 32 bytes of output. These are exactly the values Chiffre uses to protect a vault. CF1 uses the same Argon2 reference implementation (WebAssembly, in its own thread) and the same `argonKey` function. The existing cryptography is unchanged.

## Passphrase

- Five words, drawn with a cryptographically secure random generator from the same list as the passphrase suggestion during setup. Both lists (German and English) have exactly 2048 words: 11 bits per word, about 55 bits for five. A few words are skipped when drawing, which costs less than 0.02 bits.
- Normal form for key derivation: Unicode NFC, lower case, the words separated by exactly one space, no space at the start or end. These bytes (UTF-8) go into Argon2id.
- When typing, spaces, tabs, line breaks, hyphens and dashes, underscores, full stops, commas and semicolons all count as separators. Case does not matter.
- It must be exactly five words from one of the two lists. Otherwise nothing is computed. There are no freely chosen passphrases.

## Plaintext

```
[flags] [body]
flags:  bit 0 = body is deflate-raw compressed, bit 1 = title present, all other bits must be 0
body:   [title length UInt16 big-endian][title UTF-8]   only with bit 1, length 1 to 1000 bytes
        [text UTF-8]                                    the rest
```

- The whole body is compressed with `deflate-raw`, and only if that really makes it smaller. Short notes therefore usually stay uncompressed.
- Text and title are read as strict UTF-8. Invalid bytes and lone surrogate halves are rejected. A BOM at the start stays part of the text.
- Title and text together empty or only whitespace: rejected.
- Only title and text are transferred. Expiry, colour, reminder and images are not. The new note gets the usual defaults.

## Size limits

| What | Limit |
|---|---|
| payload when creating | 800 bytes by default, up to 1,200 on request |
| payload when reading | at most 1,200 bytes (code at most 1,804 characters) |
| body after decompression | at most 16,384 bytes; decompression stops as soon as more appears |
| title | at most 1,000 bytes |

800 bytes of payload make 1,204 characters, which by the capacity table of the QR standard is about version 23 (level M). 1,200 bytes make 1,804 characters, about version 29. That is much denser than a vaccination certificate. How well such codes read from a screen and from paper will be checked on real devices together with the user interface. If the limit is exceeded when creating a code, Chiffre reports size and limit before Argon2 runs.

## Order when reading

1. Check the `CF1:` prefix and the length of the code.
2. Read Base45 strictly, check the payload length (at least 47, at most 1,200 bytes).
3. Check version and KDF preset.
4. Bring the passphrase into normal form and check it (exactly five known words).
5. Derive the key (Argon2id), decrypt with AES-256-GCM using the header as AAD. If that fails, the message is always the same, whether the passphrase is wrong or the code was changed.
6. Check flags, title length, compression (with its limit) and UTF-8.
7. Only then are title and text returned. Part of a note is never taken over.

Errors carry a code (`e.cf1`): `kein-cf1`, `base45`, `zu-kurz`, `zu-gross`, `version`, `kdf`, `passphrase`, `entschluesseln`, `rahmen`, `utf8`, `kompression`, `kompression-fehlt`, `leer`. Neither the passphrase nor the content goes into the diagnostic log. The decrypted plaintext bytes are overwritten with zeros after reading (as far as JavaScript allows: strings cannot be wiped).

## Limits

- **Not signed.** Anyone who knows the passphrase can build a valid code. So CF1 shows that the sender knows the passphrase, not who the sender is. A signature would only help once Chiffre knows contacts' public keys and these have been compared once.
- **The length shows.** The size of the code roughly reveals how long the note is (after compression). There is no padding, because every byte makes the QR code denser.
- **The protection depends on separate channels.** Code and passphrase should not travel together: for example the code on paper and the passphrase in your head, or the code as a picture and the words spoken. Anyone who sees or hears both can read the note.
- 55 bits with Argon2id (64 MiB, 6 passes) make guessing very expensive. Still, a QR code with five words is not meant for content that must stay secret for decades.

## Files and checks

- `app/src/main/assets/cf1.js`: the format without cryptography (Base45, header, frame, compression with a limit, passphrase normal form).
- `app/src/main/assets/app.js`, section "CF1": `cf1Export`, `cf1Open`, `cf1Phrase` and `cf1Seal` (for test vectors only).
- `app/src/main/assets/qr.js`: a QR encoder just for these codes (alphanumeric, level M, versions 1 to 40), without dependencies. Every image is read in the tests by an independent reader (OpenCV).
- `tools/cf1-vector.py`: an independent rebuild in Python (python-cryptography for Argon2id and AES-GCM, zlib, its own Base45). It makes the fixed test vectors and opens codes made by the app.
- `tests/test_chiffre.py`, section "1.47.0: CF1", 26 checks:
  - Base45 against the examples in RFC 9285 and read strictly; round trip for every length up to 1,201 bytes.
  - The app makes byte for byte the same codes as the Python rebuild and opens its codes, compressed ones included. The Python rebuild opens compressed codes made by the app.
  - Unicode (umlauts, emoji, characters outside the basic plane), title, compression, fresh random values every time.
  - Rejected: a wrong, incomplete or foreign passphrase; any changed byte in salt, nonce, ciphertext and tag; a shortened code; unknown version or preset; a foreign prefix; broken Base45; data too short or too large; unknown flags; a wrong title length; invalid UTF-8; broken, truncated or oversized compressed data; a decompression bomb (1 MB from 1,033 bytes); empty notes. The bomb, broken UTF-8 and unknown flags also through the whole chain, actually encrypted.
  - None of it in the diagnostic log.
