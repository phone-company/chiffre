"use strict";
/* QR-Erzeuger (seit 1.47.0), nur für CF1-Codes: Alphanumerik-Modus, Fehlerkorrektur M, Versionen 1 bis 40, nach ISO/IEC 18004.
   Ohne Abhängigkeiten, ohne Netz, ohne Zufall: gleiche Eingabe, gleiches Bild. Aufbau wie bei der bekannten Referenz von
   Project Nayuki (Reed-Solomon über GF(256) mit 0x11D, Verschachtelung der Blöcke, Masken 0 bis 7, Strafpunkte nach Norm).
   Geprüft wird jedes erzeugte Bild in den Tests mit einem unabhängigen Leser (OpenCV), für alle Versionen.
   QR.make(text) → { size, version, dark(x, y) } oder wirft, wenn der Text nicht alphanumerisch ist oder zu lang. QR.svg(qr) → SVG-Text. */
const QR = (() => {
  const A45 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:";
  // Fehlerkorrektur M: Prüfbytes je Block und Zahl der Blöcke, Version 1 bis 40
  const ECC = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28];
  const BLOCKS = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49];
  const FORMAT_M = 0;   // Bits der Stufe M im Formatfeld

  function rawModules(v) {
    let r = (16 * v + 128) * v + 64;
    if (v >= 2) { const n = Math.floor(v / 7) + 2; r -= (25 * n - 10) * n - 55; if (v >= 7) r -= 36; }
    return r;
  }
  const dataBytes = v => Math.floor(rawModules(v) / 8) - ECC[v - 1] * BLOCKS[v - 1];
  const countBits = v => v <= 9 ? 9 : v <= 26 ? 11 : 13;

  function gfMul(x, y) {
    let z = 0;
    for (let i = 7; i >= 0; i--) { z = (z << 1) ^ ((z >>> 7) * 0x11d); z ^= ((y >>> i) & 1) * x; }
    return z & 255;
  }
  function rsDivisor(n) {
    const r = new Array(n).fill(0); r[n - 1] = 1;
    let root = 1;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) { r[j] = gfMul(r[j], root); if (j + 1 < n) r[j] ^= r[j + 1]; }
      root = gfMul(root, 2);
    }
    return r;
  }
  function rsRemainder(data, div) {
    const r = new Array(div.length).fill(0);
    for (const b of data) {
      const f = b ^ r.shift(); r.push(0);
      for (let i = 0; i < div.length; i++) r[i] ^= gfMul(div[i], f);
    }
    return r;
  }

  function encodeBits(text, v) {
    const bits = [];
    const put = (val, n) => { for (let i = n - 1; i >= 0; i--) bits.push((val >>> i) & 1); };
    put(2, 4); put(text.length, countBits(v));
    for (let i = 0; i + 1 < text.length; i += 2) put(A45.indexOf(text[i]) * 45 + A45.indexOf(text[i + 1]), 11);
    if (text.length % 2) put(A45.indexOf(text[text.length - 1]), 6);
    const cap = dataBytes(v) * 8;
    put(0, Math.min(4, cap - bits.length));
    put(0, (8 - bits.length % 8) % 8);
    const out = [];
    for (let i = 0; i < bits.length; i += 8) { let b = 0; for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j]; out.push(b); }
    for (let p = 0xec; out.length < dataBytes(v); p ^= 0xec ^ 0x11) out.push(p);
    return out;
  }

  function withEcc(data, v) {
    const nb = BLOCKS[v - 1], el = ECC[v - 1], raw = Math.floor(rawModules(v) / 8);
    const nShort = nb - raw % nb, shortLen = Math.floor(raw / nb), div = rsDivisor(el), blocks = [];
    for (let i = 0, k = 0; i < nb; i++) {
      const len = shortLen - el + (i < nShort ? 0 : 1), dat = data.slice(k, k + len); k += len;
      const ecc = rsRemainder(dat, div);
      if (i < nShort) dat.push(0);
      blocks.push(dat.concat(ecc));
    }
    const out = [];
    for (let i = 0; i < blocks[0].length; i++)
      for (let j = 0; j < nb; j++) if (i !== shortLen - el || j >= nShort) out.push(blocks[j][i]);
    return out;
  }

  function alignPos(v, size) {
    if (v === 1) return [];
    const n = Math.floor(v / 7) + 2, step = Math.floor((v * 8 + n * 3 + 5) / (n * 4 - 4)) * 2, r = [6];
    for (let p = size - 7; r.length < n; p -= step) r.splice(1, 0, p);
    return r;
  }

  function matrix(v, codewords) {
    const size = v * 4 + 17;
    const m = Array.from({ length: size }, () => new Array(size).fill(false));
    const fn = Array.from({ length: size }, () => new Array(size).fill(false));
    const set = (x, y, d) => { m[y][x] = d; fn[y][x] = true; };
    for (let i = 0; i < size; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
    const finder = (cx, cy) => {
      for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) {
        const x = cx + dx, y = cy + dy, d = Math.max(Math.abs(dx), Math.abs(dy));
        if (x >= 0 && x < size && y >= 0 && y < size) set(x, y, d !== 2 && d !== 4);
      }
    };
    finder(3, 3); finder(size - 4, 3); finder(3, size - 4);
    const ap = alignPos(v, size), last = ap.length - 1;
    for (let i = 0; i <= last; i++) for (let j = 0; j <= last; j++) {
      if ((i === 0 && j === 0) || (i === 0 && j === last) || (i === last && j === 0)) continue;
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) set(ap[i] + dx, ap[j] + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
    }
    const format = mask => {
      const d = (FORMAT_M << 3) | mask;
      let r = d; for (let i = 0; i < 10; i++) r = (r << 1) ^ ((r >>> 9) * 0x537);
      const b = ((d << 10) | r) ^ 0x5412, bit = i => ((b >>> i) & 1) === 1;
      for (let i = 0; i <= 5; i++) set(8, i, bit(i));
      set(8, 7, bit(6)); set(8, 8, bit(7)); set(7, 8, bit(8));
      for (let i = 9; i < 15; i++) set(14 - i, 8, bit(i));
      for (let i = 0; i < 8; i++) set(size - 1 - i, 8, bit(i));
      for (let i = 8; i < 15; i++) set(8, size - 15 + i, bit(i));
      set(8, size - 8, true);
    };
    format(0);   // Platz freihalten, das richtige Formatfeld kommt nach der Wahl der Maske
    if (v >= 7) {
      let r = v; for (let i = 0; i < 12; i++) r = (r << 1) ^ ((r >>> 11) * 0x1f25);
      const b = (v << 12) | r;
      for (let i = 0; i < 18; i++) { const d = ((b >>> i) & 1) === 1, a = size - 11 + i % 3, c = Math.floor(i / 3); set(a, c, d); set(c, a, d); }
    }
    let k = 0;
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < size; vert++) for (let j = 0; j < 2; j++) {
        const x = right - j, up = ((right + 1) & 2) === 0, y = up ? size - 1 - vert : vert;
        if (!fn[y][x] && k < codewords.length * 8) { m[y][x] = ((codewords[k >>> 3] >>> (7 - (k & 7))) & 1) === 1; k++; }
      }
    }
    const masked = mask => {
      const c = m.map(r => r.slice());
      for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
        if (fn[y][x]) continue;
        let inv;
        switch (mask) {
          case 0: inv = (x + y) % 2 === 0; break;
          case 1: inv = y % 2 === 0; break;
          case 2: inv = x % 3 === 0; break;
          case 3: inv = (x + y) % 3 === 0; break;
          case 4: inv = (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0; break;
          case 5: inv = x * y % 2 + x * y % 3 === 0; break;
          case 6: inv = (x * y % 2 + x * y % 3) % 2 === 0; break;
          default: inv = ((x + y) % 2 + x * y % 3) % 2 === 0;
        }
        if (inv) c[y][x] = !c[y][x];
      }
      return c;
    };
    let best = null, bestP = Infinity, bestMask = 0;
    for (let mask = 0; mask < 8; mask++) {
      const saveM = m.map(r => r.slice());
      format(mask);
      const c = masked(mask), p = penalty(c, size);
      if (p < bestP) { bestP = p; best = c; bestMask = mask; }
      for (let y = 0; y < size; y++) m[y] = saveM[y];
    }
    format(bestMask);
    const fin = masked(bestMask);
    return { size, version: v, mask: bestMask, dark: (x, y) => fin[y][x] };
  }

  // Strafpunkte nach ISO/IEC 18004, 7.8.3: lange Reihen, 2×2-Blöcke, finderähnliche Muster, Verhältnis hell zu dunkel
  function penalty(c, size) {
    let p = 0, dark = 0;
    const line = get => {
      let run = 1;
      for (let i = 1; i <= size; i++) {
        if (i < size && get(i) === get(i - 1)) run++;
        else { if (run >= 5) p += 3 + run - 5; run = 1; }
      }
      for (let i = 0; i + 7 <= size; i++) {
        if (get(i) && !get(i + 1) && get(i + 2) && get(i + 3) && get(i + 4) && !get(i + 5) && get(i + 6)) {
          const lightBefore = i >= 4 && !get(i - 1) && !get(i - 2) && !get(i - 3) && !get(i - 4);
          const lightAfter = i + 11 <= size && !get(i + 7) && !get(i + 8) && !get(i + 9) && !get(i + 10);
          if (lightBefore) p += 40;
          if (lightAfter) p += 40;
        }
      }
    };
    for (let y = 0; y < size; y++) line(x => c[y][x]);
    for (let x = 0; x < size; x++) line(y => c[y][x]);
    for (let y = 0; y + 1 < size; y++) for (let x = 0; x + 1 < size; x++) {
      const d = c[y][x];
      if (d === c[y][x + 1] && d === c[y + 1][x] && d === c[y + 1][x + 1]) p += 3;
    }
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) if (c[y][x]) dark++;
    const total = size * size, k = Math.ceil(Math.abs(dark * 20 - total * 10) / total) - 1;
    return p + Math.max(0, k) * 10;
  }

  function make(text) {
    if (typeof text !== "string" || ![...text].every(ch => A45.includes(ch))) throw new Error("qr-zeichen");
    for (let v = 1; v <= 40; v++) {
      if (4 + countBits(v) + Math.floor(text.length / 2) * 11 + (text.length % 2) * 6 <= dataBytes(v) * 8 && text.length < (1 << countBits(v)))
        return matrix(v, withEcc(encodeBits(text, v), v));
    }
    throw new Error("qr-zu-lang");
  }

  /** SVG mit Ruhezone (4 Module), dunkle Module schwarz auf Weiß, unabhängig vom Farbschema: so lesen alle Kameras */
  function svg(q, label) {
    let d = "";
    for (let y = 0; y < q.size; y++) for (let x = 0; x < q.size; x++) if (q.dark(x, y)) d += "M" + (x + 4) + " " + (y + 4) + "h1v1h-1z";
    const n = q.size + 8;
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + n + " " + n + '" shape-rendering="crispEdges" role="img" aria-label="' + String(label || "QR-Code").replace(/[<>&"]/g, "") +
      '"><rect width="' + n + '" height="' + n + '" fill="#fff"/><path fill="#000" d="' + d + '"/></svg>';
  }

  return { make, svg, version: t => make(t).version };
})();
