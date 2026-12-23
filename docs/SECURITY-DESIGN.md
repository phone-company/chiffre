# Chiffre: security design

[English](SECURITY-DESIGN.md) | [Deutsch](SECURITY-DESIGN.de.md)

This document describes how Chiffre protects your notes, what it deliberately does not protect, and how you can check the claims yourself. Chiffre is a one-person project and has **not been independently audited**. Everything below is written so that you can verify it against the source code (`app/src/main/assets/index.html`, `app/src/main/assets/app.js` and `app/src/main/java/app/chiffre/`).

For reporting vulnerabilities see [SECURITY.md](../SECURITY.md).

## 1. What Chiffre is meant to protect

Chiffre protects **stored notes at rest** when someone gets access to the device or to a copy of its app data, but does not know your password. It makes no stronger promise than that.

Attacker models:

| Attacker | Protected? |
|---|---|
| Someone who finds or steals the locked phone | Yes, notes are encrypted and the key only exists while the app is unlocked |
| Someone who copies the app data or a backup file and tries passwords offline | Only as strongly as your password (see 3) |
| Apps on the same phone | Yes, Android keeps the app storage private; the app has no internet permission and exports nothing by itself |
| Malware on an unlocked device, keyloggers, malicious accessibility services | **No** |
| Someone who can force you to unlock the app or to press your finger on the sensor | **No** |
| Forensic analysis of memory or storage by a capable attacker | **No guarantees** |

## 2. Architecture

- The Android app is a thin shell (`MainActivity` and a few helper classes) around a single web page (`index.html` with its program code in `app.js`) shown in an Android WebView. Since 1.45.75 the Content Security Policy allows scripts only from the app's own files (`script-src 'self'`), not inline; note text is always inserted as text, never as HTML. The page is served from the app's own assets under the virtual address `https://chiffre.invalid/`. The shell blocks all other requests and the app has no `INTERNET` permission.
- Encryption is done with the **Web Crypto API** (`crypto.subtle`) of the WebView. The one exception is **Argon2id**: the official reference implementation by the Argon2 authors, unchanged, compiled to a small WebAssembly module embedded in `app.js` (source, build script and checks in `tools/argon2/`, see section 3). There is no self-written cryptographic code.
- The same page also runs as a web app (PWA) in a browser. This document is about the Android app.

## 3. Cryptography

| Item | Value |
|---|---|
| Key derivation | **Argon2id** (RFC 9106): 64 MiB memory, 6 passes, 1 lane, 32-byte output, random 16-byte salt per vault. Vaults created with 3 passes (version 1.45.37 and 1.45.38) are raised to 6 passes automatically at the next unlock; a stronger vault is never weakened. Vaults created before version 1.45.37 used PBKDF2-HMAC-SHA-256 with 600,000 iterations and are converted automatically at the next unlock. |
| Cipher | AES-256-GCM, random 12-byte IV for every encryption |
| Derived key | Non-extractable `CryptoKey` (it cannot be exported from JavaScript) |
| Password check | None stored. A wrong password makes the GCM authentication tag fail. |
| Minimum password length | 12 characters (a strength estimate is shown, only the length is enforced) |

**Vault format.** The vault is stored in the WebView's `localStorage` under the key `chiffre.vault` as JSON:

```
{ "v": 2, "kdf": "argon2id", "m": 65536, "t": 6, "p": 1, "salt": "<base64>", "iv": "<base64>", "ct": "<base64>" }
```

The older format (`v` 1) is `{ "v": 1, "iter": 600000, "salt": …, "iv": …, "ct": … }` with PBKDF2. In format 2 the header values (`kdf`, `m`, `t`, `p`, `salt`) are bound to the encryption as AES-GCM additional authenticated data (`chiffre-vault-v2|kdf|m|t|p|salt`): if someone changes them, decryption fails.

`ct` is the AES-GCM output (ciphertext followed by the 16-byte tag) of the JSON array of all notes (text, titles, tags, colors, drawings, timestamps, checklist state). The whole array is sealed as one blob and re-sealed with a fresh IV on every save.

**Images.** Images are scaled down (longest side 1280 px) and stored in IndexedDB (`chiffre-img`). Each image is sealed separately with the same vault key and its own random IV. Since 1.45.58 the image ID and kind (thumbnail or full) are bound as additional authenticated data (AAD `chiffre-img-v1|kind|id`), so swapped records fail to decrypt. Older images without this binding stay readable and are converted the next time they are opened. Earlier versions of a note (up to 5, text only) and links to other notes (ID and title) are stored as part of the note inside the encrypted vault and in backups. They disappear with the note; read-and-gone notes keep no history, and it can be deleted at any time under "Earlier versions". A camera photo sits unencrypted in the app cache only briefly: Chiffre deletes it as soon as it has been read, on lock, and at the latest on the next start. Drawings are part of the note and therefore inside the vault blob. When attaching, Chiffre first reads the dimensions from the file (since 1.45.84): for JPEG, PNG, WebP and BMP from the header, for GIF from all frames (Chromium enlarges an image to a first frame that sticks out), for AVIF and HEIC from the file structure for the primary image; there, no other size in the file may be above the limit either. Images above 64 megapixels and files whose dimensions cannot be read unambiguously are rejected without being decoded. This is the actual memory limit: the browser always decodes an image at full size first and scales it down afterwards, so one image can need up to about 256 MB of memory. If scaled-down decoding fails, the image is rejected instead of being tried another way. Shared images, in contrast, are decoded by Android itself at reduced size (see below). Since 1.45.88 this also applies to images from the gallery and to camera photos: if an image is longer than 2560 px or in a format the web app does not read itself (such as HEIC), Android decodes it at reduced size (at most 12 megapixels while decoding, images above 100 megapixels not at all), rotates it according to the camera tag and puts it as a JPEG without metadata into the same short-lived cache as a camera photo. The web app then reads only this small image and deletes it afterwards; the original of a camera photo shrunk this way is deleted right away. Small images in readable formats stay unchanged. If shrinking fails, the web app gets the original and checks it as described above.

**PDFs.** Since 1.45.75 a PDF can be attached (Advanced). The web app contains no PDF reader: Android's own `PdfRenderer` (PDFium, updated with the system) turns up to 20 pages into JPEG images (longest side 2000 px) in the same short-lived cache as camera photos. From there they are handled exactly like photos: scaled, encrypted separately with AAD, stored in IndexedDB, deleted from the cache right after reading and on lock; as a safety net, a timer deletes them after two minutes. If Android ends the app before that, the timer does not run, and they are deleted on the next start. The original PDF is never copied. The note keeps which images belong to one PDF (a list of image IDs inside the encrypted vault). The PDF is parsed in the app process by the system renderer, so a deliberately malformed PDF would hit Android's PDFium; only attach PDFs you trust. Password-protected PDFs are rejected. All page images of one PDF together may be at most 40 MB, otherwise the PDF is not added at all (since 1.45.84, as for sharing). Since 1.45.84, opening can be cancelled too, for example when a cloud storage hangs (time limit 30 seconds). 60 seconds after opening Chiffre closes the PDF, and whatever the renderer delivers after that is not taken over. If Android's renderer itself hangs, it cannot be stopped from outside; Chiffre then gives up 95 seconds after the start, reports it and discards whatever arrives later. Choosing a new PDF or closing the app cancels a running one. At most two PDF jobs run at once (attaching and sharing together); one that was given up but still hangs in the renderer counts until it really ends. Further PDFs would wait for it anyway, because according to Android's source code the renderer in an app works on only one PDF at a time; Chiffre then asks to try again shortly or to restart the app. When giving up, the page images created so far are deleted at once, and none is created after that.

**Unfinished draft.** Since 1.45.82, unsaved text in the Write screen (text, title, colour, expiry, reminder, pin) is kept as one draft. It is encrypted with the vault key (AES-GCM, its own additional data `chiffre-draft-v1`, padded like the vault) and stored next to the vault; it is never written in plaintext. It is saved shortly after typing, when the app goes to the background and on locking, and restored after unlocking. Saving the note or discarding the draft removes it; deleting the vault removes it too. It is not part of backups. Images, drawings and links in an unsaved note are not kept.

**Draft while editing.** Since 1.45.88, unsaved changes to an existing note are kept as well. For each note only what differs from the saved version is recorded (text with title, colour, pin, lock, auto-delete, reminder, read-and-gone, links). The drafts are stored together, encrypted, next to the vault (AES-GCM with the vault key, its own additional data `chiffre-draft-edit-v1`, padded like the vault), never in plaintext, and saved at the same moments as above. After unlocking, Chiffre opens the most recently edited note in the editor again; if something was just shared to Chiffre, the draft waits until the note is edited next time. The note itself only changes on saving. Saving, "Discard changes", deleting the note or the vault remove the draft. Since 1.45.90 this also holds when a note is deleted automatically after expiry, as read-and-gone, or together with other selected notes: its draft leaves storage right away. A draft that belongs to a deleted note or does not match the key is discarded. When the key changes (changing the password, strengthening the key derivation), both drafts, for new notes and while editing, are re-encrypted with the new key at once (since 1.45.90), so they survive the change and no copy under the old key remains. A reminder from the draft that has passed in the meantime is not applied. Images, PDFs and drawings are not kept. Drafts are not part of backups.

**Sharing images and PDFs from other apps.** Since 1.45.82, images and a PDF can be shared to Chiffre from other apps. Android grants read access for the shared item only while the share is in progress, so Chiffre reads it at once, even before unlocking. Images are decoded by Android, rotated by their orientation tag, scaled to at most 2560 px and re-encoded as JPEG, which drops all metadata (such as GPS location); a PDF goes through the same renderer and the same limits and time limits as an attached PDF. Fixed limits apply even if the other app gives no file size or a wrong one: each file is read exactly once and up to 30 MB at most, everything read in one share together up to 120 MB (each read is capped to what is left), and at most 20 files are tried. Images above 100 megapixels are not decoded, at most 12 megapixels are decoded at once (images are stored at 1280 px at most anyway), and all images generated from one share together may be at most 40 MB (a PDF all or nothing); when that is nearly reached, nothing more is read. If the share is discarded or replaced by a new one, Chiffre closes the file being read, so that a read hanging in the other app ends too; each file also has a time limit of 30 seconds. If it strikes while the file is being read, the file counts as failed even if the read then seems to finish; depending on the file, an interrupted read can otherwise end like a normal end of file (since 1.45.85). If two shares are already running, no third one starts. Only content URIs of other apps are accepted, never `file://` and never Chiffre's own files. The result is held in the app process's memory only and never written to a file. After unlocking, the web app takes the images, handles them exactly like attached ones (encrypted when the note is saved) and has Android discard its copy immediately. Text the other app sends along (a caption or link) is handled like shared text: held in memory, put into the new note, encrypted on saving. If nothing picks them up, they are discarded after ten minutes; deleting the vault discards them too. Locking does not discard them, because they are not vault content: they are what another app handed over, and they wait for the unlock that the share is meant to lead to. As with any PDF, a deliberately malformed file would hit Android's image decoder or PDFium; only share what you trust.

Limits and completeness: at most 20 pages and 30 MB; larger PDFs, and PDFs whose size Android cannot determine, are rejected as a whole, never cut off. Each import (photo or PDF) has its own ID in the cache; after reading, Chiffre deletes exactly the files it read, and the two-minute clean-up only touches that import, so one import never removes the files of another one that is still being read. Locking and starting the app still empty the whole cache. A PDF is added all or nothing: if a page cannot be read, or the note has no room left for every page, nothing of it is added. Pages only become part of the vault when the note is saved; until then they exist only in memory. If the app is closed in between, unreferenced image records are removed by the regular clean-up. No file name, title or text of the PDF is stored, and there is no text recognition (OCR). The grouping of pages is part of the encrypted note, so backups contain all pages and their grouping; outside the vault only the number and size of the encrypted image records is visible, as for photos.

**Password change.** A new random salt is generated, the vault and all images are re-encrypted with the new key. Old backup files stay readable with the old password. The new vault is written in one step, only once everything is re-encrypted. If an existing image cannot be read, its entry is incomplete or its checksum does not match on decryption, the change stops, even if other images were already re-encrypted: those are removed again, nothing is written, and the old password stays valid (since 1.45.85). A storage read error is reported as temporary ("try again in a moment"); for a damaged image Chiffre names the note it has to be removed from. Only an image that no longer exists is skipped.

**Backup files.** A backup file contains the sealed vault and the sealed images in the same format. It is exactly as secure as the vault itself.

**Padding.** Since 1.45.65 the plaintext of the vault and of backups is padded with spaces to the next multiple of 16 KiB (at least 16 KiB) before encryption, so the size of the stored vault no longer reveals roughly how much text it holds, only a 16 KiB step. `JSON.parse` ignores trailing spaces, so older unpadded vaults (like the test vectors below) still open, and older app versions can read padded vaults. Images are stored separately; their number and size are not hidden.

**Saving order.** Since 1.45.65 each save encrypts the notes immediately, with the key of that moment, but writes happen strictly in the order of the calls. An older, slower save can therefore never overwrite a newer one. The check from 1.45.60 stays: if the vault was deleted in the meantime, nothing is written back. A save that started before a password change is written before the re-encrypted vault, and none is written with the old key afterwards.

**Umlauts and accents in passwords.** Characters like "ü" exist in two technical forms that look identical (one character, or "u" plus a combining mark). Passwords pasted from some sources (a Mac, a password manager) can have the other form. Since 1.45.65 Chiffre derives the key from exactly what was entered; only if that does not open the vault does it also try the other form of the same password. This applies when unlocking, restoring or adding from a backup, checking the current password and setting up the fingerprint. Passwords without such characters are unaffected, a wrong attempt still counts once, and the vault format is unchanged. Accepting both forms of the same visible password lowers the guessing effort by at most one bit.

**About the Argon2id code.** Web Crypto has no Argon2, so Chiffre uses the **official Argon2 reference implementation** by the Argon2 authors ([P-H-C/phc-winner-argon2](https://github.com/P-H-C/phc-winner-argon2), CC0/Apache-2.0). Its files are copied unchanged into `tools/argon2/ref/` (with their SHA-256 sums in `ref/README.md`). A thin wrapper, `tools/argon2/glue.c`, contains no cryptographic code: it only provides the input and output buffers, hands the working memory to the reference code and calls `argon2_ctx`, plus the few memory functions a build without a C library needs. Everything is compiled with `clang --target=wasm32` to a module of about 12 KB without any imports, embedded in `app.js` as base64. `tools/argon2/build.sh` rebuilds it and prints the SHA-256 (`41edacc1ba806f2b5de866107ae19e5c662e9806371adf74027c7d36fce8845c` since 1.45.47, 1.45.46 had the same code with a slower memory wipe; 1.45.37 to 1.45.45 used a self-written implementation with identical results). `tools/argon2/verify.py` compares it with two independent implementations (`libargon2` and Python's `cryptography`) on 68 fixed and random cases, including several lanes and output lengths, and all results must be identical. On every start Chiffre also runs a short known-answer test and refuses to use the module if it fails. The reference code overwrites its 64 MiB of working memory with zeros after every derivation, and a fresh WebAssembly instance is used each time, so the memory is released afterwards. The Content-Security-Policy allows WebAssembly (`'wasm-unsafe-eval'`) but still no `eval` of JavaScript. The derivation runs in a separate thread (`argon-worker.js`, a Web Worker from the app's own files) so the screen does not freeze while unlocking. The thread receives only the compiled module, the password bytes and the salt, has no storage access, and is ended afterwards; it contains the same computing core as `app.js`, and a short known-answer test on first use checks that its result is correct. If the thread is unavailable or fails, the page computes the key itself. Since 1.45.84 it no longer does so after a timeout (60 seconds); it stops with a message instead of freezing the screen for as long. Backups are only accepted with the Argon2 parameters Chiffre itself has ever written (64 MiB, 1 lane, 6 or 3 passes); a file with other values is rejected before anything is computed. Since 1.45.84 the lengths of salt (8 to 64 bytes) and IV (12 bytes) are checked as well, before anything is decoded, and old PBKDF2 backups are accepted with at most 600,000 iterations (Chiffre never wrote more). The computing core also checks salt and password length (at most 4096 bytes) itself before it allocates memory.

Since 1.45.46 there is no self-written cryptographic code in Chiffre: AES-GCM, SHA and PBKDF2 come from Web Crypto, Argon2id from the reference implementation. The app as a whole has not been audited by a third party.

**Argon2id memory and parameters (since 1.46.0).** Only the values Chiffre has ever written are computed: 64 MiB, 1 lane, 6 or 3 passes, plus the self-test with 8 KiB and 1 pass. Other values are rejected on the page and in the worker thread before any memory is requested; a vault with other values is not opened and stays unchanged, and it does not count as a failed attempt. After every run, password, salt and result in the input area are overwritten, also after errors and aborts. After success the reference implementation wipes the 64 MiB working memory itself (`finalize` → `free_memory` → `clear_internal_memory`); on error paths where it does not, Chiffre wipes it. Password bytes are overwritten after use, also for very long passwords (over 4096 bytes, shortened with SHA-512 as before) and for PBKDF2 with old vaults. Limit: the password as a JavaScript string and internal WebView copies cannot be overwritten; they disappear only when the WebView frees the memory.

**Limits of the KDF.** Argon2id with 64 MiB makes guessing on GPUs far more expensive than PBKDF2, but it does not make a weak password strong. The strength of your password still decides. Five or six random words are recommended. Backup files created before 1.45.37 still use PBKDF2 and are as easy to attack as before: replace them with new backups.

### Test vector (format 2, Argon2id)

Password `correct horse battery staple`, salt bytes `00 01 02 … 0f`, IV bytes `a0 a1 … ab`, Argon2id with 64 MiB, 3 passes, 1 lane. This is the older setting from 1.45.37 and 1.45.38, not the one new vaults use (6 passes, see above); Chiffre still opens such vaults and backups and raises a vault to 6 passes at the next unlock. Same plaintext as below. The derived key (hex) is:

```
0d1a3c6523c8f06e4e0af9c515aa5b5448cfebd6838f2d52c3d8b6ef8ddc3c2e
```

The resulting vault (additional authenticated data: `chiffre-vault-v2|argon2id|65536|3|1|AAECAwQFBgcICQoLDA0ODw==`) is:

```json
{"v":2,"kdf":"argon2id","m":65536,"t":3,"p":1,"salt":"AAECAwQFBgcICQoLDA0ODw==","iv":"oKGio6Slpqeoqaqr","ct":"0Q36TRknoGQWv0axYZahDhJCwLeCXER9nNx2NEel0Tz4sKhGU/VZFM8LhK0OlYRNciRoFLCI+G3Ab/ZU9NA5QCNyO+44WtxseS2Q7l8g1VFTzhuhQZftYeGFl80lWl4NrUm0GA=="}
```

This vector was generated with Python's `cryptography` package (`Argon2id` and `AESGCM`) and confirmed to decrypt with the app's own `keyFor` and `unseal` functions; changing `m` makes decryption fail.

### Test vector (format 1, PBKDF2)

You can check the format and the key derivation without running the app. Password `correct horse battery staple`, salt bytes `00 01 02 … 0f`, IV bytes `a0 a1 … ab`, 600,000 iterations. The plaintext is:

```
[{"id":"n1","text":"Hallo Chiffre","created":1700000000000,"expires":1700600000000}]
```

The derived key (hex) is:

```
ef177144eec9420cbc1093d2a8b344a92bc506d0d4ec9c028dd19f8324d8c1e6
```

The resulting vault is:

```json
{"v":1,"iter":600000,"salt":"AAECAwQFBgcICQoLDA0ODw==","iv":"oKGio6Slpqeoqaqr","ct":"8BWR6R8X/8pZGzCeJuFoy4x81RexfeXZNPJmgVdQR40347wM0DNBnjqeaIPoRxIY1qekOZ3sxOEVt2WJQ6l0c6T/IJdQLyW3C0fUeGO7Ke3K/qEI0Nt8tZTw3NqzE4oK2PPDYg=="}
```

This vector was generated with Python's `cryptography` package and confirmed to decrypt with the app's own `deriveKey` and `unseal` functions. To recompute it yourself:

```python
import hashlib, json, base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

key = hashlib.pbkdf2_hmac("sha256", b"correct horse battery staple", bytes(range(16)), 600000, 32)
pt = b'[{"id":"n1","text":"Hallo Chiffre","created":1700000000000,"expires":1700600000000}]'
ct = AESGCM(key).encrypt(bytes(range(0xa0, 0xac)), pt, None)
print(key.hex()); print(base64.b64encode(ct).decode())
```

## 4. Fingerprint unlock (optional)

- Off by default. When you turn it on, Chiffre encrypts your **password** with an AES-256-GCM key stored in the **Android Keystore** (alias `chiffre_bio_v1`, in secure hardware on most devices). The encrypted password and its IV are stored in the app's private preferences.
- The key requires user authentication for every use with a **strong biometric** (Class 3), and is **invalidated when a new fingerprint is enrolled**. An attacker who knows your device PIN and adds their own finger therefore cannot use it. Chiffre then asks for the password again.
- The password always keeps working. Chiffre also asks for it again at a regular interval (every 4 weeks by default) so that you do not forget it. This is a reminder, not extra protection.
- Without the fingerprint feature nothing is remembered.
- If Android refuses to use the key although the device is unlocked ("User not authenticated" right at the start), Chiffre tries once more after 0.6 seconds. If it stays that way, Chiffre asks for the password and then sets up the fingerprint again, with one prompt and the same key settings as when setting it up by hand (since 1.45.84). If a code after the fingerprint is set up, this cannot happen automatically because the code is missing; Chiffre then shows a hint. Nothing is deleted before that.
- Since 1.45.87 only your own cancelling of the fingerprint prompt stays silent. The automatic prompt on opening starts only once Chiffre is really in the foreground and its window has focus; before, Android sometimes rejected the prompt or did not answer at all. If Android cancels a prompt itself while Chiffre is visible, Chiffre tries once more silently and then shows a hint with an error code. A prompt that Android never answers no longer blocks the “Unlock with fingerprint” button: after two seconds it counts as stuck and is ended. Leaving the app ends an open prompt. The steps are recorded in the diagnostics (memory only, no password and no note content). Key and remembered password are not affected.
- Every fingerprint prompt has an identifier, every setup its own number. Late answers from Android that belong to a superseded operation, or to one ended by leaving the app, never hand the remembered password to the page (the bytes are wiped), store or delete nothing during setup, and at most refresh the page silently when nothing else is running. Switching the fingerprint off and the panic code invalidate any setup in progress.
- **Not protected:** someone who can force your finger onto the sensor. Turn the feature off, or lock the app first, if that is part of your risk.
- The security of this feature depends on the device. On a device without secure hardware, the Keystore protects less.

## 4a. Without password (optional, Android app only)

- Can be chosen during setup or later under Security. Chiffre then opens without asking.
- The vault stays encrypted exactly as before (Argon2id, AES-256-GCM). The password is a random 32-byte value (`crypto.getRandomValues`) that nobody knows. It is stored in the app's private preferences, encrypted with an AES-256-GCM key in the **Android Keystore** (alias `chiffre_nolock`, usable without user authentication).
- **Protected:** someone who reads the app's files (a copy of the storage, a device backup) cannot decrypt anything without this device's Keystore. Chiffre is also excluded from cloud backup and device-to-device transfer.
- **Not protected:** anyone holding your **unlocked phone** can read the notes. Only a password helps against that.
- Features that need a password are off in this mode: locking, fingerprint, code after the fingerprint, duress code, deleting after failed attempts.
- **Backups** are encrypted with a separate **backup password** that you choose (own salt, Argon2id like the vault). It is also kept in the Keystore so the backup folder can be written without asking. Without a backup password there is no backup, because a backup encrypted with the random value would be useless on another device.
- Switching back to a password re-encrypts notes and images and deletes both Keystore entries. Switching to "without password" requires the current password.
- In this mode, "Delete vault" is under Security > Without password (confirmed by typing DELETE). It deletes notes, images and both Keystore entries, and Chiffre then starts as on first launch.

## 5. Runtime protections of the Android app

- `FLAG_SECURE`: screenshots, screen recording and the preview in the app overview are blocked.
- `allowBackup="false"` plus `dataExtractionRules` that exclude everything: no Android cloud backup, no ADB backup and, from Android 12 on, no device-to-device transfer of the app data (`allowBackup` alone does not stop that transfer since Android 12; fixed in 1.45.42).
- Auto-lock when you leave the app: immediately, after 1 minute (default) or after 5 minutes. The key is dropped from memory on lock, together with the decrypted notes and images. Since 1.45.76, operations still running at that moment (adding from a backup, saving a new note, deleting several notes, reading photos or PDF pages) are discarded and put nothing decrypted back into memory.
- Optional: wipe the vault after 5, 10 or 20 wrong passwords in a row (off by default). This is not forensic deletion.
- Copying text uses the clipboard marked as sensitive (Android 13 and newer) and clears it after 30 seconds, unless you copied something else in the meantime. Since 1.45.87 this also applies to copying and cutting via Android's text selection menu. Chiffre never copies from password fields.
- Keyboard incognito (since 1.45.87): Chiffre asks the keyboard not to learn from any text field (`IME_FLAG_NO_PERSONALIZED_LEARNING`). Words from notes therefore do not end up in the keyboard's dictionary or as suggestions in other apps. This is a request that Gboard, the AOSP keyboard and most others follow; it cannot be enforced. It does not help against a malicious keyboard (see section 1).
- WebView: no access to files (`setAllowFileAccess(false)`) and, since 1.45.87, none to `content://` addresses either (`setAllowContentAccess(false)`). The shell hands selected images, photos and PDF pages over through the file chooser, and shared images as data. The page itself is served from the app's assets under the virtual address `https://chiffre.invalid/` (the same effect as `WebViewAssetLoader`, without an extra library); the shell blocks everything else. `setSaveFormData` has had no effect since Android 8, and Chiffre requires Android 8.
- Notifications never contain note text.
- Permissions: notifications, exact alarms (for reminders), run at boot (to re-arm alarms), biometrics. No internet, no camera, no storage permission.
- Argon2id checks itself against a test vector at start. If that fails, Chiffre does not create a new vault, a new password or a backup with the weaker PBKDF2 but reports it (since 1.45.58). Older format 1 vaults can still be opened.
- Keys in the Android Keystore: under Security, Chiffre shows where the key for fingerprint or "without password" actually lives (StrongBox, TEE or software only), as reported by the device. New keys for "without password" are created in StrongBox when possible, otherwise in the TEE.

## 6. What is stored unencrypted

Be aware of these. They contain times and settings, never note text, passwords or keys:

- Expiry, warning and reminder times of notes (needed so that Android can ring the alarm while the app is locked). This storage stays empty if you do not use reminders or expiry notifications.
- The time of the last password entry and of the last backup.
- Text shared from other apps stays only in the app's memory until you unlock and save. It is never stored unencrypted; if the app is closed before that, it is gone. Like shared images, it is discarded after ten minutes if nobody picks it up, and also when the vault is deleted (since 1.45.84). Once taken over, Chiffre also removes the text and file references from Android's share request, and if Android rebuilds the app (for example after switching to dark mode) or starts it from recent apps, an old share is not taken over again (since 1.45.85).
- The symbols for labels are stored encrypted with the vault key (AES-256-GCM) in the app's storage. They are not part of the backup.
- The list of custom note colours (colour values only) is likewise stored encrypted with the vault key in the app's storage and is not part of the backup. Each note carries its own colour inside the vault, so colours in use come along with the backup.
- For the buttons in the reminder notification ("In 15 min", "Tomorrow morning", "Done"): the times of the reminders currently shown and, until the app is opened next, pairs "old date → new time". No text, no note identifiers.
- For the morning overview: on/off, the time and the chosen weekdays. It counts from the stored times above, the vault stays closed; the notice only shows numbers.
- Settings such as theme, language, lock delay and sort order.
- The approximate size of the vault, and the number and approximate size of stored images (IndexedDB keys and record sizes are visible; the image content is not).
- Whether a fingerprint code or a panic code (destruction code) is set up. The panic code is stored only as a salted PBKDF2 hash, but a code of 4 to 8 digits can be guessed offline by someone who has the app data.

One thing leaves the app unencrypted only on request: the plain-text export (Advanced) writes all notes, except images, drawings and read-and-gone notes, to a Markdown file you choose. It requires the password and a confirmation and does not count as a backup. Wherever you save it, it is readable by anyone with access to that place.

## 7. Known limitations

- No independent audit. Findings from own and outside reviews are listed in [SECURITY-REVIEW.md](SECURITY-REVIEW.md); the automated checks are in [tests/](../tests/README.md).
- Offline guessing: anyone who obtains the vault file (device image, backup file, backup folder) can try passwords without limit. Argon2id makes each guess expensive (64 MiB of memory), but a short or common password still falls. Backups from before 1.45.37 use PBKDF2 and are much cheaper to attack. The password decides; the "wipe after wrong passwords" option and the lock counters only act on the phone itself and do not slow down an attacker who works on a copy.
- The fingerprint code (4 to 8 digits) and the panic code protect against someone who forces you to use the app. They do not protect against an attacker who can extract the Keystore-protected data, because 4 to 8 digits are quickly guessed offline.
- The vault has no freshness check: someone who can write to the storage can put back an older copy of the vault. In the older format 1 the header fields (`iter`, `salt`, `iv`) are not authenticated (format 2 authenticates them, see above), but changing them only makes decryption fail.
- On a rooted or compromised device, or while the app is unlocked, malware can read what you can read.
- JavaScript strings cannot be reliably wiped from memory. The key is a non-extractable `CryptoKey`, but the decrypted notes live in memory while the app is unlocked.
- Deleting the vault (manually, after failed attempts or with the panic code) removes the vault first, then the Keystore entries, all reminder times including snoozed reminders and open notifications, camera photos not yet imported, the images and the settings. If the app is interrupted midway, the vault is already gone; leftover images cannot be decrypted without it. A save that started before the deletion writes nothing afterwards. This is not forensic deletion either (see next point), and backup files outside the app remain.
- Restore decrypts and checks the whole backup including images before anything is changed. Since 1.45.76 the images are first stored under new IDs next to the existing ones; if that does not fully succeed (for example not enough storage), everything new is removed and the current vault stays untouched, images included. Only then is the new vault written in a single step, and the old images are removed afterwards. If the app is ended before that step, the old state is complete; if it is ended afterwards, the new one is; leftover image records are removed by the regular clean-up. During a restore the images briefly need twice the space. Chiffre reports images in the backup it could not read.
- Every note has its own ID and every image belongs to exactly one note. If a (crafted) backup contains duplicate IDs, the later note gets a new one and keeps its content; images already used by another note are dropped from it. A backup with more than 20,000 notes is not used, nor is anything that would exceed that together with the existing notes (since 1.45.84). Your own vault is never rejected for this.
- Pasted backup text has the same limit as a backup file (48 MB) and is checked first (since 1.45.84).
- The backup folder replaces the backup so that a complete one is there at all times (since 1.45.84): the new backup is first written in full as a safety copy and checked, then the actual file is overwritten and checked, and only then is the copy deleted. Every written file is checked by reading it back completely and comparing it byte by byte, whatever size the storage location reports. No renaming is needed. An existing file is never deleted or overwritten before the whole replacement has worked; copies from earlier failed runs are removed only after a successful one. If something fails, Chiffre reports an error and the safety copy stays as a complete backup.
- Images in backups (since 1.45.85): if storage does not deliver an existing image (read error), the backup is not used: “Save as file” saves nothing and says so, the backup folder writes nothing, reports an error and tries again next time. Images that no longer exist are left out without a message; nothing is missing that would still be there. A damaged image (entry incomplete, or without a password: checksum does not match) is missing from the backup, everything else is backed up, and the backup is marked as incomplete: the file is then named `…-unvollstaendig.json` and Chiffre names the affected note; for the backup folder a note is shown at the top and in the settings until the image is removed, and an incomplete backup never counts as “already backed up”. Stopping would not save the image but would prevent every further backup. Only image IDs are kept for this, never note titles.
- Two points in time (since 1.45.85): Chiffre keeps the last complete backup and, separately, the last incomplete one. An incomplete backup never overwrites the last complete one; the display names both (“Last backup: …, incomplete. … Last complete backup: …”). If the reminder becomes due while a damaged image is known, it says which image to remove instead of asking to back up again. The first complete backup afterwards resets everything. “Copy text” copies the encrypted backup without images: it only counts as a complete backup if no note has images; otherwise the backup status stays unchanged, and Chiffre points out that images are only in the file.
- Image entries only count as valid with a known format marker: bound to ID and kind (`a: 1`) or the older format without a marker. Any other value counts as damaged, the same way when opening, when changing the password, in both kinds of backup and when restoring (since 1.45.85).
- Limit of backups with a password: images are copied as they are stored, encrypted. This needs no key, which is why the backup can run on lock. Only the structure is checked (thumbnail and full image with IV and checksum present), not whether the encrypted content is intact; an image with damaged content is copied unchanged and only shows up when it is opened or restored. Without a password, each image is decrypted for the backup and fully checked on the way.
- The folder backup waits for saves in progress and takes the vault and the “already backed up” marker from the same state (since 1.45.85). The marker is set only when the backup is complete and has been written and read back; any error and any incomplete backup clears it so the next attempt is not skipped, even if the warning could not be saved because storage was full.
- “Save as file” (since 1.45.86): if Android recreates Chiffre while the save dialog is open (for example when switching to dark mode or when memory is low), the content held in memory is lost. Chiffre then removes the empty file that was just created, shows “Saving was interrupted” and records no backup. An existing file with content that was chosen in the dialog is never deleted. The content is deliberately not cached, because a plain-text export would otherwise sit unencrypted in app storage.
- In the Android part, all methods that read and write reminder times, snoozed reminders, the notification state or alarms run under one shared lock (since 1.45.86). The web app and the notification buttons run on different threads; before, a snooze just set via the button could get lost, for example.
- Expiry-based deletion is not forensic deletion: flash storage may keep old blocks, and older backup files still contain deleted notes.
- Automatic deletion only happens the next time the app is unlocked, because only then can Chiffre read the notes.
- The password cannot be reset. Forget it and the notes are gone. Make backups.

## 8. Verifying a build

Chiffre aims at builds that anyone can check against the source. Status: **reproducible**. For 1.45.41, 1.45.43, 1.45.44, 1.45.92 and 1.46.0 a fresh clone of the tag, built on macOS without the signing key, gave an APK whose contents match the GitHub release byte for byte (signature excluded). Please check later releases yourself with the steps below.

1. Check out the release tag (`v<version>`) in a clean directory and build it (`./gradlew assembleRelease`, see [docs/RELEASE.md](RELEASE.md)). A fresh clone has no `local.properties`, so tell Gradle where the Android SDK is, for example with `export ANDROID_HOME="$HOME/Library/Android/sdk"` on macOS.
2. Compare your APK with the one from the GitHub release with `tools/compare-apks.sh`. It ignores the signature (`META-INF`) and compares everything else byte by byte.
3. Check the signing certificate of the release APK with `apksigner verify --print-certs`. The SHA-256 fingerprint is in the [README](../README.md).

Differences that are not caused by the signature are a bug in the build setup. Please report them.
