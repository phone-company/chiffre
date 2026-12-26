#!/usr/bin/env python3
"""CF1, unabhängig von der App nachgebaut (python-cryptography, zlib, eigenes Base45): erzeugt die Testvektoren und öffnet Codes.
CF1 rebuilt independently of the app (python-cryptography, zlib, own Base45): makes the test vectors and opens codes.

  python3 tools/cf1-vector.py                      Testvektoren als JSON / test vectors as JSON
  python3 tools/cf1-vector.py open CODE WÖRTER     einen Code öffnen / open a code (words joined by spaces)

Format: docs/CF1.md"""
import json, sys, unicodedata, re, zlib
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

A45 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"

def b45enc(b):
    out = []
    for i in range(0, len(b) - 1, 2):
        n = b[i] * 256 + b[i + 1]
        out += [A45[n % 45], A45[n // 45 % 45], A45[n // 2025]]
    if len(b) % 2:
        out += [A45[b[-1] % 45], A45[b[-1] // 45]]
    return "".join(out)

def b45dec(s):
    if len(s) % 3 == 1: raise ValueError("base45")
    v = [A45.index(c) for c in s]
    out = bytearray()
    for i in range(0, len(v), 3):
        if i + 2 < len(v):
            n = v[i] + v[i + 1] * 45 + v[i + 2] * 2025
            if n > 65535: raise ValueError("base45")
            out += bytes([n >> 8, n & 255])
        else:
            n = v[i] + v[i + 1] * 45
            if n > 255: raise ValueError("base45")
            out.append(n)
    return bytes(out)

def norm(phrase):
    w = [x for x in re.split(r"[\s\-–—_.,;]+", unicodedata.normalize("NFC", phrase).lower()) if x]
    assert len(w) == 5
    return " ".join(w)

def key(phrase, salt):
    return Argon2id(salt=salt, length=32, iterations=6, lanes=1, memory_cost=65536).derive(norm(phrase).encode())

def frame(title, text, compress):
    tb, xb = title.encode(), text.encode()
    body = (len(tb).to_bytes(2, "big") + tb if tb else b"") + xb
    flags = 2 if tb else 0
    if compress:
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        body = c.compress(body) + c.flush(); flags |= 1
    return bytes([flags]) + body

def seal(title, text, phrase, salt, nonce, compress=False):
    head = bytes([1, 1]) + salt + nonce
    return "CF1:" + b45enc(head + AESGCM(key(phrase, salt)).encrypt(nonce, frame(title, text, compress), head))

def open_code(code, phrase):
    all = b45dec(code.strip()[4:])
    head, ct = all[:30], all[30:]
    assert all[0] == 1 and all[1] == 1
    pt = AESGCM(key(phrase, head[2:18])).decrypt(head[18:30], ct, head)
    flags, body = pt[0], pt[1:]
    if flags & 1: body = zlib.decompress(body, -15)
    title = ""
    if flags & 2:
        n = int.from_bytes(body[:2], "big"); title = body[2:2 + n].decode(); body = body[2 + n:]
    return {"title": title, "text": body.decode()}

PHRASE = "abend zwiebel acker zwang adapter"
SALT = bytes(range(16)); NONCE = bytes(range(100, 112))

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "open":
        print(json.dumps(open_code(sys.argv[2], " ".join(sys.argv[3:])), ensure_ascii=False))
    else:
        v = {
            "phrase": PHRASE, "salt": SALT.hex(), "nonce": NONCE.hex(),
            "plain": seal("", "Hallo", PHRASE, SALT, NONCE),
            "titled": seal("Einkauf", "Milch, Brot, Käse 🧀", PHRASE, SALT, NONCE),
            "zipped": seal("Notiz", "Wiederholung " * 40, PHRASE, SALT, NONCE, compress=True),
            "b45": [b45enc(b"AB"), b45enc(b"Hello!!"), b45enc(b"base-45"), b45enc(bytes([255, 255])), b45enc(b"")],
        }
        print(json.dumps(v, ensure_ascii=False))
