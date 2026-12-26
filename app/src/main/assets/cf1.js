"use strict";
/* CF1 (seit 1.47.0): Austauschformat für eine einzelne Notiz, gedacht für einen QR-Code. Diese Datei enthält nur das Format,
   ohne Kryptografie und ohne Oberfläche: Base45, Kopf, innerer Rahmen, Grenzen, Passphrase in Normalform. Die Verschlüsselung
   (Argon2id und AES-256-GCM) liegt in app.js und nutzt dort die vorhandenen Funktionen. Beschrieben in docs/CF1.md.

   Code:        "CF1:" + Base45(Nutzdaten)                         (RFC 9285, QR-Alphanumerik)
   Nutzdaten:   [0] Version 0x01 · [1] KDF-Preset 0x01 · [2..17] Salt (16) · [18..29] Nonce (12) · [30..] Chiffrat + Tag (16)
                Die 30 Kopf-Bytes sind die AAD von AES-GCM.
   Klartext:    [0] Flags (Bit 0: komprimiert, Bit 1: Titel; andere Bits verboten) · Rumpf
   Rumpf:       [Titellänge UInt16 BE · Titel UTF-8, nur mit Bit 1] · Text UTF-8;  mit Bit 0 als deflate-raw */
const CF1 = (() => {
  const PREFIX = "CF1:", VERSION = 1, KDF_STD = 1;
  const SALT = 16, NONCE = 12, TAG = 16, HEAD = 2 + SALT + NONCE, MIN = HEAD + TAG + 1;   // mindestens ein Byte Klartext (die Flags)
  const STD_MAX = 800, ABS_MAX = 1200;      // Nutzdaten in Bytes: Standard beim Erzeugen, absolute Obergrenze überall
  const PLAIN_MAX = 16384;                  // entpackter Rumpf höchstens so groß
  const TITLE_MAX = 1000;                   // Titel in Bytes
  const CODE_MAX = PREFIX.length + Math.ceil(ABS_MAX / 2) * 3;
  // Argon2id-Werte je Preset. Nur 0x01, genau wie beim Tresor: 64 MiB, 6 Durchläufe, 1 Thread, 32 Bytes.
  const KDF = { 1: { m: 65536, t: 6, p: 1, len: 32 } };
  const F_DEFLATE = 1, F_TITLE = 2, F_KNOWN = 3;
  const A45 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:";

  function fail(code) { const e = new Error("cf1-" + code); e.cf1 = code; return e; }

  function b45enc(u8) {
    let s = "";
    for (let i = 0; i + 1 < u8.length; i += 2) {
      let n = u8[i] * 256 + u8[i + 1];
      const c = n % 45; n = (n - c) / 45; const d = n % 45, e = (n - d) / 45;
      s += A45[c] + A45[d] + A45[e];
    }
    if (u8.length % 2) { const n = u8[u8.length - 1]; s += A45[n % 45] + A45[(n - n % 45) / 45]; }
    return s;
  }
  // Streng nach RFC 9285: nur die 45 Zeichen, Länge nicht 1 mod 3, kein Wert über 65535 bzw. 255
  function b45dec(s) {
    if (typeof s !== "string" || s.length % 3 === 1) throw fail("base45");
    const v = new Array(s.length);
    for (let i = 0; i < s.length; i++) { const k = A45.indexOf(s[i]); if (k < 0) throw fail("base45"); v[i] = k; }
    const out = new Uint8Array(Math.floor(s.length / 3) * 2 + (s.length % 3 ? 1 : 0));
    let o = 0;
    for (let i = 0; i < v.length; i += 3) {
      if (i + 2 < v.length) {
        const n = v[i] + v[i + 1] * 45 + v[i + 2] * 2025;
        if (n > 65535) throw fail("base45");
        out[o++] = n >> 8; out[o++] = n & 255;
      } else {
        const n = v[i] + v[i + 1] * 45;
        if (n > 255) throw fail("base45");
        out[o++] = n;
      }
    }
    return out;
  }

  /** Kopf (die AAD) aus Preset, Salt und Nonce */
  function header(kdf, salt, nonce) {
    if (!KDF[kdf] || !(salt instanceof Uint8Array) || salt.length !== SALT || !(nonce instanceof Uint8Array) || nonce.length !== NONCE) throw fail("kopf");
    const h = new Uint8Array(HEAD);
    h[0] = VERSION; h[1] = kdf; h.set(salt, 2); h.set(nonce, 2 + SALT);
    return h;
  }

  function encode(head, ct, max) {
    const lim = Math.min(ABS_MAX, max || STD_MAX);
    const n = head.length + ct.length;
    if (n > lim) { const e = fail("zu-gross"); e.size = n; e.max = lim; throw e; }
    const all = new Uint8Array(n); all.set(head); all.set(ct, head.length);
    return PREFIX + b45enc(all);
  }

  /** Code prüfen und zerlegen, noch ohne Passphrase. Wirft bei allem, was nicht genau CF1 Version 1 mit bekanntem Preset ist. */
  function decode(code) {
    if (typeof code !== "string") throw fail("kein-cf1");
    const s = code.trim();
    if (!s.startsWith(PREFIX)) throw fail("kein-cf1");
    if (s.length > CODE_MAX) throw fail("zu-gross");
    const all = b45dec(s.slice(PREFIX.length));
    if (all.length > ABS_MAX) throw fail("zu-gross");
    if (all.length < MIN) throw fail("zu-kurz");
    if (all[0] !== VERSION) throw fail("version");
    if (!KDF[all[1]]) throw fail("kdf");
    return { kdf: all[1], params: KDF[all[1]], head: all.slice(0, HEAD), salt: all.slice(2, 2 + SALT), nonce: all.slice(2 + SALT, HEAD), ct: all.slice(HEAD) };
  }

  /** Sieht der Text wie ein CF1-Code aus? (für Einfügen und Teilen; geprüft wird erst beim Öffnen) */
  function looks(s) { return typeof s === "string" && /^\s*CF1:[0-9A-Z $%*+\-./:]+\s*$/.test(s) && s.trim().length <= CODE_MAX; }

  // Ohne CompressionStream("deflate-raw") (sehr altes WebView) gibt es null zurück: der Code wird dann unkomprimiert gebaut.
  async function deflate(u8) {
    let cs;
    try { if (typeof CompressionStream !== "function") return null; cs = new CompressionStream("deflate-raw"); } catch (e) { return null; }
    try { return new Uint8Array(await new Response(new Blob([u8]).stream().pipeThrough(cs)).arrayBuffer()); } catch (e) { return null; }
  }
  // Entpacken mit fester Obergrenze: bricht ab, sobald mehr als PLAIN_MAX Bytes entstehen. Kaputte Daten (auch Reste nach dem Ende) werfen.
  async function inflate(u8) {
    // Ohne DecompressionStream("deflate-raw") lässt sich ein komprimierter Code hier nicht öffnen. Der Code ist dabei nicht
    // beschädigt; eigener Fehler, damit die Meldung das richtig sagt.
    let ds;
    try { if (typeof DecompressionStream !== "function") throw 0; ds = new DecompressionStream("deflate-raw"); } catch (e) { throw fail("kompression-fehlt"); }
    const rd = new Blob([u8]).stream().pipeThrough(ds).getReader();
    const parts = []; let n = 0;
    try {
      for (;;) {
        let r;
        try { r = await rd.read(); } catch (e) { throw fail("kompression"); }
        if (r.done) break;
        n += r.value.length;
        if (n > PLAIN_MAX) throw fail("zu-gross");
        parts.push(r.value);
      }
    } finally { try { rd.cancel(); } catch (e) {} }
    const out = new Uint8Array(n); let o = 0;
    for (const p of parts) { out.set(p, o); o += p.length; }
    return out;
  }

  const utf8 = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  function text(u8) { try { return utf8.decode(u8); } catch (e) { throw fail("utf8"); } }

  /** Klartext bauen. Komprimiert nur, wenn es dadurch kleiner wird. */
  async function frame(note) {
    const title = String(note && note.title || ""), body = String(note && note.text || "");
    if (!title.trim() && !body.trim()) throw fail("leer");
    const tb = new TextEncoder().encode(title), xb = new TextEncoder().encode(body);
    if (tb.length > TITLE_MAX) throw fail("titel");
    const raw = new Uint8Array((tb.length ? 2 + tb.length : 0) + xb.length);
    if (raw.length > PLAIN_MAX) throw fail("zu-gross");
    let o = 0;
    if (tb.length) { raw[0] = tb.length >> 8; raw[1] = tb.length & 255; raw.set(tb, 2); o = 2 + tb.length; }
    raw.set(xb, o);
    let flags = tb.length ? F_TITLE : 0, rump = raw;
    const z = await deflate(raw);
    if (z && z.length < raw.length) { flags |= F_DEFLATE; rump = z; }
    const out = new Uint8Array(1 + rump.length); out[0] = flags; out.set(rump, 1);
    return out;
  }

  /** Klartext lesen: Flags, Länge, UTF-8 und Kompression streng prüfen */
  async function unframe(pt) {
    if (!(pt instanceof Uint8Array) || pt.length < 1) throw fail("rahmen");
    const flags = pt[0];
    if (flags & ~F_KNOWN) throw fail("rahmen");
    let rump = pt.subarray(1);
    if (flags & F_DEFLATE) rump = await inflate(rump);
    if (rump.length > PLAIN_MAX) throw fail("zu-gross");
    let title = "", o = 0;
    if (flags & F_TITLE) {
      if (rump.length < 2) throw fail("rahmen");
      const n = rump[0] * 256 + rump[1];
      if (n < 1 || n > TITLE_MAX || 2 + n > rump.length) throw fail("rahmen");
      title = text(rump.subarray(2, 2 + n)); o = 2 + n;
    }
    const body = text(rump.subarray(o));
    if (!title.trim() && !body.trim()) throw fail("leer");
    return { title, text: body };
  }

  /** Passphrase in Normalform: genau fünf Wörter aus den Listen, klein, durch je ein Leerzeichen getrennt.
      Beim Eingeben gelten Leerzeichen, Bindestriche und Zeilenumbrüche als Trenner. Sonst null. */
  function phrase(s, has) {
    if (typeof s !== "string" || s.length > 200) return null;
    const w = s.normalize("NFC").toLowerCase().split(/[\s\-–—_.,;]+/).filter(Boolean);
    if (w.length !== 5 || !w.every(x => has(x))) return null;
    return w.join(" ");
  }

  return { PREFIX, VERSION, KDF_STD, KDF, SALT, NONCE, TAG, HEAD, MIN, STD_MAX, ABS_MAX, PLAIN_MAX, TITLE_MAX, CODE_MAX,
    b45enc, b45dec, header, encode, decode, looks, frame, unframe, phrase, fail };
})();
