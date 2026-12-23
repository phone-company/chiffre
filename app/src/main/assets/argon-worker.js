// Rechnet Argon2id abseits der Oberfläche, damit beim Entsperren nichts einfriert.
// Bekommt von der Seite das fertig übersetzte Modul, die Passwort-Bytes und das Salz und liefert 32 Bytes zurück.
// Kein Netz, kein Speicher, kein Zugriff auf Notizen. Der Rechenkern ist derselbe wie in index.html (argonRun); ein Test vergleicht beide.
"use strict";
function argonRun(mod, pwb, salt, m, t, p) {
  // Eingaben prüfen, bevor Speicher wächst oder etwas kopiert wird: Salz 8 bis 64 Bytes, Passwort höchstens 4096 (wie im C-Teil)
  if (!(salt instanceof Uint8Array) || salt.length < 8 || salt.length > 64 || !(pwb instanceof Uint8Array) || pwb.length > 4096) throw new Error("argon2-eingabe");
  // Nur die Werte, die Chiffre wirklich nutzt: Tresore mit 64 MiB und 6 (seit 1.45.38) oder 3 Durchläufen, dazu der Selbsttest mit 8 KiB
  // und 1 Durchlauf (ohne ihn ließe sich der Rechenkern nicht prüfen). Alles andere wird abgelehnt, bevor Speicher angefordert wird.
  if (p !== 1 || !((m === 65536 && (t === 6 || t === 3)) || (m === 8 && t === 1))) throw new Error("argon2-parameter");
  const x = new WebAssembly.Instance(mod, {}).exports;   // frische Instanz je Aufruf: der Speicher wird danach freigegeben
  let u8 = null, io = 0, need = 0, ok = false;
  try {
    const mp = 4 * p * Math.floor(m / (4 * p));
    need = x.mem_base() + mp * 1024; const have = x.memory.buffer.byteLength;
    if (need > have) x.memory.grow(Math.ceil((need - have) / 65536));
    io = x.io_ptr(); u8 = new Uint8Array(x.memory.buffer);
    u8.fill(0, io, io + 4352); u8.set(pwb, io); u8.set(salt, io + 4096);
    if (x.argon2id(pwb.length, salt.length, t, m, p, 32) !== 0) throw new Error("argon2");
    const out = u8.slice(io + 4160, io + 4192);   // Kopie; das Original löscht gleich das finally
    ok = true; return out;
  } finally {
    // Passwort, Salz und Ergebnis im Eingabebereich überschreiben, auch nach einem Fehler oder Abbruch der Rechnung.
    // Den Arbeitsspeicher (die 64 MiB) löscht der C-Teil nach einer erfolgreichen Rechnung selbst (finalize → free_memory → clear_internal_memory).
    // Auf Fehlerwegen nach dem Anlegen tut er das nicht (argon2_ctx kehrt dann vor finalize zurück, ebenso bei einem Abbruch der WebAssembly-Ausführung):
    // dann löschen wir ihn hier.
    if (u8) { u8.fill(0, io, io + 4352); if (!ok) u8.fill(0, x.mem_base(), Math.min(need, u8.length)); }
  }
}
self.onmessage = e => {
  const d = e.data || {};
  let out = null;
  try {
    if (d.mod instanceof WebAssembly.Module && d.pwb instanceof Uint8Array && d.salt instanceof Uint8Array &&
        Number.isInteger(d.m) && Number.isInteger(d.t) && Number.isInteger(d.p)) out = argonRun(d.mod, d.pwb, d.salt, d.m, d.t, d.p);
  } catch (err) { out = null; }
  try { if (d.pwb && d.pwb.fill) d.pwb.fill(0); } catch (err) {}
  self.postMessage(out ? { ok: true, out } : { ok: false });
};
