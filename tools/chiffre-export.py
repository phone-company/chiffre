#!/usr/bin/env python3
"""Chiffre-Sicherung am Computer öffnen und als lesbare Dateien ablegen, ohne die App.
Open a Chiffre backup on a computer and write it out as readable files, without the app.

  python3 tools/chiffre-export.py SICHERUNG.json [ZIELORDNER] [--en]

Das Passwort wird abgefragt (oder als eine Zeile über stdin), nie als Argument übergeben. Ergebnis im Zielordner (Standard: chiffre-export):
  notizen.md          alle Notizen als Markdown, mit Datum, Ablauf, Erinnerung und Status
  bilder/             die Bilder in voller Größe (JPEG), in der Markdown-Datei verlinkt
  zeichnungen/        die Zeichnungen als SVG, ebenfalls verlinkt
  pdf/                angehängte PDFs, aus ihren Seitenbildern wieder zusammengesetzt (Chiffre speichert Seiten als
                      Bilder: das PDF sieht aus wie das Original, der Text darin ist aber nicht markierbar)
Lese-und-weg-Notizen werden nicht ausgegeben, wie in der App (nur gezählt).

The password is asked for (or read as one line from stdin), never passed as an argument. Output in the target folder (default: chiffre-export):
notes.md, images/ (JPEG), drawings/ (SVG), pdf/ (attached PDFs rebuilt from their page images, text not selectable). Read-once notes are left out, as in the app (only counted).

ACHTUNG / WARNING: Der Zielordner ist unverschlüsselt. / The target folder is unencrypted.

Braucht / needs: Python 3.8+ und / and  pip install "cryptography>=44"
Format: docs/SECURITY-DESIGN.md (Tresor und Sicherung / vault and backup). Unabhängig von der App geschrieben,
geprüft gegen echte Sicherungen der App (tests/test_chiffre.py)."""
import base64, getpass, json, os, re, sys, unicodedata
from datetime import datetime

try:
    from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
except ImportError:
    sys.exit('Bitte zuerst installieren / please install first:  pip install "cryptography>=44"')

MAX_FILE = 64 * 1024 * 1024
A2_PROFILES = [(65536, 6, 1), (65536, 3, 1)]   # nur, was Chiffre selbst je geschrieben hat / only what Chiffre ever wrote
NEVER = 8640000000000000
REPEAT_MAX = {"day": 31, "week": 12, "month": 12, "year": 10}
DRAW_W, DRAW_H = 1000, 1200
DRAW_COLORS = ["#202124", "#e53935", "#1e88e5", "#43a047", "#fb8c00"]
DRAW_WIDTHS = [4, 9, 20]

T = {
    "de": {
        "head": "Chiffre – Export", "at": "Exportiert am {d}", "one": "1 Notiz", "many": "{n} Notizen",
        "plain": "Unverschlüsselt. Lese-und-weg-Notizen sind nicht enthalten.", "burnSkipped": "Nicht ausgegeben: {n} Lese-und-weg-Notiz(en).",
        "untitled": "Ohne Titel", "created": "Erstellt: {d}", "edited": "Bearbeitet: {d}", "never": "Ohne Ablauf",
        "expired": "Abgelaufen: {d}", "expires": "Läuft ab: {d}", "auto": "löscht automatisch", "remind": "Erinnerung: {d}",
        "status": "Status: {s}", "done": "erledigt", "pinned": "angeheftet", "locked": "gesperrt",
        "img": "Bild", "draw": "Zeichnung", "imgMissing": "Bild fehlt in der Sicherung",
        "rep1": {"day": "täglich", "week": "wöchentlich", "month": "monatlich", "year": "jährlich"},
        "repN": {"day": "alle {n} Tage", "week": "alle {n} Wochen", "month": "alle {n} Monate", "year": "alle {n} Jahre"},
        "md": "notizen.md", "imgDir": "bilder", "drawDir": "zeichnungen", "pdfDir": "pdf", "pdf": "PDF", "pages": "{n} Seiten",
        "pw": "Passwort der Sicherung: ", "badFile": "Das ist keine gültige Chiffre-Sicherung.", "badPw": "Falsches Passwort oder beschädigte Sicherung.",
        "exists": "Der Zielordner {p} ist nicht leer. Bitte einen neuen Ordner angeben.", "big": "Die Datei ist zu groß.",
        "work": "Einen Moment, das Passwort wird geprüft (Argon2id, 64 MiB) …", "kdf": "Diese Sicherung nutzt Einstellungen, die das Programm nicht kennt.",
        "ok": "Fertig: {n} Notiz(en) in {p}", "warn": "Achtung: Der Ordner ist unverschlüsselt. Lösche ihn, wenn du ihn nicht mehr brauchst.",
        "damaged": "Nicht lesbar (beschädigt): {n} Bild(er).",
    },
    "en": {
        "head": "Chiffre – Export", "at": "Exported on {d}", "one": "1 note", "many": "{n} notes",
        "plain": "Unencrypted. Read-once notes are not included.", "burnSkipped": "Left out: {n} read-once note(s).",
        "untitled": "Untitled", "created": "Created: {d}", "edited": "Edited: {d}", "never": "No expiry",
        "expired": "Expired: {d}", "expires": "Expires: {d}", "auto": "deletes automatically", "remind": "Reminder: {d}",
        "status": "Status: {s}", "done": "done", "pinned": "pinned", "locked": "locked",
        "img": "Image", "draw": "Drawing", "imgMissing": "image missing from the backup",
        "rep1": {"day": "daily", "week": "weekly", "month": "monthly", "year": "yearly"},
        "repN": {"day": "every {n} days", "week": "every {n} weeks", "month": "every {n} months", "year": "every {n} years"},
        "md": "notes.md", "imgDir": "images", "drawDir": "drawings", "pdfDir": "pdf", "pdf": "PDF", "pages": "{n} pages",
        "pw": "Backup password: ", "badFile": "This is not a valid Chiffre backup.", "badPw": "Wrong password or damaged backup.",
        "exists": "The target folder {p} is not empty. Please give a new folder.", "big": "The file is too large.",
        "work": "One moment, checking the password (Argon2id, 64 MiB) …", "kdf": "This backup uses settings this program does not know.",
        "ok": "Done: {n} note(s) in {p}", "warn": "Warning: the folder is unencrypted. Delete it when you no longer need it.",
        "damaged": "Not readable (damaged): {n} image(s).",
    },
}


class Fail(Exception):
    pass


def b64(s):
    if not isinstance(s, str) or len(s) % 4 or not re.fullmatch(r"[A-Za-z0-9+/]*={0,2}", s):
        raise Fail("badFile")
    return base64.b64decode(s)


def valid(v):
    """Wie validVault in der App / like validVault in the app."""
    if not isinstance(v, dict) or not all(isinstance(v.get(k), str) and v[k] for k in ("salt", "iv", "ct")):
        return False
    try:
        salt, iv = b64(v["salt"]), b64(v["iv"])
    except Fail:
        return False
    if not 8 <= len(salt) <= 64 or len(iv) != 12:
        return False
    if v.get("v") == 1:
        it = v.get("iter")
        return isinstance(it, int) and not isinstance(it, bool) and 1000 <= it <= 600000
    if v.get("v") == 2:
        return v.get("kdf") == "argon2id" and (v.get("m"), v.get("t"), v.get("p")) in A2_PROFILES
    return False


def derive(pw, v):
    salt = b64(v["salt"])
    if v["v"] == 2:
        return Argon2id(salt=salt, length=32, iterations=v["t"], lanes=v["p"], memory_cost=v["m"]).derive(pw.encode("utf-8"))
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=v["iter"]).derive(pw.encode("utf-8"))


def aad(v):
    if v["v"] != 2:
        return None
    return ("chiffre-vault-v2|%s|%d|%d|%d|%s" % (v["kdf"], v["m"], v["t"], v["p"], v["salt"])).encode("utf-8")


def unseal(pw, v):
    """Wie unsealPw: erst genau das Eingegebene, dann die andere Schreibweise von Umlauten (NFC/NFD)."""
    tries = [pw]
    for f in ("NFC", "NFD"):
        alt = unicodedata.normalize(f, pw)
        if alt != pw:
            tries.append(alt)
            break
    for p in tries:
        k = derive(p, v)
        try:
            pt = AESGCM(k).decrypt(b64(v["iv"]), b64(v["ct"]), aad(v))
        except InvalidTag:
            continue
        return k, json.loads(pt.decode("utf-8"))
    raise Fail("badPw")


def open_img(k, iid, kind, o):
    if not isinstance(o, dict) or o.get("a") not in (None, 1):
        return None
    try:
        return AESGCM(k).decrypt(b64(o["iv"]), b64(o["ct"]), ("chiffre-img-v1|%s|%s" % (kind, iid)).encode("utf-8") if o.get("a") == 1 else None)
    except (InvalidTag, Fail, KeyError, ValueError):
        return None


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x


def fmt(ts, lang):
    d = datetime.fromtimestamp(ts / 1000)
    return d.strftime("%d.%m.%Y, %H:%M" if lang == "de" else "%d/%m/%Y, %H:%M")


def repeat_label(r, t):
    m = re.fullmatch(r"(day|week|month|year)(?::(\d{1,2}))?", r if isinstance(r, str) else "")
    if not m:
        return ""
    k = int(m.group(2) or 1)
    if not 1 <= k <= REPEAT_MAX[m.group(1)]:
        return ""
    return t["rep1"][m.group(1)] if k == 1 else t["repN"][m.group(1)].format(n=k)


HEAD_LINE = re.compile(r"^\s*#\s+(.*\S.*)$")
CK_LINE = re.compile(r"^\s*\[( |x|X)\]( |$)")


def split_title(text):
    lines = text.split("\n")
    i = next((j for j, x in enumerate(lines) if x.strip()), -1)
    m = HEAD_LINE.match(lines[i]) if i >= 0 else None
    if not m:
        return "", text
    return m.group(1), re.sub(r"^\n+", "", "\n".join(lines[i + 1:]))


def md_body(text):
    out = []
    for l in text.split("\n"):
        ck = re.match(r"^(\s*)\[( |x|X)\]( |$)(.*)$", l)
        hd = re.match(r"^\s*#{1,6}\s+(.*\S.*)$", l)
        out.append(ck.group(1) + "- [" + (" " if ck.group(2) == " " else "x") + "] " + ck.group(4) if ck else "### " + hd.group(1) if hd else l)
    return "\n".join(out).rstrip()


def draw_svg(d):
    if not isinstance(d, dict) or not isinstance(d.get("s"), list):
        return None
    paths = []
    for s in d["s"][:3000]:
        if not isinstance(s, dict) or not isinstance(s.get("p"), list):
            continue
        c = s.get("c") if isinstance(s.get("c"), int) and 0 <= s["c"] < len(DRAW_COLORS) else 0
        w = s.get("w") if isinstance(s.get("w"), int) and 0 <= s["w"] < len(DRAW_WIDTHS) else 1
        p = s["p"]
        pts = [(max(0, min(DRAW_W, round(p[i]))), max(0, min(DRAW_H, round(p[i + 1])))) for i in range(0, min(len(p), 16000) - 1, 2) if num(p[i]) and num(p[i + 1])]
        if not pts:
            continue
        if len(pts) == 1:
            pts.append(pts[0])
        dd = "M" + " L".join("%d %d" % xy for xy in pts)
        paths.append('<path d="%s" stroke="%s" stroke-width="%d" fill="none" stroke-linecap="round" stroke-linejoin="round"/>' % (dd, DRAW_COLORS[c], DRAW_WIDTHS[w]))
    if not paths:
        return None
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d"><rect width="100%%" height="100%%" fill="#ffffff"/>%s</svg>\n'
            % (DRAW_W, DRAW_H, DRAW_W // 2, DRAW_H // 2, "".join(paths)))


def jpeg_info(b):
    """Breite, Höhe und Farbkanäle eines JPEG aus dem SOF-Abschnitt, None wenn es keins ist."""
    if len(b) < 4 or b[0] != 0xFF or b[1] != 0xD8:
        return None
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        m = b[i + 1]
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        ln = (b[i + 2] << 8) | b[i + 3]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w, comp = (b[i + 5] << 8) | b[i + 6], (b[i + 7] << 8) | b[i + 8], b[i + 9]
            return (w, h, comp) if w and h and comp in (1, 3, 4) else None
        i += 2 + ln
    return None


def pdf_from_jpegs(pages):
    """Ein schlichtes PDF aus JPEG-Seiten (unverändert eingebettet), jede Seite 595 pt breit, Höhe im Seitenverhältnis."""
    objs = []
    kids = []
    for (b, (w, h, comp)) in pages:
        pw, ph = 595.0, round(595.0 * h / w, 2)
        cs = {1: "/DeviceGray", 3: "/DeviceRGB", 4: "/DeviceCMYK"}[comp]
        img = b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace %s /BitsPerComponent 8 /Filter /DCTDecode%s /Length %d >>\nstream\n" % (
            w, h, cs.encode(), b" /Decode [1 0 1 0 1 0 1 0]" if comp == 4 else b"", len(b)) + b + b"\nendstream"
        objs.append(img)
        ii = len(objs) + 2
        content = ("q %.2f 0 0 %.2f 0 0 cm /Im0 Do Q" % (pw, ph)).encode()
        objs.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
        ci = len(objs) + 2
        objs.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /XObject << /Im0 %d 0 R >> >> /Contents %d 0 R >>" % (pw, ph, ii, ci)).encode())
        kids.append(len(objs) + 2)
    allobjs = [b"<< /Type /Catalog /Pages 2 0 R >>", ("<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join("%d 0 R" % k for k in kids), len(kids))).encode()] + objs
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offs = []
    for n, o in enumerate(allobjs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % n + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(allobjs) + 1)
    for o in offs:
        out += b"%010d 00000 n \n" % o
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(allobjs) + 1, x)
    return bytes(out)


def run(src, dst, lang):
    t = T[lang]
    if os.path.getsize(src) > MAX_FILE:
        raise Fail("big")
    try:
        with open(src, "r", encoding="utf-8") as f:
            v = json.loads(f.read().strip())
    except (ValueError, UnicodeDecodeError):
        raise Fail("badFile")
    if isinstance(v, dict) and v.get("v") == 2 and (v.get("m"), v.get("t"), v.get("p")) not in A2_PROFILES and v.get("kdf") == "argon2id":
        raise Fail("kdf")
    if not valid(v):
        raise Fail("badFile")
    if os.path.isdir(dst) and os.listdir(dst):
        print(t["exists"].format(p=dst), file=sys.stderr)
        sys.exit(2)
    pw = getpass.getpass(t["pw"]) if sys.stdin.isatty() else sys.stdin.readline().rstrip("\r\n")   # umgeleitet: eine Zeile von stdin / piped: one line
    if v["v"] == 2:
        print(t["work"], file=sys.stderr)
    k, data = unseal(pw, v)
    pw = None
    if not isinstance(data, list):
        raise Fail("badFile")
    notes = [n for n in data if isinstance(n, dict) and isinstance(n.get("text"), str) and num(n.get("created")) and num(n.get("expires"))]
    burn = [n for n in notes if n.get("burn") in ("close", "hour")]
    keep = [n for n in notes if n not in burn]
    # Reihenfolge wie die Standardsortierung der App: Erledigtes unten, Angeheftetes oben, sonst zuletzt bearbeitet zuerst
    keep.sort(key=lambda n: (n.get("done") is True, n.get("pinned") is not True, -max(n.get("edited") or 0, n["created"]), n["expires"]))
    imgs = v.get("imgs") if isinstance(v.get("imgs"), dict) else {}
    os.makedirs(dst, exist_ok=True)
    now = datetime.now().timestamp() * 1000
    out = ["# " + t["head"], "", t["at"].format(d=fmt(now, lang)) + " · " + (t["one"] if len(keep) == 1 else t["many"].format(n=len(keep))), t["plain"]]
    if burn:
        out.append(t["burnSkipped"].format(n=len(burn)))
    out.append("")
    damaged = 0
    for no, n in enumerate(keep, 1):
        title, body = split_title(n["text"])
        if not title:
            ls = body.split("\n")
            i = next((j for j, x in enumerate(ls) if x.strip()), -1)
            first = ls[i].strip() if i >= 0 else ""
            if first and len(first) <= 60 and not CK_LINE.match(ls[i]):
                title, body = first, re.sub(r"^\n+", "", "\n".join(ls[i + 1:]))
            elif first:
                title = re.sub(r"^\[( |x|X)\]\s*", "", first)[:57] + "…"
        meta = [t["created"].format(d=fmt(n["created"], lang))]
        if num(n.get("edited")) and n["edited"] > 0:
            meta.append(t["edited"].format(d=fmt(n["edited"], lang)))
        auto = n.get("auto") is True and not n.get("locked")
        if n["expires"] >= NEVER:
            meta.append(t["never"])
        else:
            meta.append((t["expired"] if n["expires"] <= now else t["expires"]).format(d=fmt(n["expires"], lang)) + (" (" + t["auto"] + ")" if auto else ""))
        if num(n.get("remind")) and n["remind"] > 0:
            rl = repeat_label(n.get("repeat"), t)
            meta.append(t["remind"].format(d=fmt(n["remind"], lang)) + (" (" + rl + ")" if rl else ""))
        flags = [t[x] for x in ("done", "pinned", "locked") if n.get(x) is True]
        if flags:
            meta.append(t["status"].format(s=", ".join(flags)))
        out += ["---", "", "## " + re.sub(r"\s+", " ", title or t["untitled"]), ""] + ["- " + m for m in meta] + [""]
        b = md_body(body)
        if b:
            out += [b, ""]
        ids = [x for x in (n.get("img") or []) if isinstance(x, str)][:200]
        # PDFs: Chiffre speichert jede Seite als Bild; die Gruppen in n.pdf sagen, welche Bilder in welcher Reihenfolge ein PDF waren
        groups = [[x for x in g if isinstance(x, str) and x in ids] for g in (n.get("pdf") or []) if isinstance(g, list)]
        groups = [g for g in groups if g]
        inpdf = set()
        dec = {}
        def get(iid):
            if iid not in dec:
                rec = imgs.get(iid) if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", iid) else None
                dec[iid] = (open_img(k, iid, "f", rec.get("f")) if isinstance(rec, dict) else None, isinstance(rec, dict))
            return dec[iid]
        for gi, g in enumerate(groups, 1):
            pages = [(get(i)[0], jpeg_info(get(i)[0] or b"")) for i in g]
            if not all(b is not None and info for b, info in pages):
                continue   # eine Seite fehlt oder ist kein JPEG: die Seiten kommen dann einzeln als Bilder
            name = "%03d-%d.pdf" % (no, gi)
            os.makedirs(os.path.join(dst, t["pdfDir"]), exist_ok=True)
            with open(os.path.join(dst, t["pdfDir"], name), "wb") as f:
                f.write(pdf_from_jpegs(pages))
            out += ["[%s %d (%s)](%s/%s)" % (t["pdf"], gi, t["pages"].format(n=len(g)), t["pdfDir"], name), ""]
            inpdf.update(g)
        for j, iid in enumerate(ids, 1):
            if iid in inpdf:
                continue
            raw, known = get(iid)
            rec = {} if known else None
            if raw is None:
                if isinstance(rec, dict):
                    damaged += 1
                out += ["*" + t["img"] + " " + str(j) + ": " + t["imgMissing"] + "*", ""]
                continue
            name = "%03d-%d.jpg" % (no, j)
            os.makedirs(os.path.join(dst, t["imgDir"]), exist_ok=True)
            with open(os.path.join(dst, t["imgDir"], name), "wb") as f:
                f.write(raw)
            out += ["![%s %d](%s/%s)" % (t["img"], j, t["imgDir"], name), ""]
        svg = draw_svg(n.get("draw"))
        if svg:
            name = "%03d.svg" % no
            os.makedirs(os.path.join(dst, t["drawDir"]), exist_ok=True)
            with open(os.path.join(dst, t["drawDir"], name), "w", encoding="utf-8") as f:
                f.write(svg)
            out += ["![%s](%s/%s)" % (t["draw"], t["drawDir"], name), ""]
    with open(os.path.join(dst, t["md"]), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(t["ok"].format(n=len(keep), p=dst))
    if damaged:
        print(t["damaged"].format(n=damaged))
    print(t["warn"])


def main(argv):
    lang = "en" if "--en" in argv else "de"
    args = [a for a in argv if a != "--en"]
    if not args or args[0] in ("-h", "--help") or len(args) > 2:
        print(__doc__)
        return 0 if args and args[0] in ("-h", "--help") else 2
    try:
        run(args[0], args[1] if len(args) > 1 else "chiffre-export", lang)
    except Fail as e:
        print(T[lang][e.args[0]], file=sys.stderr)
        return 1
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
