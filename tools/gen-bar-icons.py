#!/usr/bin/env python3
"""Erzeugt die Symbole der Android-Leiste (res/drawable/bar_*.xml) aus den Pfaden in app.js (IC).
Seit 1.46.2: die untere Leiste im Editor ist ein Android-Element und braucht dieselben Symbole wie die Seite."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ["plus", "list", "undo", "redo", "more", "eye", "edit", "lock"]
js = open(os.path.join(ROOT, "app/src/main/assets/app.js"), encoding="utf-8").read()
block = js[js.index("const IC = {"):js.index("};", js.index("const IC = {"))]
out = os.path.join(ROOT, "app/src/main/res/drawable")
check = "--check" in sys.argv
bad = 0
for k in KEYS:
    m = re.search(r'(?m)^\s*"?%s"?\s*:\s*"([^"]+)"' % re.escape(k), block)
    if not m: print("fehlt in IC:", k); bad += 1; continue
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n<!-- erzeugt von tools/gen-bar-icons.py aus app.js (IC.%s), nicht von Hand ändern -->\n'
           '<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" '
           'android:viewportWidth="24" android:viewportHeight="24">\n    <path android:fillColor="#FFFFFFFF" android:pathData="%s"/>\n</vector>\n') % (k, m.group(1))
    p = os.path.join(out, "bar_%s.xml" % k)
    if check:
        if not os.path.exists(p) or open(p, encoding="utf-8").read() != xml: print("veraltet:", p); bad += 1
    else:
        open(p, "w", encoding="utf-8").write(xml)
sys.exit(1 if bad else 0)
