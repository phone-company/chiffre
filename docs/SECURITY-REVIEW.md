# Chiffre: review log

*Deutsch: [SECURITY-REVIEW.de.md](SECURITY-REVIEW.de.md)*

This page lists openly which weaknesses were found in Chiffre, how serious they were and in which version they were fixed. Chiffre is a one-person project and has **not been independently audited**. The entries come from own reviews and from outside reports; the source is given for each.

If you find something, please report it as described in [SECURITY.md](../SECURITY.md).

## How Chiffre is checked

- **Automated checks:** more than 1600 checks before every release, public in the [`tests/`](../tests/README.md) folder. Every fixed bug gets its own check so it does not come back.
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
