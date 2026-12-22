# Chiffre: review log

*Deutsch: [SECURITY-REVIEW.de.md](SECURITY-REVIEW.de.md)*

This page lists openly which weaknesses were found in Chiffre, how serious they were and in which version they were fixed. Chiffre is a one-person project and has **not been independently audited**. The entries come from own reviews and from outside reports; the source is given for each.

If you find something, please report it as described in [SECURITY.md](../SECURITY.md).

## How Chiffre is checked

- **Review method:** static review of the source code by an AI tool. Every fix is covered by automated tests (JavaScript in Chromium and Java). No penetration test, no independent third-party review.
- **Automated checks:** more than 2000 checks before every release, public in the [`tests/`](../tests/README.md) folder. Every fixed bug gets its own check so it does not come back.
- **Testing on real devices** before every release, especially for the Android parts (keystore, fingerprint, notifications).
- **Security design:** [SECURITY-DESIGN.md](SECURITY-DESIGN.md) describes what Chiffre protects and what it deliberately does not.

Severity (own assessment): **high** = notes could become readable without the password; **medium** = deleted data could remain or data could be lost; **low** = leftovers without note content, usability issues with a security aspect.

## Review before 1.45.60 (November 2026)

Source: own review by the developer with AI assistance (Claude by Anthropic), plus a second pass with another AI. No independent review by outside humans.

| Finding | Severity | Fixed in |
|---|---|---|
| When the vault was deleted, a save already in progress could write the vault back afterwards. The vault is now removed first, and saves in progress are discarded. | medium | 1.45.60 |
| After deleting the vault, snoozed reminders and open notifications stayed in the Android part (without note content). They are now deleted too. | low | 1.45.60 |
| Camera photos that had been taken but not yet imported stayed in app storage after the vault was deleted. They are now deleted too. | medium | 1.45.60 |
| Restoring a backup could overwrite existing data before the whole backup had been checked, and missing images were lost silently. Everything is now checked first, then written; missing images are reported. | medium | 1.45.60 |

Each of these findings has had its own automated check since then.

## Review before 1.45.75 (December 2026)

Source: the developer's own review with AI assistance (Claude by Anthropic), plus a static source review with another AI. No independent human review. The PDF findings only affected test builds before release.

| Finding | Severity | Fixed in |
|---|---|---|
| Two saves in quick succession could in theory be written in the wrong order. Writes now happen strictly in call order; the protection when deleting the vault stays. | low | 1.45.75 |
| The size of the stored vault roughly revealed how much text it holds. It is now padded to 16 KiB steps. | low | 1.45.75 |
| Passwords with umlauts in the other technical form (e.g. pasted from a password manager) were rejected as wrong. The other form of the same password is now tried as well. | low | 1.45.75 |
| PDF: the backup limits of the web app and the Android part did not match, so large backups could have failed silently. One limit now applies everywhere, with a message. | medium | 1.45.75 |
| PDF: partially read or truncated documents were possible. A PDF is now added all or nothing. | low | 1.45.75 |
| PDF: with an unknown file size the 30 MB limit did not apply. Such PDFs are now rejected. | low | 1.45.75 |
| PDF and photos: one import could delete the temporary files of another import running at the same time (that import then failed cleanly). Each import now has its own ID and only cleans up its own files. | low | 1.45.75 |

These findings have their own automated checks too. The tests do not cover the Android part directly; it is compiled during the build and tested on the device.

## Review after 1.45.75 (December 2026)

Source: static review of the published source code (tag v1.45.75, commit 87fc101) by another AI, together with the developer's own review with Claude. No independent human review.

| Finding | Severity | Fixed in |
|---|---|---|
| If the app was locked while adding from a backup, the decrypted notes could end up in memory again afterwards. The same pattern existed when saving a new note with images and when deleting several notes. These operations now check after every waiting point whether the app was locked and then put nothing back. | medium | 1.45.76 |
| Restoring was not atomic for images: on a write error (for example low storage) the old vault was already replaced and images were missing. The images are now first stored next to the existing ones; if that does not fully succeed, the current vault stays unchanged, images included. | medium | 1.45.76 |
| Restore captured the lock counter only after reading the backup file. A lock at exactly that moment was missed, and the restore would have unlocked the app afterwards. The counter is now captured before the first await and checked after every step (follow-up review before the push). | low | 1.45.76 |
| If the app was locked while reading a PDF, previews already created stayed in the WebView's memory. Every exit path now cleans up. | low | 1.45.76 |
| "Within two minutes at the latest" for temporary files was too absolute: if Android ends the app earlier, they are deleted on the next start. The security design now says so. | docs | 1.45.76 |
| Also: the service worker (browser version only) now fetches updates without the browser's HTTP cache. | note | 1.45.76 |

These findings have their own automated checks, which lock during the operations or simulate write errors of the image store.

## Review before 1.45.82 (December 2026)

Source: a note from another AI about sharing from other apps (new in 1.45.82), together with the developer's own review with Claude. No independent human review. This affected the app's availability, not access to note contents.

| Finding | Severity | Fixed in |
|---|---|---|
| Shared images: if the other app gave no file size, the 30 MB limit did not apply. There were also no limits on pixel count or on the total size of all generated images; a crafted image or many large images could have tied up memory and time. Each file is now read up to 30 MB at most, also without a size. Images above 100 megapixels are not decoded, at most 16 megapixels are decoded at once, and all images of one share together may be at most 40 MB (checked in one step before each image). A PDF whose pages would add up to more is rejected as a whole. | low | 1.45.82 |
| Own review: dimensions and image were fetched in two separate reads. Another app could have delivered a different, much larger image in between and so bypassed the downscaling. Each file is now read exactly once. | low | 1.45.82 |
| Own review: a share that was discarded or replaced by a new one kept running in the background until done. It now stops at the next image or page and releases everything. Intermediate bitmaps are released on errors too. | note | 1.45.82 |

The limits have their own Java test without Android (`tests/java`) that checks real numbers: unknown size, exactly 30 MB and one byte more, above and just below 100 megapixels, 20 images over 40 MB, a PDF over the remaining budget, images and PDF together, and cancelling during the import. The app's automated checks also make sure that rejected shares do not change existing notes or encrypted images.

## Review after 1.45.82 (December 2026)

1.45.83 was not released. The fixes from all review rounds in this section ship together with 1.45.84; the headings name the version that was reviewed in each round.

Source: static review of the 1.45.82 source code by another AI, together with the developer's own review with Claude. No independent human review. No access to note contents was found; the findings concern availability, resource use and the reliability of backups.

| Finding | Severity | Fixed in |
|---|---|---|
| Backups were accepted with Argon2 parameters up to 128 MiB, 10 passes and 4 lanes, and after a timeout of the worker thread the page computed again itself. A crafted file could have blocked or crashed the app for a long time. Now only the parameters Chiffre itself has ever written are accepted (64 MiB, 1 lane, 6 or 3 passes), and after a timeout Chiffre stops with a message. | medium | 1.45.84 |
| Backup folder: the old backup was deleted before the new one was renamed; if renaming failed, Chiffre still reported success. If a storage location could never rename, the next run first deleted the temporary file, which was then the only complete backup. Now the backup is replaced without renaming: write and check a safety copy, overwrite and check the main file, only then delete the copy. Errors are reported, and a complete backup is always in the folder. | medium | 1.45.84 |
| Sharing: the 40 MB limit only covered images that were taken over. With many unreadable files each was tried, up to 20 × 30 MB could be read in total, a read could hang in another app, and a new share stopped the old one only at the next image. Now: at most 20 attempts, at most 120 MB read, no more reading when the budget is nearly full, cancelling and a 30-second time limit close the file being read, at most two shares at once. | medium | 1.45.84 |
| Attaching a PDF: the 40 MB limit for all page images only applied to sharing. It now applies here too, all or nothing. | medium | 1.45.84 |
| Pasted backup text had no size limit before parsing. It now has the same limit as a file (48 MB). | low | 1.45.84 |
| If converting an image failed, the decoded image stayed in memory until the next garbage collection. It is now always released at once. | low | 1.45.84 |
| Sharing decoded up to 16 instead of the planned 12 megapixels at once. This was meant for full quality, but since images are stored at 1280 px at most, it gained nothing. Now 12 megapixels. | note | 1.45.84 |

Each finding has its own checks: in the web app (rejected Argon2 parameters, timeout without recomputing, oversized text, releasing the image, messages) and in the Java test of the limits (attempts, total read, nearly full budget, cancelling and time limit on a hanging read). The backup folder replacement has its own Java test with a simulated storage location that injects faults, and is tested on the device with a USB stick.

### Follow-up review of the 1.45.83 draft

The same other AI reviewed the 1.45.83 draft (statically and with the Java test), together with the developer's own review with Claude.

| Finding | Severity | Fixed in |
|---|---|---|
| The new 120 MB limit for everything read could be exceeded: the check came only after a whole buffer had been read. In the test (110 MB used, file without size delivering 30 MB) 126 MB were read. Each read is now capped beforehand to what is left plus one byte; at most one byte is read beyond the limit. | medium | 1.45.84 |
| Backup folder: if the storage location reported no size, the written backup was not checked. It is now read back completely and compared byte by byte before the copy is deleted. | medium | 1.45.84 |
| Own review: the random test of the replacement found a case where, after several failures in a row (including a copy that could not be deleted), no complete backup was left, because an older copy was deleted before success. Now no existing file is deleted or overwritten before the whole replacement has worked. | medium | 1.45.84 |

### Review of the complete 1.45.83 source code

The same other AI reviewed the complete source code of the draft (statically and with the Java tests; browser tests and the Android build were not possible in its environment), together with the developer's own review with Claude. The two fixes above were confirmed. No access to note contents was found.

| Finding | Severity | Fixed in |
|---|---|---|
| Backups: the salt length was not limited. A crafted salt was decoded and copied into the memory of the computing core before the reference implementation rejected it; after that the page computed again itself. Salt (8 to 64 bytes) and IV (12 bytes) are now checked before anything is decoded, and the computing core checks salt and password length itself before it allocates memory. | medium | 1.45.84 |
| PDFs: opening had no cancellation signal, the file was not attached to the job with a time limit, and attaching through the file picker could not be cancelled. Both paths now open with a cancellation signal (30 seconds), the PDF is closed after 60 seconds, and whatever is rendered after that does not count. A new PDF and closing the app cancel. Own review: if Android's renderer itself hangs, it cannot be stopped from outside; the file picker would then have stayed blocked until a restart. Chiffre now gives up after 95 seconds, reports it and discards whatever arrives later. | medium | 1.45.84 |
| Normal image picking: the 100-megapixel limit only applied to sharing; an image was decoded without a prior check. Chiffre now reads the dimensions from the file first and rejects images that are too large and formats without readable dimensions without decoding them. Own review: the browser applies the downscaling to the image as rotated by EXIF; a rotated narrow strip would have been enlarged on top. This is fixed. | low | 1.45.84 |
| Backup folder: if the storage location threw an error when asked for the size, the run stopped instead of reading back. It now reads back completely and compares in that case too. | note | 1.45.84 |
| Old PBKDF2 backups were accepted with up to 2,000,000 iterations. Chiffre never wrote more than 600,000; that is now the limit. | note | 1.45.84 |

Each finding has its own checks: salts of 7, 65 and 100,000 bytes (rejected before the computing core allocates memory), iterations above 600,000, header dimensions for all supported formats, an image above 100 megapixels without decoding, a real JPEG with EXIF rotation, the decoding size in any rotation, the message for a hanging PDF. The Java test adds: a file no longer counts after cancelling or a timeout, and a storage location whose size query fails is read back.

### Second review of the complete 1.45.83 source code

The same other AI reviewed the revised version again (statically and with the Java tests; browser tests and the Android build were again not possible in its environment), together with the developer's own review with Claude. No access to note contents was found.

| Finding | Severity | Fixed in |
|---|---|---|
| AVIF/HEIC: the size was searched for rather than read, namely the largest "ispe" in the first 256 KiB. A small, false value at the front and the real one behind the image data would have bypassed the pixel limit. Chiffre now evaluates the file structure (meta, pitm, ipma, ispe) and takes the size of the primary image; if any other size in the file is above the limit, the file is rejected as well. If anything is unclear, it is rejected. | medium | 1.45.84 |
| Own review: if the first frame of a GIF sticks out beyond the size in the header, Chromium enlarges the whole image to it (tested: header 10 × 10, decoded 3000 × 2000). All frames now count with offset and size. | medium | 1.45.84 |
| Image picking: if scaled-down decoding failed, decoding was retried without scaling. Own review on this: Chromium decodes the whole image first even when scaling down (measured: 144-MP image, about 700 MB extra). The statement in the draft that at most 24 megapixels were decoded at once was therefore wrong. There is now no fallback for large images, and the limit when attaching is 64 instead of 100 megapixels (up to about 256 MB for one image). | medium | 1.45.84 |
| PDFs: a thread hanging in Android's renderer kept running after giving up, and further PDFs could start new threads. Page images created so far were deleted only when the thread came back. At most two PDF jobs now run at once (attaching and sharing together); one that was given up keeps counting until its thread ends. Page images are deleted at once when giving up; writing and deleting never run at the same time, and no file is created after that. Closing the app cancels all PDF jobs. | medium | 1.45.84 |
| Backup folder: if the storage location reported a size, only the size was compared; the same length with wrong content would have gone unnoticed. Every written file is now read back completely and compared. | note | 1.45.84 |

Each finding has its own checks: AVIF/HEIC with the real size behind the image data and a false one at the front, with 32-bit IDs, without a size for the primary image, with a duplicate or truncated meta, with conflicting values and with a huge additional image, plus two real AVIF files; GIF with a frame that sticks out, an animated one and a truncated one; the 64-MP limit; a failing scaled-down decode without fallback. In the Java test, exactly two of 50 simultaneous attempts get a PDF slot, a job that was given up does not release its slot, and the backup folder detects wrong content with the correct size. The memory measurement in Chromium was a one-off check and is not part of the automated tests.

## Reviews of 1.45.91 (December 2026)

### Before the release

Source: static review of the 1.45.91 draft by another AI, together with the developer's own review with Claude. No independent human review.

| Finding | Severity | Fixed in |
|---|---|---|
| Locking while notes were being added from a backup: the remaining images of the backup were still decrypted after the lock and only then discarded, so decrypted image data was briefly in memory after locking. Decrypting now stops after the current image. | low | 1.45.91 |
| First restore: if saving failed, the notes from the backup stayed in the app's memory although nothing had been saved. The previous state is now put back. | low | 1.45.91 |
| The Simple/Advanced switch was marked as a radio group, which makes screen readers expect arrow keys it did not support. It is now two toggle buttons that report whether they are pressed. | note | 1.45.91 |

Each finding has its own checks: locking during the import stops before the next image and returns nothing, a failed first restore leaves the previous state, and the switch reports its state in German and English.

### After the release

Source: static review of the published 1.45.91 source code by another AI (no test run, no build, no device test), together with the developer's own review with Claude. No independent human review. No weakness in encryption or vault handling was found.

| Finding | Severity | Fixed in |
|---|---|---|
| Release check: the check for GitHub Actions failed when there were no workflow files at all. In this project `.github/workflows/ci.yml` exists, so the check passed; the reviewed copy apparently lacked the hidden `.github` folder. The check is now split in two with clear messages: `ci.yml` must be there, and every workflow present may only read. | note | 1.45.92 |
| Security design: the example of the vault format still showed 3 Argon2id passes; new vaults use 6. The example now shows 6, and the test vector, which deliberately uses 3 passes, is marked as the older setting that Chiffre still opens. | note | 1.45.92 |
| Test documentation: `tests/README.md` and this page still said “more than 1900 checks”. Both now say more than 2000. Log files (`*.log`) are kept out of the repository so that an old log cannot be taken for a current result. | note | 1.45.92 |

## Review of 1.45.93 (December 2026)

Source: static review of the 1.45.93 source code by another AI in two rounds, together with the developer's own review with Claude. The reviewer ran the 132 Java checks (all passed) but not the app checks. No independent human review. No weakness in encryption or vault handling was found.

| Finding | Severity | Fixed in |
|---|---|---|
| Saving: if writing the vault to storage failed, for example because the space for the vault text was full, the app treated the save as successful. A new note left the editor and its draft was deleted; after deleting a note, the image cleanup could remove its images although the note was still stored and came back after a restart; changes counted as saved. Now a failed save is reported, the note stays at its stored state, editor text, drafts and images stay, and image and draft cleanup wait until a save has really succeeded. The notice names the full vault, not the device storage, which can still have plenty of space. | medium | 1.45.93 |
| Image database: no handler for a version change requested by a second connection. The app opens only one connection, so there is no effect. | note | not changed |
| Drafts: if Android ends the app while a draft is being encrypted, the most recent draft can be missing. This remaining risk cannot be ruled out completely. | note | not changed |

The fix has its own checks with simulated full storage: new note, editing, deleting a note with images and deleting the note open in the editor, ticking, colour, multi-select, another kind of storage error, English, a restart, and normal saving once there is space again.
