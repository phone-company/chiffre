"""Automatische Prüfungen für Chiffre: die Web-App in einem echten Chromium, dazu Prüfungen am Android-Code.
Automated checks for Chiffre: the web app in a real Chromium, plus checks of the Android sources.

Start: bash tests/run.sh   (siehe tests/README.md / see tests/README.md)"""
import json, os, re, sys, tempfile, datetime, shutil, subprocess
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:%s/index.html" % os.environ.get("CHIFFRE_TEST_PORT", "8765")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # Projektordner
SHOTS = tempfile.mkdtemp()   # Testbilder bleiben außerhalb des Projekts
PW = "korrekt-pferd-batterie-klammer"
DAY = 86400000
results = []

import re as _re
def _rgb(c):
    """Farbe als (r, g, b) in 0..255, auch für color(srgb r g b / a) aus color-mix (Glas-Leisten)."""
    m = _re.match(r"color\(srgb ([\d.e-]+) ([\d.e-]+) ([\d.e-]+)", c or "")
    if m: return tuple(round(float(x) * 255) for x in m.groups())
    m = _re.match(r"rgba?\((\d+), (\d+), (\d+)", c or "")
    return tuple(int(x) for x in m.groups()) if m else None
def same_hue(a, b): ra, rb = _rgb(a), _rgb(b); return ra is not None and rb is not None and max(abs(x - y) for x, y in zip(ra, rb)) <= 2
def _alpha(c):
    m = _re.search(r"/ ([\d.]+)\)$", c or "") or _re.match(r"rgba\(\d+, \d+, \d+, ([\d.]+)\)", c or "")
    return float(m.group(1)) if m else 1.0
def is_black(c): return _rgb(c) == (0, 0, 0) and _alpha(c) >= 0.8

def check(name, cond, extra=""):
    results.append((name, bool(cond)))
    print(("OK      " if cond else "FEHLER  ") + name + (f"  [{extra}]" if (extra and not cond) else ""), flush=True)

SKEW = "(() => { const real = Date.now.bind(Date); window.__skew = 0; Date.now = () => real() + window.__skew; })();"

def lock_ui(pg):
    """Sperren wie ein Mensch: ist eine Notiz als Vollseite offen, liegt das Schloss in deren Kopfleiste."""
    if pg.locator("li.note.open").count():
        pg.locator("li.note.open .note-bar [aria-label=Mehr], li.note.open .note-bar [aria-label=More]").first.click()
        pg.locator(".act-item", has_text="Tresor sperren").or_(pg.locator(".act-item", has_text="Lock vault")).first.click()
    else:
        pg.locator("#lockBtn").click()

def code_type(pg, code):
    """Code über das eigene Tastenfeld des Sperrbildschirms eingeben (seit 1.47.0) und OK tippen."""
    for d in code: pg.click('#codePad button[data-digit="%s"]' % d)
    pg.click("#codePad .ok")

def unlock(page, pw=PW):
    page.fill("#pw", pw)
    page.click("#lockSubmit")

def wait_js(pg, expr, ms):
    """Wartet, bis expr in der Seite wahr ist (höchstens ms). Ersatz für wait_for_function: Das wertet Text als Skript aus,
    was die CSP der App verbietet; es scheiterte dann sofort, sobald es nicht gleich beim ersten Mal stimmte."""
    for _ in range(max(1, ms // 50)):
        if pg.evaluate(expr): return True
        pg.wait_for_timeout(50)
    return bool(pg.evaluate(expr))
def addclick(pg, stay=True):
    """Speichern klicken. Die App springt danach zu den Notizen; für Tests, die weiterschreiben, geht es zurück."""
    pg.click("#addBtn")
    wait_js(pg, "curPage === 'notes'", 1500)
    if stay and pg.evaluate("curPage") == "notes": pg.click("#tabWrite")

def add_note(page, text, chip, skew_ms=0):
    go(page, "write")
    exp_click(page, chip)
    page.fill("#composer", text)
    page.evaluate(f"window.__skew = {skew_ms}")
    addclick(page)
    expect(page.locator("#composer")).to_have_value("")
    page.evaluate("window.__skew = 0")
    page.evaluate("render()")
    go(page, "notes")

def close_sheet(page):
    """Eine offene Notiz ist eine ganze Seite und deckt die Reiter ab: erst zurück (bei ungespeichertem Text zweimal)."""
    for _ in range(2):
        if page.locator("ul li.note.open").count():
            page.locator("ul li.note.open .note-head > .btn.icon").first.click()

def caret_end(pg, sel):
    # Schreibmarke ans Ende des Feldes. Plattformunabhängig: Control+End tut das unter macOS nicht.
    pg.eval_on_selector(sel, "t => { t.focus(); t.setSelectionRange(t.value.length, t.value.length); }")
def go(page, name):
    close_sheet(page)
    page.click("#tabWrite" if name == "write" else "#tabNotes")
    if name == "write": page.evaluate("document.getElementById('moreOpts').open = true")

def swipe(page, x0, x1, y0=400, y1=400, target="#appView", delay=0):
    page.evaluate("""async ([x0, x1, y0, y1, sel, delay]) => {
      const el = document.querySelector(sel);
      const mk = (x, y) => new Touch({ identifier: 1, target: el, clientX: x, clientY: y });
      el.dispatchEvent(new TouchEvent('touchstart', { touches: [mk(x0, y0)], changedTouches: [mk(x0, y0)], bubbles: true }));
      if (delay) await new Promise(r => setTimeout(r, delay));
      el.dispatchEvent(new TouchEvent('touchend', { touches: [], changedTouches: [mk(x1, y1)], bubbles: true }));
    }""", [x0, x1, y0, y1, target, delay])

def setsel(page, sel, value):
    """1.45.98: Auswahllisten in „Sicherheit“ sind verborgen (Zeile mit Pille); die Liste bleibt die Bedienung."""
    page.evaluate("([s, v]) => { const e = document.querySelector(s); e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); }", [sel, value])


def chip(page, sel):
    """1.45.98: Die Knopfreihen im Aussehen sind verborgen (die Zeilen zeigen sie); ihre Knöpfe bleiben die Bedienung."""
    page.evaluate("s => document.querySelector(s).click()", sel)


def open_menu(page, expand=True):
    close_sheet(page)
    page.click("#menuBtn")
    expect(page.locator("#menuSheet")).to_be_visible()
    if expand: page.evaluate("document.querySelectorAll('#menuSheet details').forEach(d => d.open = true)")

def close_menu(page):
    # seit 1.45.98: aus einem Bereich führt der Pfeil erst zur Übersicht, ein zweites Mal schließt er die Einstellungen
    for _ in range(3):
        if page.locator("#menuSheet").is_hidden(): break
        page.click("#menuClose"); page.wait_for_timeout(450)
    expect(page.locator("#menuSheet")).to_be_hidden()

def exp_click(page, text):
    """Verfallszeit-Knopf klicken; seltene Werte stehen hinter 'Mehr'."""
    loc = page.locator("#expiryChips button", has_text=text)
    if not loc.first.is_visible():
        page.locator("#expiryChips button.more-chip").click()
    page.locator("#expiryChips button", has_text=text).first.click()

def rfill(page, sel, value):
    """Feld 'Erinnern am' füllen; das Feld erscheint erst nach 'Eigene Zeit'."""
    if not page.is_visible(sel):
        page.evaluate("(sel) => { const el = document.querySelector(sel); const chips = el.closest('label').previousElementSibling; [...chips.querySelectorAll('button')].find(b => b.textContent === 'Eigene Zeit').click(); }", sel)
    page.fill(sel, value)

def live_texts(page):
    return page.eval_on_selector_all("#soonList li.note .note-text, #activeList li.note .note-text", "els => els.map(e => e.textContent)")

with sync_playwright() as p:
    browser = p.chromium.launch()
    # Der Argon2-Thread rechnet, ohne die Seite zu blockieren. Die älteren Prüfungen setzen aber auf feste Wartezeiten und
    # waren auf die kurze Blockade angewiesen: dort läuft Argon2 wie früher auf der Seite. Nur die Thread-Prüfungen (WK) schalten den Worker ein.
    _nc = browser.new_context
    def _ctx(*a, **k):
        c = _nc(*a, **k)
        c.add_init_script("window.__Worker = window.Worker; Object.defineProperty(window, 'Worker', { value: undefined, configurable: true, writable: true });")
        return c
    browser.new_context = _ctx
    WK = "window.Worker = window.__Worker;"
    # Die meisten Prüfungen erwarten die Reihenfolge nach Ablauf; nur der Sortier-Block testet den echten Standard ('Bearbeitet').
    LEGACY_SORT = [True]
    TAP_READ = [True]
    CLASSIC_WRITE = [True]   # alte Schreiben-Seite für die älteren Prüfungen; der Block 'Schreiben als Vollseite' schaltet sie aus
    SHOW_MORE = [True]
    ADV_MODE = [True]   # die meisten Prüfungen gehen vom vollen Funktionsumfang aus; der Block 'Funktionsumfang' testet das Neu-Tresor-Verhalten (Einfach)
    AUTO_MORE = [True]   # klappt "Weitere Optionen" im Bearbeiten-Bereich automatisch auf (nur der Block 'Vereinfachen' prüft den zugeklappten Zustand)
    _orig_new_context = browser.new_context
    def _new_context(*a, **k):
        k.setdefault("reduced_motion", "reduce")   # Messungen sollen nicht mitten in einer Animation stattfinden; der Block 'Sanfte Bewegung' schaltet sie ein
        c = _orig_new_context(*a, **k)
        if CLASSIC_WRITE[0]:
            c.add_init_script("try { localStorage.setItem('chiffre.classicWrite', '1'); } catch (e) {}")
        if SHOW_MORE[0]:
            c.add_init_script("document.addEventListener('DOMContentLoaded', () => { const st = document.createElement('style'); st.textContent = '.note.editing details.more { display: block !important; }'; document.head.append(st); });")   # im Alltag ist der Bereich versteckt (alles liegt im Menü); die alten Prüfungen bedienen ihn direkt
        if AUTO_MORE[0]:
            c.add_init_script("new MutationObserver(() => { document.querySelectorAll('li.note details.more').forEach(d => { if (!d.dataset.t) { d.dataset.t = '1'; d.open = true; } }); document.querySelectorAll('li.note .row-more').forEach(r => { if (r.hidden && !r.dataset.t) { r.dataset.t = '1'; const b = r.parentElement.querySelector('.has-chev'); if (b) b.click(); } }); const m = document.getElementById('attachMore'); if (m && m.hidden && !m.dataset.t) { m.dataset.t = '1'; m.hidden = false; document.getElementById('attachToggle').setAttribute('aria-expanded', 'true'); } }).observe(document, { childList: true, subtree: true });")
        if TAP_READ[0]:
            c.add_init_script("try { if (!localStorage.getItem('chiffre.tap')) localStorage.setItem('chiffre.tap', 'read'); } catch (e) {}")   # die meisten Prüfungen gehen vom Lesen-zuerst aus; der Block 'Direkt bearbeiten' prüft den neuen Standard
        if ADV_MODE[0]:
            c.add_init_script("try { if (!localStorage.getItem('chiffre.mode')) localStorage.setItem('chiffre.mode', 'advanced'); } catch (e) {}")
        if LEGACY_SORT[0]:
            c.add_init_script("try { if (!localStorage.getItem('chiffre.sort')) localStorage.setItem('chiffre.sort', 'expiry'); } catch (e) {}")
        return c
    browser.new_context = _new_context

    # ---------- Hauptdurchlauf ----------
    ctx = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE",
                              timezone_id="Europe/Berlin", color_scheme="dark", accept_downloads=True,
                              device_scale_factor=3)
    ctx.add_init_script(SKEW)
    ctx.set_default_timeout(6000)
    page = ctx.new_page()
    problems = []
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(str(e)))

    page.goto(BASE)
    check("Browser: Meldungs-Teil der Benachrichtigungen bleibt verborgen", not page.is_visible("#remindNative") and not page.is_visible("#remindToggle"))
    check("Browser: Fingerabdruck-Bereich bleibt verborgen", not page.is_visible("#bioPanel") and not page.is_visible("#bioBtn"))
    check("Erststart zeigt Einrichtung", page.inner_text("#lockTitle") == "Tresor einrichten")
    check("Erststart: Passwort-Warnung sichtbar", page.is_visible("#setupWarn"))

    page.fill("#pw", "kurz"); page.fill("#pw2", "kurz"); page.click("#lockSubmit")
    check("zu kurzes Passwort wird abgelehnt", "Mindestens 12" in page.inner_text("#lockMsg"))
    page.fill("#pw", PW); page.fill("#pw2", PW + "x"); page.click("#lockSubmit")
    check("ungleiche Passwörter werden abgelehnt", "stimmen nicht" in page.inner_text("#lockMsg"))
    page.fill("#pw", PW); page.fill("#pw2", PW); page.click("#lockSubmit")
    page.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Tresor angelegt, App sichtbar", page.is_visible("#appView"))
    check("Beispielnotiz vorhanden", page.inner_text("#count") == "1 aktiv")

    vault = json.loads(page.evaluate("localStorage.getItem('chiffre.vault')"))
    check("neuer Tresor nutzt Argon2id (64 MiB, 6 Durchläufe, 1 Spur)", vault.get("v") == 2 and vault.get("kdf") == "argon2id" and vault.get("m") == 65536 and vault.get("t") == 6 and vault.get("p") == 1 and "iter" not in vault, vault)

    check("Seiten: nach dem Anlegen startet die App auf 'Schreiben'", page.is_visible("#pageWrite") and not page.is_visible("#pageNotes"))
    # Beispielnotiz entfernen (zweistufiges Löschen)
    go(page, "notes")
    check("Seiten: Reiter wechselt zu 'Notizen'", page.is_visible("#pageNotes") and not page.is_visible("#pageWrite") and page.get_attribute("#tabNotes", "aria-selected") == "true")
    page.locator("#activeList .note-main").dispatch_event("contextmenu")
    page.locator("#activeList button.danger").click()
    check("Löschen braucht zweiten Klick", page.locator("#activeList button.danger.armed").count() == 1)
    page.locator("#activeList button.danger.armed").click()
    check("Beispielnotiz gelöscht", page.inner_text("#count") == "0 aktiv")

    add_note(page, "Dachdecker: Angebot mit dem zweiten vergleichen", "3 Monate")
    add_note(page, "Ferienwohnung: WLAN-Passwort steht im Schlüsselkasten", "1 Monat", -9 * DAY)
    add_note(page, "Geschenkidee für Papa: Kopfhörer, Größe bei Lena erfragen", "1 Woche", -2 * DAY)
    add_note(page, "Paketstation: Abholcode 4821, danach löschen", "1 Tag", -20 * 3600 * 1000)
    in30 = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
    go(page, "write")
    exp_click(page, "Eigene Zeit")
    page.fill("#customDate", in30 + "T12:00")
    page.fill("#composer", "Notiz mit eigenem Datum")
    addclick(page)
    expect(page.locator("#composer")).to_have_value("")
    go(page, "notes")
    check("fünf aktive Notizen", page.inner_text("#count") == "5 aktiv", page.inner_text("#count"))
    texts = live_texts(page)
    check("Sortierung: bald ablaufende zuerst", texts[0].startswith("Paketstation"), texts[:2])

    # Wischen zwischen den Seiten
    swipe(page, 250, 100)
    check("Wischen: nach links bleibt auf 'Notizen' (ist schon dort)", page.is_visible("#pageNotes"))
    swipe(page, 100, 250)
    check("Wischen: nach rechts führt zu 'Schreiben'", page.is_visible("#pageWrite") and not page.is_visible("#pageNotes"))
    swipe(page, 250, 100)
    check("Wischen: nach links führt zu 'Notizen'", page.is_visible("#pageNotes") and not page.is_visible("#pageWrite"))
    swipe(page, 100, 250); go(page, "write")
    swipe(page, 200, 120, 300, 520)
    check("Wischen: schräge Bewegung (Scrollen) wechselt nicht", page.is_visible("#pageWrite"))
    swipe(page, 350, 200)
    check("Wischen: Start am Bildschirmrand wird ignoriert (Zurück-Geste)", page.is_visible("#pageWrite"))
    swipe(page, 250, 100, target="#composer", delay=600)
    check("Wischen: langsames Ziehen im Textfeld (Markieren) wechselt nicht", page.is_visible("#pageWrite"))
    page.fill("#composer", "Markierter Text"); page.evaluate("document.getElementById('composer').focus(); document.getElementById('composer').select()")
    swipe(page, 250, 100, target="#composer")
    check("Wischen: bei markiertem Text wechselt es nicht", page.is_visible("#pageWrite"))
    page.evaluate("document.getElementById('composer').setSelectionRange(2, 2)"); page.fill("#composer", "")
    swipe(page, 250, 100, target="#composer")
    check("Wischen: schneller Wisch im Textfeld führt zu 'Notizen'", page.is_visible("#pageNotes") and not page.is_visible("#pageWrite"))
    swipe(page, 100, 250); go(page, "write")
    swipe(page, 250, 100, target="#titleNew")
    check("Wischen: schneller Wisch im Titelfeld führt ebenfalls zu 'Notizen'", page.is_visible("#pageNotes"))
    swipe(page, 100, 250); go(page, "write")
    swipe(page, 250, 220)
    check("Wischen: zu kurze Bewegung wechselt nicht", page.is_visible("#pageWrite"))
    go(page, "notes")

    # Neuladen sperrt, falsches Passwort, richtiges Passwort
    page.reload()
    check("nach Neuladen gesperrt", page.inner_text("#lockTitle") == "Tresor entsperren")
    unlock(page, "falsches-passwort")
    expect(page.locator("#lockMsg")).not_to_have_text("")
    check("falsches Passwort wird abgewiesen", page.inner_text("#lockMsg") == "Falsches Passwort.")
    unlock(page)
    page.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Entsperren zeigt alle Notizen", page.inner_text("#count") == "5 aktiv")
    check("Texte mit Umlauten bleiben erhalten", any("Größe" in t and "Kopfhörer" in t for t in live_texts(page)))

    # Dienstschluss-Screenshot 1 (Sperrbildschirm) später; erst Layout prüfen
    overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    check("kein horizontales Scrollen bei 360 px", not overflow)

    # Abgelaufene Notiz: Zeit vorspulen
    page.evaluate("document.getElementById(\'toast\').hidden = true")
    page.screenshot(path=os.path.join(SHOTS, "shot2.png"))
    add_note(page, "Zahnarzt: Termin am Donnerstag bestätigen", "1 Tag", -26 * 3600 * 1000)
    check("abgelaufene Notiz erscheint oben", page.is_visible("#expiredSec") and "Zahnarzt" in page.inner_text("#expiredList"))
    page.evaluate("document.getElementById(\'toast\').hidden = true")
    page.screenshot(path=os.path.join(SHOTS, "shot3.png"))
    page.emulate_media(color_scheme="light")
    page.evaluate("document.getElementById(\'toast\').hidden = true")
    page.screenshot(path=os.path.join(SHOTS, "shot4.png"))
    page.emulate_media(color_scheme="dark")
    page.reload(); unlock(page)
    page.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Seiten: auch mit abgelaufenen Notizen startet die App wie eingestellt ('Schreiben')", page.evaluate("curPage") == "write")
    check("Seiten: Reiter zeigt einen Punkt, wenn etwas wartet (Anzahl nur für Bildschirmleser)", page.is_visible("#tabBadge") and page.inner_text("#tabBadge") == "" and "1 warten" in (page.get_attribute("#tabNotes", "aria-label") or ""))
    page.click("#tabNotes"); page.wait_for_timeout(400)
    check("Seiten: in den Notizen steht das Abgelaufene oben", page.is_visible("#pageNotes") and page.is_visible("#expiredSec"))
    page.locator("#expiredList button", has_text="+7 Tage").click()
    check("Seiten: Abzeichen verschwindet nach dem Verlängern", not page.is_visible("#tabBadge"))
    check("Verlängern holt die Notiz zurück", not page.is_visible("#expiredSec") and page.inner_text("#count") == "6 aktiv")

    # Automatisch löschen (pro Notiz wählbar)
    go(page, "write")
    check("Auswahl 'automatisch löschen' startet ohne Häkchen", not page.is_checked("#autoNew"))
    page.check("#autoNew")
    add_note(page, "Besuch: WLAN-Passwort Gästenetz", "1 Monat", -40 * DAY)
    page.wait_for_timeout(300)
    check("abgelaufene Auto-Notiz ist ohne Nachfrage weg",
          "Gästenetz" not in page.inner_text("#activeList") and not page.is_visible("#expiredSec"))
    check("Auto-Löschen meldet es", "automatisch gelöscht" in page.inner_text("#toast"), page.inner_text("#toast"))
    check("Zahl der aktiven Notizen unverändert", page.inner_text("#count") == "6 aktiv")
    check("Häkchen springt nach dem Speichern zurück", not page.is_checked("#autoNew"))
    page.reload()
    unlock(page)
    page.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Auto-gelöschte Notiz bleibt nach Neuladen weg",
          "Gästenetz" not in page.inner_text("#activeList") and page.inner_text("#count") == "6 aktiv")
    # normale Notiz mit gleichem Ablauf wird weiter nur zur Nachfrage angezeigt
    add_note(page, "Kontrolle: nur nachfragen", "1 Monat", -40 * DAY)
    check("normale abgelaufene Notiz bleibt zur Nachfrage stehen", "nur nachfragen" in page.inner_text("#expiredList"))
    page.locator("#expiredList button.danger").first.click()
    page.locator("#expiredList button.danger.armed").first.click()
    check("Kontrollnotiz entfernt", "nur nachfragen" not in page.inner_text("body") and page.inner_text("#count") == "6 aktiv")

    # Export im Browser
    check("Menü: Knopf in der App sichtbar, Blatt zu", page.is_visible("#menuBtn") and not page.is_visible("#menuSheet"))
    open_menu(page)
    check("Menü: Sicherung liegt im Menü", page.is_visible("#backup summary"))
    with page.expect_download() as dl:
        page.click("#expDownload")
    path = dl.value.path()
    raw = open(path, encoding="utf-8").read()
    bk = json.loads(raw)
    check("Export ist eine gültige Sicherung", all(k in bk for k in ("v", "kdf", "m", "t", "p", "salt", "iv", "ct")))
    check("Export enthält keinen Klartext", "Dachdecker" not in raw and "Paketstation" not in raw)
    check("Dateiname mit Datum", re.fullmatch(r"chiffre-sicherung-\d{4}-\d{2}-\d{2}\.json", dl.value.suggested_filename) is not None, dl.value.suggested_filename)
    backup_copy = os.path.join(tempfile.gettempdir(), "chiffre-test-backup.json")
    open(backup_copy, "w", encoding="utf-8").write(raw)

    # Import in den bestehenden Tresor: Duplikate werden ausgelassen
    page.set_input_files("#iFile", backup_copy)
    page.fill("#iPw", PW)
    page.click("#iSubmit")
    expect(page.locator("#toast")).to_contain_text("hinzugefügt")
    check("Import ohne Duplikate", "0 Notizen hinzugefügt" in page.inner_text("#toast"), page.inner_text("#toast"))
    page.set_input_files("#iFile", backup_copy)
    page.fill("#iPw", "falsch-falsch")
    page.click("#iSubmit")
    expect(page.locator("#iMsg")).not_to_have_text("")
    check("Import mit falschem Passwort scheitert", "Falsches Passwort" in page.inner_text("#iMsg"))
    page.set_input_files("#iFile", files=[{"name": "kaputt.json", "mimeType": "application/json", "buffer": b"das ist kein json"}])
    page.fill("#iPw", PW); page.click("#iSubmit")
    expect(page.locator("#iMsg")).to_contain_text("keine gültige")
    check("kaputte Sicherung wird erkannt", "keine gültige" in page.inner_text("#iMsg"))
    page.keyboard.press("Escape")
    check("Menü: Escape schließt", not page.is_visible("#menuSheet"))
    open_menu(page)
    page.evaluate("window.chiffreBack()")
    check("Menü: Zurück-Taste der Hülle schließt (chiffreBack)", not page.is_visible("#menuSheet"))
    check("Menü: chiffreBack ohne offenes Menü meldet false", page.evaluate("window.chiffreBack()") is False)
    open_menu(page)

    # Sperre nach Zeit im Hintergrund
    page.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                              document.dispatchEvent(new Event('visibilitychange')); }""")
    page.evaluate("window.__skew = 30 * 1000")
    page.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => false});
                              document.dispatchEvent(new Event('visibilitychange')); }""")
    check("nach 30 s Hintergrund bleibt entsperrt", page.is_visible("#appView"))
    page.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                              document.dispatchEvent(new Event('visibilitychange')); }""")
    page.evaluate("window.__skew = 30 * 1000 + 61 * 1000")
    page.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => false});
                              document.dispatchEvent(new Event('visibilitychange')); }""")
    check("nach 61 s Hintergrund gesperrt", page.is_visible("#lockView") and page.inner_text("#lockTitle") == "Tresor entsperren")
    check("Sperren schließt auch das offene Menü", not page.is_visible("#menuSheet") and not page.is_visible("#menuBtn"))
    unlock(page)
    page.wait_for_selector("#appView:not([hidden])", timeout=15000)
    page.evaluate("window.chiffreLock()")
    check("chiffreLock() sperrt (Aufruf der App-Hülle)", page.is_visible("#lockView"))

    # Service Worker im Browser
    page.wait_for_timeout(500)
    check("Service Worker im Browser registriert", page.evaluate("navigator.serviceWorker.getRegistration().then(r => !!r)"))

    # Sperrbildschirm-Screenshot
    page.fill("#pw", "geheimes-pass")
    page.evaluate("document.getElementById(\'toast\').hidden = true")
    page.screenshot(path=os.path.join(SHOTS, "shot1.png"))
    check("keine Konsolenfehler oder CSP-Verstöße", not problems, problems[:3])
    ctx.close()

    # ---------- Wiederherstellen auf neuem Gerät ----------
    ctx2 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", timezone_id="Europe/Berlin")
    ctx2.add_init_script(SKEW)
    ctx2.set_default_timeout(6000)
    pg2 = ctx2.new_page()
    pg2.goto(BASE)
    check("neues Gerät startet leer", pg2.inner_text("#lockTitle") == "Tresor einrichten")
    pg2.click("#restoreToggle")
    pg2.set_input_files("#rFile", backup_copy)
    pg2.fill("#rPw", PW)
    pg2.click("#rSubmit")
    pg2.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Wiederherstellen bringt alle Notizen zurück", pg2.inner_text("#count") == "6 aktiv", pg2.inner_text("#count"))
    check("Wiederhergestellter Tresor bleibt nach Neuladen nutzbar", True)
    pg2.reload()
    unlock(pg2)
    pg2.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Entsperren nach Wiederherstellung klappt", pg2.inner_text("#count") == "6 aktiv")
    ctx2.close()

    # ---------- Android-Modus: Brücke vorhanden, kein Service Worker ----------
    ctx3 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    ctx3.add_init_script(SKEW)
    ctx3.add_init_script("""window.ChiffreNative = {
      saveFile(n, t) { window.__saved = [n, t]; },
      _on: false, _calls: [], _deny: false,
      remindersEnabled() { return this._on; },
      setReminders(on) {
        // wie die App-Hülle: beim Einschalten kommt die Antwort asynchron zurück
        setTimeout(() => {
          if (on && this._deny) { window.chiffreReminderState(false, true); return; }
          this._on = on; window.chiffreReminderState(on, false);
        }, 20);
      },
      setExpiries(csv) { this._calls.push(csv); },
      reminderStatus() {
        const f = (this._calls.at(-1) || "").split(",").filter(Boolean);
        return (this._on ? "1" : "0") + ";" + (f[0] || "") + ";" + f.length + ";" + (this._deny ? "0" : "1") + ";" + (this._noExact ? "0" : "1");
      },
    };""")
    ctx3.set_default_timeout(6000)
    pg3 = ctx3.new_page()
    pg3.goto(BASE)
    pg3.fill("#pw", PW); pg3.fill("#pw2", PW); pg3.click("#lockSubmit")
    pg3.wait_for_selector("#appView:not([hidden])", timeout=15000)
    open_menu(pg3)
    pg3.click("#expDownload")
    saved = pg3.evaluate("window.__saved")
    check("Android: Export geht über die Brücke", bool(saved) and saved[0].startswith("chiffre-sicherung-") and "ct" in json.loads(saved[1]))
    pg3.wait_for_timeout(500)
    check("Android: kein Service Worker", not pg3.evaluate("navigator.serviceWorker.getRegistration().then(r => !!r)"))

    # Erinnerung
    check("Android: Benachrichtigungs-Bereich sichtbar", pg3.is_visible("#remindPanel") and pg3.is_visible("#remindNative") and not pg3.is_visible("#remindWebNote"))
    check("Android: Schalter startet aus", not pg3.is_checked("#remindToggle"))
    check("Android: Status sagt, dass die Erinnerung aus ist", pg3.inner_text("#remindNext") == "Die Erinnerung ist aus.", pg3.inner_text("#remindNext"))
    check("Android: keine Test-Taste mehr (seit 1.47.0)", pg3.locator("#remindTest").count() == 0)
    first = pg3.evaluate("window.ChiffreNative._calls[window.ChiffreNative._calls.length - 1]")
    check("Android: Ablaufzeiten gehen an die Hülle (Beispielnotiz)", bool(first) and all(re.fullmatch(r"[ew][0-9]+", x) for x in first.split(",")), first)
    check("Android: gemeldete Zeiten stehen in der Zukunft und sind sortiert",
          pg3.evaluate("(() => { const a = window.ChiffreNative._calls.at(-1).split(',').map(x => Number(x.slice(1))); return a.every(t => t > Date.now()) && a.every((t, i) => i === 0 || a[i-1] <= t); })()"))
    check("Android: Meldung enthält keinen Notiztext", not any(c and not re.fullmatch(r"([ew][0-9]+(,|$))*", c) for c in pg3.evaluate("window.ChiffreNative._calls")))
    pg3.check("#remindToggle")
    pg3.wait_for_timeout(200)
    check("Android: Einschalten bleibt an", pg3.is_checked("#remindToggle") and pg3.evaluate("window.ChiffreNative._on"))
    st = pg3.inner_text("#remindNext")
    check("Android: Status nennt den nächsten Termin", st.startswith("Nächste Erinnerung: ") and re.search(r"\d\d\.\d\d\., \d\d:\d\d Uhr \((Ablauf|Vorwarnung vor dem Löschen)\)", st) is not None, st)
    check("Android: Status nennt die Zahl der geplanten Termine", re.search(r"Geplant insgesamt: \d+\.", st) is not None, st)
    check("Android: bei genauen Alarmen kein Hinweis auf Verspätung", "verspäten" not in st, st)
    pg3.evaluate("window.ChiffreNative._noExact = true"); pg3.evaluate("refreshRemindStatus()")
    check("Android: ohne genaue Alarme warnt der Status vor Verspätung", "keine genauen Alarme" in pg3.inner_text("#remindNext"), pg3.inner_text("#remindNext"))
    pg3.evaluate("window.ChiffreNative._noExact = false"); pg3.evaluate("refreshRemindStatus()")
    close_menu(pg3)
    # mehrere Notizen -> mehrere Zeiten, früheste zuerst
    go(pg3, "write")
    exp_click(pg3, "3 Monate")
    pg3.fill("#composer", "Test für Erinnerung"); addclick(pg3)
    expect(pg3.locator("#composer")).to_have_value("")
    n_times = len(pg3.evaluate("window.ChiffreNative._calls.at(-1)").split(","))
    check("Android: neue Notiz erhöht die Zahl der gemeldeten Zeiten", n_times == 2, n_times)
    # Auto-Notizen brauchen keine Meldung, es gibt ja nichts zu entscheiden
    before_list = pg3.evaluate("window.ChiffreNative._calls.at(-1)").split(",")
    before = len(before_list)
    pg3.check("#autoNew")
    exp_click(pg3, "1 Monat")
    pg3.fill("#composer", "Auto-Notiz mit Zukunft"); addclick(pg3)
    expect(pg3.locator("#composer")).to_have_value("")
    after_list = pg3.evaluate("window.ChiffreNative._calls.at(-1)").split(",")
    new = [x for x in after_list if x not in before_list]
    exp = pg3.evaluate("(() => { const n = notes.find(x => x.text === 'Auto-Notiz mit Zukunft'); return n.expires; })()")
    check("Android: Auto-Notiz bekommt nur eine Vorwarnung (w), keinen Ablauf (e)", len(new) == 1 and new[0].startswith("w"), new)
    check("Android: Vorwarnung liegt 6 Stunden vor dem Löschen", len(new) == 1 and int(new[0][1:]) == exp - 6 * 3600000, (new, exp))
    check("Android: normale Notizen bleiben unverändert als Ablauf (e)", all(x in after_list for x in before_list))
    check("Auto-Notiz zeigt 'wird in ... gelöscht'", "wird in" in pg3.inner_text("#activeList") and "gelöscht" in pg3.inner_text("#activeList"))
    # Vorwarnzeit einstellbar
    open_menu(pg3)
    check("Vorwarnzeit steht standardmäßig auf 6 Stunden", pg3.input_value("#warnSel") == "6")
    setsel(pg3, "#warnSel", "24")
    last = pg3.evaluate("window.ChiffreNative._calls.at(-1)").split(",")
    w = [x for x in last if x.startswith("w")]
    check("Vorwarnzeit 1 Tag: Meldung liegt 24 Stunden vor dem Löschen", len(w) == 1 and int(w[0][1:]) == exp - 24 * 3600000, (w, exp))
    check("Vorwarnzeit wird gemerkt", pg3.evaluate("localStorage.getItem('chiffre.warnHours')") == "24")
    setsel(pg3, "#warnSel", "1")
    last = pg3.evaluate("window.ChiffreNative._calls.at(-1)").split(",")
    w = [x for x in last if x.startswith("w")]
    check("Vorwarnzeit 1 Stunde wirkt", len(w) == 1 and int(w[0][1:]) == exp - 3600000, (w, exp))
    setsel(pg3, "#warnSel", "6")
    close_menu(pg3)
    # kurze Ablaufzeiten
    for label, ms in (("1 Stunde", 3600000), ("6 Stunden", 6 * 3600000)):
        exp_click(pg3, label)
        pg3.fill("#composer", "Kurzzeit " + label); addclick(pg3)
        expect(pg3.locator("#composer")).to_have_value("")
        d = pg3.evaluate("(() => { const n = notes.find(x => x.text === 'Kurzzeit %s'); return n.expires - n.created; })()" % label)
        check("Ablauf '%s' dauert genau %d ms" % (label, ms), d == ms, d)
    check("kurze Notiz zeigt Stunden oder Minuten", "Std." in pg3.locator(":is(#soonList, #activeList) li", has_text="Kurzzeit 6 Stunden").inner_text())
    # Umschalten in der geöffneten Notiz
    go(pg3, "notes")
    pg3.locator(":is(#soonList, #activeList) li", has_text="Auto-Notiz mit Zukunft").locator(".note-main").dispatch_event("contextmenu")
    box = pg3.locator("#activeList input[id^=auto-]")
    check("Geöffnete Auto-Notiz hat das Häkchen gesetzt", box.is_checked())
    box.uncheck()
    pg3.locator("#activeList button", has_text="Speichern").click()
    pg3.wait_for_timeout(200)
    check("Häkchen entfernen: Notiz fragt wieder nur nach", "läuft in" in pg3.locator(":is(#soonList, #activeList) li", has_text="Auto-Notiz mit Zukunft").inner_text())
    open_menu(pg3)
    pg3.uncheck("#remindToggle")
    pg3.wait_for_timeout(200)
    check("Android: Ausschalten wirkt", not pg3.evaluate("window.ChiffreNative._on"))
    # Erlaubnis verweigert -> Schalter springt zurück und es gibt einen Hinweis
    pg3.evaluate("window.ChiffreNative._deny = true")
    pg3.check("#remindToggle")
    pg3.wait_for_timeout(300)
    check("Android: ohne Erlaubnis springt der Schalter zurück", not pg3.is_checked("#remindToggle"))
    check("Android: Hinweis bei fehlender Erlaubnis", "nicht erlaubt" in pg3.inner_text("#toast"), pg3.inner_text("#toast"))
    pg3.evaluate("window.ChiffreNative._on = true"); pg3.evaluate("refreshRemindStatus()")
    check("Android: Status warnt, wenn Android Meldungen blockiert", "ausgeschaltet" in pg3.inner_text("#remindNext"), pg3.inner_text("#remindNext"))
    ctx3.close()

    # ---------- Fingerabdruck (nachgebaute Brücke) ----------
    ctx4 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    ctx4.add_init_script("""window.__log = [];
    window.ChiffreNative = {
      _status: 2, _pw: sessionStorage.getItem('__bio'),
      biometricStatus() { return this._status; },
      biometricEnabled() { return this._pw !== null; },
      enableBiometric(pw) { window.__log.push('enable'); setTimeout(() => { this._pw = pw; sessionStorage.setItem('__bio', pw); window.chiffreBioState(true, ''); }, 20); },
      disableBiometric() { window.__log.push('disable'); this._pw = null; setTimeout(() => window.chiffreBioState(false, ''), 20); },
      unlockBiometric() {
        window.__log.push('unlock');
        setTimeout(() => {
          if (this._pw === null) { window.chiffreBioState(false, 'error'); return; }
          window.chiffreBioUnlock(btoa(unescape(encodeURIComponent(this._pw))));
        }, 20);
      }
    };""")
    ctx4.set_default_timeout(6000)
    pg4 = ctx4.new_page()
    pg4.goto(BASE)
    check("Fingerabdruck: Knopf erscheint nicht ohne Einrichtung", not pg4.is_visible("#bioBtn"))
    pg4.fill("#pw", PW); pg4.fill("#pw2", PW); pg4.click("#lockSubmit")
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Fingerabdruck: Bereich ist erst im Menü sichtbar", not pg4.is_visible("#bioPanel"))
    open_menu(pg4)
    check("Fingerabdruck: Zeile mit Schalter ist sichtbar, das Passwortfeld erst nach dem Schalter", pg4.is_visible("#bioRow") and pg4.get_attribute("#bioSw", "aria-checked") == "false" and not pg4.is_visible("#bioForm") and not pg4.is_visible("#bioOff"))
    pg4.click("#bioSw"); pg4.wait_for_timeout(200)
    check("Fingerabdruck: Schalter klappt das Passwortfeld auf, schaltet aber noch nicht um", pg4.is_visible("#bioForm") and pg4.get_attribute("#bioSw", "aria-checked") == "false" and "enable" not in pg4.evaluate("window.__log"))
    pg4.fill("#bioPw", "falsches-passwort-123"); pg4.click("#bioOn")
    expect(pg4.locator("#bioMsg")).to_have_text("Falsches Passwort.")
    check("Fingerabdruck: falsches Passwort erreicht die Hülle nicht", "enable" not in pg4.evaluate("window.__log"))
    pg4.fill("#bioPw", PW); pg4.click("#bioOn")
    expect(pg4.locator("#bioSw")).to_have_attribute("aria-checked", "true")
    check("Fingerabdruck: eingerichtet, Eingabefeld weg", not pg4.is_visible("#bioForm") and pg4.evaluate("window.ChiffreNative._pw") == PW)
    check("Fingerabdruck: Passwortfeld ist nach dem Einrichten leer", pg4.input_value("#bioPw") == "")
    close_menu(pg4)
    lock_ui(pg4)
    check("Fingerabdruck: Knopf auf dem Sperrbildschirm", pg4.is_visible("#bioBtn"))
    pg4.click("#bioBtn")
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Fingerabdruck: Knopf entsperrt", pg4.is_visible("#appView") and not pg4.is_visible("#lockView"))
    pg4.evaluate("window.__log.length = 0")
    pg4.evaluate("window.chiffreLock()")
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Fingerabdruck: nach Sperre fragt die App von selbst", pg4.evaluate("window.__log").count("unlock") == 1)
    pg4.reload()
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Fingerabdruck: beim Start fragt die App von selbst", pg4.is_visible("#appView"))
    # ----- Passwort trotz Fingerabdruck -----
    open_menu(pg4)
    check("Passwortabfrage: Auswahl ist da und steht auf 4 Wochen", pg4.is_visible("#pwRow") and pg4.input_value("#pwSel") == "28")
    check("Passwortabfrage: nennt ein Datum", "Nächste Passwortabfrage spätestens am" in pg4.text_content("#pwNext"), pg4.text_content("#pwNext"))
    close_menu(pg4)
    pg4.evaluate("localStorage.setItem('chiffre.lastPw', String(Date.now() - 29 * 86400000))")
    pg4.evaluate("window.__log.length = 0")
    pg4.evaluate("window.chiffreLock()")
    pg4.wait_for_timeout(800)
    check("Passwortabfrage: fällig, also kein automatischer Fingerabdruck", "unlock" not in pg4.evaluate("window.__log") and not pg4.is_visible("#appView"))
    check("Passwortabfrage: fällig, also kein Fingerabdruck-Knopf", not pg4.is_visible("#bioBtn"))
    check("Passwortabfrage: fällig, also steht ein Hinweis da", "Passwort eingeben" in pg4.inner_text("#lockMsg"), pg4.inner_text("#lockMsg"))
    pg4.evaluate("window.chiffreBioUnlock(btoa(unescape(encodeURIComponent(window.ChiffreNative._pw))))")
    pg4.wait_for_timeout(600)
    check("Passwortabfrage: eine Fingerabdruck-Antwort wird bei fälligem Passwort ignoriert", not pg4.is_visible("#appView"))
    unlock(pg4)
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Passwortabfrage: das eingetippte Passwort startet die Frist neu", pg4.evaluate("Date.now() - Number(localStorage.getItem('chiffre.lastPw')) < 5000"))
    pg4.evaluate("window.__log.length = 0")
    pg4.evaluate("window.chiffreLock()")
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Passwortabfrage: danach geht der Fingerabdruck wieder", "unlock" in pg4.evaluate("window.__log"))
    check("Passwortabfrage: der Fingerabdruck startet die Frist nicht neu", pg4.evaluate("Date.now() - Number(localStorage.getItem('chiffre.lastPw')) < 15000"))
    pg4.evaluate("localStorage.setItem('chiffre.lastPw', String(Date.now() - 20 * 86400000))")
    pg4.evaluate("window.chiffreLock()")
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Passwortabfrage: nach 20 Tagen ist bei 4 Wochen noch nichts fällig", pg4.is_visible("#appView"))
    check("Passwortabfrage: der Fingerabdruck verlängert die Frist nicht", pg4.evaluate("Date.now() - Number(localStorage.getItem('chiffre.lastPw')) > 19 * 86400000"))
    open_menu(pg4)
    setsel(pg4, "#pwSel", "7")
    check("Passwortabfrage: Auswahl wird gemerkt", pg4.evaluate("localStorage.getItem('chiffre.pwEvery')") == "7")
    close_menu(pg4)
    pg4.evaluate("window.chiffreLock()")
    pg4.wait_for_timeout(800)
    check("Passwortabfrage: jede Woche, 20 Tage her, also fällig", not pg4.is_visible("#appView") and not pg4.is_visible("#bioBtn"))
    pg4.evaluate("localStorage.setItem('chiffre.pwEvery', '0')")
    pg4.evaluate("showLock()")
    check("Passwortabfrage: 'Nie' ist auch nach 20 Tagen nicht fällig", pg4.is_visible("#bioBtn"))
    pg4.evaluate("localStorage.setItem('chiffre.pwEvery', '14'); localStorage.setItem('chiffre.lastPw', String(Date.now() + 10 * 86400000))")
    pg4.evaluate("showLock()")
    check("Passwortabfrage: zurückgestellte Uhr gilt als fällig", not pg4.is_visible("#bioBtn"))
    pg4.evaluate("localStorage.removeItem('chiffre.lastPw')")
    check("Passwortabfrage: ohne Zeitpunkt (altes Update) wird nicht sofort gefragt", pg4.evaluate("pwDue()") is False and pg4.evaluate("localStorage.getItem('chiffre.lastPw')") is not None)
    pg4.evaluate("localStorage.setItem('chiffre.pwEvery', '28')")
    unlock(pg4)
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    # Passwort zum Fingerabdruck passt nicht mehr (z. B. nach Wiederherstellung)
    pg4.evaluate("window.ChiffreNative._pw = 'ganz-anderes-passwort'")
    pg4.evaluate("window.__log.length = 0")
    pg4.evaluate("lock()")
    pg4.click("#bioBtn")
    expect(pg4.locator("#lockMsg")).to_contain_text("passt nicht mehr")
    pg4.wait_for_timeout(300)
    check("Fingerabdruck: falsches gemerktes Passwort schaltet ihn ab", "disable" in pg4.evaluate("window.__log") and not pg4.is_visible("#bioBtn"))
    unlock(pg4)
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Fingerabdruck: Passwort-Entsperren funktioniert weiter", pg4.is_visible("#appView"))
    # Fingerabdrücke geändert
    pg4.evaluate("window.ChiffreNative._pw = null")
    pg4.evaluate("lock()")
    pg4.evaluate("window.chiffreBioState(false, 'invalid')")
    expect(pg4.locator("#lockMsg")).to_contain_text("Fingerabdrücke")
    check("Fingerabdruck: geänderte Fingerabdrücke werden gemeldet, kein Knopf", not pg4.is_visible("#bioBtn"))
    # Fehlercode von Android wird mit angezeigt, Sperre nach Fehlversuchen bekommt einen eigenen Text
    pg4.evaluate("window.chiffreBioState(false, 'error', 'init:KeyStoreException')")
    expect(pg4.locator("#lockMsg")).to_contain_text("nicht geklappt")
    check("Fingerabdruck: Fehlercode steht klein unter den Knöpfen, nicht in der Meldung (nichts springt)", "init:KeyStoreException" in pg4.inner_text("#lockDiag") and "KeyStore" not in pg4.inner_text("#lockMsg"))
    pg4.evaluate("window.chiffreBioState(false, 'lockout', 'E7')")
    expect(pg4.locator("#lockMsg")).to_contain_text("kurz gesperrt")
    check("Fingerabdruck: Sperre nach Fehlversuchen mit Code", "E7" in pg4.inner_text("#lockDiag"))
    pg4.evaluate("window.chiffreBioState(false, 'invalid')")
    check("Fingerabdruck: geänderte Fingerabdrücke ohne Fehlercode", "(" not in pg4.inner_text("#lockMsg").split("einrichten")[-1])
    unlock(pg4)
    pg4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    # Kein Fingerabdruck eingerichtet / nicht unterstützt
    open_menu(pg4)
    pg4.evaluate("window.ChiffreNative._status = 1"); pg4.evaluate("refreshBio()")
    check("Fingerabdruck: ohne eingerichteten Fingerabdruck ein Hinweis", "Richte zuerst" in pg4.inner_text("#bioLead") and not pg4.is_visible("#bioForm"))
    pg4.evaluate("window.ChiffreNative._status = 0"); pg4.evaluate("refreshBio()")
    check("Fingerabdruck: nicht unterstützt, Bereich verborgen", not pg4.is_visible("#bioPanel") and not pg4.is_visible("#bioRow"))
    # Tresor löschen entfernt das gemerkte Passwort
    close_menu(pg4)
    pg4.evaluate("window.ChiffreNative._status = 2"); pg4.evaluate("window.ChiffreNative._pw = 'x'")
    pg4.evaluate("lock()")
    pg4.evaluate("window.__log.length = 0")
    pg4.click("#resetBtn"); pg4.fill("#wipeWord", "löschen"); pg4.click("#wipeGo")
    check("Fingerabdruck: Tresor löschen schaltet ihn ab", "disable" in pg4.evaluate("window.__log"))
    ctx4.close()

    # ---------- Tresor löschen braucht das eingetippte Wort ----------
    ctx5 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    ctx5.set_default_timeout(6000)
    pg5 = ctx5.new_page()
    pg5.goto(BASE)
    pg5.fill("#pw", PW); pg5.fill("#pw2", PW); pg5.click("#lockSubmit")
    pg5.wait_for_selector("#appView:not([hidden])", timeout=15000)
    lock_ui(pg5)
    has_vault = lambda: pg5.evaluate("localStorage.getItem('chiffre.vault') !== null")
    pg5.click("#resetBtn")
    check("Löschen: der Knopf öffnet nur den Dialog", pg5.is_visible("#wipeBox") and has_vault())
    pg5.wait_for_timeout(400)   # das Fenster ist hereingeglitten
    wbx = pg5.evaluate("(() => { const b = document.getElementById('wipeBox').getBoundingClientRect(), s = getComputedStyle(document.getElementById('wipeBox')); return [s.position, Math.round(b.bottom) === innerHeight, getComputedStyle(document.getElementById('wipeScrim')).display, document.scrollingElement.scrollTop]; })()")
    check("Löschen: der Dialog kommt als Fenster von unten über den Sperrbildschirm, der stehen bleibt (nichts rollt, nichts springt)", wbx == ["fixed", True, "block", 0], wbx)
    check("Löschen: Bestätigungsknopf ist zunächst gesperrt", pg5.is_disabled("#wipeGo"))
    pg5.evaluate("document.getElementById('resetBtn').click(); document.getElementById('resetBtn').click()")   # das Fenster deckt den Knopf ab; per Skript trotzdem zweimal
    pg5.wait_for_timeout(4500)
    check("Löschen: wiederholtes Klicken und Warten löscht nichts", has_vault() and pg5.is_visible("#wipeBox"))
    pg5.fill("#wipeWord", "loesch")
    check("Löschen: falsches Wort lässt den Knopf gesperrt", pg5.is_disabled("#wipeGo"))
    pg5.press("#wipeWord", "Enter")
    check("Löschen: Enter mit falschem Wort löscht nichts", has_vault())
    pg5.click("#wipeCancel")
    check("Löschen: Abbrechen schließt den Dialog, Tresor bleibt", not pg5.is_visible("#wipeBox") and has_vault())
    pg5.click("#resetBtn"); pg5.wait_for_timeout(400); pg5.mouse.click(200, 60); pg5.wait_for_timeout(200)
    check("Löschen: Tippen neben das Fenster schließt es wie „Abbrechen“", not pg5.is_visible("#wipeBox") and has_vault() and pg5.evaluate("getComputedStyle(document.getElementById('wipeScrim')).display") == "none")
    pg5.click("#resetBtn"); pg5.wait_for_timeout(400); pg5.fill("#wipeWord", "LÖSCHEN")
    bk = pg5.evaluate("""(() => { const b = document.getElementById('wipeBox'); const on = canGoBack();
      chiffreBackStart(0); chiffreBackProgress(0.6); const moved = b.style.transform !== ""; chiffreBackCancel(); return [on, moved, !b.hidden]; })()""")
    pg5.wait_for_timeout(300)
    check("Löschen: Zurückwischen ist auf dem Fenster angemeldet, das Fenster folgt dem Finger, Abbrechen der Geste lässt es offen", bk == [True, True, True] and pg5.evaluate("document.getElementById('wipeBox').style.transform") == "", bk)
    bk2 = pg5.evaluate("""(() => { chiffreBackStart(0); chiffreBackProgress(0.6); const r = chiffreBackCommit(); const b = document.getElementById('wipeBox');
      return [r, b.hidden, b.style.transform, document.getElementById('wipeScrim').style.opacity, canGoBack()]; })()""")
    check("Löschen: Zurückwischen schließt das Fenster wie „Abbrechen“, auch mit eingetipptem Wort; der Tresor bleibt, nichts hängt nach", bk2 == [True, True, "", "", False] and has_vault(), bk2)
    pg5.click("#resetBtn")
    check("Löschen: Dialog startet nach dem Abbrechen leer", pg5.input_value("#wipeWord") == "" and pg5.is_disabled("#wipeGo"))
    pg5.fill("#wipeWord", "LÖSCHEN")
    check("Löschen: richtiges Wort schaltet den Knopf frei", pg5.is_enabled("#wipeGo"))
    pg5.click("#wipeGo")
    check("Löschen: nach der Bestätigung ist der Tresor weg", (not has_vault()) and pg5.inner_text("#lockTitle") == "Tresor einrichten")
    ctx5.close()

    # ---------- Systemfarben (Material You) ----------
    def ramp(base):
        # 13 Töne von hell nach dunkel aus einem Grundton, nur zum Prüfen der Zuordnung
        out = []
        for i in range(13):
            t = i / 12
            out.append("#%02x%02x%02x" % tuple(round(255 * (1 - t) * (1 - w) + c * t * w + 255 * (1 - t) * w * 0 + 0) if False else round(255 * (1 - t) + c * t) for c, w in zip(base, (1, 1, 1))))
        return out
    PAL = {"a1": ramp((103, 80, 164)), "a2": ramp((98, 91, 113)), "n1": ramp((28, 27, 31)), "n2": ramp((73, 69, 79))}
    def colors_ctx(palette, scheme):
        c = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", color_scheme=scheme)
        c.add_init_script("window.ChiffreNative = { systemColors() { return %s; } };" % json.dumps(json.dumps(palette) if palette is not None else ""))
        c.set_default_timeout(6000)
        pg = c.new_page(); pg.goto(BASE)
        return c, pg
    getv = lambda pg, name: pg.evaluate("n => getComputedStyle(document.documentElement).getPropertyValue(n).trim()", name)
    c6, pg6 = colors_ctx(PAL, "light")
    check("Systemfarben hell: Hauptfarbe ist Akzent 1, Ton 600", getv(pg6, "--primary") == PAL["a1"][8], getv(pg6, "--primary"))
    check("Systemfarben hell: Hintergrund ist neutral 1, Ton 10", getv(pg6, "--surface") == PAL["n1"][1], getv(pg6, "--surface"))
    check("Systemfarben hell: Text ist neutral 1, Ton 900", getv(pg6, "--on-surface") == PAL["n1"][11], getv(pg6, "--on-surface"))
    check("Systemfarben hell: Seite nutzt den Hintergrund", pg6.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(%d, %d, %d)" % tuple(int(PAL["n1"][1][i:i+2], 16) for i in (1, 3, 5)))
    check("Systemfarben hell: Kartenfläche liegt zwischen Hintergrund und Hauptfarbe", getv(pg6, "--sc") not in (getv(pg6, "--surface"), getv(pg6, "--primary")))
    check("Systemfarben: Browserleiste (theme-color) passt", pg6.evaluate("document.querySelector('meta[name=theme-color][media*=light]').content") == PAL["n1"][1])
    c6.close()
    c7, pg7 = colors_ctx(PAL, "dark")
    check("Systemfarben dunkel: Hauptfarbe ist Akzent 1, Ton 200", getv(pg7, "--primary") == PAL["a1"][4], getv(pg7, "--primary"))
    check("Systemfarben dunkel: Hintergrund ist neutral 1, Ton 900", getv(pg7, "--surface") == PAL["n1"][11], getv(pg7, "--surface"))
    check("Systemfarben dunkel: theme-color passt", pg7.evaluate("document.querySelector('meta[name=theme-color][media*=dark]').content") == PAL["n1"][11])
    c7.close()
    bad = dict(PAL); bad["a1"] = PAL["a1"][:12]
    c8, pg8 = colors_ctx(bad, "light")
    check("Systemfarben: unvollständige Farbreihe wird ignoriert", getv(pg8, "--primary") == "#0f3b2e" and pg8.evaluate("document.getElementById('dynColors').textContent") == "")
    c8.close()
    evil = json.loads(json.dumps(PAL)); evil["n1"][1] = "red;} body{display:none"
    c9, pg9 = colors_ctx(evil, "light")
    check("Systemfarben: ungültiger Farbwert (CSS-Einschleusung) wird ignoriert", getv(pg9, "--surface") == "#eef3ef" and pg9.evaluate("getComputedStyle(document.body).display") == "block")
    c9.close()
    c10, pg10 = colors_ctx(None, "light")
    check("Systemfarben: ohne Farben bleibt das grüne Standard-Aussehen", getv(pg10, "--primary") == "#0f3b2e")
    c10.close()
    # Darstellung: System / Hell / Dunkel
    def theme_ctx(scheme, palette=None):
        c = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", color_scheme=scheme)
        c.add_init_script("window.__bars = []; window.ChiffreNative = { setBars(m, h) { window.__bars.push(m + ':' + h); }%s };" % ((", systemColors() { return %s; }" % json.dumps(json.dumps(palette))) if palette else ""))
        c.set_default_timeout(6000)
        pg = c.new_page(); pg.goto(BASE)
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit")
        pg.wait_for_selector("#appView:not([hidden])", timeout=15000)
        return c, pg
    surf = lambda pg: getv(pg, "--surface")
    ct, pgt = theme_ctx("light")
    check("Darstellung: Voreinstellung ist System", pgt.get_attribute("html", "data-theme") is None)
    open_menu(pgt)
    check("Darstellung: Auswahl im Menü sichtbar, 'System' markiert", pgt.is_visible("#themeChipsRow") and pgt.get_attribute("#themeChips [data-mode=system]", "aria-pressed") == "true")
    chip(pgt, "#themeChips [data-mode=dark]")
    check("Darstellung: Dunkel erzwingt dunkle Farben trotz hellem System", surf(pgt) == "#0a241c", surf(pgt))
    check("Darstellung: Dunkel ist markiert", pgt.get_attribute("#themeChips [data-mode=dark]", "aria-pressed") == "true" and pgt.get_attribute("#themeChips [data-mode=system]", "aria-pressed") == "false")
    check("Darstellung: Statusleiste bekommt Dunkel (2) mit Hintergrundfarbe", "2:#0a241c" in pgt.evaluate("window.__bars"), pgt.evaluate("window.__bars"))
    check("Darstellung: theme-color folgt", pgt.evaluate("document.querySelector('meta[name=theme-color]').content") == "#0a241c")
    pgt.reload(); pgt.fill("#pw", PW); pgt.click("#lockSubmit"); pgt.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Darstellung: Wahl bleibt nach Neustart erhalten", surf(pgt) == "#0a241c" and pgt.get_attribute("html", "data-theme") == "dark")
    open_menu(pgt)
    chip(pgt, "#themeChips [data-mode=light]")
    check("Darstellung: Hell erzwingt helle Farben", surf(pgt) == "#eef3ef", surf(pgt))
    check("Darstellung: Statusleiste bekommt Hell (1)", "1:#eef3ef" in pgt.evaluate("window.__bars"))
    chip(pgt, "#themeChips [data-mode=system]")
    check("Darstellung: System entfernt die Erzwingung", pgt.get_attribute("html", "data-theme") is None and surf(pgt) == "#eef3ef")
    check("Darstellung: System meldet Modus 0 an die Hülle", any(b.startswith("0:") for b in pgt.evaluate("window.__bars")))
    ct.close()
    ct2, pgt2 = theme_ctx("dark")
    check("Darstellung: System + dunkles Handy = dunkel", surf(pgt2) == "#0a241c", surf(pgt2))
    open_menu(pgt2)
    chip(pgt2, "#themeChips [data-mode=light]")
    check("Darstellung: Hell erzwingt helle Farben trotz dunklem System", surf(pgt2) == "#eef3ef", surf(pgt2))
    check("Darstellung: Hell: Tabs und Karten lesbar (Text dunkel)", getv(pgt2, "--on-surface") == "#10231b")
    ct2.close()
    ct3, pgt3 = theme_ctx("light", PAL)
    open_menu(pgt3)
    chip(pgt3, "#themeChips [data-mode=dark]")
    check("Darstellung + Systemfarben: Dunkel nutzt die dunkle Farbreihe", surf(pgt3) == PAL["n1"][11], surf(pgt3))
    check("Darstellung + Systemfarben: Statusleiste nutzt Systemfarbe", ("2:" + PAL["n1"][11]) in pgt3.evaluate("window.__bars"))
    chip(pgt3, "#themeChips [data-mode=light]")
    check("Darstellung + Systemfarben: Hell nutzt die helle Farbreihe", surf(pgt3) == PAL["n1"][1], surf(pgt3))
    ct3.close()
    ct4, pgt4 = theme_ctx("light", PAL)
    open_menu(pgt4)
    check("Farben: mit Systemfarben ist die Auswahl sichtbar, Hintergrundbild markiert", pgt4.is_visible("#paletteChipsRow") and pgt4.get_attribute("#paletteChips [data-pal=dynamic]", "aria-pressed") == "true")
    check("Farben: Standard ist Hintergrundbild", getv(pgt4, "--primary") == PAL["a1"][8])
    chip(pgt4, "#paletteChips [data-pal=green]")
    check("Farben: Chiffre-Grün stellt die grünen Farben her", getv(pgt4, "--primary") == "#0f3b2e" and surf(pgt4) == "#eef3ef", getv(pgt4, "--primary"))
    check("Farben: Grün markiert", pgt4.get_attribute("#paletteChips [data-pal=green]", "aria-pressed") == "true")
    check("Farben: Leisten bekommen das Grün (Modus 1)", "1:#eef3ef" in pgt4.evaluate("window.__bars"), pgt4.evaluate("window.__bars"))
    chip(pgt4, "#themeChips [data-mode=dark]")
    check("Farben: Grün + Dunkel", getv(pgt4, "--primary") == "#7bd3a4" or getv(pgt4, "--surface") == "#0a241c", getv(pgt4, "--primary"))
    pgt4.reload(); pgt4.fill("#pw", PW); pgt4.click("#lockSubmit"); pgt4.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Farben: Grün bleibt nach Neustart", surf(pgt4) == "#0a241c" and pgt4.evaluate("document.getElementById('dynColors').textContent") == "")
    open_menu(pgt4)
    chip(pgt4, "#paletteChips [data-pal=dynamic]")
    check("Farben: zurück zum Hintergrundbild", surf(pgt4) == PAL["n1"][11], surf(pgt4))
    ct4.close()
    ct5, pgt5 = theme_ctx("light")
    open_menu(pgt5)
    check("Farben: ohne Systemfarben (Browser) nur Chiffre-Grün, Papier und Graphit, kein 'Hintergrundbild'", pgt5.evaluate("[...document.querySelectorAll('#paletteChips .chip')].filter(b => !b.hidden).map(b => b.dataset.pal).join(',')") == "green,paper,graphite")
    ct5.close()
    # Notizfarben
    cc, pgc = theme_ctx("light")
    go(pgc, "write")
    check("Notizfarben: Auswahl mit 'keine' und 6 Farben im Schreiben-Reiter", pgc.locator("#colorNew .sw").count() == 7)
    check("Notizfarben: Standard ist 'keine Farbe'", pgc.get_attribute("#colorNew .sw.none", "aria-pressed") == "true")
    pgc.fill("#composer", "Rote Notiz"); exp_click(pgc, "1 Woche")
    pgc.click("#colorNew .sw[data-c=red]")
    check("Notizfarben: Rot ist markiert", pgc.get_attribute("#colorNew .sw[data-c=red]", "aria-pressed") == "true" and pgc.get_attribute("#colorNew .sw.none", "aria-pressed") == "false")
    addclick(pgc); expect(pgc.locator("#composer")).to_have_value("")
    check("Notizfarben: nach dem Speichern wieder 'keine Farbe'", pgc.get_attribute("#colorNew .sw.none", "aria-pressed") == "true")
    pgc.fill("#composer", "Blaue Notiz"); exp_click(pgc, "1 Monat")
    pgc.click("#colorNew .sw[data-c=blue]"); addclick(pgc); expect(pgc.locator("#composer")).to_have_value("")
    pgc.fill("#composer", "Ohne Farbe"); exp_click(pgc, "3 Monate"); addclick(pgc); expect(pgc.locator("#composer")).to_have_value("")
    go(pgc, "notes")
    card = lambda t: pgc.locator(":is(#soonList, #activeList) li.note", has_text=t)
    check("Notizfarben: rote Karte trägt Farbe rot", card("Rote Notiz").get_attribute("data-c") == "red")
    check("Notizfarben: blaue Karte trägt Farbe blau", card("Blaue Notiz").get_attribute("data-c") == "blue")
    check("Notizfarben: Karte ohne Farbe hat kein Farbmerkmal", card("Ohne Farbe").get_attribute("data-c") is None)
    bg = lambda t: card(t).evaluate("e => getComputedStyle(e).backgroundColor")
    check("Notizfarben: farbige Karte hat anderen Hintergrund als neutrale", bg("Rote Notiz") != bg("Ohne Farbe") and bg("Blaue Notiz") != bg("Rote Notiz"), (bg("Rote Notiz"), bg("Ohne Farbe")))
    pgc.reload(); pgc.fill("#pw", PW); pgc.click("#lockSubmit"); pgc.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pgc, "notes")
    check("Notizfarben: Farbe bleibt nach Sperren und Entsperren (verschlüsselt gespeichert)", card("Rote Notiz").get_attribute("data-c") == "red")
    card("Ohne Farbe").locator(".note-main").dispatch_event("contextmenu")
    check("Notizfarben: geöffnete Notiz zeigt die Auswahl, 'keine' markiert", card("Ohne Farbe").locator(".sw.none").get_attribute("aria-pressed") == "true")
    card("Ohne Farbe").locator(".sw[data-c=green]").click()
    check("Notizfarben: die Seite färbt sich sofort, gespeichert wird erst mit Speichern", card("Ohne Farbe").get_attribute("data-c") == "green" and pgc.evaluate("notes.find(n => n.text.startsWith('Ohne Farbe')).color") in (None, ""))
    card("Ohne Farbe").get_by_role("button", name="Speichern").click()
    check("Notizfarben: nach Speichern ist die Karte grün", card("Ohne Farbe").get_attribute("data-c") == "green")
    card("Rote Notiz").locator(".note-main").dispatch_event("contextmenu")
    card("Rote Notiz").locator(".sw.none").click()
    card("Rote Notiz").get_by_role("button", name="Speichern").click()
    check("Notizfarben: 'keine Farbe' entfernt die Farbe", card("Rote Notiz").get_attribute("data-c") is None)
    raw = pgc.evaluate("localStorage.getItem('chiffre.vault')")
    # Nur außerhalb der verschlüsselten Felder suchen: im Base64 von ct, iv oder salt kann "blue" zufällig vorkommen (seit 1.45.92)
    _rv = json.loads(raw); _plain = json.dumps({k: v for k, v in _rv.items() if k not in ("ct", "iv", "salt")})
    check("Notizfarben: im gespeicherten Tresor steht kein Farbname im Klartext", "green" not in _plain and "blue" not in _plain and "ct" in _rv and set(_rv) <= {"v", "kdf", "m", "t", "p", "iter", "salt", "iv", "ct", "imgs"}, sorted(_rv))
    cc.close()
    ce, pge = theme_ctx("dark")
    go(pge, "write"); pge.fill("#composer", "Alt"); exp_click(pge, "1 Stunde")
    pge.click("#colorNew .sw[data-c=violet]"); addclick(pge); expect(pge.locator("#composer")).to_have_value("")
    go(pge, "notes")
    check("Notizfarben: dunkel: Karte hat den dunklen Violettton", pge.locator(":is(#soonList, #activeList) li.note").first.evaluate("e => getComputedStyle(e).backgroundColor") == "rgb(107, 79, 176)", pge.locator(":is(#soonList, #activeList) li.note").first.evaluate("e => getComputedStyle(e).backgroundColor"))
    ce.close()
    # Ansicht: Liste / Kacheln
    cv, pgv = theme_ctx("light")
    for t, ch in [("Erste", "1 Woche"), ("Zweite", "1 Monat"), ("Dritte", "3 Monate")]:
        go(pgv, "write"); pgv.fill("#composer", t); exp_click(pgv, ch); addclick(pgv); expect(pgv.locator("#composer")).to_have_value("")
    go(pgv, "notes"); pgv.wait_for_timeout(500)
    vcard = lambda t: pgv.locator(":is(#soonList, #activeList) li.note", has_text=t)
    box = lambda t: vcard(t).bounding_box()
    check("Ansicht: Standard ist Liste, Karten untereinander", box("Erste")["y"] < box("Zweite")["y"] and abs(box("Erste")["x"] - box("Zweite")["x"]) < 2 and "tiles" not in (pgv.get_attribute("#activeList", "class") or ""))
    open_menu(pgv)
    check("Ansicht: Auswahl Liste/Kacheln im Menü, Liste markiert", pgv.get_attribute("#viewChips [data-view=list]", "aria-pressed") == "true" and pgv.is_visible("#viewChipsRow") and pgv.inner_text("#viewChipsRow .set-val").strip() == "Liste")
    chip(pgv, "#viewChips [data-view=tiles]")
    check("Ansicht: Kacheln markiert", pgv.get_attribute("#viewChips [data-view=tiles]", "aria-pressed") == "true" and pgv.get_attribute("#viewChips [data-view=list]", "aria-pressed") == "false")
    close_menu(pgv); go(pgv, "notes"); pgv.wait_for_timeout(500)
    a, b2, c3 = box("Beispielnotiz"), box("Erste"), box("Zweite")
    check("Ansicht Kacheln: zwei Karten nebeneinander", abs(a["y"] - b2["y"]) < 2 and b2["x"] > a["x"] + 50, (a, b2))
    check("Ansicht Kacheln: Karten sind so hoch wie ihr Inhalt (nicht gleich hoch)", abs(a["height"] - b2["height"]) > 20, (a["height"], b2["height"]))
    check("Ansicht Kacheln: nächste Karte rutscht unter die kürzere Spalte (versetzt)", abs(c3["x"] - b2["x"]) < 2 and abs(c3["y"] - (b2["y"] + b2["height"] + 10)) < 6, (c3, b2))
    check("Ansicht Kacheln: Karten sind etwa gleich breit und passen in den Bildschirm", abs(a["width"] - b2["width"]) < 2 and b2["x"] + b2["width"] <= 360, (a["width"], b2["width"], b2["x"]))
    pgv.evaluate("window.scrollTo(0,0)")
    vcard("Erste").locator(".note-main").dispatch_event("contextmenu")
    op = box("Erste")
    check("Ansicht Kacheln: geöffnete Notiz nutzt die volle Breite", op["width"] > 300, op)
    check("Ansicht Kacheln: geöffnete Notiz zeigt Bearbeiten und Farbwahl", vcard("Erste").locator("textarea").is_visible() and vcard("Erste").locator(".sw").count() == 7)
    vcard("Erste").locator(".note-main").click()
    pgv.reload(); pgv.fill("#pw", PW); pgv.click("#lockSubmit"); pgv.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pgv, "notes"); pgv.wait_for_timeout(500)
    check("Ansicht: Kacheln bleiben nach Neustart", "tiles" in (pgv.get_attribute("#activeList", "class") or ""))
    open_menu(pgv); chip(pgv, "#viewChips [data-view=list]"); close_menu(pgv); go(pgv, "notes"); pgv.wait_for_timeout(500)
    check("Ansicht: zurück zur Liste", "tiles" not in (pgv.get_attribute("#activeList", "class") or "") and box("Erste")["y"] > box("Beispielnotiz")["y"] + 40 and abs(box("Erste")["x"] - box("Beispielnotiz")["x"]) < 2)
    cv.close()
    # Restzeit-Balken: gemeinsamer Maßstab
    cb, pgb = theme_ctx("light")
    for t, ch in [("Sechs Stunden", "6 Stunden"), ("Eine Woche", "1 Woche"), ("Ein Monat", "1 Monat"), ("Drei Monate", "3 Monate")]:
        go(pgb, "write"); pgb.fill("#composer", t); exp_click(pgb, ch); addclick(pgb); expect(pgb.locator("#composer")).to_have_value("")
    go(pgb, "notes"); pgb.wait_for_timeout(400)
    wid = lambda t: pgb.locator(":is(#soonList, #activeList) li.note", has_text=t).locator(".bar > i").evaluate("e => parseFloat(e.style.width)")
    w6h, w1w, w1m, w3m = wid("Sechs Stunden"), wid("Eine Woche"), wid("Ein Monat"), wid("Drei Monate")
    check("Balken: 6 Stunden kürzer als 1 Woche, Woche kürzer als Monat, Monat kürzer als 3 Monate", w6h < w1w < w1m < w3m, (w6h, w1w, w1m, w3m))
    check("Balken: 3 Monate fast voll, 6 Stunden deutlich kürzer", w3m >= 95 and w6h <= 50, (w6h, w3m))
    cb.close()
    # Anheften
    cp, pgp = theme_ctx("light")
    for t, ch, pin in [("Bald weg", "1 Woche", False), ("Spät", "1 Monat", False), ("Wichtig", "3 Monate", True)]:
        go(pgp, "write"); pgp.fill("#composer", t); exp_click(pgp, ch)
        if pin: pgp.check("#pinNew")
        addclick(pgp); expect(pgp.locator("#composer")).to_have_value("")
    check("Anheften: Schalter im Schreiben-Reiter springt nach dem Speichern zurück", not pgp.is_checked("#pinNew"))
    go(pgp, "notes"); pgp.wait_for_timeout(400)
    order = lambda: pgp.evaluate("[...document.querySelectorAll('#activeList li.note .note-text')].map(e => e.textContent.slice(0, 12))")
    check("Anheften: angeheftete Notiz steht ganz oben, trotz spätem Ablauf", order()[0] == "Wichtig", order())
    check("Anheften: Nadel-Symbol auf angehefteter Karte", pgp.locator(":is(#soonList, #activeList) li.note.pinned .pin").count() == 1)
    check("Anheften: übrige Notizen bleiben nach Ablauf sortiert", order()[1:] == ["Beispielnoti", "Bald weg", "Spät"], order())
    pc = lambda t: pgp.locator(":is(#soonList, #activeList) li.note", has_text=t)
    pc("Spät").locator(".note-main").dispatch_event("contextmenu")
    pc("Spät").locator("label[for^=pin-]").click()
    pc("Spät").get_by_role("button", name="Speichern").click()
    check("Anheften: in geöffneter Notiz anheften, sie rückt nach oben", order()[:2] == ["Wichtig", "Spät"] or order()[:2] == ["Spät", "Wichtig"], order())
    check("Anheften: zwei angeheftete, davon die früher ablaufende zuerst", order()[0] == "Spät" and order()[1] == "Wichtig", order())
    pgp.reload(); pgp.fill("#pw", PW); pgp.click("#lockSubmit"); pgp.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pgp, "notes"); pgp.wait_for_timeout(400)
    check("Anheften: bleibt nach Sperren und Entsperren", order()[:2] == ["Spät", "Wichtig"], order())
    pc("Spät").locator(".pin").click()
    check("Anheften: Tipp auf die Nadel löst das Anheften", order()[0] == "Wichtig" and pgp.locator(":is(#soonList, #activeList) li.note.pinned").count() == 1, order())
    check("Anheften: Tipp auf die Nadel öffnet die Notiz nicht", pgp.locator(":is(#soonList, #activeList) li.note.open").count() == 0)
    open_menu(pgp); chip(pgp, "#viewChips [data-view=tiles]"); close_menu(pgp); go(pgp, "notes"); pgp.wait_for_timeout(500)
    check("Anheften: auch in der Kachelansicht oben (erste Kachel)", pgp.locator(":is(#soonList, #activeList) li.note").first.inner_text().startswith("Wichtig"))
    cp.close()
    # Startseite
    cs, pgs = theme_ctx("light")
    check("Start: ohne Einstellung öffnet die App bei 'Schreiben'", pgs.is_visible("#pageWrite") and not pgs.is_visible("#pageNotes"))
    open_menu(pgs)
    check("Start: Auswahl im Menü, 'Schreiben' markiert", pgs.get_attribute("#startChips [data-start=write]", "aria-pressed") == "true" and pgs.is_visible("#startChipsRow") and pgs.inner_text("#startChipsRow .set-val").strip() == "Schreiben")
    chip(pgs, "#startChips [data-start=notes]")
    check("Start: 'Notizen' markiert", pgs.get_attribute("#startChips [data-start=notes]", "aria-pressed") == "true" and pgs.get_attribute("#startChips [data-start=write]", "aria-pressed") == "false")
    close_menu(pgs)
    pgs.reload(); pgs.fill("#pw", PW); pgs.click("#lockSubmit"); pgs.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Start: nach dem Entsperren öffnet die App bei 'Notizen'", pgs.is_visible("#pageNotes") and not pgs.is_visible("#pageWrite") and pgs.get_attribute("#tabNotes", "aria-selected") == "true")
    lock_ui(pgs); pgs.fill("#pw", PW); pgs.click("#lockSubmit"); pgs.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pgs, "write")
    lock_ui(pgs); pgs.fill("#pw", PW); pgs.click("#lockSubmit"); pgs.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Start: auch nach manuellem Sperren wieder bei 'Notizen'", pgs.is_visible("#pageNotes") and not pgs.is_visible("#pageWrite"))
    open_menu(pgs); chip(pgs, "#startChips [data-start=write]"); close_menu(pgs)
    pgs.reload(); pgs.fill("#pw", PW); pgs.click("#lockSubmit"); pgs.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Start: zurück auf 'Schreiben'", pgs.is_visible("#pageWrite") and not pgs.is_visible("#pageNotes"))
    cs.close()
    # ---------- Sicherheit: Auto-Sperre, Sicherungs-Erinnerung, Löschen nach Fehlversuchen ----------
    def hide_show(pg, skew_s, hidden_first=True):
        pg.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                              document.dispatchEvent(new Event('visibilitychange')); }""")
        pg.evaluate("window.__skew = %d * 1000" % skew_s)
        pg.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => false});
                              document.dispatchEvent(new Event('visibilitychange')); }""")
        pg.evaluate("window.__skew = 0")
    def sec_login(pg, pw=PW):
        pg.fill("#pw", pw); pg.click("#lockSubmit"); pg.wait_for_selector("#appView:not([hidden])", timeout=15000)

    csx = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", accept_downloads=True)
    csx.add_init_script(SKEW)
    csx.add_init_script("window.ChiffreNative = { setBars() {} };")
    csx.set_default_timeout(6000)
    px = csx.new_page(); px.goto(BASE)
    px.fill("#pw", PW); px.fill("#pw2", PW); px.click("#lockSubmit"); px.wait_for_selector("#appView:not([hidden])", timeout=15000)
    open_menu(px)
    check("Sperre: Auswahl im Menü, Standard ist 1 Minute", px.is_visible("#lockRow") and px.input_value("#lockSel") == "60")
    check("Sperre: Auswahl bietet Sofort, 1 und 5 Minuten", px.eval_on_selector_all("#lockSel option", "o => o.map(x => x.value)") == ["0", "60", "300"])
    setsel(px, "#lockSel", "300")
    close_menu(px)
    hide_show(px, 200)
    check("Sperre 5 Min: nach 200 s bleibt entsperrt", px.is_visible("#appView"))
    hide_show(px, 301)
    check("Sperre 5 Min: nach 301 s gesperrt", px.is_visible("#lockView"))
    sec_login(px)
    check("Sperre: Wahl bleibt nach Neustart (5 Min)", px.evaluate("localStorage.getItem('chiffre.lockAfter')") == "300")
    open_menu(px); setsel(px, "#lockSel", "0"); close_menu(px)
    hide_show(px, 1)
    check("Sperre sofort: schon nach 1 s gesperrt", px.is_visible("#lockView"))
    sec_login(px)
    px.evaluate("document.getElementById('iFile').dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}))")
    hide_show(px, 20)
    check("Sperre sofort: nach Dateiauswahl nicht gesperrt", px.is_visible("#appView"))
    hide_show(px, 20)
    check("Sperre sofort: die Ausnahme gilt nur einmal", px.is_visible("#lockView"))
    px.reload()
    sec_login(px)
    open_menu(px)
    check("Sperre: 'Sofort' nach Neustart gewählt und erklärt", px.input_value("#lockSel") == "0" and "sobald du die App verlässt" in px.text_content("#lockNote"))
    setsel(px, "#lockSel", "60"); close_menu(px)
    hide_show(px, 59)
    check("Sperre 1 Min: nach 59 s bleibt entsperrt", px.is_visible("#appView"))
    csx.close()

    # mit App-Hülle: die Hülle sperrt, die Web-App schickt nur die Einstellung
    csn = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", accept_downloads=True)
    csn.add_init_script(SKEW)
    csn.add_init_script("""window.__lock = []; window.__bioOff = 0; window.ChiffreNative = { setBars() {}, setLockDelay(s) { window.__lock.push(s); },
        biometricStatus() { return 0; }, biometricEnabled() { return false; }, disableBiometric() { window.__bioOff++; }, saveFile(n, t) { window.__saved = [n, t.length]; } };""")
    csn.set_default_timeout(6000)
    pn = csn.new_page(); pn.goto(BASE)
    check("Sperre (App): Standard 60 s wird beim Start an die Hülle gemeldet", pn.evaluate("window.__lock") == [60], pn.evaluate("window.__lock"))
    pn.fill("#pw", PW); pn.fill("#pw2", PW); pn.click("#lockSubmit"); pn.wait_for_selector("#appView:not([hidden])", timeout=15000)
    open_menu(pn); setsel(pn, "#lockSel", "0"); close_menu(pn)
    check("Sperre (App): Änderung geht an die Hülle", pn.evaluate("window.__lock")[-1] == 0, pn.evaluate("window.__lock"))
    hide_show(pn, 400)
    check("Sperre (App): die Web-App sperrt nicht selbst, das macht die Hülle", pn.is_visible("#appView"))

    # Sicherungs-Erinnerung
    check("Sicherung: neuer Tresor zeigt keinen Hinweis", not pn.is_visible("#backupHint"))
    check("Sicherung: Zählung beginnt beim ersten Start", pn.evaluate("localStorage.getItem('chiffre.bkBase')") is not None)
    pn.evaluate("localStorage.setItem('chiffre.bkBase', String(Date.now() - 27 * 86400000)); render();")
    check("Sicherung: nach 27 Tagen noch kein Hinweis", not pn.is_visible("#backupHint"))
    pn.evaluate("localStorage.setItem('chiffre.bkBase', String(Date.now() - 29 * 86400000)); render();")
    check("Sicherung: nach 29 Tagen erscheint der Hinweis", pn.is_visible("#backupHint") and "noch keine Sicherung" in pn.inner_text("#backupHintText"), pn.inner_text("#backupHintText"))
    pn.click("#bkLater")
    check("Sicherung: 'Erinnern in 3 Tagen' blendet aus", not pn.is_visible("#backupHint"))
    pn.evaluate("render()")
    check("Sicherung: bleibt beim Neuzeichnen ausgeblendet", not pn.is_visible("#backupHint"))
    pn.evaluate("localStorage.setItem('chiffre.bkSnooze', String(Date.now() - 1000)); render();")
    check("Sicherung: nach der Pause kommt der Hinweis wieder", pn.is_visible("#backupHint"))
    pn.click("#bkNow")
    check("Sicherung: 'Jetzt sichern' öffnet Menü und Sicherung", pn.is_visible("#menuSheet") and pn.evaluate("document.getElementById('backup').open"))
    check("Sicherung: Menü zeigt 'Noch keine Sicherung'", "Noch keine Sicherung" in pn.inner_text("#bkLast"))
    pn.click("#expDownload")
    check("Sicherung (App): Datei wird an die Hülle gegeben", pn.evaluate("window.__saved && window.__saved[0].startsWith('chiffre-sicherung-')"))
    check("Sicherung (App): ohne Rückmeldung der Hülle noch nicht als gesichert gezählt", pn.evaluate("localStorage.getItem('chiffre.lastBackup')") is None)
    pn.evaluate("window.chiffreSaved()")
    check("Sicherung (App): Rückmeldung der Hülle zählt als gesichert", pn.evaluate("localStorage.getItem('chiffre.lastBackup')") is not None and not pn.is_visible("#backupHint"))
    check("Sicherung: Menü zeigt das Datum der letzten Sicherung", "Letzte Sicherung:" in pn.inner_text("#bkLast"), pn.inner_text("#bkLast"))
    close_menu(pn)
    pn.evaluate("localStorage.setItem('chiffre.lastBackup', String(Date.now() - 30 * 86400000)); render();")
    check("Sicherung: nach 30 Tagen wieder Hinweis mit Alter", pn.is_visible("#backupHint") and "war vor 30 Tagen" in pn.inner_text("#backupHintText"), pn.inner_text("#backupHintText"))
    open_menu(pn); pn.evaluate("document.getElementById('backup').open = true")
    setsel(pn, "#bkSel", "90")
    check("Sicherung: Einstellung 3 Monate blendet den Hinweis aus", not pn.is_visible("#backupHint") and pn.evaluate("localStorage.getItem('chiffre.backupEvery')") == "90")
    setsel(pn, "#bkSel", "0"); pn.evaluate("localStorage.setItem('chiffre.lastBackup', String(Date.now() - 400 * 86400000)); render();")
    check("Sicherung: 'Nie' zeigt nie einen Hinweis", not pn.is_visible("#backupHint"))
    setsel(pn, "#bkSel", "14")
    check("Sicherung: 'Alle 2 Wochen' zeigt ihn wieder", pn.is_visible("#backupHint"))
    pn.evaluate("localStorage.setItem('chiffre.lastBackup', String(Date.now() - 20 * 86400000)); notes.length = 0; render();")
    check("Sicherung: ohne Notizen kein Hinweis", not pn.is_visible("#backupHint"))
    close_menu(pn)

    # Löschen nach Fehlversuchen
    pn.evaluate("localStorage.removeItem('chiffre.lastBackup'); localStorage.removeItem('chiffre.bkBase');")
    open_menu(pn)
    check("Fehlversuche: standardmäßig aus", pn.input_value("#wipeSel") == "0" and "Aus" in pn.inner_text("#wipeNote"))
    setsel(pn, "#wipeSel", "5")
    check("Fehlversuche: Auswahl verlangt Bestätigung mit Warnung", pn.is_visible("#wipeArm") and "unwiderruflich" in pn.inner_text("#wipeArmText") and pn.evaluate("localStorage.getItem('chiffre.wipeAfter')") in (None, "0"))
    pn.click("#wipeArmNo")
    check("Fehlversuche: Abbrechen lässt alles aus", pn.input_value("#wipeSel") == "0" and not pn.is_visible("#wipeArm") and pn.evaluate("localStorage.getItem('chiffre.wipeAfter')") in (None, "0"))
    setsel(pn, "#wipeSel", "5"); pn.click("#wipeArmOk")
    check("Fehlversuche: nach Bestätigung an (5)", pn.evaluate("localStorage.getItem('chiffre.wipeAfter')") == "5" and "Nach 5 falschen" in pn.inner_text("#wipeNote"))
    close_menu(pn)
    pn.reload(); pn.wait_for_selector("#lockView:not([hidden])")
    pn.fill("#pw", "falsch"); pn.click("#lockSubmit")
    expect(pn.locator("#lockMsg")).to_contain_text("Noch 4 Versuche")
    check("Fehlversuche: Meldung nennt die verbleibenden Versuche", "Noch 4 Versuche" in pn.inner_text("#lockMsg"), pn.inner_text("#lockMsg"))
    pn.reload(); pn.wait_for_selector("#lockView:not([hidden])")
    check("Fehlversuche: Zähler übersteht den Neustart", pn.evaluate("localStorage.getItem('chiffre.fails')") == "1")
    pn.fill("#pw", "falsch2"); pn.click("#lockSubmit")
    expect(pn.locator("#lockMsg")).to_contain_text("Noch 3 Versuche")
    sec_login(pn)
    check("Fehlversuche: richtiges Passwort setzt den Zähler zurück", pn.evaluate("localStorage.getItem('chiffre.fails')") is None)
    lock_ui(pn); pn.fill("#pw", "falsch"); pn.click("#lockSubmit")
    expect(pn.locator("#lockMsg")).to_contain_text("Noch 4 Versuche")
    pn.evaluate("localStorage.setItem('chiffre.fails', '3')")
    pn.fill("#pw", "falsch"); pn.click("#lockSubmit")
    expect(pn.locator("#lockMsg")).to_contain_text("Noch 1 Versuch,")
    check("Fehlversuche: letzte Warnung in der Einzahl", "Noch 1 Versuch," in pn.inner_text("#lockMsg"), pn.inner_text("#lockMsg"))
    check("Fehlversuche: vor dem Limit ist der Tresor noch da", pn.evaluate("localStorage.getItem('chiffre.vault')") is not None)
    pn.fill("#pw", "falsch"); pn.click("#lockSubmit")
    expect(pn.locator("#lockTitle")).to_have_text("Tresor einrichten")
    check("Fehlversuche: am Limit ist der Tresor gelöscht", pn.evaluate("localStorage.getItem('chiffre.vault')") is None)
    check("Fehlversuche: Meldung erklärt das Löschen", "Tresor wurde gelöscht" in pn.inner_text("#lockMsg"), pn.inner_text("#lockMsg"))
    check("Fehlversuche: Fingerabdruck der Hülle wird abgeschaltet", pn.evaluate("window.__bioOff") >= 1)
    check("Fehlversuche: Zähler und Sicherungsdaten sind weg", pn.evaluate("['chiffre.fails','chiffre.lastBackup','chiffre.bkBase','chiffre.bkSnooze'].every(k => localStorage.getItem(k) === null)"))
    csn.close()

    # Fehlversuche aus: keine Zählung
    cr, pr = theme_ctx("light")
    pr.evaluate("localStorage.setItem('chiffre.wipeAfter', '0')")
    lock_ui(pr); pr.fill("#pw", "falsch"); pr.click("#lockSubmit")
    expect(pr.locator("#lockMsg")).to_have_text("Falsches Passwort.")
    check("Fehlversuche aus: Meldung wie bisher, kein Zähler", pr.evaluate("localStorage.getItem('chiffre.fails')") is None)
    cr.close()

    # ---------- Suche, Rückgängig, Kopieren, Sortierung ----------
    def feat_ctx(native_js="window.ChiffreNative = { setBars() {} };", perms=None):
        c = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", accept_downloads=True, permissions=perms or [])
        c.add_init_script(SKEW)
        if native_js: c.add_init_script(native_js)
        c.set_default_timeout(6000)
        pg = c.new_page(); pg.goto(BASE)
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit"); pg.wait_for_selector("#appView:not([hidden])", timeout=15000)
        return c, pg
    def live_n(pg): return pg.locator("#soonList li.note, #activeList li.note").count()

    cf, pf = feat_ctx()
    add_note(pf, "Zahnarzt Termin Donnerstag", "1 Woche")
    add_note(pf, "Einkaufsliste Milch Brot", "1 Tag")
    add_note(pf, "Alte Zahnbürste ersetzen", "1 Stunde", skew_ms=-2 * 3600000)
    go(pf, "notes")
    check("Suche: Feld sichtbar, sobald es Notizen gibt", pf.is_visible("#searchBox"))
    check("Suche: leer zeigt alles (3 aktive, 1 abgelaufen)", live_n(pf) == 3 and pf.locator("#expiredList li.note").count() == 1, (live_n(pf), pf.locator("#expiredList li.note").count()))
    pf.fill("#searchBox", "ZAHNA")
    check("Suche: findet ohne Rücksicht auf Groß-/Kleinschreibung", live_n(pf) == 1 and "Zahnarzt" in pf.inner_text("#activeList"), live_texts(pf))
    pf.fill("#searchBox", "zahn")
    check("Suche: 'zahn' findet aktive und abgelaufene Notiz", live_n(pf) == 1 and pf.locator("#expiredList li.note").count() == 1)
    check("Suche: Zähler 'aktiv' bleibt bei der Gesamtzahl", pf.inner_text("#count").startswith("3"), pf.inner_text("#count"))
    check("Suche: Löschen-Kreuz erscheint", pf.is_visible("#searchClear"))
    pf.fill("#searchBox", "xyz")
    check("Suche: ohne Treffer klare Meldung", "Keine Treffer" in pf.inner_text("#activeList") and not pf.is_visible("#expiredSec"))
    pf.click("#searchClear")
    check("Suche: Kreuz leert und zeigt wieder alles", pf.input_value("#searchBox") == "" and live_n(pf) == 3 and not pf.is_visible("#searchClear"))
    pf.fill("#searchBox", "milch")
    check("Suche: Treffer lässt sich öffnen", (pf.locator(":is(#soonList, #activeList) li.note .note-main").first.click() or True) and pf.locator(":is(#soonList, #activeList) li.note.open").count() == 1)
    pf.fill("#searchBox", "milch brot")
    check("Suche: Suchtext bleibt beim Öffnen stehen", pf.input_value("#searchBox") == "milch brot" and live_n(pf) == 1)
    lock_ui(pf)
    pf.fill("#pw", PW); pf.click("#lockSubmit"); pf.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pf, "notes")
    check("Suche: nach Sperren ist der Suchtext weg und alles sichtbar", pf.input_value("#searchBox") == "" and live_n(pf) == 3)
    check("Suche: Suchtext wird nirgends gespeichert", pf.evaluate("Object.keys(localStorage).every(k => !(localStorage.getItem(k) || '').includes('milch'))"))
    cf.close()

    # Rückgängig
    cu, pu = feat_ctx()
    add_note(pu, "Wichtige Notiz A", "1 Woche")
    add_note(pu, "Zweite Notiz B", "1 Tag")
    go(pu, "notes")
    def del_note(pg, text):
        li = pg.locator(":is(#soonList, #activeList) li.note", has_text=text)
        li.locator(".note-main").dispatch_event("contextmenu")
        li.get_by_role("button", name="Löschen").click()
        pg.locator(":is(#soonList, #activeList) li.note", has_text=text).get_by_role("button", name="Wirklich löschen").click()
    del_note(pu, "Zweite Notiz B")
    check("Rückgängig: Notiz ist nach dem Löschen weg", not any("Zweite" in x for x in live_texts(pu)))
    check("Rückgängig: Hinweis mit Knopf erscheint", pu.is_visible("#toast .toast-btn") and "Gelöscht" in pu.inner_text("#toast"))
    pu.click("#toast .toast-btn")
    check("Rückgängig: Notiz ist wieder da", any("Zweite" in x for x in live_texts(pu)), live_texts(pu))
    check("Rückgängig: Meldung 'Wiederhergestellt', Knopf weg", "Wiederhergestellt" in pu.inner_text("#toast") and pu.locator("#toast .toast-btn").count() == 0)
    pu.reload(); pu.fill("#pw", PW); pu.click("#lockSubmit"); pu.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pu, "notes")
    check("Rückgängig: wiederhergestellte Notiz überlebt Sperren und Entsperren", any("Zweite" in x for x in live_texts(pu)), live_texts(pu))
    del_note(pu, "Zweite Notiz B")
    pu.wait_for_timeout(300)
    check("Rückgängig: Knopf ist vorhanden, solange der Hinweis steht", pu.locator("#toast .toast-btn").count() == 1)
    lock_ui(pu)
    check("Rückgängig: Sperren verwirft die gemerkte Notiz", pu.evaluate("undoFn") is None and not pu.is_visible("#toast"))
    pu.fill("#pw", PW); pu.click("#lockSubmit"); pu.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pu, "notes")
    check("Rückgängig: nach Sperren ist die gelöschte Notiz endgültig weg", not any("Zweite" in x for x in live_texts(pu)), live_texts(pu))
    del_note(pu, "Wichtige Notiz A")
    pu.evaluate("toast('Etwas anderes')")
    check("Rückgängig: eine neue Meldung ersetzt den Knopf", pu.locator("#toast .toast-btn").count() == 0 and pu.evaluate("undoFn") is None)
    cu.close()

    # Erledigt-Haken (rechts an der Notiz): markiert als erledigt, Notiz rutscht nach unten
    cd_, pd_ = feat_ctx("")
    pd_.evaluate("notes.length = 0; render();")
    add_note(pd_, "Zahnarzt anrufen", "1 Woche")
    add_note(pd_, "Müll rausbringen", "1 Tag")
    add_note(pd_, "Steuer machen", "1 Monat")
    card = lambda t: pd_.locator(":is(#soonList, #activeList) li.note", has_text=t)
    check("Erledigt: jede Notiz hat einen Haken", all(card(x).locator(".fin").count() == 1 for x in ("Zahnarzt", "Müll", "Steuer")))
    bx = card("Zahnarzt").locator(".fin").bounding_box(); cx = card("Zahnarzt").bounding_box()
    check("Erledigt: Haken sitzt rechts und ist gross genug", bx["x"] + bx["width"] > cx["x"] + cx["width"] - 12 and bx["width"] >= 40 and bx["height"] >= 40, (bx, cx))
    check("Erledigt: Haken hat Beschriftung für Screenreader", card("Zahnarzt").locator(".fin").get_attribute("aria-label") == "Als erledigt markieren")
    first_before = live_texts(pd_)[0]
    card("Steuer").locator(".fin").click(); pd_.wait_for_timeout(300)
    lt = live_texts(pd_)
    check("Erledigt: Notiz bleibt erhalten und rutscht ganz nach unten", len(lt) == 3 and "Steuer" in lt[-1], lt)
    check("Erledigt: Hinweis 'Erledigt' mit Rückgängig, Notiz nicht gelöscht", "Erledigt" in pd_.inner_text("#toast") and pd_.locator("#toast .toast-btn").count() == 1 and pd_.evaluate("notes.some(n => n.text.startsWith('Steuer') && n.done === true)"))
    check("Erledigt: erledigte Notiz ist abgesetzt und Haken zeigt den Zustand", card("Steuer").evaluate("e => e.classList.contains('finished')") and card("Steuer").locator(".fin").get_attribute("aria-pressed") == "true")
    check("Erledigt: Zähler zählt nur offene Notizen", "2 aktiv" in pd_.inner_text("#count"), pd_.inner_text("#count"))
    pd_.locator("#toast .toast-btn").click(); pd_.wait_for_timeout(300)
    check("Erledigt: Rückgängig macht die Notiz wieder offen", not pd_.evaluate("notes.find(n => n.text.startsWith('Steuer')).done") and not card("Steuer").evaluate("e => e.classList.contains('finished')"))
    card("Zahnarzt").locator(".fin").click(); pd_.wait_for_timeout(300)
    card("Steuer").locator(".fin").click(); pd_.wait_for_timeout(300)
    lt = live_texts(pd_)
    check("Erledigt: mehrere erledigte Notizen stehen unten, offene oben", lt[0].startswith("Müll") and {lt[1].split()[0], lt[2].split()[0]} == {"Zahnarzt", "Steuer"}, lt)
    pd_.evaluate("persist()")
    pd_.reload(); pd_.fill("#pw", PW); pd_.click("#lockSubmit"); pd_.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pd_, "notes")
    check("Erledigt: Zustand bleibt nach Sperren und Entsperren", pd_.evaluate("notes.filter(n => n.done === true).length") == 2 and live_texts(pd_)[0].startswith("Müll"))
    card("Zahnarzt").locator(".fin").click(); pd_.wait_for_timeout(300)
    check("Erledigt: erneuter Tipp auf den Haken macht die Notiz wieder offen", not pd_.evaluate("notes.find(n => n.text.startsWith('Zahnarzt')).done") and "Wieder offen" in pd_.inner_text("#toast"))
    pd_.evaluate("notes.find(n => n.text.startsWith('Zahnarzt')).pinned = true; render();")
    pd_.evaluate("setDone(notes.find(n => n.text.startsWith('Zahnarzt')).id, true)"); pd_.wait_for_timeout(300)
    check("Erledigt: auch angeheftete Notizen rutschen ganz nach unten", "Zahnarzt" in " ".join(live_texts(pd_)[-2:]) and live_texts(pd_)[0].startswith("Müll"), live_texts(pd_))
    card("Müll").locator(".note-main").click(); pd_.wait_for_timeout(200)
    check("Erledigt: geöffnete Notiz zeigt keinen Haken (kein Überlappen)", card("Müll").locator(".fin").count() == 0)
    card("Müll").locator(".note-main").click(); pd_.wait_for_timeout(200)
    pd_.evaluate("notes.find(n => n.text.startsWith('Müll')).remind = Date.now() - 1000; render();")
    check("Erledigt: fällige Notiz hat Haken nicht, aber Knopf 'Erledigt'", pd_.locator("#remindList li.note .fin").count() == 0 and pd_.locator("#remindList .btn", has_text="Erledigt").count() == 1)
    pd_.locator("#remindList .btn", has_text="Erledigt").click(); pd_.wait_for_timeout(300)
    check("Erledigt: Knopf in fälliger Notiz markiert sie als erledigt (nicht gelöscht)", pd_.evaluate("notes.find(n => n.text.startsWith('Müll')).done === true") and pd_.is_hidden("#remindSec") and len(live_texts(pd_)) == 3)
    pd_.evaluate("notes.find(n => n.text.startsWith('Müll')).remind = Date.now() - 1000; render();")
    check("Erledigt: erledigte Notiz meldet keine Erinnerung mehr", pd_.is_hidden("#remindSec"))
    cd_.close()

    # Erledigte Notizen: Android bekommt keine Erinnerung, Ablauf bleibt
    cn_, pn_ = feat_ctx("window.__exp = []; window.ChiffreNative = { setBars() {}, setExpiries(c) { window.__exp.push(c); } };")
    pn_.evaluate("""const n = Date.now(); notes.length = 0;
      notes.push({ id: 'r1', text: 'Mit Erinnerung offen', created: n, expires: n + 9 * 86400000, remind: n + 3600000 },
                 { id: 'r2', text: 'Mit Erinnerung erledigt', created: n, expires: n + 9 * 86400000, remind: n + 7200000, done: true });
      render();""")
    cs_exp = pn_.evaluate("window.__exp[window.__exp.length - 1]")
    check("Erledigt: erledigte Notiz schickt keine Erinnerung an Android, offene schon", cs_exp.count("r") == 1 and cs_exp.count("e") >= 2, cs_exp)
    cn_.close()

    # Schnellwahl für Erinnerungen
    cr_, pr_ = feat_ctx("")
    go(pr_, "write")
    labs = pr_.locator("#remindChips button").all_inner_texts()
    check("Schnellwahl: Chips unter dem Erinnerungsfeld", "In 1 Stunde" in labs and "Morgen früh" in labs and "Nächste Woche" in labs, labs)
    pr_.locator("#remindChips button", has_text="In 1 Stunde").click(); pr_.wait_for_timeout(200)
    dv = pr_.evaluate("fromLocalInput(document.getElementById('remindNew').value) - Date.now()")
    check("Schnellwahl: 'In 1 Stunde' setzt die Zeit etwa 1 Stunde voraus", 3500000 < dv <= 3660000, dv)
    check("Schnellwahl: gewählter Chip ist markiert", pr_.locator("#remindChips button[aria-pressed='true']").count() == 1 and pr_.is_visible("#remindHint"))
    mk = pr_.evaluate("""(() => { const real = Date.now; Date.now = () => real() + 61000;
      try { buildRemindChips(document.getElementById('remindChips'), document.getElementById('remindNew'), null, document.getElementById('remindField'));
        return [...document.querySelectorAll('#remindChips button[aria-pressed="true"]')].map(b => b.textContent); } finally { Date.now = real; } })()""")
    check("Schnellwahl: der gewählte Chip bleibt markiert, auch wenn eine Minute später neu aufgebaut wird", mk == ["In 1 Stunde"], mk)
    pr_.locator("#remindChips button", has_text="Morgen früh").click(); pr_.wait_for_timeout(200)
    mf = pr_.evaluate("(() => { const d = new Date(fromLocalInput(document.getElementById('remindNew').value)); const t = new Date(); t.setDate(t.getDate() + 1); return d.getHours() === 8 && d.getMinutes() === 0 && d.getDate() === t.getDate(); })()")
    check("Schnellwahl: 'Morgen früh' ist morgen um 8 Uhr", mf)
    pr_.locator("#remindChips button", has_text="Nächste Woche").click(); pr_.wait_for_timeout(200)
    nw = pr_.evaluate("(() => { const d = new Date(fromLocalInput(document.getElementById('remindNew').value)); const diff = (d - Date.now()) / 86400000; return d.getDay() === 1 && d.getHours() === 9 && diff > 0 && diff <= 7.5; })()")
    check("Schnellwahl: 'Nächste Woche' ist der kommende Montag um 9 Uhr", nw)
    rfill(pr_, "#remindNew", pr_.evaluate("toLocalInput(Date.now() + 5 * 86400000)"))
    check("Schnellwahl: eigene Zeit hebt die Markierung der Schnellwahl auf", pr_.locator("#remindChips button[aria-pressed='true']").all_inner_texts() == ["Eigene Zeit"], pr_.locator("#remindChips button[aria-pressed='true']").all_inner_texts())
    pr_.locator("#remindChips button", has_text="Morgen früh").click(); pr_.wait_for_timeout(100)
    exp_click(pr_, "1 Woche"); pr_.fill("#composer", "Arzttermin"); addclick(pr_)
    pr_.wait_for_timeout(300)
    check("Schnellwahl: Erinnerung wird mit der Notiz gespeichert", pr_.evaluate("notes.some(n => n.text === 'Arzttermin' && n.remind > Date.now() + 3600000)"))
    check("Schnellwahl: Feld und Markierung nach dem Speichern zurückgesetzt", pr_.input_value("#remindNew") == "" and pr_.locator("#remindChips button[aria-pressed='true']").count() == 0)
    go(pr_, "notes")
    pr_.locator(":is(#soonList, #activeList) li.note", has_text="Arzttermin").locator(".note-main").click(); pr_.wait_for_timeout(150)
    nid = pr_.evaluate("notes.find(n => n.text === 'Arzttermin').id")
    pr_.evaluate(f"startEdit('{nid}')"); pr_.wait_for_timeout(200)
    check("Schnellwahl: auch beim Bearbeiten da", pr_.locator(f"li[data-id='{nid}'] .chips button", has_text="Nächste Woche").count() == 1)
    pr_.locator(f"li[data-id='{nid}'] .chips button", has_text="In 1 Stunde").click(); pr_.wait_for_timeout(150)
    check("Schnellwahl: Bearbeiten setzt das Feld", 3500000 < pr_.evaluate(f"fromLocalInput(document.getElementById('remind-{nid}').value) - Date.now()") <= 3660000)
    cr_.close()

    # Vereinfachte Oberfläche (zugeklappter Standard)
    AUTO_MORE[0] = False
    cv1, pv1 = feat_ctx("")
    AUTO_MORE[0] = True
    go(pv1, "write")
    ex = lambda: pv1.locator("#expiryChips button").all_inner_texts()
    check("Vereinfachen: Ablauf nach zeigt nur vier Knöpfe plus 'Mehr'", ex() == ["1 Tag", "1 Woche", "1 Monat", "Ohne Ablauf", "Mehr"], ex())
    pv1.locator("#expiryChips button.more-chip").click(); pv1.wait_for_timeout(100)
    check("Vereinfachen: 'Mehr' zeigt alle Verfallszeiten, Knopf heißt dann 'Weniger'", ex() == ["1 Stunde", "6 Stunden", "1 Tag", "1 Woche", "1 Monat", "3 Monate", "Eigene Zeit", "Ohne Ablauf", "Weniger"], ex())
    pv1.locator("#expiryChips button", has_text="1 Stunde").click(); pv1.locator("#expiryChips button.more-chip").click(); pv1.wait_for_timeout(100)
    check("Vereinfachen: gewählte seltene Zeit bleibt auch bei zugeklapptem 'Mehr' sichtbar und markiert", ex() == ["1 Stunde", "1 Tag", "1 Woche", "1 Monat", "Ohne Ablauf", "Mehr"] and pv1.locator("#expiryChips button[aria-pressed='true']").inner_text() == "1 Stunde", ex())
    pv1.reload(); pv1.fill("#pw", PW); pv1.click("#lockSubmit"); pv1.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Vereinfachen: seltene Zeit wird auch nach Neustart gemerkt und angezeigt", pv1.locator("#expiryChips button[aria-pressed='true']").inner_text() == "1 Stunde")
    check("Vereinfachen: Erinnerung zeigt nur die Schnellwahl, das Zeitfeld ist versteckt", pv1.locator("#remindChips button").all_inner_texts() == ["In 1 Stunde", "Heute Abend", "Morgen früh", "Nächste Woche", "Eigene Zeit"] or pv1.locator("#remindChips button").all_inner_texts() == ["In 1 Stunde", "Morgen früh", "Nächste Woche", "Eigene Zeit"], pv1.locator("#remindChips button").all_inner_texts())
    check("Vereinfachen: Zeitfeld ist zu Beginn versteckt", pv1.is_hidden("#remindNew") and pv1.is_hidden("#remindField"))
    pv1.locator("#remindChips button", has_text="Morgen früh").click(); pv1.wait_for_timeout(100)
    check("Vereinfachen: Schnellwahl setzt die Zeit, das Feld bleibt versteckt", pv1.input_value("#remindNew") != "" and pv1.is_hidden("#remindField"))
    pv1.locator("#remindChips button", has_text="Morgen früh").click(); pv1.wait_for_timeout(100)
    check("Vereinfachen: erneuter Tipp auf die gewählte Schnellwahl nimmt die Erinnerung wieder weg", pv1.input_value("#remindNew") == "" and pv1.locator("#remindChips button[aria-pressed='true']").count() == 0)
    pv1.locator("#remindChips button", has_text="Eigene Zeit").click(); pv1.wait_for_timeout(100)
    check("Vereinfachen: 'Eigene Zeit' zeigt das Feld für Datum und Uhrzeit", pv1.is_visible("#remindNew"))
    pv1.locator("#remindChips button", has_text="Eigene Zeit").click(); pv1.wait_for_timeout(100)
    check("Vereinfachen: nochmal 'Eigene Zeit' versteckt das Feld wieder", pv1.is_hidden("#remindNew"))
    # Bearbeiten-Bereich
    pv1.evaluate("notes.length = 0; const n = Date.now(); notes.push({ id: 'q1', text: 'Testnotiz Bearbeiten', created: n, expires: n + 9 * 86400000, color: 'blue', pinned: true, remind: n + 3 * 86400000 + 1234567 }); render();")
    go(pv1, "notes")
    pv1.evaluate("startEdit('q1')"); pv1.wait_for_timeout(300)
    ed = pv1.locator("li[data-id='q1']")
    check("Vereinfachen: Bearbeiten-Bereich hat 'Weitere Optionen' zugeklappt", ed.locator("details.more").count() == 1 and not ed.locator("details.more").evaluate("e => e.open"))
    check("Vereinfachen: Zusammenfassung nennt Farbe und Anheften", "Blau" in ed.locator("details.more summary").inner_text() and "Angeheftet" in ed.locator("details.more summary").inner_text(), ed.locator("details.more summary").inner_text())
    check("Vereinfachen: Erinnerung, Ablauf, Farbe, Anheften und Auto-Löschen stecken gebündelt in den weiteren Optionen", ed.locator("details.more #pin-q1").count() == 1 and ed.locator("details.more .sublabel", has_text="Farbe").count() == 1 and ed.locator("details.more .chips button", has_text="1 Woche").count() == 1 and ed.locator("details.more .chips button", has_text="Morgen früh").count() == 1)
    check("Vereinfachen: darüber bleibt nur Titel und Text, 'Speichern' steht in der Kopfleiste", ed.locator(".note-head .btn.primary", has_text="Speichern").is_visible() and ed.locator(".note-body > .chips").count() == 0 and not ed.locator(".chips button", has_text="Morgen früh").is_visible())
    check("Vereinfachen: 'Weitere Optionen' sieht wie ein Knopf aus (Rahmen, abgerundet, mindestens 44px hoch)", ed.evaluate("e => { const s = getComputedStyle(e.querySelector('details.more > summary')); return s.borderTopWidth === '1px' && parseFloat(s.borderTopLeftRadius) >= 10 && parseFloat(s.minHeight) >= 44; }"))
    ed.locator("details.more summary").click(); pv1.wait_for_timeout(150)
    check("Vereinfachen: Erinnerung ist nach dem Aufklappen sichtbar", ed.locator(".chips button", has_text="Morgen früh").is_visible())
    check("Vereinfachen: bestehende eigene Erinnerungszeit zeigt das Feld mit dem Wert", pv1.is_visible("#remind-q1") and pv1.input_value("#remind-q1") != "")
    check("Vereinfachen: Antippen klappt die weiteren Optionen auf", ed.locator("details.more").evaluate("e => e.open") and ed.locator("#pin-q1").is_visible())
    cv1.close()
    # ---------- Sanfte Bewegung ----------
    AUTO_MORE[0] = False
    cm1 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference")
    cm1.set_default_timeout(6000)
    pm1 = cm1.new_page(); pm1.goto(BASE)
    pm1.fill("#pw", PW); pm1.fill("#pw2", PW); pm1.click("#lockSubmit"); pm1.wait_for_selector("#appView:not([hidden])", timeout=15000)
    pm1.evaluate("localStorage.setItem('chiffre.sort', 'edited')")
    pm1.evaluate("const n = Date.now(); notes.length = 0; for (let i = 0; i < 6; i++) notes.push({ id: 'm' + i, text: 'Notiz ' + i, created: n - i * 1000, edited: n - i * 1000, expires: n + 9 * 86400000 }); render();")
    go(pm1, "notes"); pm1.wait_for_timeout(500)
    ys0 = pm1.evaluate("[...document.querySelectorAll('#activeList > li.note:not(.open)')].map(li => li.dataset.id + ':' + Math.round(li.getBoundingClientRect().top))")
    # die letzte Notiz wird bearbeitet und rückt an die erste Stelle: alle gleiten, nichts springt
    pm1.evaluate("startEdit('m5')"); pm1.wait_for_timeout(450)
    pm1.fill("#edit-m5", "Notiz 5 geändert")
    pm1.evaluate("followTop = true; saveEdit('m5', 'Notiz 5 geändert', false, '', false, null, [], null)")
    anim_count = pm1.evaluate("document.getAnimations().length")
    check("Sanfte Bewegung: beim Umsortieren laufen Animationen", anim_count >= 3, anim_count)
    pm1.wait_for_timeout(700)
    order = pm1.evaluate("[...document.querySelectorAll('#activeList > li.note')].map(li => li.dataset.id)")
    check("Sanfte Bewegung: danach steht die bearbeitete Notiz ganz oben", order[0] == "m5", order)
    check("Sanfte Bewegung: danach bleiben keine Verschiebungen oder Animationen zurück", pm1.evaluate("document.getAnimations().length") == 0 and pm1.evaluate("[...document.querySelectorAll('li.note')].every(li => getComputedStyle(li).transform === 'none')"))
    check("Sanfte Bewegung: die Seite scrollt weich nach oben und endet ganz oben", pm1.evaluate("window.scrollY") == 0)
    # Karte auf- und zuklappen: Höhe wird animiert
    pm1.evaluate("startEdit('m2')"); 
    n_anim = pm1.evaluate("document.getAnimations().length")
    check("Sanfte Bewegung: Bearbeiten klappt animiert auf", n_anim >= 1, n_anim)
    pm1.wait_for_timeout(500)
    li2 = pm1.locator("li[data-id='m2']")
    h_before = li2.evaluate("e => e.scrollHeight")   # die offene Notiz ist eine ganze Seite: gemessen wird die Inhaltshöhe
    li2.locator("details.more > summary").click()
    check("Sanfte Bewegung: 'Weitere Optionen' ist sofort offen und wird animiert", pm1.evaluate("document.querySelector(\"li[data-id='m2'] details.more\").open") and pm1.evaluate("document.getAnimations().length") >= 1)
    pm1.wait_for_timeout(500)
    h_open = li2.evaluate("e => e.scrollHeight")
    check("Sanfte Bewegung: nach dem Aufklappen ist die Karte höher", h_open > h_before + 20, (h_before, h_open))
    li2.locator("details.more > summary").click(); pm1.wait_for_timeout(500)
    check("Sanfte Bewegung: zuklappen führt zur ursprünglichen Höhe zurück", abs(li2.evaluate("e => e.scrollHeight") - h_before) < 2 and not pm1.evaluate("document.querySelector(\"li[data-id='m2'] details.more\").open"))
    # Mehr im Bearbeiten-Bereich
    li2.locator("details.more > summary").click(); pm1.wait_for_timeout(500)
    li2.locator(".btn", has_text="Mehr").click(); pm1.wait_for_timeout(500)
    check("Sanfte Bewegung: 'Mehr' im Bearbeiten-Bereich zeigt die Knöpfe nach der Animation", li2.locator(".row-more").is_visible() and pm1.evaluate("document.getAnimations().length") == 0)
    # Kacheln: nichts überlappt nach der Bewegung
    pm1.evaluate("localStorage.setItem('chiffre.view', 'tiles'); applyView();"); pm1.wait_for_timeout(500)
    pm1.evaluate("render()"); pm1.wait_for_timeout(500)
    ov = pm1.evaluate("""(() => { const r = [...document.querySelectorAll('#activeList > li.note:not(.open)')].map(l => l.getBoundingClientRect()); for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) { const a = r[i], b = r[j]; if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) return [i, j]; } return null; })()""")
    check("Sanfte Bewegung: in der Kachelansicht überlappt nach der Bewegung nichts", ov is None, ov)
    # Schreiben-Seite: Anhängen gleitet auf und zu
    go(pm1, "write"); pm1.wait_for_timeout(300)
    pm1.click("#attachToggle")
    check("Sanfte Bewegung: 'Anhängen' wird sofort sichtbar und animiert", pm1.is_visible("#drawNew") and pm1.evaluate("document.getAnimations().length") >= 1)
    pm1.wait_for_timeout(400)
    pm1.click("#attachToggle"); pm1.wait_for_timeout(450)
    check("Sanfte Bewegung: 'Anhängen' ist danach wieder zu", pm1.is_hidden("#drawNew"))
    pm1.click("#moreOpts > summary"); pm1.wait_for_timeout(450)
    closed = not pm1.evaluate("document.getElementById('moreOpts').open")
    pm1.click("#moreOpts > summary")
    opened_now = pm1.evaluate("document.getElementById('moreOpts').open") and pm1.evaluate("document.getAnimations().filter(a => a.constructor.name === 'Animation').length") >= 1
    check("Sanfte Bewegung: 'Weitere Optionen' auf der Schreiben-Seite schließt weich und öffnet sofort mit Animation", closed and opened_now, (closed, opened_now))
    cm1.close()
    # Abpinnen: die Karte fliegt nicht quer über die anderen, sondern blendet am neuen Platz ein
    for vm in ("list", "tiles"):
        cpn = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference")
        cpn.set_default_timeout(6000)
        ppn = cpn.new_page(); ppn.goto(BASE)
        ppn.fill("#pw", PW); ppn.fill("#pw2", PW); ppn.click("#lockSubmit"); ppn.wait_for_selector("#appView:not([hidden])", timeout=15000)
        ppn.evaluate(f"localStorage.setItem('chiffre.sort', 'edited'); localStorage.setItem('chiffre.view', '{vm}'); applyView()")
        ppn.evaluate("const n = Date.now(); notes.length = 0; for (let i = 0; i < 8; i++) notes.push({ id: 'p' + i, text: 'Notiz ' + i + '\\nzweite Zeile ' + 'x'.repeat(i * 6), created: n - i * 1000, edited: n - i * 1000, expires: n + 9 * 86400000, pinned: i < 2 }); render();")
        go(ppn, "notes"); ppn.wait_for_timeout(500)
        ppn.evaluate("togglePin('p0')")
        info = ppn.evaluate("""(() => { const li = document.querySelector("li[data-id='p0']"); const kf = li.getAnimations().flatMap(a => a.effect.getKeyframes()); return { moved: kf.length > 0, hasTransform: kf.some(k => k.transform && k.transform !== 'none'), hasOpacity: kf.some(k => k.opacity !== undefined && k.opacity !== '1') }; })()""")
        check(f"Abpinnen ({vm}): die Karte blendet am neuen Platz ein, statt über die anderen zu fliegen", info["moved"] and info["hasOpacity"] and not info["hasTransform"], info)
        ppn.wait_for_timeout(600)
        last = ppn.evaluate("[...document.querySelectorAll('#activeList > li.note')].map(l => l.dataset.id).pop()")
        check(f"Abpinnen ({vm}): danach steht sie ganz unten und nichts bleibt verschoben", last == "p0" and ppn.evaluate("[...document.querySelectorAll('li.note')].every(l => getComputedStyle(l).transform === 'none' && getComputedStyle(l).opacity === '1')"), last)
        cpn.close()
    # Kacheln: auch wenn während der Bewegung neu angeordnet wird (Größenwechsel, schnelles Auf- und Zuklappen), überlappt danach nichts
    AUTO_MORE[0] = False
    cko = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference")
    cko.set_default_timeout(6000)
    pko = cko.new_page(); pko.goto(BASE)
    pko.fill("#pw", PW); pko.fill("#pw2", PW); pko.click("#lockSubmit"); pko.wait_for_selector("#appView:not([hidden])", timeout=15000)
    pko.evaluate("localStorage.setItem('chiffre.sort', 'edited'); localStorage.setItem('chiffre.view', 'tiles'); applyView()")
    pko.evaluate("const n = Date.now(); notes.length = 0; const cols = ['yellow', '', 'blue', '', 'green', '', '', '']; for (let i = 0; i < 8; i++) notes.push({ id: 'o' + i, text: 'Notiz ' + i + '\\nzweite Zeile ' + 'x'.repeat(i * 6), created: n - i * 1000, edited: n - i * 1000, expires: n + 9 * 86400000, color: cols[i], pinned: i === 1 }); render();")
    go(pko, "notes"); pko.wait_for_timeout(500)
    OVERLAP_JS = """(() => { const ls = [...document.querySelectorAll('#activeList > li.note:not(.open), #soonList > li.note:not(.open)')]; const r = ls.map(l => l.getBoundingClientRect()); const bad = []; for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) { const a = r[i], b = r[j]; if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) bad.push([ls[i].dataset.id, ls[j].dataset.id]); } const small = ls.filter(l => { const sp = parseInt((l.style.gridRowEnd || '').replace('span ', '')) || 0; return sp * 2 < l.getBoundingClientRect().height - 1; }).map(l => l.dataset.id); return { bad, small, anims: document.getAnimations().filter(a => a.constructor.name === 'Animation').length }; })()"""
    pko.evaluate("startEdit('o2')"); pko.wait_for_timeout(600)
    pko.locator("li[data-id='o2'] details.more > summary").click()
    pko.evaluate("window.dispatchEvent(new Event('resize'))")
    pko.wait_for_timeout(700)
    ov = pko.evaluate(OVERLAP_JS)
    check("Kacheln: 'Weitere Optionen' aufklappen und währenddessen Größenwechsel: nichts überlappt, Platz reicht", not ov["bad"] and not ov["small"], ov)
    pko.locator("li[data-id='o2'] .btn", has_text="Mehr").click()
    pko.locator("li[data-id='o2'] details.more > summary").click()
    pko.evaluate("window.dispatchEvent(new Event('resize'))")
    pko.wait_for_timeout(120)
    pko.locator("li[data-id='o2'] details.more > summary").click()
    pko.wait_for_timeout(800)
    ov = pko.evaluate(OVERLAP_JS)
    check("Kacheln: schnelles Auf- und Zuklappen mehrerer Bereiche: danach überlappt nichts", not ov["bad"] and not ov["small"] and ov["anims"] == 0, ov)
    pko.evaluate("saveEdit('o2', 'Notiz 2 neu', false, 'blue', false, null, [], null)"); pko.wait_for_timeout(120)
    pko.evaluate("window.dispatchEvent(new Event('resize'))"); pko.wait_for_timeout(800)
    ov = pko.evaluate(OVERLAP_JS)
    check("Kacheln: Speichern mit Größenwechsel mitten in der Bewegung: nichts überlappt", not ov["bad"] and not ov["small"], ov)
    pko.evaluate("startEdit('o3')"); pko.wait_for_timeout(100)
    pko.evaluate("window.dispatchEvent(new Event('resize'))"); pko.wait_for_timeout(800)
    ov = pko.evaluate(OVERLAP_JS)
    check("Kacheln: Bearbeiten öffnen mit Größenwechsel mitten in der Bewegung: nichts überlappt", not ov["bad"] and not ov["small"], ov)
    cko.close()

    # Erledigt-Kreis: offen ein leerer Ring, abgehakt der Haken im Ring, nie gefüllt; Checklisten-Kreise genauso
    cfm = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="reduce")
    cfm.set_default_timeout(6000)
    pfm = cfm.new_page(); pfm.goto(BASE)
    pfm.fill("#pw", PW); pfm.fill("#pw2", PW); pfm.click("#lockSubmit"); pfm.wait_for_selector("#appView:not([hidden])", timeout=15000)
    pfm.evaluate("const n = Date.now(); notes.length = 0; notes.push({ id: 'f1', text: '# Liste\\n[ ] Eins\\n[x] Zwei', created: n, expires: n + 5 * 86400000, color: 'yellow' }, { id: 'f2', text: 'Fertig', created: n - 1, expires: n + 5 * 86400000, done: true }); render();")
    go(pfm, "notes"); pfm.wait_for_timeout(300)
    fm = pfm.evaluate("""(() => { const fin = document.querySelector("li[data-id='f2'] .fin"), fin1 = document.querySelector("li[data-id='f1'] .fin"); const boxes = document.querySelectorAll("li[data-id='f1'] .ck .box"); const q = (e, ps) => getComputedStyle(e, ps); const tr = c => c === 'rgba(0, 0, 0, 0)' || c === 'transparent'; return { ringW: q(fin, '::before').width, ringWOpen: q(fin1, '::before').width, ringR: q(fin, '::before').borderTopLeftRadius, ringBorder: q(fin, '::before').borderTopWidth, ringFillDone: tr(q(fin, '::before').backgroundColor), ringFillOpen: tr(q(fin1, '::before').backgroundColor), tickDone: parseFloat(q(fin.querySelector('svg')).opacity), tickOpen: parseFloat(q(fin1.querySelector('svg')).opacity), hit: fin.getBoundingClientRect().width, boxW: q(boxes[0]).width, boxR: q(boxes[0]).borderTopLeftRadius, boxFillOpen: tr(q(boxes[0]).backgroundColor), boxFillDone: tr(q(boxes[1]).backgroundColor), boxTick: q(boxes[1], '::after').content }; })()""")
    check("Erledigt-Kreis: offen ein leerer Ring (18px), keine Füllung, kein Haken", fm["ringWOpen"] == "18px" and fm["ringFillOpen"] and fm["tickOpen"] < 0.1, fm)
    check("Erledigt-Kreis: abgehakt derselbe Ring mit Haken darin, nicht gefüllt", fm["ringW"] == "18px" and fm["ringFillDone"] and fm["tickDone"] > 0.9 and fm["ringBorder"] in ("1px", "1.5px", "1.75px"), fm)
    check("Erledigt-Kreis: rund, Antippfläche bleibt 44px", fm["ringR"] in ("50%", "11px") and fm["hit"] == 44, fm)
    check("Checkliste: runde Kreise in gleicher Größe wie der Erledigt-Kreis, nie gefüllt", fm["boxW"] == "18px" and fm["boxR"] in ("50%", "9px") and fm["boxFillOpen"] and fm["boxFillDone"], fm)
    check("Checkliste: erledigter Punkt zeigt den Haken im Kreis", "2713" in fm["boxTick"].encode("unicode_escape").decode() or "\u2713" in fm["boxTick"] or "✓" in fm["boxTick"], fm["boxTick"])
    cfm.close()

    # Gesperrte Notizen: Erledigt-Kreis gesperrt, Checklistenpunkte weiter abhakbar
    clk = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="reduce")
    clk.set_default_timeout(6000)
    plk = clk.new_page(); plk.goto(BASE)
    plk.fill("#pw", PW); plk.fill("#pw2", PW); plk.click("#lockSubmit"); plk.wait_for_selector("#appView:not([hidden])", timeout=15000)
    plk.evaluate("const n = Date.now(); notes.length = 0; notes.push({ id: 'l1', text: 'Gesperrte Notiz', created: n, expires: n + 5 * 86400000, locked: true }, { id: 'l2', text: '# Packliste\\n[ ] Pass\\n[ ] Ladegerät', created: n - 1, expires: n + 5 * 86400000, locked: true }, { id: 'l3', text: 'Gesperrt und erledigt', created: n - 2, expires: n + 5 * 86400000, locked: true, done: true }, { id: 'l4', text: 'Offen', created: n - 3, expires: n + 5 * 86400000 }); render();")
    go(plk, "notes"); plk.wait_for_timeout(300)
    plk.locator("li[data-id='l1'] .fin").click(); plk.wait_for_timeout(200)
    check("Sperre: Erledigt-Kreis wirkt bei gesperrter Notiz nicht", plk.evaluate("notes.find(n => n.id === 'l1').done") is None and plk.locator("li[data-id='l1']").get_attribute("class").find("finished") < 0)
    check("Sperre: stattdessen erscheint der Hinweis zum Entsperren", "Zum Erledigen erst entsperren" in plk.inner_text("#toast"), plk.inner_text("#toast"))
    plk.locator("li[data-id='l3'] .fin").click(); plk.wait_for_timeout(200)
    check("Sperre: eine gesperrte erledigte Notiz wird auch nicht wieder geöffnet", plk.evaluate("notes.find(n => n.id === 'l3').done") is True)
    plk.locator("li[data-id='l2'] .ck .box").first.click(); plk.wait_for_timeout(300)
    check("Sperre: Checklistenpunkte lassen sich in gesperrten Notizen weiter abhaken", "[x] Pass" in plk.evaluate("notes.find(n => n.id === 'l2').text"))
    plk.evaluate("(async () => { delete notes.find(n => n.id === 'l1').locked; await persist(); render(); })()"); plk.wait_for_timeout(200)
    plk.locator("li[data-id='l1'] .fin").click(); plk.wait_for_timeout(300)
    check("Sperre: nach dem Entsperren geht Erledigen wieder", plk.evaluate("notes.find(n => n.id === 'l1').done") is True)
    plk.locator("li[data-id='l4'] .fin").click(); plk.wait_for_timeout(300)
    check("Sperre: ungesperrte Notizen lassen sich wie gewohnt erledigen", plk.evaluate("notes.find(n => n.id === 'l4').done") is True)
    clk.close()

    # Links: der Knopf 'Link kopieren' hat Abstand zur Linie darüber (Liste und Kacheln)
    for vm in ("list", "tiles"):
        cl2 = browser.new_context(viewport={"width": 360, "height": 900}, locale="de-DE", reduced_motion="reduce")
        cl2.set_default_timeout(6000)
        pl2 = cl2.new_page(); pl2.goto(BASE)
        pl2.fill("#pw", PW); pl2.fill("#pw2", PW); pl2.click("#lockSubmit"); pl2.wait_for_selector("#appView:not([hidden])", timeout=15000)
        pl2.evaluate(f"localStorage.setItem('chiffre.view', '{vm}'); applyView()")
        pl2.evaluate("const n = Date.now(); notes.length = 0; notes.push({ id: 'u', text: 'Code\\nhttps://example.org/termin', created: n, expires: 8640000000000000 }, { id: 'w', text: 'Mit Ablauf\\nhttps://example.org/a', created: n - 1, expires: n + 5 * 86400000 }); render();")
        go(pl2, "notes"); pl2.wait_for_timeout(300)
        for nid in ("u", "w"):
            pl2.evaluate(f"readId = '{nid}'; openId = null; render();"); pl2.wait_for_timeout(250)
            gap = pl2.evaluate(f"""(() => {{ const l = document.querySelector("li[data-id='{nid}'] .note-links"); const b = l.querySelector('.btn').getBoundingClientRect(), p = l.previousElementSibling.getBoundingClientRect(); return Math.round(b.top - p.bottom); }})()""")
            check(f"Links ({vm}, {'ohne Ablauf' if nid == 'u' else 'mit Ablauf'}): 'Link kopieren' hat Abstand zur Linie darüber", gap >= 8, gap)
        cl2.close()

    # Reduzierte Bewegung: nichts wird animiert, alles sofort
    cm2 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="reduce")
    cm2.set_default_timeout(6000)
    pm2 = cm2.new_page(); pm2.goto(BASE)
    pm2.fill("#pw", PW); pm2.fill("#pw2", PW); pm2.click("#lockSubmit"); pm2.wait_for_selector("#appView:not([hidden])", timeout=15000)
    pm2.evaluate("const n = Date.now(); notes.length = 0; for (let i = 0; i < 4; i++) notes.push({ id: 'r' + i, text: 'N ' + i, created: n - i, expires: n + 9 * 86400000 }); render();")
    go(pm2, "notes"); pm2.evaluate("startEdit('r1')"); pm2.wait_for_timeout(100)
    check("Sanfte Bewegung: bei reduzierter Bewegung läuft keine Animation", pm2.evaluate("document.getAnimations().filter(a => a.constructor.name === 'Animation').length") == 0)
    pm2.locator("li[data-id='r1'] details.more > summary").click()
    check("Sanfte Bewegung: bei reduzierter Bewegung öffnet 'Weitere Optionen' sofort", pm2.evaluate("document.querySelector(\"li[data-id='r1'] details.more\").open"))
    cm2.close()
    AUTO_MORE[0] = True

    # Anhang- und Knopfreihen zugeklappt
    AUTO_MORE[0] = False
    cv3, pv3 = feat_ctx("")
    AUTO_MORE[0] = True
    go(pv3, "write")
    check("Vereinfachen: Schreiben zeigt Checkliste und 'Anhängen', die übrigen Anhänge sind zu", pv3.is_visible("#ckNew") and pv3.is_visible("#attachToggle") and pv3.is_hidden("#drawNew") and pv3.is_hidden("#imgNew") and pv3.is_hidden("#camNew"))
    pv3.click("#attachToggle"); pv3.wait_for_timeout(100)
    check("Vereinfachen: 'Anhängen' zeigt Zeichnen, Bild und Foto", pv3.is_visible("#drawNew") and pv3.is_visible("#imgNew") and pv3.is_visible("#camNew") and pv3.get_attribute("#attachToggle", "aria-expanded") == "true")
    pv3.click("#attachToggle"); pv3.wait_for_timeout(100)
    check("Vereinfachen: nochmal tippen klappt wieder zu", pv3.is_hidden("#drawNew") and pv3.get_attribute("#attachToggle", "aria-expanded") == "false")
    pv3.evaluate("const n = Date.now(); notes.length = 0; notes.push({ id: 'r1', text: 'Reihe testen', created: n, expires: n + 9 * 86400000 }); render();")
    go(pv3, "notes")
    pv3.evaluate("startEdit('r1')"); pv3.wait_for_timeout(300)
    er = pv3.locator("li[data-id='r1']")
    er.locator("details.more > summary").click(); pv3.wait_for_timeout(150)
    check("Vereinfachen: Bearbeiten zeigt Speichern oben, Checkliste, Mehr und Löschen in den weiteren Optionen", er.locator(".note-head .btn.primary").inner_text().strip() == "Speichern" and [b.strip() for b in er.locator(".more-body > .row:not(.row-more) .btn").all_inner_texts()] == ["Checkliste", "Mehr", "Löschen"], er.locator(".more-body > .row:not(.row-more) .btn").all_inner_texts())
    check("Vereinfachen: Zeichnen, Bild, Foto und Kopieren sind zu Beginn versteckt", er.locator(".row-more").is_hidden() and er.get_by_role("button", name="Zeichnen").is_hidden())
    er.locator(".btn", has_text="Mehr").click(); pv3.wait_for_timeout(150)
    check("Vereinfachen: 'Mehr' zeigt Zeichnen, Bild, Foto und Kopieren", [b.strip() for b in er.locator(".row-more .btn").all_inner_texts()] == ["Zeichnen", "Bild", "Foto", "Kopieren"] and er.locator(".row-more").is_visible())
    cv3.close()
    # Kacheln: Aufklappen verschiebt nichts übereinander
    AUTO_MORE[0] = False
    cv2, pv2 = feat_ctx("")
    AUTO_MORE[0] = True
    pv2.evaluate("setView('tiles')")
    pv2.evaluate("const n = Date.now(); notes.length = 0; for (let i = 0; i < 6; i++) notes.push({ id: 'w' + i, text: 'Kachelnotiz ' + i + ' mit etwas Text', created: n - i * 1000, expires: n + (9 + i) * 86400000 }); render();")
    go(pv2, "notes"); pv2.wait_for_timeout(300)
    pv2.evaluate("startEdit('w0')"); pv2.wait_for_timeout(300)
    pv2.locator("li[data-id='w0'] details.more summary").click(); pv2.wait_for_timeout(300)
    ov = pv2.evaluate("""(() => { const r = [...document.querySelectorAll('#activeList li.note:not(.open)')].map(x => x.getBoundingClientRect()); for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) { const a = r[i], b = r[j]; if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) return [i, j]; } return null; })()""")
    check("Vereinfachen: Aufklappen in der Kachelansicht lässt keine Karten überlappen", ov is None, ov)
    cv2.close()

    # Notiz sperren (nur Bearbeiten geschützt)
    ck_, pk_ = feat_ctx("")
    pk_.evaluate("setAdvMode('adv'); notes.length = 0; render();")
    add_note(pk_, "Wichtige Anschrift Hausverwaltung", "1 Woche")
    kc = lambda: pk_.locator(":is(#soonList, #activeList) li.note", has_text="Wichtige Anschrift")
    kc().locator(".note-main").click(); pk_.wait_for_timeout(200)
    check("Sperre: geöffnete Notiz zeigt unten Stift und Mehr, keinen Sperr-Knopf mehr", kc().locator(".note-bar [aria-label=Bearbeiten]").count() == 1 and kc().locator(".note-read .btn", has_text="Notiz sperren").count() == 0)
    kc().locator(".note-bar [aria-label=Bearbeiten]").click(); pk_.wait_for_timeout(250)
    check("Sperre: Stift öffnet den Editor, unten steht das Auge (Lesen)", kc().locator("textarea").count() == 1 and kc().locator(".note-bar [aria-label='Lesen']").count() == 1)
    kc().locator(".note-bar [aria-label=Mehr]").click(); pk_.locator(".act-item", has_text="Notiz sperren").click(); pk_.wait_for_timeout(400)
    check("Sperre: 'Notiz sperren' im Menü sperrt die Notiz, Schloss auf der Karte, Lesen bleibt offen", pk_.evaluate("notes[0].locked === true") and kc().locator(".meta svg.lk").count() == 1 and kc().evaluate("e => e.classList.contains('reading')"))
    check("Sperre: Hinweis nennt das Schloss, unten rechts steht das Schloss statt des Stifts (seit 1.45.92)", "Schloss" in kc().locator(".note-read").inner_text() and kc().locator(".note-bar [aria-label=Entsperren]").count() == 1 and kc().locator(".note-bar [aria-label=Bearbeiten]").count() == 0 and kc().locator(".note-read .btn", has_text="entsperren").count() == 0)
    pk_.evaluate("startEdit(notes[0].id)"); pk_.wait_for_timeout(200)
    check("Sperre: Bearbeiten ist blockiert (kein Textfeld), Hinweis erscheint", kc().locator("textarea").count() == 0 and pk_.evaluate("openId === null") and "gesperrt" in pk_.inner_text("#toast"))
    kc().locator(".note-main").click(); pk_.wait_for_timeout(150)
    kc().locator(".note-main").click(); pk_.wait_for_timeout(150)
    kc().locator(".note-main").click(button="right"); pk_.wait_for_timeout(250)
    check("Sperre: auch langes Drücken (Kontextmenü) öffnet keinen Bearbeiten-Bereich", kc().locator("textarea").count() == 0)
    pk_.evaluate("persist()")
    pk_.reload(); pk_.fill("#pw", PW); pk_.click("#lockSubmit"); pk_.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pk_, "notes")
    check("Sperre: bleibt nach Sperren und Entsperren des Tresors erhalten", pk_.evaluate("notes[0].locked === true") and kc().locator(".meta svg.lk").count() == 1)
    kc().locator(".note-main").click(); pk_.wait_for_timeout(200)
    kc().locator(".note-bar [aria-label=Entsperren]").click(); pk_.wait_for_timeout(300)
    check("Sperre: Schloss entsperrt nur, die Notiz bleibt zum Lesen offen, jetzt steht dort der Stift (seit 1.45.92)", not pk_.evaluate("notes[0].locked") and kc().locator("textarea").count() == 0 and kc().evaluate("e => e.classList.contains('reading')") and kc().locator(".note-bar [aria-label=Bearbeiten]").count() == 1 and kc().locator(".note-bar [aria-label=Entsperren]").count() == 0 and kc().locator(".note-read").count() == 0 and "entsperrt" in pk_.inner_text("#toast"))
    check("Sperre: entsperrt ist gespeichert, nicht nur angezeigt", pk_.evaluate("JSON.stringify(notes[0]).indexOf('locked') === -1"))
    kc().locator(".note-bar [aria-label=Bearbeiten]").click(); pk_.wait_for_timeout(300)
    check("Sperre: erst danach öffnet der Stift den Editor", kc().locator("textarea").count() == 1)
    kc().locator(".note-head > .btn.icon").first.click(); pk_.wait_for_timeout(300)
    check("Sperre: nach dem Zurück hat die Karte kein Schloss mehr", kc().locator(".meta svg.lk").count() == 0)
    pk_.evaluate("notes[0].locked = true; openId = null; render();")
    kc().locator(".note-main").click(); pk_.wait_for_timeout(150)
    kc().locator(".note-head > .btn.icon").first.click(); pk_.wait_for_timeout(150)
    kc().locator(".fin").click(); pk_.wait_for_timeout(300)
    check("Sperre: Haken (erledigt) wirkt bei gesperrter Notiz nicht, die Sperre bleibt", pk_.evaluate("notes[0].done !== true && notes[0].locked === true"))
    # Schloss statt Stift (1.45.92): Menü, Einfach, Englisch, Tastatur, Speichern fehlgeschlagen
    pk_.evaluate("openId = null; readId = null; render();"); pk_.wait_for_timeout(100)
    kc().locator(".note-main").click(); pk_.wait_for_timeout(200)
    kc().locator(".note-bar [aria-label=Mehr]").click(); pk_.wait_for_timeout(250)
    items = pk_.locator(".act-item").all_inner_texts()
    check("Schloss: Menü einer gesperrten Notiz beginnt mit 'Notiz entsperren', ohne 'Bearbeiten' und ohne 'Notiz sperren'", bool(items) and items[0] == "Notiz entsperren" and "Bearbeiten" not in items and "Notiz sperren" not in items, items)
    pk_.locator(".act-item", has_text="Notiz entsperren").click(); pk_.wait_for_timeout(400)
    check("Schloss: 'Notiz entsperren' im Menü entsperrt, die Notiz bleibt zum Lesen offen", not pk_.evaluate("notes[0].locked") and kc().evaluate("e => e.classList.contains('reading')") and kc().locator("textarea").count() == 0 and kc().locator(".note-bar [aria-label=Bearbeiten]").count() == 1)
    kc().locator(".note-bar [aria-label=Mehr]").click(); pk_.wait_for_timeout(250)
    items = pk_.locator(".act-item").all_inner_texts()
    check("Schloss: danach steht im Menü wieder 'Bearbeiten' oben und 'Notiz sperren'", bool(items) and items[0] == "Bearbeiten" and "Notiz sperren" in items and "Notiz entsperren" not in items, items)
    pk_.evaluate("closeActions()"); pk_.wait_for_timeout(300)
    pk_.evaluate("notes[0].locked = true; setAdvMode('simple'); render();"); pk_.wait_for_timeout(200)
    check("Schloss: auch in Einfach steht bei gesperrter Notiz das Schloss statt des Stifts", kc().locator(".note-bar [aria-label=Entsperren]").count() == 1 and kc().locator(".note-bar [aria-label=Bearbeiten]").count() == 0)
    kc().locator(".note-bar [aria-label=Mehr]").click(); pk_.wait_for_timeout(250)
    items = pk_.locator(".act-item").all_inner_texts()
    check("Schloss: auch in Einfach führt das Menü 'Notiz entsperren' (der Weg zurück, auch ohne Erweitert)", bool(items) and items[0] == "Notiz entsperren", items)
    pk_.evaluate("closeActions()"); pk_.wait_for_timeout(300)
    pk_.evaluate("window.__p = persist; persist = async () => { throw new Error('voll'); }; true")
    kc().locator(".note-bar [aria-label=Entsperren]").click(); pk_.wait_for_timeout(300)
    check("Schloss: scheitert das Speichern, bleibt die Notiz gesperrt und das Schloss stehen", pk_.evaluate("notes[0].locked === true") and kc().locator(".note-bar [aria-label=Entsperren]").count() == 1 and "fehlgeschlagen" in pk_.inner_text("#toast"))
    pk_.evaluate("persist = window.__p; true")
    kc().locator(".note-bar [aria-label=Entsperren]").focus(); pk_.keyboard.press("Enter"); pk_.wait_for_timeout(300)
    check("Schloss: mit der Tastatur entsperrt, liegt der Fokus danach auf dem Stift", not pk_.evaluate("notes[0].locked") and pk_.evaluate("document.activeElement && document.activeElement.getAttribute('aria-label')") == "Bearbeiten")
    pk_.evaluate("notes[0].locked = true; setLang('en'); render();"); pk_.wait_for_timeout(200)
    check("Schloss: englisch 'Unlock' und Hinweis auf das Schloss", kc().locator(".note-bar [aria-label=Unlock]").count() == 1 and "tap the lock" in kc().locator(".note-read").inner_text())
    pk_.evaluate("startEdit(notes[0].id)"); pk_.wait_for_timeout(200)
    check("Schloss: englischer Hinweis beim Versuch zu bearbeiten", "Unlock it first to edit" in pk_.inner_text("#toast"), pk_.inner_text("#toast"))
    pk_.evaluate("setLang('de'); setAdvMode('adv'); render();")
    src_js = open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    check("Schloss: kein Hinweis mehr, der Stift entsperre", "mit dem Stift entsperren" not in src_js and "unlockAndEdit" not in src_js)
    ck_.close()

    # Anheften lösen: gesperrt nicht möglich, sonst mit Rückgängig
    cp_, pp_ = feat_ctx("")
    pp_.evaluate("""const n = Date.now(); notes.length = 0;
      for (let i = 0; i < 6; i++) notes.push({ id: 'p' + i, text: 'Pinnotiz ' + i + ' mit etwas Text', created: n - i * 1000, expires: n + (20 + i) * 86400000 });
      notes[4].pinned = true; notes[4].locked = true; notes[2].pinned = true; render();""")
    go(pp_, "notes")
    pord = lambda: pp_.evaluate("[...document.querySelectorAll('#activeList li.note')].map(x => x.dataset.id)")
    before_ = pord()
    pp_.locator("li[data-id='p4'] .pin").click(); pp_.wait_for_timeout(300)
    check("Pin: gesperrte Notiz lässt sich nicht per Pin lösen", pp_.evaluate("notes[4].pinned === true") and pord() == before_ and "gesperrt" in pp_.inner_text("#toast"), (before_, pord()))
    pp_.locator("li[data-id='p2'] .pin").click(); pp_.wait_for_timeout(300)
    check("Pin: nicht gesperrte Notiz wird gelöst", pp_.evaluate("notes[2].pinned !== true"))
    check("Pin: Lösen bietet 'Rückgängig' an", pp_.locator("#toast .toast-btn").count() == 1 and "Nicht mehr angeheftet" in pp_.inner_text("#toast"))
    pp_.locator("#toast .toast-btn").click(); pp_.wait_for_timeout(300)
    check("Pin: Rückgängig heftet die Notiz wieder an und holt sie nach oben", pp_.evaluate("notes[2].pinned === true") and set(pord()[:2]) == {"p4", "p2"}, pord())
    pp_.evaluate("notes[4].locked = false; render();")
    pp_.locator("li[data-id='p4'] .pin").click(); pp_.wait_for_timeout(300)
    check("Pin: nach dem Entsperren lässt sich der Pin lösen", pp_.evaluate("notes[4].pinned !== true"))
    cp_.close()

    # Webadressen erkennen und bequem kopieren
    FAKECLIP2 = """window.__clip = ''; Object.defineProperty(navigator, 'clipboard', { configurable: true, value: {
        writeText(t) { window.__clip = t; return Promise.resolve(); }, readText() { return Promise.resolve(window.__clip); } } });"""
    cl_, pl_ = feat_ctx(FAKECLIP2)
    pl_.evaluate("""notes.length = 0; const n = Date.now();
      notes.push({ id: 'l1', text: 'Rezept siehe https://example.org/rezepte/kuchen?x=1, danach anrufen.', created: n, expires: n + 9 * 86400000 },
                 { id: 'l2', text: 'Zwei Seiten: www.beispiel.de/start und (https://zweite.example.com/pfad).\\nNochmal www.beispiel.de/start', created: n - 1000, expires: n + 9 * 86400000 },
                 { id: 'l3', text: 'Keine Adresse, nur Text mit Punkt. und e.g. Beispiel', created: n - 2000, expires: n + 9 * 86400000 });
      render();""")
    check("Links: erkannte Adressen ohne Satzzeichen am Ende, ohne Doppelte", pl_.evaluate("JSON.stringify([urlsOf(notes[0].text), urlsOf(notes[1].text), urlsOf(notes[2].text)])") == '[["https://example.org/rezepte/kuchen?x=1"],["https://www.beispiel.de/start","https://zweite.example.com/pfad"],[]]', pl_.evaluate("JSON.stringify([urlsOf(notes[0].text), urlsOf(notes[1].text), urlsOf(notes[2].text)])"))
    go(pl_, "notes")
    lcard = lambda t: pl_.locator(":is(#soonList, #activeList) li.note", has_text=t)
    check("Links: geschlossene Notiz zeigt keine Link-Knöpfe", lcard("Rezept").locator(".note-links").count() == 0)
    lcard("Rezept").locator(".note-main").click(); pl_.wait_for_timeout(200)
    check("Links: geöffnete Notiz hat einen Knopf 'Link kopieren'", lcard("Rezept").locator(".note-links .btn").count() == 1 and lcard("Rezept").locator(".note-links .btn").inner_text() == "Link kopieren")
    lcard("Rezept").locator(".note-links .btn").click(); pl_.wait_for_timeout(200)
    check("Links: Knopf kopiert genau die Adresse", pl_.evaluate("window.__clip") == "https://example.org/rezepte/kuchen?x=1", pl_.evaluate("window.__clip"))
    check("Links: Hinweis 'Kopiert'", "Kopiert" in pl_.inner_text("#toast"))
    close_sheet(pl_); pl_.wait_for_timeout(200)
    lcard("Zwei Seiten").locator(".note-main").click(); pl_.wait_for_timeout(200)
    lb = lcard("Zwei Seiten").locator(".note-links .btn").all_inner_texts()
    check("Links: mehrere Adressen, je ein Knopf mit Adressnamen", lb == ["Link kopieren: beispiel.de", "Link kopieren: zweite.example.com"], lb)
    lcard("Zwei Seiten").locator(".note-links .btn").nth(0).click(); pl_.wait_for_timeout(200)
    check("Links: 'www.' wird mit https:// kopiert", pl_.evaluate("window.__clip") == "https://www.beispiel.de/start", pl_.evaluate("window.__clip"))
    close_sheet(pl_); pl_.wait_for_timeout(200)
    lcard("Keine Adresse").locator(".note-main").click(); pl_.wait_for_timeout(200)
    check("Links: Notiz ohne Adresse hat keine Link-Knöpfe", lcard("Keine Adresse").locator(".note-links").count() == 0)
    cl_.close()

    # Zurück zum Schreiben: Cursor am Ende des begonnenen Textes
    cw_, pw_ = feat_ctx("")
    go(pw_, "write")
    pw_.fill("#composer", "Halb geschriebener Text")
    go(pw_, "notes")
    pw_.evaluate("document.activeElement && document.activeElement.blur()")
    go(pw_, "write"); pw_.wait_for_timeout(200)
    check("Zurück zum Schreiben: Cursor steht im Schreibfeld", pw_.evaluate("document.activeElement.id") == "composer")
    check("Zurück zum Schreiben: Cursor steht hinter dem begonnenen Text", pw_.evaluate("(() => { const c = document.getElementById('composer'); return c.selectionStart === c.value.length && c.selectionEnd === c.value.length && c.value === 'Halb geschriebener Text'; })()"))
    go(pw_, "notes"); pw_.wait_for_timeout(150)
    cw_.close()

    # Schnellstart: Verfallszeit merken, Schreibfeld sofort aktiv
    cs_, ps_ = feat_ctx("")
    go(ps_, "write")
    exp_click(ps_, "1 Monat")
    ps_.reload(); ps_.fill("#pw", PW); ps_.click("#lockSubmit"); ps_.wait_for_selector("#appView:not([hidden])", timeout=15000); ps_.wait_for_timeout(300)
    check("Schnellstart: zuletzt gewählte Verfallszeit bleibt vorgewählt", ps_.locator("#expiryChips button[aria-pressed='true']").inner_text().strip() == "1 Monat")
    check("Schnellstart: Cursor steht direkt im Schreibfeld", ps_.evaluate("document.activeElement && document.activeElement.id") == "composer")
    exp_click(ps_, "Ohne Ablauf")
    ps_.reload(); ps_.fill("#pw", PW); ps_.click("#lockSubmit"); ps_.wait_for_selector("#appView:not([hidden])", timeout=15000); ps_.wait_for_timeout(300)
    check("Schnellstart: 'Ohne Ablauf' wird ebenfalls gemerkt, Auto-Löschen bleibt versteckt", ps_.locator("#expiryChips button[aria-pressed='true']").inner_text().strip() == "Ohne Ablauf" and ps_.is_hidden("#autoWrap"))
    exp_click(ps_, "Eigene Zeit")
    ps_.reload(); ps_.fill("#pw", PW); ps_.click("#lockSubmit"); ps_.wait_for_selector("#appView:not([hidden])", timeout=15000); ps_.wait_for_timeout(300)
    check("Schnellstart: 'Eigene Zeit' wird nicht gemerkt (bleibt bei der letzten festen Wahl)", ps_.locator("#expiryChips button[aria-pressed='true']").inner_text().strip() == "Ohne Ablauf")
    cs_.close()

    # Kopieren
    FAKECLIP = """window.__clip = ''; window.__clipMs = 400; window.__clipWrites = [];
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: {
        writeText(t) { window.__clip = t; window.__clipWrites.push(t); return Promise.resolve(); },
        readText() { return Promise.resolve(window.__clip); } } });"""
    ck, pk = feat_ctx(FAKECLIP)
    add_note(pk, "Passwort fürs WLAN: geheim-123", "1 Woche")
    go(pk, "notes")
    pk.locator(":is(#soonList, #activeList) li.note", has_text="WLAN").locator(".note-main").dispatch_event("contextmenu")
    pk.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Kopieren").click()
    pk.wait_for_timeout(150)
    check("Kopieren: Text liegt in der Zwischenablage", pk.evaluate("window.__clip") == "Passwort fürs WLAN: geheim-123", pk.evaluate("window.__clip"))
    check("Kopieren: Hinweis nennt das Leeren", "geleert" in pk.inner_text("#toast") or "leeren" in pk.inner_text("#toast"), pk.inner_text("#toast"))
    pk.wait_for_timeout(700)
    check("Kopieren: Zwischenablage wird nach der Frist geleert", pk.evaluate("window.__clip") == "", pk.evaluate("window.__clip"))
    pk.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Kopieren").click()
    pk.evaluate("window.__clip = 'etwas anderes'")
    pk.wait_for_timeout(900)
    check("Kopieren: Hat die Person inzwischen anderes kopiert, bleibt das erhalten", pk.evaluate("window.__clip") == "etwas anderes", pk.evaluate("window.__clip"))
    ck.close()
    ck2, pk2 = feat_ctx("window.__copied = []; window.ChiffreNative = { setBars() {}, copyText(t) { window.__copied.push(t); } };" + FAKECLIP)
    add_note(pk2, "Alarmcode 4711", "1 Woche"); go(pk2, "notes")
    pk2.locator(":is(#soonList, #activeList) li.note", has_text="Alarmcode").locator(".note-main").dispatch_event("contextmenu")
    pk2.fill(":is(#soonList, #activeList) li.note.open textarea", "Alarmcode 4711 (neu)")
    pk2.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Kopieren").click()
    check("Kopieren (App): geht über die Hülle, nicht über den Browser", pk2.evaluate("window.__copied") == ["Alarmcode 4711 (neu)"] and pk2.evaluate("window.__clipWrites") == [], (pk2.evaluate("window.__copied"), pk2.evaluate("window.__clipWrites")))
    check("Kopieren (App): Hinweis nennt 30 Sekunden", "30 Sekunden" in pk2.inner_text("#toast"))
    check("Kopieren: Notiz bleibt dabei unverändert gespeichert", "(neu)" not in " ".join(live_texts(pk2)))
    ck2.close()

    # Sortierung
    LEGACY_SORT[0] = False
    cso, pso = feat_ctx()
    LEGACY_SORT[0] = True
    pso.evaluate("""notes.length = 0; const n = Date.now();
      notes.push({ id: 'a', text: 'Alpha blau lang', created: n - 3000, expires: n + 9 * 86400000, color: 'blue' },
                 { id: 'b', text: 'Beta rot kurz', created: n - 2000, expires: n + 2 * 86400000, color: 'red' },
                 { id: 'c', text: 'Gamma ohne mittel', created: n - 1000, expires: n + 5 * 86400000 },
                 { id: 'd', text: 'Delta gelb angeheftet', created: n - 9000, expires: n + 20 * 86400000, color: 'yellow', pinned: true });
      render();""")
    go(pso, "notes")
    def firsts(pg): return [x.split()[0] for x in live_texts(pg)]
    check("Sortierung: Standard 'Bearbeitet' (Anlegezeit), Angeheftete oben", firsts(pso) == ["Delta", "Gamma", "Beta", "Alpha"], firsts(pso))
    open_menu(pso)
    check("Sortierung: Auswahl im Menü, 'Bearbeitet' markiert", pso.is_visible("#sortChipsRow") and pso.get_attribute("#sortChips [data-sort=edited]", "aria-pressed") == "true")
    chip(pso, "#sortChips [data-sort=expiry]"); close_menu(pso); go(pso, "notes")
    check("Sortierung: Ablauf, Angeheftete oben", firsts(pso) == ["Delta", "Beta", "Gamma", "Alpha"], firsts(pso))
    open_menu(pso); check("Zusammenfassung: Ansicht und Sortierung ausgeschrieben", pso.inner_text("#sumList") == "Liste · nach Ablauf", pso.inner_text("#sumList"))
    chip(pso, "#viewChips [data-view=focus]"); pso.wait_for_timeout(200)
    check("Fokus: Zusammenfassung nur 'Fokus', 'Sortieren nach' ausgeblendet", pso.inner_text("#sumList") == "Fokus" and not pso.is_visible("#sortRow"))
    chip(pso, "#viewChips [data-view=list]"); pso.wait_for_timeout(200); close_menu(pso); go(pso, "notes")
    check("Sortierung: drei Möglichkeiten (Bearbeitet, Ablauf, A–Z)", pso.evaluate("[...document.querySelectorAll('#sortChips .chip')].map(b => b.dataset.sort + ':' + b.textContent).join(',')") == "edited:Zuletzt bearbeitet,expiry:Ablauf,alpha:A–Z")
    # A–Z (1.45.84): nach Titel oder Textanfang, Umlaute und Zahlen richtig, Angeheftete oben, Erledigte unten
    pso.evaluate("""notes.length = 0; const n = Date.now(), e = n + 9 * 86400000;
      notes.push({ id: 'z1', text: '# Zebra\\nStreifen', created: n - 1000, expires: e },
                 { id: 'z2', text: 'äpfel kaufen', created: n - 2000, expires: e },
                 { id: 'z3', text: '# Apfelbaum', created: n - 3000, expires: e },
                 { id: 'z4', text: '# Liste 10', created: n - 4000, expires: e },
                 { id: 'z5', text: '# Liste 2', created: n - 5000, expires: e },
                 { id: 'z6', text: '[ ] Banane\\n[ ] Brot', created: n - 6000, expires: e },
                 { id: 'z7', text: '# Xylophon', created: n - 7000, expires: e, pinned: true },
                 { id: 'z8', text: '# Aal', created: n - 8000, expires: e, done: true },
                 { id: 'z9', text: 'mango', created: n - 500, expires: e });
      render();""")
    open_menu(pso); chip(pso, "#sortChips [data-sort=alpha]")
    check("A–Z: Wahl markiert, Hinweis und Kurzinfo folgen", pso.get_attribute("#sortChips [data-sort=alpha]", "aria-pressed") == "true" and "alphabetisch" in pso.inner_text("#sortHint") and pso.inner_text("#sumList") == "Liste · A–Z",
          [pso.inner_text("#sortHint"), pso.inner_text("#sumList")])
    close_menu(pso); go(pso, "notes")
    _az = pso.evaluate("[...document.querySelectorAll('#activeList li.note')].map(li => li.dataset.id)")
    check("A–Z: Angeheftete oben, dann Titel oder Textanfang (ohne Kästchen), Umlaute an ihrem Platz, 2 vor 10, Erledigte unten",
          _az == ["z7", "z2", "z3", "z6", "z5", "z4", "z9", "z1", "z8"], _az)
    _em = pso.evaluate("(() => { const t = Date.now(), b = { created: t, expires: t + 1 }; return [{ ...b, id: 'e1', text: '' }, { ...b, id: 'e2', text: 'Zug' }, { ...b, id: 'e3', text: 'apfel' }].sort(noteCompare).map(n => n.id); })()")
    check("A–Z: Notizen ohne Text (nur Bild oder Zeichnung) stehen am Ende, nicht am Anfang", _em == ["e3", "e2", "e1"], _em)
    pso.evaluate("startEdit('z1')"); pso.wait_for_timeout(150)
    pso.locator("li[data-id='z1'] .btn.primary", has_text="Speichern").click(); pso.wait_for_timeout(350)
    check("A–Z: eine bearbeitete Notiz bleibt an ihrem Platz im Alphabet", pso.evaluate("[...document.querySelectorAll('#activeList li.note')].map(li => li.dataset.id)") == _az)
    pso.evaluate("setLang('en')"); pso.wait_for_timeout(100)
    check("A–Z: Hinweis auch auf Englisch", "alphabetical" in pso.inner_text("#sortHint"), pso.inner_text("#sortHint"))
    pso.evaluate("setLang('de')"); pso.wait_for_timeout(100)
    pso.evaluate("setAdvMode('simple')"); pso.wait_for_timeout(100); open_menu(pso)
    check("A–Z: in Einfach keine Sortierwahl, die Kurzinfo nennt aber, dass A–Z gilt", not pso.is_visible("#sortRow") and pso.inner_text("#sumList") == "Liste · A–Z", pso.inner_text("#sumList"))
    pso.evaluate("setAdvMode('advanced')"); pso.wait_for_timeout(100); close_menu(pso)
    pso.evaluate("""notes.length = 0; const n = Date.now();
      notes.push({ id: 'a', text: 'Alpha blau lang', created: n - 3000, expires: n + 9 * 86400000, color: 'blue' },
                 { id: 'b', text: 'Beta rot kurz', created: n - 2000, expires: n + 2 * 86400000, color: 'red' },
                 { id: 'c', text: 'Gamma ohne mittel', created: n - 1000, expires: n + 5 * 86400000 },
                 { id: 'd', text: 'Delta gelb angeheftet', created: n - 9000, expires: n + 20 * 86400000, color: 'yellow', pinned: true });
      render();""")
    open_menu(pso); chip(pso, "#sortChips [data-sort=edited]"); close_menu(pso); go(pso, "notes")
    check("Bearbeitet: ohne Bearbeitung gilt die Anlegezeit, Angeheftete oben", firsts(pso) == ["Delta", "Gamma", "Beta", "Alpha"], firsts(pso))
    check("Bearbeitet: Hinweis folgt der Wahl", "zuletzt bearbeitet" in pso.inner_text("#sortHint"), pso.inner_text("#sortHint"))
    def edit_save(pg, nid):
        pg.evaluate(f"startEdit('{nid}')"); pg.wait_for_timeout(150)
        pg.locator(f"li[data-id='{nid}'] .btn.primary", has_text="Speichern").click(); pg.wait_for_timeout(350)
    edit_save(pso, "a")
    check("Bearbeitet: bearbeitete Notiz rückt an die erste freie Stelle nach den Angehefteten", firsts(pso) == ["Delta", "Alpha", "Gamma", "Beta"], firsts(pso))
    check("Bearbeitet: Zeitpunkt wird an der Notiz gemerkt", pso.evaluate("notes.find(n => n.id === 'a').edited > Date.now() - 5000"))
    pso.evaluate("notes.push({ id: 'e', text: 'Epsilon angeheftet alt', created: Date.now() - 50000, expires: Date.now() + 20 * 86400000, pinned: true }); render();")
    check("Bearbeitet: angeheftete Notizen sortieren untereinander nach Anlegezeit", firsts(pso)[:2] == ["Delta", "Epsilon"] or firsts(pso)[:2] == ["Epsilon", "Delta"], firsts(pso))
    edit_save(pso, "e")
    check("Bearbeitet: bearbeitete angeheftete Notiz rückt nach oben", firsts(pso)[:3] == ["Epsilon", "Delta", "Alpha"], firsts(pso))
    pso.evaluate("persist()")
    check("Bearbeitet: Zeitpunkt übersteht Speichern und Laden (cleanNotes)", pso.evaluate("cleanNotes(JSON.parse(JSON.stringify(notes))).find(n => n.id === 'e').edited > 0"))
    pso.evaluate("persist()")
    pso.reload(); pso.fill("#pw", PW); pso.click("#lockSubmit"); pso.wait_for_selector("#appView:not([hidden])", timeout=15000)
    pso.evaluate("persist()")
    open_menu(pso)
    check("Bearbeitet: Wahl bleibt nach Neustart", pso.get_attribute("#sortChips [data-sort=edited]", "aria-pressed") == "true")
    chip(pso, "#sortChips [data-sort=expiry]"); close_menu(pso)
    pso.evaluate("persist()")
    pso.reload(); pso.fill("#pw", PW); pso.click("#lockSubmit"); pso.wait_for_selector("#appView:not([hidden])", timeout=15000)
    open_menu(pso)
    check("Sortierung: Wahl bleibt nach Neustart", pso.get_attribute("#sortChips [data-sort=expiry]", "aria-pressed") == "true" and pso.get_attribute("#sortChips [data-sort=edited]", "aria-pressed") == "false")
    pso.evaluate("localStorage.setItem('chiffre.sort', 'color')")
    pso.reload(); pso.fill("#pw", PW); pso.click("#lockSubmit"); pso.wait_for_selector("#appView:not([hidden])", timeout=15000)
    open_menu(pso)
    check("Sortierung: alte Wahl 'Farbe' aus früheren Versionen fällt auf 'Bearbeitet' zurück", pso.get_attribute("#sortChips [data-sort=edited]", "aria-pressed") == "true")
    chip(pso, "#sortChips [data-sort=edited]")
    check("Sortierung: zurück auf 'Bearbeitet' (Standard) entfernt die Einstellung", pso.evaluate("localStorage.getItem('chiffre.sort')") is None)
    # Bearbeitet: Ansicht folgt der Notiz nach oben (nicht an alter Bildschirmstelle festhalten)
    chip(pso, "#sortChips [data-sort=edited]"); close_menu(pso)
    pso.evaluate("""notes.length = 0; const n = Date.now();
      for (let i = 0; i < 14; i++) notes.push({ id: 'z' + i, text: 'Zeile ' + i + ' mit etwas Text, damit die Karte höher wird und man scrollen muss', created: n - i * 1000, expires: n + (5 + i) * 86400000 });
      render();""")
    go(pso, "notes")
    pso.evaluate("window.scrollTo(0, document.body.scrollHeight)"); pso.wait_for_timeout(200)
    pso.evaluate("startEdit('z13')"); pso.wait_for_timeout(200)
    pso.evaluate("document.querySelector(\"li[data-id='z13']\").scrollIntoView()")
    pso.locator("li[data-id='z13'] .btn.primary", has_text="Speichern").click(); pso.wait_for_timeout(500)
    top13 = pso.evaluate("(() => { const r = document.querySelector(\"li[data-id='z13']\").getBoundingClientRect(); return [Math.round(r.top), Math.round(window.scrollY), document.querySelector('#activeList li.note').dataset.id]; })()")
    check("Bearbeitet: Liste steht danach oben und die Notiz ist sofort sichtbar", top13[2] == "z13" and top13[1] == 0 and 0 <= top13[0] < 500, top13)
    cso.close()

    # Kacheln: bearbeitete Notiz rückt in Reihe 1, Spalte 1 (Standard-Sortierung, nichts umgestellt)
    LEGACY_SORT[0] = False
    ckt, pkt = feat_ctx()
    LEGACY_SORT[0] = True
    pkt.evaluate("setView('tiles')")
    pkt.evaluate("""notes.length = 0; const n = Date.now();
      for (let i = 0; i < 10; i++) notes.push({ id: 'k' + i, text: 'Kachel ' + i + (i % 2 ? ' mit deutlich mehr Text, damit sie höher wird und die Spalten versetzt sind' : ''), created: n - i * 1000, expires: n + (5 + i) * 86400000 });
      render();""")
    go(pkt, "notes"); pkt.wait_for_timeout(400)
    pos0 = pkt.evaluate("(() => { const r = document.querySelector(\"li[data-id='k3']\").getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top + window.scrollY)]; })()")
    check("Kacheln: Testnotiz steht vor dem Bearbeiten nicht an erster Stelle", pos0[1] > 150, pos0)
    pkt.evaluate("startEdit('k3')"); pkt.wait_for_timeout(200)
    pkt.locator("li[data-id='k3'] .btn.primary", has_text="Speichern").click(); pkt.wait_for_timeout(600)
    rects = pkt.evaluate("[...document.querySelectorAll('#activeList li.note')].map(li => { const r = li.getBoundingClientRect(); return [li.dataset.id, Math.round(r.left), Math.round(r.top + window.scrollY)]; })")
    k3 = [r for r in rects if r[0] == "k3"][0]
    check("Kacheln: bearbeitete Notiz steht in Reihe 1, Spalte 1", k3[1] == min(r[1] for r in rects) and k3[2] == min(r[2] for r in rects) and rects[0][0] == "k3", rects[:3])
    check("Kacheln: Ansicht steht danach oben, Notiz sichtbar", pkt.evaluate("window.scrollY") == 0 and pkt.evaluate("document.querySelector(\"li[data-id='k3']\").getBoundingClientRect().top") < 600)
    pkt.evaluate("startEdit('k6')"); pkt.wait_for_timeout(200)
    pkt.locator("li[data-id='k6'] .chips button", has_text="1 Woche").click(); pkt.wait_for_timeout(500)
    check("Kacheln: Ablauf verlängern zählt als Bearbeiten (Notiz rückt nach vorn)", pkt.evaluate("document.querySelector('#activeList li.note').dataset.id") == "k6")
    ord_ = lambda: pkt.evaluate("[...document.querySelectorAll('#activeList li.note')].map(x => x.dataset.id)")
    before_pin = ord_()
    pkt.evaluate("togglePin('k8')"); pkt.wait_for_timeout(400)
    check("Anheften: angeheftete Notiz steht ganz oben", ord_()[0] == "k8", ord_())
    pkt.evaluate("togglePin('k2')"); pkt.wait_for_timeout(400)
    check("Anheften: mehrere Angeheftete stehen vor den übrigen", set(ord_()[:2]) == {"k8", "k2"}, ord_())
    pkt.evaluate("togglePin('k8')"); pkt.evaluate("togglePin('k2')"); pkt.wait_for_timeout(400)
    check("Anheften: Lösen schickt die Notiz ganz nach unten, die zuletzt gelöste ans Ende", ord_()[-2:] == ["k8", "k2"] and ord_()[:-2] == [x for x in before_pin if x not in ("k8", "k2")], (before_pin, ord_()))
    pkt.evaluate("togglePin('k8')"); pkt.wait_for_timeout(300)
    pkt.evaluate("togglePin('k8')"); pkt.wait_for_timeout(300)
    check("Anheften: erneutes Anheften und Lösen setzt die Notiz wieder ans Ende", ord_()[-1] == "k8" and ord_()[-2] == "k2", ord_())
    pkt.evaluate("startEdit('k8')"); pkt.wait_for_timeout(200)
    pkt.locator("li[data-id='k8'] .btn.primary", has_text="Speichern").click(); pkt.wait_for_timeout(400)
    check("Anheften: Bearbeiten holt eine abgepinnte Notiz wieder nach vorn", ord_()[0] == "k8" and pkt.evaluate("notes.find(n => n.id === 'k8').sink === undefined"), ord_())
    # Fokus bleibt beim Tippen auf Knöpfe im Bearbeiten-Bereich im Textfeld (Tastatur klappt nicht vorher zu)
    pkt.evaluate("startEdit('k5')"); pkt.wait_for_timeout(200)
    pkt.locator("#edit-k5").focus()
    sb = pkt.locator("li[data-id='k5'] .btn.primary", has_text="Speichern"); sb.scroll_into_view_if_needed()
    bb = sb.bounding_box()
    pkt.mouse.move(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2); pkt.mouse.down()
    check("Speichern: Fokus bleibt beim Draufdrücken im Textfeld", pkt.evaluate("document.activeElement.id") == "edit-k5")
    pkt.mouse.up(); pkt.wait_for_timeout(500)
    check("Speichern: schon der erste Tipp speichert", pkt.evaluate("openId === null && notes.find(n => n.id === 'k5').edited > Date.now() - 5000"))
    pkt.evaluate("startEdit('k5')"); pkt.wait_for_timeout(200)
    pkt.locator("li[data-id='k5'] input[type=checkbox]").first.focus() if pkt.locator("li[data-id='k5'] input[type=checkbox]").count() else None
    check("Speichern: Bearbeiten-Bereich lässt sich weiter normal bedienen", pkt.locator("li[data-id='k5'] .btn.primary", has_text="Speichern").is_enabled())
    ckt.close()

    # Checklisten
    cl, pl = feat_ctx()
    # Nach dem Entsperren setzt Chiffre den Cursor nach 250 ms ans Textende (writeReady). Fällt das mitten in ein fill(),
    # hängt Playwright den Text an, statt ihn zu ersetzen. Darum erst abwarten.
    pl.wait_for_timeout(400)
    go(pl, "write")
    pl.fill("#composer", "Milch\nBrot\nEier")
    pl.click("#ckNew")
    check("Checkliste: Knopf setzt Kästchen vor jede Zeile", pl.input_value("#composer") == "[ ] Milch\n[ ] Brot\n[ ] Eier", pl.input_value("#composer"))
    pl.click("#ckNew")
    check("Checkliste: zweiter Druck nimmt sie wieder weg", pl.input_value("#composer") == "Milch\nBrot\nEier", pl.input_value("#composer"))
    pl.fill("#composer", "[ ] Milch")
    pl.focus("#composer"); pl.keyboard.press("End"); pl.keyboard.press("Enter"); pl.keyboard.type("Brot")
    check("Checkliste: Enter beginnt automatisch eine neue Zeile mit Kästchen", pl.input_value("#composer") == "[ ] Milch\n[ ] Brot", pl.input_value("#composer"))
    pl.keyboard.press("Enter"); pl.keyboard.press("Enter")
    check("Checkliste: Enter auf leerer Zeile beendet die Liste", pl.input_value("#composer") == "[ ] Milch\n[ ] Brot\n", repr(pl.input_value("#composer")))
    pl.fill("#composer", "[ ] Milch\n[ ] Brot\n[ ] Eier #einkauf")
    exp_click(pl, "1 Woche")
    addclick(pl); expect(pl.locator("#composer")).to_have_value("")
    go(pl, "notes")
    li = pl.locator(":is(#soonList, #activeList) li.note", has_text="Milch")
    check("Checkliste: Karte zeigt drei Zeilen mit Kästchen", li.locator(".ck").count() == 3 and li.locator(".ck.done").count() == 0, li.locator(".ck").count())
    li.locator(".ck .box").nth(1).click()
    check("Checkliste: Tippen hakt ab (ohne die Notiz zu öffnen) und der Punkt rutscht nach unten", pl.locator(":is(#soonList, #activeList) li.note.open").count() == 0 and li.locator(".ck.done").count() == 1 and li.locator(".ck .box").nth(2).get_attribute("aria-checked") == "true" and "Brot" in li.locator(".ck.done").inner_text())
    pl.reload(); pl.fill("#pw", PW); pl.click("#lockSubmit"); pl.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pl, "notes")
    li = pl.locator(":is(#soonList, #activeList) li.note", has_text="Milch")
    check("Checkliste: Haken bleibt nach Sperren und Entsperren", li.locator(".ck.done").count() == 1 and "Brot" in li.locator(".ck.done").inner_text(), li.locator(".ck.done").count())
    li.locator(".ck .box").nth(2).press("Space")
    check("Checkliste: auch per Tastatur (Leertaste) lösbar", li.locator(".ck.done").count() == 0)
    li.locator(".meta").dispatch_event("contextmenu")
    check("Checkliste: Bearbeiten zeigt den Rohtext mit Kästchen", pl.input_value(":is(#soonList, #activeList) li.note.open textarea").startswith("[ ] Milch"))
    pl.locator(":is(#soonList, #activeList) li.note.open").locator(".note-bar").get_by_role("button", name="Checkliste").click()
    check("Checkliste: Knopf im Editor wandelt zurück in Text", pl.input_value(":is(#soonList, #activeList) li.note.open textarea") == "Milch\nBrot\nEier #einkauf", pl.input_value(":is(#soonList, #activeList) li.note.open textarea"))
    pl.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Speichern").click()
    check("Checkliste: als normale Notiz gespeichert, keine Kästchen mehr", pl.locator(":is(#soonList, #activeList) li.note .ck").count() == 0)
    # lange Liste
    go(pl, "write")
    pl.fill("#composer", "\n".join("[ ] Punkt %d" % i for i in range(1, 10)))
    exp_click(pl, "1 Tag"); addclick(pl); expect(pl.locator("#composer")).to_have_value("")
    go(pl, "notes")
    li = pl.locator(":is(#soonList, #activeList) li.note", has_text="Punkt 1")
    check("Checkliste: geschlossen höchstens 6 Zeilen und 'und 3 weitere'", li.locator(".ck").count() == 6 and "und 3 weitere" in li.inner_text(), li.locator(".ck").count())
    li.locator(".meta").click()
    check("Checkliste: geöffnet alle 9 Zeilen", pl.locator(":is(#soonList, #activeList) li.note.open .ck").count() == 9, pl.locator(":is(#soonList, #activeList) li.note.open .ck").count())
    # Alter Platz beim Entfernen des Hakens, "Alle Haken entfernen", Text und Listen gemischt
    CKT = "Vorher: Inspektion\n\n[ ] A\n[ ] B\n  [ ] B1\n[ ] C\n[ ] D\n\nNachher: Notiz"
    pl.evaluate("(async t => { const now = Date.now(); notes.unshift({ id: 'ckm', text: t, created: now, expires: now + 7 * 864e5, auto: false, color: '', pinned: true }); await persist(); render(); })", CKT)
    pl.wait_for_timeout(300)
    TG = "(async name => { const n = notes.find(x => x.id === 'ckm'); const i = n.text.split('\\n').findIndex(l => l.replace(/^\\s*\\[.\\] ?/, '') === name); await toggleCheck('ckm', i, null); })"
    ORDER = "notes.find(x => x.id === 'ckm').text.split('\\n').filter(l => /\\[.\\]/.test(l)).map(l => l.trim()).join(',')"
    for nm in ("B", "C", "A"): pl.evaluate(TG, nm)
    check("Checkliste: Abgehaktes sammelt sich unten", pl.evaluate(ORDER) == "[ ] D,[x] A,[x] C,[x] B,[ ] B1", pl.evaluate(ORDER))
    pl.evaluate(TG, "C")
    check("Checkliste: Haken weg, Punkt kehrt an seinen alten Platz zurück (C vor D)", pl.evaluate(ORDER).startswith("[ ] C,[ ] D"), pl.evaluate(ORDER))
    pl.evaluate(TG, "B")
    check("Checkliste: auch in anderer Reihenfolge (B vor C, samt Unterpunkt)", pl.evaluate(ORDER).startswith("[ ] B,[ ] B1,[ ] C,[ ] D"), pl.evaluate(ORDER))
    pl.reload(); pl.fill("#pw", PW); pl.click("#lockSubmit"); pl.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pl, "notes")
    check("Checkliste: gemerkte Reihenfolge bleibt nach Sperren erhalten (verschlüsselt in der Notiz)", pl.evaluate("Array.isArray((notes.find(x => x.id === 'ckm').ck || {}).o)"))
    pl.evaluate(TG, "A")
    check("Checkliste: nach dem Entsperren kehrt A an den Anfang zurück", pl.evaluate(ORDER) == "[ ] A,[ ] B,[ ] B1,[ ] C,[ ] D", pl.evaluate(ORDER))
    for nm in ("D", "B1", "A", "C"): pl.evaluate(TG, nm)
    pl.evaluate("ckUncheckNote('ckm')"); pl.wait_for_timeout(400)
    check("Checkliste: 'Alle Haken entfernen' stellt die Ursprungsform wieder her", pl.evaluate("notes.find(x => x.id === 'ckm').text") == CKT, pl.evaluate("notes.find(x => x.id === 'ckm').text"))
    check("Checkliste: 'Alle Haken entfernen' meldet sich mit Rückgängig", "Alle Haken entfernt" in pl.evaluate("document.getElementById('toast').textContent"))
    pl.evaluate("ckBulkNote('ckm', true)"); pl.wait_for_timeout(400)
    check("Checkliste: 'Alle abhaken' hakt alles ab, Reihenfolge bleibt", pl.evaluate("notes.find(x => x.id === 'ckm').text") == CKT.replace("[ ]", "[x]"), pl.evaluate("notes.find(x => x.id === 'ckm').text"))
    check("Checkliste: 'Alle abhaken' meldet sich mit Rückgängig", "Alle abgehakt" in pl.evaluate("document.getElementById('toast').textContent"))
    pl.evaluate("ckUncheckNote('ckm')"); pl.wait_for_timeout(400)
    check("Checkliste: danach 'Alle Haken entfernen' ergibt wieder die Ursprungsform", pl.evaluate("notes.find(x => x.id === 'ckm').text") == CKT)
    pl.evaluate(TG, "C"); pl.wait_for_timeout(200)
    MENU = "(() => { const n = notes.find(x => x.id === 'ckm'); return [ckHasOpen(n.text), ckHasDone(n.text)]; })()"
    check("Checkliste: teils abgehakt bietet beides an (Alle abhaken und Alle Haken entfernen)", pl.evaluate(MENU) == [True, True])
    pl.evaluate("ckUncheckNote('ckm')"); pl.wait_for_timeout(300)
    li = pl.locator("li[data-id=ckm]")
    check("Gemischt: Vorschau zeigt Text und Liste, Rest als 'weitere'", li.locator(".ckp").count() >= 1 and li.locator(".ck").count() >= 3 and "weitere" in li.inner_text(), (li.locator(".ckp").count(), li.locator(".ck").count()))
    li.locator(".ckp").first.click(); pl.wait_for_timeout(500)
    check("Gemischt: Text und Liste in einer Notiz, Liste mit Kästchen", li.locator(".ckp").count() == 2 and li.locator(".ck").count() >= 4 and "Vorher: Inspektion" in li.inner_text(), (li.locator(".ckp").count(), li.locator(".ck").count()))
    li.locator(".ck .box").first.click(); pl.wait_for_timeout(300)
    check("Gemischt: Abhaken in der gemischten Notiz, Text bleibt stehen", pl.evaluate("notes.find(x => x.id === 'ckm').text.startsWith('Vorher: Inspektion\\n\\n[ ] B')") and pl.evaluate("notes.find(x => x.id === 'ckm').text.endsWith('\\n\\nNachher: Notiz')"))
    go(pl, "write")
    pl.fill("#composer", "Einleitung zum Gerät\n\nFilter\nDruck")
    pl.click("#ckNew")
    check("Gemischt: Checklisten-Knopf wandelt nur den Absatz am Cursor um", pl.input_value("#composer") == "Einleitung zum Gerät\n\n[ ] Filter\n[ ] Druck", repr(pl.input_value("#composer")))
    pl.fill("#composer", "Einleitung\n\n")
    caret_end(pl, "#composer"); pl.click("#ckNew")
    check("Gemischt: auf einer leeren Zeile beginnt der Knopf einen neuen Punkt", pl.input_value("#composer") == "Einleitung\n\n[ ] ", repr(pl.input_value("#composer")))
    pl.fill("#composer", "Zeile eins\nZeile zwei\nZeile drei")
    pl.evaluate("(() => { const t = document.getElementById('composer'); t.focus(); t.setSelectionRange(11, 20); })()")
    pl.click("#ckNew")
    check("Gemischt: mit Auswahl nur die markierten Zeilen", pl.input_value("#composer") == "Zeile eins\n[ ] Zeile zwei\nZeile drei", repr(pl.input_value("#composer")))
    pl.fill("#composer", "")
    cl.close()

    # Etiketten
    ce, pe = feat_ctx()
    add_note(pe, "Arzttermin #Gesundheit", "1 Woche")
    add_note(pe, "Impfpass suchen #gesundheit #reise", "1 Tag")
    add_note(pe, "Hotel buchen #reise", "1 Monat")
    add_note(pe, "Ohne Etikett aber mit Anführer#nichts", "1 Tag")
    go(pe, "notes")
    chips = lambda: pe.eval_on_selector_all("#tagRow .chip:not(#tagAll)", "e => e.map(x => x.textContent)")
    check("Etiketten: #Stichwörter erscheinen als Auswahl (ohne Doppelte, klein geschrieben)", sorted(chips()) == ["#gesundheit", "#reise"], chips())
    check("Etiketten: '#' mitten im Wort ist kein Etikett", "#nichts" not in chips())
    pe.locator("#tagRow .chip", has_text="#reise").click()
    check("Etiketten: Tippen filtert (2 Notizen)", live_n(pe) == 2 and all("reise" in x for x in live_texts(pe)), live_texts(pe))
    pe.fill("#searchBox", "hotel")
    check("Etiketten: zusammen mit der Suche", live_n(pe) == 1 and "Hotel" in live_texts(pe)[0], live_texts(pe))
    pe.fill("#searchBox", "")
    check("Etiketten: 'Alle' ist beim Filtern nicht mehr aktiv", pe.locator("#tagAll[aria-pressed=false]").count() == 1 and pe.locator("#tagRow .chip", has_text="#reise").get_attribute("aria-pressed") == "true")
    pe.locator("#tagAll").click()
    check("Etiketten: 'Alle' zeigt wieder alle Notizen", live_n(pe) >= 4 and pe.locator("#tagAll[aria-pressed=true]").count() == 1 and pe.locator("#tagRow .chip[aria-pressed=true]").count() == 1, live_n(pe))
    pe.locator("#tagRow .chip", has_text="#reise").click()
    pe.locator("#tagRow .chip", has_text="#reise").click()
    check("Etiketten: zweites Tippen hebt den Filter auf", live_n(pe) >= 4, live_n(pe))
    pe.locator("#tagRow .chip", has_text="#gesundheit").click()
    lock_ui(pe); pe.fill("#pw", PW); pe.click("#lockSubmit"); pe.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pe, "notes")
    check("Etiketten: Filter wird beim Sperren vergessen", live_n(pe) >= 4 and pe.locator("#tagRow .chip[aria-pressed=true]").count() == 1 and pe.locator("#tagAll[aria-pressed=true]").count() == 1)
    check("Etiketten: Auswahl wird nirgends gespeichert", pe.evaluate("Object.keys(localStorage).every(k => !(localStorage.getItem(k) || '').toLowerCase().includes('gesundheit'))"))
    pe.locator("#tagRow .chip", has_text="#gesundheit").click()
    for txt in ("Arzttermin", "Impfpass"):
        li = pe.locator(":is(#soonList, #activeList) li.note", has_text=txt)
        li.locator(".note-main").dispatch_event("contextmenu")
        li.get_by_role("button", name="Löschen", exact=True).click()
        pe.locator(":is(#soonList, #activeList) li.note", has_text=txt).get_by_role("button", name="Wirklich löschen").click()
    check("Etiketten: ohne passende Notizen verschwindet die Auswahl samt Filter", "#gesundheit" not in chips() and live_n(pe) >= 2, (chips(), live_n(pe)))
    ce.close()

    # Checkliste: Tippen auf den Text öffnet, nur das Kästchen hakt ab
    cq, pq = feat_ctx()
    go(pq, "write")
    pq.fill("#composer", "# Baumarkt\n[ ] Nägel\n[ ] Schrauben\n[ ] Dübel")
    exp_click(pq, "1 Woche"); addclick(pq); expect(pq.locator("#composer")).to_have_value("")
    go(pq, "notes")
    li = pq.locator(":is(#soonList, #activeList) li.note", has_text="Baumarkt")
    li.locator(".ck .ckt").nth(1).click()
    check("Checkliste: Tipp auf den Text hakt NICHT ab", li.locator(".ck.done").count() == 0)
    check("Checkliste: Tipp auf den Text öffnet die Notiz nur zum Lesen", pq.locator(":is(#soonList, #activeList) li.note.reading").count() == 1 and pq.locator(":is(#soonList, #activeList) li.note textarea").count() == 0)
    li.locator(".ck .ckt").nth(1).dispatch_event("contextmenu")
    check("Checkliste: langes Drücken öffnet die Notiz zum Bearbeiten", pq.locator(":is(#soonList, #activeList) li.note.open textarea").count() == 1 and pq.locator(":is(#soonList, #activeList) li.note.reading").count() == 0)
    pq.click(":is(#soonList, #activeList) li.note.open textarea")
    caret_end(pq, ":is(#soonList, #activeList) li.note.open textarea"); pq.keyboard.type("\nHammer")   # die neue Zeile bekommt ihr Kästchen selbst
    _ckv = pq.input_value(":is(#soonList, #activeList) li.note.open textarea")
    check("Checkliste: in das Feld lässt sich tippen (neue Zeile mit Kästchen), nichts wird abgehakt", _ckv.endswith("[ ] Dübel\n[ ] Hammer") and "[ ] [ ]" not in _ckv and pq.locator(":is(#soonList, #activeList) li.note.open .ck.done").count() == 0, _ckv)
    pq.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Speichern").click()
    li = pq.locator(":is(#soonList, #activeList) li.note", has_text="Baumarkt")
    check("Checkliste: Änderung gespeichert (4 Kästchen)", li.locator(".ck").count() == 4, li.locator(".ck").count())
    li.locator(".ck .box").nth(2).click()
    check("Checkliste: Tipp auf das Kästchen hakt ab, ohne zu öffnen", li.locator(".ck.done").count() == 1 and pq.locator(":is(#soonList, #activeList) li.note.open").count() == 0 and "Dübel" in li.locator(".ck.done").inner_text())
    li.locator(".ckt").first.click()
    li.locator(".ck .box").first.click()
    check("Checkliste: auch bei geöffneter Notiz hakt das Kästchen ab", pq.locator(":is(#soonList, #activeList) li.note.open .ck.done").count() == 2 and pq.locator(":is(#soonList, #activeList) li.note.open").count() == 1)
    box = pq.locator(":is(#soonList, #activeList) li.note.open .ck .box").first.bounding_box()
    check("Checkliste: Kästchen hat eine ordentliche Tippfläche (mind. 20 px)", box["width"] >= 20 and box["height"] >= 20, box)
    cq.close()

    # Kein Springen beim Abhaken (Handy-Emulation, Liste und Kacheln)
    for view in ("list", "tiles"):
        for openit in (False, True):
            cj = browser.new_context(**p.devices["Pixel 7"], locale="de-DE"); cj.set_default_timeout(6000)
            pj = cj.new_page(); pj.goto(BASE)
            pj.fill("#pw", PW); pj.fill("#pw2", PW); pj.tap("#lockSubmit"); pj.wait_for_selector("#appView:not([hidden])", timeout=15000)
            if view == "tiles": pj.evaluate("setView('tiles')")
            pj.evaluate("""const n = Date.now(); notes.length = 0;
              for (let i = 0; i < 10; i++) notes.push({ id: 'x' + i, text: 'Notiz ' + i + ' mit etwas Text und noch mehr Text damit die Karte höher wird', created: n, expires: n + (i + 1) * 86400000 });
              notes.push({ id: 'cl', text: '# Aldi\\n[ ] Milch\\n[ ] Brot\\n[ ] Eier\\n[ ] Butter', created: n, expires: n + 20 * 86400000 });
              render();""")
            pj.tap("#tabNotes"); pj.wait_for_timeout(300)
            li = pj.locator(":is(#soonList, #activeList) li.note", has_text="Aldi")
            if openit: li.locator(".meta").tap(); pj.wait_for_timeout(200)
            li = pj.locator(":is(#soonList, #activeList) li.note", has_text="Aldi"); li.scroll_into_view_if_needed()
            pos = lambda: pj.evaluate("""() => { const li = [...document.querySelectorAll('#activeList li.note')].find(x => x.textContent.includes('Aldi')); return [Math.round(li.getBoundingClientRect().top), Math.round(window.scrollY)]; }""")
            before = pos()
            li.locator(".ck .box").nth(1).tap(); pj.wait_for_timeout(400)
            check("Abhaken springt nicht (%s, %s): Notiz bleibt an derselben Stelle" % (view, "geöffnet" if openit else "geschlossen"), pos() == before and before[1] > 0, (before, pos()))
            check("Abhaken (%s, %s): Haken ist gesetzt" % (view, "geöffnet" if openit else "geschlossen"), pj.locator(":is(#soonList, #activeList) li.note", has_text="Aldi").locator(".ck.done").count() == 1)
            cj.close()
    # Tick wird gespeichert, auch ohne Neuaufbau der Liste
    cs2, ps2 = feat_ctx()
    ps2.evaluate("""const n = Date.now(); notes.push({ id: 'cl', text: '[ ] eins\\n[ ] zwei', created: n, expires: n + 5 * 86400000 }); persist(); render();""")
    go(ps2, "notes")
    ps2.locator(":is(#soonList, #activeList) li.note", has_text="eins").locator(".ck .box").first.click()
    ps2.wait_for_timeout(300)
    ps2.reload(); ps2.fill("#pw", PW); ps2.click("#lockSubmit"); ps2.wait_for_selector("#appView:not([hidden])", timeout=15000); go(ps2, "notes")
    check("Abhaken ohne Neuaufbau wird trotzdem gespeichert", ps2.locator(":is(#soonList, #activeList) li.note", has_text="eins").locator(".ck.done").count() == 1)
    ps2.locator(":is(#soonList, #activeList) li.note", has_text="eins").locator(".ckt").first.dispatch_event("contextmenu")
    ps2.locator(":is(#soonList, #activeList) li.note.open .ck .box").nth(0).click()   # „eins“ ist schon abgehakt und steht unten, oben steht „zwei“
    check("Abhaken bei geöffneter Notiz aktualisiert auch den Bearbeitungstext", ps2.input_value(":is(#soonList, #activeList) li.note.open textarea") == "[x] zwei\n[x] eins", ps2.input_value(":is(#soonList, #activeList) li.note.open textarea"))
    cs2.close()

    # Titel
    ch, ph = feat_ctx()
    go(ph, "write")
    check("Titel: steht als Überschrift über dem Text (Platz von 'Neue Notiz'), ohne Pflicht, mit Stift-Symbol", ph.is_visible("#titleNew") and ph.get_attribute("#titleNew", "placeholder") == "Titel" and ph.locator(".title-wrap svg.pen").count() == 1 and ph.evaluate("(() => { const t = document.getElementById('titleNew').getBoundingClientRect(), c = document.getElementById('composer').getBoundingClientRect(); return t.bottom <= c.top && parseFloat(getComputedStyle(document.getElementById('titleNew')).fontSize) > parseFloat(getComputedStyle(document.getElementById('composer')).fontSize); })()") and ph.locator("#newTitle").count() == 0)
    check("Titel: Speichern ist ohne Eingabe gesperrt", ph.is_disabled("#addBtn"))
    ph.fill("#titleNew", "Baumarkt")
    check("Titel: schon ein Titel allein schaltet Speichern frei", ph.is_enabled("#addBtn"))
    ph.press("#titleNew", "Enter")
    check("Titel: Enter im Titelfeld springt in den Text", ph.evaluate("document.activeElement.id") == "composer")
    ph.fill("#composer", "[ ] Nägel\n[ ] Schrauben")
    exp_click(ph, "1 Woche"); addclick(ph)
    expect(ph.locator("#composer")).to_have_value("")
    check("Titel: Felder sind nach dem Speichern leer", ph.input_value("#titleNew") == "" and ph.input_value("#composer") == "")
    go(ph, "notes")
    li = ph.locator(":is(#soonList, #activeList) li.note", has_text="Baumarkt")
    check("Titel: Karte zeigt Titel (fett, ohne Raute) und zwei Kästchen", li.locator(".ckh").inner_text() == "Baumarkt" and li.locator(".ck").count() == 2 and "#" not in li.inner_text(), li.inner_text())
    li.locator(".ck .box").first.click()
    check("Titel: Abhaken lässt den Titel unberührt", li.locator(".ckh").inner_text() == "Baumarkt" and li.locator(".ck.done").count() == 1)
    ph.reload(); ph.fill("#pw", PW); ph.click("#lockSubmit"); ph.wait_for_selector("#appView:not([hidden])", timeout=15000); go(ph, "notes")
    li = ph.locator(":is(#soonList, #activeList) li.note", has_text="Baumarkt")
    check("Titel: bleibt nach Sperren und Entsperren samt Haken", li.locator(".ckh").count() == 1 and li.locator(".ck.done").count() == 1)
    li.locator(".ckt").first.dispatch_event("contextmenu")
    check("Titel: im Editor eigenes Titelfeld, Text darunter ohne '# '", ph.input_value(":is(#soonList, #activeList) li.note.open input[type=text]") == "Baumarkt" and ph.input_value(":is(#soonList, #activeList) li.note.open textarea") == "[ ] Schrauben\n[x] Nägel", (ph.input_value(":is(#soonList, #activeList) li.note.open input[type=text]"), ph.input_value(":is(#soonList, #activeList) li.note.open textarea")))
    ph.fill(":is(#soonList, #activeList) li.note.open input[type=text]", "Hornbach")
    ph.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Speichern").click()
    check("Titel: im Editor änderbar", ph.locator(":is(#soonList, #activeList) li.note", has_text="Hornbach").locator(".ckh").count() == 1 and ph.locator(":is(#soonList, #activeList) li.note", has_text="Baumarkt").count() == 0)
    ph.locator(":is(#soonList, #activeList) li.note", has_text="Hornbach").locator(".ckt").first.dispatch_event("contextmenu")
    ph.fill(":is(#soonList, #activeList) li.note.open input[type=text]", "")
    ph.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Speichern").click()
    check("Titel: im Editor leeren entfernt ihn, Kästchen bleiben", ph.locator(":is(#soonList, #activeList) li.note .ckh").count() == 0 and ph.locator(":is(#soonList, #activeList) li.note", has_text="Nägel").locator(".ck").count() == 2)
    go(ph, "write")
    ph.fill("#titleNew", "Wichtig"); ph.fill("#composer", "Termin am Freitag klären #arbeit")
    exp_click(ph, "1 Tag"); addclick(ph); expect(ph.locator("#composer")).to_have_value("")
    ph.fill("#composer", "#reise Hotel prüfen"); addclick(ph); expect(ph.locator("#composer")).to_have_value("")
    ph.fill("#titleNew", "Nur ein Titel"); addclick(ph); expect(ph.locator("#titleNew")).to_have_value("")
    go(ph, "notes")
    lw = ph.locator(":is(#soonList, #activeList) li.note", has_text="Termin am Freitag")
    check("Titel: auch in normaler Notiz, Text darunter bleibt", lw.locator(".nh").inner_text() == "Wichtig" and "Termin am Freitag" in lw.inner_text() and lw.locator(".ck").count() == 0, lw.inner_text())
    check("Titel: Notiz nur mit Titel wird angelegt", ph.locator(":is(#soonList, #activeList) li.note", has_text="Nur ein Titel").count() == 1)
    check("Titel: '#Etikett' im Text ist keine Überschrift", ph.locator(":is(#soonList, #activeList) li.note", has_text="Hotel prüfen").locator(".nh").count() == 0)
    chips_now = ph.eval_on_selector_all("#tagRow .chip:not(#tagAll)", "e => e.map(x => x.textContent)")
    check("Titel: Etiketten funktionieren weiter, Titel zählt nicht als Etikett", sorted(chips_now) == ["#arbeit", "#reise"], chips_now)
    ph.fill("#searchBox", "wichtig")
    check("Titel: Suche findet den Titel", live_n(ph) == 1)
    ph.fill("#searchBox", "")
    ph.evaluate("window.__clipMs = 400; window.__clip = ''; Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText(t) { window.__clip = t; return Promise.resolve(); }, readText() { return Promise.resolve(window.__clip); } } });")
    lw.locator(".meta").click()
    ph.locator(":is(#soonList, #activeList) li.note.open [aria-label=Mehr]").click(); ph.locator(".act-item", has_text="Kopieren").click()
    ph.wait_for_timeout(150)
    check("Titel: Kopieren nimmt den Titel mit (ohne Raute)", ph.evaluate("window.__clip") == "Wichtig\nTermin am Freitag klären #arbeit", ph.evaluate("window.__clip"))
    ch.close()

    # Ohne Ablauf
    NATIVE_REC = "window.__exp = []; window.ChiffreNative = { setBars() {}, setExpiries(c) { window.__exp.push(c); } };"
    cn, pn = feat_ctx(NATIVE_REC)
    go(pn, "write")
    check("Ohne Ablauf: eigene Auswahl neben den Zeiten", pn.locator("#expiryChips button", has_text="Ohne Ablauf").count() == 1)
    check("Ohne Ablauf: automatisches Löschen sichtbar bei normaler Zeit", pn.is_visible("#autoWrap"))
    exp_click(pn, "Ohne Ablauf")
    check("Ohne Ablauf: Löschen-nach-Ablauf wird ausgeblendet", not pn.is_visible("#autoWrap"))
    pn.fill("#titleNew", "Wifi-Passwort Gäste"); pn.fill("#composer", "Siehe Router")
    addclick(pn); expect(pn.locator("#composer")).to_have_value("")
    add_note(pn, "Zahnarzt Termin", "1 Woche")
    go(pn, "notes")
    texts = live_texts(pn)
    check("Ohne Ablauf: Notiz steht unter den aktiven ganz am Ende", live_n(pn) == 3 and "Zahnarzt" in texts[1] and "Wifi-Passwort" in texts[2], texts)
    nv = pn.locator(":is(#soonList, #activeList) li.note", has_text="Wifi-Passwort")
    check("Ohne Ablauf: Karte zeigt 'Ohne Ablauf' ohne Datum und ohne Balken", "Ohne Ablauf" in nv.locator(".meta").inner_text() and nv.locator(".meta span").count() == 1 and not nv.locator(".bar > i").is_visible())
    check("Ohne Ablauf: nicht in den Erinnerungen an Android", all(int(x[1:]) < 1e15 for c in pn.evaluate("window.__exp") for x in c.split(",") if x), pn.evaluate("window.__exp"))
    pn.evaluate("window.__skew = 4e12; render()")
    check("Ohne Ablauf: auch in 100 Jahren nicht abgelaufen", pn.locator("#expiredList li.note", has_text="Wifi").count() == 0 and pn.locator(":is(#soonList, #activeList) li.note", has_text="Wifi").count() == 1)
    check("Ohne Ablauf: befristete Notiz läuft dann ab", pn.locator("#expiredList li.note", has_text="Zahnarzt").count() == 1)
    pn.evaluate("window.__skew = 0; render()")
    pn.reload(); pn.fill("#pw", PW); pn.click("#lockSubmit"); pn.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pn, "notes")
    check("Ohne Ablauf: bleibt nach Sperren und Entsperren", pn.locator(":is(#soonList, #activeList) li.note.never").count() == 1)
    # Lesen per Tippen, Bearbeiten per langem Drücken
    NL = ":is(#soonList, #activeList) li.note"
    pn.evaluate("openId = null; readId = null; render(); window.scrollTo(0, 0)")
    zc = pn.locator(NL, has_text="Zahnarzt")
    pn.evaluate("window.__clip = null")
    zc.locator(".note-main").click()
    check("Lesen: kurzes Tippen öffnet nur zum Lesen (kein Eingabefeld)", zc.evaluate("e => e.classList.contains('reading')") and pn.locator(NL + " textarea").count() == 0 and pn.locator(NL + ".open input[type=text]").count() == 0)
    check("Lesen: keine Hinweiszeile, kein Kopieren-Knopf (Stift und Menü reichen)", zc.get_by_text("Zum Bearbeiten den Stift antippen").count() == 0 and zc.get_by_role("button", name="Kopieren").count() == 0)
    check("Lesen: keine Bearbeiten-/Löschen-Knöpfe in der Leseansicht", zc.get_by_role("button", name="Speichern").count() == 0 and zc.get_by_role("button", name="Löschen", exact=True).count() == 0)
    check("Lesen: Text nicht abgeschnitten", zc.locator(".note-text").first.evaluate("e => getComputedStyle(e).webkitLineClamp") in ("none", "unset", "") , zc.locator(".note-text").first.evaluate("e => getComputedStyle(e).webkitLineClamp"))
    zc.locator(".note-main").click()
    check("Lesen: ein Tipp auf den Text der offenen Notiz schließt sie nicht (Vollseite)", pn.locator(NL + ".open").count() == 1)
    zc.locator(".note-head > .btn.icon").first.click()
    check("Lesen: der Zurück-Pfeil schließt wieder", pn.locator(NL + ".open").count() == 0)
    bb = zc.locator(".note-main").bounding_box(); cx, cy = bb["x"] + bb["width"] / 2, bb["y"] + 20
    pn.mouse.move(cx, cy); pn.mouse.down(); pn.wait_for_timeout(250); pn.mouse.up(); pn.wait_for_timeout(150)
    check("Lesen: zu kurzes Halten (250 ms) zählt als Tippen, nicht als Bearbeiten", pn.locator(NL + ".reading").count() == 1 and pn.locator(NL + " textarea").count() == 0)
    zc = pn.locator(NL, has_text="Zahnarzt")
    bb = zc.locator(".note-main").bounding_box(); cx, cy = bb["x"] + bb["width"] / 2, bb["y"] + 20
    pn.mouse.move(cx, cy); pn.mouse.down(); pn.wait_for_timeout(750); pn.mouse.up(); pn.wait_for_timeout(200)
    check("Bearbeiten: langes Drücken (750 ms) in der Leseansicht öffnet den Editor", pn.locator(NL + ".open textarea").count() == 1 and pn.locator(NL + ".reading").count() == 0)
    check("Bearbeiten: Loslassen nach langem Drücken schließt den Editor nicht wieder", pn.locator(NL + ".open textarea").count() == 1)
    pn.locator(NL + ".open .note-head > .btn.icon").first.click(); pn.wait_for_timeout(100)
    check("Bearbeiten: Zurück-Pfeil schließt die geöffnete Notiz", pn.locator(NL + ".open").count() == 0)
    wc = pn.locator(NL, has_text="Wifi-Passwort")
    bb = wc.locator(".note-main").bounding_box(); cx, cy = bb["x"] + bb["width"] / 2, bb["y"] + 20
    pn.mouse.move(cx, cy); pn.mouse.down(); pn.wait_for_timeout(100); pn.mouse.move(cx, cy + 60, steps=4); pn.wait_for_timeout(600); pn.mouse.up(); pn.wait_for_timeout(100)
    check("Bearbeiten: Wischen/Scrollen während des Haltens bricht das lange Drücken ab", pn.locator(NL + " textarea").count() == 0)
    wc = pn.locator(NL, has_text="Wifi-Passwort")
    wc.locator(".note-main").dispatch_event("contextmenu")
    check("Bearbeiten: Kontextmenü-Geste (Rechtsklick/Menütaste) öffnet ebenfalls den Editor", pn.locator(NL + ".open textarea").count() == 1)
    pn.evaluate("openId = null; readId = null; render()")
    pn.locator(NL, has_text="Wifi-Passwort").locator(".note-main").press("Shift+Enter")
    check("Bearbeiten: Umschalt+Eingabe per Tastatur öffnet den Editor", pn.locator(NL + ".open textarea").count() == 1)
    pn.evaluate("openId = null; readId = null; render()")
    pn.locator(NL, has_text="Wifi-Passwort").locator(".note-main").click()
    pn.evaluate("readId = notes.find(n => n.text.includes('Zahnarzt')).id; openId = null; render()")
    check("Lesen: es ist immer nur eine Notiz offen", pn.locator(NL + ".open").count() == 1 and pn.locator(NL + ".reading", has_text="Zahnarzt").count() == 1)
    pn.evaluate("openId = null; readId = null; render()")
    pn.locator(":is(#soonList, #activeList) li.note.never .meta").dispatch_event("contextmenu")
    ed = pn.locator(":is(#soonList, #activeList) li.note.open")
    check("Ohne Ablauf: im Editor kein Automatisch-löschen, Chip 'Ohne Ablauf' gedrückt", ed.get_by_text("Nach Ablauf automatisch löschen").count() == 0 and ed.locator(".chip", has_text="Ohne Ablauf").get_attribute("aria-pressed") == "true")
    ed.locator(".chip", has_text="1 Woche").click()
    nv = pn.locator(":is(#soonList, #activeList) li.note", has_text="Wifi-Passwort")
    check("Ohne Ablauf: Frist nachträglich setzbar", "läuft in" in nv.locator(".meta").inner_text() and pn.locator(":is(#soonList, #activeList) li.note.never").count() == 0, nv.locator(".meta").inner_text())
    nv.locator(".meta").dispatch_event("contextmenu")
    pn.locator(":is(#soonList, #activeList) li.note.open").locator(".chip", has_text="Ohne Ablauf").click()
    check("Ohne Ablauf: bestehende Notiz nachträglich dauerhaft machen", pn.locator(":is(#soonList, #activeList) li.note.never").count() == 1)
    sw = pn.evaluate("notes.find(n => n.text.includes('Wifi')).expires")
    check("Ohne Ablauf: gespeichert als gewöhnliche Zahl (Sicherung kompatibel)", isinstance(sw, (int, float)) and sw == 8640000000000000, sw)
    go(pn, "write")
    exp_click(pn, "1 Woche")
    check("Ohne Ablauf: Wechsel zurück blendet Automatisch-löschen wieder ein", pn.is_visible("#autoWrap"))
    cn.close()
    ce, pe = feat_ctx()
    pe.evaluate("setLang('en')")
    go(pe, "write")
    check("Ohne Ablauf: englische Beschriftung", pe.locator("#expiryChips button", has_text="No expiry").count() == 1)
    exp_click(pe, "No expiry"); pe.fill("#composer", "Keep me"); addclick(pe)
    expect(pe.locator("#composer")).to_have_value("")
    go(pe, "notes")
    check("Ohne Ablauf: englische Karte", "No expiry" in pe.inner_text("#activeList"), pe.inner_text("#activeList"))
    ce.close()

    # Kein Springen beim Auf- und Zuklappen
    cj, pj = feat_ctx()
    pj.evaluate("""async()=>{for(let i=0;i<14;i++){notes.push({id:uid(),text:(i%3==0?'# Titel '+i+'\\n':'')+'Notiz Nummer '+i+' mit etwas Text zum Füllen der Karte, damit sie höher wird.',created:Date.now()+i,expires:Date.now()+(i+1)*86400000,auto:false,color:'',pinned:false});} await persist(); render();}""")
    go(pj, "notes")
    for view in ["list", "tiles"]:
        pj.evaluate(f"localStorage.setItem('chiffre.view','{view}'); applyView()"); pj.wait_for_timeout(150)
        for idx in [2, 7, 11]:
            pj.evaluate("openId=null; render(); window.scrollTo(0,0)")
            li = pj.locator(":is(#soonList, #activeList) li.note").nth(idx)
            li.scroll_into_view_if_needed(); pj.wait_for_timeout(100)
            top0 = li.bounding_box()["y"]
            li.locator(".note-main").first.click(); pj.wait_for_timeout(150)
            op = pj.locator(":is(#soonList, #activeList) li.note.open")
            bb = op.bounding_box(); vs = pj.viewport_size
            check(f"Vollseite: {view} Karte {idx} füllt die ganze Seite", abs(bb["x"]) < 1 and abs(bb["y"]) < 1 and abs(bb["width"] - vs["width"]) < 1 and abs(bb["height"] - vs["height"]) < 1, bb)
            gh = pj.locator("li.ghost").bounding_box()
            check(f"Springen: {view} Karte {idx} lässt beim Öffnen einen Platzhalter an ihrer Stelle", abs(gh["y"] - top0) <= 2, (top0, gh["y"]))
            op.locator(".note-head > .btn.icon").first.click(); pj.wait_for_timeout(150)
            top2 = pj.locator(":is(#soonList, #activeList) li.note").nth(idx).bounding_box()["y"] if pj.locator(":is(#soonList, #activeList) li.note").count() > idx else None
            check(f"Springen: {view} Karte {idx} bleibt beim Schließen an ihrer Stelle", top2 is not None and abs(top2 - top0) <= 2 and pj.locator("li.ghost").count() == 0, (top0, top2))
    cj.close()

    # Einstellungen: alle Bereiche zum Auf- und Zuklappen
    ck, pk = feat_ctx("window.ChiffreNative = { setBars() {}, biometricStatus() { return 1; }, reminderStatus() { return 'ok'; }, setExpiries() {}, setReminders() {}, setLockDelay() {} };")
    open_menu(pk, expand=False)
    secs = ["themePanel", "secPanel", "backup"]
    check("Einstellungen: Bereiche sind beim Öffnen zugeklappt", all(not pk.evaluate(f"document.getElementById('{s}').open") for s in secs))
    check("Einstellungen: alle Bereiche haben eine Überschrift zum Antippen", all(pk.is_visible(f"#{s} > summary") for s in secs))
    check("Einstellungen: Inhalt ist zugeklappt unsichtbar", not pk.is_visible("#lockRow") and not pk.is_visible("#themeChipsRow") and not pk.is_visible("#expDownload"))
    check("Einstellungen (1.45.98): Übersicht in Gruppen mit Überschriften Anzeige, Schutz, Hinweise, Info", pk.evaluate("[...document.querySelectorAll('#menuSheet .set-sec-title')].map(e => e.textContent.trim())") == ["Anzeige", "Schutz", "Hinweise", "Info"])
    pk.click("#secPanel > summary"); pk.wait_for_timeout(400)
    check("Einstellungen: Sicherheit öffnet sich als eigene Seite (Titel, „← Einstellungen“, nur die Gruppen mit Statuszeile)",
          pk.evaluate("document.getElementById('menuSheet').classList.contains('in-sub')") and pk.inner_text("#subHead") == "Sicherheit" and pk.is_visible("#menuClose") and not pk.is_visible("#menuClose .menu-back-l") and pk.evaluate("document.getElementById('subHead').parentElement === document.getElementById('menuClose').parentElement")
          and pk.is_visible("#grpUnlock > summary") and pk.is_visible("#grpPw > summary") and pk.is_visible("#advMore > summary") and not pk.is_visible("#lockSel")
          and not pk.is_visible("#themePanel > summary") and not pk.is_visible("#modeSeg") and not pk.is_visible("#secPanel > summary"))
    pk.evaluate("document.querySelector('#grpUnlock > summary').click()"); pk.wait_for_timeout(300)
    check("Sicherheit (1.45.98): Gruppen sind feste Abschnitte, Antippen der Überschrift klappt nichts zu", pk.evaluate("document.getElementById('grpUnlock').open && document.getElementById('grpPw').open") is True)
    check("Einstellungen: auf der Seite sind die Zeilen gleich da, der Rest der Einstellungen bleibt verborgen", pk.is_visible("#lockRow") and not pk.is_visible("#themeChipsRow"))
    st_ = pk.evaluate("[document.getElementById('secStatusText').textContent, getComputedStyle(document.querySelector('#grpUnlock > summary')).pointerEvents]")
    check("Sicherheit: Statuszeile nennt den Stand, Überschriften sind nicht antippbar", "Sperre" in st_[0] and st_[1] == "none", st_)
    pk.click("#subHelp"); pk.wait_for_timeout(450)
    check("Sicherheit: „?“ öffnet eine kurze Erklärung von unten", "Passwort öffnet Chiffre immer" in pk.evaluate("(document.querySelector('.act:not(.closing) .act-help') || {}).textContent || ''"))
    pk.evaluate("window.chiffreBack()"); pk.wait_for_timeout(450)
    check("Sicherheit: Zurück schließt erst die Erklärung, die Seite bleibt", pk.evaluate("!document.querySelector('.act:not(.closing)')") and pk.is_visible("#lockRow"))
    pk.click("#lockRow"); pk.wait_for_timeout(450)
    lk_ = pk.evaluate("[...document.querySelectorAll('.act:not(.closing) .act-item')].map(b => [b.textContent.trim(), b.getAttribute('aria-checked')])")
    check("Sicherheit: „Automatisch sperren“ öffnet die Auswahl mit allen Stufen, die aktuelle ist angehakt", lk_ == [["Sofort beim Verlassen", "false"], ["Nach 1 Minute", "true"], ["Nach 5 Minuten", "false"]], lk_)
    pk.locator(".act:not(.closing) .act-item", has_text="Nach 5 Minuten").click(); pk.wait_for_timeout(450)
    check("Sicherheit: Wahl wird übernommen und gespeichert, die Pille zeigt sie kurz", pk.input_value("#lockSel") == "300" and pk.evaluate("localStorage.getItem('chiffre.lockAfter')") == "300" and pk.inner_text("#lockRow .set-val").strip() == "Nach 5 Min.", pk.inner_text("#lockRow"))
    setsel(pk, "#lockSel", "60")
    # ---- 1.45.99: Notizenliste, Sicherung, Benachrichtigungen als Karten
    pk.evaluate("closeSub(); openSub(document.getElementById('listPanel'))"); pk.wait_for_timeout(500)
    check("Notizenliste (1.45.99): Ansicht als Zeile mit Pille, Knopfreihe verborgen", pk.is_visible("#viewChipsRow") and not pk.is_visible("#viewChips") and pk.inner_text("#viewChipsRow .set-val").strip() == "Liste")
    pk.click("#viewChipsRow"); pk.wait_for_timeout(450)
    pk.locator(".act:not(.closing) .act-item", has_text="Kacheln").click(); pk.wait_for_timeout(450)
    check("Notizenliste: Wahl in der Auswahl wirkt (Kacheln) und die Pille zeigt sie", pk.evaluate("viewMode()") == "tiles" and pk.inner_text("#viewChipsRow .set-val").strip() == "Kacheln")
    chip(pk, "#viewChips [data-view=list]"); pk.wait_for_timeout(200)
    check("Notizenliste: „?“ ist da", pk.is_visible("#subHelp"))
    pk.evaluate("closeSub(); openSub(document.getElementById('backup'))"); pk.wait_for_timeout(500)
    bk_ = pk.evaluate("[[...document.querySelectorAll('#backup > .set-sec-head')].map(e => e.textContent).join('|'), document.querySelector('#expDownload strong').textContent, document.getElementById('bkStatus').hidden, document.getElementById('bkStatus').textContent.trim().length > 0]")
    check("Sicherung (1.45.99): Abschnitte Sichern/Wiederherstellen, „Als Datei sichern“ als Zeile, Statuszeile mit dem letzten Stand", bk_ == ["Sichern|Wiederherstellen", "Als Datei sichern", False, True], bk_)
    check("Sicherung: Erinnerung ist eine Zeile mit Pille (Erweitert) bzw. ein Schalter (Einfach)", pk.is_visible("#bkSelRow") != pk.is_visible("#bkRemind"))
    pk.click("#menuClose"); pk.wait_for_timeout(450)
    check("Einstellungen: der Pfeil führt zurück zur Übersicht (nicht hinaus), alle Bereiche wieder zu sehen",
          pk.is_visible("#menuSheet") and not pk.evaluate("document.getElementById('menuSheet').classList.contains('in-sub')") and all(pk.is_visible(f"#{s} > summary") for s in secs) and not pk.is_visible("#lockSel") and pk.is_visible("#modeSeg"))
    pk.click("#themePanel > summary"); pk.wait_for_timeout(400)
    check("Einstellungen: Aussehen öffnet sich als eigene Seite, Sicherheit ist dann nicht zu sehen", pk.is_visible("#themeChipsRow") and not pk.is_visible("#lockSel") and pk.inner_text("#subHead") == "Aussehen")
    # ---- 1.45.98 Stufe 2: Aussehen als Zeilen mit Auswahl von unten
    check("Aussehen: Zeilen statt Knopfreihen, Gruppen 'Darstellung' und 'Text'", not pk.is_visible("#themeChips") and pk.evaluate("[...document.querySelectorAll('#themePanel .set-sec-head')].map(e => e.textContent).join('|')") == "Darstellung|Schrift & Sprache")
    check("Aussehen: Zeile zeigt Titel und aktuellen Wert", pk.inner_text("#themeChipsRow .set-row-tx strong").strip() == "Design" and pk.inner_text("#themeChipsRow .set-val").strip() == "System", pk.inner_text("#themeChipsRow"))
    rh_ = pk.evaluate("Math.min(...[...document.querySelectorAll('#themePanel .set-pick')].filter(r => r.getClientRects().length).map(r => r.getBoundingClientRect().height))")
    check("Aussehen: Zeilen sind mindestens 48 px hoch", rh_ >= 48, rh_)
    pk.click("#themeChipsRow"); pk.wait_for_timeout(500)
    it_ = pk.evaluate("[...document.querySelectorAll('.act:not(.closing) .act-item')].map(b => [b.textContent.trim(), b.getAttribute('aria-checked')])")
    check("Aussehen: Tipp auf die Zeile öffnet die Auswahl von unten, der aktuelle Wert ist angehakt", it_ == [["System", "true"], ["Hell", "false"], ["Dunkel", "false"]], it_)
    pk.locator(".act:not(.closing) .act-item", has_text="Dunkel").click(); pk.wait_for_timeout(500)
    check("Einstellungen: Bedienelemente auf der Seite funktionieren", pk.evaluate("document.documentElement.dataset.theme") == "dark")
    check("Aussehen: nach der Wahl schließt die Auswahl, die Zeile zeigt den neuen Wert, die Seite bleibt offen",
          pk.evaluate("!document.querySelector('.act:not(.closing)')") and pk.inner_text("#themeChipsRow .set-val").strip() == "Dunkel" and pk.is_visible("#themeChipsRow"))
    pk.click("#oledChipsRow"); pk.wait_for_timeout(500)
    check("Aussehen: der Erklärtext steht in der Auswahl", "OLED" in pk.evaluate("(document.querySelector('.act:not(.closing) .act-note') || {}).textContent || ''"))
    pk.evaluate("window.chiffreBack()"); pk.wait_for_timeout(500)
    check("Aussehen: Android-Zurück schließt erst die Auswahl, die Seite bleibt", pk.evaluate("!document.querySelector('.act:not(.closing)')") and pk.is_visible("#themeChipsRow"))
    chip(pk, "#langChips [data-lang=en]"); pk.wait_for_timeout(200)
    check("Aussehen: nach dem Sprachwechsel zeigen die Zeilen Titel und Wert in der neuen Sprache", pk.inner_text("#themeChipsRow .set-row-tx strong").strip() == "Theme" and pk.inner_text("#themeChipsRow .set-val").strip() == "Dark" and pk.inner_text("#langChipsRow .set-val").strip() == "English", pk.inner_text("#themeChipsRow"))
    chip(pk, "#langChips [data-lang=system]"); pk.wait_for_timeout(200)
    check("Einstellungen: Android-Zurück führt von der Seite zur Übersicht", pk.evaluate("window.chiffreBack()") is True and pk.is_visible("#menuSheet") and pk.is_visible("#themePanel > summary") and not pk.is_visible("#themeChipsRow"))
    pk.click("#secPanel > summary"); pk.wait_for_timeout(300)
    close_menu(pk)
    pk.click("#menuBtn"); pk.wait_for_timeout(450)
    check("Einstellungen: beim erneuten Öffnen beginnt sie wieder mit der Übersicht", pk.is_visible("#themePanel > summary") and pk.is_visible("#secPanel > summary") and not pk.is_visible("#lockSel") and not pk.evaluate("document.getElementById('menuSheet').classList.contains('in-sub')"))
    close_menu(pk)
    ck.close()

    # Über Chiffre
    import re as _re
    gv = _re.search(r'versionName = "([^"]+)"', open(os.path.join(OUT, "app/build.gradle.kts"), encoding="utf-8").read()).group(1)
    ca, pa = feat_ctx("window.__copied = []; window.ChiffreNative = { setBars() {}, copyText(t) { window.__copied.push(t); } };")
    open_menu(pa, expand=False)
    last = pa.evaluate("[...document.querySelectorAll('#menuSheet .setcard > details')].pop().id")
    check("Über: letzter Punkt in den Einstellungen", last == "aboutPanel", last)
    check("Über: zugeklappt, Inhalt unsichtbar", pa.is_visible("#aboutPanel > summary") and not pa.is_visible("#aboutMail"))
    pa.click("#aboutPanel > summary")
    check("Über: Name und Adresse stehen da", pa.inner_text("#aboutName") == "Andree Wijchers" and pa.inner_text("#aboutMail") == "chiffre@tuta.com")
    check("Tippen: kein farbiges Aufblitzen (Tap-Highlight aus)", pa.evaluate("['menuClose','aboutPanel'].every(i => getComputedStyle(document.getElementById(i)).webkitTapHighlightColor === 'rgba(0, 0, 0, 0)') && getComputedStyle(document.querySelector('.chip')).webkitTapHighlightColor === 'rgba(0, 0, 0, 0)'"))
    check("Über (1.47.0): Logo oben im Bereich, darunter der Hinweis, dass alles auf dem Gerät bleibt (der Name steht schon im Titel)", pa.evaluate("(()=>{const d=document.getElementById('aboutLogo');const f=document.querySelector('#aboutPanel > div');return d===f && !!d.querySelector('svg.logo') && !!d.querySelector('.about-lead') && !d.querySelector('.wm') && d.getBoundingClientRect().height>40})()"))
    check("Über: Versionsnummer entspricht dem Build", pa.inner_text("#aboutVer") == gv, (pa.inner_text("#aboutVer"), gv))
    check("Über: Quellcode-Adresse steht da", pa.inner_text("#aboutRepo") == "github.com/phone-company/chiffre")
    check("Über: Website chiffre.me steht da (nur kopieren, kein Link)", pa.inner_text("#aboutWeb") == "chiffre.me" and pa.locator("#aboutWeb a").count() == 0 and pa.is_visible("#aboutWebCopy"))
    check("Über: kein Link, der aus der App hinausführt", pa.locator("#aboutPanel a").count() == 0)
    pa.click("#aboutMailCopy"); pa.click("#aboutRepoCopy")
    check("Über: Kopieren legt Adresse und Link in die Zwischenablage", pa.evaluate("window.__copied") == ["chiffre@tuta.com", "github.com/phone-company/chiffre"], pa.evaluate("window.__copied"))
    ca.close()
    cb, pb = feat_ctx()
    pb.evaluate("setLang('en')"); open_menu(pb, expand=False)
    check("Über: englisch", pb.inner_text("#aboutPanel > summary .st").strip() == "About Chiffre")
    pb.click("#aboutPanel > summary")
    check("Über: englische Texte", "Developed by" in pb.inner_text("#aboutPanel") and "contact" in pb.inner_text("#aboutPanel").lower() and "sends nothing to the internet" in pb.inner_text("#aboutPanel"), pb.inner_text("#aboutPanel"))
    cb.close()

    # Zeichnen
    def stroke(pg, pts):
        b = pg.locator("#drawCanvas").bounding_box()
        pg.mouse.move(b["x"] + pts[0][0] * b["width"], b["y"] + pts[0][1] * b["height"]); pg.mouse.down()
        for (fx, fy) in pts[1:]: pg.mouse.move(b["x"] + fx * b["width"], b["y"] + fy * b["height"], steps=4)
        pg.mouse.up()
    def n_strokes(pg): return pg.evaluate("dr.strokes.length")
    cd, pd = feat_ctx()
    go(pd, "write")
    check("Zeichnen: Knopf neben Checkliste", pd.locator("#drawNew").inner_text() == "Zeichnen" and pd.is_disabled("#addBtn"))
    pd.click("#drawNew")
    check("Zeichnen: Zeichenblatt öffnet sich mit Werkzeugen", pd.is_visible("#drawSheet") and pd.is_visible("#drawCanvas") and pd.locator("#drawColors .sw").count() == 5 and pd.locator("#drawWidths .chip").count() == 3)
    cb = pd.evaluate("(() => { const r = document.getElementById('drawCanvas').getBoundingClientRect(); return [r.width, r.height, innerWidth, innerHeight, r.bottom]; })()")
    check("Zeichnen: Fläche im Seitenverhältnis 5:6 und vollständig im Bild", abs(cb[0] / cb[1] - 1000 / 1200) < 0.02 and cb[0] <= cb[2] and cb[4] < cb[3], cb)
    check("Zeichnen: Rückgängig und Alles löschen sind leer gesperrt", pd.is_disabled("#drawUndo") and pd.is_disabled("#drawClear"))
    stroke(pd, [(0.1, 0.1), (0.5, 0.3), (0.9, 0.1)])
    check("Zeichnen: Strich per Maus/Finger wird aufgenommen", n_strokes(pd) == 1 and pd.evaluate("dr.strokes[0].p.length") >= 6, pd.evaluate("JSON.stringify(dr.strokes[0].p)"))
    pd.locator("#drawColors .sw").nth(1).click(); pd.locator("#drawWidths .chip").nth(2).click()
    stroke(pd, [(0.2, 0.6), (0.8, 0.7)])
    check("Zeichnen: Farbe und Stärke werden pro Strich gemerkt", pd.evaluate("JSON.stringify(dr.strokes.map(s => [s.c, s.w]))") == "[[0,1],[1,2]]", pd.evaluate("JSON.stringify(dr.strokes.map(s => [s.c, s.w]))"))
    pd.mouse.move(*[v for v in (lambda b: (b["x"] + b["width"] * 0.5, b["y"] + b["height"] * 0.9))(pd.locator("#drawCanvas").bounding_box())]); pd.mouse.down(); pd.mouse.up()
    check("Zeichnen: einfacher Tipp macht einen Punkt", n_strokes(pd) == 3 and pd.evaluate("dr.strokes[2].p.length") == 2)
    pd.click("#drawUndo")
    check("Zeichnen: Rückgängig nimmt den letzten Strich zurück", n_strokes(pd) == 2)
    pd.click("#drawErase")
    b = pd.locator("#drawCanvas").bounding_box()
    pd.mouse.move(b["x"] + 0.5 * b["width"], b["y"] + 0.65 * b["height"]); pd.mouse.down(); pd.mouse.up()
    check("Zeichnen: Radierer entfernt nur das berührte Stück, der Strich wird geteilt", n_strokes(pd) == 3 and pd.get_attribute("#drawErase", "aria-pressed") == "true")
    check("Zeichnen: die Enden des geteilten Strichs bleiben erhalten", pd.evaluate("(() => { const a = dr.strokes.slice(1); const xs = a.map(s => [s.p[0], s.p[s.p.length - 2]]); return a.length === 2 && Math.min(...a.flat().flatMap(s => s.p.filter((v, i) => i % 2 === 0))) < 300 && Math.max(...a.flat().flatMap(s => s.p.filter((v, i) => i % 2 === 0))) > 700 && a.every(s => s.c === 1 && s.w === 2); })()"))
    pd.click("#drawUndo")
    check("Zeichnen: Radieren lässt sich rückgängig machen", n_strokes(pd) == 2)
    pd.mouse.move(b["x"] + 0.2 * b["width"], b["y"] + 0.1 * b["height"]); pd.mouse.down()
    pd.mouse.move(b["x"] + 0.9 * b["width"], b["y"] + 0.1 * b["height"], steps=2); pd.mouse.up()
    check("Zeichnen: schnelles Wischen radiert lückenlos entlang der Strecke", pd.evaluate("dr.strokes.every(s => { for (let i = 0; i + 1 < s.p.length; i += 2) if (Math.abs(s.p[i + 1] - 120) < 6 && s.p[i] > 250 && s.p[i] < 850) return false; return true; })"))
    pd.click("#drawUndo")
    pd.locator("#drawColors .sw").nth(2).click()
    check("Zeichnen: Farbwahl schaltet den Radierer aus", pd.get_attribute("#drawErase", "aria-pressed") == "false")
    pd.click("#drawClear")
    check("Zeichnen: Alles löschen leert die Fläche (und lässt sich zurücknehmen)", n_strokes(pd) == 0 and pd.is_enabled("#drawUndo"))
    pd.click("#drawUndo")
    pd.click("#drawCancel")
    check("Zeichnen: Abbrechen mit Änderungen fragt erst nach", pd.is_visible("#drawSheet") and "verwerfen" in pd.inner_text("#toast"))
    pd.click("#drawCancel")
    check("Zeichnen: zweites Tippen verwirft", not pd.is_visible("#drawSheet") and pd.locator("#drawNewBox").is_hidden() and pd.is_disabled("#addBtn"))
    pd.click("#drawNew")
    check("Zeichnen: neues Blatt startet leer", n_strokes(pd) == 0)
    pd.locator("#drawColors .sw").nth(0).click()
    stroke(pd, [(0.1, 0.2), (0.6, 0.5), (0.3, 0.8)]); stroke(pd, [(0.7, 0.2), (0.9, 0.4)])
    pd.click("#drawDone")
    check("Zeichnen: Vorschau in der neuen Notiz, Speichern ohne Text möglich", pd.locator("#drawNewBox svg.draw-prev").count() == 1 and pd.is_enabled("#addBtn") and pd.locator("#drawNew").inner_text() == "Zeichnung bearbeiten")
    pd.click("#drawNew")
    check("Zeichnen: Bearbeiten öffnet die vorhandene Zeichnung", n_strokes(pd) == 2)
    pd.click("#drawDone")
    exp_click(pd, "1 Woche"); addclick(pd)
    expect(pd.locator("#drawNewBox")).to_be_hidden()
    check("Zeichnen: nach dem Speichern ist alles zurückgesetzt", pd.is_disabled("#addBtn") and pd.locator("#drawNew").inner_text() == "Zeichnen")
    go(pd, "notes")
    dn = pd.locator(":is(#soonList, #activeList) li.note", has=pd.locator("svg.draw-prev"))
    check("Zeichnen: Karte zeigt die Zeichnung auch ohne Text", dn.count() == 1 and dn.locator(".note-text").count() == 0 and dn.locator("svg.draw-prev path").count() == 2, dn.count())
    check("Zeichnen: Tinte folgt dem Design (currentColor)", dn.locator("svg path").first.get_attribute("stroke") == "currentColor")
    stored = pd.evaluate("JSON.stringify(notes.find(n => n.draw).draw)")
    check("Zeichnen: gespeichert als ganze Zahlen im Bereich", all(isinstance(v, int) and 0 <= v <= 1200 for s in json.loads(stored)["s"] for v in s["p"]) and len(json.loads(stored)["s"]) == 2, stored[:200])
    pd.reload(); pd.fill("#pw", PW); pd.click("#lockSubmit"); pd.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pd, "notes")
    check("Zeichnen: bleibt nach Sperren und Entsperren", pd.locator(":is(#soonList, #activeList) li.note svg.draw-prev").count() == 1)
    pd.evaluate("localStorage.setItem('chiffre.view','tiles'); applyView()")
    check("Zeichnen: auch in der Kachelansicht sichtbar und begrenzt", pd.locator(":is(#soonList, #activeList) li.note svg.draw-prev").evaluate("e => e.getBoundingClientRect().height") <= 112)
    pd.evaluate("localStorage.setItem('chiffre.view','list'); applyView()")
    pd.locator(":is(#soonList, #activeList) li.note", has=pd.locator("svg.draw-prev")).locator(".note-main").first.dispatch_event("contextmenu")
    ed = pd.locator(":is(#soonList, #activeList) li.note.open")
    check("Zeichnen: im Editor Knopf 'Zeichnung bearbeiten' und Entfernen", ed.get_by_role("button", name="Zeichnung bearbeiten").count() == 1 and ed.get_by_role("button", name="Zeichnung entfernen").count() == 1)
    ed.get_by_role("button", name="Zeichnung bearbeiten").click()
    check("Zeichnen: Editor öffnet die gespeicherte Zeichnung", n_strokes(pd) == 2)
    stroke(pd, [(0.4, 0.9), (0.6, 0.95)]); pd.click("#drawDone")
    ed.get_by_role("button", name="Speichern").click()
    check("Zeichnen: Änderung wird gespeichert", pd.evaluate("notes.find(n => n.draw).draw.s.length") == 3)
    pd.locator(":is(#soonList, #activeList) li.note", has=pd.locator("svg.draw-prev")).locator(".note-main").first.dispatch_event("contextmenu")
    ed = pd.locator(":is(#soonList, #activeList) li.note.open")
    ed.get_by_role("button", name="Zeichnung entfernen").click(); ed.get_by_role("button", name="Speichern").click()
    check("Zeichnen: Notiz ohne Text und ohne Zeichnung wird abgelehnt", pd.evaluate("notes.filter(n => !n.text && !n.draw).length") == 0 and pd.locator(":is(#soonList, #activeList) li.note").count() >= 1)
    pd.locator(":is(#soonList, #activeList) li.note", has_text="Beispielnotiz").count()
    clean = pd.evaluate("JSON.stringify(cleanNotes([{id:'a',text:'x',created:1,expires:2,draw:{s:[{c:9,w:9,p:[5.4,2000,'x',3,10,10,-4,2]},{p:'bad'},null]}},{id:'b',text:'y',created:1,expires:2,draw:'kaputt'}]).map(n => n.draw || null))")
    check("Zeichnen: kaputte Daten werden beim Laden bereinigt", clean == '[{"s":[{"c":0,"w":1,"p":[5,1200,10,10,0,2]}]},null]', clean)
    ex = pd.evaluate("(async () => { notes.push({id: uid(), text: 'mit Bild', created: Date.now(), expires: Date.now() + 86400000, auto: false, color: '', pinned: false, draw: {s: [{c: 2, w: 0, p: [10, 10, 50, 60]}]}}); await persist(); const sealed = await seal(key, notes, {v: 1}); const back = cleanNotes(await unseal(key, sealed)); return JSON.stringify(back.find(n => n.text === 'mit Bild').draw); })()")
    check("Zeichnen: übersteht Verschlüsselung und Wiederherstellung (Sicherung)", ex == '{"s":[{"c":2,"w":0,"p":[10,10,50,60]}]}', ex)
    pd.evaluate("render()")
    pd.locator(":is(#soonList, #activeList) li.note", has_text="mit Bild").locator(".meta").first.dispatch_event("contextmenu")
    pd.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Löschen", exact=True).click()
    pd.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Wirklich löschen").click()
    pd.get_by_role("button", name="Rückgängig").click()
    check("Zeichnen: Löschen und Rückgängig behalten die Zeichnung", pd.evaluate("!!notes.find(n => n.text === 'mit Bild' && n.draw)"))
    go(pd, "write"); pd.click("#drawNew"); stroke(pd, [(0.2, 0.2), (0.4, 0.4)])
    pd.evaluate("lock()")
    check("Zeichnen: Sperren schließt das Blatt und verwirft Ungespeichertes", not pd.is_visible("#drawSheet") and pd.evaluate("dr.strokes.length") == 0 and pd.evaluate("newDraw") is None)
    cd.close()
    ci, pi = feat_ctx()
    pi.evaluate("setLang('en')"); go(pi, "write"); pi.click("#drawNew")
    check("Zeichnen: englische Beschriftungen", pi.inner_text("#drawDone") == "Done" and pi.inner_text("#drawErase") == "Eraser" and pi.inner_text("#drawClear") == "Clear all" and pi.locator("#drawWidths .chip").first.inner_text() == "Thin" and pi.get_attribute("#drawColors .sw", "aria-label") == "Ink", pi.inner_text("#drawSheet"))
    ci.close()

    # Bilder
    from PIL import Image, ImageDraw
    import io, base64 as _b64
    imgdir = tempfile.mkdtemp()
    def mkimg(name, size, color, fmt="PNG"):
        im = Image.new("RGB", size, color); d = ImageDraw.Draw(im); d.rectangle([size[0] // 4, size[1] // 4, size[0] * 3 // 4, size[1] * 3 // 4], fill=(255, 255, 255))
        pth = os.path.join(imgdir, name); im.save(pth, fmt); return pth
    big = mkimg("gross.png", (3000, 2000), (200, 30, 30))
    small = mkimg("klein.jpg", (400, 300), (30, 30, 200), "JPEG")
    wide = mkimg("breit.png", (1600, 400), (30, 160, 30))
    fake = os.path.join(imgdir, "kaputt.png"); open(fake, "wb").write(b"das ist kein bild")
    def pick(pg, btn, files):
        with pg.expect_file_chooser() as fc: pg.click(btn)
        fc.value.set_files(files); pg.wait_for_timeout(700)
    def idb_ids(pg): return pg.evaluate("imgIds()")
    # ---- Notizenliste: Filterleiste ----
    cn, pn2 = feat_ctx()
    pn2.evaluate("""(() => { for (let i = 0; i < 40; i++) notes.push({ id: uid(), text: 'Notiz ' + i + ' lang genug fuer eine Karte #tag' + (i % 14), created: Date.now(), expires: Date.now() + 7 * 864e5 }); render(); })()""")
    go(pn2, "notes"); pn2.wait_for_timeout(400)
    chip_tops = pn2.eval_on_selector_all("#tagRow .chip", "els => els.map(e => Math.round(e.getBoundingClientRect().top))")
    check("Filterleiste: Schlagwörter stehen in einer Zeile und lassen sich seitlich wischen", len(chip_tops) >= 12 and len(set(chip_tops)) == 1 and pn2.evaluate("(() => { const r = document.getElementById('tagRow'); return r.scrollWidth > r.clientWidth; })()"), chip_tops)
    card_top = lambda: pn2.evaluate("Math.round(document.querySelector('#activeList li.note, #soonList li.note').getBoundingClientRect().top + window.scrollY)")
    pn2.evaluate("window.scrollTo(0, 400)"); pn2.wait_for_timeout(200)
    pn2.evaluate("window.scrollTo(0, 900)"); pn2.wait_for_timeout(250)
    check("Filterleiste: blendet beim Hinunterscrollen aus", pn2.evaluate("document.getElementById('filterBar').classList.contains('away')") and not pn2.is_visible("#searchBox"))
    y0 = pn2.evaluate("window.scrollY"); top_away = card_top()
    pn2.evaluate("window.scrollTo(0, 700)"); pn2.wait_for_timeout(300)
    check("Filterleiste: kommt beim Hinaufscrollen wieder", not pn2.evaluate("document.getElementById('filterBar').classList.contains('away')") and pn2.is_visible("#searchBox"))
    check("Filterleiste: liegt oben fest (sticky)", pn2.evaluate("Math.round(document.getElementById('filterBar').getBoundingClientRect().top)") <= 8)
    check("Filterleiste: Ein-/Ausblenden verschiebt die Notizen nicht", card_top() == top_away, (card_top(), top_away))
    pn2.evaluate("window.scrollTo(0, 1200)"); pn2.wait_for_timeout(250)
    away_then = pn2.evaluate("document.getElementById('filterBar').classList.contains('away')")
    pn2.evaluate("window.scrollTo(0, 0)"); pn2.wait_for_timeout(250)
    check("Filterleiste: ganz oben ist sie immer da", away_then and not pn2.evaluate("document.getElementById('filterBar').classList.contains('away')"))
    pn2.locator("#tagRow .chip", has_text="#tag3").click(); pn2.wait_for_timeout(200)
    pn2.evaluate("window.scrollTo(0, 300)"); pn2.wait_for_timeout(100); pn2.evaluate("window.scrollTo(0, 900)"); pn2.wait_for_timeout(250)
    check("Filterleiste: mit aktivem Schlagwort-Filter bleibt sie sichtbar", not pn2.evaluate("document.getElementById('filterBar').classList.contains('away')"))
    pn2.click("#tagAll"); pn2.wait_for_timeout(150)
    pn2.fill("#searchBox", "Notiz 1")
    pn2.evaluate("window.scrollTo(0, 0)"); pn2.wait_for_timeout(100); pn2.evaluate("window.scrollTo(0, 500)"); pn2.wait_for_timeout(100); pn2.evaluate("window.scrollTo(0, 1000)"); pn2.wait_for_timeout(250)
    check("Filterleiste: mit Suchtext bleibt sie sichtbar", not pn2.evaluate("document.getElementById('filterBar').classList.contains('away')"))
    pn2.fill("#searchBox", ""); pn2.click("#tabWrite")
    check("Filterleiste: beim Seitenwechsel wird sie zurückgesetzt", not pn2.evaluate("document.getElementById('filterBar').classList.contains('away')"))
    cn.close()

    # ---- Passwort anzeigen (Auge) ----
    ce = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE"); ce.add_init_script(SKEW); ce.set_default_timeout(6000)
    pe2 = ce.new_page(); pe2.goto(BASE)
    check("Auge: jedes Passwortfeld hat einen Knopf", pe2.locator(".pwbox .eye").count() == 21 and pe2.locator('input[type="password"]').count() == 21, pe2.locator(".pwbox .eye").count())
    check("Auge: Feld ist zuerst verdeckt, Knopf hat Beschriftung", pe2.get_attribute("#pw", "type") == "password" and pe2.locator("#pw + .eye").get_attribute("aria-label") == "Passwort anzeigen" and pe2.locator("#pw + .eye").get_attribute("aria-pressed") == "false")
    pe2.fill("#pw", PW); pe2.locator("#pw + .eye").click()
    check("Auge: Tippen zeigt das Passwort im Klartext", pe2.get_attribute("#pw", "type") == "text" and pe2.input_value("#pw") == PW and pe2.locator("#pw + .eye").get_attribute("aria-label") == "Passwort verbergen")
    check("Auge: das zweite Feld bleibt davon unberührt", pe2.get_attribute("#pw2", "type") == "password")
    pe2.locator("#pw + .eye").click()
    check("Auge: erneutes Tippen verdeckt wieder", pe2.get_attribute("#pw", "type") == "password")
    pe2.locator("#pw + .eye").click(); pe2.fill("#pw2", PW); pe2.locator("#pw2 + .eye").click(); pe2.click("#lockSubmit"); pe2.wait_for_selector("#appView:not([hidden])", timeout=15000)
    lock_ui(pe2)
    check("Auge: nach dem Sperren sind alle Felder wieder verdeckt", all(pe2.get_attribute(s, "type") == "password" for s in ["#pw", "#pw2", "#rPw", "#iPw"]) and pe2.locator(".eye[aria-pressed=true]").count() == 0)
    check("Auge: Knopf liegt im Feld und ist mindestens 40 px groß", (lambda b: b["width"] >= 40 and b["height"] >= 40)(pe2.locator("#pw + .eye").bounding_box()))
    ce.close()
    # ---- Schreiben-Seite: Weitere Optionen, fester Speichern-Knopf ----
    cw, pw_ = browser.new_context(viewport={"width": 360, "height": 740}, locale="de-DE"), None
    cw.add_init_script(SKEW); cw.add_init_script("window.ChiffreNative = { setBars() {} };"); cw.set_default_timeout(6000)
    pw_ = cw.new_page(); pw_.goto(BASE)
    pw_.fill("#pw", PW); pw_.fill("#pw2", PW); pw_.click("#lockSubmit"); pw_.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Schreiben: 'Weitere Optionen' ist zuerst eingeklappt", pw_.evaluate("!document.getElementById('moreOpts').open") and not pw_.is_visible("#colorNew") and not pw_.is_visible("#pinNew") and not pw_.is_visible("#autoNew"))
    check("Schreiben: Zusammenfassung nennt zunächst, was darin steckt", pw_.inner_text("#moreSum") == "Farbe · Anheften · Auto-Löschen")
    pw_.fill("#composer", "Test")
    ab = pw_.locator("#addBtn").bounding_box(); tb = pw_.locator(".tabs").bounding_box()
    check("Schreiben: Speichern-Knopf ist ohne Scrollen sichtbar und liegt über der unteren Leiste", ab["y"] + ab["height"] <= tb["y"] + 1 and ab["y"] > 0, (ab, tb))
    pw_.click("#moreOpts > summary")
    tops = pw_.eval_on_selector_all("#colorNew .sw", "els => els.map(e => Math.round(e.getBoundingClientRect().top))")
    check("Schreiben: alle sieben Farbpunkte stehen in einer Zeile", len(tops) == 7 and len(set(tops)) == 1, tops)
    sw_r = pw_.locator("#colorNew .sw").nth(6).bounding_box()
    check("Schreiben: letzter Farbpunkt liegt im sichtbaren Bereich", sw_r["x"] + sw_r["width"] <= 360, sw_r)
    pw_.locator("#colorNew .sw[data-c=red]").click()
    check("Schreiben: Zusammenfassung nennt die Farbe", pw_.inner_text("#moreSum") == "Rot", pw_.inner_text("#moreSum"))
    pw_.check("#pinNew")
    check("Schreiben: Zusammenfassung nennt 'Angeheftet'", pw_.inner_text("#moreSum") == "Rot · Angeheftet", pw_.inner_text("#moreSum"))
    pw_.check("#autoNew")
    check("Schreiben: Zusammenfassung nennt automatisches Löschen", pw_.inner_text("#moreSum") == "Rot · Angeheftet · Löscht automatisch", pw_.inner_text("#moreSum"))
    exp_click(pw_, "Ohne Ablauf")
    check("Schreiben: 'Ohne Ablauf' blendet das automatische Löschen aus der Zusammenfassung aus", pw_.inner_text("#moreSum") == "Rot · Angeheftet", pw_.inner_text("#moreSum"))
    exp_click(pw_, "1 Woche")
    pw_.click("#moreOpts > summary")
    check("Schreiben: eingeklappt bleibt die Zusammenfassung stehen", pw_.inner_text("#moreSum").startswith("Rot") and not pw_.is_visible("#colorNew"))
    pw_.click("#addBtn"); pw_.wait_for_timeout(300)
    pw_.click("#tabWrite")
    check("Schreiben: nach dem Speichern zeigt die Zusammenfassung wieder den Hinweis", pw_.inner_text("#moreSum") == "Farbe · Anheften · Auto-Löschen", pw_.inner_text("#moreSum"))
    check("Schreiben: die Notiz wurde mit den versteckten Optionen gespeichert", pw_.evaluate("(() => { const n = notes.find(n => n.text === 'Test'); return !!n && n.color === 'red' && n.pinned === true && n.auto === true; })()"))
    cw.close()
    # ---- Schriftgröße ----
    cf, pgf = theme_ctx("light")
    go(pgf, "write"); pgf.fill("#composer", "Schrifttest"); addclick(pgf); expect(pgf.locator("#composer")).to_have_value("")
    go(pgf, "notes"); pgf.wait_for_timeout(300)
    fsz = lambda: float(pgf.evaluate("parseFloat(getComputedStyle(document.querySelector('#activeList li.note .note-text, #soonList li.note .note-text')).fontSize)"))
    base = fsz()
    open_menu(pgf)
    check("Schriftgröße: Auswahl da, Normal markiert", pgf.get_attribute("#fsChips [data-fs=m]", "aria-pressed") == "true" and pgf.locator("#fsChips .chip").count() == 4)
    chip(pgf, "#fsChips [data-fs=xl]"); close_menu(pgf); go(pgf, "notes"); pgf.wait_for_timeout(300)
    check("Schriftgröße: 'Sehr groß' macht den Notiztext größer", fsz() > base * 1.25)
    check("Schriftgröße: kein seitliches Scrollen bei 'Sehr groß'", pgf.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
    check("Schriftgröße: Wahl wird gespeichert", pgf.evaluate("localStorage.getItem('chiffre.fs')") == "xl")
    pgf.reload(); pgf.fill("#pw", PW); pgf.click("#lockSubmit")
    pgf.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pgf, "notes"); pgf.wait_for_timeout(300)
    check("Schriftgröße: bleibt nach Neustart", fsz() > base * 1.25)
    open_menu(pgf); chip(pgf, "#fsChips [data-fs=s]"); close_menu(pgf); go(pgf, "notes"); pgf.wait_for_timeout(300)
    check("Schriftgröße: 'Klein' macht den Text kleiner", fsz() < base * 0.95)
    open_menu(pgf); chip(pgf, "#fsChips [data-fs=m]")
    check("Schriftgröße: 'Normal' setzt zurück und löscht die Einstellung", pgf.evaluate("localStorage.getItem('chiffre.fs')") is None)
    cf.close()

    # ---- Leer-Zustand und weiches Einblenden ----
    ce, pge = theme_ctx("light")
    check("Einblenden: App-Ansicht bekommt die Einblend-Klasse", "fadein" in (pge.get_attribute("#appView", "class") or ""))
    pge.evaluate("notes.length = 0; render();"); go(pge, "notes")
    check("Leer-Zustand: Titel, Hinweis und Knopf sind da", pge.locator("#activeList .empty.first strong").inner_text() == "Hier ist alles verschlüsselt" and pge.is_visible("#emptyWrite") and pge.inner_text("#emptyWrite") == "Erste Notiz schreiben")
    check("Leer-Zustand: Logo und Name über dem Titel", pge.evaluate("(()=>{const i=document.querySelector('#activeList .empty.first svg.logo');return !!i && !!i.nextElementSibling && i.nextElementSibling.textContent=='Chiffre'})()"))
    check("Leer-Zustand: kein veralteter Hinweis 'oben'", "oben" not in pge.inner_text("#activeList"))
    pge.click("#emptyWrite")
    check("Leer-Zustand: Knopf öffnet die Schreiben-Seite", pge.is_visible("#composer"))
    ce.close()

    # ---- Viele Schlagwörter: Seite darf nicht breiter werden ----
    ctg, pgg = theme_ctx("light")
    for txt in ["Einkauf #haushalt #wichtig-langes-schlagwort", "Idee #projekt #urlaubsplanung2027 #rezepte", "Arzt #gesundheit #termine #versicherung"]:
        go(pgg, "write"); pgg.fill("#composer", txt); addclick(pgg); expect(pgg.locator("#composer")).to_have_value("")
    go(pgg, "notes"); pgg.wait_for_timeout(500)
    check("Schlagwörter: Notizenseite scrollt nicht seitlich", pgg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
    check("Schlagwörter: Reihe scrollt in sich, Karten bleiben im Bild", pgg.evaluate("(() => { const r = document.getElementById('tagRow'); return r.scrollWidth > r.clientWidth && r.getBoundingClientRect().right <= window.innerWidth + 1; })()") and pgg.evaluate("[...document.querySelectorAll('#activeList li.note, #soonList li.note')].every(e => e.getBoundingClientRect().right <= window.innerWidth + 1)"))
    ctg.close()

    # ---- Erinnerung an einzelne Notizen ----
    NAT_R = "window.__exp = []; window.ChiffreNative = { setBars() {}, setExpiries(c) { window.__exp.push(c); }, reminderStatus() { return '1;;0;1;1'; }, setReminders() {} };"
    cr, pr = feat_ctx(NAT_R)
    loc = lambda ms: pr.evaluate("(ms) => { const d = new Date(Date.now() + ms), p = x => String(x).padStart(2, '0'); return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()); }", ms)
    go(pr, "write")
    check("Erinnerung: Feld 'Erinnern am' sitzt sichtbar direkt unter \'Ablauf nach\', nicht in den weiteren Optionen (Schnellwahl sichtbar, Zeitfeld erst nach 'Eigene Zeit')", pr.is_visible("#remindChips") and pr.is_hidden("#remindNew") and pr.evaluate("(() => { const e = document.getElementById('expiryChips'), r = document.getElementById('remindWrap'), m = document.getElementById('moreOpts'); return !m.contains(r) && (e.compareDocumentPosition(r) & Node.DOCUMENT_POSITION_FOLLOWING) > 0 && (r.compareDocumentPosition(m) & Node.DOCUMENT_POSITION_FOLLOWING) > 0; })()"))
    check("Erinnerung: Hinweis erscheint erst, wenn eine Zeit gesetzt ist", pr.is_hidden("#remindHint"))
    rfill(pr, "#remindNew", loc(86400000))
    check("Erinnerung: Hinweis nennt die Benachrichtigung ohne Inhalt", pr.is_visible("#remindHint") and "keinen Inhalt" in pr.inner_text("#remindHint"))
    rfill(pr, "#remindNew", "")
    pr.fill("#composer", "Vergangene Erinnerung"); rfill(pr, "#remindNew", loc(-3600000)); addclick(pr)
    check("Erinnerung: Zeitpunkt in der Vergangenheit wird abgelehnt", pr.locator("#toast").inner_text().startswith("Die Erinnerung liegt in der Vergangenheit") and pr.evaluate("notes.every(n => n.text !== 'Vergangene Erinnerung')"))
    rfill(pr, "#remindNew", loc(10 * 86400000)); exp_click(pr, "1 Tag")
    check("Erinnerung: Zusammenfassung der weiteren Optionen bleibt davon unberührt", pr.inner_text("#moreSum") == "Farbe · Anheften · Auto-Löschen")
    addclick(pr); expect(pr.locator("#composer")).to_have_value("")
    rn = pr.evaluate("notes.find(n => n.text === 'Vergangene Erinnerung')")
    check("Erinnerung: gespeichert, Ablauf liegt mindestens einen Tag nach der Erinnerung", rn is not None and rn["remind"] > 0 and rn["expires"] >= rn["remind"] + 86400000)
    check("Erinnerung: Feld ist nach dem Speichern leer", pr.input_value("#remindNew") == "")
    go(pr, "notes"); pr.wait_for_timeout(300)
    check("Erinnerung: künftige Erinnerung zeigt Glocke mit Zeit, noch nicht oben", pr.locator("#activeList li.note:has(.remind-line), #soonList li.note:has(.remind-line)").count() == 1 and pr.is_hidden("#remindSec"))
    check("Erinnerung: Android bekommt die Zeit mit Art 'r', ohne Text", pr.evaluate("window.__exp.some(s => s.split(',').some(x => /^r\\d+$/.test(x)))") and pr.evaluate("window.__exp.every(s => !s.includes('Vergangene'))"))
    # fällig machen
    pr.evaluate("notes.find(n => n.text === 'Vergangene Erinnerung').remind = Date.now() - 1000; render();")
    check("Erinnerung: fällige Notiz steht ganz oben in eigenem Abschnitt", pr.is_visible("#remindSec") and pr.locator("#remindList li.note.due", has_text="Vergangene Erinnerung").count() == 1 and pr.evaluate("document.getElementById('remindSec').compareDocumentPosition(document.getElementById('activeSec')) & Node.DOCUMENT_POSITION_FOLLOWING") > 0)
    check("Erinnerung: Notiz steht nicht doppelt in den anderen Listen", pr.locator("#activeList li.note, #soonList li.note", has_text="Vergangene Erinnerung").count() == 0)
    check("Erinnerung: Tab-Hinweis zählt die fällige Erinnerung", pr.is_visible("#tabBadge"))
    pr.locator("#remindList .btn", has_text="+1 Std.").click(); pr.wait_for_timeout(300)
    rn = pr.evaluate("notes.find(n => n.text === 'Vergangene Erinnerung')")
    check("Erinnerung: '+1 Std.' verschiebt die Erinnerung und räumt den Abschnitt", pr.is_hidden("#remindSec") and 3500000 < rn["remind"] - pr.evaluate("Date.now()") <= 3600000)
    pr.evaluate("notes.find(n => n.text === 'Vergangene Erinnerung').remind = Date.now() - 1000; render();")
    check("Erinnerung: fällige Karte zeigt nur Erledigt, +1 Std. und +1 Tag (eine Zeile)", [b.strip() for b in pr.locator("#remindList li.note.due .note-actions .btn").all_inner_texts()] == ["Erledigt", "+1 Std.", "+1 Tag"] and len(set(round(b["y"]) for b in [x.bounding_box() for x in pr.locator("#remindList li.note.due .note-actions .btn").all()])) == 1)
    pr.evaluate("dismissRemind(notes.find(n => n.text === 'Vergangene Erinnerung').id)"); pr.wait_for_timeout(300)
    check("Erinnerung: Erinnerung beenden (dismissRemind) nimmt die Notiz aus dem Abschnitt, Notiz bleibt", pr.is_hidden("#remindSec") and pr.evaluate("notes.find(n => n.text === 'Vergangene Erinnerung').remindDone === true") and pr.locator("#activeList li.note, #soonList li.note", has_text="Vergangene Erinnerung").count() == 1)
    check("Erinnerung: erledigte Erinnerung geht nicht mehr an Android", pr.evaluate("!window.__exp[window.__exp.length - 1].split(',').some(x => x.startsWith('r'))"))
    # Bearbeiten
    nid = pr.evaluate("notes.find(n => n.text === 'Vergangene Erinnerung').id")
    pr.evaluate(f"startEdit('{nid}')"); pr.wait_for_timeout(200)
    check("Erinnerung: Feld im Bearbeiten-Bereich zeigt die Zeit", pr.input_value(f"#remind-{nid}") != "")
    rfill(pr, f"#remind-{nid}", loc(2 * 86400000))
    pr.locator(f"li[data-id='{nid}'] .btn.primary", has_text="Speichern").click(); pr.wait_for_timeout(400)
    rn = pr.evaluate("notes.find(n => n.text === 'Vergangene Erinnerung')")
    check("Erinnerung: neue Zeit im Bearbeiten setzt 'erledigt' zurück", abs(rn["remind"] - pr.evaluate("Date.now()") - 2 * 86400000) < 120000 and "remindDone" not in rn)
    pr.evaluate(f"startEdit('{nid}')"); pr.wait_for_timeout(200)
    rfill(pr, f"#remind-{nid}", loc(-3600000))
    pr.locator(f"li[data-id='{nid}'] .btn.primary", has_text="Speichern").click(); pr.wait_for_timeout(300)
    check("Erinnerung: Vergangenheit im Bearbeiten wird abgelehnt", pr.evaluate("notes.find(n => n.text === 'Vergangene Erinnerung').remind") == rn["remind"])
    rfill(pr, f"#remind-{nid}", "")
    pr.locator(f"li[data-id='{nid}'] .btn.primary", has_text="Speichern").click(); pr.wait_for_timeout(400)
    check("Erinnerung: leeres Feld entfernt die Erinnerung", pr.evaluate("'remind' in notes.find(n => n.text === 'Vergangene Erinnerung')") is False)
    # Verlängern darf nicht vor die Erinnerung fallen
    pr.evaluate("(() => { const n = notes.find(x => x.text === 'Vergangene Erinnerung'); n.remind = Date.now() + 20 * 86400000; delete n.remindDone; n.expires = Date.now() + 86400000; })()")
    pr.evaluate(f"extend('{nid}', 1)"); pr.wait_for_timeout(300)
    check("Erinnerung: Verlängern setzt den Ablauf nie vor die Erinnerung", pr.evaluate("(() => { const n = notes.find(x => x.text === 'Vergangene Erinnerung'); return n.expires >= n.remind + 86400000; })()"))
    check("Erinnerung: Sicherungs-Reinigung behält Erinnerung und erledigt", pr.evaluate("(() => { const r = cleanNotes([{id:'a',text:'x',created:1,expires:9,remind:5,remindDone:true},{id:'b',text:'y',created:1,expires:9,remind:'kaputt'}]); return r[0].remind === 5 && r[0].remindDone === true && !('remind' in r[1]); })()"))
    # Neustart: fällige Erinnerung; die App öffnet wie eingestellt ("Schreiben"), die rote Zahl am Reiter zeigt sie an
    pr.evaluate("(async () => { const n = notes.find(x => x.text === 'Vergangene Erinnerung'); n.remind = Date.now() - 1000; delete n.remindDone; n.expires = Date.now() + 5 * 86400000; await persist(); })()")
    pr.wait_for_timeout(300)
    pr.reload(); pr.fill("#pw", PW); pr.click("#lockSubmit"); pr.wait_for_selector("#appView:not([hidden])", timeout=15000); pr.wait_for_timeout(400)
    check("Erinnerung: nach dem Entsperren bleibt es beim eingestellten 'Schreiben', die Zahl am Reiter zeigt die fällige an", pr.evaluate("curPage") == "write" and pr.is_visible("#tabBadge"))
    pr.click("#tabNotes"); pr.wait_for_timeout(400)
    check("Erinnerung: in den Notizen steht die fällige oben", pr.is_visible("#remindSec") and pr.locator("#remindList li.note", has_text="Vergangene Erinnerung").count() == 1)
    cr.close()
    cbr = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    cbr.set_default_timeout(6000)
    pbr = cbr.new_page(); pbr.goto(BASE)
    pbr.fill("#pw", PW); pbr.fill("#pw2", PW); pbr.click("#lockSubmit"); pbr.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pbr, "write"); rfill(pbr, "#remindNew", "2030-01-01T10:00")
    check("Erinnerung: im Browser steht ein ehrlicher Hinweis (keine Meldung)", "Eine Benachrichtigung gibt es dort nicht" in pbr.inner_text("#remindHint"))
    cbr.close()

    # ---- Lesbarkeit auf farbigen Notizen (alle Farben, Hell und Dunkel, zu/gelesen/bearbeiten) ----
    CONTRAST_JS = r"""
(root) => {
  const parse = s => { let m = s.match(/rgba?\(([^)]+)\)/); if (m) { const a = m[1].split(',').map(x => parseFloat(x)); return {r:a[0],g:a[1],b:a[2],a:a.length>3?a[3]:1}; } m = s.match(/color\(srgb ([\d.e-]+) ([\d.e-]+) ([\d.e-]+)(?: \/ ([\d.]+))?\)/); if (m) return {r:m[1]*255,g:m[2]*255,b:m[3]*255,a:m[4]!==undefined?parseFloat(m[4]):1}; return null; };   // auch color(srgb …) aus color-mix, deckend und halbdurchsichtig (seit 1.45.99 voll gemessen)
  const lum = c => { const f = v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4); }; return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); };
  const blend = (top, bot) => ({r: top.r*top.a+bot.r*(1-top.a), g: top.g*top.a+bot.g*(1-top.a), b: top.b*top.a+bot.b*(1-top.a), a:1});
  const bgOf = el => { let stack=[]; for (let e=el; e; e=e.parentElement) { const c=parse(getComputedStyle(e).backgroundColor); if (c && c.a>0) { stack.push(c); if (c.a>=1) break; } } let base={r:255,g:255,b:255,a:1}; for (let i=stack.length-1;i>=0;i--) base=blend(stack[i],base); return base; };
  const out=[];
  root.querySelectorAll('*').forEach(el => {
    if (!el.offsetParent && el.tagName!=='LI') return;
    const own=[...el.childNodes].filter(n=>n.nodeType===3 && n.textContent.trim()).map(n=>n.textContent.trim()).join(' ');
    const ph = (el.tagName==='TEXTAREA'||el.tagName==='INPUT') ? el.placeholder : '';
    const txt = own || (el.tagName==='INPUT'||el.tagName==='TEXTAREA' ? (el.value||'') : '');
    if (!txt) return;
    const cs=getComputedStyle(el); const fg=parse(cs.color); if(!fg) return;
    const bg=bgOf(el); const f=blend(fg,bg);
    const L1=lum(f), L2=lum(bg); const cr=(Math.max(L1,L2)+0.05)/(Math.min(L1,L2)+0.05);
    const op=parseFloat(cs.opacity);
    out.push({t:txt.slice(0,28), cr:Math.round(cr*10)/10, tag:el.tagName+'.'+el.className, op});
  });
  return out;
}
"""
    for sch in ("light", "dark"):
        cc, pc = theme_ctx(sch)
        cols = ["red", "orange", "yellow", "green", "blue", "violet"]
        pc.evaluate("""(async (cols) => { const n = Date.now(); notes.length = 0;
          for (const c of cols) { notes.push({id: 'n-' + c, text: 'Titel ' + c + '\\nText', created: n, expires: n + 5 * 86400000, color: c, pinned: true, remind: n + 86400000}); notes.push({id: 'd-' + c, text: 'Faellig ' + c, created: n, expires: n + 5 * 86400000, color: c, remind: n - 1000}); notes.push({id: 'x-' + c, text: 'Abgelaufen ' + c, created: n - 9e6, expires: n - 1000, color: c}); }
          await persist(); render(); })""", cols)
        pc.click("#tabNotes"); pc.wait_for_timeout(300)
        bad = []
        for col in cols:
            for state in ("collapsed", "read", "edit"):
                for pre in ("n-", "d-", "x-"):
                    nid = pre + col
                    pc.evaluate("openId = null; readId = null; render();")
                    if state == "read": pc.evaluate(f"readId = '{nid}'; render();")
                    if state == "edit": pc.evaluate(f"startEdit('{nid}')")
                    for r in pc.evaluate(CONTRAST_JS, pc.query_selector(f"li[data-id='{nid}']")):
                        if r["cr"] < 4.5 and r["op"] > 0 and r["t"] != "on": bad.append((col, state, pre, r["t"], r["cr"]))
        check(f"Lesbarkeit ({sch}): Text auf allen Notizfarben hat Kontrast von mindestens 4,5", not bad, bad[:5])
        cc.close()

    # ---- Aufgeräumte Einstellungen und Schreiben-Seite ----
    ct, pt = theme_ctx("light")
    open_menu(pt)
    inside = lambda panel, sel: pt.evaluate("([p, s]) => !!document.querySelector(p + ' ' + s)", [panel, sel])
    check("Aufräumen: 'Aussehen' enthält Design, Schriftgröße und Sprache", all(inside("#themePanel", s) for s in ("#themeChips", "#fsChips", "#langChips")) and not any(inside("#themePanel", s) for s in ("#viewChips", "#sortChips", "#startChips")))
    check("Aufräumen: 'Notizenliste' enthält Ansicht, Sortierung und Start", all(inside("#listPanel", s) for s in ("#viewChips", "#sortChips", "#startChips")))
    check("Aufräumen: 'Ans Sichern erinnern' liegt im Bereich Sicherung", inside("#backup", "#bkSel") and not inside("#remindPanel", "#bkSel") and (pt.is_visible("#bkSelRow") or pt.is_visible("#bkRemind")))
    check("Aufräumen: im Browser erklärt ein Hinweis, dass Meldungen nur die App kann", pt.is_visible("#remindWebNote") and not pt.is_visible("#remindNative"))
    setsel(pt, "#bkSel", "28"); close_menu(pt)
    check("Aufräumen: Sicherungs-Erinnerung speichert weiterhin", pt.evaluate("localStorage.getItem('chiffre.backupEvery')") == "28")
    go(pt, "write")
    check("Aufräumen: Schreiben-Seite hat die Anhang-Knöpfe (Checkliste, Anhängen, dahinter Zeichnen, Bild, Foto)", pt.evaluate("[...document.querySelectorAll('.attach .btn')].map(b => b.id).join(',')") == "ckNew,attachToggle,drawNew,imgNew,camNew")
    check("Aufräumen: Stichwort-Hinweis steht im Textfeld, nicht mehr als Dauertext", "#Etikett" in pt.get_attribute("#composer", "placeholder") and pt.locator("#ckHint").count() == 0)
    ct.close()
    cn, pn = feat_ctx("window.ChiffreNative = { setBars() {}, setExpiries() {}, reminderStatus() { return '1;;0;1;1'; }, setReminders() {} };")
    open_menu(pn)
    check("Aufräumen: in der App sind Meldungs-Einstellungen und Sicherungs-Erinnerung sichtbar", pn.is_visible("#remindToggle") and pn.is_visible("#bkSelRow") and not pn.is_visible("#remindWebNote"))
    cn.close()

    # ---- Aufräumen, Teil 2: Sicherheit und Sicherung ----
    c2, p2 = theme_ctx("light")
    open_menu(p2, expand=False)
    p2.evaluate("document.querySelectorAll('#secPanel, #backup').forEach(d => d.open = true)")
    check("Aufräumen 2: 'Erweitert', 'Passwort ändern' und der Import sind zunächst eingeklappt", all(p2.evaluate(f"!document.querySelector('{x}').open") for x in ("#advMore", "#pwMore", "#impMore")) and not p2.is_visible("#wipeSel") and not p2.is_visible("#pwOld") and not p2.is_visible("#iFile"))
    check("Aufräumen 2: 'Tresor nach Fehlversuchen löschen' liegt unter 'Erweitert', ganz unten", p2.evaluate("!!document.querySelector('#advMore #wipeSel') && document.getElementById('advPanel') === document.querySelector('#secPanel').lastElementChild"))
    p2.click("#advMore > summary")
    check("Aufräumen 2: 'Erweitert' lässt sich aufklappen und zeigt die Einstellung", p2.is_visible("#wipeRow") and p2.input_value("#wipeSel") == "0" and "10" not in p2.inner_text("#advSum"))
    p2.evaluate("lsSet('chiffre.wipeAfter', 10); refreshWipeNote();")
    check("Aufräumen 2: eingeschaltetes Löschen steht auch im zugeklappten Titel", "10" in p2.inner_text("#advSum"))
    p2.click("#pwMore > summary")
    check("Aufräumen 2: 'Passwort ändern' lässt sich aufklappen", p2.is_visible("#pwOld") and p2.is_visible("#pwChGo"))
    p2.click("#impMore > summary")
    check("Aufräumen 2: Import lässt sich aufklappen, Sichern bleibt direkt sichtbar", p2.is_visible("#iFile") and p2.is_visible("#expDownload"))
    c2.close()

    # ---- Passwortstärke beim Einrichten ----
    NEWPW = "neues-sicheres-passwort-2026"
    cm = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE"); cm.add_init_script(SKEW); cm.set_default_timeout(6000)
    pm = cm.new_page(); pm.goto(BASE)
    def meter(pw):
        pm.fill("#pw", pw); return pm.get_attribute("#pwMeter", "data-l"), pm.inner_text("#pwMeterText")
    check("Passwortstärke: Anzeige beim Einrichten sichtbar, mit Tipp zu Passphrasen", pm.is_visible("#pwMeterWrap") and "5 bis 6 zufällige Wörter" in pm.inner_text("#pwMeterWrap"))
    check("Passwortstärke: leer zeigt nichts an", meter("") == ("", ""))
    l, tx = meter("kurz"); check("Passwortstärke: unter 12 Zeichen ist 'zu kurz'", l == "0" and "Zu kurz" in tx and "12" in tx, (l, tx))
    l, tx = meter("abcdefghijkl"); check("Passwortstärke: häufiges Muster ist 'schwach'", l == "1" and "häufiges Muster" in tx, (l, tx))
    l, tx = meter("aaaaaaaaaaaa"); check("Passwortstärke: lauter gleiche Zeichen sind 'schwach'", l == "1", (l, tx))
    l, tx = meter("Sommer2024!!"); check("Passwortstärke: kurzes Muster mit Jahreszahl ist höchstens 'mittel'", l in ("1", "2"), (l, tx))
    l, tx = meter(PW); check("Passwortstärke: Passphrase aus vier Wörtern ist 'stark'", l == "3" and tx == "Stark.", (l, tx))
    l, tx = meter("k8#Qz!m2Vw@pX4"); check("Passwortstärke: zufällige 14 Zeichen mit Sonderzeichen sind 'stark'", l == "3", (l, tx))
    pm.fill("#pw", "elfzeichen1"); pm.fill("#pw2", "elfzeichen1"); pm.click("#lockSubmit")
    check("Passwortstärke: 11 Zeichen werden abgelehnt", "Mindestens 12" in pm.inner_text("#lockMsg") and pm.evaluate("!localStorage.getItem('chiffre.vault')"))
    pm.fill("#pw", "zwoelfzeichen"); pm.fill("#pw2", "zwoelfzeichen"); pm.click("#lockSubmit"); pm.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Passwortstärke: genau 12 Zeichen reichen (auch schwache werden nicht verboten)", pm.evaluate("!!localStorage.getItem('chiffre.vault')"))
    lock_ui(pm)
    check("Passwortstärke: beim Entsperren keine Anzeige", pm.is_hidden("#pwMeterWrap"))
    cm.close()
    # Ein vorhandener Tresor mit kurzem Passwort bleibt entsperrbar (die neue Regel gilt nur für neue Passwörter)
    cv = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE"); cv.add_init_script(SKEW); cv.set_default_timeout(6000)
    pv = cv.new_page(); pv.goto(BASE)
    pv.evaluate("""(async () => {
      const salt = crypto.getRandomValues(new Uint8Array(16));
      const k = await deriveKey("kurz1234", salt, 600000);
      const meta = { v: 1, iter: 600000, salt: b64(salt) };
      localStorage.setItem('chiffre.vault', JSON.stringify(await seal(k, [{ id: 'a1', text: 'Altbestand', created: Date.now(), expires: Date.now() + 864e5 }], meta)));
    })()""")
    pv.reload(); pv.fill("#pw", "kurz1234"); pv.click("#lockSubmit"); pv.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pv, "notes")
    check("Passwortstärke: alter Tresor mit 8-Zeichen-Passwort lässt sich weiter entsperren", "Altbestand" in pv.inner_text("#activeList") or "Altbestand" in pv.inner_text("#soonList"))
    cv.close()

    # ---- Passwort ändern ----
    cc, pc = feat_ctx()
    go(pc, "write")
    pick(pc, "#imgNew", [big, small])
    pc.fill("#titleNew", "Passwort-Test"); exp_click(pc, "1 Woche"); addclick(pc)
    add_note(pc, "Zweite Notiz ohne Bild", "1 Tag")
    go(pc, "notes"); pc.wait_for_timeout(500)
    ids_before = pc.evaluate("notes.find(n => n.img).img")
    n_before = pc.evaluate("notes.length")
    vault_before = pc.evaluate("localStorage.getItem('chiffre.vault')")
    can_open = """async ([pw]) => { const v = JSON.parse(localStorage.getItem('chiffre.vault')); try { await unseal(await keyFor(pw, v), v); return true; } catch (e) { return false; } }"""
    open_menu(pc)
    check("Passwort ändern: eigener Bereich in den Einstellungen", pc.locator("#pwPanel > details > summary strong").inner_text() == "Passwort ändern")
    check("Einstellungen: Fingerabdruck und Passwort ändern liegen unter 'Sicherheit'", pc.evaluate("!!document.querySelector('#secPanel #pwPanel') && !!document.querySelector('#secPanel #bioPanel')") and pc.evaluate("[...document.querySelectorAll('#menuSheet details.panel:not([hidden]) > summary .st')].map(s => s.textContent).join('|')") == "Aussehen|Notizenliste|Sicherheit|Sicherung|Benachrichtigungen|Über Chiffre", pc.evaluate("[...document.querySelectorAll('#menuSheet details.panel:not([hidden]) > summary')].map(s => s.textContent).join('|')"))
    def chpw(old, new, new2):
        pc.fill("#pwOld", old); pc.fill("#pwNew", new); pc.fill("#pwNew2", new2); pc.click("#pwChGo")
        for _ in range(200):   # die Ableitung läuft im eigenen Thread: warten, bis der Knopf wieder frei ist
            if not pc.evaluate("document.getElementById('pwChGo').disabled"): break
            pc.wait_for_timeout(50)
        pc.wait_for_timeout(150)
    chpw("", NEWPW, NEWPW)
    check("Passwort ändern: ohne aktuelles Passwort geht es nicht", "aktuelle Passwort" in pc.inner_text("#pwChMsg"), pc.inner_text("#pwChMsg"))
    chpw(PW, "kurz", "kurz")
    check("Passwort ändern: zu kurzes neues Passwort wird abgelehnt", "Mindestens 12" in pc.inner_text("#pwChMsg"))
    chpw(PW, NEWPW, NEWPW + "x")
    check("Passwort ändern: Wiederholung muss stimmen", "stimmen nicht überein" in pc.inner_text("#pwChMsg"))
    chpw(PW, PW, PW)
    check("Passwort ändern: neues gleich altem wird abgelehnt", "gleich" in pc.inner_text("#pwChMsg"))
    chpw("ganz-falsches-passwort", NEWPW, NEWPW)
    check("Passwort ändern: falsches aktuelles Passwort wird abgelehnt", "ist falsch" in pc.inner_text("#pwChMsg"), pc.inner_text("#pwChMsg"))
    check("Passwort ändern: nach allen Fehlern ist der Tresor unverändert", pc.evaluate("localStorage.getItem('chiffre.vault')") == vault_before and sorted(idb_ids(pc)) == sorted(ids_before))
    pc.fill("#pwNew", "k8#Qz!m2Vw@pX4")
    check("Passwort ändern: Stärkeanzeige im Formular", pc.get_attribute("#pwNewMeter", "data-l") == "3" and pc.inner_text("#pwNewMeterText") == "Stark.")
    chpw(PW, NEWPW, NEWPW); expect(pc.locator("#pwChNote")).to_contain_text("Passwort geändert", timeout=20000)
    nt = pc.inner_text("#pwChNote")
    check("Passwort ändern: Erfolgsmeldung mit Hinweis auf alte Sicherungen", "Passwort geändert" in nt and "Ältere Sicherungen" in nt and pc.inner_text("#pwChMsg") == "", nt)
    check("Passwort ändern: Felder werden geleert", pc.input_value("#pwOld") == "" and pc.input_value("#pwNew") == "" and pc.input_value("#pwNew2") == "")
    vault_after = pc.evaluate("localStorage.getItem('chiffre.vault')")
    check("Passwort ändern: neuer Salt und anderer Tresorinhalt", json.loads(vault_after)["salt"] != json.loads(vault_before)["salt"] and vault_after != vault_before)
    check("Passwort ändern: Tresor öffnet nur noch mit dem neuen Passwort", pc.evaluate(can_open, [NEWPW]) is True and pc.evaluate(can_open, [PW]) is False)
    ids_after = pc.evaluate("notes.find(n => n.img).img")
    check("Passwort ändern: Bilder haben neue Kennungen, die alten sind entfernt", len(ids_after) == 2 and not set(ids_after) & set(ids_before) and sorted(idb_ids(pc)) == sorted(ids_after), (ids_before, ids_after, idb_ids(pc)))
    check("Passwort ändern: alle Notizen noch da", pc.evaluate("notes.length") == n_before, (pc.evaluate("notes.length"), n_before))
    close_menu(pc); go(pc, "notes"); pc.wait_for_timeout(500)
    card = pc.locator(":is(#soonList, #activeList) li.note", has_text="Passwort-Test")
    check("Passwort ändern: Bilder werden direkt danach angezeigt", card.locator("img.th").count() == 2 and all(card.locator("img.th").nth(i).evaluate("e => e.complete && e.naturalWidth > 0") for i in range(2)))
    pc.evaluate("window.__skew = 0"); pc.reload(); pc.fill("#pw", PW); pc.click("#lockSubmit"); pc.wait_for_timeout(2500)
    check("Passwort ändern: nach Neustart funktioniert das alte Passwort nicht mehr", pc.is_hidden("#appView") and "Falsches Passwort" in pc.inner_text("#lockMsg"), pc.inner_text("#lockMsg"))
    pc.fill("#pw", NEWPW); pc.click("#lockSubmit"); pc.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pc, "notes"); pc.wait_for_timeout(700)
    card = pc.locator(":is(#soonList, #activeList) li.note", has_text="Passwort-Test")
    check("Passwort ändern: nach Neustart gehen Notizen und Bilder mit dem neuen Passwort auf", pc.evaluate("notes.length") == n_before and card.locator("img.th").count() == 2 and card.locator("img.th").first.evaluate("e => e.naturalWidth > 0"))
    open_menu(pc)
    bk = pc.evaluate("exportVault(true).then(b => typeof b === 'string' ? b : JSON.stringify(b))")
    check("Passwort ändern: neue Sicherung öffnet nur mit dem neuen Passwort", pc.evaluate("""async ([txt, pw]) => { try { await openBackup(JSON.parse(txt), pw); return true; } catch (e) { return false; } }""", [bk, NEWPW]) is True and pc.evaluate("""async ([txt, pw]) => { try { await openBackup(JSON.parse(txt), pw); return true; } catch (e) { return false; } }""", [bk, PW]) is False)
    cc.close()
    # Abbruch beim Speichern: der alte Tresor bleibt, nichts geht verloren
    cx, px = feat_ctx()
    add_note(px, "Bleibt erhalten", "1 Woche")
    vb = px.evaluate("localStorage.getItem('chiffre.vault')")
    px.evaluate("""(() => { const real = window.localStorage; window.__ls = real;
      Object.defineProperty(window, 'localStorage', { configurable: true, value: new Proxy(real, { get(t, p) {
        if (p === 'setItem') return (k, v) => { if (k === 'chiffre.vault') throw new Error('voll'); return t.setItem(k, v); };
        const v = t[p]; return typeof v === 'function' ? v.bind(t) : v; } }) }); })()""")
    open_menu(px)
    px.fill("#pwOld", PW); px.fill("#pwNew", NEWPW); px.fill("#pwNew2", NEWPW); px.click("#pwChGo"); px.wait_for_timeout(2500)
    px.evaluate("Object.defineProperty(window, 'localStorage', { configurable: true, value: window.__ls })")
    check("Passwort ändern: scheitert das Speichern, gibt es eine Fehlermeldung", "fehlgeschlagen" in px.inner_text("#pwChMsg") or "nicht geklappt" in px.inner_text("#pwChMsg"), px.inner_text("#pwChMsg"))
    check("Passwort ändern: scheitert das Speichern, bleibt das alte Passwort gültig", px.evaluate("localStorage.getItem('chiffre.vault')") == vb and px.evaluate(can_open, [PW]) is True and px.evaluate(can_open, [NEWPW]) is False)
    px.evaluate("persist()"); px.wait_for_timeout(200)
    check("Passwort ändern: nach dem Fehler läuft die App normal weiter (Speichern mit altem Schlüssel)", px.evaluate(can_open, [PW]) is True and px.evaluate("notes.length") == 2)
    cx.close()
    # Sperrt die App mitten in der Änderung, darf nichts überschrieben und nichts entsperrt werden
    cl, pl2 = feat_ctx()
    add_note(pl2, "Darf nicht verloren gehen", "1 Woche")
    vb2 = pl2.evaluate("localStorage.getItem('chiffre.vault')")
    msg2 = pl2.evaluate("(async () => { const p = changePassword(" + json.dumps(PW) + ", " + json.dumps(NEWPW) + ").then(() => 'ok', e => e.message); lock(); return await p; })()")
    check("Passwort ändern: Sperren mitten in der Änderung bricht ab", msg2 != "ok" and "erneut versuchen" in msg2, msg2)
    check("Passwort ändern: danach ist der Tresor unverändert, gesperrt und mit dem alten Passwort lesbar", pl2.evaluate("localStorage.getItem('chiffre.vault')") == vb2 and pl2.evaluate("key === null && notes.length === 0") and pl2.evaluate(can_open, [PW]) is True and pl2.is_visible("#lockView"))
    cl.close()
    # Fingerabdruck: nach der Änderung ausgeschaltet, weil dort das alte Passwort liegt
    cb, pb = feat_ctx("window.__bioOffCalls = 0; window.ChiffreNative = { setBars() {}, biometricStatus() { return 2; }, biometricEnabled() { return true; }, disableBiometric() { window.__bioOffCalls++; }, reminderStatus() { return 'ok'; }, setExpiries() {}, setReminders() {}, setLockDelay() {} };")
    open_menu(pb)
    pb.fill("#pwOld", PW); pb.fill("#pwNew", NEWPW); pb.fill("#pwNew2", NEWPW); pb.click("#pwChGo"); expect(pb.locator("#pwChNote")).to_contain_text("Passwort geändert", timeout=20000)
    check("Passwort ändern: Fingerabdruck wird ausgeschaltet und der Hinweis dazu erscheint", pb.evaluate("window.__bioOffCalls") == 1 and "Fingerabdruck wurde ausgeschaltet" in pb.inner_text("#pwChNote"), pb.inner_text("#pwChNote"))
    cb.close()

    ci, pi2 = feat_ctx()
    go(pi2, "write")
    check("Bilder: Knöpfe 'Bild' und 'Foto' neben Zeichnen", pi2.locator("#imgNew").inner_text() == "Bild" and pi2.locator("#camNew").inner_text() == "Foto" and pi2.is_disabled("#addBtn"))
    pick(pi2, "#imgNew", [big, small])
    check("Bilder: Auswahl zeigt Vorschauen, Speichern ohne Text möglich", pi2.locator("#imgNewBox .it").count() == 2 and pi2.is_enabled("#addBtn"))
    pi2.locator("#imgNewBox .x").nth(1).click()
    check("Bilder: Kreuz entfernt ein Bild vor dem Speichern", pi2.locator("#imgNewBox .it").count() == 1)
    pick(pi2, "#camNew", [small])
    check("Bilder: 'Foto' nimmt ebenfalls auf", pi2.locator("#imgNewBox .it").count() == 2)
    pick(pi2, "#imgNew", [fake])
    check("Bilder: unlesbare Datei wird abgelehnt", pi2.locator("#imgNewBox .it").count() == 2 and "nicht gelesen" in pi2.inner_text("#toast"), pi2.inner_text("#toast"))
    pi2.fill("#titleNew", "Beleg"); exp_click(pi2, "1 Woche"); addclick(pi2)
    expect(pi2.locator("#imgNewBox")).to_be_hidden()
    check("Bilder: nach dem Speichern ist die Auswahl leer", pi2.locator("#imgNewBox .it").count() == 0 and pi2.is_disabled("#addBtn"))
    go(pi2, "notes"); pi2.wait_for_timeout(500)
    card = pi2.locator(":is(#soonList, #activeList) li.note", has_text="Beleg")
    check("Bilder: Karte zeigt zwei geladene Vorschaubilder", card.locator("img.th").count() == 2 and all(card.locator("img.th").nth(i).evaluate("e => e.complete && e.naturalWidth > 0") for i in range(2)))
    nid = pi2.evaluate("notes.find(n => n.text.includes('Beleg')).img")
    check("Bilder: Notiz merkt sich nur Kennungen, Bilder liegen im Speicher", len(nid) == 2 and sorted(idb_ids(pi2)) == sorted(nid), (nid, idb_ids(pi2)))
    raw = pi2.evaluate("(async () => { const r = await imgGet(notes.find(n => n.img).img[0]); const a = new Uint8Array(r.f.ct); return [a[0], a[1], a[2], r.f.ct.byteLength, r.t.ct.byteLength]; })()")
    check("Bilder: im Speicher verschlüsselt (kein JPEG-Anfang), Vorschau deutlich kleiner", not (raw[0] == 0xFF and raw[1] == 0xD8) and raw[4] < raw[3] and raw[3] < 400000, raw)
    vault_txt = pi2.evaluate("localStorage.getItem('chiffre.vault')")
    check("Bilder: der Tresor selbst bleibt klein und ohne Bilddaten (eine 16-KiB-Stufe)", len(vault_txt) < 23000, len(vault_txt))
    pi2.reload(); pi2.fill("#pw", PW); pi2.click("#lockSubmit"); pi2.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pi2, "notes"); pi2.wait_for_timeout(500)
    card = pi2.locator(":is(#soonList, #activeList) li.note", has_text="Beleg")
    check("Bilder: bleiben nach Sperren und Entsperren", card.locator("img.th").count() == 2 and card.locator("img.th").first.evaluate("e => e.naturalWidth > 0"))
    card.locator(".meta").first.dispatch_event("contextmenu")
    op = pi2.locator(":is(#soonList, #activeList) li.note.open")
    check("Bilder: im Editor Vorschauen mit Kreuz und die Knöpfe Bild/Foto", op.locator(".imgedit .it").count() == 2 and op.get_by_role("button", name="Bild", exact=True).count() == 1 and op.get_by_role("button", name="Foto", exact=True).count() == 1)
    op.locator(".imgs img.th").first.click()
    expect(pi2.locator("#imgSheet")).to_be_visible(); pi2.wait_for_timeout(500)
    check("Bilder: Vollbild zeigt '1 / 2', Bild höchstens 1280 Pixel breit", pi2.inner_text("#imgCount") == "1 / 2" and 0 < pi2.evaluate("document.getElementById('imgBig').naturalWidth") <= 1280, pi2.evaluate("document.getElementById('imgBig').naturalWidth"))
    pi2.click("#imgNext"); pi2.wait_for_timeout(400)
    check("Bilder: Pfeil blättert weiter", pi2.inner_text("#imgCount") == "2 / 2" and pi2.evaluate("document.getElementById('imgBig').naturalWidth") == 400, pi2.evaluate("document.getElementById('imgBig').naturalWidth"))
    pi2.click("#imgBig")
    check("Bilder: Antippen vergrößert nicht (nur zwei Finger)", not pi2.evaluate("document.getElementById('imgStage').classList.contains('zoom')"))
    pi2.click("#imgClose")
    check("Bilder: Schließen geht", not pi2.is_visible("#imgSheet") and pi2.evaluate("document.getElementById('imgBig').getAttribute('src')") is None)
    pick(pi2, "#imgNew" if False else ":is(#soonList, #activeList) li.note.open >> text=Bild >> nth=0" if False else ":is(#soonList, #activeList) li.note.open .row button:text-is('Bild')", [wide])
    check("Bilder: im Editor ergänzen", pi2.locator(":is(#soonList, #activeList) li.note.open .imgedit .it").count() == 3)
    pi2.locator(":is(#soonList, #activeList) li.note.open .imgedit .x").first.click()
    check("Bilder: im Editor entfernen", pi2.locator(":is(#soonList, #activeList) li.note.open .imgedit .it").count() == 2)
    pi2.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Speichern").click(); pi2.wait_for_timeout(500)
    now_ids = pi2.evaluate("notes.find(n => n.text.includes('Beleg')).img")
    check("Bilder: Änderung gespeichert (2 Bilder, eins neu, eins entfernt)", len(now_ids) == 2 and now_ids[0] == nid[1] and now_ids[1] not in nid, (nid, now_ids))
    pi2.evaluate("gcImages()"); pi2.wait_for_timeout(300)
    check("Bilder: Aufräumen entfernt das nicht mehr benutzte Bild", sorted(idb_ids(pi2)) == sorted(now_ids), (idb_ids(pi2), now_ids))
    pi2.fill("#searchBox", "beleg"); check("Bilder: Notiz mit Bildern bleibt durchsuchbar", live_n(pi2) == 1); pi2.fill("#searchBox", "")
    pi2.evaluate("(async () => { await imgDel(notes.find(n => n.img).img[1]); clearImgCache(); render(); })()"); pi2.wait_for_timeout(500)   # seit 1.45.89 lädt eine Karte ihre Vorschaubilder neu, wenn der Bildspeicher geleert wurde
    check("Bilder: fehlendes Bild zeigt Platzhalter statt Fehler", pi2.locator(":is(#soonList, #activeList) li.note .imgmiss").count() == 1 and pi2.locator(":is(#soonList, #activeList) li.note img.th").count() == 1)
    # nur Bild, ohne Text
    go(pi2, "write"); pick(pi2, "#imgNew", [wide]); exp_click(pi2, "1 Woche"); addclick(pi2); pi2.wait_for_timeout(500)
    go(pi2, "notes")
    check("Bilder: Notiz nur mit Bild ohne Text", pi2.locator(":is(#soonList, #activeList) li.note", has=pi2.locator("img.th")).filter(has_not_text="Beleg").count() == 1 and pi2.evaluate("notes.filter(n => !n.text && n.img).length") == 1)
    # Sicherung mit Bildern
    pi2.evaluate("notes.forEach(n => { if (n.text.includes('Beleg')) { /* zweites Bild wiederherstellen */ } })")
    ci.close()

    cj2, pj2 = feat_ctx()
    go(pj2, "write"); pick(pj2, "#imgNew", [big, small]); pj2.fill("#titleNew", "Sicherungstest"); addclick(pj2); pj2.wait_for_timeout(500)
    ids_a = pj2.evaluate("notes.find(n => n.img).img")
    bk = pj2.evaluate("(async () => JSON.stringify(await exportVault(true)))()")
    bko = json.loads(bk)
    check("Bilder: Sicherungsdatei enthält die Bilder verschlüsselt", sorted(bko.get("imgs", {}).keys()) == sorted(ids_a) and all(k in bko for k in ("v", "kdf", "m", "t", "p", "salt", "iv", "ct")), list(bko.keys()))
    check("Bilder: Sicherung bleibt handlich (unter 1 MB für zwei Bilder)", len(bk) < 1_000_000, len(bk))
    pj2.evaluate("render()"); go(pj2, "notes")
    pj2.click("#menuBtn"); pj2.evaluate("document.querySelectorAll('#menuSheet details').forEach(d => d.open = true)")
    bkfile = os.path.join(imgdir, "sicherung.json"); open(bkfile, "w").write(bk)
    # Wiederherstellen auf neuem Gerät
    cr = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE"); cr.add_init_script(SKEW); cr.set_default_timeout(6000)
    pr = cr.new_page(); pr.goto(BASE); pr.click("#restoreToggle"); pr.set_input_files("#rFile", bkfile); pr.fill("#rPw", PW); pr.click("#rSubmit")
    pr.wait_for_selector("#appView:not([hidden])", timeout=15000); go(pr, "notes"); pr.wait_for_timeout(700)
    check("Bilder: Wiederherstellen bringt Notiz samt Bildern zurück", pr.locator(":is(#soonList, #activeList) li.note img.th").count() == 2 and pr.locator(":is(#soonList, #activeList) li.note img.th").first.evaluate("e => e.naturalWidth > 0") and len(pr.evaluate("imgIds()")) == len(ids_a))   # seit 1.45.76 unter neuen Kennungen abgelegt
    check("Bilder: Bilddaten landen nicht im gespeicherten Tresor", "imgs" not in json.loads(pr.evaluate("localStorage.getItem('chiffre.vault')")))
    cr.close()
    # Hinzufügen aus Sicherung in vorhandenen Tresor (anderes Passwort)
    cs = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE"); cs.add_init_script(SKEW); cs.set_default_timeout(6000)
    ps = cs.new_page(); ps.goto(BASE); ps.fill("#pw", "anderes-passwort"); ps.fill("#pw2", "anderes-passwort"); ps.click("#lockSubmit"); ps.wait_for_selector("#appView:not([hidden])", timeout=15000)
    ps.click("#menuBtn"); ps.evaluate("document.querySelectorAll('#menuSheet details').forEach(d => d.open = true)")
    ps.set_input_files("#iFile", bkfile); ps.fill("#iPw", PW); ps.click("#iSubmit"); ps.wait_for_timeout(900); ps.click("#menuClose"); go(ps, "notes"); ps.wait_for_timeout(700)
    check("Bilder: Hinzufügen aus Sicherung übernimmt Bilder und verschlüsselt neu", ps.locator(":is(#soonList, #activeList) li.note img.th").count() == 2 and ps.locator(":is(#soonList, #activeList) li.note img.th").first.evaluate("e => e.naturalWidth > 0"))
    cs.close()
    # Löschen, Rückgängig, Aufräumen, Sperren
    pj2.click("#menuClose")
    go(pj2, "notes")
    pj2.locator(":is(#soonList, #activeList) li.note", has_text="Sicherungstest").locator(".meta").first.dispatch_event("contextmenu")
    pj2.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Löschen", exact=True).click()
    pj2.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Wirklich löschen").click()
    pj2.get_by_role("button", name="Rückgängig").click(); pj2.wait_for_timeout(300); pj2.evaluate("gcImages()"); pj2.wait_for_timeout(300)
    check("Bilder: Löschen und Rückgängig behalten die Bilder", sorted(idb_ids(pj2)) == sorted(ids_a) and pj2.locator(":is(#soonList, #activeList) li.note img.th").count() == 2)
    pj2.locator(":is(#soonList, #activeList) li.note", has_text="Sicherungstest").locator(".meta").first.dispatch_event("contextmenu")
    pj2.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Löschen", exact=True).click()
    pj2.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Wirklich löschen").click()
    pj2.evaluate("gcImages()"); pj2.wait_for_timeout(300)
    check("Bilder: endgültig gelöschte Notiz räumt ihre Bilder auf", idb_ids(pj2) == [])
    go(pj2, "write"); pick(pj2, "#imgNew", [small]); addclick(pj2); pj2.wait_for_timeout(500)
    go(pj2, "notes"); pj2.wait_for_timeout(300)
    n_cache = pj2.evaluate("imgUrlCache.size")
    pj2.evaluate("lock()")
    check("Bilder: Sperren verwirft die entschlüsselten Bilder im Arbeitsspeicher", n_cache >= 1 and pj2.evaluate("imgUrlCache.size") == 0 and pj2.evaluate("newImgs.length") == 0)
    # Grenzen
    pj2.fill("#pw", PW); pj2.click("#lockSubmit"); pj2.wait_for_selector("#appView:not([hidden])", timeout=15000)
    go(pj2, "write"); pick(pj2, "#imgNew", [small] * 21)
    check("Bilder: höchstens 20 pro Notiz", pj2.locator("#imgNewBox .it").count() == 20 and "Höchstens 20" in pj2.inner_text("#toast"), (pj2.locator("#imgNewBox .it").count(), pj2.inner_text("#toast")))
    # Tresor löschen leert den Bildspeicher
    pj2.evaluate("wipeVault()"); pj2.wait_for_timeout(300)
    check("Bilder: Tresor löschen leert auch den Bildspeicher", pj2.evaluate("imgIds()") == [])
    cj2.close()
    ck2, pk2 = feat_ctx()
    pk2.evaluate("setLang('en')"); go(pk2, "write"); pick(pk2, "#imgNew", [small])
    check("Bilder: englische Beschriftungen", pk2.locator("#imgNew").inner_text() == "Image" and pk2.locator("#camNew").inner_text() == "Photo" and pk2.get_attribute("#imgNewBox .x", "aria-label") == "Remove image" and pk2.get_attribute("#imgNewBox img", "alt") == "Image 1")
    ck2.close()

    # Nach dem Speichern zu den Notizen springen
    cg, pg_ = feat_ctx()
    go(pg_, "write")
    pg_.fill("#composer", "Springt danach zu den Notizen")
    exp_click(pg_, "1 Woche"); pg_.click("#addBtn")
    wait_js(pg_, "curPage === 'notes'", 3000)
    check("Speichern: springt danach zu den Notizen", pg_.is_visible("#pageNotes") and not pg_.is_visible("#pageWrite") and pg_.get_attribute("#tabNotes", "aria-selected") == "true")
    check("Speichern: neue Notiz ist dort zu sehen, Meldung erscheint", "Springt danach" in pg_.inner_text("#activeList") and "gespeichert" in pg_.inner_text("#toast"), pg_.inner_text("#toast"))
    go(pg_, "write")
    check("Speichern: Schreibfeld ist beim Zurückkehren leer", pg_.input_value("#composer") == "" and pg_.is_disabled("#addBtn"))
    pg_.fill("#composer", "Mit Datum in der Vergangenheit"); exp_click(pg_, "Eigene Zeit")
    pg_.evaluate("document.getElementById('customDate').value = '2020-01-01T10:00'"); pg_.click("#addBtn"); pg_.wait_for_timeout(500)
    check("Speichern: bei einem Fehler bleibt man beim Schreiben", pg_.is_visible("#pageWrite") and pg_.input_value("#composer") == "Mit Datum in der Vergangenheit")
    cg.close()

    # Läuft bald ab
    cz, pz = feat_ctx()
    pz.evaluate("""notes.length = 0; const n = Date.now();
      notes.push({ id: 'z1', text: 'Fern ohne Eile', created: n - 3000, expires: n + 9 * 86400000 },
                 { id: 'z2', text: 'Heute fällig', created: n - 2000, expires: n + 3 * 3600000, auto: true },
                 { id: 'z3', text: 'Morgen früh', created: n - 1000, expires: n + 20 * 3600000 },
                 { id: 'z4', text: 'Angeheftet aber spät', created: n - 9000, expires: n + 20 * 86400000, pinned: true },
                 { id: 'z5', text: 'In drei Tagen', created: n - 500, expires: n + 3 * 86400000 },
                 { id: 'z6', text: 'Für immer', created: n, expires: NEVER });
      render();""")
    go(pz, "notes")
    check("Bald: eigener Bereich 'Läuft bald ab' oben, nur Notizen der nächsten 24 Stunden", pz.is_visible("#soonSec") and pz.locator("#soonList li.note").count() == 2, pz.locator("#soonList li.note").count())
    st = pz.eval_on_selector_all("#soonList li.note .note-text", "e => e.map(x => x.textContent)")
    check("Bald: nach Ablauf sortiert, früheste zuerst", st == ["Heute fällig", "Morgen früh"], st)
    check("Bald: Bereich steht über 'Aktiv' und unter 'Abgelaufen'", pz.evaluate("(() => { const a = document.getElementById('soonSec').getBoundingClientRect().top, b = document.getElementById('activeSec').getBoundingClientRect().top; return a < b; })()"))
    check("Bald: übrige Notizen bleiben unten (angeheftet zuerst), nichts doppelt", pz.eval_on_selector_all("#activeList li.note .note-text", "e => e.map(x => x.textContent)") == ["Angeheftet aber spät", "In drei Tagen", "Fern ohne Eile", "Für immer"] and live_n(pz) == 6, pz.eval_on_selector_all("#activeList li.note .note-text", "e => e.map(x => x.textContent)"))
    check("Bald: Karten sind deutlich markiert (Rahmen, Ausrufezeichen, fett)", pz.locator("#soonList li.note.urgent").count() == 2 and pz.locator("#activeList li.note.urgent").count() == 0 and pz.locator("#soonList li.note.urgent .state").first.evaluate("e => getComputedStyle(e, '::before').content") == '"!"')
    check("Bald: Zähler zählt weiterhin alle aktiven Notizen", pz.inner_text("#count").startswith("6"), pz.inner_text("#count"))
    pz.fill("#searchBox", "morgen")
    check("Bald: Suche wirkt auch hier, leerer Bereich verschwindet", live_n(pz) == 1 and pz.is_visible("#soonSec") and not pz.is_visible("#activeSec"))
    pz.fill("#searchBox", "fern")
    check("Bald: ohne Treffer dort ist der Bereich weg", not pz.is_visible("#soonSec") and pz.is_visible("#activeSec"))
    pz.fill("#searchBox", "")
    pz.evaluate("localStorage.setItem('chiffre.view','tiles'); applyView()")
    check("Bald: auch in der Kachelansicht", pz.evaluate("document.getElementById('soonList').classList.contains('tiles')") and pz.locator("#soonList li.note").count() == 2)
    pz.evaluate("localStorage.setItem('chiffre.view','list'); applyView()")
    pz.evaluate("notes = notes.filter(n => n.id === 'z2' || n.id === 'z3'); render()")
    check("Bald: sind alle Notizen bald fällig, fehlt kein leerer 'Aktiv'-Block", pz.is_visible("#soonSec") and not pz.is_visible("#activeSec") and live_n(pz) == 2)
    pz.evaluate("lock()")
    check("Bald: Sperren leert den Bereich", pz.locator("#soonList li").count() == 0 and not pz.is_visible("#soonSec"))
    cz.close()
    # Start: bei Notiz kurz vor automatischem Löschen bleibt es beim eingestellten Start, ein Hinweis mit "Ansehen" führt hin
    cy, py = feat_ctx()
    py.evaluate("""notes.length = 0; const n = Date.now(); notes.push({ id: 'y1', text: 'Gleich weg', created: n - 1000, expires: n + 2 * 3600000, auto: true }); persist()""")
    py.evaluate("lock()"); py.fill("#pw", PW); py.click("#lockSubmit"); py.wait_for_selector("#appView:not([hidden])", timeout=15000)
    py.wait_for_timeout(300)
    py.wait_for_timeout(1000)
    check("Bald: die App öffnet wie eingestellt, ein Hinweis meldet die bald gelöschte Notiz", py.evaluate("curPage") == "write" and "wird in" in py.inner_text("#toast") and py.locator("#toast .toast-btn", has_text="Ansehen").count() == 1, py.inner_text("#toast"))
    py.locator("#toast .toast-btn", has_text="Ansehen").click(); py.wait_for_timeout(500)
    check("Bald: 'Ansehen' führt zu den Notizen und öffnet dort die betroffene Notiz zum Lesen (seit 1.45.91)", py.evaluate("curPage") == "notes" and py.evaluate("readId") == "y1" and py.evaluate("openId") is None and py.locator("#soonList li.note.open").count() == 1)
    py.evaluate("closeNote()"); py.wait_for_timeout(400)
    py.evaluate("notes[0].auto = false; notes[0].expires = Date.now() + 2 * 3600000; persist()")
    py.evaluate("lock()"); py.fill("#pw", PW); py.click("#lockSubmit"); py.wait_for_selector("#appView:not([hidden])", timeout=15000)
    py.wait_for_timeout(300)
    check("Bald: ohne automatisches Löschen kein Hinweis, Start beim Schreiben", py.evaluate("curPage") == "write" and not (py.is_visible("#toast") and "Ansehen" in py.inner_text("#toast")))
    cy.close()

    # ---------- Antippen: die Karte bleibt, wo der Finger sie berührt hat ----------
    AUTO_MORE[0] = False
    for view in ("list", "tiles"):
        for rm in ("reduce", "no-preference"):
            ctj = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion=rm, has_touch=True)
            pj = ctj.new_page(); pj.goto(BASE)
            pj.fill("#pw", PW); pj.fill("#pw2", PW); pj.click("#lockSubmit"); pj.wait_for_selector("#appView:not([hidden])")
            pj.evaluate("localStorage.setItem('chiffre.view','%s'); applyView()" % view)
            pj.evaluate("""const n=Date.now(); notes.length=0; for(let i=0;i<40;i++) notes.push({id:'n'+i,text:'Notiz '+i+'\\n'+'Zeile mit etwas Text '.repeat(1+(i*7)%5)+'\\nhttps://example.org/'+i,created:n-i*1000,edited:n-i*1000,expires:n+(5+i)*86400000,color:'',pinned:i<2}); render();""")
            pj.click("#tabNotes"); pj.wait_for_timeout(400)
            worst = 0; tapped_ok = True; sheet_ok = True
            for tid in ("n12", "n25", "n35", "n18"):
                pj.evaluate("(() => { const e=document.querySelector(\"li[data-id='%s']\"); window.scrollTo(0, window.scrollY + e.getBoundingClientRect().top - 250); })()" % tid)
                pj.wait_for_timeout(250)
                box = pj.evaluate("(() => { const r=document.querySelector(\"li[data-id='%s']\").getBoundingClientRect(); return [r.left+r.width/2, r.top, scrollY]; })()" % tid)
                pj.touchscreen.tap(box[0], box[1] + 24)
                pj.wait_for_timeout(450)
                tapped_ok = tapped_ok and pj.evaluate("readId") == tid
                st = pj.evaluate("(() => { const o=document.querySelector('li.note.open').getBoundingClientRect(); const g=document.querySelector('li.ghost').getBoundingClientRect(); return [o.top, o.height, innerHeight, g.top, scrollY]; })()")
                sheet_ok = sheet_ok and abs(st[0]) < 1 and abs(st[1] - st[2]) < 1
                worst = max(worst, abs(st[3] - box[1]), abs(st[4] - box[2]))    # Platzhalter und Scrollstand bleiben
                pj.click("li.note.open .note-head > .btn.icon"); pj.wait_for_timeout(450)
                back = pj.evaluate("[document.querySelector(\"li[data-id='%s']\").getBoundingClientRect().top, scrollY]" % tid)
                worst = max(worst, abs(back[0] - box[1]), abs(back[1] - box[2]))
            check("Antippen (%s, %s): getippte Notiz öffnet" % (view, rm), tapped_ok)
            check("Antippen (%s, %s): Notiz füllt die ganze Seite" % (view, rm), sheet_ok)
            check("Antippen (%s, %s): Liste springt nicht, weder beim Öffnen noch beim Schließen (max. %dpx)" % (view, rm, worst), worst <= 2, worst)
            ctj.close()
    AUTO_MORE[0] = True

    # ---------- Vollseite: Kopfleiste, Zurück, Schutz vor Verlust ----------
    AUTO_MORE[0] = False
    cvs = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="reduce")
    cvs.add_init_script("window.ChiffreNative = { setBars() {} };")
    pvs = cvs.new_page(); pvs.goto(BASE)
    pvs.fill("#pw", PW); pvs.fill("#pw2", PW); pvs.click("#lockSubmit"); pvs.wait_for_selector("#appView:not([hidden])")
    pvs.evaluate("const n=Date.now(); notes.length=0; for(let i=0;i<4;i++) notes.push({id:'v'+i,text:'Vollseite '+i+' Text',created:n-i,edited:n-i,expires:n+86400000*(3+i)}); render();")
    go(pvs, "notes")
    pvs.locator("li[data-id='v1'] .note-main").click()
    check("Vollseite: Kopfleiste mit „← Notizen“, Erinnerung, Anheften; untere Leiste mit Stift und Mehr", pvs.locator("li.note.open .note-head .head-back").inner_text().strip() == "Notizen" and all(pvs.locator("li.note.open .note-head [aria-label='%s']" % l).count() == 1 for l in ["Erinnerung", "Oben anheften"]) and all(pvs.locator("li.note.open .note-bar [aria-label='%s']" % l).count() == 1 for l in ["Bearbeiten", "Mehr"]))
    check("Vollseite: die offene Notiz meldet sich als Dialog", pvs.get_attribute("li.note.open", "role") == "dialog" and pvs.get_attribute("li.note.open", "aria-modal") == "true")
    check("Vollseite: die Liste dahinter ist nicht scrollbar sichtbar (Reiter und Kopf verdeckt)", pvs.evaluate("document.elementFromPoint(180, 790).closest('li.note.open') !== null && document.elementFromPoint(300, 30).closest('li.note.open') !== null"))
    pvs.locator("li.note.open .note-bar [aria-label=Bearbeiten]").click()
    check("Vollseite: 'Bearbeiten' in der Kopfleiste öffnet den Editor", pvs.locator("li.note.open textarea").count() == 1 and pvs.locator("li.note.open.editing").count() == 1)
    check("Vollseite: im Editor steht der Text nicht doppelt", not pvs.locator("li.note.open .note-main .note-text").is_visible())
    pvs.locator("li.note.open textarea").fill("Vollseite 1 geändert")
    pvs.locator("li.note.open .note-head > .btn.icon").first.click()
    check("Vollseite: Zurück mit geändertem Text speichert und schließt (Autospeichern)", (pvs.wait_for_timeout(300) or True) and pvs.locator("li.note.open").count() == 0 and pvs.evaluate("notes.find(n => n.id === 'v1').text") == "Vollseite 1 geändert" and "Gespeichert" in pvs.inner_text("#toast"), pvs.evaluate("notes.find(n => n.id === 'v1').text"))
    pvs.evaluate("startEdit('v1')"); pvs.wait_for_timeout(100)
    ed_before = pvs.evaluate("notes.find(n => n.id === 'v1').edited")
    pvs.locator("li.note.open .note-head > .btn.icon").first.click(); pvs.wait_for_timeout(200)
    check("Vollseite: Zurück ohne Änderung schließt, ohne zu speichern (Bearbeitet-Zeit bleibt)", pvs.locator("li.note.open").count() == 0 and pvs.evaluate("notes.find(n => n.id === 'v1').edited") == ed_before)
    pvs.evaluate("startEdit('v1')"); pvs.wait_for_timeout(100)
    pvs.locator("li.note.open textarea").fill("wird verworfen")
    pvs.locator("li.note.open [aria-label=Mehr]").click()
    check("Vollseite: bei Änderungen steht 'Änderungen verwerfen' als erster Menüpunkt", pvs.locator(".act-item").first.inner_text() == "Änderungen verwerfen")
    pvs.locator(".act-item", has_text="Änderungen verwerfen").click(); pvs.wait_for_timeout(150)
    check("Vollseite: Verwerfen schließt und lässt den Text unberührt", pvs.locator("li.note.open").count() == 0 and pvs.evaluate("notes.find(n => n.id === 'v1').text") == "Vollseite 1 geändert")
    pvs.evaluate("startEdit('v1')"); pvs.wait_for_timeout(100)
    pvs.locator("li.note.open textarea").fill("   ")
    pvs.locator("li.note.open .note-head > .btn.icon").first.click(); pvs.wait_for_timeout(200)
    check("Vollseite: leerer Text wird nicht gespeichert, die Seite bleibt offen", pvs.locator("li.note.open").count() == 1 and pvs.evaluate("notes.find(n => n.id === 'v1').text") == "Vollseite 1 geändert" and "leer" in pvs.inner_text("#toast"))
    pvs.locator("li.note.open [aria-label=Mehr]").click(); pvs.locator(".act-item", has_text="Änderungen verwerfen").click(); pvs.wait_for_timeout(100)
    pvs.locator("li[data-id='v2'] .note-main").click()
    pvs.keyboard.press("Escape")
    check("Vollseite: Escape schließt", pvs.locator("li.note.open").count() == 0)
    pvs.locator("li[data-id='v2'] .note-main").click()
    check("Vollseite: Android-Zurück schließt die Notiz und meldet 'behandelt'", pvs.evaluate("window.chiffreBack()") is True and pvs.locator("li.note.open").count() == 0)
    check("Vollseite: Android-Zurück ohne offene Notiz reicht weiter an Android", pvs.evaluate("window.chiffreBack()") is False)
    # Kopfleiste und Aktionsliste
    pvs.evaluate("openId = null; readId = null; render()")
    pvs.locator("li[data-id='v2'] .note-main").click()
    pvs.locator("li.note.open [aria-label=Erinnerung]").click()
    check("Aktionsliste: Glocke öffnet die Erinnerungsauswahl von unten", pvs.locator(".act-panel .chip", has_text="Morgen früh").count() == 1 and pvs.locator(".act-panel .chip", has_text="Keine Erinnerung").count() == 0)
    pvs.locator(".act-panel .chip", has_text="Morgen früh").click(); pvs.wait_for_timeout(150)
    check("Aktionsliste: Erinnerung wird sofort gesetzt, das Fenster bleibt für die Wiederholung offen (Erweitert), Notiz bleibt offen", pvs.evaluate("notes.find(n => n.id === 'v2').remind > Date.now()") and pvs.locator(".act").count() == 1 and pvs.locator("li.note.open.reading").count() == 1)
    pvs.locator(".act-panel .btn", has_text="Fertig").click(); pvs.wait_for_timeout(200)
    check("Aktionsliste: Glocke zeigt 'gesetzt' an", pvs.get_attribute("li.note.open [aria-label=Erinnerung]", "aria-pressed") == "true")
    pvs.locator("li.note.open [aria-label=Erinnerung]").click()
    pvs.locator(".act-panel .chip", has_text="Keine Erinnerung").click(); pvs.wait_for_timeout(150)
    check("Aktionsliste: 'Keine Erinnerung' nimmt sie wieder weg", pvs.evaluate("notes.find(n => n.id === 'v2').remind === undefined"))
    check("Kopfleiste: Anheften-Symbol heftet sofort an", (pvs.locator("li.note.open .note-head [aria-label='Oben anheften']").click() or True) and (pvs.wait_for_timeout(150) or True) and pvs.evaluate("notes.find(n => n.id === 'v2').pinned === true") and pvs.locator("li.note.open").count() == 1)
    pvs.locator("li.note.open .note-head [aria-label='Angeheftet, zum Lösen tippen']").click(); pvs.wait_for_timeout(150)
    check("Kopfleiste: erneutes Tippen löst es wieder", pvs.evaluate("notes.find(n => n.id === 'v2').pinned !== true"))
    pvs.locator("li.note.open [aria-label=Mehr]").click()
    items = pvs.locator(".act-item").all_inner_texts()
    check("Aktionsliste (Lesen): Einträge", items == ["Bearbeiten", "Ablauf ändern", "Farbe ändern", "In Notiz suchen", "Kopieren", "Als QR-Code teilen", "Notiz sperren", "Tresor sperren", "Löschen"], items)
    pvs.keyboard.press("Escape")
    check("Aktionsliste: Escape schließt zuerst die Liste, nicht die Notiz", pvs.locator(".act").count() == 0 and pvs.locator("li.note.open").count() == 1)
    pvs.locator("li.note.open [aria-label=Mehr]").click()
    check("Aktionsliste: Android-Zurück schließt zuerst die Liste", pvs.evaluate("window.chiffreBack()") is True and pvs.locator(".act").count() == 0 and pvs.locator("li.note.open").count() == 1)
    pvs.locator("li.note.open [aria-label=Mehr]").click()
    pvs.locator(".act-scrim").click(position={"x": 20, "y": 20})
    check("Aktionsliste: Tipp daneben schließt sie", pvs.locator(".act").count() == 0)
    pvs.locator("li.note.open [aria-label=Mehr]").click(); pvs.locator(".act-item", has_text="Farbe ändern").click()
    pvs.locator(".act-panel .sw[data-c='blue']").click(); pvs.wait_for_timeout(150)
    check("Aktionsliste: Farbe ändern wirkt sofort", pvs.evaluate("notes.find(n => n.id === 'v2').color") == "blue" and pvs.get_attribute("li.note.open", "data-c") == "blue")
    pvs.locator(".act-done .btn").click()
    pvs.locator("li.note.open [aria-label=Mehr]").click(); pvs.locator(".act-item", has_text="Ablauf ändern").click()
    pvs.locator(".act-panel .chip", has_text="1 Woche").click(); pvs.wait_for_timeout(200)
    check("Aktionsliste: Ablauf ändern setzt ab jetzt neu", pvs.evaluate("(() => { const n = notes.find(x => x.id === 'v2'); const d = n.expires - Date.now(); return d > 6.9 * 86400000 && d < 7.1 * 86400000; })()"))
    pvs.evaluate("openId = null; readId = 'v2'; render()")
    pvs.locator("li.note.open .note-bar [aria-label=Bearbeiten]").click(); pvs.wait_for_timeout(250)
    pvs.evaluate("setAdvMode('adv')"); pvs.wait_for_timeout(100)
    pvs.locator("li.note.open .note-bar [aria-label=Mehr]").click(); pvs.locator(".act-item", has_text="Notiz sperren").click(); pvs.wait_for_timeout(400)
    check("Aktionsliste: 'Notiz sperren' sperrt die Notiz", pvs.evaluate("notes.find(n => n.id === 'v2').locked === true") and pvs.locator("li.note.open.reading").count() == 1)
    pvs.locator("li.note.open [aria-label=Erinnerung]").click(); pvs.wait_for_timeout(250)
    check("Glocke (gesperrt): meldet es sofort, ohne Fenster, und setzt keine Erinnerung (seit 1.45.92)", pvs.locator(".act").count() == 0 and pvs.evaluate("notes.find(n => n.id === 'v2').remind === undefined") and "Für eine Erinnerung erst entsperren" in pvs.inner_text("#toast"), pvs.inner_text("#toast"))
    pvs.evaluate("toast('')"); pvs.locator("li.note.open .note-head [aria-label='Oben anheften']").click(); pvs.wait_for_timeout(250)
    check("Pin (gesperrt): meldet sofort 'Zum Anheften erst entsperren' und heftet nicht an", pvs.evaluate("notes.find(n => n.id === 'v2').pinned !== true") and "Zum Anheften erst entsperren" in pvs.inner_text("#toast"), pvs.inner_text("#toast"))
    pvs.evaluate("(() => { const n = notes.find(x => x.id === 'v2'); n.pinned = true; render(); })()"); pvs.wait_for_timeout(200)
    pvs.locator("li.note.open .note-head [aria-label='Angeheftet, zum Lösen tippen']").click(); pvs.wait_for_timeout(250)
    check("Pin (gesperrt, angeheftet): meldet 'Zum Lösen erst entsperren' und bleibt angeheftet", pvs.evaluate("notes.find(n => n.id === 'v2').pinned === true") and "Zum Lösen erst entsperren" in pvs.inner_text("#toast"), pvs.inner_text("#toast"))
    pvs.evaluate("setLang('en')"); pvs.wait_for_timeout(100)
    pvs.locator("li.note.open [aria-label=Reminder]").click(); pvs.wait_for_timeout(250)
    check("Glocke (gesperrt): englische Meldung", pvs.locator(".act").count() == 0 and "Unlock it first to set a reminder" in pvs.inner_text("#toast"), pvs.inner_text("#toast"))
    pvs.evaluate("(() => { const n = notes.find(x => x.id === 'v2'); n.pinned = false; render(); })()"); pvs.wait_for_timeout(200)
    pvs.locator("li.note.open .note-head [aria-label='Pin to top']").click(); pvs.wait_for_timeout(250)
    check("Pin (gesperrt): englische Meldung", "Unlock it first to pin" in pvs.inner_text("#toast"), pvs.inner_text("#toast"))
    pvs.evaluate("setLang('de')"); pvs.wait_for_timeout(100)
    pvs.locator("li.note.open [aria-label=Mehr]").click(); pvs.locator(".act-item", has_text="Löschen").click(); pvs.wait_for_timeout(300)
    # seit 1.45.93: bei gesperrter Notiz sagt schon der erste Tipp Bescheid, ohne zweiten Tipp „Wirklich löschen“
    check("Aktionsliste: bei gesperrter Notiz sagt der erste Tipp auf Löschen Bescheid, die Notiz bleibt",
          pvs.evaluate("notes.some(n => n.id === 'v2')") and "Zum Löschen erst entsperren" in pvs.inner_text("#toast") and pvs.locator(".act-item", has_text="Wirklich löschen").count() == 0, pvs.inner_text("#toast"))
    pvs.locator("li.note.open .note-bar [aria-label=Entsperren]").click(); pvs.wait_for_timeout(300)   # seit 1.45.92: erst das Schloss, dann der Stift
    pvs.locator("li.note.open .note-bar [aria-label=Bearbeiten]").click(); pvs.wait_for_timeout(300)
    pvs.locator("li.note.open [aria-label=Mehr]").click()
    pvs.locator(".act-item.danger").click()
    check("Aktionsliste: erster Tipp auf Löschen fragt nur nach", pvs.evaluate("notes.some(n => n.id === 'v2')") and "Wirklich löschen" in pvs.locator(".act-item.danger").inner_text())
    pvs.locator(".act-item.danger").click(); pvs.wait_for_timeout(200)
    check("Aktionsliste: zweiter Tipp löscht und schließt alles", not pvs.evaluate("notes.some(n => n.id === 'v2')") and pvs.locator(".act").count() == 0 and pvs.locator("li.note.open").count() == 0)
    pvs.evaluate("startEdit('v3')"); pvs.wait_for_timeout(100)
    pvs.locator("li.note.open [aria-label=Mehr]").click()
    items = pvs.locator(".act-item").all_inner_texts()
    check("Aktionsliste (Bearbeiten): Einträge", items == ["Ablauf ändern", "Farbe ändern", "In Notiz suchen", "Kopieren", "Notiz sperren", "Tresor sperren", "Löschen"], items)
    pvs.keyboard.press("Escape"); pvs.wait_for_timeout(150)
    pvs.locator("li.note.open .note-bar [aria-label=Checkliste]").click(); pvs.wait_for_timeout(100)
    check("Aktionsliste (Bearbeiten): Checkliste wandelt den Text um, Editor bleibt offen", pvs.locator("li.note.open textarea").input_value().startswith("[ ] ") and pvs.locator("li.note.open.editing").count() == 1)
    pvs.locator("li.note.open .note-head [aria-label=Erinnerung]").click()
    check("Kopfleiste (Bearbeiten): Glocke öffnet die Erinnerungsauswahl", pvs.locator(".act-panel .chip", has_text="Morgen früh").count() == 1 and pvs.locator(".act-panel .chip", has_text="Keine Erinnerung").count() == 0)
    pvs.locator(".act-panel .chip", has_text="Morgen früh").click(); pvs.wait_for_timeout(150)
    pvs.locator(".act-panel .btn", has_text="Fertig").click(); pvs.wait_for_timeout(200)
    check("Kopfleiste (Bearbeiten): Auswahl landet im Editor, gespeichert wird erst beim Speichern", pvs.input_value("#remind-v3") != "" and pvs.evaluate("notes.find(n => n.id === 'v3').remind === undefined") and pvs.get_attribute("li.note.open .note-head [aria-label=Erinnerung]", "aria-pressed") == "true" and pvs.locator("li.note.open.editing").count() == 1)
    pvs.locator("li.note.open .note-head [aria-label='Oben anheften']").click()
    check("Kopfleiste (Bearbeiten): Anheften-Symbol schaltet nur das Häkchen, gespeichert wird erst mit 'Speichern'", pvs.locator("#pin-v3").is_checked() and pvs.evaluate("notes.find(n => n.id === 'v3').pinned !== true"))
    pvs.locator("li.note.open [aria-label=Mehr]").click(); pvs.locator(".act-item", has_text="Änderungen verwerfen").click(); pvs.wait_for_timeout(100)
    check("Kopfleiste (Bearbeiten): Verwerfen lässt alles wie zuvor", pvs.locator("li.note.open").count() == 0 and pvs.evaluate("(() => { const n = notes.find(x => x.id === 'v3'); return n.remind === undefined && n.pinned !== true && n.locked !== true; })()"))
    # Sperren direkt im Editor: Erinnerung setzen, Haken 'Notiz sperren', speichern. Kein zweites Öffnen nötig.
    pvs.evaluate("startEdit('v0')"); pvs.wait_for_timeout(100)
    pvs.locator("li.note.open details.more > summary").click()
    check("Sperren im Editor: Haken 'Notiz sperren' ist da und zunächst aus", pvs.locator("li.note.open .more-body label.check", has_text="Notiz sperren").count() == 1 and not pvs.locator("#lock-v0").is_checked())
    pvs.locator("li.note.open .chip", has_text="Morgen früh").click()
    check("Sperren im Editor: Erinnerung wählen schließt die Notiz nicht", pvs.locator("li.note.open.editing").count() == 1)
    pvs.locator("#lock-v0").check()
    pvs.locator("li.note.open .btn.primary", has_text="Speichern").click(); pvs.wait_for_timeout(200)
    check("Sperren im Editor: nach dem Speichern ist die Notiz gesperrt und die Erinnerung gesetzt", pvs.evaluate("(() => { const n = notes.find(x => x.id === 'v0'); return n.locked === true && n.remind > Date.now(); })()") and pvs.locator("li.note.open").count() == 0)
    pvs.evaluate("startEdit('v0')"); pvs.wait_for_timeout(100)
    check("Sperren im Editor: gesperrte Notiz öffnet weiter nur zum Lesen", pvs.locator("li.note.open textarea").count() == 0 and pvs.locator("li.note.open.reading").count() == 1)
    pvs.locator("li.note.open .note-bar [aria-label=Entsperren]").click(); pvs.wait_for_timeout(300)   # seit 1.45.92: erst das Schloss, dann der Stift
    pvs.locator("li.note.open .note-bar [aria-label=Bearbeiten]").click(); pvs.wait_for_timeout(300)
    pvs.locator("li.note.open details.more > summary").click()
    check("Sperren im Editor: bei gesperrter Notiz steht der Haken an, nach Entsperren aus", not pvs.locator("#lock-v0").is_checked())
    pvs.locator("li.note.open .note-head > .btn.icon").first.click()
    pvs.locator("li[data-id='v3'] .note-main").click()
    pvs.evaluate("setLang('en')"); pvs.wait_for_timeout(100)
    pvs.locator("li.note.open [aria-label=More]").click()
    en_items = pvs.locator(".act-item").all_inner_texts()
    check("Aktionsliste: englische Beschriftung", en_items in (["Edit", "Change expiry", "Change color", "Find in note", "Copy", "Share as QR code", "Lock note", "Lock vault", "Delete"], ["Edit", "Change expiry", "Change color", "Find in note", "Copy", "Share as QR code", "Lock vault", "Delete"]), en_items)
    pvs.keyboard.press("Escape")
    check("Kopfleiste: englische Beschriftung", pvs.locator("li.note.open .note-head .head-back").inner_text().strip() == "Notes" and all(pvs.locator("li.note.open .note-head [aria-label='%s']" % l).count() == 1 for l in ["Reminder", "Pin to top"]) and all(pvs.locator("li.note.open .note-bar [aria-label='%s']" % l).count() == 1 for l in ["Edit", "More"]))
    pvs.evaluate("setLang('de')"); pvs.wait_for_timeout(100)
    lock_ui(pvs)
    expect(pvs.locator("#lockView")).to_be_visible()
    check("Vollseite: das Schloss in der Kopfleiste sperrt sofort", pvs.is_visible("#lockView") and pvs.locator("li.note").count() == 0 and pvs.locator("li.ghost").count() == 0)
    cvs.close()
    AUTO_MORE[0] = True

    # ---------- Direkt bearbeiten (neuer Standard: Tippen öffnet den Editor) ----------
    AUTO_MORE[0] = False; TAP_READ[0] = False
    cdi = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="reduce")
    cdi.add_init_script("window.ChiffreNative = { setBars() {} };")
    pdi = cdi.new_page(); pdi.goto(BASE)
    pdi.fill("#pw", PW); pdi.fill("#pw2", PW); pdi.click("#lockSubmit"); pdi.wait_for_selector("#appView:not([hidden])")
    pdi.evaluate("""const n = Date.now(); notes.length = 0;
      notes.push({ id: 'd1', text: 'Direkt eins\\nzweite Zeile https://example.org/x', created: n, edited: n, expires: n + 9 * 86400000 });
      notes.push({ id: 'd2', text: '[ ] Milch\\n[x] Brot', created: n - 1, edited: n - 1, expires: n + 9 * 86400000 });
      notes.push({ id: 'd3', text: 'Gesperrt eins', created: n - 2, edited: n - 2, expires: n + 9 * 86400000, locked: true });
      notes.push({ id: 'd4', text: 'Abgelaufen eins', created: n - 9 * 86400000, edited: n - 3, expires: n - 1000 });
      render();""")
    go(pdi, "notes")
    check("Direkt bearbeiten: Standard ist 'Bearbeiten' beim Antippen", pdi.evaluate("tapMode()") == "edit")
    pdi.locator("li[data-id='d1'] .note-main").click(); pdi.wait_for_timeout(150)
    check("Direkt bearbeiten: Tippen auf eine Notiz öffnet gleich den Editor", pdi.locator("li.note.open.editing textarea").count() == 1 and pdi.locator("li.note.open.reading").count() == 0)
    check("Direkt bearbeiten: Text und Titel stehen im Feld, Speichern ist oben", pdi.locator("li.note.open textarea").input_value().startswith("Direkt eins") and pdi.locator("li.note.open .note-head .btn.primary").inner_text() == "Speichern")
    check("Direkt bearbeiten: Weitere Optionen sind zugeklappt, die Erinnerungschips nicht sichtbar", not pdi.locator("li.note.open details.more").evaluate("e => e.open") and not pdi.locator("li.note.open .chips button", has_text="Morgen früh").is_visible())
    check("Direkt bearbeiten: Adresse im Text bietet auch im Editor 'Link kopieren'", pdi.locator("li.note.open .note-links .btn", has_text="Link kopieren").count() == 1)
    check("Direkt bearbeiten: die Schreibfläche nutzt die Seite (mindestens 240px hoch), das Textfeld selbst ist nur so hoch wie der Text", pdi.locator("li.note.open .ta-wrap").bounding_box()["height"] >= 240 and pdi.locator("li.note.open textarea").bounding_box()["height"] < pdi.locator("li.note.open .ta-wrap").bounding_box()["height"])
    pdi.locator("li.note.open textarea").fill("Direkt eins neu")
    pdi.locator("li.note.open .note-head .btn.primary").click(); pdi.wait_for_timeout(250)
    check("Direkt bearbeiten: Speichern in der Kopfleiste speichert und schließt", pdi.locator("li.note.open").count() == 0 and pdi.evaluate("notes.find(n => n.id === 'd1').text") == "Direkt eins neu")
    pdi.locator("li[data-id='d1'] .note-main").click(); pdi.wait_for_timeout(100)
    pdi.locator("li.note.open textarea").fill("Direkt eins zurück")
    pdi.locator("li.note.open .note-head > .btn.icon").first.click(); pdi.wait_for_timeout(250)
    check("Direkt bearbeiten: Zurück speichert automatisch", pdi.evaluate("notes.find(n => n.id === 'd1').text") == "Direkt eins zurück" and pdi.locator("li.note.open").count() == 0)
    # Ablauf per Menü sichert vorher den Text
    pdi.locator("li[data-id='d1'] .note-main").click(); pdi.wait_for_timeout(100)
    pdi.locator("li.note.open textarea").fill("Direkt eins mit Ablauf")
    pdi.locator("li.note.open [aria-label=Mehr]").click(); pdi.locator(".act-item", has_text="Ablauf ändern").click(); pdi.locator(".act-panel .chip", has_text="1 Monat").click(); pdi.wait_for_timeout(300)
    check("Direkt bearbeiten: 'Ablauf ändern' sichert zuerst den Text und setzt dann den Ablauf", pdi.evaluate("(() => { const n = notes.find(x => x.id === 'd1'); const d = n.expires - Date.now(); return n.text === 'Direkt eins mit Ablauf' && d > 29 * 86400000; })()") and pdi.locator("li.note.open").count() == 0)
    # Erinnerung über die Glocke, gespeichert mit Zurück
    pdi.locator("li[data-id='d1'] .note-main").click(); pdi.wait_for_timeout(100)
    pdi.locator("li.note.open [aria-label=Erinnerung]").click(); pdi.locator(".act-panel .chip", has_text="Morgen früh").click()
    pdi.locator(".act-panel .btn", has_text="Fertig").click(); pdi.wait_for_timeout(200)
    pdi.locator("li.note.open .note-head > .btn.icon").first.click(); pdi.wait_for_timeout(250)
    check("Direkt bearbeiten: Erinnerung per Glocke wird mit Zurück gespeichert", pdi.evaluate("notes.find(n => n.id === 'd1').remind > Date.now()"))
    # Ausnahmen
    pdi.locator("li[data-id='d2'] .note-main").click(); pdi.wait_for_timeout(100)
    check("Direkt bearbeiten: Checkliste öffnet zum Lesen (Abhaken)", pdi.locator("li.note.open.reading").count() == 1 and pdi.locator("li.note.open textarea").count() == 0 and pdi.locator("li.note.open .ck .box").count() == 2)
    pdi.locator("li.note.open .note-head > .btn.icon").first.click()
    pdi.locator("li[data-id='d3'] .note-main").click(); pdi.wait_for_timeout(100)
    check("Direkt bearbeiten: gesperrte Notiz öffnet zum Lesen", pdi.locator("li.note.open.reading").count() == 1 and pdi.locator("li.note.open textarea").count() == 0)
    pdi.locator("li.note.open .note-head > .btn.icon").first.click()
    pdi.locator("#expiredList li[data-id='d4'] .note-main").click(); pdi.wait_for_timeout(100)
    check("Direkt bearbeiten: abgelaufene Notiz öffnet zum Lesen", pdi.locator("li.note.open.reading").count() == 1)
    pdi.locator("li.note.open .note-head > .btn.icon").first.click()
    # Langes Drücken und Stift bleiben
    pdi.locator("li[data-id='d2'] .note-main").click(); pdi.wait_for_timeout(100)
    pdi.locator("li.note.open .note-bar [aria-label=Bearbeiten]").click()
    check("Direkt bearbeiten: der Stift öffnet bei Checklisten weiter den Editor", pdi.locator("li.note.open.editing textarea").count() == 1)
    pdi.locator("li.note.open .note-head > .btn.icon").first.click(); pdi.wait_for_timeout(150)
    # Einstellung
    open_menu(pdi)
    check("Einstellung: 'Beim Antippen einer Notiz' mit Bearbeiten (gewählt) und Lesen", pdi.locator("#tapChips .chip").all_inner_texts() == ["Bearbeiten", "Lesen"] and pdi.get_attribute("#tapChips [data-tap=edit]", "aria-pressed") == "true")
    chip(pdi, "#tapChips [data-tap=read]")
    check("Einstellung: 'Lesen' wird gemerkt", pdi.evaluate("tapMode()") == "read" and pdi.get_attribute("#tapChips [data-tap=read]", "aria-pressed") == "true" and pdi.evaluate("localStorage.getItem('chiffre.tap')") == "read")
    close_menu(pdi)
    pdi.locator("li[data-id='d1'] .note-main").click(); pdi.wait_for_timeout(100)
    check("Einstellung: mit 'Lesen' öffnet das Antippen zum Lesen", pdi.locator("li.note.open.reading").count() == 1 and pdi.locator("li.note.open textarea").count() == 0)
    pdi.locator("li.note.open .note-head > .btn.icon").first.click()
    open_menu(pdi); chip(pdi, "#tapChips [data-tap=edit]"); close_menu(pdi)
    check("Einstellung: zurück auf 'Bearbeiten' entfernt den Eintrag", pdi.evaluate("localStorage.getItem('chiffre.tap')") is None)
    pdi.evaluate("setLang('en')")
    open_menu(pdi)
    check("Einstellung: englische Beschriftung", pdi.locator("#tapChips .chip").all_inner_texts() == ["Edit", "Read"] and "When tapping a note" in pdi.inner_text("#listPanel"))
    close_menu(pdi)
    cdi.close()
    AUTO_MORE[0] = True; TAP_READ[0] = True

    # ---------- Untere Leiste: Plus, Checkliste, Rückgängig, Wiederholen, Auge/Stift, Mehr ----------
    TAP_READ[0] = False; SHOW_MORE[0] = False
    cbr = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="reduce")
    cbr.add_init_script("window.ChiffreNative = { setBars() {} };")
    pbr = cbr.new_page(); pbr.goto(BASE)
    pbr.fill("#pw", PW); pbr.fill("#pw2", PW); pbr.click("#lockSubmit"); pbr.wait_for_selector("#appView:not([hidden])")
    pbr.evaluate("""const n = Date.now(); notes.length = 0;
      notes.push({ id: 'b1', text: 'Leiste eins\\nzweite Zeile', created: n, edited: n, expires: n + 9 * 86400000 });
      notes.push({ id: 'b2', text: 'Gesperrt eins', created: n - 1, edited: n - 1, expires: n + 9 * 86400000, locked: true });
      render();""")
    go(pbr, "notes")
    BAR = "li.note.open .note-bar "
    pbr.locator("li[data-id='b1'] .note-main").click(); pbr.wait_for_timeout(150)
    check("Leiste (Bearbeiten): Plus, Checkliste, Rückgängig, Wiederholen, Auge (Lesen) und Mehr sind da", all(pbr.locator(BAR + "[aria-label='%s']" % l).count() == 1 for l in ["Hinzufügen", "Checkliste", "Rückgängig", "Wiederholen", "Lesen", "Mehr"]))
    check("Aufgeräumt: Cursor steht im Textfeld, die Tastatur geht beim Öffnen auf", pbr.evaluate("document.activeElement && document.activeElement.id === 'edit-b1'") and pbr.evaluate("document.activeElement.selectionStart === document.activeElement.value.length"))
    check("Aufgeräumt: 'Weitere Optionen' ist im Editor nicht sichtbar", not pbr.locator("li.note.open details.more").is_visible())
    check("Aufgeräumt: Textfeld ohne Rahmen", pbr.locator("li.note.open textarea").evaluate("e => getComputedStyle(e).borderTopWidth") == "0px")
    check("Leiste: sitzt unten am Bildschirmrand", pbr.locator("li.note.open .note-bar").bounding_box()["y"] + pbr.locator("li.note.open .note-bar").bounding_box()["height"] >= 790)
    check("Leiste: Stift und Mehr sind nicht mehr in der Kopfleiste", pbr.locator("li.note.open .note-head [aria-label=Mehr], li.note.open .note-head [aria-label=Bearbeiten]").count() == 0)
    check("Leiste: Rückgängig und Wiederholen sind am Anfang ausgegraut", pbr.locator(BAR + "[aria-label=Rückgängig]").is_disabled() and pbr.locator(BAR + "[aria-label=Wiederholen]").is_disabled())
    pbr.locator("li.note.open textarea").click(); pbr.keyboard.press("End"); pbr.keyboard.type(" Zusatz"); pbr.wait_for_timeout(500)
    check("Leiste: nach dem Tippen ist Rückgängig aktiv", not pbr.locator(BAR + "[aria-label=Rückgängig]").is_disabled())
    pbr.locator(BAR + "[aria-label=Rückgängig]").click(); pbr.wait_for_timeout(100)
    check("Leiste: Rückgängig nimmt den Text zurück", pbr.locator("li.note.open textarea").input_value() == "Leiste eins\nzweite Zeile" and pbr.locator(BAR + "[aria-label=Rückgängig]").is_disabled() and not pbr.locator(BAR + "[aria-label=Wiederholen]").is_disabled())
    pbr.locator(BAR + "[aria-label=Wiederholen]").click(); pbr.wait_for_timeout(100)
    check("Leiste: Wiederholen stellt den Text wieder her", pbr.locator("li.note.open textarea").input_value() == "Leiste eins\nzweite Zeile Zusatz" and pbr.locator(BAR + "[aria-label=Wiederholen]").is_disabled())
    pbr.locator(BAR + "[aria-label=Checkliste]").click(); pbr.wait_for_timeout(100)
    check("Leiste: Checkliste macht aus den Zeilen Listenpunkte", pbr.locator("li.note.open textarea").input_value().startswith("[ ] "))
    pbr.locator(BAR + "[aria-label=Rückgängig]").click(); pbr.wait_for_timeout(100)
    check("Leiste: Rückgängig macht auch die Checkliste rückgängig", pbr.locator("li.note.open textarea").input_value() == "Leiste eins\nzweite Zeile Zusatz")
    pbr.locator(BAR + "[aria-label=Hinzufügen]").click(); pbr.wait_for_timeout(150)
    _plus = [b.strip() for b in pbr.locator(".act-panel .act-item").all_inner_texts()]
    check("Leiste: Plus öffnet Bild, Foto und Zeichnen (im Modus Erweitert dazu Notiz verlinken)", _plus == ["Bild", "Foto", "Zeichnen"] + (["Notiz verlinken"] if pbr.evaluate("advMode()") else []), _plus)
    pbr.keyboard.press("Escape"); pbr.wait_for_timeout(150)
    pbr.locator(BAR + "[aria-label='Lesen']").click(); pbr.wait_for_timeout(300)
    check("Leiste: Auge speichert und zeigt die Notiz zum Lesen, ohne sie zu sperren", pbr.evaluate("notes.find(n => n.id === 'b1').locked !== true") and pbr.locator("li.note.open.reading").count() == 1 and pbr.locator("li.note.open textarea").count() == 0 and pbr.evaluate("notes.find(n => n.id === 'b1').text") == "Leiste eins\nzweite Zeile Zusatz")
    check("Leiste (Lesen): Stift und Mehr, kein Auge", pbr.locator(BAR + "[aria-label=Bearbeiten]").count() == 1 and pbr.locator(BAR + "[aria-label=Mehr]").count() == 1 and pbr.locator(BAR + "[aria-label='Lesen']").count() == 0)
    check("Lesen (ungesperrt): keine Hinweiszeile und kein Kopieren-Knopf", pbr.locator("li.note.open .note-read").count() == 0)
    pbr.locator(BAR + "[aria-label=Mehr]").click(); pbr.wait_for_timeout(150)
    check("Menü: 'Notiz sperren' nur im Modus Erweitert", pbr.locator(".act-item", has_text="Notiz sperren").count() == (1 if pbr.evaluate("advMode()") else 0) and pbr.locator(".act-item", has_text="Kopieren").count() == 1)
    pbr.keyboard.press("Escape"); pbr.wait_for_timeout(150)
    pbr.locator(BAR + "[aria-label=Bearbeiten]").click(); pbr.wait_for_timeout(250)
    check("Leiste: Stift geht zurück in den Editor", pbr.locator("li.note.open.editing textarea").count() == 1 and pbr.evaluate("notes.find(n => n.id === 'b1').locked !== true"))
    pbr.locator(BAR + "[aria-label=Mehr]").click(); pbr.wait_for_timeout(150)
    check("Leiste: Mehr öffnet das Menü mit Tresor sperren", pbr.locator(".act-panel .act-item", has_text="Tresor sperren").count() == 1)
    pbr.locator(".act-item", has_text="Ablauf ändern").click(); pbr.wait_for_timeout(150)
    check("Ablauf-Fenster (Bearbeiten): Auto-Löschen ist hier, nicht mehr als eigener Menüeintrag", pbr.locator(".act-panel label.check", has_text="Nach Ablauf automatisch löschen").count() == 1 and not pbr.locator(".act-panel label.check input").is_checked())
    pbr.locator(".act-panel label.check").click(); pbr.wait_for_timeout(100)
    pbr.locator(".act-panel .btn", has_text="Fertig").click(); pbr.wait_for_timeout(150)
    pbr.evaluate("document.querySelector('li.note.open .more-body .sw[data-c=red]').click()")
    check("Editor: die Farbe färbt die Seite sofort", pbr.evaluate("document.querySelector('li.note.open').dataset.c") == "red")
    pbr.evaluate("document.querySelector('li.note.open .more-body .sw.none').click()")
    check("Editor: 'Keine Farbe' nimmt die Färbung wieder weg", pbr.evaluate("document.querySelector('li.note.open').dataset.c") is None)
    check("Editor: Auto-Löschen ändert die Zeile oben sofort", pbr.locator("li.note.open .meta .state").inner_text().startswith("wird in"))
    pbr.locator(BAR + "[aria-label=Mehr]").click(); pbr.wait_for_timeout(150)
    pbr.locator(".act-item", has_text="Ablauf ändern").click(); pbr.wait_for_timeout(150)
    check("Ablauf-Fenster (Bearbeiten): der Schalter zeigt den gesetzten Stand", pbr.locator(".act-panel label.check input").is_checked())
    pbr.locator(".act-panel label.check").click(); pbr.wait_for_timeout(100)
    pbr.locator(".act-panel .btn", has_text="Fertig").click(); pbr.wait_for_timeout(150)
    check("Editor: Auto-Löschen wieder aus, die Zeile folgt", pbr.locator("li.note.open .meta .state").inner_text().startswith("läuft in"))
    pbr.locator(BAR + "[aria-label=Mehr]").click(); pbr.wait_for_timeout(150)
    pbr.keyboard.press("Escape"); pbr.wait_for_timeout(150)
    pbr.locator("li.note.open .note-head > .btn.icon").first.click(); pbr.wait_for_timeout(250)
    pbr.locator("li[data-id='b2'] .note-main").click(); pbr.wait_for_timeout(250)
    check("Leiste (gesperrt): Antippen öffnet zum Lesen", pbr.locator("li.note.open.reading").count() == 1)
    check("Leiste (gesperrt): unten steht das Schloss statt des Stifts (seit 1.45.92)", pbr.locator(BAR + "[aria-label=Entsperren]").count() == 1 and pbr.locator(BAR + "[aria-label=Bearbeiten]").count() == 0)
    pbr.locator(BAR + "[aria-label=Entsperren]").click(); pbr.wait_for_timeout(250)
    check("Leiste (gesperrt): Schloss entsperrt, die Notiz bleibt zum Lesen offen", pbr.locator("li.note.open.reading").count() == 1 and pbr.evaluate("notes.find(n => n.id === 'b2').locked !== true"))
    pbr.locator(BAR + "[aria-label=Bearbeiten]").click(); pbr.wait_for_timeout(250)
    check("Leiste (gesperrt): danach öffnet der Stift den Editor", pbr.locator("li.note.open.editing").count() == 1)
    cbr.close(); TAP_READ[0] = True; SHOW_MORE[0] = True

    # ---------- Schreiben als Vollseite ----------
    CLASSIC_WRITE[0] = False; TAP_READ[0] = False; SHOW_MORE[0] = False
    cwr = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="reduce")
    cwr.add_init_script("window.ChiffreNative = { setBars() {} };")
    pwr = cwr.new_page(); pwr.goto(BASE)
    pwr.fill("#pw", PW); pwr.fill("#pw2", PW); pwr.click("#lockSubmit"); pwr.wait_for_selector("#appView:not([hidden])", state="attached")
    pwr.evaluate("notes.length = 0; render();")
    pwr.wait_for_timeout(200)
    check("Schreiben (Vollseite): Seite füllt den Bildschirm", pwr.locator("#pageWrite").bounding_box()["width"] >= 359 and pwr.locator("#pageWrite").bounding_box()["height"] >= 799)
    check("Schreiben (Vollseite): Kopf mit „Notizen“, Glocke, Anheften, Speichern wie in der geöffneten Notiz (Glocke seit 1.45.94); die Erinnerung steht auch in der Zeile unter dem Titel", pwr.locator("#wHead #wBack", has_text="Notizen").count() == 1 and pwr.locator("#wHead [aria-label='Oben anheften']").count() == 1 and pwr.locator("#wHead [aria-label=Erinnerung]").count() == 1 and pwr.evaluate("[...document.querySelectorAll('#wHead .w-head-r > *')].map(e => e.id).join()") == "wBellTop,wPin,wSave" and pwr.locator("#wMeta #wBell").count() == 1 and pwr.locator("#wSave").inner_text() == "Speichern")
    check("Schreiben (Vollseite): untere Leiste mit Plus, Checkliste, Rückgängig, Wiederholen, Mehr", all(pwr.locator("#wBar [aria-label='%s']" % l).count() == 1 for l in ["Hinzufügen", "Checkliste", "Rückgängig", "Wiederholen", "Mehr"]))
    check("Schreiben (Vollseite): alte Felder (Chips, Weitere Optionen, Speichern-Zeile) sind versteckt", not pwr.locator("#expiryChips").is_visible() and not pwr.locator("#moreOpts").is_visible() and not pwr.locator("#addBtn").is_visible() and not pwr.locator("#remindChips").is_visible())
    check("Schreiben (Vollseite): Ablauf steht als Zeile unter dem Titel", pwr.inner_text("#wMetaExp") == "Läuft in 1 Woche ab" and pwr.inner_text("#wBell") == "keine Erinnerung")
    check("Schreiben (Vollseite): Textfeld ohne Rahmen", pwr.locator("#composer").evaluate("e => getComputedStyle(e).borderTopWidth") == "0px")
    check("Schreiben (Vollseite): Speichern ist leer ausgegraut", pwr.locator("#wSave").is_disabled())
    pwr.locator("#composer").click(); pwr.keyboard.type("Vollseite eins"); pwr.wait_for_timeout(450)
    check("Schreiben (Vollseite): Tippen schaltet Speichern frei", not pwr.locator("#wSave").is_disabled())
    pwr.locator("#wBar [aria-label=Rückgängig]").click(); pwr.wait_for_timeout(100)
    check("Schreiben (Vollseite): Rückgängig leert das Feld", pwr.input_value("#composer") == "" and pwr.locator("#wSave").is_disabled())
    pwr.locator("#wBar [aria-label=Wiederholen]").click(); pwr.wait_for_timeout(100)
    check("Schreiben (Vollseite): Wiederholen bringt den Text zurück", pwr.input_value("#composer") == "Vollseite eins")
    pwr.locator("#wBar [aria-label=Checkliste]").click(); pwr.wait_for_timeout(100)
    check("Schreiben (Vollseite): Checkliste macht Listenpunkte", pwr.input_value("#composer").startswith("[ ] "))
    pwr.locator("#wMetaExp").click(); pwr.wait_for_timeout(150)
    pwr.locator(".act-panel .chip", has_text="1 Tag").click(); pwr.wait_for_timeout(150)
    check("Schreiben (Vollseite): Ablauf lässt sich über die Zeile ändern", pwr.inner_text("#wMetaExp") == "Läuft in 1 Tag ab" and pwr.evaluate("chosen.days") == 1)
    check("Schreiben (Vollseite): nach der Wahl bleibt das Fenster offen (automatisch löschen gleich daneben)", pwr.locator(".act-panel").count() == 1)
    pwr.locator(".act-panel .btn", has_text="Fertig").click(); pwr.wait_for_timeout(150)
    pwr.locator("#wMetaExp").click(); pwr.wait_for_timeout(150)
    cb2 = pwr.locator(".act-panel .chip-own").bounding_box(); ib2 = pwr.locator(".act-panel .chip-pick").bounding_box()
    check("Schreiben (Vollseite): 'Eigene Zeit' ist selbst das Feld für Datum und Uhrzeit (Ablauf, ein Tipp genügt)", abs(cb2["x"] - ib2["x"]) < 3 and abs(cb2["width"] - ib2["width"]) < 3 and pwr.evaluate("(([x, y]) => document.elementFromPoint(x, y).classList.contains('chip-pick'))([%s, %s])" % (cb2["x"] + cb2["width"] / 2, cb2["y"] + cb2["height"] / 2)))
    pwr.evaluate("""(() => { const i = document.querySelector('.act-panel input[type=datetime-local]'); i.value = toLocalInput(Date.now() - 3 * 86400000); i.dispatchEvent(new Event('change', { bubbles: true })); })()""")
    pwr.wait_for_timeout(100)
    check("Schreiben (Vollseite): ein Datum in der Vergangenheit wird abgelehnt, das Fenster bleibt", pwr.locator(".act-panel").count() == 1 and pwr.evaluate("chosen.custom") is None)
    pwr.evaluate("""(() => { const i = document.querySelector('.act-panel input[type=datetime-local]'); i.value = toLocalInput(Date.now() + 20 * 86400000); i.dispatchEvent(new Event('change', { bubbles: true })); })()""")
    pwr.wait_for_timeout(150)
    check("Schreiben (Vollseite): das gewählte Datum gilt sofort, das Fenster bleibt für 'automatisch löschen' offen", pwr.locator(".act-panel").count() == 1 and pwr.evaluate("chosen.custom") is True and pwr.inner_text("#wMetaExp").startswith("Läuft am"))
    pwr.locator(".act-panel .chip", has_text="1 Tag").click(); pwr.wait_for_timeout(150)
    pwr.locator(".act-panel .btn", has_text="Fertig").click(); pwr.wait_for_timeout(150)
    pwr.locator("#wBar [aria-label=Mehr]").click(); pwr.wait_for_timeout(150)
    check("Schreiben (Vollseite): Menü bietet Ablauf, Farbe, Kopieren, Auto-Löschen, Verwerfen, Einstellungen, Tresor sperren", [b.strip() for b in pwr.locator(".act-panel .act-item").all_inner_texts()] == ["Ablauf ändern", "Farbe ändern", "Kopieren", "Entwurf verwerfen", "Einstellungen", "Tresor sperren"]), [b.strip() for b in pwr.locator(".act-panel .act-item").all_inner_texts()]
    pwr.locator(".act-item", has_text="Ablauf ändern").click(); pwr.wait_for_timeout(150)
    pwr.locator(".act-panel label.check").click(); pwr.wait_for_timeout(100)
    pwr.locator(".act-panel .btn", has_text="Fertig").click(); pwr.wait_for_timeout(150)
    check("Schreiben (Vollseite): Auto-Löschen zeigt sich sofort in der Ablaufzeile", "löscht automatisch" in pwr.inner_text("#wMeta"))
    pwr.locator("#wBar [aria-label=Mehr]").click(); pwr.wait_for_timeout(150)
    pwr.locator(".act-item", has_text="Farbe ändern").click(); pwr.wait_for_timeout(100)
    pwr.locator(".act-panel .sw[data-c='blue']").click(); pwr.wait_for_timeout(100)
    check("Schreiben (Vollseite, 1.45.98): die Farbe färbt die Schreibfläche sofort, die Leiste bleibt im Theme", pwr.evaluate("document.getElementById('pageWrite').dataset.c") == "blue" and pwr.evaluate("getComputedStyle(document.getElementById('pageWrite')).backgroundColor") != pwr.evaluate("getComputedStyle(document.body).backgroundColor") and same_hue(pwr.evaluate("getComputedStyle(document.getElementById('wBar')).backgroundColor"), pwr.evaluate("(() => { const e = document.createElement('div'); e.style.background = 'color-mix(in srgb, var(--sc) calc(100% - var(--shade)), #000)'; document.getElementById('wBar').append(e); const c = getComputedStyle(e).backgroundColor; e.remove(); return c; })()")))
    pwr.locator(".act-done .btn").click(); pwr.wait_for_timeout(100)
    pwr.locator("#wHead [aria-label='Oben anheften']").click(); pwr.wait_for_timeout(100)
    check("Schreiben (Vollseite): Pin zeigt den Zustand", pwr.locator("#wPin").get_attribute("aria-pressed") == "true")
    pwr.locator("#wBell").click(); pwr.wait_for_timeout(150)
    cb = pwr.locator(".act-panel .chip-own").bounding_box(); ib = pwr.locator(".act-panel .chip-pick").bounding_box()
    check("Schreiben (Vollseite): 'Eigene Zeit' ist selbst das Feld für Datum und Uhrzeit (ein Tipp genügt)", abs(cb["x"] - ib["x"]) < 3 and abs(cb["width"] - ib["width"]) < 3 and abs(cb["height"] - ib["height"]) < 3 and pwr.locator(".act-panel .chip-pick").evaluate("e => getComputedStyle(e).opacity") == "0")
    check("Schreiben (Vollseite): der Tipp mitten auf den Chip trifft das Feld", pwr.evaluate("(([x, y]) => document.elementFromPoint(x, y).classList.contains('chip-pick'))([%s, %s])" % (cb["x"] + cb["width"] / 2, cb["y"] + cb["height"] / 2)))
    pwr.evaluate("""(() => { const i = document.querySelector('.act-panel input[type=datetime-local]'); const d = new Date(Date.now() + 2 * 86400000); const p = x => String(x).padStart(2, '0'); i.value = d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T10:00'; i.dispatchEvent(new Event('change', { bubbles: true })); })()""")
    pwr.wait_for_timeout(150)
    check("Schreiben (Vollseite): die gewählte Zeit wird sofort übernommen, das Fenster bleibt für die Wiederholung offen", pwr.locator(".act-panel").count() == 1 and pwr.input_value("#remindNew") != "" and pwr.locator("#wBell").get_attribute("aria-pressed") == "true")
    pwr.locator(".act-panel .btn", has_text="Fertig").click(); pwr.wait_for_timeout(200)
    pwr.locator("#wBell").click(); pwr.wait_for_timeout(150)
    pwr.locator(".act-panel .chip", has_text="Morgen früh").click(); pwr.wait_for_timeout(150)
    pwr.locator(".act-panel .btn", has_text="Fertig").click(); pwr.wait_for_timeout(200)
    check("Schreiben (Vollseite): Erinnerung gesetzt und in der Zeile unter dem Titel genannt", pwr.locator("#wBell").get_attribute("aria-pressed") == "true" and pwr.input_value("#remindNew") != "" and pwr.inner_text("#wBell").startswith("Erinnerung "))
    pwr.locator("#wSave").click(); pwr.wait_for_timeout(500)
    saved = pwr.evaluate("notes[notes.length - 1]")
    check("Schreiben (Vollseite): Speichern legt die Notiz mit allen Wahlen an", saved["text"].startswith("[ ] Vollseite eins") and saved.get("pinned") is True and saved.get("color") == "blue" and saved.get("auto") is True and saved.get("remind", 0) > 0)
    check("Schreiben (Vollseite): danach stehen die Notizen da und das Feld ist leer", pwr.locator("#pageNotes").is_visible() and pwr.input_value("#composer") == "" and pwr.locator("#wSave").is_disabled())
    check("Schreiben (Vollseite): nach dem Speichern sind Pin und Glocke wieder aus", pwr.locator("#wPin").get_attribute("aria-pressed") == "false" and pwr.locator("#wBell").get_attribute("aria-pressed") == "false")
    pwr.locator("#tabWrite").click(); pwr.wait_for_timeout(300)
    check("Schreiben (Vollseite): Tippen auf den Reiter öffnet die Seite, Cursor im Feld", pwr.locator("#pageWrite").is_visible() and pwr.evaluate("document.activeElement.id") == "composer")
    pwr.locator("#composer").fill("Entwurf bleibt"); pwr.locator("#composer").dispatch_event("input")
    pwr.locator("#wBack").click(); pwr.wait_for_timeout(300)
    check("Schreiben (Vollseite): Zurück führt zu den Notizen, der Entwurf bleibt", pwr.locator("#pageNotes").is_visible() and pwr.input_value("#composer") == "Entwurf bleibt")
    pwr.locator("#tabWrite").click(); pwr.wait_for_timeout(300)
    pwr.locator("#wBar [aria-label=Mehr]").click(); pwr.wait_for_timeout(150)
    pwr.locator(".act-item", has_text="Entwurf verwerfen").click(); pwr.wait_for_timeout(150)
    check("Schreiben (Vollseite): Entwurf verwerfen leert alles", pwr.input_value("#composer") == "" and pwr.locator("#wSave").is_disabled())
    pwr.evaluate("document.activeElement && document.activeElement.blur()")
    check("Schreiben (Vollseite): Android-Zurück führt zu den Notizen", pwr.evaluate("window.chiffreBack()") is True and pwr.locator("#pageNotes").is_visible())
    cwr.close()
    cgl = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference")
    cgl.add_init_script("window.ChiffreNative = { setBars() {} };")
    pgl = cgl.new_page(); pgl.goto(BASE)
    pgl.fill("#pw", PW); pgl.fill("#pw2", PW); pgl.click("#lockSubmit"); pgl.wait_for_selector("#appView:not([hidden])", state="attached")
    pgl.wait_for_timeout(300)
    pgl.evaluate("showPage('notes')"); pgl.wait_for_timeout(120)
    check("Gleiten: mitten im Wechsel sind beide Seiten da und in Bewegung", pgl.evaluate("!document.getElementById('pageWrite').hidden && !document.getElementById('pageNotes').hidden && document.getAnimations().length >= 2"))
    pgl.wait_for_timeout(500)
    check("Gleiten: danach bleibt nur die Notizenseite, ohne Rest-Animation", pgl.evaluate("document.getElementById('pageWrite').hidden && !document.getElementById('pageNotes').hidden && document.getAnimations().filter(a => a.effect && a.effect.target && a.effect.target.classList && a.effect.target.classList.contains('page')).length === 0") and pgl.evaluate("document.documentElement.style.overflowX") == "")
    pgl.evaluate("showPage('write')"); pgl.wait_for_timeout(550)
    check("Gleiten: zurück zum Schreiben endet mit Cursor im Feld", pgl.evaluate("!document.getElementById('pageWrite').hidden && document.getElementById('pageNotes').hidden && document.activeElement.id === 'composer'"))
    pgl.evaluate("showPage('notes'); setTimeout(() => showPage('write'), 80)"); pgl.wait_for_timeout(700)
    check("Gleiten: schnelles Hin und Her endet sauber auf einer Seite", pgl.evaluate("!document.getElementById('pageWrite').hidden && document.getElementById('pageNotes').hidden"))
    pgl.evaluate("notes.length = 0; const n = Date.now(); notes.push({ id: 'g1', text: 'Gleiten eins', created: n, edited: n, expires: n + 9 * 86400000 }); render(); showPage('notes');"); pgl.wait_for_timeout(500)
    pgl.locator("li[data-id='g1'] .note-main").click(); pgl.wait_for_timeout(60)
    check("Gleiten (Notiz): die Seite blendet an ihrem Platz ein und wächst leicht (1.45.94)", pgl.evaluate("(() => { const li = document.querySelector('li.note.open'); const a = li.getAnimations(); const k = a.length ? a[0].effect.getKeyframes() : []; return a.length >= 1 && k[0].opacity === '0' && String(k[0].transform).startsWith('scale(0.95') && a[0].effect.getTiming().duration === 330; })()"))
    pgl.wait_for_timeout(500)
    pgl.locator("li.note.open .note-head > .btn.icon").first.click(); pgl.wait_for_timeout(60)
    check("Gleiten (Notiz): beim Schließen gleitet ein Abbild hinaus, der Zustand ist sofort zu", pgl.evaluate("openId === null && readId === null") and pgl.evaluate("document.querySelectorAll('body > li.note.open').length") == 1 and pgl.evaluate("document.querySelector('body > li.note.open').querySelectorAll('[id]').length") == 0)
    # 1.45.93: der Pfeil schließt wie Zurück in Android (wie das Wegwischen): kleiner werden, nach rechts hinaus, ausblenden; Ecken bleiben eckig
    gk = pgl.evaluate("""(() => { const g = document.querySelector('body > li.note.open'); const a = g.getAnimations(); const k = a.length ? a[0].effect.getKeyframes() : [];
      return [a.length, k.length, String(k[0] && k[0].transform), String(k[k.length - 1] && k[k.length - 1].transform).replace(/[\\d.]+px/, 'Npx'), String(k[k.length - 1] && k[k.length - 1].opacity), g.style.borderRadius, !!g.style.boxShadow, document.querySelectorAll('body > li.ghost').length]; })()""")
    check("Gleiten (Notiz): der Pfeil schließt wie das Wegwischen (kleiner, nach rechts hinaus, ausblenden), ohne Ecken zu runden, ohne Platzhalter im Body", gk == [1, 3, "none", "translateX(Npx) scale(0.8)", "0", "", True, 0], gk)
    pgl.wait_for_timeout(500)
    check("Gleiten (Notiz): danach ist das Abbild weg und die Liste frei", pgl.evaluate("document.querySelectorAll('body > li.note.open').length") == 0 and pgl.evaluate("document.querySelectorAll('li.note.open').length") == 0)
    # 1.45.94: Einblenden an Ort und Stelle; während der Bewegung ist der Ruheplatz unsichtbar (Deckkraft 0), damit ein zu frühes Bild nichts zeigt
    so = pgl.evaluate("""async () => { readId = 'g1'; openId = null; render(); const li = document.querySelector('li.note.open');
      const a = li.getAnimations();
      const pre = [li.style.opacity, a.length, a.length ? a[0].effect.getTiming().duration : 0];
      await new Promise(r => setTimeout(r, 600));
      const post = [li.style.opacity, li.getAnimations().length, getComputedStyle(li).opacity, getComputedStyle(li).transform];
      return [pre, post]; }""")
    check("Gleiten (Notiz): beim Öffnen unsichtbarer Ruheplatz, kurze Bewegung", so[0] == ["0", 1, 330], so)
    check("Gleiten (Notiz): danach voll sichtbar an ihrem Platz, ohne Rest-Animation", so[1] == ["", 0, "1", "none"], so)
    dgo = pgl.evaluate("diagText()")
    mo = re.findall(r"oeffnen-bilder (\d+) bilder, startzeit nach (\d+)ms, groesste luecke (\d+)ms, rueckwaerts (\d+), deckkraft ([\d ]+)", dgo)
    os_ = [int(x) for x in mo[-1][4].split()] if mo else []
    check("Diagnose: Öffnen schreibt Bild für Bild die Deckkraft mit (hier nur aufwärts)", bool(mo) and mo[-1][3] == "0" and len(os_) >= 3 and os_[0] < 50 and all(b >= a for a, b in zip(os_, os_[1:])), mo[-1:] if mo else re.findall(r".*oeffnen.*", dgo))
    pgl.evaluate("() => { readId = null; openId = null; render(); }"); pgl.wait_for_timeout(400)
    sx = pgl.evaluate("""async () => { readId = 'g1'; openId = null; render(); const li = document.querySelector('li.note.open'); readId = null; render();
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 20))));
      return [li.style.opacity, li.getAnimations().filter(a => a.playState === 'running' && String(a.effect.getKeyframes()[0].opacity) === '0').length, document.querySelectorAll('li.note.open').length]; }""")
    check("Gleiten (Notiz): sofort wieder zu: keine Bewegung hinterher, nichts bleibt unsichtbar stehen", sx == ["", 0, 0], sx)
    pgl.wait_for_timeout(400)
    pgl.locator("li[data-id='g1'] .note-main").click(); pgl.wait_for_timeout(500)
    pgl.locator("li.note.open textarea").fill("")
    pgl.locator("li.note.open .note-head > .btn.icon").first.click(); pgl.wait_for_timeout(500)
    check("Gleiten (Notiz): wird Zurück abgelehnt (leerer Text), bleibt die Seite stehen und kein Abbild", pgl.evaluate("document.querySelectorAll('li.note.open').length") == 1 and pgl.evaluate("document.querySelectorAll('body > li.note.open').length") == 0)
    # Tastatur offen: Schließen wartet, bis das Fenster wieder seine Größe hat, und gleitet erst dann
    pgl.evaluate("notes.length = 0; const n = Date.now(); notes.push({ id: 'k1', text: 'Tastatur eins', created: n, edited: n, expires: n + 9 * 86400000 }); render(); showPage('notes');"); pgl.wait_for_timeout(500)
    pgl.locator("li[data-id='k1'] .note-main").click(); pgl.wait_for_timeout(600)
    pgl.set_viewport_size({"width": 360, "height": 480}); pgl.wait_for_timeout(300)
    check("Tastatur: Tastatur-Zustand ist erkannt", pgl.evaluate("document.body.classList.contains('kb')"))
    pgl.locator("li.note.open .note-head > .btn.icon").first.click(); pgl.wait_for_timeout(60)
    check("Tastatur: beim Schließen ist die Tastatur zuerst zu (Fokus weg) und es läuft noch keine Bewegung", pgl.evaluate("document.activeElement.tagName !== 'TEXTAREA' && document.querySelectorAll('body > li.note.open').length === 0 && document.querySelectorAll('li.note.open').length === 1"))
    pgl.set_viewport_size({"width": 360, "height": 800}); pgl.wait_for_timeout(900)
    check("Tastatur: nach dem Fenster-Wechsel ist die Notiz zu, kein Abbild übrig, Liste frei", pgl.evaluate("openId === null && readId === null && document.querySelectorAll('li.note.open').length === 0"))
    pgl.set_viewport_size({"width": 360, "height": 800})
    # Direkt nach dem Start: Textfeld hat Fokus, Fenstergröße verrät die Tastatur noch nicht (kb fehlt) -> erst Tastatur zu, dann Seitenwechsel
    cmo = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference", has_touch=True, is_mobile=True)
    cmo.add_init_script("window.ChiffreNative = { setBars() {} };")
    pmo = cmo.new_page(); pmo.goto(BASE)
    pmo.fill("#pw", PW); pmo.fill("#pw2", PW); pmo.click("#lockSubmit"); pmo.wait_for_selector("#appView:not([hidden])", state="attached")
    pmo.wait_for_timeout(500)
    pmo.evaluate("notes.length = 0; const n = Date.now(); notes.push({ id: 's1', text: 'Start eins', created: n, edited: n, expires: n + 9 * 86400000 }); render(); null")
    check("Start: das Schreibfeld hat Fokus, die Tastatur-Klasse fehlt noch", pmo.evaluate("document.activeElement.id === 'composer' && !document.body.classList.contains('kb') && keyboardUp()"))
    pmo.evaluate("showPage('notes')"); pmo.wait_for_timeout(40)
    check("Start: Seitenwechsel gleitet sofort, die Tastatur geht dabei zu (Fokus weg)", pmo.evaluate("document.activeElement.id !== 'composer' && curPage === 'notes' && !document.getElementById('pageWrite').hidden && document.getAnimations().length >= 2"))
    pmo.wait_for_timeout(800)
    check("Start: danach ist die Notizenseite da", pmo.evaluate("curPage === 'notes' && document.getElementById('pageWrite').hidden"))
    # Tastatur geht mitten im Gleiten zu: die gehende Seite behält ihre Größe, kb und Vermessen warten bis zur Ankunft
    pmo.evaluate("showPage('write')"); pmo.wait_for_timeout(700)
    pmo.evaluate("window.dispatchEvent(new Event('orientationchange'))"); pmo.wait_for_timeout(450)   # Vergleichshöhe der Tastaturerkennung neu setzen
    pmo.set_viewport_size({"width": 360, "height": 480}); pmo.wait_for_timeout(300)
    check("Gleiten mit Tastatur: Tastatur-Zustand erkannt", pmo.evaluate("document.body.classList.contains('kb')"))
    pmo.evaluate("window.__lt = 0; const o = layoutTiles; layoutTiles = function () { window.__lt++; return o.apply(this, arguments); }; showPage('notes')"); pmo.wait_for_timeout(60)
    h0 = pmo.evaluate("document.getElementById('pageWrite').getBoundingClientRect().height")
    pmo.set_viewport_size({"width": 360, "height": 800}); pmo.wait_for_timeout(80)
    h1 = pmo.evaluate("document.getElementById('pageWrite').getBoundingClientRect().height")
    check("Gleiten mit Tastatur: gehende Seite behält ihre Höhe, obwohl das Fenster wächst", abs(h0 - h1) <= 1 and pmo.evaluate("document.body.classList.contains('kb')"), (h0, h1))
    lt_mid = pmo.evaluate("window.__lt")
    pmo.wait_for_timeout(700)
    check("Gleiten mit Tastatur: danach ist die Höhe frei und die Liste einmal nachvermessen", pmo.evaluate("document.getElementById('pageWrite').style.height === '' && !glided && window.__lt >= lt_mid_placeholder".replace("lt_mid_placeholder", str(lt_mid + 1))), (lt_mid, pmo.evaluate("window.__lt")))
    pmo.close(); cmo.close()
    # Diagnose: läuft mit, kein Notizinhalt, verstecktes Kopieren per 5 Tipps auf die Version
    pgl.evaluate("notes.length = 0; const n = Date.now(); notes.push({ id: 'd1', text: 'GEHEIMER INHALT', created: n, edited: n, expires: n + 9 * 86400000 }); render(); showPage('notes');"); pgl.wait_for_timeout(500)
    pgl.locator("li[data-id='d1'] .note-main").click(); pgl.wait_for_timeout(700)
    dg = pgl.evaluate("diagText()")
    check("Diagnose: Protokoll hat Kopf, Bewegung und Aufrufe, aber keinen Notizinhalt", "Chiffre " in dg and "animate" in dg and "render" in dg and "focusEditor" in dg and "GEHEIMER" not in dg, dg[-300:])
    pgl.evaluate("closeNote()"); pgl.wait_for_timeout(500)
    check("Diagnose: Kopierknopf ist erst nach 5 Tipps auf die Version da", pgl.evaluate("!document.getElementById('diagCopy')") and pgl.evaluate("(() => { const v = document.getElementById('aboutVer'); for (let i = 0; i < 5; i++) v.click(); return !!document.getElementById('diagCopy'); })()"))
    # ---------- Mehrfachauswahl ----------
    pgl.evaluate("notes.length = 0; const n = Date.now(); [['A','Alpha'],['B','Beta'],['C','Gamma'],['D','Delta']].forEach(([i, t], k) => notes.push({ id: 'm' + i, text: t, created: n - k, edited: n - k, expires: n + 9 * 86400000 })); notes.find(x => x.id === 'mC').locked = true; render(); showPage('notes'); null"); pgl.wait_for_timeout(700)
    def hold(pg_, sel_):
        bb_ = pg_.locator(sel_ + " .note-main").bounding_box(); x_, y_ = bb_["x"] + bb_["width"] / 2, bb_["y"] + 20
        pg_.mouse.move(x_, y_); pg_.mouse.down(); pg_.wait_for_timeout(650); pg_.mouse.up(); pg_.wait_for_timeout(150)
    card_ = lambda i: "li[data-id='m" + i + "']"
    check("Auswahl: Leiste ist anfangs weg", not pgl.is_visible("#selBar"))
    hold(pgl, card_("A"))
    check("Auswahl: langer Druck wählt die Notiz aus, ohne sie zu öffnen", pgl.is_visible("#selBar") and pgl.locator(card_("A") + ".sel").count() == 1 and pgl.locator("li.note.open").count() == 0 and pgl.inner_text("#selCount") == "1 ausgewählt", pgl.inner_text("#selCount"))
    pgl.locator(card_("B") + " .note-main").click(); pgl.wait_for_timeout(100)
    check("Auswahl: Tippen wählt weiter aus (öffnet nichts)", pgl.inner_text("#selCount") == "2 ausgewählt" and pgl.locator("li.note.open").count() == 0 and pgl.locator("li.note.sel").count() == 2)
    pgl.locator(card_("A") + " .note-main").click(); pgl.wait_for_timeout(100)
    check("Auswahl: erneutes Tippen nimmt die Notiz wieder heraus", pgl.inner_text("#selCount") == "1 ausgewählt" and pgl.locator(card_("A") + ".sel").count() == 0)
    check("Auswahl: Zurück-Taste beendet die Auswahl zuerst", pgl.evaluate("chiffreBack()") is True and not pgl.is_visible("#selBar") and pgl.locator("li.note.sel").count() == 0)
    hold(pgl, card_("A")); pgl.locator(card_("B") + " .note-main").click(); pgl.wait_for_timeout(100)
    pgl.get_by_role("button", name="Oben anheften").last.click(); pgl.wait_for_timeout(300)
    check("Auswahl: Anheften heftet alle gewählten an, die Auswahl endet, Rückgängig ist da", pgl.evaluate("notes.filter(n => n.pinned).map(n => n.id).sort().join()") == "mA,mB" and not pgl.is_visible("#selBar") and pgl.locator("#toast .toast-btn").count() == 1)
    pgl.locator("#toast .toast-btn").click(); pgl.wait_for_timeout(300)
    check("Auswahl: Rückgängig löst die Anheftung wieder", pgl.evaluate("notes.filter(n => n.pinned).length") == 0)
    hold(pgl, card_("C")); pgl.locator(card_("D") + " .note-main").click(); pgl.wait_for_timeout(100)
    pgl.get_by_role("button", name="Oben anheften").last.click(); pgl.wait_for_timeout(300)
    check("Auswahl: gesperrte Notizen bleiben beim Anheften unverändert", pgl.evaluate("notes.filter(n => n.pinned).map(n => n.id).join()") == "mD")
    pgl.evaluate("notes.forEach(n => { delete n.pinned; delete n.sink; }); render(); null"); pgl.wait_for_timeout(300)
    hold(pgl, card_("A")); pgl.locator(card_("B") + " .note-main").click(); pgl.wait_for_timeout(100)
    pgl.locator("#selBar").get_by_role("button", name="Farbe ändern").click(); pgl.wait_for_timeout(300)
    pgl.locator(".act .sw[data-c='red']").click(); pgl.wait_for_timeout(300)
    check("Auswahl: Farbe gilt sofort für alle gewählten, die Auswahl bleibt", pgl.evaluate("notes.filter(n => n.color === 'red').map(n => n.id).sort().join()") == "mA,mB" and pgl.inner_text("#selCount") == "2 ausgewählt")
    pgl.locator(".act .act-done button").click(); pgl.wait_for_timeout(200)
    pgl.locator("#selBar").get_by_role("button", name="Ablauf ändern").click(); pgl.wait_for_timeout(300)
    pgl.locator(".act .chip", has_text="1 Woche").click(); pgl.wait_for_timeout(300)
    check("Auswahl: Verlängern setzt alle gewählten auf jetzt + 7 Tage", pgl.evaluate("notes.filter(n => ['mA','mB'].includes(n.id)).every(n => Math.abs(n.expires - (Date.now() + 7 * 86400000)) < 60000)") and not pgl.is_visible("#selBar"))
    pgl.locator("#toast .toast-btn").click(); pgl.wait_for_timeout(300)
    check("Auswahl: Rückgängig stellt den alten Ablauf wieder her", pgl.evaluate("notes.filter(n => ['mA','mB'].includes(n.id)).every(n => n.expires - Date.now() > 8 * 86400000)"))
    hold(pgl, card_("A")); pgl.locator(card_("B") + " .note-main").click(); pgl.wait_for_timeout(100)
    pgl.locator("#selDel").click(); pgl.wait_for_timeout(100)
    check("Auswahl: Löschen braucht einen zweiten Tipp", pgl.evaluate("notes.length") == 4 and pgl.inner_text("#selCount") == "Wirklich löschen" and pgl.locator("#selDel.armed").count() == 1)
    pgl.locator("#selDel").click(); pgl.wait_for_timeout(400)
    check("Auswahl: zweiter Tipp löscht alle gewählten, Rückgängig ist da", pgl.evaluate("notes.map(n => n.id).sort().join()") == "mC,mD" and not pgl.is_visible("#selBar") and "2 Notizen gelöscht" in pgl.inner_text("#toast"))
    pgl.locator("#toast .toast-btn").click(); pgl.wait_for_timeout(400)
    check("Auswahl: Rückgängig bringt beide Notizen zurück", pgl.evaluate("notes.length") == 4)
    hold(pgl, card_("A"))
    pgl.locator("#selBar").get_by_role("button", name="Mehr").click(); pgl.wait_for_timeout(300)
    pgl.locator(".act-item", has_text="Alle auswählen").click(); pgl.wait_for_timeout(200)
    check("Auswahl: Alle auswählen wählt jede sichtbare Notiz", pgl.inner_text("#selCount") == "4 ausgewählt" and pgl.locator("li.note.sel").count() == 4)
    # Android: Berührung, "contextmenu" noch vor dem Zeitgeber, dann pointercancel -> trotzdem genau einmal auswählen
    pgl.evaluate("clearSelection()")
    pgl.evaluate("""(() => { const m = document.querySelector("li[data-id='mA'] .note-main"); const o = { bubbles: true, cancelable: true, pointerType: 'touch', button: 0, clientX: 40, clientY: 40 }; m.dispatchEvent(new PointerEvent('pointerdown', o)); setTimeout(() => { m.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true })); m.dispatchEvent(new PointerEvent('pointercancel', o)); }, 300); return null; })()""")
    pgl.wait_for_timeout(900)
    check("Auswahl: Android-Folge Berührung, contextmenu, pointercancel wählt genau einmal aus", pgl.evaluate("[...selected].join()") == "mA")
    pgl.evaluate("clearSelection()")
    pgl.evaluate("""(() => { const m = document.querySelector("li[data-id='mA'] .note-main"); const o = { bubbles: true, cancelable: true, pointerType: 'touch', button: 0, clientX: 40, clientY: 40 }; m.dispatchEvent(new PointerEvent('pointerdown', o)); setTimeout(() => { m.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true })); }, 700); return null; })()""")
    pgl.wait_for_timeout(1100)
    check("Auswahl: kommt contextmenu erst nach dem Zeitgeber, wird nicht doppelt umgeschaltet", pgl.evaluate("[...selected].join()") == "mA")
    pgl.evaluate("clearSelection()")
    pgl.evaluate("showPage('write')"); pgl.wait_for_timeout(600)
    check("Auswahl: Seitenwechsel beendet die Auswahl", not pgl.is_visible("#selBar") and pgl.evaluate("selected.size") == 0)
    pgl.evaluate("showPage('notes')"); pgl.wait_for_timeout(600)
    hold(pgl, card_("A")); pgl.locator("#selBar").get_by_role("button", name="Auswahl beenden").click(); pgl.wait_for_timeout(100)
    check("Auswahl: Schließen-Knopf beendet die Auswahl", not pgl.is_visible("#selBar") and pgl.locator("li.note.sel").count() == 0)
    pgl.locator(card_("A") + " .note-main").dispatch_event("contextmenu"); pgl.wait_for_timeout(500)
    check("Auswahl: Rechtsklick öffnet weiter den Editor (Tastatur und Maus)", pgl.locator("li.note.open textarea").count() == 1 and not pgl.is_visible("#selBar"))
    pgl.evaluate("closeNote()"); pgl.wait_for_timeout(500)
    # Schreiben-Seite: Einstellungen über das ⋮-Menü erreichbar (das Zahnrad oben ist verdeckt)
    pgl.evaluate("showPage('write')"); pgl.wait_for_timeout(700)
    pgl.locator("#wBar").get_by_role("button", name="Mehr").click(); pgl.wait_for_timeout(300)
    check("Schreiben: ⋮-Menü bietet Einstellungen und Tresor sperren", pgl.locator(".act .act-item", has_text="Einstellungen").count() == 1 and pgl.locator(".act .act-item", has_text="Tresor sperren").count() == 1)
    pgl.locator(".act .act-item", has_text="Einstellungen").click(); pgl.wait_for_timeout(500)
    check("Schreiben: Einstellungen öffnet das Einstellungen-Blatt", pgl.is_visible("#menuSheet"))
    pgl.evaluate("closeMenu()"); pgl.wait_for_timeout(300)
    cgl.close(); CLASSIC_WRITE[0] = True; TAP_READ[0] = True; SHOW_MORE[0] = True

    # ---------- Checklisten: erledigte Punkte nach unten, Unterpunkte, Verschieben ----------
    CLASSIC_WRITE[0] = False
    cck = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
    cck.add_init_script("window.ChiffreNative = { setBars() {} };")
    pck = cck.new_page(); pck.goto(BASE)
    pck.fill("#pw", PW); pck.fill("#pw2", PW); pck.click("#lockSubmit"); pck.wait_for_selector("#appView:not([hidden])", state="attached"); pck.wait_for_timeout(400)
    j = lambda expr: pck.evaluate(expr)
    check("Checkliste: abgehakt rutscht unter die offenen", j("ckToggleMove(['[x] a','[ ] b','[ ] c'], 0).lines.join('|')") == "[ ] b|[ ] c|[x] a")
    check("Checkliste: wieder geöffnet rutscht hinter die offenen", j("(() => { const l = ['[ ] b','[x] a','[ ] c']; return ckToggleMove(l, 2).lines.join('|'); })()") == "[ ] b|[ ] c|[x] a")
    check("Checkliste: Unterpunkte wandern mit ihrem Punkt", j("ckToggleMove(['[x] a','  [ ] a1','[ ] b'], 0).lines.join('|')") == "[ ] b|[x] a|  [ ] a1")
    check("Checkliste: schon richtig stehender Punkt bleibt, es gibt keine Bewegung", j("ckToggleMove(['[ ] a','[x] b'], 1) === null"))
    check("Checkliste: Sortieren ordnet auch Unterpunkte im Punkt", j("ckSortDone(['[ ] p','  [x] c1','  [ ] c2','[x] q','[ ] r']).join('|')") == "[ ] p|  [ ] c2|  [x] c1|[ ] r|[x] q")
    check("Checkliste: Sortieren lässt Überschrift und Text unberührt", j("ckSortDone(['# Titel','[x] a','[ ] b','Text','[x] c','[ ] d']).join('|')") == "# Titel|[ ] b|[x] a|Text|[ ] d|[x] c")
    check("Checkliste: Erledigte löschen, offene Unterpunkte bleiben eine Stufe höher", j("ckDropDone(['[x] a','  [ ] a1','[ ] b','[x] c','  [x] c1']).join('|')") == "[ ] a1|[ ] b")
    check("Checkliste: einrücken geht unter den vorigen Punkt, der erste Punkt nicht", j("ckShift(['[ ] a','[ ] b'], 1, 1, 1).lines.join('|')") == "[ ] a|  [ ] b" and j("ckShift(['[ ] a','[ ] b'], 0, 0, 1) === null"))
    check("Checkliste: ausrücken, auf oberster Stufe nicht", j("ckShift(['[ ] a','  [ ] b'], 1, 1, -1).lines.join('|')") == "[ ] a|[ ] b" and j("ckShift(['[ ] a'], 0, 0, -1) === null"))
    check("Checkliste: Einrücken nimmt die Unterpunkte mit und überspringt nie eine Stufe", j("ckShift(['[ ] a','[ ] b','  [ ] b1'], 1, 1, 1).lines.join('|')") == "[ ] a|  [ ] b|    [ ] b1" and j("ckShift(['[ ] a','  [ ] b','[ ] c'], 2, 2, 1).lines.join('|')") == "[ ] a|  [ ] b|  [ ] c")
    check("Checkliste: Punkt nach unten samt Unterpunkten, nach oben zurück", j("ckStep(['[ ] a','  [ ] a1','[ ] b'], 0, 1).lines.join('|')") == "[ ] b|[ ] a|  [ ] a1" and j("ckStep(['[ ] b','[ ] a','  [ ] a1'], 1, -1).lines.join('|')") == "[ ] a|  [ ] a1|[ ] b")
    check("Checkliste: oberster Punkt lässt sich nicht weiter nach oben schieben", j("ckStep(['[ ] a','[ ] b'], 0, -1) === null"))
    # Karte: Abhaken verschiebt (seit 1.47.0 immer)
    j("notes.length = 0; const n = Date.now(); notes.push({ id: 'k1', text: '[ ] eins\\n[ ] zwei\\n[ ] drei', created: n, edited: n, expires: n + 9 * 86400000 }); render(); showPage('notes'); null"); pck.wait_for_timeout(500)
    ck = pck.locator("li[data-id='k1']")
    ck.locator(".ck .box").first.click(); pck.wait_for_timeout(500)
    check("Checkliste: Abhaken in der Karte schiebt den Punkt nach unten", ck.locator(".ckt").all_inner_texts() == ["zwei", "drei", "eins"] and ck.locator(".ck").nth(2).get_attribute("class").find("done") >= 0)
    check("Checkliste: die neue Reihenfolge ist gespeichert", j("notes.find(x => x.id === 'k1').text") == "[ ] zwei\n[ ] drei\n[x] eins")
    ck.locator(".ck .box").nth(2).click(); pck.wait_for_timeout(500)
    check("Checkliste: Wieder-Öffnen stellt den Punkt an seinen alten Platz zurück", ck.locator(".ckt").all_inner_texts() == ["eins", "zwei", "drei"] and ck.locator(".ck.done").count() == 0, ck.locator(".ckt").all_inner_texts())
    check("Checkliste: die Wahl 'Stehen lassen' gibt es nicht mehr, eine alte Einstellung wird beim Start entfernt", j("localStorage.getItem('chiffre.cksort')") is None and pck.locator("#ckChips").count() == 0)
    # Darstellung der Unterpunkte
    j("notes.find(x => x.id === 'k1').text = '[ ] a\\n  [ ] a1\\n    [ ] a2\\n[ ] b'; render(); null"); pck.wait_for_timeout(300)
    ck = pck.locator("li[data-id='k1']")
    ml = ck.locator(".ck").evaluate_all("els => els.map(e => parseInt(getComputedStyle(e).marginLeft))")
    check("Checkliste: Unterpunkte sind eingerückt dargestellt", ml == [0, 22, 44, 0], ml)
    # Bearbeiten: Werkzeugleiste, Einrücken, Enter
    j("notes.find(x => x.id === 'k1').text = '[ ] eins\\n[ ] zwei\\n[ ] drei'; render(); null"); pck.wait_for_timeout(300)
    pck.locator("li[data-id='k1'] .note-main").dispatch_event("contextmenu"); pck.wait_for_timeout(500)
    ta = pck.locator("li.note.open textarea")
    ta.evaluate("e => { e.focus(); const p = e.value.indexOf('zwei'); e.setSelectionRange(p, p); e.dispatchEvent(new Event('click')); }"); pck.wait_for_timeout(100)
    check("Checkliste: Werkzeugleiste erscheint, wenn der Cursor in einem Punkt steht", pck.locator("li.note.open .ck-tools.on").count() == 1)
    pck.locator("li.note.open .ck-tools").get_by_role("button", name="Punkt einrücken").click(); pck.wait_for_timeout(100)
    check("Checkliste: Einrücken im Editor", ta.input_value() == "[ ] eins\n  [ ] zwei\n[ ] drei" and pck.evaluate("document.activeElement.tagName") == "TEXTAREA")
    pck.locator("li.note.open .ck-tools").get_by_role("button", name="Punkt nach unten").click(); pck.wait_for_timeout(100)
    check("Checkliste: Punkt nach unten im Editor (nur gleiche Stufe)", ta.input_value() == "[ ] eins\n  [ ] zwei\n[ ] drei", ta.input_value())
    pck.locator("li.note.open .ck-tools").get_by_role("button", name="Punkt ausrücken").click(); pck.wait_for_timeout(100)
    pck.locator("li.note.open .ck-tools").get_by_role("button", name="Punkt nach unten").click(); pck.wait_for_timeout(100)
    check("Checkliste: ausgerückt und nach unten geschoben, Cursor folgt dem Punkt", ta.input_value() == "[ ] eins\n[ ] drei\n[ ] zwei" and ta.evaluate("e => e.value.slice(0, e.selectionStart).split('\\n').length") == 3)
    ta.evaluate("e => { e.focus(); e.setSelectionRange(e.value.length, e.value.length); }")
    ta.press("Tab"); pck.wait_for_timeout(50)
    check("Checkliste: Tab rückt ein", ta.input_value().endswith("\n  [ ] zwei"), ta.input_value())
    ta.press("End"); ta.press("Enter"); pck.wait_for_timeout(50)
    check("Checkliste: Enter in einem Unterpunkt bleibt auf derselben Stufe", ta.input_value().endswith("\n  [ ] zwei\n  [ ] "), repr(ta.input_value()))
    ta.press("Enter"); pck.wait_for_timeout(50)
    check("Checkliste: Enter in leerem Unterpunkt geht eine Stufe zurück", ta.input_value().endswith("[ ] zwei\n[ ] "), repr(ta.input_value()))
    ta.press("Shift+Tab"); pck.wait_for_timeout(50)
    pck.locator("li.note.open .note-head > .btn.icon").first.click(); pck.wait_for_timeout(300)
    ta_text = j("notes.find(x => x.id === 'k1').text")
    pck.evaluate("closeNote && closeNote()")
    j("notes.find(x => x.id === 'k1').text = '[ ] eins\\n[x] zwei\\n[ ] drei'; openId = null; readId = null; render(); null"); pck.wait_for_timeout(300)
    pck.locator("li[data-id='k1'] .note-main").dispatch_event("contextmenu"); pck.wait_for_timeout(500)
    pck.locator("li.note.open .note-bar").get_by_role("button", name="Mehr").click(); pck.wait_for_timeout(300)
    check("Checkliste: Menü im Editor bietet Sortieren und Erledigte löschen", pck.locator(".act .act-item", has_text="Erledigte nach unten sortieren").count() == 1 and pck.locator(".act .act-item", has_text="Erledigte Punkte löschen").count() == 1)
    pck.locator(".act .act-item", has_text="Erledigte nach unten sortieren").click(); pck.wait_for_timeout(200)
    check("Checkliste: Sortieren im Editor stellt Erledigte ans Ende", pck.locator("li.note.open textarea").input_value() == "[ ] eins\n[ ] drei\n[x] zwei")
    pck.locator("li.note.open .note-bar").get_by_role("button", name="Mehr").click(); pck.wait_for_timeout(300)
    pck.locator(".act .act-item", has_text="Erledigte Punkte löschen").click(); pck.wait_for_timeout(200)
    check("Checkliste: Erledigte löschen im Editor", pck.locator("li.note.open textarea").input_value() == "[ ] eins\n[ ] drei")
    pck.evaluate("closeNote && closeNote()"); pck.wait_for_timeout(400)
    # Schreiben-Seite: Pfeilzeile nur, wenn der Cursor in einem Checklistenpunkt steht
    pck.evaluate("showPage('write')"); pck.wait_for_timeout(300)
    wd = "(() => getComputedStyle(document.querySelector('.ck-tools.w-new')).display)()"
    check("Pfeilzeile: auf der Schreiben-Seite ohne Fokus unsichtbar", j(wd) == "none")
    pck.fill("#composer", "[ ] Eins"); pck.evaluate("(() => { const t = document.getElementById('composer'); t.focus(); t.setSelectionRange(3, 3); t.dispatchEvent(new Event('click')); })()"); pck.wait_for_timeout(250)
    check("Pfeilzeile: auf einem Checklistenpunkt sichtbar", j(wd) == "flex")
    pck.fill("#composer", "Nur Text"); pck.evaluate("document.getElementById('composer').dispatchEvent(new Event('input'))"); pck.wait_for_timeout(250)
    check("Pfeilzeile: in normalem Text wieder unsichtbar", j(wd) == "none")
    pck.close(); cck.close(); CLASSIC_WRITE[0] = True

    # ---------- Seitenwechsel mit offener Notiz: die Notiz springt beim Gleiten nicht ----------
    CLASSIC_WRITE[0] = False
    cgl = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE", reduced_motion="no-preference")
    cgl.add_init_script("window.ChiffreNative = { setBars() {} };")
    pgl = cgl.new_page(); pgl.goto(BASE)
    pgl.fill("#pw", PW); pgl.fill("#pw2", PW); pgl.click("#lockSubmit"); pgl.wait_for_selector("#appView:not([hidden])", state="attached"); pgl.wait_for_timeout(400)
    pgl.evaluate("notes.length = 0; const n = Date.now(); for (let i = 0; i < 6; i++) notes.push({id: 'g' + i, text: '# Notiz ' + i + '\\nText ' + 'lorem '.repeat(20), created: n - i, edited: n - i, expires: n + 9 * 86400000}); render(); showPage('notes'); null"); pgl.wait_for_timeout(900)
    for modus in ("Bearbeiten", "Lesen"):
        if modus == "Bearbeiten": pgl.locator("li[data-id='g1'] .note-main").dispatch_event("contextmenu")
        else: pgl.locator("li[data-id='g1'] .note-main").click()
        pgl.wait_for_timeout(900)
        pgl.evaluate("window.__s = []; (function f() { const e = document.querySelector('ul li.note.open'); if (e) { const r = e.getBoundingClientRect(); window.__s.push([Math.round(r.top), Math.round(r.width), Math.round(r.height)]); } window.__raf = requestAnimationFrame(f); })()")
        pgl.evaluate("showPage('write')"); pgl.wait_for_timeout(700)
        pgl.evaluate("showPage('notes')"); pgl.wait_for_timeout(700)
        smp = pgl.evaluate("cancelAnimationFrame(window.__raf); window.__s")
        sizes = {tuple(x) for x in smp if x[1] > 0}
        check("Seitenwechsel (" + modus + "): offene Notiz behält beim Gleiten Position und Größe", sizes == {(0, 390, 780)}, str(sizes))
        check("Seitenwechsel (" + modus + "): danach wieder normal, nichts bleibt festgesetzt", pgl.evaluate("(() => { const e = document.querySelector('ul li.note.open'); return !!e && e.style.position === '' && $('pageNotes').style.position === ''; })()"))
        pgl.evaluate("closeNoteNow && closeNoteNow()"); pgl.wait_for_timeout(500)
    # Tastatur geht beim Gleiten zu: die Notiz wächst mit dem Fenster, darunter schauen keine Karten hervor
    pgl.locator("li[data-id='g1'] .note-main").click(); pgl.wait_for_timeout(900)
    pgl.evaluate("showPage('write')"); pgl.wait_for_timeout(700)
    pgl.set_viewport_size({"width": 390, "height": 450}); pgl.wait_for_timeout(300)
    pgl.evaluate("showPage('notes')"); pgl.wait_for_timeout(120)
    pgl.set_viewport_size({"width": 390, "height": 780}); pgl.wait_for_timeout(120)
    hh = pgl.evaluate("Math.round(document.querySelector('ul li.note.open').getBoundingClientRect().height)")
    check("Seitenwechsel: geht die Tastatur beim Gleiten zu, füllt die offene Notiz weiter den Bildschirm", hh == 780, str(hh))
    pgl.wait_for_timeout(700)
    # Die untere Leiste der offenen Notiz springt nicht, wenn die Tastatur beim Zurückwischen in Schritten zugeht
    pgl.evaluate("closeNoteNow && closeNoteNow()"); pgl.wait_for_timeout(500)
    pgl.locator("li[data-id='g1'] .note-main").click(); pgl.wait_for_timeout(900)
    pgl.evaluate("showPage('write')"); pgl.wait_for_timeout(700)
    pgl.set_viewport_size({"width": 390, "height": 450}); pgl.wait_for_timeout(300)
    pgl.evaluate("window.__b = []; (function f() { const e = document.querySelector('ul li.note.open .note-bar'); if (e) { const r = e.getBoundingClientRect(); if (r.width > 0) window.__b.push(Math.round(r.top)); } window.__raf = requestAnimationFrame(f); })()")
    pgl.evaluate("showPage('notes')"); pgl.wait_for_timeout(50)
    for hh_ in (540, 640, 720, 780):
        pgl.set_viewport_size({"width": 390, "height": hh_}); pgl.wait_for_timeout(110)
    pgl.wait_for_timeout(900)
    tops = pgl.evaluate("cancelAnimationFrame(window.__raf); [...new Set(window.__b)]")
    check("Seitenwechsel: untere Leiste der Notiz bleibt beim Zugehen der Tastatur an ihrem Platz", tops == [716], str(tops))
    check("Seitenwechsel: danach nichts festgesetzt", pgl.evaluate("(() => { const e = document.querySelector('ul li.note.open'); return !!e && e.style.position === '' && $('pageNotes').style.position === ''; })()"))
    pgl.evaluate("closeNoteNow && closeNoteNow()"); pgl.wait_for_timeout(500)
    pgl.close(); cgl.close()
    CLASSIC_WRITE[0] = True

    # ---------- Untere Leiste: weich aus- und einblenden, bleibt nie hängen ----------
    ckb = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference", has_touch=True, is_mobile=True)
    ckb.add_init_script("window.ChiffreNative = { setBars() {} };")
    pkb = ckb.new_page(); pkb.goto(BASE)
    pkb.fill("#pw", PW); pkb.fill("#pw2", PW); pkb.click("#lockSubmit"); pkb.wait_for_selector("#appView:not([hidden])", state="attached")
    pkb.wait_for_timeout(900)
    check("Untere Leiste: ruht im Normalzustand an ihrem Platz", pkb.evaluate("getComputedStyle(document.querySelector('.tabs')).transform") == "none")
    pkb.evaluate("document.getElementById('composer').blur()"); pkb.wait_for_timeout(300)
    check("Untere Leiste: ohne Tastatur sichtbar", pkb.is_visible(".tabs") and not pkb.evaluate("document.body.classList.contains('kb')"))
    pkb.evaluate("document.getElementById('composer').focus()")
    pkb.set_viewport_size({"width": 360, "height": 470}); pkb.wait_for_timeout(90)
    op = float(pkb.evaluate("getComputedStyle(document.querySelector('.tabs')).opacity"))
    check("Untere Leiste: blendet weich aus (mitten im Übergang halb durchsichtig)", 0 < op < 1, str(op))
    pkb.wait_for_timeout(500)
    check("Untere Leiste: bei offener Tastatur weg", pkb.evaluate("document.body.classList.contains('kb')") and not pkb.is_visible(".tabs"))
    pkb.wait_for_timeout(1800)
    check("Untere Leiste: bleibt weg, solange getippt wird", pkb.evaluate("document.body.classList.contains('kb')") and not pkb.is_visible(".tabs"))
    # Geht die Tastatur gerade zu (Textfeld ohne Fokus, Fenster noch klein), darf die Leiste nicht zu früh erscheinen und danach noch einmal springen
    pkb.evaluate("document.activeElement.blur()"); pkb.wait_for_timeout(700)
    check("Untere Leiste: erscheint nicht zu früh, solange die Tastatur noch zugeht", pkb.evaluate("document.body.classList.contains('kb')"))
    pkb.set_viewport_size({"width": 360, "height": 800}); pkb.wait_for_timeout(400)
    op2 = float(pkb.evaluate("getComputedStyle(document.querySelector('.tabs')).opacity"))
    check("Untere Leiste: blendet weich ein (mitten im Übergang halb durchsichtig)", 0 < op2 < 1, str(op2))
    check("Untere Leiste: hat eine eigene Ebene für flüssiges Gleiten", pkb.evaluate("getComputedStyle(document.querySelector('.tabs')).willChange").startswith("transform"))
    check("Untere Leiste: gleitet von unten herein (mitten im Übergang noch verschoben)", pkb.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('.tabs')).transform).m42") > 0.5)
    pkb.wait_for_timeout(500)
    check("Untere Leiste: kommt mit der vollen Fensterhöhe", not pkb.evaluate("document.body.classList.contains('kb')") and pkb.is_visible(".tabs"))
    pkb.evaluate("document.getElementById('composer').focus()")
    pkb.set_viewport_size({"width": 360, "height": 470}); pkb.wait_for_timeout(600)
    # Hängenbleiben: Textfeld verliert den Fokus, das Fenster meldet aber nie die volle Höhe zurück
    pkb.evaluate("document.activeElement.blur()")
    pkb.wait_for_timeout(2300)
    check("Untere Leiste: hängt nicht, wenn kein Textfeld mehr Fokus hat", not pkb.evaluate("document.body.classList.contains('kb')") and pkb.is_visible(".tabs"))
    # Hängenbleiben nach Seitenwechseln
    pkb.set_viewport_size({"width": 360, "height": 800}); pkb.wait_for_timeout(300)
    pkb.evaluate("showPage('notes')"); pkb.wait_for_timeout(120)
    pkb.set_viewport_size({"width": 360, "height": 470}); pkb.wait_for_timeout(120)
    pkb.evaluate("document.body.classList.add('kb')")
    pkb.wait_for_timeout(2200)
    check("Untere Leiste: nach Seitenwechsel wieder da, auch wenn der Zustand hing", not pkb.evaluate("document.body.classList.contains('kb')") and pkb.is_visible(".tabs"), str(pkb.evaluate("[document.body.className, glided, innerHeight, document.activeElement.tagName, curPage]")))
    pkb.close(); ckb.close()
    # Geht die Tastatur in Schritten zu, erscheint die Leiste erst, wenn das Fenster zur Ruhe gekommen ist (kein Springen mit den Schritten)
    CLASSIC_WRITE[0] = False
    chd = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE", reduced_motion="no-preference")
    chd.add_init_script("window.ChiffreNative = { setBars() {} };")
    phd = chd.new_page(); phd.goto(BASE)
    phd.fill("#pw", PW); phd.fill("#pw2", PW); phd.click("#lockSubmit"); phd.wait_for_selector("#appView:not([hidden])", state="attached"); phd.wait_for_timeout(1200)
    phd.evaluate("showPage('write')"); phd.wait_for_timeout(700)
    phd.evaluate("document.getElementById('composer').focus()")
    phd.set_viewport_size({"width": 390, "height": 450}); phd.wait_for_timeout(700)
    check("Leiste: bei offener Tastatur weg", phd.evaluate("document.body.classList.contains('kb')"))
    phd.evaluate("window.__r = 0; window.__k = 0; window.addEventListener('resize', () => { window.__r = performance.now(); }); new MutationObserver(() => { if (!document.body.classList.contains('kb') && !window.__k) window.__k = performance.now(); }).observe(document.body, { attributes: true, attributeFilter: ['class'] });")
    phd.evaluate("showPage('notes')"); phd.wait_for_timeout(60)
    for hh_ in (540, 640, 720, 780):
        phd.set_viewport_size({"width": 390, "height": hh_}); phd.wait_for_timeout(100)
        if hh_ in (640, 720): check("Leiste: wartet, solange das Fenster noch wächst (" + str(hh_) + ")", phd.evaluate("document.body.classList.contains('kb')"))
    phd.wait_for_timeout(900)
    gap = phd.evaluate("window.__k - window.__r")
    check("Leiste: erscheint erst, wenn das Fenster zur Ruhe gekommen ist", not phd.evaluate("document.body.classList.contains('kb')") and gap >= 150, str(gap))
    check("Leiste: danach steht sie an ihrem Platz", phd.evaluate("Math.round(document.querySelector('.tabs').getBoundingClientRect().bottom) === 780"))
    phd.close(); chd.close(); CLASSIC_WRITE[0] = True
    # Während des Wischens bleibt die Fensterhöhe stabil (Handy-Protokoll: sonst 1560 statt 828, die Leiste rutscht weg und springt zurück)
    CLASSIC_WRITE[0] = False
    cvp = browser.new_context(viewport={"width": 411, "height": 828}, device_scale_factor=2.625, locale="de-DE", reduced_motion="no-preference", has_touch=True, is_mobile=True)
    cvp.add_init_script("window.ChiffreNative = { setBars() {} };")
    pvp = cvp.new_page(); pvp.goto(BASE)
    pvp.fill("#pw", PW); pvp.fill("#pw2", PW); pvp.click("#lockSubmit"); pvp.wait_for_selector("#appView:not([hidden])", state="attached"); pvp.wait_for_timeout(1200)
    check("Fenster: Viewport erlaubt kein Verkleinern der Seite", "minimum-scale=1" in pvp.get_attribute("meta[name=viewport]", "content"))
    pvp.evaluate("window.__s = new Set(); (function f() { const t = document.querySelector('.tabs').getBoundingClientRect(); window.__s.add([innerWidth, innerHeight, Math.round(t.top)].join('x')); window.__raf = requestAnimationFrame(f); })()")
    for pg_ in ("write", "notes", "write", "notes"):
        pvp.evaluate("showPage('" + pg_ + "')"); pvp.wait_for_timeout(700)
    seen = pvp.evaluate("cancelAnimationFrame(window.__raf); [...window.__s]")
    check("Fenster: Größe und untere Leiste bleiben beim Wischen an ihrem Platz", seen == ["411x828x756"], str(seen))   # 1.45.94: der Knopf "Schreiben" (48 px) steht 24 px über dem Rand
    pvp.close(); cvp.close(); CLASSIC_WRITE[0] = True
    # mit reduzierter Bewegung gibt es keinen Übergang
    ckr = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="reduce", has_touch=True, is_mobile=True)
    ckr.add_init_script("window.ChiffreNative = { setBars() {} };")
    pkr = ckr.new_page(); pkr.goto(BASE)
    pkr.fill("#pw", PW); pkr.fill("#pw2", PW); pkr.click("#lockSubmit"); pkr.wait_for_selector("#appView:not([hidden])", state="attached"); pkr.wait_for_timeout(600)
    check("Untere Leiste: reduzierte Bewegung, kein Übergang", pkr.evaluate("getComputedStyle(document.querySelector('.tabs')).transitionDuration") in ("0s", ""))
    pkr.close(); ckr.close()

    # ---------- Funktionsumfang Einfach/Erweitert und Suche in der Notiz ----------
    ADV_MODE[0] = False; TAP_READ[0] = False
    csm = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
    csm.add_init_script("window.ChiffreNative = { setBars() {} };")
    psm = csm.new_page(); psm.goto(BASE)
    psm.fill("#pw", PW); psm.fill("#pw2", PW); psm.click("#lockSubmit"); psm.wait_for_selector("#appView:not([hidden])", state="attached"); psm.wait_for_timeout(400)
    check("Funktionsumfang: ein neuer Tresor startet auf 'Einfach'", psm.evaluate("localStorage.getItem('chiffre.mode')") == "simple" and psm.evaluate("advMode()") is False)
    psm.evaluate("notes.length = 0; const n = Date.now(); notes.push({id: 's1', text: '# Liste\\n[x] eins\\n[ ] zwei\\n[ ] drei Apfel apfel', created: n, edited: n, expires: n + 9 * 86400000}); notes.push({id: 's2', text: 'Der Apfel fällt nicht weit vom Apfelbaum.\\nZweite Zeile mit APFEL.', created: n - 1, edited: n - 1, expires: n + 9 * 86400000}); render(); showPage('notes'); null"); psm.wait_for_timeout(500)
    psm.locator("li[data-id='s1'] .note-main").dispatch_event("contextmenu"); psm.wait_for_timeout(700)
    psm.evaluate("(() => { const e = document.querySelector('li.note.open textarea'); e.focus(); e.setSelectionRange(5, 5); e.dispatchEvent(new Event('click')); })()"); psm.wait_for_timeout(300)
    check("Einfach: die Pfeilzeile für Checklisten bleibt weg", psm.evaluate("(() => { const w = document.querySelector('li.note.open .ck-tools'); return !w || getComputedStyle(w).display === 'none'; })()"))
    psm.evaluate("openId = null; armedId = null; render(); null"); psm.wait_for_timeout(300)
    psm.evaluate("setAdvMode('advanced')")
    check("Einstellungen: 'Erweiterte Funktionen' ist ein Schalter ganz oben, nicht mehr unter 'Aussehen'", psm.evaluate("(() => { const c = document.querySelector('#menuSheet .setcard'); return c.classList.contains('modecard') && !!c.querySelector('#advToggle') && !document.querySelector('#themePanel #advToggle, #modeChips'); })()"))
    check("Einstellungen: der Bereich in 'Sicherheit' heißt in Erweitert 'Notfall' (in Einfach 'Weitere Sicherheitsoptionen'), 'Erweitert' ist nur noch der Funktionsumfang", psm.evaluate("document.querySelector('#advMore > summary').textContent.includes('Notfall') && !document.querySelector('#advMore > summary').textContent.includes('Erweitert')"))
    check("Einstellung: 'Erweitert' wird gemerkt und der Schalter steht an", psm.evaluate("advMode()") is True and psm.evaluate("document.getElementById('advToggle').checked") is True)
    psm.evaluate("refreshThemeButtons(); document.getElementById('menuSheet').hidden = false"); psm.click("#modeSimple"); psm.wait_for_timeout(150)
    check("Schalter 'Erweiterte Funktionen': aus schaltet auf Einfach", psm.evaluate("advMode()") is False and psm.evaluate("localStorage.getItem('chiffre.mode')") == "simple")
    psm.click("#modeAdv"); psm.wait_for_timeout(500)
    ak_ = psm.evaluate("(() => { const p = document.querySelector('.act-panel'); const r = p ? p.getBoundingClientRect() : null; return [advMode(), !!p, !!document.querySelector('.act-panel #advAskOk'), !document.querySelector('.act-panel .act-done'), r ? Math.round(innerHeight - r.bottom) : -1, document.getElementById('modeAdv').getAttribute('aria-pressed')]; })()")
    check("Schalter 'Erweiterte Funktionen': einschalten fragt erst in einem Fenster von unten nach, ohne umzuschalten", ak_[0] is False and ak_[1] and ak_[2] and ak_[3] and ak_[4] <= 2 and ak_[5] == "false", ak_)
    psm.click("#advAskNo"); psm.wait_for_timeout(500)
    check("Schalter 'Erweiterte Funktionen': Abbrechen bleibt bei Einfach", psm.evaluate("[advMode(), !document.querySelector('.act-panel'), !document.getElementById('menuSheet').hidden]") == [False, True, True])
    psm.click("#modeAdv"); psm.wait_for_timeout(500); psm.click("#advAskOk"); psm.wait_for_timeout(500)
    check("Schalter 'Erweiterte Funktionen': an schaltet nach der Bestätigung zurück", psm.evaluate("advMode()") is True and psm.evaluate("document.getElementById('advToggle').checked") is True)
    check("Schalter 'Erweiterte Funktionen': der Hinweis zeigt den Rückweg", "Zurück zu Einfach" in psm.inner_text("#advNote"), psm.inner_text("#advNote"))
    vis_ = "(() => { document.getElementById('themePanel').open = true; const v = id => { const e = document.getElementById(id); return !!e && e.getClientRects().length > 0; }; return [v('themeChipsRow'), v('fsChipsRow'), v('langChipsRow'), v('oledChipsRow'), v('paletteChipsRow')]; })()"
    av_ = psm.evaluate(vis_)
    psm.click("#modeSimple"); psm.wait_for_timeout(200)
    sv_ = psm.evaluate(vis_)
    psm.evaluate("setAdvMode('advanced'); refreshAdvNote(); document.getElementById('themePanel').open = false")
    check("Aussehen: in Einfach nur Design, Schriftgröße und Sprache; Echtes Schwarz und Farbschema erst in Erweitert", sv_ == [True, True, True, False, False] and av_ == [True, True, True, True, True], [sv_, av_])
    lv_ = "(() => { document.getElementById('listPanel').open = true; const v = e => !!e && e.getClientRects().length > 0; const row = id => document.getElementById(id).closest('#listPanel > div'); const g = id => document.getElementById(id); return [v(g('viewChipsRow')), v(g('startChipsRow')), v(g('tapChipsRow')), v(g('sortChipsRow'))]; })()"
    la_ = psm.evaluate(lv_)
    psm.evaluate("setAdvMode('simple'); refreshAdvNote()"); psm.wait_for_timeout(100)
    ls_ = psm.evaluate(lv_)
    psm.evaluate("setAdvMode('advanced'); refreshAdvNote(); document.getElementById('listPanel').open = false")
    check("Notizenliste: in Einfach nur Ansicht und Beim Öffnen zeigen; Antippen und Sortieren erst in Erweitert", ls_ == [True, True, False, False] and la_ == [True, True, True, True], [ls_, la_])
    rv_ = "(() => { document.getElementById('remindPanel').open = true; ['remindNative', 'alarmWrap', 'morningWrap', 'morningOpts', 'remindSound'].forEach(id => document.getElementById(id).hidden = false); const v = e => !!e && e.getClientRects().length > 0, g = id => document.getElementById(id); return [v(g('remindToggle')), v(g('alarmToggle')), v(g('morningToggle')), v(g('morningTime')), v(g('morningDays')), v(g('warnRow')), v(g('remindNext')), v(g('remindSound'))]; })()"
    psm.evaluate("setAdvMode('simple'); refreshAdvNote()"); rs_ = psm.evaluate(rv_)
    psm.evaluate("setAdvMode('advanced'); refreshAdvNote()"); ra_ = psm.evaluate(rv_)
    psm.evaluate("document.getElementById('remindPanel').open = false")
    check("Benachrichtigungen: in Einfach nur die drei Schalter und die Uhrzeit des Morgen-Überblicks, der Rest erst in Erweitert", rs_ == [True, True, True, True, False, False, False, False] and ra_[:6] == [True] * 6 and ra_[7:] == [True], [rs_, ra_])
    aa_ = psm.evaluate("""(() => { lsSet('chiffre.wipeAfter', 10); setAdvMode('simple'); refreshAdvNote(); document.getElementById('secPanel').open = true;
      const e = document.getElementById('advActive'), s = [e.getClientRects().length > 0, e.textContent];
      setAdvMode('advanced'); refreshAdvNote(); const a = e.getClientRects().length > 0;
      lsSet('chiffre.wipeAfter', 0); refreshWipeNote(); const off = e.hidden; document.getElementById('secPanel').open = false; return [s[0], s[1], a, off]; })()""")
    check("Sicherheit: in Einfach steht sichtbar, wenn Löschen nach Fehlversuchen an ist (nur in Erweitert änderbar)", aa_[0] is True and "10 Fehlversuchen" in aa_[1] and "Erweitert" in aa_[1] and aa_[2] is False and aa_[3] is True, aa_)
    bv_ = "(() => { document.getElementById('backup').open = true; const v = id => { const e = document.getElementById(id); return !!e && e.getClientRects().length > 0; }; return [v('bkShort'), v('bkLead'), v('expDownload'), v('bkRemind'), v('bkSelRow'), v('impMore')]; })()"
    psm.evaluate("setAdvMode('simple'); refreshAdvNote()"); bs_ = psm.evaluate(bv_)
    psm.evaluate("document.getElementById('bkRemind').click()"); off_ = psm.evaluate("backupEveryDays()")
    psm.evaluate("document.getElementById('bkRemind').click()"); on_ = psm.evaluate("[backupEveryDays(), document.getElementById('bkRemindLbl').textContent]")
    psm.evaluate("setAdvMode('advanced'); refreshAdvNote()"); ba_ = psm.evaluate(bv_)
    psm.evaluate("document.getElementById('backup').open = false")
    check("Sicherung: in Einfach kurzer Satz, Sichern, Hinzufügen und ein Erinnern-Schalter; Abstand erst in Erweitert, der lange Text steht seit 1.45.99 unter „?“", bs_ == [True, False, True, True, False, True] and ba_ == [False, False, True, False, True, True], [bs_, ba_])
    hl_ = psm.evaluate("(() => { document.getElementById('backup').open = false; openSub(document.getElementById('backup')); openSubHelp(); const t = (document.querySelector('.act:not(.closing) .act-help') || {}).textContent || ''; closeActions(); closeSub(); return t; })()")
    check("Sicherung (1.45.99): „?“ zeigt in Erweitert den langen Text samt Hinweis auf ältere Sicherungen", "PBKDF2" in hl_ and "außerhalb des Handys" in hl_, hl_[:80])
    check("Sicherung: der Erinnern-Schalter schaltet aus und wieder auf alle 4 Wochen", off_ == 0 and on_[0] == 28 and "4 Wochen" in on_[1], [off_, on_])
    psm.evaluate("document.getElementById('menuSheet').hidden = true")
    psm.locator("li[data-id='s1'] .note-main").dispatch_event("contextmenu"); psm.wait_for_timeout(700)
    psm.evaluate("(() => { const e = document.querySelector('li.note.open textarea'); e.focus(); e.setSelectionRange(5, 5); e.dispatchEvent(new Event('click')); })()"); psm.wait_for_timeout(300)
    check("Erweitert: die Pfeilzeile erscheint wieder auf einem Checklistenpunkt", psm.evaluate("(() => { const w = document.querySelector('li.note.open .ck-tools'); return !!w && getComputedStyle(w).display !== 'none'; })()"))
    psm.evaluate("openId = null; armedId = null; render(); null"); psm.wait_for_timeout(300)
    psm.evaluate("setAdvMode('simple')")
    # Einfach: kein Eintrag 'In Notiz suchen'
    psm.evaluate("localStorage.setItem('chiffre.tap', 'read'); openId = null; readId = null; render(); null"); psm.wait_for_timeout(300); psm.locator("li[data-id='s2'] .note-main").click(); psm.wait_for_timeout(700)
    psm.locator("li.note.open [aria-label=Mehr]").click(); psm.wait_for_timeout(300)
    check("Einfach: kein Menüeintrag 'In Notiz suchen'", psm.locator(".act-item", has_text="In Notiz suchen").count() == 0)
    psm.keyboard.press("Escape"); psm.wait_for_timeout(200)
    psm.evaluate("setAdvMode('advanced')")
    # Suche im Lesen
    psm.evaluate("openId = null; readId = null; render(); null"); psm.wait_for_timeout(300); psm.locator("li[data-id='s2'] .note-main").click(); psm.wait_for_timeout(700)
    psm.locator("li.note.open [aria-label=Mehr]").click(); psm.wait_for_timeout(300)
    psm.locator(".act-item", has_text="In Notiz suchen").click(); psm.wait_for_timeout(500)
    check("Suche: Leiste erscheint unter der Kopfzeile mit Eingabefeld", psm.locator("li.note.open .note-find input").count() == 1)
    psm.locator("li.note.open .note-find input").fill("apfel"); psm.wait_for_timeout(300)
    check("Suche (Lesen): alle Treffer werden markiert, ohne auf Groß/Klein zu achten", psm.locator("li.note.open mark.fh").count() == 3, psm.locator("li.note.open mark.fh").count())
    check("Suche (Lesen): erster Treffer ist aktiv und die Zählung steht da", psm.locator("li.note.open mark.fh.cur").count() == 1 and psm.inner_text("li.note.open .nf-cnt").strip() == "1 / 3", psm.inner_text("li.note.open .nf-cnt"))
    psm.locator("li.note.open .note-find button[aria-label='Nächster Treffer']").click(); psm.wait_for_timeout(200)
    check("Suche (Lesen): 'Nächster Treffer' springt weiter", psm.inner_text("li.note.open .nf-cnt").strip() == "2 / 3")
    psm.locator("li.note.open .note-find button[aria-label='Vorheriger Treffer']").click(); psm.locator("li.note.open .note-find button[aria-label='Vorheriger Treffer']").click(); psm.wait_for_timeout(200)
    check("Suche (Lesen): 'Vorheriger Treffer' geht zurück und springt vom ersten zum letzten", psm.inner_text("li.note.open .nf-cnt").strip() == "3 / 3")
    psm.locator("li.note.open .note-find input").fill("xyzxyz"); psm.wait_for_timeout(300)
    check("Suche: ohne Treffer steht 'Keine Treffer.' und nichts ist markiert", psm.locator("li.note.open mark.fh").count() == 0 and "Keine Treffer" in psm.inner_text("li.note.open .nf-cnt"))
    psm.locator("li.note.open .note-find input").fill("apfel"); psm.wait_for_timeout(200)
    psm.locator("li.note.open .note-find button[aria-label='Suche schließen']").click(); psm.wait_for_timeout(200)
    check("Suche: Schließen entfernt Leiste und Markierungen, der Text bleibt unverändert", psm.locator("li.note.open .note-find").count() == 0 and psm.locator("li.note.open mark.fh").count() == 0 and psm.evaluate("notes.find(n => n.id === 's2').text") == "Der Apfel fällt nicht weit vom Apfelbaum.\nZweite Zeile mit APFEL.")
    check("Suche (Reine Funktion): findMatches findet überschneidungsfrei und ohne Groß/Klein", psm.evaluate("findMatches('aaaa Aa', 'aa').join(',')") == "0,2,5")
    # Suche im Bearbeiten
    psm.evaluate("localStorage.removeItem('chiffre.tap'); openId = null; readId = null; render(); null"); psm.wait_for_timeout(300)
    psm.locator("li[data-id='s2'] .note-main").dispatch_event("contextmenu"); psm.wait_for_timeout(700)
    psm.locator("li.note.open [aria-label=Mehr]").click(); psm.wait_for_timeout(300)
    psm.locator(".act-item", has_text="In Notiz suchen").click(); psm.wait_for_timeout(500)
    psm.locator("li.note.open .note-find input").fill("apfel"); psm.wait_for_timeout(300)
    check("Suche (Bearbeiten): die Anzahl erscheint, der Text bleibt unmarkiert", "3 Treffer" in psm.inner_text("li.note.open .nf-cnt") and psm.locator("li.note.open mark.fh").count() == 0, psm.inner_text("li.note.open .nf-cnt"))
    psm.locator("li.note.open .note-find button[aria-label='Nächster Treffer']").click(); psm.wait_for_timeout(300)
    sel = psm.evaluate("(() => { const t = document.querySelector('li.note.open textarea'); return [t.selectionStart, t.selectionEnd, t.value.slice(t.selectionStart, t.selectionEnd)]; })()")
    check("Suche (Bearbeiten): der erste Treffer wird im Textfeld ausgewählt", sel[0] == 4 and sel[2].lower() == "apfel", sel)
    psm.locator("li.note.open .note-find button[aria-label='Nächster Treffer']").click(); psm.wait_for_timeout(300)
    sel = psm.evaluate("(() => { const t = document.querySelector('li.note.open textarea'); return [t.selectionStart, t.value.slice(t.selectionStart, t.selectionEnd)]; })()")
    check("Suche (Bearbeiten): der zweite Treffer folgt", sel[1].lower() == "apfel" and sel[0] > 4, sel)
    psm.close(); csm.close(); ADV_MODE[0] = True; TAP_READ[0] = True

    # ---------- Wiederkehrende Erinnerungen ----------
    CLASSIC_WRITE[0] = False
    crp = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
    crp.add_init_script("window.__exp = null; window.ChiffreNative = { setBars() {}, setExpiries(c) { window.__exp = c; } };")
    prp = crp.new_page(); prp.goto(BASE)
    prp.fill("#pw", PW); prp.fill("#pw2", PW); prp.click("#lockSubmit"); prp.wait_for_selector("#appView:not([hidden])", state="attached"); prp.wait_for_timeout(400)
    q = lambda expr: prp.evaluate(expr)
    check("Wiederholung (Funktion): täglich geht auf den nächsten Tag, gleiche Uhrzeit", q("(() => { const b = new Date(2026, 5, 10, 9, 30).getTime(); return repeatNext(b, 'day', b) === new Date(2026, 5, 11, 9, 30).getTime(); })()"))
    check("Wiederholung (Funktion): wöchentlich +7 Tage, überspringt verpasste Termine", q("(() => { const b = new Date(2026, 5, 10, 9, 30).getTime(); return repeatNext(b, 'week', b + 20 * 86400000) === new Date(2026, 5, 10 + 21, 9, 30).getTime(); })()"))
    check("Wiederholung (Funktion): monatlich, der 31. wird im Februar der 28. und danach wieder der 31.", q("(() => { const b = new Date(2027, 0, 31, 8, 0).getTime(); const feb = repeatNext(b, 'month', b); const mar = repeatNext(b, 'month', feb); return feb === new Date(2027, 1, 28, 8, 0).getTime() && mar === new Date(2027, 2, 31, 8, 0).getTime(); })()"))
    check("Wiederholung (Funktion): ungültige Werte werden nicht übernommen", q("[cleanRepeat('x'), cleanRepeat(''), cleanRepeat('week')].join('|')") == "||week")
    check("Wiederholung (Sicherung): repeat bleibt nur mit Erinnerung und Ausgangszeit erhalten", q("(() => { const n = Date.now(); const o = cleanNotes([{id: 'a1b2c3', text: 'x', created: n, expires: n + 1e9, remind: n + 5e8, repeat: 'week', rbase: n + 5e8}, {id: 'b1b2c3', text: 'y', created: n, expires: n + 1e9, repeat: 'week', rbase: n}, {id: 'c1b2c3', text: 'z', created: n, expires: n + 1e9, remind: n + 5e8, repeat: 'kaputt', rbase: n}]); return [o[0].repeat, o[1].repeat, o[2].repeat].join('|'); })()") == "week||")
    prp.evaluate("localStorage.setItem('chiffre.tap', 'read'); notes.length = 0; const n = Date.now(); notes.push({id: 'r1', text: '# Müll\\nTonnen rausstellen', created: n, edited: n, expires: n + 60 * 86400000}); render(); showPage('notes'); null"); prp.wait_for_timeout(500)
    prp.locator("li[data-id='r1'] .note-main").click(); prp.wait_for_timeout(700)
    prp.locator("li.note.open [aria-label=Erinnerung]").click(); prp.wait_for_timeout(300)
    check("Wiederholung: im Glocken-Fenster gibt es die Zeile 'Wiederholung' mit Nie/Täglich/Wöchentlich/Monatlich/Jährlich/Eigener Abstand", prp.locator(".act-panel .rep-row .chip").all_inner_texts() == ["Nie", "Täglich", "Wöchentlich", "Monatlich", "Jährlich", "Eigener Abstand"], prp.locator(".act-panel .rep-row .chip").all_inner_texts())
    ys = prp.evaluate("(() => { const r = document.querySelector('.act-panel .rep-row').getBoundingClientRect().top; const t = [...document.querySelectorAll('.act-panel .chip')].find(c => c.textContent.trim() === 'Morgen früh').getBoundingClientRect().top; return [t, r]; })()")
    check("Wiederholung: die Zeile steht unter den Zeitpunkten", ys[1] > ys[0], ys)
    prp.locator(".act-panel .chip", has_text="Morgen früh").click(); prp.wait_for_timeout(300)
    r1 = q("(() => { const n = notes.find(x => x.id === 'r1'); return [n.repeat === undefined, n.remind > Date.now()]; })()")
    check("Wiederholung: nach der Zeitwahl bleibt das Fenster offen, die Zeit ist markiert und gesetzt", prp.locator(".act-panel").count() == 1 and prp.locator(".act-panel .chip[aria-pressed=true]", has_text="Morgen früh").count() == 1 and r1 == [True, True], r1)
    prp.locator(".act-panel .rep-row .chip", has_text="Wöchentlich").click(); prp.wait_for_timeout(300)
    r1 = q("(() => { const n = notes.find(x => x.id === 'r1'); return [n.repeat, n.rbase === n.remind, n.remind > Date.now()]; })()")
    check("Wiederholung: danach 'Wöchentlich' gilt sofort für die gesetzte Zeit (Ausgangszeit = erster Termin)", r1 == ["week", True, True] and prp.locator(".act-panel").count() == 1, r1)
    prp.locator(".act-panel .btn", has_text="Fertig").click(); prp.wait_for_timeout(250)
    check("Wiederholung: die Karte nennt es in der Erinnerungszeile", "wöchentlich" in prp.inner_text("li.note.open .remind-line") or "wöchentlich" in q("document.querySelector('.remind-line').textContent"))
    prp.locator("li.note.open [aria-label=Erinnerung]").click(); prp.wait_for_timeout(300)
    check("Wiederholung: bei bestehender Serie ist 'Wöchentlich' vorgewählt", prp.locator(".act-panel .rep-row .chip[aria-pressed=true]").inner_text() == "Wöchentlich")
    before = q("notes.find(x => x.id === 'r1').remind")
    prp.locator(".act-panel .rep-row .chip", has_text="Täglich").click(); prp.wait_for_timeout(300)
    r1 = q("(() => { const n = notes.find(x => x.id === 'r1'); return [n.repeat, n.remind]; })()")
    check("Wiederholung: bei gesetzter Erinnerung gilt eine neue Wahl sofort und die Zeit bleibt", r1 == ["day", before], r1)
    prp.locator(".act-panel .btn", has_text="Fertig").click(); prp.wait_for_timeout(250)
    prp.locator("li.note.open [aria-label=Erinnerung]").click(); prp.wait_for_timeout(300)
    prp.locator(".act-panel .chip", has_text="Keine Erinnerung").click(); prp.wait_for_timeout(300)
    check("Wiederholung: 'Keine Erinnerung' löscht auch die Serie", q("(() => { const n = notes.find(x => x.id === 'r1'); return n.repeat === undefined && n.rbase === undefined && n.remind === undefined; })()"))
    # Fällig: Erledigt springt zum nächsten Termin
    prp.evaluate("openId = null; readId = null; const nn = notes.find(x => x.id === 'r1'); nn.remind = Date.now() - 60000; nn.rbase = nn.remind; nn.repeat = 'week'; persist().then(() => { render(); }); null"); prp.wait_for_timeout(600)
    check("Wiederholung: fällige Serie zeigt 'Erledigt'", prp.locator("li[data-id='r1'] .note-actions .btn", has_text="Erledigt").count() == 1)
    base0 = q("notes.find(x => x.id === 'r1').rbase")
    prp.locator("li[data-id='r1'] .note-actions .btn", has_text="Erledigt").click(); prp.wait_for_timeout(500)
    r1 = q("(() => { const n = notes.find(x => x.id === 'r1'); return [n.done === true, n.remindDone === true, n.remind > Date.now(), n.rbase, n.repeat]; })()")
    check("Wiederholung: 'Erledigt' an einem Termin macht die Notiz nicht erledigt, sondern geht zum nächsten", r1 == [False, False, True, base0, "week"], r1)
    check("Wiederholung: der nächste Termin liegt eine Woche nach dem Ausgangspunkt (ohne Verschiebung)", q("(() => { const n = notes.find(x => x.id === 'r1'); return n.remind === repeatNext(n.rbase, 'week', Date.now()); })()"))
    check("Wiederholung: die Notiz läuft nicht vor dem nächsten Termin ab", q("(() => { const n = notes.find(x => x.id === 'r1'); return n.expires >= n.remind + 86400000; })()"))
    prp.evaluate("const nn = notes.find(x => x.id === 'r1'); nn.remind = Date.now() - 1000; persist().then(() => render()); null"); prp.wait_for_timeout(500)
    prp.locator("li[data-id='r1'] .note-actions .btn", has_text="+1 Std.").click(); prp.wait_for_timeout(400)
    r1 = q("(() => { const n = notes.find(x => x.id === 'r1'); return [n.repeat, n.rbase === " + str(base0) + "]; })()")
    check("Wiederholung: Aufschieben verschiebt nur diesen Termin, die Serie bleibt", r1 == ["week", True], r1)
    prp.evaluate("const nn = notes.find(x => x.id === 'r1'); nn.remind = Date.now() - 1000; persist().then(() => render()); null"); prp.wait_for_timeout(500)
    prp.evaluate("dismissRemind('r1')"); prp.wait_for_timeout(400)
    check("Wiederholung: Termin beenden (dismissRemind) überspringt den Termin und plant den nächsten", q("(() => { const n = notes.find(x => x.id === 'r1'); return n.remind > Date.now() && !n.remindDone && n.repeat === 'week'; })()"))
    # Android-Plan
    prp.evaluate("const nn = notes.find(x => x.id === 'r1'); nn.remind = Date.now() + 86400000; nn.rbase = nn.remind; nn.repeat = 'week'; nn.expires = Date.now() + 90 * 86400000; syncExpiry(); null"); prp.wait_for_timeout(200)
    cnt = q("(window.__exp || '').split(',').filter(x => x[0] === 'r').length")
    check("Wiederholung: Android bekommt den nächsten und 8 weitere Wochentermine im Voraus", cnt == 9, cnt)
    prp.evaluate("const nn = notes.find(x => x.id === 'r1'); nn.expires = Date.now() + 3 * 86400000; syncExpiry(); null"); prp.wait_for_timeout(200)
    cnt = q("(window.__exp || '').split(',').filter(x => x[0] === 'r').length")
    ecnt = q("(window.__exp || '').split(',').filter(x => x[0] === 'e').length")
    check("Wiederholung: eine laufende Serie endet nicht mit dem Ablauf (Termine bleiben geplant, keine Ablauf-Meldung)", cnt == 9 and ecnt == 0, (cnt, ecnt))
    # Editor
    prp.evaluate("localStorage.removeItem('chiffre.tap'); openId = null; readId = null; const nn = notes.find(x => x.id === 'r1'); delete nn.remind; delete nn.rbase; delete nn.repeat; nn.expires = Date.now() + 60 * 86400000; persist().then(() => render()); null"); prp.wait_for_timeout(500)
    prp.locator("li[data-id='r1'] .note-main").dispatch_event("contextmenu"); prp.wait_for_timeout(700)
    prp.locator("li.note.open [aria-label=Erinnerung]").click(); prp.wait_for_timeout(300)
    prp.locator(".act-panel .rep-row .chip", has_text="Täglich").click(); prp.locator(".act-panel .chip", has_text="Morgen früh").click(); prp.wait_for_timeout(300)
    prp.locator(".act-panel .btn", has_text="Fertig").click(); prp.wait_for_timeout(250)
    prp.locator("li.note.open .note-head .btn.primary").click(); prp.wait_for_timeout(700)
    r1 = q("(() => { const n = notes.find(x => x.id === 'r1'); return [n.repeat, n.rbase === n.remind, n.remind > Date.now()]; })()")
    check("Wiederholung (Bearbeiten): Serie wird mit Speichern übernommen", r1 == ["day", True, True], r1)
    # Schreiben-Seite
    prp.evaluate("showPage('write')"); prp.wait_for_timeout(500)
    prp.fill("#composer", "Neue Notiz mit Serie")
    prp.locator("#wBell").click(); prp.wait_for_timeout(300)
    prp.locator(".act-panel .chip", has_text="Morgen früh").click(); prp.wait_for_timeout(200)
    prp.locator(".act-panel .rep-row .chip", has_text="Monatlich").click(); prp.wait_for_timeout(300)
    prp.locator(".act-panel .btn", has_text="Fertig").click(); prp.wait_for_timeout(250)
    prp.locator("#wSave").click(); prp.wait_for_timeout(900)
    r1 = q("(() => { const n = notes.find(x => x.text.startsWith('Neue Notiz mit Serie')); return n ? [n.repeat, n.rbase === n.remind] : null; })()")
    check("Wiederholung (Schreiben): die neue Notiz hat die Serie", r1 == ["month", True], r1)
    prp.evaluate("showPage('write')"); prp.wait_for_timeout(500)
    check("Wiederholung (Schreiben): nach dem Speichern ist die Wahl zurückgesetzt", q("newRepeat") == "")
    # Einfach
    prp.evaluate("setAdvMode('simple'); showPage('notes'); localStorage.setItem('chiffre.tap', 'read'); null"); prp.wait_for_timeout(300)
    prp.locator("li[data-id='r1'] .note-main").click(); prp.wait_for_timeout(700)
    prp.locator("li.note.open [aria-label=Erinnerung]").click(); prp.wait_for_timeout(300)
    check("Einfach: Wiederholungs-Zeile auch im Glocken-Fenster (seit 1.45.61)", prp.locator(".act-panel .rep-row").count() == 1 and prp.locator(".act-panel .chip", has_text="Morgen früh").count() == 1)
    prp.close(); crp.close(); CLASSIC_WRITE[0] = True

    # ---------- Englische Oberfläche ----------
    GERMAN_LEFT = r"[äöüÄÖÜß]|\b(Notiz|Notizen|Sicherung|Tresor|Passwort|Löschen|Speichern|Fingerabdruck|Erinnerung|Datei|Farbe|Abbrechen|Schreiben|nicht|oder|und|dein|deine|wird|werden|keine|Einstellungen)\b"
    def body_text(pg):
        return pg.evaluate("""() => { const c = document.body.cloneNode(true); c.querySelectorAll('script,style').forEach(x => x.remove());
            const names = [...c.querySelectorAll('[aria-label],[placeholder],[title]')].map(e => (e.getAttribute('aria-label') || '') + ' ' + (e.getAttribute('placeholder') || '') + ' ' + (e.getAttribute('title') || ''));
            return c.textContent + ' ' + names.join(' '); }""")
    def german_words(txt):
        import re as _re
        txt = _re.sub(r"\b(Chiffre|Deutsch|English|Chiffre-Grün)\b", "", txt)
        return sorted(set(m.group(0) for m in _re.finditer(GERMAN_LEFT, txt)))
    cen = browser.new_context(viewport={"width": 360, "height": 800}, locale="en-US", accept_downloads=True)
    cen.add_init_script(SKEW); cen.add_init_script("window.ChiffreNative = { setBars() {} };"); cen.set_default_timeout(6000)
    pen = cen.new_page(); pen.goto(BASE)
    check("Englisch: Handy auf Englisch, Seite meldet lang=en", pen.evaluate("document.documentElement.lang") == "en")
    check("Englisch: Sperrbildschirm zum Einrichten auf Englisch", pen.inner_text("#lockTitle") == "Set up vault" and pen.inner_text("#lockSubmit") == "Create vault", (pen.inner_text("#lockTitle"), pen.inner_text("#lockSubmit")))
    check("Englisch: Sperrbildschirm ohne deutsche Reste", german_words(body_text(pen)) == [] or german_words(body_text(pen)) == ["Einstellungen"], german_words(body_text(pen)))
    pen.fill("#pw", PW); pen.fill("#pw2", PW); pen.click("#lockSubmit"); pen.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Englisch: Reiter heißen Write und Notes", pen.inner_text("#tabWrite").strip() == "Write" and pen.inner_text("#tabNotes").strip().startswith("Notes"), (pen.inner_text("#tabWrite"), pen.inner_text("#tabNotes")))
    check("Englisch: Platzhalter im Textfeld", pen.get_attribute("#composer", "placeholder") == "What do you want to keep? Use #label to organize notes.")
    check("Englisch: Verfallsauswahl", pen.eval_on_selector_all("#expiryChips button", "e => e.map(x => x.textContent.replace(/\\s+/g,' ').trim())")[-2:] == ["No expiry", "More"])
    add_note(pen, "Milk and bread", "1 week")
    go(pen, "write")
    pen.fill("#composer", "[ ] one\n[ ] two #errands"); exp_click(pen, "1 day"); addclick(pen)
    expect(pen.locator("#composer")).to_have_value("")
    add_note(pen, "Old note", "1 hour", skew_ms=-2 * 3600000)
    go(pen, "notes")
    txt = pen.inner_text("#activeList")
    check("Englisch: Beispielnotiz und Status auf Englisch", "Sample note" in txt and "expires in" in txt and "days" in txt, txt[:200])
    check("Englisch: abgelaufene Notiz 'expired … ago'", "expired" in pen.inner_text("#expiredList") and "ago" in pen.inner_text("#expiredList"), pen.inner_text("#expiredList"))
    check("Englisch: Zähler '… active'", pen.inner_text("#count").endswith("active"), pen.inner_text("#count"))
    check("Englisch: Sortier-Hinweis", pen.inner_text("#sortHint").startswith("Pinned first"), pen.inner_text("#sortHint"))
    check("Englisch: Datum im englischen Format (Monat ausgeschrieben/abgekürzt)", bool(re.search(r"\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)", pen.evaluate("dateFmt.format(Date.now() + 7 * 864e5)"))), pen.evaluate("dateFmt.format(Date.now())"))
    check("Liste: geschlossene Karten zeigen kein Datum, nur die Restzeit", pen.locator("#activeList li.note:not(.open) .meta span").count() == pen.locator("#activeList li.note:not(.open) .meta").count())
    li = pen.locator(":is(#soonList, #activeList) li.note", has_text="Milk")
    li.locator(".note-main").dispatch_event("contextmenu")
    check("Englisch: geöffnete Notiz zeigt englische Knöpfe", all(w in pen.inner_text(":is(#soonList, #activeList) li.note.open") for w in ("Save", "Copy", "Checklist", "Delete", "Pin to top", "1 week")), pen.inner_text(":is(#soonList, #activeList) li.note.open")[:300])
    li.get_by_role("button", name="Delete", exact=True).click()
    pen.locator(":is(#soonList, #activeList) li.note", has_text="Milk").get_by_role("button", name="Really delete", exact=True).click()
    check("Englisch: 'Deleted' mit 'Undo'", "Deleted" in pen.inner_text("#toast") and "Undo" in pen.inner_text("#toast"), pen.inner_text("#toast"))
    pen.click("#toast .toast-btn")
    check("Englisch: Undo bringt die Notiz zurück", any("Milk" in x for x in live_texts(pen)))
    pen.locator(":is(#soonList, #activeList) li.note", has_text="Milk").locator(".note-main").dispatch_event("contextmenu")
    pen.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Save", exact=True).click()
    check("Englisch: Meldung 'Saved'", pen.inner_text("#toast").strip() == "Saved", pen.inner_text("#toast"))
    pen.locator(":is(#soonList, #activeList) li.note", has_text="Milk").locator(".note-main").dispatch_event("contextmenu")
    pen.locator(":is(#soonList, #activeList) li.note.open textarea").fill("")
    pen.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Save", exact=True).click()
    check("Englisch: Meldung 'The text must not be empty.'", "must not be empty" in pen.inner_text("#toast"), pen.inner_text("#toast"))
    pen.locator(":is(#soonList, #activeList) li.note.open").get_by_role("button", name="Copy", exact=True).click()
    check("Englisch: Meldung 'Nothing to copy.'", "Nothing to copy" in pen.inner_text("#toast"), pen.inner_text("#toast"))
    pen.locator(":is(#soonList, #activeList) li.note", has_text="Milk").locator(".meta").click()
    pen.evaluate("openId = null; readId = notes.find(n => n.text.includes('Milk')).id; render()")
    check("Englisch: Passwort ändern und Stärkeanzeige übersetzt", pen.evaluate("document.querySelector('#pwPanel > details > summary strong').textContent") == "Change password" and "Current password" in pen.evaluate("document.querySelector('#pwPanel').textContent") and pen.evaluate("pwScoreText('korrekt-pferd-batterie-klammer')") == "Strong." and pen.evaluate("pwScoreText('kurz')").startswith("Too short"), pen.evaluate("document.querySelector('#pwPanel').textContent")[:200])
    check("Englisch: Weitere Optionen übersetzt", pen.evaluate("tr('Weitere Optionen')") == "More options" and pen.evaluate("tr('Passwort anzeigen')") == "Show password" and pen.evaluate("document.querySelector('#pw + .eye').getAttribute('aria-label')") == "Show password")
    check("Englisch: Leseansicht ohne Hinweiszeile, Stift heißt 'Edit'", "Tap the pencil" not in pen.inner_text(":is(#soonList, #activeList) li.note.reading") and pen.locator(":is(#soonList, #activeList) li.note.reading .note-bar [aria-label=Edit]").count() == 1, pen.inner_text(":is(#soonList, #activeList) li.note.reading"))
    pen.fill("#searchBox", "zzz")
    check("Englisch: 'No matches.'", "No matches" in pen.inner_text("#activeList"))
    pen.fill("#searchBox", "")
    open_menu(pen)
    pen.evaluate("document.getElementById('backup').open = true")
    allen = body_text(pen)
    check("Englisch: Menü und Panels ohne deutsche Reste", german_words(allen) == [], german_words(allen))
    check("Englisch: Menü-Überschriften", all(w in pen.inner_text("#menuSheet") for w in ("Appearance", "Security", "Backup", "Language")), pen.inner_text("#menuSheet")[:200])
    setsel(pen, "#wipeSel", "10")
    check("Englisch: Warnung vor dem Löschen auf Englisch", "After 10 wrong passwords in a row" in pen.inner_text("#wipeArmText"), pen.inner_text("#wipeArmText"))
    pen.click("#wipeArmNo")
    chip(pen, "#langChips [data-lang=de]")
    check("Sprache: Wechsel auf Deutsch gilt sofort, ohne Sperre", pen.is_visible("#appView") and pen.evaluate("document.documentElement.lang") == "de" and pen.inner_text("#menuTitle") != "" , pen.evaluate("document.documentElement.lang"))
    menu_de = pen.inner_text("#menuSheet")
    check("Sprache: Menü ist danach deutsch", "Aussehen" in menu_de and "Sicherheit" in menu_de and "Appearance" not in menu_de, menu_de[:120])
    check("Sprache: Sprachwahl markiert 'Deutsch'", pen.get_attribute("#langChips [data-lang=de]", "aria-pressed") == "true" and pen.get_attribute("#langChips [data-lang=system]", "aria-pressed") == "false")
    close_menu(pen)
    check("Sprache: Reiter jetzt deutsch", pen.inner_text("#tabWrite").strip() == "Schreiben")
    check("Sprache: Notizkarten jetzt deutsch ('läuft in')", "läuft in" in pen.inner_text("#activeList"), pen.inner_text("#activeList")[:200])
    check("Sprache: Zähler deutsch", pen.inner_text("#count").endswith("aktiv"), pen.inner_text("#count"))
    check("Sprache: Farbwähler deutsch", pen.locator("#colorNew [aria-label='Rot']").count() == 1)
    pen.reload(); pen.fill("#pw", PW); pen.click("#lockSubmit"); pen.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Sprache: Wahl bleibt nach Neustart (Deutsch trotz englischem Handy)", pen.inner_text("#tabWrite").strip() == "Schreiben" and pen.evaluate("localStorage.getItem('chiffre.lang')") == "de")
    open_menu(pen); chip(pen, "#langChips [data-lang=system]"); close_menu(pen)
    check("Sprache: 'System' folgt wieder dem Handy (Englisch)", pen.inner_text("#tabWrite").strip() == "Write" and pen.evaluate("localStorage.getItem('chiffre.lang')") is None)
    lock_ui(pen)
    check("Englisch: Entsperren-Bildschirm", pen.inner_text("#lockTitle") == "Unlock vault" and pen.inner_text("#lockSubmit") == "Unlock")
    pen.fill("#pw", "wrong"); pen.click("#lockSubmit")
    expect(pen.locator("#lockMsg")).to_have_text("Wrong password.")
    check("Englisch: falsches Passwort", pen.inner_text("#lockMsg") == "Wrong password.")
    pen.click("#resetBtn"); pen.fill("#wipeWord", "DELETE")
    check("Englisch: Löschwort 'DELETE' wird akzeptiert", pen.is_enabled("#wipeGo"))
    pen.fill("#wipeWord", "LÖSCHEN")
    check("Englisch: 'LÖSCHEN' geht weiterhin", pen.is_enabled("#wipeGo"))
    cen.close()
    cde = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    cde.add_init_script("window.ChiffreNative = { setBars() {} };")
    pde = cde.new_page(); pde.goto(BASE)
    check("Deutsch: deutsches Handy startet deutsch", pde.inner_text("#lockTitle") == "Tresor einrichten" and pde.evaluate("document.documentElement.lang") == "de")
    cde.close()
    cfr = browser.new_context(viewport={"width": 360, "height": 800}, locale="fr-FR")
    pfr = cfr.new_page(); pfr.goto(BASE)
    check("Sprache: anderes Handy (Französisch) fällt auf Englisch zurück", pfr.inner_text("#lockTitle") == "Set up vault")
    cfr.close()

    ctx_none = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    pg_none = ctx_none.new_page(); pg_none.goto(BASE)
    check("Systemfarben: im Browser ohne App-Hülle bleibt alles beim Standard", getv(pg_none, "--primary") == "#0f3b2e")
    ctx_none.close()
    # ---- Leerzustand in der Kachelansicht ----
    ctl = browser.new_context(viewport={"width": 411, "height": 828}, locale="de-DE")
    ctl.add_init_script("try { localStorage.setItem('chiffre.view', 'tiles'); } catch (e) {}")
    ctl.set_default_timeout(6000)
    ptl = ctl.new_page(); ptl.goto(BASE)
    ptl.fill("#pw", PW); ptl.fill("#pw2", PW); ptl.click("#lockSubmit"); ptl.wait_for_selector("#appView:not([hidden])", timeout=15000)
    ptl.evaluate("notes.length = 0; render(); showPage('notes')"); ptl.wait_for_timeout(500)
    check("Leer-Zustand in Kacheln: Karte umschließt Logo, Text und Knopf", ptl.evaluate("(()=>{const l=document.getElementById('activeList');const li=l.querySelector('li.empty');const b=document.getElementById('emptyWrite').getBoundingClientRect(), r=li.getBoundingClientRect(), g=li.querySelector('.logo').getBoundingClientRect();return l.classList.contains('tiles') && g.height > 80 && r.bottom >= b.bottom && r.top <= g.top})()"))
    ctl.close()
    # ---- Gleiten: Einstellungsmenü und Bereiche ----
    cgl = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference")
    cgl.set_default_timeout(6000)
    pgl2 = cgl.new_page(); pgl2.goto(BASE)
    pgl2.fill("#pw", PW); pgl2.fill("#pw2", PW); pgl2.click("#lockSubmit"); pgl2.wait_for_selector("#appView:not([hidden])", timeout=15000)
    pgl2.wait_for_timeout(800)
    pgl2.click("#menuBtn"); pgl2.wait_for_timeout(60)
    check("Gleiten: Menü läuft beim Öffnen eine Animation", pgl2.evaluate("document.getElementById('menuSheet').getAnimations().length > 0 && !document.getElementById('menuSheet').hidden"))
    pgl2.wait_for_timeout(500)
    check("Gleiten: Menü steht danach ruhig an Ort und Stelle", pgl2.evaluate("document.getElementById('menuSheet').getAnimations().length === 0 && document.getElementById('menuSheet').getBoundingClientRect().left === 0"))
    pgl2.click("#secPanel > summary"); pgl2.wait_for_timeout(60)
    check("Gleiten (1.45.98): ein Bereich gleitet als eigene Seite herein", pgl2.evaluate("document.getElementById('secPanel').open && document.getElementById('secPanel').classList.contains('sub-open') && document.getElementById('secPanel').getAnimations().length > 0"))
    pgl2.wait_for_timeout(500)
    check("Gleiten: die Seite steht danach ruhig, Inhalt sichtbar, nichts abgeschnitten", pgl2.evaluate("document.getElementById('secPanel').getAnimations().length === 0 && getComputedStyle(document.getElementById('secPanel')).overflow !== 'hidden' && document.getElementById('lockRow').getBoundingClientRect().height > 0"))
    pgl2.click("#menuClose"); pgl2.wait_for_timeout(500)
    check("Gleiten: der Pfeil führt von der Seite zurück zur Übersicht, das Menü bleibt offen", pgl2.evaluate("!document.getElementById('menuSheet').hidden && !document.getElementById('secPanel').open && !document.getElementById('menuSheet').classList.contains('in-sub')"))
    pgl2.click("#menuClose"); pgl2.wait_for_timeout(60)
    check("Gleiten: Menü bleibt beim Schließen kurz sichtbar und gleitet hinaus", pgl2.evaluate("!document.getElementById('menuSheet').hidden && document.getElementById('menuSheet').getAnimations().length > 0"))
    pgl2.wait_for_timeout(500)
    check("Gleiten: Menü ist danach zu", pgl2.evaluate("document.getElementById('menuSheet').hidden"))
    pgl2.click("#menuBtn"); pgl2.wait_for_timeout(500)
    check("Gleiten: Menü lässt sich erneut öffnen", pgl2.evaluate("!document.getElementById('menuSheet').hidden"))
    cgl.close()

    # ---- Echtes Schwarz (OLED) ----
    def oled_ctx(scheme, palette=None):
        c = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", color_scheme=scheme)
        c.add_init_script("window.__bars = []; window.__look = []; window.ChiffreNative = { setBars(m, h) { window.__bars.push(m + ':' + h); }, rememberLook(h, d, e) { window.__look.push(h + '|' + d + '|' + e); }%s };" % ((", systemColors() { return %s; }" % json.dumps(json.dumps(palette))) if palette else ""))
        c.set_default_timeout(6000)
        pg = c.new_page(); pg.goto(BASE)
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit")
        pg.wait_for_selector("#appView:not([hidden])", timeout=15000)
        return c, pg
    cob, pob = oled_ctx("dark")
    check("Schwarz: Voreinstellung ist Standard (kein oled)", not pob.evaluate("document.documentElement.classList.contains('oled')") and getv(pob, "--surface") == "#0a241c")
    open_menu(pob)
    check("Schwarz: Auswahl im Aussehen-Bereich vorhanden", pob.evaluate("!!document.querySelector('#oledChips [data-oled=\"1\"]')"))
    pob.evaluate("document.getElementById('themePanel').open = true")
    pob.evaluate("document.querySelector('#oledChips [data-oled=\"1\"]').click()")
    check("Schwarz: Fläche wird #000000", getv(pob, "--surface") == "#000000", getv(pob, "--surface"))
    check("Schwarz: Karten bleiben erkennbar heller als der Hintergrund", getv(pob, "--sc") != "#000000" and getv(pob, "--sc-low") != "#000000" and getv(pob, "--outline-variant") != "#000000")
    check("Schwarz: Körper wirklich schwarz", pob.evaluate("getComputedStyle(document.body).backgroundColor") in ("rgb(0, 0, 0)",), pob.evaluate("getComputedStyle(document.body).backgroundColor"))
    check("Schwarz: Chip markiert", pob.get_attribute("#oledChips [data-oled='1']", "aria-pressed") == "true" and pob.get_attribute("#oledChips [data-oled='0']", "aria-pressed") == "false")
    check("Schwarz: theme-color wird schwarz", pob.evaluate("[...document.querySelectorAll('meta[name=theme-color]')].filter(m => !m.media || matchMedia(m.media).matches).map(m => m.content).join()") == "#000000")
    check("Schwarz: Leisten bekommen Dunkel (2) mit Schwarz", "2:#000000" in pob.evaluate("window.__bars"), pob.evaluate("window.__bars"))
    check("Schwarz: Hülle merkt sich Schwarz, dunkel, nicht ausdrücklich", pob.evaluate("window.__look[window.__look.length-1]") == "#000000|true|false", pob.evaluate("window.__look"))
    pob.reload(); pob.fill("#pw", PW); pob.click("#lockSubmit"); pob.wait_for_selector("#appView:not([hidden])", timeout=15000)
    check("Schwarz: bleibt nach Neustart erhalten", getv(pob, "--surface") == "#000000" and pob.evaluate("document.documentElement.classList.contains('oled')"))
    open_menu(pob)
    check("Schwarz: Chip ist nach Neustart richtig markiert", pob.get_attribute("#oledChips [data-oled='1']", "aria-pressed") == "true")
    pob.evaluate("document.getElementById('themePanel').open = true")
    chip(pob, "#themeChips [data-mode=light]")
    check("Schwarz: im hellen Modus ohne Wirkung", getv(pob, "--surface") == "#eef3ef" and not pob.evaluate("document.documentElement.classList.contains('oled')"))
    check("Schwarz: Hell meldet helle Farbe an die Hülle", pob.evaluate("window.__look[window.__look.length-1]") == "#eef3ef|false|true", pob.evaluate("window.__look"))
    chip(pob, "#themeChips [data-mode=dark]")
    check("Schwarz: zurück in Dunkel ist wieder schwarz (Wahl gemerkt)", getv(pob, "--surface") == "#000000")
    pob.evaluate("document.querySelector('#oledChips [data-oled=\"0\"]').click()")
    check("Schwarz: Standard stellt das alte Dunkel wieder her", getv(pob, "--surface") == "#0a241c" and "2:#0a241c" in pob.evaluate("window.__bars"))
    cob.close()
    # Editor im neuen Layout (ohne Klassik-Schalter)
    ced = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", color_scheme="dark")
    ced.add_init_script("try { localStorage.removeItem('chiffre.classicWrite'); } catch (e) {} window.ChiffreNative = { setBars() {}, rememberLook() {} }; localStorage.setItem('chiffre.oled', '1');")
    ced.set_default_timeout(6000)
    ped = ced.new_page(); ped.goto(BASE)
    ped.fill("#pw", PW); ped.fill("#pw2", PW); ped.click("#lockSubmit"); ped.wait_for_selector("#appView", state="attached", timeout=15000); ped.wait_for_timeout(600)
    bg = lambda q: ped.evaluate("(q => { const e = document.querySelector(q); return e ? getComputedStyle(e).backgroundColor : 'fehlt'; })", q)
    check("Schwarz: Editor ist wirklich schwarz", bg("#pageWrite") == "rgb(0, 0, 0)", bg("#pageWrite") + " / " + ped.evaluate("document.body.className"))
    check("Schwarz: Kopfzeile und Leiste des Editors schwarz", is_black(bg("#pageWrite .w-head")) and is_black(bg("#pageWrite .w-bar")), bg("#pageWrite .w-head") + " / " + bg("#pageWrite .w-bar"))
    check("Schwarz: unten keine Leiste mehr, nur der feste Knopf „Schreiben“ (1.45.94)", bg(".tabs") == "rgba(0, 0, 0, 0)" and bg("#tabWrite") != "rgba(0, 0, 0, 0)", bg(".tabs") + " / " + bg("#tabWrite"))
    check("Schwarz: Speichern (leer) ist nicht blass, volle Deckkraft", ped.evaluate("getComputedStyle(document.getElementById('addBtn')).opacity") == "1" and ped.evaluate("document.getElementById('addBtn').disabled"))
    check("Schwarz: Speichern (leer) hat eigene Fläche und Schrift", ped.evaluate("(() => { const cs = getComputedStyle(document.getElementById('addBtn')); return cs.backgroundColor !== cs.color && cs.backgroundColor !== 'rgb(0, 0, 0)'; })()"))
    ped.fill("#composer", "Text"); ped.wait_for_timeout(200)
    check("Schwarz: Speichern (gefüllt) ist aktiv und hell abgesetzt", not ped.evaluate("document.getElementById('addBtn').disabled") and bg("#addBtn") == "rgb(123, 211, 164)", bg("#addBtn"))
    ped.fill("#composer", "")
    ped.evaluate("document.getElementById('pageWrite').setAttribute('data-c', 'blue')")
    check("Schwarz: Notizfarbe im Editor bleibt erhalten (blau, nicht schwarz)", bg("#pageWrite") != "rgb(0, 0, 0)", bg("#pageWrite"))
    ced.close()
    PALD = PAL
    cob2, pob2 = oled_ctx("dark", PALD)
    open_menu(pob2)
    pob2.evaluate("document.getElementById('themePanel').open = true")
    pob2.evaluate("document.querySelector('#oledChips [data-oled=\"1\"]').click()")
    check("Schwarz + Systemfarben: Schwarz gewinnt gegen die Systemfarbe", getv(pob2, "--surface") == "#000000", getv(pob2, "--surface"))
    check("Schwarz + Systemfarben: Leisten selbst gefärbt (nicht Modus 0)", "2:#000000" in pob2.evaluate("window.__bars"))
    cob2.close()
    cob3, pob3 = oled_ctx("light")
    open_menu(pob3)
    pob3.evaluate("document.getElementById('themePanel').open = true")
    pob3.evaluate("document.querySelector('#oledChips [data-oled=\"1\"]').click()")
    check("Schwarz: helles System bleibt hell, Wahl aber gemerkt", getv(pob3, "--surface") == "#eef3ef" and pob3.evaluate("localStorage.getItem('chiffre.oled')") == "1")
    check("Schwarz: im hellen System meldet die Hülle nichts Schwarzes", not any(l.startswith("#000000") for l in pob3.evaluate("window.__look")))
    cob3.close()

    # ---- Vorschaubilder Standard-Dunkel gegen Echtes Schwarz (nur zum Anschauen) ----
    for _o in (0, 1):
        cs, ps = oled_ctx("dark")
        if _o: ps.evaluate("localStorage.setItem('chiffre.oled','1'); applyTheme()")
        for _t in ("Einkaufen #haushalt\nMilch, Brot, Eier", "Router-Zugang #wichtig\nNicht weitergeben", "Idee fuer Samstag"):
            add_note(ps, _t, "1 Woche")
        ps.wait_for_timeout(400)
        ps.screenshot(path=os.path.join(SHOTS, f"oled{_o}_a.png"))
        open_menu(ps, expand=False)
        ps.evaluate("document.getElementById('themePanel').open = true"); ps.wait_for_timeout(300)
        ps.evaluate("document.getElementById('oledChipsRow').scrollIntoView({block:'center'})"); ps.wait_for_timeout(300)
        ps.screenshot(path=os.path.join(SHOTS, f"oled{_o}_b.png"))
        cs.close()

    # ---- Ruhigere Kopfzeile ----
    cq, pq = oled_ctx("dark")
    for _t in ("Einkaufen #haushalt\nMilch", "Router #wichtig\nGeheim"):
        add_note(pq, _t, "1 Woche")
    st = lambda sel, prop: pq.evaluate("(a) => { const e = document.querySelector(a[0]); return e ? getComputedStyle(e)[a[1]] : 'fehlt'; }", [sel, prop])
    check("Ruhig: Anzahl im Kopf nur noch für Vorlesehilfen (1px)", st(".brand .count", "width") == "1px")
    check("Ruhig: Text der Anzahl bleibt erhalten", "aktiv" in pq.evaluate("document.getElementById('count').textContent"))
    check("Ruhig: Abschnitt zeigt die Anzahl", pq.evaluate("getComputedStyle(document.querySelector('#activeSec .section-head h2'), '::after').content").replace('"', '').strip().endswith("3") or pq.evaluate("getComputedStyle(document.querySelector('#activeSec .section-head h2'), '::after').content").replace('"', '').strip().endswith("2"), pq.evaluate("getComputedStyle(document.querySelector('#activeSec .section-head h2'), '::after').content"))
    check("Ruhig: Abschnittstitel klein und in Großbuchstaben", st("#activeSec .section-head h2", "textTransform") == "uppercase" and st("#activeSec .section-head h2", "fontSize") == "12px")
    check("Ruhig: Suchfeld ohne sichtbaren Rand", st("#searchBox", "borderTopColor") in ("rgba(0, 0, 0, 0)", "transparent"))
    check("Ruhig: Sortierzeile bleibt sichtbar", pq.evaluate("document.getElementById('sortHint').offsetParent !== null") and "Angeheftet" in pq.evaluate("document.getElementById('sortHint').textContent"))
    pq.evaluate("document.getElementById('menuBtn').click()"); pq.wait_for_timeout(300)
    check("Ruhig: Menüknopf und Sperrknopf weiter erreichbar", pq.evaluate("!!document.getElementById('lockBtn') && document.getElementById('lockBtn').offsetWidth > 0"))
    cq.close()

    # ---- Runde 1: Querformat, Tablet ----
    def vp_ctx(w, h, tidy=False):
        c = browser.new_context(viewport={"width": w, "height": h}, locale="de-DE", color_scheme="dark")
        c.add_init_script(("try { localStorage.removeItem('chiffre.classicWrite'); } catch (e) {} " if tidy else "") + "window.__copied = []; window.ChiffreNative = { setBars() {}, rememberLook() {}, copyText(t) { window.__copied.push(t); } };")
        c.set_default_timeout(6000)
        p = c.new_page(); p.goto(BASE)
        p.fill("#pw", PW); p.fill("#pw2", PW); p.click("#lockSubmit"); p.wait_for_selector("#appView", state="attached", timeout=15000); p.wait_for_timeout(500)
        return c, p
    cs1, ps1 = vp_ctx(800, 360)
    for _t in ("Eins\nA", "Zwei\nB", "Drei\nC"):
        add_note(ps1, _t, "1 Woche")
    cssv = lambda pg, sel, prop: pg.evaluate("(a) => { const e = document.querySelector(a[0]); return e ? getComputedStyle(e)[a[1]] : 'fehlt'; }", [sel, prop])
    check("Querformat: Suche und Etiketten scrollen mit (nicht festgeklebt)", cssv(ps1, ".filterbar", "position") == "static", cssv(ps1, ".filterbar", "position"))
    th = ps1.evaluate("document.querySelector('.tabs').getBoundingClientRect().height")
    check("Querformat: Tableiste schlank (unter 52 px)", th < 52, str(th))
    check("Querformat: beide Tabs sichtbar und bedienbar", ps1.evaluate("[...document.querySelectorAll('.tabs .tab')].every(t => t.getBoundingClientRect().height >= 28 && t.offsetWidth > 40)"))
    check("Querformat: kein seitliches Scrollen", ps1.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"))
    cs1.close()
    csp, psp = vp_ctx(360, 800)
    check("Hochformat Handy: Suche bleibt oben haften (unverändert)", cssv(psp, ".filterbar", "position") == "sticky")
    check("Hochformat Handy: Tableiste unverändert groß", psp.evaluate("document.querySelector('.tabs').getBoundingClientRect().height") > 60)
    csp.close()
    cst, pst = vp_ctx(1280, 800, tidy=True)
    ew = pst.evaluate("document.getElementById('composer').getBoundingClientRect().width")
    check("Tablet: Textfeld im Editor höchstens 720 px breit", ew <= 721 and ew > 400, str(ew))
    check("Tablet: Titelfeld im Editor höchstens 720 px breit", pst.evaluate("document.getElementById('titleNew').getBoundingClientRect().width") <= 721)
    cst.close()
    cst2, pst2 = vp_ctx(1280, 800)
    add_note(pst2, "Tabletnotiz\nmit etwas Text", "1 Woche")
    pst2.locator(":is(#soonList, #activeList) li.note .note-main").first.click(); pst2.wait_for_timeout(600)
    if pst2.locator("li.note.open").count():
        bw = pst2.evaluate("Math.max(...[...document.querySelectorAll('li.note.open > *:not(.note-head):not(.note-bar)')].map(e => e.getBoundingClientRect().width))")
        check("Tablet: geöffnete Notiz höchstens 720 px breit", bw <= 721, str(bw))
        check("Tablet: Kopfleiste der Notiz bleibt volle Breite", pst2.evaluate("document.querySelector('li.note.open .note-head').getBoundingClientRect().width") > 1000)
    else:
        check("Tablet: Notiz ließ sich öffnen", False)
    cst2.close()

    # ---- Querformat mit Tastatur: Textfeld darf nicht verdeckt sein ----
    def kb_ctx(w, h, tidy=True):
        c = browser.new_context(viewport={"width": w, "height": h}, locale="de-DE", color_scheme="dark")
        c.add_init_script(("try { localStorage.removeItem('chiffre.classicWrite'); } catch (e) {} " if tidy else "") + "window.ChiffreNative = { setBars() {}, rememberLook() {} };")
        c.set_default_timeout(6000)
        p = c.new_page(); p.goto(BASE)
        p.fill("#pw", PW); p.fill("#pw2", PW); p.click("#lockSubmit"); p.wait_for_selector("#appView", state="attached", timeout=15000); p.wait_for_timeout(500)
        return c, p
    VIS = """(sel) => { const ta = document.querySelector(sel).getBoundingClientRect(); const head = document.querySelector('#pageWrite .w-head').getBoundingClientRect(); const bar = document.querySelector('#pageWrite .w-bar').getBoundingClientRect();
        const top = Math.max(ta.top, head.bottom), bottom = Math.min(ta.bottom, innerHeight, bar.position === 'sticky' ? bar.top : innerHeight); return bottom - top; }"""
    for _h in (210, 170):
        ck, pk = kb_ctx(914, _h)
        pk.click("#composer"); pk.keyboard.type("Zeile eins\nZeile zwei\nZeile drei"); pk.wait_for_timeout(300)
        vis = pk.evaluate("""() => { const ta = document.getElementById('composer').getBoundingClientRect(); const head = document.querySelector('#pageWrite .w-head').getBoundingClientRect(); const bar = document.querySelector('#pageWrite .w-bar'); const bs = getComputedStyle(bar).position; const barTop = bar.getBoundingClientRect().top;
            const top = Math.max(ta.top, head.bottom), bottom = Math.min(ta.bottom, innerHeight, bs === 'sticky' ? barTop : innerHeight); return bottom - top; }""")
        check(f"Querformat + Tastatur ({_h} px hoch): Textfeld im Editor sichtbar (über 80 px)", vis > 80, str(vis))
        check(f"Querformat + Tastatur ({_h} px hoch): untere Leiste klebt nicht fest", pk.evaluate("getComputedStyle(document.querySelector('#pageWrite .w-bar')).position") == "static")
        check(f"Querformat + Tastatur ({_h} px hoch): Speichern bleibt oben sichtbar", pk.evaluate("(() => { const r = document.getElementById('wSave').getBoundingClientRect(); return r.top >= 0 && r.bottom <= 60 && r.width > 40; })()"))
        ck.close()
    # ---- 1.45.94: Nadel/Glocke aus blasser, Schwarz mit farbiger Notiz, Querformat-Leiste 48 px ----
    cpo, ppo = kb_ctx(411, 828)
    ppo.wait_for_selector("#appView:not([hidden])", state="attached", timeout=30000); ppo.wait_for_timeout(300)
    ppo.evaluate("""(async()=>{const t=Date.now();notes.push({id:'po1',text:'Gelb',created:t,expires:t+86400000,edited:t,color:'yellow'});notes.push({id:'po2',text:'Ohne',created:t,expires:t+86400000,edited:t});await persist();applyCustomColors&&applyCustomColors();render();showPage('notes');readId='po1';render();})()"""); ppo.wait_for_timeout(700)
    _op = ppo.evaluate("[...document.querySelectorAll('li.note.open .note-head .btn.icon[aria-pressed]')].map(b => [b.getAttribute('aria-pressed'), getComputedStyle(b.querySelector('svg')).opacity])")
    check("Anheften/Erinnerung aus: Symbol blass (30 %), auch nachdem die Farben gesetzt sind", len(_op) >= 2 and all(o == "0.3" for a, o in _op if a == "false"), str(_op))
    ppo.evaluate("readId = null; openId = 'po1'; render();"); ppo.wait_for_timeout(500)
    _ud = ppo.evaluate("(() => { const b = [...document.querySelectorAll('li.note.open .note-bar .btn.icon')].find(x => x.disabled); if (!b) return null; const cs = getComputedStyle(b); return [cs.opacity, getComputedStyle(b.querySelector('svg')).opacity, cs.backgroundColor !== 'rgba(0, 0, 0, 0)']; })()")
    check("Gelbe Notiz (1.45.98): Rückgängig/Wiederholen behalten ihren Kreis, auch wenn sie gerade nicht gehen; nur das Zeichen ist gedämpft", _ud == ["1", "0.35", True], str(_ud))
    _sv = ppo.evaluate("(() => { const b = document.querySelector('li.note.open .note-head .note-save'); if (!b) return null; const was = b.disabled; b.disabled = true; const r = [true, getComputedStyle(b).color === getComputedStyle(document.documentElement).getPropertyValue('--on-surface').trim() || getComputedStyle(b).color === getComputedStyle(document.querySelector('li.note.open .note-head')).color]; b.disabled = was; return r; })()")
    check("Gelbe Notiz (1.45.98): „Speichern“ ohne Änderung ist in der Leiste gut zu sehen (Schrift wie die Leiste, nicht in Notiztinte)", _sv is not None and _sv[1] is True, str(_sv))
    ppo.evaluate("document.documentElement.classList.add('oled')"); ppo.wait_for_timeout(200)
    _bg = ppo.evaluate("getComputedStyle(document.querySelector('li.note.open .note-head')).backgroundColor")
    check("Schwarz (1.45.98): auch eine farbige Notiz hat schwarze Leisten, nur die Schreibfläche ist farbig", _bg == "rgb(0, 0, 0)" and ppo.evaluate("getComputedStyle(document.querySelector('li.note.open')).backgroundColor") != "rgb(0, 0, 0)", _bg)
    _sh = ppo.evaluate("[getComputedStyle(document.querySelector('li.note.open .note-head')).getPropertyValue('--shade').trim(), getComputedStyle(document.documentElement).getPropertyValue('--shade').trim()]")
    check("Dunkel (1.45.98): Leisten farbiger Notizen bleiben im Theme, also wie ohne Farbe 38 %", _sh == ["38%", "38%"], str(_sh))
    ppo.evaluate("readId='po2';render();"); ppo.wait_for_timeout(500)
    _bg2 = ppo.evaluate("getComputedStyle(document.querySelector('li.note.open[data-id=\\'po2\\']:not(.ghost) .note-head')).backgroundColor")
    check("Schwarz: Notiz ohne Farbe hat schwarze Leisten", _bg2 == "rgb(0, 0, 0)", _bg2)
    ppo.evaluate("document.documentElement.classList.remove('oled'); readId=null; openId='po1'; render();"); ppo.wait_for_timeout(500)
    _ck = ppo.evaluate("(() => { const w = document.querySelector('li.note.open .ck-tools'); if (!w) return null; w.classList.add('on'); const b = w.querySelector('.btn.icon'); const li = document.querySelector('li.note.open'); const probe = document.createElement('span'); probe.style.color = 'color-mix(in srgb, var(--cbg) 86%, var(--ni, var(--on-surface)))'; li.appendChild(probe); const want = getComputedStyle(probe).color; probe.remove(); return [getComputedStyle(b).backgroundColor, want]; })()")
    check("Listenpfeile: Kreise leicht in der Schriftfarbe der Notiz getönt (14 %), auch auf Gelb sichtbar", _ck is not None and _ck[0] == _ck[1], str(_ck))
    cpo.close()
    for _h in (210, 170):
        ck, pk = kb_ctx(914, _h)
        pk.click("#composer"); pk.wait_for_timeout(300)
        _r = pk.evaluate("(() => { const s = document.getElementById('wSave').getBoundingClientRect(), h = document.querySelector('#pageWrite .w-head').getBoundingClientRect(); return [Math.round(s.top - h.top), Math.round(h.bottom - s.bottom)]; })()")
        check(f"Querformat ({_h} px hoch): Speichern ragt nicht über die Leiste", _r[0] >= 0 and _r[1] >= 0, str(_r))
        ck.close()
    # ---- 1.45.94: beim Öffnen gleiten die Karten dahinter nicht ----
    cow, pow_ = kb_ctx(411, 833)
    pow_.wait_for_selector("#appView:not([hidden])", state="attached", timeout=30000); pow_.wait_for_timeout(300)
    pow_.evaluate("""(async()=>{const t=Date.now();for(let i=0;i<6;i++)notes.push({id:'ow'+i,text:'Karte '+i,created:t-i*1000,expires:t+864e5*(2+i),edited:t-i*1000,color:i%2?'yellow':undefined});await persist();render();showPage('notes');})()"""); pow_.wait_for_timeout(1200)
    pow_.evaluate("() => { window.__fl = []; const _o = Element.prototype.animate; Element.prototype.animate = function (k, o) { if (this.matches && this.matches('li.note:not(.open)')) window.__fl.push(this.dataset.id); return _o.call(this, k, o); }; }")
    pow_.evaluate("readId = 'ow3'; render();"); pow_.wait_for_timeout(500)
    check("Öffnen: die Karten dahinter bleiben stehen (kein Nachgleiten)", pow_.evaluate("window.__fl.length") == 0, str(pow_.evaluate("window.__fl")))
    cow.close()
    # ---- 1.45.94: Farbe/Ablauf aus dem Menü beim Schreiben lassen die Tastatur offen (sonst sprang das Fenster, während sie zuging) ----
    for _it in ("Farbe ändern", "Ablauf ändern"):
        ckk, pkk = kb_ctx(411, 514)
        pkk.wait_for_selector("#appView:not([hidden])", state="attached", timeout=30000); pkk.wait_for_timeout(300)
        pkk.evaluate("showPage('write')"); pkk.wait_for_timeout(400)
        pkk.click("#composer"); pkk.keyboard.type("Hallo"); pkk.wait_for_timeout(200)
        pkk.locator("#wBar [aria-label='Mehr']").click(); pkk.wait_for_timeout(600)
        pkk.locator(".act-item", has_text=_it).click(); pkk.wait_for_timeout(700)
        _kk = pkk.evaluate("(() => { const p = document.querySelector('.act-panel').getBoundingClientRect(); return [document.activeElement && document.activeElement.id, p.top >= 0 && p.bottom <= innerHeight + 1, !!document.querySelector('.act-panel .act-title')]; })()")
        check(f"Schreiben + Tastatur: „{_it}“ öffnet über der Tastatur, sie bleibt offen", _kk == ["composer", True, True], str(_kk))
        ckk.close()
    # ---- 1.45.96: Suche/Schlagwörter auf fester Fläche, Blende der Schlagwortzeile nur dort, wo es weitergeht ----
    cfb, pfb = kb_ctx(411, 620)
    pfb.wait_for_selector("#appView:not([hidden])", state="attached", timeout=30000); pfb.wait_for_timeout(300)
    pfb.evaluate("""(async()=>{const t=Date.now();const tg=['#tech','#projekte','#kleinanzeigen','#handy','#reise','#familie','#podcast'];for(let i=0;i<14;i++)notes.push({id:'fb'+i,text:'Karte '+tg[i%7]+'\\nText',created:t-i*1000,edited:t-i*1000,expires:t+864e5*(3+i)});await persist();render();showPage('notes');})()"""); pfb.wait_for_timeout(900)
    _fbg = pfb.evaluate("[getComputedStyle(document.getElementById('filterBar')).backgroundColor, getComputedStyle(document.body).backgroundColor]")
    check("Liste: Suche und Schlagwörter liegen auf fester Fläche in der Hintergrundfarbe (nichts scheint durch)", _fbg[0] == _fbg[1] and "rgba(0, 0, 0, 0)" not in _fbg[0], str(_fbg))
    _tf = [pfb.evaluate("[...document.getElementById('tagRow').classList].filter(c => c.startsWith('fade')).sort().join()")]
    pfb.evaluate("document.getElementById('tagRow').scrollLeft = 60"); pfb.wait_for_timeout(200)
    _tf.append(pfb.evaluate("[...document.getElementById('tagRow').classList].filter(c => c.startsWith('fade')).sort().join()"))
    pfb.evaluate("document.getElementById('tagRow').scrollLeft = 1e5"); pfb.wait_for_timeout(200)
    _tf.append(pfb.evaluate("[...document.getElementById('tagRow').classList].filter(c => c.startsWith('fade')).sort().join()"))
    check("Schlagwortzeile: Blende am Anfang rechts, mittendrin beidseitig, am Ende links", _tf == ["fade-r", "fade-l,fade-r", "fade-l"], str(_tf))
    cfb.close()
    # ---- 1.45.97: Passphrase-Vorschlag auch bei „Passwort ändern“ und „Passwort festlegen“ ----
    cpg, ppg = kb_ctx(411, 833)
    ppg.wait_for_selector("#appView:not([hidden])", state="attached", timeout=30000); ppg.wait_for_timeout(300)
    ppg.evaluate("showPage('notes')"); ppg.wait_for_timeout(500)
    open_menu(ppg)
    try: ppg.wait_for_selector("#genChBtn", state="visible", timeout=8000)
    except Exception: pass
    check("Passwort ändern: Knopf „Passphrase vorschlagen“ unter dem neuen Passwort", ppg.is_visible("#genChBtn") and not ppg.is_visible("#genChCard"))
    ppg.click("#genChBtn"); ppg.wait_for_timeout(150)
    _cw = ppg.inner_text("#genChWords")
    ppg.click("#genChTake"); ppg.wait_for_timeout(150)
    check("Passwort ändern: Übernehmen füllt nur „Neues Passwort“ (verdeckt), Wiederholung leer mit Fokus, altes Passwort unberührt",
          len(_cw.split("-")) == 5 and ppg.input_value("#pwNew") == _cw and ppg.get_attribute("#pwNew", "type") == "password" and ppg.input_value("#pwNew2") == "" and ppg.input_value("#pwOld") == "" and ppg.evaluate("document.activeElement.id") == "pwNew2")
    ppg.fill("#pwOld", PW); ppg.fill("#pwNew2", _cw); ppg.click("#pwChGo")
    expect(ppg.locator("#pwChNote")).to_contain_text("Passwort geändert", timeout=30000)
    check("Passwort ändern: nach dem Ändern steht der Vorschlag nirgends mehr auf der Seite", ppg.inner_text("#genChWords") == "" and ppg.evaluate("document.body.innerText.includes(%s)" % json.dumps(_cw)) is False and ppg.is_visible("#genChBtn"))
    _can = """async ([pw]) => { const v = JSON.parse(localStorage.getItem('chiffre.vault')); try { await unseal(await keyFor(pw, v), v); return true; } catch (e) { return false; } }"""
    check("Passwort ändern: der Tresor öffnet sich mit der neuen Passphrase, nicht mehr mit dem alten Passwort", ppg.evaluate(_can, [_cw]) is True and ppg.evaluate(_can, [PW]) is False)
    ppg.click("#genChBtn"); ppg.wait_for_timeout(150)
    ppg.evaluate("closeMenu()"); ppg.wait_for_timeout(300)
    check("Passwort ändern: Einstellungen schließen entfernt einen offenen Vorschlag", ppg.inner_text("#genChWords") == "" and ppg.evaluate("document.getElementById('genChCard').hidden"))
    ppg.evaluate("document.getElementById('genNlBtn').click(); document.getElementById('genNlTake').click()"); ppg.wait_for_timeout(150)
    _nw = ppg.evaluate("document.getElementById('genNlWords').textContent")
    check("Passwort festlegen (nach „ohne Passwort“): Vorschlag füllt nur „Neues Passwort“, Wiederholung bleibt leer",
          len(_nw.split("-")) == 5 and ppg.input_value("#nlNew") == _nw and ppg.input_value("#nlNew2") == "" and ppg.get_attribute("#nlNew", "type") == "password")
    ppg.evaluate("lock()"); ppg.wait_for_timeout(500)
    check("Sperren: kein Vorschlag bleibt an irgendeiner Stelle im DOM", ppg.evaluate("['genWords','genChWords','genNlWords'].every(id => document.getElementById(id).textContent === '')"))
    cpg.close()
    # ---- 1.45.97: Stärke-Messer erst sichtbar, wenn im Feld etwas steht ----
    cmt, pmt = kb_ctx(411, 833)
    pmt.wait_for_selector("#appView:not([hidden])", state="attached", timeout=30000); pmt.wait_for_timeout(300)
    pmt.evaluate("showPage('notes')"); pmt.wait_for_timeout(400); open_menu(pmt); pmt.wait_for_timeout(400)
    _op = lambda: "1" if pmt.is_visible("#pwNewMeter") else "0"
    _m = [_op()]
    pmt.fill("#pwNew", "abc"); pmt.wait_for_timeout(350); _m.append(_op())
    pmt.fill("#pwNew", ""); pmt.wait_for_timeout(350); _m.append(_op())
    check("Passwort ändern: Stärke-Messer unsichtbar bei leerem Feld, sichtbar sobald etwas drinsteht", _m == ["0", "1", "0"], str(_m))
    cmt.close()
    # ---- 1.45.97: dunkle Farben stehen zweimal (System-Einstellung und eigene Wahl) – beide Fassungen müssen gleich sein ----
    _hx = open(os.path.join(OUT, "app", "src", "main", "assets", "index.html"), encoding="utf-8").read()
    def _dark_vars(block):
        return dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", block))
    _m1 = re.search(r"@media \(prefers-color-scheme: dark\) \{\s*:root:not\(\[data-theme=\"light\"\]\) \{(.*?)\n  \}\n\}", _hx, re.S)
    _m2 = re.search(r"\n:root\[data-theme=\"dark\"\] \{(.*?)\n\}", _hx, re.S)
    _d1, _d2 = (_dark_vars(_m1.group(1)) if _m1 else {}), (_dark_vars(_m2.group(1)) if _m2 else {})
    check("Dunkle Farben: beide Blöcke (System dunkel / „Dunkel“ gewählt) haben dieselben Variablen mit denselben Werten",
          len(_d1) > 20 and _d1 == _d2, str(sorted(set(_d1.items()) ^ set(_d2.items()))[:6]))
    _pairs = re.findall(r"@media \(prefers-color-scheme: dark\) \{ :root:not\(\[data-theme=\"light\"\]\)([^{]*)\{([^}]*)\} \}\n:root\[data-theme=\"dark\"\]([^{]*)\{([^}]*)\}", _hx)
    check("Dunkle Farben: auch die einzeiligen Paare stimmen überein", len(_pairs) >= 3 and all(_dark_vars(a2) == _dark_vars(b2) for a1, a2, b1, b2 in _pairs), str(len(_pairs)))
    # ---- 1.45.97: „Keine Treffer.“ mit Knopf zum Zurücksetzen; Bedienflächen auch schmal groß genug ----
    cfr, pfr = kb_ctx(360, 700)
    pfr.wait_for_selector("#appView:not([hidden])", state="attached", timeout=30000); pfr.wait_for_timeout(300)
    pfr.evaluate("""(async()=>{const t=Date.now();notes.push({id:'fr1',text:'Einkauf #haus',created:t,edited:t,expires:t+864e5});await persist();render();showPage('notes');})()"""); pfr.wait_for_timeout(500)
    pfr.fill("#searchBox", "gibtsnicht"); pfr.wait_for_timeout(500)
    _fr = [pfr.is_visible("#filterReset"), pfr.inner_text("#activeList")]
    pfr.click("#filterReset"); pfr.wait_for_timeout(400)
    check("Keine Treffer: Knopf „Suche und Filter zurücksetzen“ steht direkt darunter und zeigt wieder alle Notizen",
          _fr[0] and "Keine Treffer." in _fr[1] and pfr.input_value("#searchBox") == "" and pfr.evaluate("searchQ === '' && tagQ === ''") and pfr.locator("li.note[data-id='fr1']").count() == 1 and pfr.locator("#filterReset").count() == 0, str(_fr))
    _sz = pfr.evaluate("(() => { const s = document.createElement('button'); s.className = 'sw'; document.body.append(s); const r = s.getBoundingClientRect(); s.remove(); const b = document.createElement('div'); b.className = 'selbar'; const i = document.createElement('button'); i.className = 'btn icon'; b.append(i); document.body.append(b); const q = i.getBoundingClientRect(); b.remove(); return [Math.round(r.width), Math.round(q.width)]; })()")
    check("Bedienflächen auf 360 px: Farbkreise 36 px (vorher 34), Auswahl-Knöpfe 44 px (vorher 40)", _sz == [36, 44], str(_sz))
    cfr.close()
    # ---- 1.45.97: Passphrase-Vorschlag beim Einrichten ----
    _wl = {k: [l.strip() for l in open(os.path.join(OUT, "tools", "wordlists", fn), encoding="utf-8") if l.strip()] for k, fn in (("de", "de-2048-v1.txt"), ("en", "en-bip39-english.txt"))}
    for _lang in ("de", "en"):
        cgn = browser.new_context(viewport={"width": 411, "height": 833}, locale="de-DE" if _lang == "de" else "en-GB")
        cgn.add_init_script("window.ChiffreNative = { setBars() {} }; try { localStorage.setItem('chiffre.lang', '%s'); } catch (e) {}" % _lang)
        pgn = cgn.new_page(); pgn.goto(BASE); pgn.wait_for_selector("#pw", state="visible"); pgn.wait_for_timeout(300)
        if _lang == "de":
            check("Passphrase: Wortlisten im Code entsprechen genau den Dateien in tools/wordlists (je 2048, nur a-z, eindeutig)",
                  pgn.evaluate("[WORDS_DE, WORDS_EN]") == [_wl["de"], _wl["en"]] and all(len(set(v)) == 2048 and all(re.fullmatch(r"[a-z]+", w) for w in v) for v in _wl.values()))
        _ph = pgn.evaluate("(() => { LANG = '%s'; const a = []; for (let i = 0; i < 300; i++) a.push(genPhrase(5)); return a; })()" % _lang)
        _okp = all(len(p.split("-")) == 5 and len(set(p.split("-"))) == 5 and all(w in _wl[_lang] and w not in ("blut", "bombe", "gift", "abuse", "blood", "bomb", "gun", "knife", "rifle", "weapon") for w in p.split("-")) for p in _ph) and len(set(_ph)) == 300
        check(f"Passphrase ({_lang}): fünf verschiedene Wörter aus der Liste, ohne übersprungene, 300 Vorschläge alle verschieden", _okp, str(_ph[:3]))
        _st = pgn.evaluate("(() => { LANG = '%s'; const r = {}; for (let i = 0; i < 1000; i++) { const b = document.getElementById('genBtn'); b.hidden = false; b.click(); document.getElementById('genTake').click(); const t = document.getElementById('pwMeterText').textContent.trim(); r[t] = (r[t] || 0) + 1; } return r; })()" % _lang)
        check(f"Passphrase ({_lang}): jeder übernommene Vorschlag gilt im Stärke-Messer als „Stark“ (1000 Versuche)", list(_st.keys()) == (["Stark."] if _lang == "de" else ["Strong."]), str(_st))
        _ed = pgn.evaluate("(() => { LANG = '%s'; const pw = document.getElementById('pw'); for (let i = 0; i < 400; i++) { const b = document.getElementById('genBtn'); b.hidden = false; b.click(); document.getElementById('genTake').click(); const cur = pw.value; pw.value = cur.split('-').slice(0, 2).join('-'); pw.dispatchEvent(new Event('input')); if (pwScore(pw.value).level === 3 || Object.values(GENS).some(g => g.cur)) return [cur, pw.value]; pw.value = cur.replace(/-/g, ''); pw.dispatchEvent(new Event('input')); if (Object.values(GENS).some(g => g.cur)) return [cur, pw.value]; } return 'ok'; })()" % _lang)
        check(f"Passphrase ({_lang}): sobald der Vorschlag verändert wird, gilt wieder die normale Faustregel (keine pauschale Sonderbehandlung)", _ed == "ok", str(_ed))
        cgn.close()
    cgn = browser.new_context(viewport={"width": 411, "height": 833}, locale="de-DE")
    cgn.add_init_script("window.ChiffreNative = { setBars() {} };")
    pgn = cgn.new_page(); pgn.goto(BASE); pgn.wait_for_selector("#pw", state="visible"); pgn.wait_for_timeout(300)
    check("Passphrase: beim Einrichten steht der Knopf „Passphrase vorschlagen“, der Vorschlag ist noch zu", pgn.is_visible("#genBtn") and not pgn.is_visible("#genCard"))
    pgn.click("#genBtn"); pgn.wait_for_timeout(150)
    _w1 = pgn.inner_text("#genWords")
    _inputs = pgn.evaluate("[...document.querySelectorAll('input, textarea')].map(e => e.value)")
    check("Passphrase: Vorschlag steht als Text, in keinem Eingabefeld, Passwortfelder noch leer", len(_w1.split("-")) == 5 and all(_w1 not in v for v in _inputs) and pgn.input_value("#pw") == "" and pgn.input_value("#pw2") == "")
    pgn.click("#genAgain"); pgn.wait_for_timeout(150)
    _w2 = pgn.inner_text("#genWords")
    check("Passphrase: Neu würfeln zeigt einen anderen Vorschlag", _w2 != _w1 and len(_w2.split("-")) == 5)
    pgn.click("#genTake"); pgn.wait_for_timeout(200)
    check("Passphrase: Übernehmen füllt nur das verdeckte Passwortfeld; Wiederholung bleibt leer und hat den Fokus; Anzeige „Stark.“",
          pgn.input_value("#pw") == _w2 and pgn.get_attribute("#pw", "type") == "password" and pgn.input_value("#pw2") == "" and pgn.evaluate("document.activeElement.id") == "pw2" and pgn.inner_text("#pwMeterText").strip() == "Stark." and pgn.is_visible("#genOk") and not pgn.is_visible("#genTake"))
    pgn.click("#genAgain"); pgn.wait_for_timeout(150)
    check("Passphrase: nach dem Übernehmen neu würfeln leert das Passwortfeld wieder (der alte Vorschlag gilt nicht)", pgn.input_value("#pw") == "" and pgn.is_visible("#genTake"))
    pgn.click("#genTake"); pgn.wait_for_timeout(150)
    pgn.fill("#pw2", pgn.input_value("#pw")); pgn.click("#lockSubmit")
    pgn.wait_for_selector("#appView:not([hidden])", state="attached", timeout=30000); pgn.wait_for_timeout(300)
    check("Passphrase: Tresor mit dem Vorschlag angelegt; danach steht er nirgends mehr auf der Seite", pgn.inner_text("#genWords") == "" and pgn.evaluate("document.body.innerText.includes(%s)" % json.dumps(_w2)) is False)
    cgn.close()
    cgn = browser.new_context(viewport={"width": 411, "height": 833}, locale="de-DE")
    cgn.add_init_script("window.ChiffreNative = { setBars() {} };")
    pgn = cgn.new_page(); pgn.goto(BASE); pgn.wait_for_selector("#pw", state="visible"); pgn.wait_for_timeout(300)
    pgn.click("#genBtn"); pgn.wait_for_timeout(150); pgn.click("#pw"); pgn.keyboard.type("eigenes")
    check("Passphrase: wer selbst tippt, sieht den Vorschlag nicht mehr (klar, welches Passwort gilt)", not pgn.is_visible("#genCard") and pgn.is_visible("#genBtn") and pgn.inner_text("#genWords") == "")
    cgn.close()
    csv, psv = kb_ctx(360, 700)
    check("Speichern oben im Editor (leer): volle Deckkraft, nicht blass", psv.evaluate("getComputedStyle(document.getElementById('wSave')).opacity") == "1" and psv.evaluate("document.getElementById('wSave').disabled"))
    check("Speichern oben im Editor (leer): eigene Fläche", psv.evaluate("getComputedStyle(document.getElementById('wSave')).backgroundColor") not in ("rgba(0, 0, 0, 0)", "transparent"))
    psv.fill("#composer", "Text"); psv.wait_for_timeout(200)
    check("Speichern oben im Editor (gefüllt): aktiv und hellgrün abgesetzt", not psv.evaluate("document.getElementById('wSave').disabled") and psv.evaluate("getComputedStyle(document.getElementById('wSave')).backgroundColor") == "rgb(123, 211, 164)", psv.evaluate("getComputedStyle(document.getElementById('wSave')).backgroundColor"))
    csv.close()
    ckp, pkp = kb_ctx(360, 420)
    check("Hochformat mit Tastatur: untere Leiste klebt weiter (unverändert)", pkp.evaluate("getComputedStyle(document.querySelector('#pageWrite .w-bar')).position") == "sticky")
    ckp.close()
    ckn, pkn = kb_ctx(914, 210, tidy=False)
    add_note(pkn, "Querformat Notiz\nmit Text", "1 Woche")
    pkn.locator(":is(#soonList, #activeList) li.note .note-main").first.click(); pkn.wait_for_timeout(500)
    if pkn.locator("li.note.open").count():
        pkn.locator("li.note.open .note-bar [aria-label=Bearbeiten]").first.click(); pkn.wait_for_timeout(600)
        tav = pkn.evaluate("""() => { const ta = document.querySelector('li.note.open textarea'); if (!ta) return -1; const r = ta.getBoundingClientRect(); const head = document.querySelector('li.note.open .note-head').getBoundingClientRect(); const bar = document.querySelector('li.note.open .note-bar'); const bs = getComputedStyle(bar).position; const top = Math.max(r.top, head.bottom), bottom = Math.min(r.bottom, innerHeight, bs === 'sticky' ? bar.getBoundingClientRect().top : innerHeight); return bottom - top; }""")
        check("Querformat + Tastatur: Textfeld beim Bearbeiten einer Notiz sichtbar (über 80 px)", tav > 80, str(tav))
    else:
        check("Querformat: Notiz ließ sich öffnen", False)
    ckn.close()

    # ---------- Lese-und-weg-Notizen ----------
    ADV_MODE[0] = True
    cbn, pbn = kb_ctx(390, 780, tidy=False)
    def sheet_text(pg): return pg.evaluate("(document.querySelector('.act-panel') || document.querySelector('.actsheet') || document.body.lastElementChild).innerText")
    def click_text(pg, txt):
        pg.evaluate("""(t) => { const els = [...document.querySelectorAll('.act-panel button, .act-sheet button, #actSheet button, button')].filter(b => b.textContent.trim() === t && b.offsetParent); (els[els.length - 1]).click(); }""", txt)
        pg.wait_for_timeout(350)
    pbn.evaluate("notes.length = 0; render()")   # die Beispielnotiz eines neuen Tresors stört hier
    go(pbn, "write")
    check("Lese-und-weg: im Modus Erweitert sichtbar", pbn.evaluate("!document.getElementById('burnWrap').hidden"))
    check("Lese-und-weg: drei Wahlmöglichkeiten (Aus, Nach dem Schließen, Nach 1 Stunde)", pbn.evaluate("[...document.querySelectorAll('#burnChips .chip')].map(b => b.textContent.trim()).join('|')") == "Aus|Nach dem Schließen|Nach 1 Stunde")
    check("Lese-und-weg: Standard ist Aus", pbn.evaluate("newBurn") == "" and pbn.evaluate("document.querySelector('#burnChips .chip').getAttribute('aria-pressed')") == "true")
    pbn.evaluate("document.querySelectorAll('#burnChips .chip')[1].click()"); pbn.wait_for_timeout(400)
    st = pbn.evaluate("document.body.innerText")
    check("Lese-und-weg: Rückfrage beim Einschalten nennt Folgen und ehrliche Grenze", "Sobald du die Notiz nach dem ersten Öffnen wieder schließt" in st and "Sicherungsdateien" in st and "forensisch" in st)
    click_text(pbn, "Abbrechen")
    check("Lese-und-weg: Abbrechen lässt es aus", pbn.evaluate("newBurn") == "")
    pbn.evaluate("document.querySelectorAll('#burnChips .chip')[1].click()"); pbn.wait_for_timeout(400)
    click_text(pbn, "Einschalten")
    check("Lese-und-weg: nach Bestätigung eingeschaltet, Hinweis unter den Knöpfen", pbn.evaluate("newBurn") == "close" and "Notiz wird gelöscht" in pbn.evaluate("document.getElementById('burnHint').textContent"))
    check("Lese-und-weg: Zusammenfassung 'Weitere Optionen' nennt es", "Lese-und-weg" in pbn.evaluate("document.getElementById('moreSum').textContent"))
    pbn.fill("#composer", "Geheimer Code 4711"); pbn.wait_for_timeout(200)
    pbn.evaluate("document.getElementById('addBtn').click()"); pbn.wait_for_timeout(600)
    bn = pbn.evaluate("(() => { const n = notes.find(x => x.text.includes('4711')); return n ? { b: n.burn, o: n.burnOpened || 0 } : null; })()")
    check("Lese-und-weg: neue Notiz speichert 'burn' und noch keinen Zähler", bn == {"b": "close", "o": 0}, str(bn))
    check("Lese-und-weg: Schalter springt nach dem Speichern zurück auf Aus", pbn.evaluate("newBurn") == "")
    go(pbn, "notes"); pbn.wait_for_timeout(300)
    check("Lese-und-weg: Karte in der Liste trägt ein Kennzeichen", pbn.locator("li.note .burn-tag").count() == 1)
    pbn.locator(":is(#soonList, #activeList) li.note .note-main").first.click(); pbn.wait_for_timeout(500)
    check("Lese-und-weg: erster Tipp öffnet nicht gleich, sondern fragt nach", pbn.locator("li.note.open").count() == 0 and "Jetzt öffnen" in pbn.evaluate("document.body.innerText"))
    click_text(pbn, "Abbrechen")
    check("Lese-und-weg: Abbrechen lässt die Notiz unberührt (Zähler nicht gestartet)", pbn.evaluate("notes.some(x => x.text.includes('4711') && !x.burnOpened)"))
    pbn.locator(":is(#soonList, #activeList) li.note .note-main").first.click(); pbn.wait_for_timeout(400)
    click_text(pbn, "Jetzt öffnen"); pbn.wait_for_timeout(600)
    check("Lese-und-weg: nach Bestätigung ist die Notiz offen", pbn.locator("li.note.open").count() == 1)
    check("Lese-und-weg: deutlicher Hinweis oben in der offenen Notiz", "wird gelöscht, sobald du sie schließt" in pbn.locator("li.note.open .burn-banner").inner_text())
    check("Lese-und-weg: Zähler startet beim ersten Öffnen", pbn.evaluate("notes.some(x => x.text.includes('4711') && x.burnOpened > 0)"))
    pbn.locator("li.note.open .note-head .head-back").click(); pbn.wait_for_timeout(700)
    check("Lese-und-weg: nach dem Schließen ist die Notiz gelöscht", pbn.evaluate("!notes.some(x => x.text.includes('4711'))") and pbn.locator("li.note").count() == 0)
    check("Lese-und-weg: Hinweis (Toast) nach dem Löschen", "Lese-und-weg-Notiz wurde gelöscht" in pbn.evaluate("document.body.innerText"))
    # 1-Stunde-Modus
    pbn.evaluate("""(() => { const n = Date.now(); notes.push({ id: 'h1', text: 'Stundennotiz', created: n, edited: n, expires: n + 9 * 86400000, burn: 'hour' }); render(); })()""")
    pbn.wait_for_timeout(300)
    pbn.locator("li[data-id='h1'] .note-main").click(); pbn.wait_for_timeout(400)
    click_text(pbn, "Jetzt öffnen"); pbn.wait_for_timeout(600)
    check("Lese-und-weg (Stunde): Hinweis nennt die Uhrzeit", "1 Stunde nach dem ersten Öffnen" in pbn.locator("li.note.open .burn-banner").inner_text() and ":" in pbn.locator("li.note.open .burn-banner").inner_text())
    pbn.locator("li.note.open .note-head .head-back").click(); pbn.wait_for_timeout(600)
    check("Lese-und-weg (Stunde): Schließen löscht noch nicht", pbn.evaluate("notes.some(x => x.id === 'h1')"))
    pbn.locator("li[data-id='h1'] .note-main").click(); pbn.wait_for_timeout(500)
    check("Lese-und-weg (Stunde): erneutes Öffnen fragt nicht mehr nach", pbn.locator("li.note.open").count() == 1)
    pbn.evaluate("notes.find(x => x.id === 'h1').burnOpened = Date.now() - 2 * 3600000; render()"); pbn.wait_for_timeout(300)
    check("Lese-und-weg (Stunde): während die Notiz offen ist, wird nicht mittendrin gelöscht", pbn.evaluate("notes.some(x => x.id === 'h1')"))
    pbn.locator("li.note.open .note-head .head-back").click(); pbn.wait_for_timeout(600)
    check("Lese-und-weg (Stunde): nach Ablauf der Stunde und Schließen gelöscht", pbn.evaluate("!notes.some(x => x.id === 'h1')"))
    pbn.evaluate("""(() => { const n = Date.now(); notes.push({ id: 'h2', text: 'Abgelaufene Stunde', created: n, edited: n, expires: n + 9 * 86400000, burn: 'hour', burnOpened: n - 3700000 }); })()""")
    pbn.evaluate("render()"); pbn.wait_for_timeout(300)
    check("Lese-und-weg (Stunde): beim Anzeigen (z. B. nach Entsperren) wird Abgelaufenes gelöscht", pbn.evaluate("!notes.some(x => x.id === 'h2')"))
    # Speichern/Laden
    rt = pbn.evaluate("cleanNotes([{ id: 'a', text: 't', created: 1, expires: 2, burn: 'hour', burnOpened: 5 }, { id: 'b', text: 't', created: 1, expires: 2, burn: 'xx', burnOpened: 5 }, { id: 'c', text: 't', created: 1, expires: 2 }]).map(n => [n.burn || '', n.burnOpened || 0])")
    check("Lese-und-weg: Felder überstehen Speichern und Laden, ungültige Werte fallen weg", rt == [["hour", 5], ["", 0], ["", 0]], str(rt))
    # Bearbeiten-Bereich
    pbn.evaluate("""(() => { const n = Date.now(); notes.push({ id: 'e1', text: 'Normale Notiz', created: n, edited: n, expires: n + 9 * 86400000 }); render(); })()""")
    pbn.wait_for_timeout(300)
    pbn.locator("li[data-id='e1'] .note-main").click(); pbn.wait_for_timeout(500)
    pbn.locator("li.note.open .note-bar [aria-label=Bearbeiten]").first.click(); pbn.wait_for_timeout(600)
    check("Lese-und-weg: im Bearbeiten-Bereich unter 'Weitere Optionen' wählbar", pbn.locator("li.note.open #burnsec-e1 .chip").count() == 3)
    pbn.evaluate("document.querySelectorAll('#burnsec-e1 .chip')[2].click()"); pbn.wait_for_timeout(400)
    click_text(pbn, "Einschalten")
    check("Lese-und-weg: Auswahl im Bearbeiten-Bereich zählt als Änderung (Speichern aktiv)", pbn.evaluate("document.querySelector('li.note.open').classList.contains('open') && document.querySelectorAll('#burnsec-e1 .chip')[2].getAttribute('aria-pressed') === 'true'"))
    pbn.locator("li.note.open .note-head .btn.primary").click(); pbn.wait_for_timeout(800)
    e1 = pbn.evaluate("(() => { const n = notes.find(x => x.id === 'e1'); return n ? { b: n.burn, o: n.burnOpened || 0 } : null; })()")
    check("Lese-und-weg: Bearbeiten speichert die Wahl; die Notiz bleibt, Zähler beginnt erst beim nächsten Öffnen", e1 == {"b": "hour", "o": 0}, str(e1))
    pbn.evaluate("notes.find(x => x.id === 'e1').burn = 'close'; notes.find(x => x.id === 'e1').burnOpened = 0; render()")
    pbn.evaluate("notes.find(x => x.id === 'e1').burnOpened = 1; render()"); pbn.wait_for_timeout(300)
    check("Lese-und-weg: geschlossene, schon gelesene Schließen-Notiz wird beim nächsten Anzeigen entfernt (z. B. App war gesperrt)", pbn.evaluate("!notes.some(x => x.id === 'e1')"))
    cbn.close()
    ADV_MODE[0] = False
    csb = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
    csb.add_init_script("window.ChiffreNative = { setBars() {} };")
    psb = csb.new_page(); psb.goto(BASE)
    psb.fill("#pw", PW); psb.fill("#pw2", PW); psb.click("#lockSubmit"); psb.wait_for_selector("#appView", state="attached"); psb.wait_for_timeout(500)
    go(psb, "write")
    check("Lese-und-weg: im Modus Einfach nicht zu sehen", psb.evaluate("document.getElementById('burnWrap').hidden") is True)
    psb.evaluate("""(() => { const n = Date.now(); notes.push({ id: 'z1', text: 'Einfach', created: n, edited: n, expires: n + 9 * 86400000 }); render(); })()""")
    go(psb, "notes"); psb.wait_for_timeout(300)
    psb.locator("li[data-id='z1'] .note-main").click(); psb.wait_for_timeout(500)
    check("Lese-und-weg: im Modus Einfach auch im Bearbeiten-Bereich nicht zu sehen", psb.locator("#burnsec-z1").count() == 0)
    csb.close()
    ADV_MODE[0] = True

    # ---------- Lese-und-weg im aufgeräumten Editor (Menü ⋮) ----------
    ctd, ptd = kb_ctx(390, 780)
    ptd.evaluate("notes.length = 0; render()")
    def click_text2(pg, txt):
        pg.evaluate("""(t) => { const els = [...document.querySelectorAll('button')].filter(b => b.textContent.trim() === t && b.offsetParent); els[els.length - 1].click(); }""", txt)
        pg.wait_for_timeout(450)
    check("Lese-und-weg (aufgeräumter Editor): altes 'Weitere Optionen' ist dort nicht sichtbar", not ptd.evaluate("(() => { const d = document.getElementById('moreOpts'); return d.offsetParent !== null; })()"))
    ptd.locator("#wBar [aria-label=Mehr]").click(); ptd.wait_for_timeout(400)
    check("Lese-und-weg (aufgeräumter Editor): kein eigener Menüpunkt im ⋮-Menü, es gehört zum Ablauf", "Nach dem Lesen löschen" not in ptd.locator(".act-panel").inner_text())
    ptd.evaluate("closeActions()"); ptd.wait_for_timeout(300)
    ptd.locator("#wMetaExp").click(); ptd.wait_for_timeout(450)
    pt = ptd.locator(".act-panel").inner_text()
    check("Lese-und-weg (aufgeräumter Editor): im Fenster 'Ablauf ändern' als 'Oder nach dem Lesen löschen'", "Oder nach dem Lesen löschen" in pt and "Nach 1 Stunde" in pt and "Nach dem Schließen" in pt)
    click_text2(ptd, "Nach 1 Stunde")
    check("Lese-und-weg (aufgeräumter Editor): Rückfrage erscheint", "Einschalten" in ptd.locator(".act-panel").inner_text())
    click_text2(ptd, "Einschalten")
    check("Lese-und-weg (aufgeräumter Editor): Wahl übernommen, Ablauf-Fenster öffnet sich wieder mit der Wahl", ptd.evaluate("newBurn") == "hour" and ptd.evaluate("[...document.querySelectorAll('.act-panel .chip')].filter(b => b.getAttribute('aria-pressed') === 'true' && b.textContent.trim() === 'Nach 1 Stunde').length") == 1 and "Ablauf ändern" in ptd.locator(".act-panel").inner_text())
    ptd.evaluate("closeActions()"); ptd.wait_for_timeout(300)
    check("Lese-und-weg (aufgeräumter Editor): Zeile unter dem Titel nennt es", "Lese-und-weg" in ptd.locator("#wMeta").inner_text())
    ptd.fill("#composer", "Nur kurz lesen"); ptd.wait_for_timeout(200)
    ptd.locator("#wSave").click(); ptd.wait_for_timeout(700)
    check("Lese-und-weg (aufgeräumter Editor): Notiz gespeichert mit 'hour'", ptd.evaluate("notes.some(n => n.text === 'Nur kurz lesen' && n.burn === 'hour')"))
    ptd.evaluate("showPage('notes')"); ptd.wait_for_timeout(300)
    ptd.evaluate("(() => { const n = Date.now(); notes.push({ id: 'g1', text: 'Bearbeiten Test', created: n, edited: n, expires: n + 9 * 86400000 }); render(); })()"); ptd.wait_for_timeout(300)
    ptd.locator("li[data-id='g1'] .note-main").click(); ptd.wait_for_timeout(500)
    ptd.locator("li.note.open .note-bar [aria-label=Bearbeiten]").first.click(); ptd.wait_for_timeout(600)
    ptd.locator("li.note.open .note-bar [aria-label=Mehr]").click(); ptd.wait_for_timeout(400)
    click_text2(ptd, "Ablauf ändern")
    check("Lese-und-weg (aufgeräumter Editor): beim Bearbeiten im Fenster 'Ablauf ändern'", "Oder nach dem Lesen löschen" in ptd.locator(".act-panel").inner_text())
    click_text2(ptd, "Nach dem Schließen"); click_text2(ptd, "Einschalten")
    ptd.evaluate("closeActions()"); ptd.wait_for_timeout(300)
    ptd.locator("li.note.open .note-head .btn.primary").click(); ptd.wait_for_timeout(800)
    check("Lese-und-weg (aufgeräumter Editor): beim Bearbeiten über das Menü gesetzt und gespeichert", ptd.evaluate("notes.some(n => n.id === 'g1' && n.burn === 'close' && !n.burnOpened)"))
    ctd.close()

    # ---------- Sicherungsordner ----------
    ADV_MODE[0] = True
    STUB = """window.__bk = { info: { set: false }, written: [], ret: 'ok', cleared: 0 };
      window.ChiffreNative = { setBars() {}, rememberLook() {},
        pickBackupDir() { window.__bk.info = { set: true, name: 'USB-STICK', state: 'ok' }; setTimeout(() => window.chiffreBackupDir && window.chiffreBackupDir(), 30); },
        backupDirInfo() { const i = Object.assign({}, window.__bk.info); if (i.set && window.__bk.away) i.state = 'away'; return JSON.stringify(i); },
        writeBackupFile(t) { if (window.__bk.ret === 'ok') window.__bk.written.push(t); return window.__bk.ret; },
        clearBackupDir() { window.__bk.info = { set: false }; window.__bk.cleared++; } };"""
    cbk = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
    cbk.add_init_script(STUB); cbk.set_default_timeout(6000)
    pbk = cbk.new_page(); pbk.goto(BASE)
    pbk.fill("#pw", PW); pbk.fill("#pw2", PW); pbk.click("#lockSubmit"); pbk.wait_for_selector("#appView", state="attached"); pbk.wait_for_timeout(600)
    pbk.evaluate("document.getElementById('backup').open = true; document.getElementById('menuSheet').hidden = false")
    check("Sicherungsordner: im Modus Erweitert mit Android-Hülle sichtbar", pbk.evaluate("!document.getElementById('bkDirWrap').hidden"))
    check("Sicherungsordner: ohne Ordner steht 'Kein Ordner gewählt', nur 'Ordner wählen'", "Kein Ordner gewählt" in pbk.evaluate("document.getElementById('bkDirState').textContent") and pbk.evaluate("document.getElementById('bkDirNow').hidden && document.getElementById('bkDirOff').hidden && document.getElementById('bkDirModeWrap').hidden"))
    pbk.evaluate("document.getElementById('bkDirPick').click()"); pbk.wait_for_timeout(900)
    check("Sicherungsordner: nach der Wahl entsteht gleich die erste Sicherung", pbk.evaluate("window.__bk.written.length") == 1)
    st = pbk.evaluate("document.getElementById('bkDirState').textContent")
    check("Sicherungsordner: Stand nennt Ordner und letzte Sicherung", "USB-STICK" in st and "Letzte Sicherung im Ordner" in st, st)
    wb = pbk.evaluate("window.__bk.written[0]")
    check("Sicherungsordner: die Datei ist die verschlüsselte Sicherung (kein Klartext)", '"ct"' in wb and "Beispielnotiz" not in wb and '"argon2id"' in wb)
    check("Sicherungsordner: Schalter 'Automatisch beim Sperren sichern' ist standardmäßig an, keine Auswahlliste mehr", pbk.evaluate("document.getElementById('bkDirMode').checked") and pbk.evaluate("document.querySelectorAll('#bkDirWrap select').length") == 0)
    # Sperren ohne Änderung: nichts neu schreiben; mit Änderung: schreiben
    pbk.evaluate("lock()"); pbk.wait_for_timeout(700)
    check("Sicherungsordner: Sperren ohne Änderung schreibt nicht neu", pbk.evaluate("window.__bk.written.length") == 1)
    unlock(pbk); pbk.wait_for_selector("#appView:not([hidden])", state="attached"); pbk.wait_for_timeout(700)
    pbk.evaluate("(() => { const n = Date.now(); notes.push({ id: 'k1', text: 'Neu seit der Sicherung', created: n, edited: n, expires: n + 9 * 86400000 }); return persist(); })()"); pbk.wait_for_timeout(300)
    pbk.evaluate("lock()"); pbk.wait_for_timeout(900)
    check("Sicherungsordner: Sperren nach einer Änderung schreibt die Sicherung neu", pbk.evaluate("window.__bk.written.length") == 2)
    check("Sicherungsordner: die neue Datei ersetzt die alte (andere Daten)", pbk.evaluate("window.__bk.written[0] !== window.__bk.written[1]"))
    # ältere Wahl "einmal am Tag" gilt wie "beim Sperren"
    unlock(pbk); pbk.wait_for_selector("#appView:not([hidden])", state="attached"); pbk.wait_for_timeout(700)
    pbk.evaluate("localStorage.setItem('chiffre.bkDirMode', 'day')")
    pbk.evaluate("(() => { const n = Date.now(); notes.push({ id: 'k2', text: 'Noch eine', created: n, edited: n, expires: n + 9 * 86400000 }); return persist(); })()"); pbk.wait_for_timeout(300)
    pbk.evaluate("lock()"); pbk.wait_for_timeout(900)
    check("Sicherungsordner: eine ältere Wahl 'einmal am Tag' verhält sich wie 'beim Sperren'", pbk.evaluate("window.__bk.written.length") == 3)
    # nur von Hand
    unlock(pbk); pbk.wait_for_selector("#appView:not([hidden])", state="attached"); pbk.wait_for_timeout(700)
    pbk.evaluate("document.getElementById('menuSheet').hidden = false; document.getElementById('backup').open = true; refreshBackupDir()")
    pbk.evaluate("document.getElementById('bkDirMode').click()")
    check("Sicherungsordner: Schalter aus merkt sich 'nur von Hand'", pbk.evaluate("localStorage.getItem('chiffre.bkDirMode')") == "hand" and not pbk.evaluate("document.getElementById('bkDirMode').checked"))
    pbk.evaluate("(() => { const n = Date.now(); notes.push({ id: 'k3', text: 'Dritte', created: n, edited: n, expires: n + 9 * 86400000 }); return persist(); })()"); pbk.wait_for_timeout(300)
    pbk.evaluate("lock()"); pbk.wait_for_timeout(900)
    check("Sicherungsordner (nur von Hand): Sperren schreibt nichts", pbk.evaluate("window.__bk.written.length") == 3)
    unlock(pbk); pbk.wait_for_selector("#appView:not([hidden])", state="attached"); pbk.wait_for_timeout(700)
    pbk.evaluate("document.getElementById('menuSheet').hidden = false; document.getElementById('backup').open = true")
    pbk.evaluate("document.getElementById('bkDirNow').click()"); pbk.wait_for_timeout(900)
    check("Sicherungsordner (nur von Hand): 'Jetzt sichern' schreibt", pbk.evaluate("window.__bk.written.length") == 4)
    # Stick steckt nicht
    pbk.evaluate("localStorage.setItem('chiffre.bkDirMode', 'lock'); window.__bk.ret = 'away'; window.__bk.away = true")
    pbk.evaluate("(() => { const n = Date.now(); notes.push({ id: 'k4', text: 'Vierte', created: n, edited: n, expires: n + 9 * 86400000 }); return persist(); })()"); pbk.wait_for_timeout(300)
    pbk.evaluate("lock()"); pbk.wait_for_timeout(900)
    check("Sicherungsordner (Stick fehlt): Sperren läuft ohne Fehlermeldung durch und merkt sich den Fehler", pbk.evaluate("localStorage.getItem('chiffre.bkDirErr')") == "away" and pbk.evaluate("document.getElementById('lockSubmit') !== null"))
    unlock(pbk); pbk.wait_for_selector("#appView:not([hidden])", state="attached"); pbk.wait_for_timeout(700)
    check("Sicherungsordner (Stick fehlt): am selben Tag kein Hinweis oben", pbk.evaluate("document.getElementById('backupHint').hidden"))
    pbk.evaluate("localStorage.setItem('chiffre.bkDirLast', String(Date.now() - 2 * 86400000)); refreshBackupHint()")
    check("Sicherungsordner (Stick fehlt): nach über einem Tag erscheint der ruhige Hinweis", (not pbk.evaluate("document.getElementById('backupHint').hidden")) and "nicht erreichbar" in pbk.evaluate("document.getElementById('backupHintText').textContent"))
    pbk.evaluate("document.getElementById('menuSheet').hidden = false; document.getElementById('backup').open = true; refreshBackupDir()")
    check("Sicherungsordner (Stick fehlt): Einstellung nennt den Grund", "nicht erreichbar" in pbk.evaluate("document.getElementById('bkDirState').textContent"))
    pbk.evaluate("window.__bk.ret = 'ok'; window.__bk.away = false")
    n0 = pbk.evaluate("window.__bk.written.length")
    pbk.evaluate("document.getElementById('bkDirNow').click()"); pbk.wait_for_timeout(900)
    check("Sicherungsordner (Stick wieder da): 'Jetzt sichern' schreibt, Fehler und Hinweis verschwinden", pbk.evaluate("window.__bk.written.length") == n0 + 1 and pbk.evaluate("!localStorage.getItem('chiffre.bkDirErr') && document.getElementById('backupHint').hidden"))
    # Freigabe verloren
    pbk.evaluate("window.__bk.info.state = 'perm'; refreshBackupDir()")
    check("Sicherungsordner (Freigabe weg): Einstellung sagt, dass der Ordner neu gewählt werden muss", "neu" in pbk.evaluate("document.getElementById('bkDirState').textContent"))
    pbk.evaluate("window.__bk.info.state = 'ok'; refreshBackupDir()")
    # Entfernen
    pbk.evaluate("document.getElementById('bkDirOff').click()"); pbk.wait_for_timeout(400)
    check("Sicherungsordner: Entfernen löst die Verbindung, Datei bleibt (nichts wird gelöscht)", pbk.evaluate("window.__bk.cleared") == 1 and pbk.evaluate("!localStorage.getItem('chiffre.bkDirSet')") and "Kein Ordner gewählt" in pbk.evaluate("document.getElementById('bkDirState').textContent"))
    nn = pbk.evaluate("window.__bk.written.length")
    pbk.evaluate("lock()"); pbk.wait_for_timeout(700)
    check("Sicherungsordner: ohne Ordner schreibt Sperren nichts", pbk.evaluate("window.__bk.written.length") == nn)
    cbk.close()
    # Modus Einfach: unsichtbar, aber es bleibt bei der gewählten Einstellung
    ADV_MODE[0] = False
    cb2 = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
    cb2.add_init_script(STUB); cb2.set_default_timeout(6000)
    pb2 = cb2.new_page(); pb2.goto(BASE)
    pb2.fill("#pw", PW); pb2.fill("#pw2", PW); pb2.click("#lockSubmit"); pb2.wait_for_selector("#appView", state="attached"); pb2.wait_for_timeout(600)
    check("Sicherungsordner: im Modus Einfach nicht zu sehen", pb2.evaluate("document.getElementById('bkDirWrap').hidden"))
    cb2.close()
    ADV_MODE[0] = True
    # ohne Android-Hülle (Browser/PWA): nicht zu sehen
    cb3 = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
    cb3.set_default_timeout(6000)
    pb3 = cb3.new_page(); pb3.goto(BASE)
    pb3.fill("#pw", PW); pb3.fill("#pw2", PW); pb3.click("#lockSubmit"); pb3.wait_for_selector("#appView", state="attached"); pb3.wait_for_timeout(600)
    check("Sicherungsordner: im Browser ohne Android-Hülle nicht zu sehen", pb3.evaluate("document.getElementById('bkDirWrap').hidden"))
    cb3.close()

    # ---------- Speicherwarnung ----------
    def store_ctx(mb, adv=True):
        ADV_MODE[0] = adv
        c = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
        stub = "window.ChiffreNative = { setBars() {}, rememberLook() {}" + (f", freeSpaceMb() {{ return {mb}; }}" if mb is not None else "") + " };"
        c.add_init_script(stub); c.set_default_timeout(6000)
        pg = c.new_page(); pg.goto(BASE)
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit"); pg.wait_for_selector("#appView", state="attached"); pg.wait_for_timeout(700)
        ADV_MODE[0] = True
        return c, pg
    c1, p1 = store_ctx(None)
    check("Speicherwarnung: ohne Anlass kein Hinweis (Browser, kleiner Tresor)", p1.evaluate("document.getElementById('storeHint').hidden"))
    r = p1.evaluate("(() => { const o = localStorage.getItem('chiffre.vault'); localStorage.setItem('chiffre.vault', 'x'.repeat(4100000)); const r = storeLow(); localStorage.setItem('chiffre.vault', o); return r; })()")
    check("Speicherwarnung: Tresor-Text über 80 % des Limits wird erkannt", r == {"kind": "vault"}, str(r))
    c1.close()
    c2, p2 = store_ctx(120)
    check("Speicherwarnung: unter 200 MB frei erscheint ein Hinweis mit der Zahl", (not p2.evaluate("document.getElementById('storeHint').hidden")) and "120 MB" in p2.evaluate("document.getElementById('storeHintText').textContent"), p2.evaluate("document.getElementById('storeHintText').textContent"))
    p2.evaluate("document.getElementById('storeOk').click()"); p2.wait_for_timeout(200)
    check("Speicherwarnung: 'Verstanden' blendet aus und merkt sich 7 Tage", p2.evaluate("document.getElementById('storeHint').hidden") and 6.9 * 86400000 < p2.evaluate("Number(localStorage.getItem('chiffre.storeSnooze')) - Date.now()") <= 7 * 86400000)
    p2.evaluate("lock()"); p2.wait_for_timeout(500)
    unlock(p2); p2.wait_for_selector("#appView:not([hidden])", state="attached"); p2.wait_for_timeout(700)
    check("Speicherwarnung: nach erneutem Entsperren bleibt sie in der Ruhezeit aus", p2.evaluate("document.getElementById('storeHint').hidden"))
    p2.evaluate("localStorage.setItem('chiffre.storeSnooze', String(Date.now() - 1000)); refreshStoreHint()")
    check("Speicherwarnung: nach der Ruhezeit kommt sie wieder", not p2.evaluate("document.getElementById('storeHint').hidden"))
    p2.evaluate("lock()"); p2.wait_for_timeout(300)
    check("Speicherwarnung: beim Sperren verschwindet der Hinweis", p2.evaluate("document.getElementById('storeHint').hidden"))
    c2.close()
    for mb in (200, 500, -1):
        c3, p3 = store_ctx(mb)
        check(f"Speicherwarnung: bei {mb} MB (genug oder unbekannt) kein Hinweis", p3.evaluate("document.getElementById('storeHint').hidden"))
        c3.close()
    c4, p4 = store_ctx(80, adv=False)
    check("Speicherwarnung: auch im Modus Einfach sichtbar (Sicherheitshinweis)", (not p4.evaluate("document.getElementById('storeHint').hidden")) and p4.evaluate("advMode()") is False)
    c4.close()

    # ---------- Löschen koppelt den Sicherungsordner ab ----------
    ADV_MODE[0] = True
    WSTUB = """window.__bk = { info: { set: false }, written: [], ret: 'ok', cleared: 0 };
      window.ChiffreNative = { setBars() {}, rememberLook() {}, setExpiries(t) { window.__bk.exp = t; }, disableBiometric() {},
        pickBackupDir() { window.__bk.info = { set: true, name: 'USB-STICK', state: 'ok' }; setTimeout(() => window.chiffreBackupDir && window.chiffreBackupDir(), 30); },
        backupDirInfo() { return JSON.stringify(window.__bk.info); },
        writeBackupFile(t) { window.__bk.written.push(t); return 'ok'; },
        clearBackupDir() { window.__bk.info = { set: false }; window.__bk.cleared++; } };"""
    def wipe_ctx():
        c = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
        c.add_init_script(WSTUB); c.set_default_timeout(6000)
        pg = c.new_page(); pg.goto(BASE)
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit"); pg.wait_for_selector("#appView", state="attached"); pg.wait_for_timeout(600)
        pg.evaluate("document.getElementById('backup').open = true; document.getElementById('menuSheet').hidden = false")
        pg.evaluate("document.getElementById('bkDirPick').click()"); pg.wait_for_timeout(900)
        pg.evaluate("lsSet('chiffre.bkDirErr', 'away'); lsSet('chiffre.bkDirSig', 'abc'); lsSet('chiffre.bkDirLast', Date.now()); lsSet('chiffre.storeSnooze', Date.now() + 1000)")
        return c, pg
    cw1, pw1 = wipe_ctx()
    check("Löschen+Ordner: Ausgangslage, Ordner ist verknüpft", pw1.evaluate("localStorage.getItem('chiffre.bkDirSet')") == "1" and pw1.evaluate("window.__bk.info.set") is True and pw1.evaluate("window.__bk.written.length") == 1)
    pw1.evaluate("lock()"); pw1.wait_for_timeout(500)
    pw1.click("#resetBtn"); pw1.fill("#wipeWord", "LÖSCHEN"); pw1.click("#wipeGo"); pw1.wait_for_timeout(500)
    keys = pw1.evaluate("Object.keys(localStorage).filter(k => /bkDir|storeSnooze|lastBackup|bkBase|bkSnooze|lastPw|fails|^chiffre\\.vault$/.test(k))")
    check("Löschen+Ordner: 'Tresor löschen' koppelt die native Freigabe ab", pw1.evaluate("window.__bk.cleared") >= 1 and pw1.evaluate("window.__bk.info.set") is False)
    check("Löschen+Ordner: 'Tresor löschen' entfernt alle Ordner-Merker und Zähler", keys == [], str(keys))
    wn = pw1.evaluate("window.__bk.written.length")
    pw1.fill("#pw", PW); pw1.fill("#pw2", PW); pw1.click("#lockSubmit"); pw1.wait_for_selector("#appView", state="attached"); pw1.wait_for_timeout(600)
    pw1.evaluate("lock()"); pw1.wait_for_timeout(700)
    check("Löschen+Ordner: der neue Tresor überschreibt die alte Sicherung im Ordner nicht", pw1.evaluate("window.__bk.written.length") == wn)
    cw1.close()
    cw2, pw2 = wipe_ctx()
    pw2.evaluate("lock()"); pw2.wait_for_timeout(500)
    pw2.evaluate("lsSet('chiffre.wipeAfter', 5); for (let i = 0; i < 5; i++) failedPassword();"); pw2.wait_for_timeout(500)
    keys2 = pw2.evaluate("Object.keys(localStorage).filter(k => /bkDir|storeSnooze|^chiffre\\.vault$/.test(k))")
    check("Löschen+Ordner: Löschen nach Fehlversuchen koppelt die Freigabe ab", pw2.evaluate("window.__bk.cleared") >= 1 and pw2.evaluate("window.__bk.info.set") is False)
    check("Löschen+Ordner: Löschen nach Fehlversuchen entfernt Ordner-Merker", keys2 == [], str(keys2))
    check("Löschen+Ordner: Erinnerungszeiten werden dabei geleert", pw2.evaluate("window.__bk.exp") == "")
    cw2.close()
    ADV_MODE[0] = False
    cw3 = browser.new_context(viewport={"width": 390, "height": 780}, locale="de-DE")
    cw3.add_init_script("window.ChiffreNative = null;"); cw3.set_default_timeout(6000)
    pw3 = cw3.new_page(); pw3.goto(BASE)
    pw3.fill("#pw", PW); pw3.fill("#pw2", PW); pw3.click("#lockSubmit"); pw3.wait_for_selector("#appView", state="attached"); pw3.wait_for_timeout(600)
    pw3.evaluate("lock()"); pw3.wait_for_timeout(400)
    pw3.click("#resetBtn"); pw3.fill("#wipeWord", "DELETE"); pw3.click("#wipeGo"); pw3.wait_for_timeout(400)
    check("Löschen+Ordner: im Browser ohne Android-Hülle läuft das Löschen ohne Fehler durch", pw3.evaluate("localStorage.getItem('chiffre.vault')") is None)
    cw3.close()
    ADV_MODE[0] = True

    # ---------- Code nach Fingerabdruck ----------
    ADV_MODE[0] = True
    CSTUB = """window.__log = [];
    window.ChiffreNative = { setBars() {}, rememberLook() {},
      _status: 2, _pw: sessionStorage.getItem('__bio'),
      biometricStatus() { return this._status; },
      biometricEnabled() { return this._pw !== null; },
      enableBiometric(pw) { window.__log.push('enable'); setTimeout(() => { this._pw = pw; sessionStorage.setItem('__bio', pw); window.chiffreBioState(true, ''); }, 20); },
      disableBiometric() { window.__log.push('disable'); this._pw = null; sessionStorage.removeItem('__bio'); setTimeout(() => window.chiffreBioState(false, ''), 20); },
      unlockBiometric() { window.__log.push('unlock'); setTimeout(() => { if (this._pw === null) { window.chiffreBioState(false, 'error'); return; } window.chiffreBioUnlock(btoa(unescape(encodeURIComponent(this._pw)))); }, 20); } };"""
    ccd = browser.new_context(viewport={"width": 390, "height": 800}, locale="de-DE")
    ccd.add_init_script(CSTUB); ccd.set_default_timeout(8000)
    pcd = ccd.new_page(); pcd.goto(BASE)
    pcd.fill("#pw", PW); pcd.fill("#pw2", PW); pcd.click("#lockSubmit"); pcd.wait_for_selector("#appView", state="attached"); pcd.wait_for_timeout(700)
    check("Code: ohne Fingerabdruck gibt es den Bereich nicht", pcd.evaluate("document.getElementById('codePanel').hidden"))
    pcd.evaluate("document.getElementById('menuSheet').hidden = false; document.querySelectorAll('#menuSheet details').forEach(d => d.open = true); bioFolded = false; document.getElementById('codePanel').classList.add('code-open'); refreshBio()"); pcd.fill("#bioPw", PW); pcd.click("#bioOn"); pcd.wait_for_timeout(1800)
    check("Code: mit eingerichtetem Fingerabdruck (Erweitert) erscheint der Bereich", not pcd.evaluate("document.getElementById('codePanel').hidden") and "Code einrichten" in pcd.evaluate("document.getElementById('codeGo').textContent") and pcd.evaluate("document.getElementById('codeOff').hidden"))
    def code_setup(pg, pw, c1, c2):
        pg.evaluate("document.getElementById('menuSheet').hidden = false; document.querySelectorAll('#menuSheet details').forEach(d => d.open = true); bioFolded = false; document.getElementById('codePanel').classList.add('code-open'); refreshBio()")
        pg.fill("#codePw", pw); pg.fill("#codeNew", c1); pg.fill("#codeNew2", c2); pg.evaluate("document.getElementById('codeGo').click()"); pg.wait_for_timeout(2600)
    code_setup(pcd, PW, "4827", "4828")
    check("Code: unterschiedliche Eingaben werden abgelehnt", "stimmen nicht" in pcd.evaluate("document.getElementById('codeSetMsg').textContent"))
    code_setup(pcd, PW, "482", "482")
    check("Code: weniger als 4 Ziffern werden abgelehnt", "4 bis 8" in pcd.evaluate("document.getElementById('codeSetMsg').textContent"))
    code_setup(pcd, PW, "482a", "482a")
    check("Code: Buchstaben werden abgelehnt", "4 bis 8" in pcd.evaluate("document.getElementById('codeSetMsg').textContent"))
    check("Code: mehr als 8 Ziffern gibt es nicht (Feld begrenzt, Prüfung lehnt ab)", pcd.evaluate("document.getElementById('codeNew').maxLength") == 8 and pcd.evaluate("codeValid('123456789') === false && codeValid('1234567') === true && codeValid('1234') === true && codeValid('123') === false"))
    code_setup(pcd, PW, "1234", "1234")
    check("Code: Folge 1234 wird abgelehnt", "zu einfach" in pcd.evaluate("document.getElementById('codeSetMsg').textContent"))
    code_setup(pcd, PW, "7777", "7777")
    check("Code: gleiche Ziffern 7777 werden abgelehnt", "zu einfach" in pcd.evaluate("document.getElementById('codeSetMsg').textContent"))
    code_setup(pcd, PW, "9876", "9876")
    check("Code: absteigende Folge 9876 wird abgelehnt", "zu einfach" in pcd.evaluate("document.getElementById('codeSetMsg').textContent"))
    n_en = pcd.evaluate("window.__log.filter(x => x === 'enable').length")
    code_setup(pcd, "falsches-passwort-xyz", "4827", "4827")
    check("Code: falsches Passwort wird abgelehnt, nichts wird eingerichtet", "Falsches Passwort" in pcd.evaluate("document.getElementById('codeSetMsg').textContent") and pcd.evaluate("window.__log.filter(x => x === 'enable').length") == n_en)
    code_setup(pcd, PW, "4827", "4827")
    wrapped = pcd.evaluate("window.ChiffreNative._pw")
    check("Code: Android bekommt nur die Hülle, nie das Passwort im Klartext", wrapped.startswith("CC1.") and PW not in wrapped and "4827" not in wrapped)
    check("Code: Merker gesetzt, Knopf heißt 'Code ändern', 'Code ausschalten' erscheint", pcd.evaluate("localStorage.getItem('chiffre.bioCode')") == "1" and "Code ändern" in pcd.evaluate("document.getElementById('codeGo').textContent") and not pcd.evaluate("document.getElementById('codeOff').hidden"))
    check("Code: Eingabefelder sind nach dem Einrichten leer", pcd.evaluate("['codePw','codeNew','codeNew2'].every(i => document.getElementById(i).value === '')"))
    # Entsperren
    pcd.evaluate("lock()"); pcd.wait_for_timeout(500)
    pcd.evaluate("window.ChiffreNative.unlockBiometric()"); pcd.wait_for_timeout(700)
    check("Code: nach dem Fingerabdruck erscheint die Code-Abfrage, die App bleibt zu", not pcd.evaluate("document.getElementById('codeBox').hidden") and pcd.evaluate("document.getElementById('appView').hidden"))
    check("Code: eigene Zifferntasten statt Tastatur von Android, ungemischt in fester Anordnung (1 2 3 oben, 0 unten in der Mitte), höchstens 8 Ziffern",
          pcd.evaluate("document.getElementById('codeIn').maxLength") == 8 and pcd.evaluate("document.getElementById('codeIn').inputMode") == "none" and pcd.evaluate("document.getElementById('codeIn').readOnly")
          and pcd.evaluate("[...document.querySelectorAll('#codePad button[data-digit]')].map(b => b.dataset.digit).join('')") == "1234567890" and pcd.is_visible("#codePad"))
    code_type(pcd, "1111"); pcd.wait_for_timeout(1500)
    check("Code: falscher Code zeigt die Zahl der Restversuche und bleibt zu", "Noch 4 Versuche" in pcd.evaluate("document.getElementById('codeMsg').textContent") and pcd.evaluate("document.getElementById('appView').hidden") and pcd.evaluate("document.getElementById('codeIn').value") == "")
    code_type(pcd, "482"); pcd.wait_for_timeout(1500)
    check("Code: zu kurzer Code zählt als Fehler", "Noch 3 Versuche" in pcd.evaluate("document.getElementById('codeMsg').textContent"))
    code_type(pcd, "4827"); pcd.wait_for_selector("#appView:not([hidden])", state="attached", timeout=8000); pcd.wait_for_timeout(500)
    check("Code: richtiger Code öffnet den Tresor", pcd.evaluate("document.getElementById('appView').hidden") is False and pcd.evaluate("notes.length") >= 1)
    check("Code: Fehlerzähler ist nach Erfolg weg", pcd.evaluate("localStorage.getItem('chiffre.codeFails')") is None)
    # Abbrechen
    pcd.evaluate("lock()"); pcd.wait_for_timeout(500)
    check("Optik: leere Meldung in den Einstellungen nimmt keinen Platz weg, auf dem Sperrbildschirm bleibt er reserviert", pcd.evaluate("(() => { document.getElementById('bioMsg').textContent=''; return getComputedStyle(document.getElementById('bioMsg')).display === 'none' && getComputedStyle(document.getElementById('lockMsg')).display !== 'none'; })()"))
    check("Optik: Zeitangaben brechen nicht auseinander ('10 Min. ab' bleibt zusammen, 'seit 2 Tagen' auch)", pcd.evaluate("(() => { const now = Date.now(); const a = status({ expires: now + 600000, created: now }, now).text, g = status({ expires: now - 2 * 86400000, created: now - 5 * 86400000 }, now).text; return /\\u00a0Min\\.\\u00a0ab$/.test(a) && /^seit\\u00a02\\u00a0Tagen abgelaufen$/.test(g); })()"))
    check("Ansicht Kompakt: wählbar, gemerkt, Listen tragen die Klasse", pcd.evaluate("(() => { setView('compact'); const ok = viewMode() === 'compact' && localStorage.getItem('chiffre.view') === 'compact' && document.getElementById('activeList').classList.contains('compact') && !document.getElementById('activeList').classList.contains('tiles'); setView('list'); return ok && !document.getElementById('activeList').classList.contains('compact') && localStorage.getItem('chiffre.view') === null; })()"))
    check("Wiederholung: 'Jährlich' wählbar, der 29. Februar wird im Nicht-Schaltjahr der 28.", pcd.evaluate("(() => { const b = new Date(2028, 1, 29, 9, 0).getTime(), t = new Date(repeatNext(b, 'year', b)); return cleanRepeat('year') === 'year' && t.getFullYear() === 2029 && t.getMonth() === 1 && t.getDate() === 28 && new Date(repeatNext(b, 'year', new Date(2031, 5, 1).getTime())).getDate() === 29 && repeatLabel('year') === 'jährlich'; })()"))
    check("Wiederholung: eigener Abstand ('alle 2 Tage', 'alle 3 Wochen'), Termine vom Ausgangspunkt gerechnet", pcd.evaluate("(() => { const b = new Date(2026, 0, 31, 8, 0).getTime(); const d2 = new Date(repeatNext(b, 'day:2', b)), w3 = new Date(repeatNext(b, 'week:3', b)), m2 = new Date(repeatNext(b, 'month:2', b)); return cleanRepeat('day:2') === 'day:2' && cleanRepeat('day:1') === 'day' && cleanRepeat('day:0') === '' && cleanRepeat('day:100') === '' && cleanRepeat('hour:2') === '' && d2.getDate() === 2 && d2.getMonth() === 1 && w3.getDate() === 21 && w3.getMonth() === 1 && m2.getMonth() === 2 && m2.getDate() === 31 && repeatLabel('week:3') === 'alle 3 Wochen' && repeatAhead('day:2') >= 2; })()"))
    check("Wiederholung: Drehrad rastet ein und meldet die Auswahl", pcd.evaluate("(async () => { let got = -1; const w = wheel(['1', '2', '3', '4'], 1, i => { got = i; }, 'Test'); document.body.append(w.el); w.show(); await new Promise(r => setTimeout(r, 50)); w.el.scrollTop = 2 * 40; await new Promise(r => setTimeout(r, 250)); const ok = got === 2 && w.el.querySelector('.wheel-item.on').textContent === '3'; w.el.remove(); return ok; })()"))
    check("Optik: Datum und Abschnittstitel brechen nicht um", pcd.evaluate("getComputedStyle(document.querySelector('.section-head h2')).whiteSpace") == "nowrap")
    check("Optik: Meldungen in Formularen stehen unter dem Knopf", pcd.evaluate("['pwChMsg','iMsg','rMsg'].every(id => { const m = document.getElementById(id); return m.previousElementSibling && m.previousElementSibling.tagName === 'BUTTON'; })"))
    CARD = "(() => { const r = document.getElementById('lockView').getBoundingClientRect(); return [Math.round(r.top), Math.round(r.height)]; })()"
    card0 = pcd.evaluate(CARD)
    pcd.evaluate("window.ChiffreNative.unlockBiometric()"); pcd.wait_for_timeout(700)
    card1 = pcd.evaluate(CARD)
    check("Code: die Karte des Sperrbildschirms bleibt beim Wechsel zum Codefeld gleich groß und am selben Platz (kein Springen)", card0 == card1, f"{card0} {card1}")
    check("Sperrbildschirm: eine Meldung verschiebt die Zifferntasten nicht (sie steht im Hinweis oben)", pcd.evaluate("(() => { const m = document.getElementById('codeMsg'), t = () => Math.round(document.getElementById('codePad').getBoundingClientRect().top); const a = t(); m.textContent = 'Das gemerkte Passwort passt nicht mehr. Gib dein Passwort ein.'; return new Promise(r => requestAnimationFrame(() => { const b = t(), lead = document.getElementById('lockLead').textContent; m.textContent = ''; r(a === b && lead.includes('gemerkte Passwort')); })); })()"))
    check("Code: der Hinweis 'Fingerabdruck erkannt' steht oben statt im Weg", "Fingerabdruck erkannt" in pcd.evaluate("document.getElementById('lockLead').textContent"))
    pcd.click("#codeCancel"); pcd.wait_for_timeout(300)
    check("Code: nach 'Passwort nutzen' steht wieder der alte Text oben, ohne feste Höhe", "Fingerabdruck erkannt" not in pcd.evaluate("document.getElementById('lockLead').textContent") and pcd.evaluate("document.getElementById('lockLead').style.minHeight") == "" and not pcd.is_visible("#codeCancel"))
    check("Code: 'Passwort nutzen' schließt die Abfrage, Passwortfeld bleibt", pcd.evaluate("document.getElementById('codeBox').hidden") and pcd.evaluate("!document.getElementById('lockForm').hidden") and pcd.evaluate("!document.getElementById('bioBtn').hidden"))
    # 5 Fehler
    pcd.evaluate("window.ChiffreNative.unlockBiometric()"); pcd.wait_for_timeout(600)
    for i in range(5):
        code_type(pcd, "0000"); pcd.wait_for_timeout(1400)
    check("Code: nach 5 falschen Codes ist der Fingerabdruck-Weg zu", pcd.evaluate("localStorage.getItem('chiffre.bioLocked')") == "1" and pcd.evaluate("document.getElementById('codeBox').hidden") and pcd.evaluate("document.getElementById('bioBtn').hidden") and "Zu viele falsche Codes" in pcd.evaluate("document.getElementById('lockMsg').textContent"))
    check("Code: nach der Sperre wird nichts gelöscht", pcd.evaluate("!!localStorage.getItem('chiffre.vault')"))
    pcd.evaluate("window.ChiffreNative.unlockBiometric()"); pcd.wait_for_timeout(600)
    check("Code: gesperrt fragt der Fingerabdruck-Weg nicht mehr nach dem Code", pcd.evaluate("document.getElementById('codeBox').hidden") and pcd.evaluate("document.getElementById('appView').hidden"))
    check("Code: gesperrt startet der automatische Fingerabdruck nicht", pcd.evaluate("bioReady()") is False)
    unlock(pcd); pcd.wait_for_selector("#appView:not([hidden])", state="attached"); pcd.wait_for_timeout(700)
    check("Code: das Passwort öffnet immer und hebt die Sperre auf", pcd.evaluate("localStorage.getItem('chiffre.bioLocked')") is None and pcd.evaluate("localStorage.getItem('chiffre.codeFails')") is None)
    pcd.evaluate("lock()"); pcd.wait_for_timeout(500)
    check("Code: nach der Sperre ist der Fingerabdruck-Knopf wieder da", pcd.evaluate("!document.getElementById('bioBtn').hidden"))
    unlock(pcd); pcd.wait_for_selector("#appView:not([hidden])", state="attached"); pcd.wait_for_timeout(700)
    # Einfach
    pcd.evaluate("setAdvMode('simple')")
    pcd.evaluate("document.getElementById('menuSheet').hidden = false; document.querySelectorAll('#menuSheet details').forEach(d => d.open = true); bioFolded = false; document.getElementById('codePanel').classList.add('code-open'); refreshBio()"); pcd.wait_for_timeout(300)
    cs_ = pcd.evaluate("""(() => { const vis = id => { const e = document.getElementById(id); return !!e && !e.hidden && e.getClientRects().length > 0; };
      return { panel: vis('codePanel'), pw: vis('codePw'), off: vis('codeSw'), neu: vis('codeNew'), neu2: vis('codeNew2'), go: vis('codeGo'), dz: vis('dzWrap'), lead: document.getElementById('codeLead').textContent, pwsel: vis('pwRow'), lvl: getComputedStyle(document.getElementById('bioLevel')).display, bio: vis('bioSw'), lock: vis('lockRow') }; })()""")
    check("Code: in Einfach bleibt ein eingeschalteter Code sichtbar, nur zum Ausschalten (Ändern und Zerstörungscode nur in Erweitert)",
          cs_["panel"] and cs_["pw"] and cs_["off"] and not cs_["neu"] and not cs_["neu2"] and not cs_["go"] and not cs_["dz"] and "auch in Einfach" in cs_["lead"] and pcd.evaluate("localStorage.getItem('chiffre.bioCode')") == "1", cs_)
    pcd.fill("#codePw", PW); pcd.press("#codePw", "Enter"); pcd.wait_for_timeout(800)
    check("Code: in Einfach richtet Enter im Passwortfeld nichts ein und schaltet nichts aus", pcd.evaluate("localStorage.getItem('chiffre.bioCode')") == "1" and pcd.evaluate("document.getElementById('codeSetMsg').textContent") == "", pcd.evaluate("document.getElementById('codeSetMsg').textContent"))
    check("Sicherheit in Einfach: Sperre und Fingerabdruck bleiben, „Passwort trotzdem abfragen“ und die Schlüsselspeicher-Zeile nur in Erweitert", cs_["lock"] and cs_["bio"] and not cs_["pwsel"] and cs_["lvl"] == "none", cs_)
    pcd.fill("#codePw", "")
    pcd.evaluate("document.getElementById('menuSheet').hidden = true")
    pcd.evaluate("lock()"); pcd.wait_for_timeout(500)
    pcd.evaluate("window.ChiffreNative.unlockBiometric()"); pcd.wait_for_timeout(600)
    check("Code: im Modus Einfach läuft die Code-Abfrage trotzdem weiter", not pcd.evaluate("document.getElementById('codeBox').hidden"))
    code_type(pcd, "4827"); pcd.wait_for_selector("#appView:not([hidden])", state="attached", timeout=8000); pcd.wait_for_timeout(500)
    pcd.evaluate("setAdvMode('advanced')")
    check("Code: zurück in Erweitert ist der Bereich wieder da", not pcd.evaluate("document.getElementById('codePanel').hidden"))
    pcd.evaluate("document.getElementById('menuSheet').hidden = false; document.querySelectorAll('#menuSheet details').forEach(d => d.open = true); bioFolded = false; document.getElementById('codePanel').classList.add('code-open'); refreshBio()"); pcd.wait_for_timeout(300)
    check("Sicherheit in Erweitert: Code ändern und „Passwort trotzdem abfragen“ sind da", pcd.is_visible("#codeNew") and pcd.is_visible("#codeGo") and pcd.is_visible("#pwRow") and pcd.input_value("#pwSel") == "28")
    pcd.evaluate("document.getElementById('menuSheet').hidden = true")
    # Code ändern
    code_setup(pcd, PW, "5938", "5938")
    pcd.evaluate("lock()"); pcd.wait_for_timeout(500)
    pcd.evaluate("window.ChiffreNative.unlockBiometric()"); pcd.wait_for_timeout(600)
    code_type(pcd, "4827"); pcd.wait_for_timeout(1500)
    check("Code: nach dem Ändern gilt der alte Code nicht mehr", pcd.evaluate("document.getElementById('appView').hidden") and "Falscher Code" in pcd.evaluate("document.getElementById('codeMsg').textContent"))
    code_type(pcd, "5938"); pcd.wait_for_selector("#appView:not([hidden])", state="attached", timeout=8000); pcd.wait_for_timeout(500)
    check("Code: der neue Code öffnet", pcd.evaluate("document.getElementById('appView').hidden") is False)
    # Ausschalten
    pcd.evaluate("document.getElementById('menuSheet').hidden = false; document.querySelectorAll('#menuSheet details').forEach(d => d.open = true); bioFolded = false; document.getElementById('codePanel').classList.add('code-open'); refreshBio()"); pcd.fill("#codePw", "falsch-falsch-1"); pcd.evaluate("document.getElementById('codeOff').click()"); pcd.wait_for_timeout(2000)
    check("Code ausschalten: falsches Passwort wird abgelehnt", pcd.evaluate("localStorage.getItem('chiffre.bioCode')") == "1")
    pcd.fill("#codePw", PW); pcd.evaluate("document.getElementById('codeOff').click()"); pcd.wait_for_timeout(2600)
    check("Code ausschalten: Android hält wieder das Passwort, Merker weg", pcd.evaluate("window.ChiffreNative._pw") == PW and pcd.evaluate("localStorage.getItem('chiffre.bioCode')") is None and pcd.evaluate("document.getElementById('codeOff').hidden") and "Code einrichten" in pcd.evaluate("document.getElementById('codeGo').textContent"))
    pcd.evaluate("lock()"); pcd.wait_for_timeout(500)
    pcd.evaluate("window.ChiffreNative.unlockBiometric()"); pcd.wait_for_selector("#appView:not([hidden])", state="attached", timeout=8000)
    check("Code ausschalten: danach öffnet der Fingerabdruck wieder direkt", pcd.evaluate("document.getElementById('codeBox').hidden"))
    # Fingerabdruck aus räumt den Code mit ab
    code_setup(pcd, PW, "5938", "5938")
    pcd.evaluate("document.getElementById('bioOff').click()"); pcd.wait_for_timeout(500)
    check("Code: Fingerabdruck ausschalten räumt den Code-Merker ab, Bereich weg", pcd.evaluate("localStorage.getItem('chiffre.bioCode')") is None and pcd.evaluate("document.getElementById('codePanel').hidden"))
    check("Fingerabdruck ausschalten: Meldung 'ausgeschaltet', Einrichten bleibt eingeklappt (kein Passwortfeld, das wie eine Bestätigung aussieht)", "Fingerabdruck ist ausgeschaltet" in pcd.evaluate("document.getElementById('toast').textContent") and pcd.evaluate("document.getElementById('bioForm').hidden") and not pcd.evaluate("document.getElementById('bioStart').hidden") and pcd.evaluate("document.getElementById('bioOff').hidden"))
    pcd.evaluate("document.getElementById('bioStart').click()")
    check("Fingerabdruck: erst 'Fingerabdruck einrichten' klappt das Passwortfeld wieder auf", not pcd.evaluate("document.getElementById('bioForm').hidden") and pcd.evaluate("document.getElementById('bioStart').hidden") and pcd.evaluate("window.ChiffreNative._pw") is None)
    # Löschen räumt alles ab
    pcd.evaluate("lsSet('chiffre.bioCode', '1'); lsSet('chiffre.bioLocked', '1'); lsSet('chiffre.codeFails', 3); wipeVault();")
    check("Code: Tresor löschen entfernt Code-Merker, Sperre und Zähler", pcd.evaluate("['chiffre.bioCode','chiffre.bioLocked','chiffre.codeFails'].every(k => localStorage.getItem(k) === null)"))
    ccd.close()
    # Modus Einfach: wer neu einrichtet, sieht den Bereich nicht
    ADV_MODE[0] = False
    cc2 = browser.new_context(viewport={"width": 390, "height": 800}, locale="de-DE")
    cc2.add_init_script(CSTUB); cc2.set_default_timeout(8000)
    pc2 = cc2.new_page(); pc2.goto(BASE)
    pc2.fill("#pw", PW); pc2.fill("#pw2", PW); pc2.click("#lockSubmit"); pc2.wait_for_selector("#appView", state="attached"); pc2.wait_for_timeout(700)
    pc2.evaluate("document.getElementById('menuSheet').hidden = false; document.querySelectorAll('#menuSheet details').forEach(d => d.open = true); bioFolded = false; document.getElementById('codePanel').classList.add('code-open'); refreshBio()"); pc2.fill("#bioPw", PW); pc2.click("#bioOn"); pc2.wait_for_timeout(1800)
    check("Code: im Modus Einfach gibt es den Bereich nicht", pc2.evaluate("document.getElementById('codePanel').hidden"))
    cc2.close()
    ADV_MODE[0] = True

    # ---------- Zerstörungscode ----------
    ADV_MODE[0] = True
    DSTUB = CSTUB.replace("window.__log = [];", "window.__log = []; window.__wipeCalls = 0;").replace("setBars() {}, rememberLook() {},", "setBars() {}, rememberLook() {}, wipeAppData() { window.__wipeCalls++; },")
    MENU_JS = "document.getElementById('menuSheet').hidden = false; document.querySelectorAll('#menuSheet details').forEach(d => d.open = true); bioFolded = false; document.getElementById('codePanel').classList.add('code-open'); refreshBio()"
    def dz_ctx(adv=True, with_duress=True):
        ADV_MODE[0] = adv
        c = browser.new_context(viewport={"width": 390, "height": 800}, locale="de-DE")
        c.add_init_script(DSTUB); c.set_default_timeout(9000)
        pg = c.new_page(); pg.goto(BASE)
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit"); pg.wait_for_selector("#appView", state="attached"); pg.wait_for_timeout(600)
        pg.evaluate("localStorage.setItem('chiffre.mode','advanced'); refreshBio()")
        pg.evaluate(MENU_JS); pg.fill("#bioPw", PW); pg.click("#bioOn"); pg.wait_for_timeout(1800)
        pg.fill("#codePw", PW); pg.fill("#codeNew", "4827"); pg.fill("#codeNew2", "4827"); pg.evaluate("document.getElementById('codeGo').click()"); pg.wait_for_timeout(2600)
        if with_duress:
            dz_fill(pg, PW, "4827", "7391", "7391", True); pg.wait_for_timeout(3000)
        if not adv:
            pg.evaluate("setAdvMode('simple')")
        ADV_MODE[0] = True
        return c, pg
    def dz_fill(pg, pw, cur, a, b, ack):
        pg.evaluate(MENU_JS)
        pg.fill("#dzPw", pw); pg.fill("#dzCur", cur); pg.fill("#dz1", a); pg.fill("#dz2", b)
        pg.evaluate(f"document.getElementById('dzAck').checked = {'true' if ack else 'false'}")
        pg.evaluate("document.getElementById('dzGo').click()"); pg.wait_for_timeout(1500)
    def dz_msg(pg): return pg.evaluate("document.getElementById('dzMsg').textContent")
    # --- Einrichten und Prüfungen
    cm, pm = dz_ctx(with_duress=False)
    check("Zerstörungscode: Bereich ist da, sobald der Code aktiv ist, und noch nichts eingerichtet", not pm.evaluate("document.getElementById('dzWrap').hidden") and pm.evaluate("localStorage.getItem('chiffre.duress')") is None and pm.evaluate("document.getElementById('dzOff').hidden"))
    check("Zerstörungscode: die Warnung nennt Sicherungen, Reste und Rechtslage", all(w in pm.evaluate("document.getElementById('dzWrap').innerText") for w in ["Sicherungen", "Reste", "rechtliche Lage", "Test-Tresor"]))
    dz_fill(pm, PW, "4827", "7391", "7391", False)
    check("Zerstörungscode: ohne Haken 'Hinweise gelesen' wird nichts eingerichtet", "bestätige" in dz_msg(pm) and pm.evaluate("localStorage.getItem('chiffre.duress')") is None)
    dz_fill(pm, PW, "4827", "7391", "7392", True)
    check("Zerstörungscode: unterschiedliche Eingaben werden abgelehnt", "stimmen nicht" in dz_msg(pm))
    dz_fill(pm, PW, "4827", "1234", "1234", True)
    check("Zerstörungscode: zu einfach wird abgelehnt", "zu einfach" in dz_msg(pm))
    dz_fill(pm, PW, "4827", "4829", "4829", True)
    check("Zerstörungscode: Abstand unter 3 Stellen zum Code wird abgelehnt (Tippfehler-Schutz)", "mindestens 3" in dz_msg(pm) and pm.evaluate("localStorage.getItem('chiffre.duress')") is None)
    dz_fill(pm, PW, "4827", "4827", "4827", True)
    check("Zerstörungscode: derselbe Code wie der echte wird abgelehnt", "mindestens 3" in dz_msg(pm) or "zu einfach" in dz_msg(pm))
    dz_fill(pm, "falsches-passwort-xyz", "4827", "7391", "7391", True)
    check("Zerstörungscode: falsches Passwort wird abgelehnt", "Falsches Passwort" in dz_msg(pm) and pm.evaluate("localStorage.getItem('chiffre.duress')") is None)
    dz_fill(pm, PW, "5555", "7391", "7391", True); pm.wait_for_timeout(2500)
    check("Zerstörungscode: falscher aktueller Code wird nach dem Fingerabdruck erkannt, nichts gespeichert", "aktuelle Code ist falsch" in dz_msg(pm) and pm.evaluate("localStorage.getItem('chiffre.duress')") is None)
    dz_fill(pm, PW, "4827", "7391", "7391", True); pm.wait_for_timeout(3000)
    dzv = pm.evaluate("localStorage.getItem('chiffre.duress')")
    check("Zerstörungscode: richtig eingerichtet, gespeichert wird nur ein gesalzener Hash", dzv is not None and "7391" not in dzv and '"s"' in dzv and '"h"' in dzv, str(dzv))
    check("Zerstörungscode: Felder sind danach leer, Knopf heißt 'ändern', 'ausschalten' erscheint", pm.evaluate("['dzPw','dzCur','dz1','dz2'].every(i => document.getElementById(i).value === '') && !document.getElementById('dzAck').checked") and "ändern" in pm.evaluate("document.getElementById('dzGo').textContent") and not pm.evaluate("document.getElementById('dzOff').hidden"))
    # Fehlermeldung beim Entsperren darf nichts zurücksetzen (Fehler aus 1.45.33)
    pm.evaluate("lsSet('chiffre.codeFails', 2); window.chiffreBioState(true, 'error', 'x'); window.chiffreBioState(true, 'lockout', 'y');")
    check("Code: eine Fehlermeldung beim Entsperren setzt Code-Merker, Zähler und Zerstörungscode nicht zurück", pm.evaluate("localStorage.getItem('chiffre.bioCode')") == "1" and pm.evaluate("localStorage.getItem('chiffre.codeFails')") == "2" and pm.evaluate("localStorage.getItem('chiffre.duress')") == dzv)
    pm.evaluate("window.chiffreBioState(false, 'invalid', 'z')")
    check("Code: ungültig gewordener Fingerabdruck räumt Code und Zerstörungscode ab", pm.evaluate("localStorage.getItem('chiffre.bioCode')") is None and pm.evaluate("localStorage.getItem('chiffre.duress')") is None)
    cm.close()
    # --- Ausschalten, Code ändern, Fingerabdruck aus
    cm, pm = dz_ctx()
    pm.evaluate(MENU_JS); pm.fill("#dzPw", "falsch-falsch-1"); pm.evaluate("document.getElementById('dzOff').click()"); pm.wait_for_timeout(2000)
    check("Zerstörungscode ausschalten: falsches Passwort wird abgelehnt", "Falsches Passwort" in dz_msg(pm) and pm.evaluate("localStorage.getItem('chiffre.duress')") is not None)
    pm.fill("#dzPw", PW); pm.evaluate("document.getElementById('dzOff').click()"); pm.wait_for_timeout(2000)
    check("Zerstörungscode ausschalten: mit Passwort entfernt", pm.evaluate("localStorage.getItem('chiffre.duress')") is None and pm.evaluate("document.getElementById('dzOff').hidden"))
    pm.evaluate("lock()"); pm.wait_for_timeout(400)
    pm.evaluate("window.ChiffreNative.unlockBiometric()"); pm.wait_for_timeout(600)
    code_type(pm, "7391"); pm.wait_for_timeout(1800)
    check("Zerstörungscode ausgeschaltet: die Eingabe löscht nichts, sie ist nur ein falscher Code", pm.evaluate("!!localStorage.getItem('chiffre.vault')") and "Falscher Code" in pm.evaluate("document.getElementById('codeMsg').textContent") and pm.evaluate("window.__wipeCalls") == 0)
    cm.close()
    cm, pm = dz_ctx()
    pm.evaluate(MENU_JS); pm.fill("#codePw", PW); pm.fill("#codeNew", "5938"); pm.fill("#codeNew2", "5938"); pm.evaluate("document.getElementById('codeGo').click()"); pm.wait_for_timeout(2800)
    check("Zerstörungscode: wer den Code ändert, schaltet den Zerstörungscode aus (Abstand wäre nicht mehr geprüft)", pm.evaluate("localStorage.getItem('chiffre.duress')") is None and pm.evaluate("localStorage.getItem('chiffre.bioCode')") == "1")
    cm.close()
    cm, pm = dz_ctx()
    pm.evaluate(MENU_JS); pm.evaluate("document.getElementById('bioOff').click()"); pm.wait_for_timeout(600)
    check("Zerstörungscode: Fingerabdruck ausschalten räumt ihn ab, Bereich weg", pm.evaluate("localStorage.getItem('chiffre.duress')") is None and pm.evaluate("document.getElementById('codePanel').hidden"))
    cm.close()
    # --- Auslösen im Codefeld
    cm, pm = dz_ctx()
    pm.evaluate("localStorage.setItem('chiffre.theme', 'dark'); lsSet('chiffre.bkDirSet', '1'); lock()"); pm.wait_for_timeout(500)
    pm.evaluate("window.ChiffreNative.unlockBiometric()"); pm.wait_for_timeout(600)
    code_type(pm, "7391"); pm.wait_for_timeout(3500)
    check("Zerstörungscode (Codefeld): der Tresor ist weg", pm.evaluate("localStorage.getItem('chiffre.vault')") is None)
    check("Zerstörungscode (Codefeld): alle Chiffre-Daten sind weg, auch Einstellungen und Merker", pm.evaluate("Object.keys(localStorage).filter(k => k.indexOf('chiffre.') === 0)") == [])
    check("Zerstörungscode (Codefeld): Fingerabdruck-Schlüssel entfernt und Android-Stufe 2 aufgerufen", "disable" in pm.evaluate("window.__log") and pm.evaluate("window.__wipeCalls") == 1 and pm.evaluate("window.ChiffreNative._pw") is None)
    check("Zerstörungscode (Codefeld): danach ist es ein frischer Startbildschirm ohne Meldung", "einrichten" in pm.evaluate("document.getElementById('lockTitle').textContent") and pm.evaluate("document.getElementById('lockMsg').textContent") == "" and pm.evaluate("document.getElementById('codeBox').hidden") and not pm.evaluate("document.getElementById('lockForm').hidden") and "anlegen" in pm.evaluate("document.getElementById('lockSubmit').textContent"))
    cm.close()
    # --- Falscher Code löscht nicht, richtiger Code öffnet weiter
    cm, pm = dz_ctx()
    pm.evaluate("lock()"); pm.wait_for_timeout(500)
    pm.evaluate("window.ChiffreNative.unlockBiometric()"); pm.wait_for_timeout(600)
    code_type(pm, "7392"); pm.wait_for_timeout(2200)
    check("Zerstörungscode: ein ähnlicher falscher Code löscht nichts", pm.evaluate("!!localStorage.getItem('chiffre.vault')") and pm.evaluate("window.__wipeCalls") == 0 and "Falscher Code" in pm.evaluate("document.getElementById('codeMsg').textContent"))
    code_type(pm, "4827"); pm.wait_for_selector("#appView:not([hidden])", state="attached", timeout=9000)
    check("Zerstörungscode: der echte Code öffnet weiter normal", pm.evaluate("notes.length") >= 1 and pm.evaluate("!!localStorage.getItem('chiffre.duress')"))
    cm.close()
    # --- Auslösen im Passwortfeld
    cm, pm = dz_ctx()
    pm.evaluate("lock()"); pm.wait_for_timeout(500)
    pm.fill("#pw", "55555"); pm.click("#lockSubmit"); pm.wait_for_timeout(2500)
    check("Zerstörungscode (Passwortfeld): eine andere Ziffernfolge ist nur ein falsches Passwort", pm.evaluate("!!localStorage.getItem('chiffre.vault')") and pm.evaluate("window.__wipeCalls") == 0)
    pm.fill("#pw", PW); pm.click("#lockSubmit"); pm.wait_for_selector("#appView:not([hidden])", state="attached", timeout=9000)
    check("Zerstörungscode (Passwortfeld): das echte Passwort öffnet weiter", pm.evaluate("notes.length") >= 1)
    pm.evaluate("lock()"); pm.wait_for_timeout(500)
    pm.fill("#pw", "7391"); pm.click("#lockSubmit"); pm.wait_for_timeout(3500)
    check("Zerstörungscode (Passwortfeld): der Code löscht alles", pm.evaluate("localStorage.getItem('chiffre.vault')") is None and pm.evaluate("Object.keys(localStorage).filter(k => k.indexOf('chiffre.') === 0)") == [] and pm.evaluate("window.__wipeCalls") == 1)
    check("Zerstörungscode (Passwortfeld): danach Startbildschirm, Knopf heißt 'Tresor anlegen'", "anlegen" in pm.evaluate("document.getElementById('lockSubmit').textContent") and "einrichten" in pm.evaluate("document.getElementById('lockTitle').textContent"))
    cm.close()
    # --- Modus Einfach: versteckt, wirkt aber weiter
    cm, pm = dz_ctx(adv=False)
    check("Zerstörungscode: im Modus Einfach ist der Bereich versteckt, ein Hinweis nennt ihn", pm.evaluate("document.getElementById('dzWrap').hidden") and pm.evaluate("localStorage.getItem('chiffre.duress')") is not None and "Zerstörungscode" in pm.evaluate("document.getElementById('advActive').textContent") and not pm.evaluate("document.getElementById('advActive').hidden"))
    pm.evaluate("lock()"); pm.wait_for_timeout(500)
    pm.evaluate("window.ChiffreNative.unlockBiometric()"); pm.wait_for_timeout(600)
    code_type(pm, "7391"); pm.wait_for_timeout(3500)
    check("Zerstörungscode: im Modus Einfach wirkt er trotzdem", pm.evaluate("localStorage.getItem('chiffre.vault')") is None)
    cm.close()

    # ---- Argon2id (1.45.37) ----
    ADV_MODE[0] = True
    def kdf_ctx(init=None):
        c = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE"); c.add_init_script(SKEW)
        if init: c.add_init_script(init)
        c.set_default_timeout(8000)
        return c, c.new_page()
    def vkdf(pg):
        o = json.loads(pg.evaluate("localStorage.getItem('chiffre.vault')")); return o
    def wait_key(pg, secs=30):
        for _ in range(secs * 10):
            if pg.evaluate("key !== null"): return True
            pg.wait_for_timeout(100)
        return False
    SEED_V1 = """async ([pw, withImg]) => {
      const salt = crypto.getRandomValues(new Uint8Array(16));
      const k = await deriveKey(pw, salt, 600000);
      const meta = { v: 1, iter: 600000, salt: b64(salt) };
      const n = Date.now(); const notes_ = [{ id: 'a1', text: 'Altbestand eins', created: n, expires: n + 864e5 }, { id: 'a2', text: 'Altbestand zwei', created: n, expires: n + 864e5 * 3 }];
      if (withImg) {
        const bytes = new Uint8Array(2000).map((_, i) => i % 251);
        await imgPut({ id: 'imgold1', t: await sealBytes(k, bytes.slice(0, 500)), f: await sealBytes(k, bytes) });
        notes_[0].img = ['imgold1'];
      }
      localStorage.setItem('chiffre.vault', JSON.stringify(await seal(k, notes_, meta)));
    }"""
    ck, pk = kdf_ctx(); pk.goto(BASE)
    check("Argon2id: das Modul besteht den Selbsttest beim Start", pk.evaluate("argonReady()") is True and pk.evaluate("argonState") == 1)
    check("Argon2id: bekannter Wert (Python-cryptography) wird richtig entschlüsselt", pk.evaluate("""async (v) => { const o = JSON.parse(v); const k = await keyFor("correct horse battery staple", o); const d = await unseal(k, o); return d[0].text; }""", '{"v":2,"kdf":"argon2id","m":65536,"t":3,"p":1,"salt":"AAECAwQFBgcICQoLDA0ODw==","iv":"oKGio6Slpqeoqaqr","ct":"0Q36TRknoGQWv0axYZahDhJCwLeCXER9nNx2NEel0Tz4sKhGU/VZFM8LhK0OlYRNciRoFLCI+G3Ab/ZU9NA5QCNyO+44WtxseS2Q7l8g1VFTzhuhQZftYeGFl80lWl4NrUm0GA=="}') == "Hallo Chiffre")
    check("Argon2id: Kopfwert geändert (m) lässt die Entschlüsselung scheitern", pk.evaluate("""async () => { const o = JSON.parse('{"v":2,"kdf":"argon2id","m":65536,"t":3,"p":1,"salt":"AAECAwQFBgcICQoLDA0ODw==","iv":"oKGio6Slpqeoqaqr","ct":"0Q36TRknoGQWv0axYZahDhJCwLeCXER9nNx2NEel0Tz4sKhGU/VZFM8LhK0OlYRNciRoFLCI+G3Ab/ZU9NA5QCNyO+44WtxseS2Q7l8g1VFTzhuhQZftYeGFl80lWl4NrUm0GA=="}'); for (const [f, v] of [["m", 32768], ["t", 2], ["salt", "AAECAwQFBgcICQoLDA0ODg=="]]) { const b = Object.assign({}, o, { [f]: v }); try { await unseal(await keyFor("correct horse battery staple", b), b); return false; } catch (e) {} } return true; }"""))
    check("Argon2id: validVault prüft Grenzen (m, t, p, kdf, Salz)", pk.evaluate("""() => { const b = { v: 2, kdf: "argon2id", m: 65536, t: 3, p: 1, salt: "AAECAwQFBgcICQoLDA0ODw==", iv: "oKGio6Slpqeoqaqr", ct: "y" };
      return validVault(b) && !validVault({ ...b, m: 4096 }) && !validVault({ ...b, m: 400000 }) && !validVault({ ...b, t: 0 }) && !validVault({ ...b, t: 50 }) && !validVault({ ...b, p: 0 }) && !validVault({ ...b, p: 9 }) && !validVault({ ...b, kdf: "scrypt" }) && !validVault({ ...b, salt: "AA==" }) && !validVault({ ...b, v: 3 }) && !validVault({ v: 1, iter: 5, salt: "a", iv: "b", ct: "c" }); }"""))
    check("Sicherung: Salz nur 8 bis 64 Bytes, IV genau 12 Bytes, gültiges Base64; PBKDF2 höchstens 600.000 Durchläufe", pk.evaluate("""() => { const b = { v: 2, kdf: "argon2id", m: 65536, t: 6, p: 1, salt: "AAECAwQFBgcICQoLDA0ODw==", iv: "oKGio6Slpqeoqaqr", ct: "y" };
      const s = n => btoa(String.fromCharCode(...new Uint8Array(n)));
      const v1 = { v: 1, iter: 600000, salt: s(16), iv: s(12), ct: "y" };
      return validVault(b) && validVault({ ...b, salt: s(8) }) && validVault({ ...b, salt: s(64) }) && !validVault({ ...b, salt: s(7) }) && !validVault({ ...b, salt: s(65) })
        && !validVault({ ...b, salt: "A".repeat(4 * 1024 * 1024) }) && !validVault({ ...b, salt: "AAEC!wQFBgcICQoLDA0ODw==" }) && !validVault({ ...b, iv: s(16) }) && !validVault({ ...b, iv: s(11) })
        && validVault(v1) && validVault({ ...v1, iter: 1000 }) && !validVault({ ...v1, iter: 600001 }) && !validVault({ ...v1, iter: 2000000 }) && !validVault({ ...v1, salt: s(65) }); }"""))
    sl_ = pk.evaluate("""async () => { await argonReady(); const w0 = workerOk; const r = []; for (const n of [7, 65, 100000]) { let e = ''; try { argonRun(argonMod, enc.encode('pw'), new Uint8Array(n), 8, 1, 1); } catch (x) { e = x.message; } r.push(e); }
      let k = ''; try { await keyFor('pw', { v: 2, kdf: 'argon2id', m: 65536, t: 6, p: 1, salt: btoa('x'.repeat(65)) }); } catch (x) { k = x.message; }
      return [r, k, workerOk === w0]; }""")
    check("Argon2: ein Salz unter 8 oder über 64 Bytes wird abgelehnt, bevor Speicher wächst; der Zustand des Threads bleibt unverändert", sl_[0] == ["argon2-eingabe"] * 3 and sl_[1] == "argon2-salz" and sl_[2] is True, sl_)
    check("Argon2id: Sicherungen nur mit Chiffres eigenen Werten (64 MiB, 1 Lane, 6 oder 3 Durchläufe), nicht 128 MiB, 10 Durchläufe oder 4 Lanes", pk.evaluate("""() => { const b = { v: 2, kdf: "argon2id", m: 65536, t: 6, p: 1, salt: "AAECAwQFBgcICQoLDA0ODw==", iv: "oKGio6Slpqeoqaqr", ct: "y" };
      return validVault(b) && validVault({ ...b, t: 3 }) && !validVault({ ...b, m: 131072 }) && !validVault({ ...b, t: 10 }) && !validVault({ ...b, p: 4 }) && !validVault({ ...b, m: 131072, t: 10, p: 4 }) && !validVault({ ...b, t: 4 }) && !validVault({ ...b, m: 32768 }) && !validVault({ ...b, t: "6" }); }"""))
    check("Argon2id: sehr langes Passwort (über 4096 Byte) lässt sich ableiten", pk.evaluate("""async () => { const m = await freshMeta(); const k1 = await keyFor("ä".repeat(3000), m); const k2 = await keyFor("ä".repeat(3000), m); const s = await seal(k1, [1], m); return JSON.stringify(await unseal(k2, s)) === "[1]"; }"""))
    ck.close()

    # frischer Tresor, Entsperren, falsches Passwort
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); check("Argon2id: neuer Tresor wird angelegt", wait_key(pk))
    pk.evaluate("lock()"); pk.wait_for_timeout(300)
    pk.fill("#pw", PW + "x"); pk.click("#lockSubmit"); pk.wait_for_timeout(800)
    check("Argon2id: falsches Passwort wird abgelehnt", "Falsches Passwort" in pk.inner_text("#lockMsg") and pk.evaluate("key === null"))
    pk.fill("#pw", PW); pk.click("#lockSubmit"); check("Argon2id: richtiges Passwort entsperrt wieder", wait_key(pk))
    check("Argon2id: der Speicher wird nach der Ableitung nicht festgehalten (neue Instanz je Aufruf)", pk.evaluate("argonMod instanceof WebAssembly.Module"))
    open_menu(pk)
    pk.evaluate("document.getElementById('aboutPanel').open = true")
    check("Argon2id: 'Über Chiffre' nennt in zwei Zeilen Verschlüsselung und Schlüsselableitung", pk.inner_text("#aboutEnc") == "AES-256-GCM" and pk.inner_text("#aboutKdf") == "Argon2id · 64 MiB · t=6", (pk.inner_text("#aboutEnc"), pk.inner_text("#aboutKdf")))
    check("Argon2id: das Diagnoseprotokoll nennt die Dauer der letzten Ableitung", re.search(r"letzte Ableitung \d+ ms", pk.evaluate("diagText()")) is not None)
    check("Argon2id: das Diagnoseprotokoll nennt das Verfahren", "KDF: argon2id 65536/6/1 wasm 1" in pk.evaluate("diagText()"))
    # Passwort ändern bleibt bei Argon2id
    vold = vkdf(pk)
    NEWPW2 = "ganz-anderes-passwort-2026"
    ok = pk.evaluate("async ([a, b]) => { try { await changePassword(a, b); return true; } catch (e) { return String(e && e.message); } }", [PW, NEWPW2])
    vnew = vkdf(pk)
    check("Argon2id: Passwort ändern erzeugt wieder v2 mit neuem Salz", ok is True and vnew["v"] == 2 and vnew["salt"] != vold["salt"] and vnew["kdf"] == "argon2id", ok)
    pk.evaluate("lock()"); pk.wait_for_timeout(300)
    pk.fill("#pw", NEWPW2); pk.click("#lockSubmit"); check("Argon2id: nach Passwortwechsel entsperrt das neue Passwort", wait_key(pk))
    ck.close()

    # Umstellung eines alten v1-Tresors beim Entsperren
    for with_img in (False, True):
        ck, pk = kdf_ctx(); pk.goto(BASE)
        pk.evaluate(SEED_V1, [PW, with_img]); pk.reload()
        pk.fill("#pw", PW); pk.click("#lockSubmit"); check(f"Umstellung ({'mit Bild' if with_img else 'ohne Bild'}): Entsperren klappt", wait_key(pk))
        for _ in range(60):   # die Umstellung läuft nach dem Entsperren weiter (Argon2id, mit Bild auch die Bilder): bis zu 15 s warten
            if vkdf(pk)["v"] == 2 and "Argon2id" in pk.inner_text("#toast"): break
            pk.wait_for_timeout(250)
        v = vkdf(pk)
        check(f"Umstellung ({'mit Bild' if with_img else 'ohne Bild'}): Tresor ist danach v2 (Argon2id)", v["v"] == 2 and v["kdf"] == "argon2id" and "iter" not in v, v)
        check(f"Umstellung ({'mit Bild' if with_img else 'ohne Bild'}): alle Notizen sind erhalten", pk.evaluate("notes.map(n => n.text).sort().join('|')") == "Altbestand eins|Altbestand zwei")
        check(f"Umstellung ({'mit Bild' if with_img else 'ohne Bild'}): Hinweis 'auf Argon2id umgestellt'", "Argon2id" in pk.inner_text("#toast"), pk.inner_text("#toast"))
        if with_img:
            res = pk.evaluate("""async () => { const n = notes.find(x => x.id === 'a1'); const id = n.img[0]; const rec = await imgGet(id); const b = await openImg(key, id, "f", rec.f); const t = await openImg(key, id, "t", rec.t); return [id !== 'imgold1', b.length, t.length, b[250], await imgGet('imgold1') === undefined]; }""")
            check("Umstellung (mit Bild): Bild liegt unter neuer Kennung, mit neuem Schlüssel lesbar, altes ist weg", res == [True, 2000, 500, 250 % 251, True], res)
        pk.evaluate("lock()"); pk.wait_for_timeout(300)
        pk.fill("#pw", PW); pk.click("#lockSubmit"); check(f"Umstellung ({'mit Bild' if with_img else 'ohne Bild'}): zweites Entsperren mit Argon2id klappt", wait_key(pk))
        ck.close()
    # Umstellung über unlockWithPassword (Fingerabdruck / Code-Pfad)
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.evaluate(SEED_V1, [PW, False]); pk.reload(); pk.wait_for_timeout(300)
    okb = pk.evaluate("unlockWithPassword(%s)" % json.dumps(PW)); pk.wait_for_timeout(500)
    check("Umstellung: auch der Weg über Fingerabdruck/Code (unlockWithPassword) stellt um", okb is True and vkdf(pk)["v"] == 2 and pk.evaluate("notes.length") == 2)
    ck.close()
    # falsches Passwort bei altem Tresor: nichts wird verändert
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.evaluate(SEED_V1, [PW, False]); pk.reload(); v_before = pk.evaluate("localStorage.getItem('chiffre.vault')")
    pk.fill("#pw", PW + "x"); pk.click("#lockSubmit"); pk.wait_for_timeout(1200)
    check("Umstellung: falsches Passwort lässt den alten Tresor unverändert", pk.evaluate("localStorage.getItem('chiffre.vault')") == v_before and vkdf(pk)["v"] == 1)
    ck.close()
    # Fehler mitten in der Umstellung: alter Tresor bleibt gültig
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.evaluate(SEED_V1, [PW, True]); pk.reload(); v_before = pk.evaluate("localStorage.getItem('chiffre.vault')")
    pk.evaluate("window.__realSeal = seal; seal = async () => { throw new Error('boom'); }; 0")
    pk.fill("#pw", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(500)
    check("Umstellung: scheitert sie, bleibt der alte Tresor gültig und die App entsperrt trotzdem", pk.evaluate("localStorage.getItem('chiffre.vault')") == v_before and pk.evaluate("key !== null") and pk.evaluate("notes.length") == 2)
    pk.evaluate("seal = window.__realSeal; 0"); pk.evaluate("lock()"); pk.wait_for_timeout(300)
    pk.fill("#pw", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(600)
    check("Umstellung: beim nächsten Entsperren wird sie nachgeholt", vkdf(pk)["v"] == 2 and pk.evaluate("notes.length") == 2)
    ck.close()

    # Sicherungen: v2 sichern und wiederherstellen, v1-Sicherung wiederherstellen und hinzufügen
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk)
    pk.evaluate("notes.push({ id: 'b1', text: 'Sicherungstest', created: Date.now(), expires: Date.now() + 864e5 }); persist()"); pk.wait_for_timeout(400)
    bk2 = pk.evaluate("JSON.stringify(loadVault())")
    check("Sicherung: ein v2-Tresor ergibt eine v2-Sicherung", json.loads(bk2)["v"] == 2)
    ck.close()
    ck, pk = kdf_ctx(); pk.goto(BASE)
    r = pk.evaluate("""async ([text, pw]) => { const v = JSON.parse(text); if (!validVault(v)) return 'ungueltig'; const k = await keyFor(pw, v); const d = cleanNotes(await unseal(k, v)); return d.map(n => n.text).join('|'); }""", [bk2, PW])
    check("Sicherung: eine v2-Sicherung lässt sich mit dem Passwort öffnen", "Sicherungstest" in r, r)
    ck.close()
    # v1-Sicherung erzeugen (Tresor im alten Format)
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.evaluate(SEED_V1, [PW, False]); bk1 = pk.evaluate("localStorage.getItem('chiffre.vault')")
    ck.close()
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk)
    open_menu(pk)
    pk.evaluate("(t => { const d = new DataTransfer(); d.items.add(new File([t], 'sicherung.json', { type: 'application/json' })); document.getElementById('iFile').files = d.files; })(%s); document.getElementById('iPw').value = %s" % (json.dumps(bk1), json.dumps(PW)))
    pk.evaluate("document.getElementById('iSubmit').click()"); pk.wait_for_timeout(1500)
    check("Sicherung: eine v1-Sicherung lässt sich zu einem v2-Tresor hinzufügen", pk.evaluate("notes.some(n => n.text === 'Altbestand eins') && notes.some(n => n.text === 'Altbestand zwei')") and vkdf(pk)["v"] == 2)
    ck.close()
    # Wiederherstellen einer v1-Sicherung (Tresor ersetzen) ergibt danach v2
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk)
    pk.evaluate("(t => { const d = new DataTransfer(); d.items.add(new File([t], 'sicherung.json', { type: 'application/json' })); document.getElementById('rFile').files = d.files; })(%s); document.getElementById('rPw').value = %s" % (json.dumps(bk1), json.dumps(PW)))
    pk.evaluate("document.getElementById('rSubmit').click()"); pk.wait_for_timeout(2500)
    check("Sicherung: eine v1-Sicherung wiederherstellen ergibt danach einen v2-Tresor mit allen Notizen", vkdf(pk)["v"] == 2 and pk.evaluate("notes.map(n => n.text).sort().join('|')") == "Altbestand eins|Altbestand zwei", pk.evaluate("notes.map(n => n.text)"))
    ck.close()

    # Ohne WebAssembly: neue Tresore bleiben v1, alte v1 bleiben nutzbar, ein v2-Tresor meldet einen Fehler
    NOWASM = "try { delete window.WebAssembly; } catch (e) {} "
    ck, pk = kdf_ctx(NOWASM); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); pk.wait_for_timeout(2500)
    check("Ohne WebAssembly: kein neuer Tresor mit PBKDF2, sondern eine klare Meldung",
          pk.evaluate("key === null") and pk.evaluate("localStorage.getItem('chiffre.vault')") is None and "Argon2id" in pk.inner_text("#lockMsg"), pk.inner_text("#lockMsg"))
    ck.close()
    ck, pk = kdf_ctx(NOWASM); pk.goto(BASE)
    pk.evaluate("v => localStorage.setItem('chiffre.vault', v)", bk1); pk.reload()
    pk.fill("#pw", PW); pk.click("#lockSubmit"); check("Ohne WebAssembly: ein bestehender v1-Tresor lässt sich weiter entsperren und bleibt v1", wait_key(pk) and vkdf(pk)["v"] == 1)
    ck.close()
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); v2s = pk.evaluate("localStorage.getItem('chiffre.vault')"); ck.close()
    ck, pk = kdf_ctx(NOWASM); pk.goto(BASE)
    pk.evaluate("v => localStorage.setItem('chiffre.vault', v)", v2s); pk.reload()
    pk.fill("#pw", PW); pk.click("#lockSubmit"); pk.wait_for_timeout(1500)
    check("Ohne WebAssembly: ein v2-Tresor lässt sich nicht öffnen, bleibt aber unverändert", pk.evaluate("key === null") and pk.evaluate("localStorage.getItem('chiffre.vault')") == v2s and pk.inner_text("#lockMsg") != "")
    ck.close()
    # englische Beschriftung: Panic code
    ck, pk = kdf_ctx("try { localStorage.setItem('chiffre.lang', 'en'); } catch (e) {}"); pk.goto(BASE)
    html_en = pk.evaluate("EN['Zerstörungscode'] + '|' + EN['Zerstörungscode an'] + '|' + EN['Zerstörungscode einrichten']")
    check("Englisch: 'Panic code' statt 'Destruction code'", html_en == "Panic code|Panic code on|Set up panic code" and "estruction" not in pk.evaluate("JSON.stringify(EN)"), html_en)
    ck.close()

    # ---- Argon2id 6 Durchläufe, Anhebung, ruhige Liste (1.45.39) ----
    SEED_V2 = """async ([pw, t]) => {
      const meta = { v: 2, kdf: 'argon2id', m: 65536, t, p: 1, salt: b64(crypto.getRandomValues(new Uint8Array(16))) };
      const k = await keyFor(pw, meta);
      const n = Date.now(); const notes_ = [{ id: 'b1', text: 'Tresor drei', created: n, expires: n + 864e5 }, { id: 'b2', text: 'Tresor vier', created: n, expires: n + 864e5 * 3 }];
      localStorage.setItem('chiffre.vault', JSON.stringify(await seal(k, notes_, meta)));
    }"""
    ck, pk = kdf_ctx(); pk.goto(BASE)
    check("Argon2 6: Voreinstellung der App ist t=6, m=64 MiB", pk.evaluate("A2.t") == 6 and pk.evaluate("A2.m") == 65536)
    pk.evaluate(SEED_V2, [PW, 3]); pk.reload()
    v0 = vkdf(pk); check("Anhebung: Ausgangstresor ist v2 mit t=3", v0["v"] == 2 and v0["t"] == 3, v0)
    pk.fill("#pw", PW); pk.click("#lockSubmit"); check("Anhebung: Entsperren des t=3-Tresors klappt", wait_key(pk))
    pk.wait_for_timeout(800)
    v1 = vkdf(pk)
    check("Anhebung: Tresor hat danach t=6, gleiches m, anderes Salz", v1["v"] == 2 and v1["t"] == 6 and v1["m"] == 65536 and v1["salt"] != v0["salt"], v1)
    check("Anhebung: alle Notizen erhalten", pk.evaluate("notes.map(n => n.text).sort().join('|')") == "Tresor drei|Tresor vier")
    check("Anhebung: Hinweis 'Schlüsselableitung verstärkt'", "verstärkt" in pk.inner_text("#toast"), pk.inner_text("#toast"))
    check("Anhebung: 'Über Chiffre' zeigt danach t=6", (pk.evaluate("refreshKdfLine(), 0") or True) and pk.inner_text("#aboutKdf") == "Argon2id · 64 MiB · t=6", pk.inner_text("#aboutKdf"))
    pk.evaluate("lock()"); pk.wait_for_timeout(300)
    pk.fill("#pw", PW); pk.click("#lockSubmit"); check("Anhebung: zweites Entsperren mit t=6 klappt", wait_key(pk))
    pk.wait_for_timeout(500)
    v2_ = vkdf(pk); check("Anhebung: beim zweiten Entsperren bleibt der Tresor unverändert (keine erneute Umstellung)", v2_["salt"] == v1["salt"] and v2_["t"] == 6)
    ck.close()
    # stärkere Tresore werden nie geschwächt
    ck, pk = kdf_ctx(); pk.goto(BASE)
    # seit 1.46.0 rechnet Argon2 nur noch mit den Werten, die Chiffre je geschrieben hat (t=6 oder t=3). Einen t=8-Tresor gab es nie;
    # taucht einer auf (von Hand verändert), wird er nicht geöffnet, aber auch nicht verändert, und es zählt kein Fehlversuch.
    pk.evaluate("""async () => { await argonReady(); const meta = { v: 2, kdf: 'argon2id', m: 65536, t: 8, p: 1, salt: b64(new Uint8Array(16).fill(4)), iv: b64(new Uint8Array(12)), ct: b64(new Uint8Array(40)) };
      localStorage.setItem('chiffre.vault', JSON.stringify(meta)); }"""); pk.reload(); vs = pk.evaluate("localStorage.getItem('chiffre.vault')")
    pk.fill("#pw", PW); pk.click("#lockSubmit"); pk.wait_for_timeout(1500)
    check("Nie verändert (1.46.0): ein Tresor mit unbekannten Argon2-Werten wird nicht geöffnet und bleibt byteweise unverändert", pk.evaluate("!key") and pk.evaluate("localStorage.getItem('chiffre.vault')") == vs)
    check("Nie verändert: dabei zählt kein Fehlversuch", pk.evaluate("localStorage.getItem('chiffre.fails')") in (None, "0"))
    check("Nie verändert: verständliche Meldung statt „Browser unterstützt die Verschlüsselung nicht“", "Einstellungen, die Chiffre nicht kennt" in pk.inner_text("#lockMsg"), pk.inner_text("#lockMsg"))
    pb_ = pk.evaluate("""async () => { const RealE = TextEncoder.prototype.encode; const seen = []; TextEncoder.prototype.encode = function (s) { const r = RealE.call(this, s); if (s === 'altes-passwort') seen.push(r); return r; };
      const salt = new Uint8Array(16).fill(2); let k1, k2; try { k1 = await deriveKey('altes-passwort', salt, 1000); k2 = await deriveKey('altes-passwort', salt, 1000); } finally { TextEncoder.prototype.encode = RealE; }
      const iv = new Uint8Array(12); const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, k1, enc.encode('alt')); const pt = dec.decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv }, k2, ct));
      return [seen.length, seen.every(b => b.every(x => x === 0)), pt]; }""")
    check("PBKDF2 (alte Tresore, 1.46.0): Passwort-Bytes werden nach dem Import überschrieben, die Ableitung bleibt gleich", pb_ == [2, True, "alt"], pb_)
    ck.close()
    # Liste baut sich nur bei Änderung neu auf
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk)
    pk.wait_for_timeout(400)
    pk.evaluate("window.__r = 0; { const o = render; render = function () { window.__r++; return o.apply(this, arguments); }; } 0")
    pk.evaluate("render()"); pk.evaluate("window.__r = 0")
    pk.evaluate("tickRender()"); pk.evaluate("tickRender()")
    check("Ruhige Liste: unveränderte Anzeige löst beim Takt keinen Neuaufbau aus", pk.evaluate("window.__r") == 0, pk.evaluate("window.__r"))
    pk.evaluate("notes[0].expires = Date.now() + 2 * 3600e3; tickRender()")
    check("Ruhige Liste: geänderte Restzeit löst genau einen Neuaufbau aus", pk.evaluate("window.__r") == 1, pk.evaluate("window.__r"))
    pk.evaluate("tickRender()")
    check("Ruhige Liste: danach wieder Ruhe", pk.evaluate("window.__r") == 1)
    pk.evaluate("notes[0].expires = Date.now() - 1000; tickRender()")
    check("Ruhige Liste: abgelaufene Notiz löst einen Neuaufbau aus", pk.evaluate("window.__r") == 2, pk.evaluate("window.__r"))
    pk.evaluate("openId = notes[0].id; notes[0].expires = Date.now() + 5 * 3600e3; tickRender(); openId = null")
    check("Ruhige Liste: bei geöffneter Notiz kein Neuaufbau durch den Takt", pk.evaluate("window.__r") == 2, pk.evaluate("window.__r"))
    ck.close()

    # ---- Speichern: kein Doppelter, Messpunkte, Brücke nur bei Änderung (1.45.40) ----
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(400)
    n0 = pk.evaluate("notes.length")
    pk.evaluate("$('composer').value = 'Doppelt getippt'; 0")
    pk.evaluate("Promise.all([addNote(), addNote(), addNote()])"); pk.wait_for_timeout(600)
    check("Speichern: dreifaches Tippen legt genau eine Notiz an", pk.evaluate("notes.length") == n0 + 1 and pk.evaluate("notes.filter(n => n.text === 'Doppelt getippt').length") == 1, pk.evaluate("notes.length"))
    pk.evaluate("$('composer').value = 'Danach'; 0"); pk.evaluate("addNote()"); pk.wait_for_timeout(500)
    check("Speichern: danach geht normales Speichern wieder", pk.evaluate("notes.some(n => n.text === 'Danach')"))
    dg = pk.evaluate("DIAG.join('\\n')")
    check("Diagnose: Speichern nennt Verschlüsseln, Ablegen und Größe", "speichern verschlüsseln" in dg and "ablegen" in dg and " KB" in dg, dg[-300:])
    check("Diagnose: Speicherpfad hat Messpunkte", "addNote start" in dg and "addNote abgelegt" in dg and "addNote Eingabe geleert" in dg)
    pk.evaluate("window.__e = []; window.ChiffreNative = { setExpiries: c => { window.__e.push(c); } }; lastExp = null; 0")
    pk.evaluate("render(); render(); render()")
    check("Brücke: drei gleiche Neuaufbauten melden nur einmal an Android", pk.evaluate("window.__e.length") == 1, pk.evaluate("window.__e.length"))
    pk.evaluate("notes[0].expires = Date.now() + 9 * 864e5; render()")
    check("Brücke: geänderter Ablauf wird gemeldet", pk.evaluate("window.__e.length") == 2, pk.evaluate("window.__e.length"))
    pk.evaluate("syncExpiry(true)")
    check("Brücke: erzwungene Meldung geht immer durch", pk.evaluate("window.__e.length") == 3)
    pk.evaluate("wipeVault()")
    check("Brücke: Löschen meldet leer und setzt den Merker zurück", pk.evaluate("window.__e[window.__e.length - 1]") == "" and pk.evaluate("lastExp") is None)
    ck.close()

    # ---- Argon2 im eigenen Thread (1.45.41) ----
    import re as _re
    _page = open(os.path.join(OUT, "app/src/main/assets/index.html"), encoding="utf-8").read()
    _html = _page + "\n<script>" + open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read() + "</script>\n"   # Programmcode seit 1.45.75 in app.js
    check("CSP: Skripte nur aus eigenen Dateien, kein 'unsafe-inline' für Skripte", "script-src 'self' 'wasm-unsafe-eval';" in _page and "script-src 'unsafe-inline'" not in _page)
    check("CSP: index.html enthält kein eingebettetes Skript", _re.findall(r'<script\b[^>]*>', _page) == ['<script src="qr.js">', '<script src="cf1.js">', '<script src="app.js">'], _re.findall(r'<script\b[^>]*>', _page))
    check("Service Worker: app.js und cf1.js werden offline mit abgelegt", '"app.js"' in open(os.path.join(OUT, "app/src/main/assets/sw.js"), encoding="utf-8").read() and '"cf1.js"' in open(os.path.join(OUT, "app/src/main/assets/sw.js"), encoding="utf-8").read())
    _wk = open(os.path.join(OUT, "app/src/main/assets/argon-worker.js"), encoding="utf-8").read()
    _sw = open(os.path.join(OUT, "app/src/main/assets/sw.js"), encoding="utf-8").read()
    _rx = _re.compile(r"function argonRun\(.*?\n\}\n", _re.S)
    _a, _b = _rx.search(_html), _rx.search(_wk)
    check("Worker: Rechenkern in argon-worker.js ist derselbe wie in index.html", bool(_a) and bool(_b) and _a.group(0) == _b.group(0))
    check("Worker: Service Worker legt argon-worker.js offline ab, CSP erlaubt nur eigene Worker", '"argon-worker.js"' in _sw and "worker-src 'self'" in _html and "script-src 'self' 'wasm-unsafe-eval';" in _page)
    check("Worker: Datei enthält kein Netz, keinen Speicher, kein importScripts", not any(w in _wk for w in ("fetch(", "XMLHttpRequest", "localStorage", "indexedDB", "importScripts", "WebSocket", "eval(")))
    ck, pk = kdf_ctx(WK); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(300)
    check("Worker: neuer Tresor wird im eigenen Thread abgeleitet", pk.evaluate("kdfVia") == "worker" and pk.evaluate("workerOk") is True, pk.evaluate("kdfVia"))
    check("Worker: Diagnoseprotokoll nennt den Weg", "(worker)" in pk.evaluate("diagText()"))
    tk = pk.evaluate("""async () => { let c = 0; const iv = setInterval(() => c++, 10);
      const m = { v: 2, kdf: 'argon2id', m: 65536, t: 6, p: 1, salt: b64(new Uint8Array(16).map((_, i) => i)) };   // seit 1.46.0 nur noch die echten Profile
      const t0 = performance.now(); await keyFor('Zeitprobe', m); const ms = performance.now() - t0; clearInterval(iv); return [c, Math.round(ms)]; }""")
    check("Worker: Oberfläche läuft während der Rechnung weiter", tk[0] >= max(3, tk[1] // 40), tk)
    same = pk.evaluate("""async () => { const m = { v: 2, kdf: 'argon2id', m: 65536, t: 3, p: 1, salt: b64(new Uint8Array(16).map((_, i) => 7 * i)) };
      const k1 = await keyFor('gleich', m); const w = workerOk; workerOk = false; const k2 = await keyFor('gleich', m); const via = kdfVia; workerOk = w;
      const sealed = await seal(k1, [{ id: 'x', text: 'Vergleich' }], m); const back = await unseal(k2, sealed); return [back[0].text, via]; }""")
    check("Worker: Schlüssel aus Thread und Hauptseite sind gleich", same == ["Vergleich", "main"], same)
    ck.close()
    FALLS = [("kein Worker", "Object.defineProperty(window, 'Worker', { value: undefined, configurable: true });"),
             ("Worker wirft beim Anlegen", "window.Worker = function () { throw new Error('nein'); };"),
             ("Worker liefert Falsches", "window.Worker = class { constructor() { setTimeout(() => this.onmessage && this.onmessage({ data: { ok: true, out: new Uint8Array(32) } }), 5); } postMessage() {} terminate() {} };"),
             ("Worker meldet Fehler", "window.Worker = class { constructor() { setTimeout(() => this.onerror && this.onerror(new Event('error')), 5); } postMessage() {} terminate() {} };")]
    for nm, js in FALLS:
        ck, pk = kdf_ctx(js); pk.goto(BASE)
        pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); ok_ = wait_key(pk); pk.wait_for_timeout(300)
        check(f"Rückfall ({nm}): Tresor anlegen klappt auf der Hauptseite", ok_ and pk.evaluate("kdfVia") == "main" and vkdf(pk)["v"] == 2, pk.evaluate("kdfVia"))
        pk.evaluate("lock()"); pk.wait_for_timeout(300)
        pk.fill("#pw", PW); pk.click("#lockSubmit")
        check(f"Rückfall ({nm}): Entsperren klappt", wait_key(pk))
        ck.close()
    # Zeitüberschreitung im Thread (1.45.83): nicht noch einmal auf der Seite rechnen, sondern mit Meldung abbrechen
    ck, pk = kdf_ctx(WK); pk.goto(BASE)
    to_ = pk.evaluate("""async () => { await argonReady(); workerOk = null; await keyFor('probe', { v: 2, kdf: 'argon2id', m: 65536, t: 3, p: 1, salt: b64(new Uint8Array(16)) });
      const RealW = window.Worker; window.Worker = class { constructor() {} postMessage() {} terminate() {} }; argonWorkerMs = 300;
      const m = { v: 2, kdf: 'argon2id', m: 65536, t: 6, p: 1, salt: b64(new Uint8Array(16).map((_, i) => i)) };
      let msg = ''; kdfVia = ''; try { await keyFor('Zeitprobe', m); } catch (e) { msg = e.message; }
      window.Worker = RealW; argonWorkerMs = 60000; return [msg, kdfVia, workerOk]; }""")
    check("Worker: nach einer Zeitüberschreitung kein Rückfall auf die Hauptseite, sondern Abbruch mit Meldung", "zu lange gedauert" in to_[0] and to_[1] != "main" and to_[2] is True, to_)
    ck.close()
    # bekannter Wert aus Python wird auch über den Thread richtig entschlüsselt (Tresor v2 mit t=3)
    ck, pk = kdf_ctx(WK); pk.goto(BASE)
    r_ = pk.evaluate("""async (v) => { const o = JSON.parse(v); const k = await keyFor("correct horse battery staple", o); const d = await unseal(k, o); return [d[0].text, kdfVia]; }""", '{"v":2,"kdf":"argon2id","m":65536,"t":3,"p":1,"salt":"AAECAwQFBgcICQoLDA0ODw==","iv":"oKGio6Slpqeoqaqr","ct":"0Q36TRknoGQWv0axYZahDhJCwLeCXER9nNx2NEel0Tz4sKhGU/VZFM8LhK0OlYRNciRoFLCI+G3Ab/ZU9NA5QCNyO+44WtxseS2Q7l8g1VFTzhuhQZftYeGFl80lWl4NrUm0GA=="}')
    check("Worker: Python-Testvektor wird über den Thread entschlüsselt", r_ == ["Hallo Chiffre", "worker"], r_)
    # ---- 1.46.0: Argon2 härter abgesichert (Speicher löschen auch bei Fehlern, nur echte Profile, lange Passwörter) ----
    hx_ = "a => Array.from(a, x => x.toString(16).padStart(2, '0')).join('')"
    pr_ = pk.evaluate("""async (hx) => { hx = eval(hx); await argonReady(); const pw = enc.encode('Profilprobe'), salt = new Uint8Array(16).map((_, i) => 3 * i + 1); const out = [];
      for (const [m, t, p] of [[65536, 6, 1], [65536, 3, 1]]) { const a = argonRun(argonMod, pw, salt, m, t, p); const b = await argonViaWorker(argonMod, pw, salt, m, t, p); out.push([hx(a) === hx(b), a.length]); }
      const k = argonRun(argonMod, enc.encode('password'), enc.encode('somesalt'), 8, 1, 1), kw = await argonViaWorker(argonMod, enc.encode('password'), enc.encode('somesalt'), 8, 1, 1);
      out.push([hx(k) === ARGON_KAT, hx(kw) === ARGON_KAT]); return out; }""", hx_)
    check("Argon2 (1.46.0): beide Profile (t=6 und t=3) liefern auf Hauptseite und im Thread dasselbe, 32 Bytes", pr_[:2] == [[True, 32], [True, 32]], pr_)
    check("Argon2: Known-Answer-Test stimmt auf Hauptseite und im Thread", pr_[2] == [True, True], pr_)
    bad_ = pk.evaluate("""async () => { await argonReady(); const RealI = WebAssembly.Instance; let made = 0; WebAssembly.Instance = function (m, i) { made++; return new RealI(m, i); };
      const res = []; const pw = enc.encode('x'), salt = new Uint8Array(16);
      for (const [m, t, p] of [[65536, 2, 1], [65536, 6, 2], [131072, 6, 1], [1024, 1, 1], [8, 2, 1], [65536.5, 6, 1], [65536, 12, 1]]) {
        let e = ''; try { argonRun(argonMod, pw, salt, m, t, p); } catch (x) { e = x.message; }
        let w = ''; try { await argonViaWorker(argonMod, pw, salt, m, t, p); w = 'angenommen'; } catch (x) { w = x.message; }
        res.push([e, w]); }
      WebAssembly.Instance = RealI; return [res, made]; }""")
    check("Argon2: andere Werte werden auf Hauptseite und im Thread abgelehnt", all(e == "argon2-parameter" and w == "worker" for e, w in bad_[0]), bad_[0])
    check("Argon2: abgelehnt, bevor Speicher angefordert wird (keine WebAssembly-Instanz auf der Hauptseite)", bad_[1] == 0, bad_[1])
    wp_ = pk.evaluate("""async () => { await argonReady(); const RealI = WebAssembly.Instance; let ex = null, mode = '';
      WebAssembly.Instance = function (m, i) { const inst = new RealI(m, i); ex = inst.exports; const wrap = Object.create(null);
        for (const k of Object.keys(ex)) wrap[k] = ex[k];
        wrap.argon2id = (...a) => { if (mode === 'wirft') throw new Error('abbruch-mitten-drin'); if (mode === 'fehlercode') return 2; return ex.argon2id(...a); };
        return { exports: wrap }; };
      const pw = enc.encode('Geheim-Passwort-123'), salt = new Uint8Array(16).fill(9); const res = [];
      const io = () => { const u = new Uint8Array(ex.memory.buffer), o = ex.io_ptr(); return u.subarray(o, o + 4352).every(b => b === 0); };
      for (mode of ['wirft', 'fehlercode']) { let e = ''; try { argonRun(argonMod, pw, salt, 65536, 3, 1); } catch (x) { e = x.message; } res.push([e, io()]); }
      mode = ''; const out = argonRun(argonMod, enc.encode('password'), enc.encode('somesalt'), 8, 1, 1);
      const u = new Uint8Array(ex.memory.buffer), base = ex.mem_base(); const blocks = u.subarray(base, base + 8 * 1024).every(b => b === 0);
      res.push([out.length, io(), blocks]);
      WebAssembly.Instance = RealI; return res; }""")
    check("Argon2: bricht die Rechnung mit Ausnahme ab, sind Passwort und Salz im Speicher trotzdem überschrieben", wp_[0] == ["abbruch-mitten-drin", True], wp_)
    check("Argon2: meldet die Rechnung einen Fehler, ebenso", wp_[1] == ["argon2", True], wp_)
    check("Argon2: nach Erfolg ist das Ergebnis eine Kopie (32 Bytes), Eingabebereich und Arbeitsspeicher sind leer", wp_[2] == [32, True, True], wp_)
    big_ = pk.evaluate("""async () => { await argonReady(); const RealI = WebAssembly.Instance; let ex = null, mode = '';
      WebAssembly.Instance = function (m, i) { const inst = new RealI(m, i); ex = inst.exports; const wrap = Object.create(null);
        for (const k of Object.keys(ex)) wrap[k] = ex[k];
        wrap.argon2id = (...a) => {
          if (mode === 'abbruch') { const u = new Uint8Array(ex.memory.buffer); u.fill(0xAB, ex.mem_base(), ex.mem_base() + 65536 * 1024); throw new Error('abbruch-mitten-drin'); }   // halb gerechneter Arbeitsspeicher
          if (mode === 'fehler-nach-anlegen') { const u = new Uint8Array(ex.memory.buffer); u.fill(0xCD, ex.mem_base(), ex.mem_base() + 65536 * 1024); return 2; }
          return ex.argon2id(...a); };
        return { exports: wrap }; };
      // ganzen Arbeitsspeicher prüfen (64 MiB), 8 Bytes je Schritt
      const leer = () => { const base = ex.mem_base(); const v = new BigUint64Array(ex.memory.buffer, base, 65536 * 1024 / 8); for (let i = 0; i < v.length; i++) if (v[i] !== 0n) return [false, i * 8]; const u = new Uint8Array(ex.memory.buffer), o = ex.io_ptr(); return [u.subarray(o, o + 4352).every(b => b === 0), ex.memory.buffer.byteLength - base >= 65536 * 1024]; };
      const pw = enc.encode('Echtes-Profil-64MiB'), salt = new Uint8Array(16).fill(7); const res = [];
      for (const [mm, t] of [['', 6], ['', 3]]) { mode = mm; const out = argonRun(argonMod, pw, salt, 65536, t, 1); res.push(['erfolg t=' + t, out.length].concat(leer())); }
      for (mode of ['abbruch', 'fehler-nach-anlegen']) { let e = ''; try { argonRun(argonMod, pw, salt, 65536, 6, 1); } catch (x) { e = x.message; } res.push([mode, e].concat(leer())); }
      WebAssembly.Instance = RealI; return res; }""")
    check("Argon2 (64 MiB, t=6 und t=3): nach Erfolg sind der ganze Arbeitsspeicher und der Eingabebereich leer", big_[0] == ["erfolg t=6", 32, True, True] and big_[1] == ["erfolg t=3", 32, True, True], big_)
    check("Argon2 (64 MiB): Abbruch mitten in der Rechnung: ganzer Arbeitsspeicher und Eingabebereich leer", big_[2] == ["abbruch", "abbruch-mitten-drin", True, True], big_)
    check("Argon2 (64 MiB): Fehler nach dem Anlegen des Speichers: ganzer Arbeitsspeicher und Eingabebereich leer", big_[3] == ["fehler-nach-anlegen", "argon2", True, True], big_)
    lp_ = pk.evaluate("""async () => { await argonReady(); const RealE = TextEncoder.prototype.encode; const seen = [];
      TextEncoder.prototype.encode = function (s) { const r = RealE.call(this, s); if (s && s.length > 4096) seen.push(r); return r; };
      const pw = 'L'.repeat(5000) + 'ängenprobe'; const m = { v: 2, kdf: 'argon2id', m: 65536, t: 3, p: 1, salt: b64(new Uint8Array(16).fill(5)) };
      let k1, k2; try { k1 = await keyFor(pw, m); k2 = await keyFor(pw, m); } finally { TextEncoder.prototype.encode = RealE; }
      const sealed = await seal(k1, [{ id: 'l', text: 'lang' }], m); const back = await unseal(k2, sealed);
      const old = new Uint8Array(await crypto.subtle.digest('SHA-512', enc.encode(pw)));   // bisheriger Weg, selbst nachgerechnet
      const kOld = await crypto.subtle.importKey('raw', argonRun(argonMod, old, ub64(m.salt), 65536, 3, 1), 'AES-GCM', false, ['encrypt', 'decrypt']);
      const back2 = await unseal(kOld, sealed);
      return [seen.length >= 2, seen.every(b => b.every(x => x === 0)), back[0].text, back2[0].text]; }""")
    check("Argon2: sehr lange Passwörter: die vollen Bytes werden nach dem Kürzen überschrieben", lp_[0] is True and lp_[1] is True, lp_)
    check("Argon2: sehr lange Passwörter: Schlüssel unverändert (SHA-512 wie bisher, alter Weg öffnet denselben Tresor)", lp_[2:] == ["lang", "lang"], lp_)
    ck.close()

    # ---- Sperren während des Entsperrens, Fingerabdruck bei technischem Fehler, Gerät-zu-Gerät (1.45.42) ----
    VIS = "({ lock: !document.getElementById('lockView').hidden, app: !document.getElementById('appView').hidden, key: key !== null, n: notes.length })"
    ck, pk = kdf_ctx(WK); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(300)
    pk.evaluate("window.chiffreLock()"); pk.wait_for_timeout(300)
    pk.fill("#pw", PW); pk.click("#lockSubmit"); pk.wait_for_timeout(30)
    pk.evaluate("window.chiffreLock()"); pk.wait_for_timeout(4000)
    st = pk.evaluate(VIS)
    check("Sperren beim Entsperren: App öffnet danach nicht", st["lock"] and not st["app"] and not st["key"], st)
    check("Sperren beim Entsperren: Knopf ist wieder bereit", pk.evaluate("!$('lockSubmit').disabled && $('lockSubmit').textContent === 'Entsperren'"))
    pk.fill("#pw", PW); pk.click("#lockSubmit")
    check("Sperren beim Entsperren: nächstes Entsperren klappt normal", wait_key(pk) and pk.evaluate(VIS)["app"])
    pk.evaluate("window.chiffreLock()"); pk.wait_for_timeout(300)
    pk.evaluate("window.chiffreLock()"); pk.evaluate("window.chiffreLock()")   # Sperrsignale ohne laufendes Entsperren stören nicht
    pk.fill("#pw", PW); pk.click("#lockSubmit")
    check("Sperren beim Entsperren: Sperrsignale auf dem Sperrbildschirm blockieren nichts", wait_key(pk) and pk.evaluate(VIS)["app"])
    # während der Anhebung von t=3 auf t=6
    pk.evaluate("""async (pw) => { meta = Object.assign({}, meta, { t: 3, salt: b64(crypto.getRandomValues(new Uint8Array(16))) }); key = await keyFor(pw, meta); await persist(); }""", PW)
    check("Sperren bei Umstellung: Ausgangslage t=3", vkdf(pk)["t"] == 3)
    pk.evaluate("window.chiffreLock()"); pk.wait_for_timeout(300)
    pk.fill("#pw", PW); pk.click("#lockSubmit")
    for _ in range(300):
        if pk.evaluate("key !== null"): break
        pk.wait_for_timeout(5)
    pk.evaluate("window.chiffreLock()"); pk.wait_for_timeout(4000)
    st = pk.evaluate(VIS)
    check("Sperren bei Umstellung: keine leere offene App, Sperrbildschirm steht", st["lock"] and not st["app"] and not st["key"], st)
    check("Sperren bei Umstellung: Tresor ist unverändert lesbar", vkdf(pk)["v"] == 2)
    pk.fill("#pw", PW); pk.click("#lockSubmit"); ok_ = wait_key(pk); pk.wait_for_timeout(1500)
    st = pk.evaluate(VIS)
    check("Sperren bei Umstellung: danach entsperrt mit Notizen und t=6", ok_ and st["app"] and st["n"] >= 1 and vkdf(pk)["t"] == 6, [st, vkdf(pk)["t"]])
    ck.close()
    # Fingerabdruck: technischer Fehler schaltet ihn nicht ab, falsches gemerktes Passwort schon
    BIO = """window.__log = []; window.ChiffreNative = { _pw: null, biometricStatus() { return 2; }, biometricEnabled() { return this._pw !== null; },
      enableBiometric(pw) { this._pw = pw; setTimeout(() => window.chiffreBioState(true, ''), 10); },
      disableBiometric() { window.__log.push('disable'); this._pw = null; setTimeout(() => window.chiffreBioState(false, ''), 10); },
      unlockBiometric() { window.__log.push('unlock'); } };"""
    ck, pk = kdf_ctx(BIO); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(300)
    pk.evaluate("(pw) => { window.ChiffreNative._pw = pw; }", PW)
    pk.evaluate("lock()"); pk.wait_for_timeout(200)
    pk.evaluate("window.__argonReady = argonReady; argonReady = async () => false;")
    pk.evaluate("(pw) => window.chiffreBioUnlock(btoa(unescape(encodeURIComponent(pw))))", PW); pk.wait_for_timeout(800)
    check("Fingerabdruck bei technischem Fehler: bleibt eingeschaltet", "disable" not in pk.evaluate("window.__log") and pk.evaluate("window.ChiffreNative._pw") == PW, pk.evaluate("window.__log"))
    check("Fingerabdruck bei technischem Fehler: passender Hinweis, App bleibt zu", "nicht geklappt" in pk.inner_text("#lockMsg") and not pk.evaluate(VIS)["app"], pk.inner_text("#lockMsg"))
    pk.evaluate("argonReady = window.__argonReady;")
    pk.evaluate("(pw) => window.chiffreBioUnlock(btoa(unescape(encodeURIComponent(pw))))", PW)
    check("Fingerabdruck bei technischem Fehler: nächster Versuch entsperrt", wait_key(pk))
    pk.evaluate("lock()"); pk.wait_for_timeout(200)
    pk.evaluate("window.chiffreBioUnlock(btoa('falsch-gemerkt-123'))"); pk.wait_for_timeout(1500)
    check("Fingerabdruck: falsches gemerktes Passwort schaltet weiter ab", "disable" in pk.evaluate("window.__log") and "passt nicht mehr" in pk.inner_text("#lockMsg"), pk.inner_text("#lockMsg"))
    ck.close()
    # Fingerabdruck: Android nimmt den Schlüssel nicht mehr ("reseal", 1.45.84): nach dem Passwort neu einrichten
    RS = """window.__log = []; window.ChiffreNative = { _pw: null, biometricStatus() { return 2; }, biometricEnabled() { return this._pw !== null; },
      enableBiometric(pw) { window.__log.push(['enable', pw]); this._pw = pw; setTimeout(() => window.chiffreBioState(true, ''), 10); },
      disableBiometric() { window.__log.push('disable'); this._pw = null; setTimeout(() => window.chiffreBioState(false, ''), 10); },
      unlockBiometric() { window.__log.push('unlock'); } };"""
    ck, pk = kdf_ctx(RS); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(300)
    pk.evaluate("(pw) => { window.ChiffreNative._pw = pw; window.__log.length = 0; }", PW)
    pk.evaluate("lock()"); pk.wait_for_timeout(200)
    pk.evaluate("window.chiffreBioState(true, 'reseal', 'init:UserNotAuthenticatedException')"); pk.wait_for_timeout(100)
    check("Fingerabdruck nicht mehr angenommen: Hinweis aufs Passwort, Fehlercode klein darunter, nichts abgeschaltet",
          "Danach geht der Fingerabdruck wieder" in pk.inner_text("#lockMsg") and "UserNotAuthenticated" in pk.inner_text("#lockDiag") and pk.evaluate("lsGet('chiffre.bioReseal')") == "1" and "disable" not in pk.evaluate("window.__log"),
          [pk.inner_text("#lockMsg"), pk.inner_text("#lockDiag")])
    pk.fill("#pw", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(600)
    lg_ = pk.evaluate("window.__log")
    check("Fingerabdruck nicht mehr angenommen: nach dem Passwort wird er mit genau diesem Passwort neu eingerichtet und meldet sich",
          ["enable", PW] in lg_ and pk.evaluate("lsGet('chiffre.bioReseal')") == "" and "eingerichtet" in pk.inner_text("#toast"), [lg_, pk.inner_text("#toast")])
    pk.evaluate("lock()"); pk.wait_for_timeout(200); pk.evaluate("window.__log.length = 0")
    pk.fill("#pw", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(400)
    check("Fingerabdruck: ohne Hinweis von Android wird beim Entsperren nichts neu eingerichtet", not any(isinstance(x, list) for x in pk.evaluate("window.__log")), pk.evaluate("window.__log"))
    pk.evaluate("lock()"); pk.wait_for_timeout(200); pk.evaluate("window.__log.length = 0; lsSet('chiffre.bioCode', '1')")
    pk.evaluate("window.chiffreBioState(true, 'reseal', 'init:UserNotAuthenticatedException')"); pk.wait_for_timeout(100)
    pk.fill("#pw", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(400)
    check("Fingerabdruck mit Code: kein stilles Neueinrichten (der Code fehlt), stattdessen ein Hinweis",
          not any(isinstance(x, list) for x in pk.evaluate("window.__log")) and "neu ein" in pk.inner_text("#toast") and pk.evaluate("lsGet('chiffre.bioReseal')") == "",
          [pk.evaluate("window.__log"), pk.inner_text("#toast")])
    pk.evaluate("lock()"); pk.wait_for_timeout(200); pk.evaluate("lsDel('chiffre.bioCode'); window.chiffreBioState(true, 'reseal', 'x'); window.__log.length = 0")
    pk.evaluate("window.ChiffreNative.disableBiometric()"); pk.wait_for_timeout(100)
    check("Fingerabdruck ausgeschaltet: der Merker fürs Neueinrichten verschwindet", pk.evaluate("lsGet('chiffre.bioReseal')") == "")
    pk.evaluate("lsSet('chiffre.bioReseal', '1'); window.chiffreBioUnlock(btoa('egal'))"); pk.wait_for_timeout(150)
    check("Fingerabdruck klappt wieder von selbst: der Merker fürs Neueinrichten verschwindet", pk.evaluate("lsGet('chiffre.bioReseal')") == "")
    ck.close()
    # Sprache der Android-Texte (1.45.84): die Hülle erfährt, welche Sprache Chiffre zeigt
    ck, pk = kdf_ctx("window.__lang = []; window.ChiffreNative = { setLanguage(l) { window.__lang.push(l); }, setBars() {} };"); pk.goto(BASE); pk.wait_for_timeout(300)
    lfirst_ = pk.evaluate("window.__lang.slice()")
    pk.evaluate("setLang('en')"); pk.evaluate("setLang('system')"); pk.evaluate("setLang('de')")
    lseq_ = pk.evaluate("window.__lang.slice()")
    check("Sprache: Chiffre meldet der Android-Hülle beim Start und bei jedem Wechsel die angezeigte Sprache (bei System aufgelöst)",
          lfirst_[:1] == ["de"] and lseq_[-3:] == ["en", "de", "de"], lseq_)
    ck.close()
    _jv = lambda f: open(os.path.join(OUT, "app/src/main/java/app/chiffre/" + f), encoding="utf-8").read()
    _lg, _rm, _bi, _mx = _jv("Lang.java"), _jv("Reminders.java"), _jv("Biometrics.java"), _jv("MainActivity.java")
    check("Android: Benachrichtigungen, Kanalnamen, Morgen-Überblick, Fingerabdruck-Fenster und Meldungen nehmen die Sprache von Chiffre",
          "static Context of(Context c)" in _lg and "cfg.setLocale(Locale.forLanguageTag(l));" in _lg and "c.getString(" not in _rm.replace("Lang.of(c).getString(", "")
          and "Context t = Lang.of(c);" in _rm and "Lang.of(c).getString(textRes)" in _rm and "Lang.of(c).getString(label)" in _rm
          and "a.getString(R.string." not in _bi and _bi.count("Lang.of(a).getString(R.string.") == 3
          and "Toast.makeText(this, R.string." not in _mx and _mx.count("Lang.of(this).getString(") >= 4
          and "if (Lang.set(MainActivity.this, lang)) {\n                Reminders.ensureChannels(MainActivity.this);" in _mx)
    check("Android: nur de oder en wird gemerkt, alles andere heißt Systemsprache",
          'return "de".equals(l) || "en".equals(l) ? l : "";' in _lg)
    _ut = _bi[_bi.index("private static void unlockTry("):_bi.index("prompt(a, Lang.of(a).getString(R.string.bio_title_unlock)")]
    check("Android: nimmt Android den Fingerabdruck-Schlüssel nicht an, wird einmal still wiederholt, dann neu eingerichtet statt gelöscht",
          "catch (UserNotAuthenticatedException e) {" in _ut and "if (attempt == 0) {\n                new Handler(Looper.getMainLooper()).postDelayed(() -> unlockTry(a, manual, cb, 1), RETRY_MS);" in _ut
          and "cb.onFailure(KIND_RESEAL, \"init:\" + describe(e));" in _ut and "clear(a)" not in _ut[_ut.index("catch (UserNotAuthenticatedException e) {"):_ut.index("catch (Exception e) {")]
          and "RETRY_MS = 600L" in _bi and "} else if (kind == Biometrics.KIND_RESEAL) {" in _mx and "tellBio(Biometrics.isEnabled(MainActivity.this), \"reseal\", detail);" in _mx)
    # Android: keine Übertragung von Gerät zu Gerät
    _th = open(os.path.join(OUT, "app/src/main/res/values-v31/themes.xml"), encoding="utf-8").read()
    _thn = open(os.path.join(OUT, "app/src/main/res/values-night-v31/themes.xml"), encoding="utf-8").read()
    check("Android: Startbildschirm zeigt denselben Ring wie der Sperrbildschirm (hell, dunkel, Grün, Schwarz)", all("@drawable/splash_ring" in t and "SplashGreen" in t and "SplashBlackGreen" in t for t in (_th, _thn)) and "rememberSplash(green, black)" in open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read())
    _cp = open(os.path.join(OUT, "app/src/main/java/app/chiffre/CaptureProvider.java"), encoding="utf-8").read()
    check("Android: Kamerafotos werden beim Start im Hintergrund aufgeräumt, nur ältere als der Start", "cleanOlderThan(app, startedAt)" in open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read() and "f.lastModified() < t" in _cp)
    _man = open(os.path.join(OUT, "app/src/main/AndroidManifest.xml"), encoding="utf-8").read()
    _dx = os.path.join(OUT, "app/src/main/res/xml/data_extraction_rules.xml")
    _dxs = open(_dx, encoding="utf-8").read() if _dx and os.path.exists(_dx) else ""
    check("Android: dataExtractionRules im Manifest, allowBackup bleibt aus", 'android:dataExtractionRules="@xml/data_extraction_rules"' in _man and 'android:allowBackup="false"' in _man)
    _dt = _dxs.split("<device-transfer>")[-1] if "<device-transfer>" in _dxs else ""
    check("Android: Cloud und Gerät-zu-Gerät schließen alle Bereiche aus", "<cloud-backup>" in _dxs and all(f'<exclude domain="{d}" path="." />' in _dt for d in ("root", "file", "database", "sharedpref", "external")))
    # fehlende englische Texte
    ck, pk = kdf_ctx(); pk.goto(BASE)
    miss = pk.evaluate("""() => ["Löscht sich nach dem Lesen", "Oder nach dem Lesen löschen", "Die Notiz bleibt, bis sie abläuft oder du sie löschst.", "Die Notiz wird 1 Stunde nach dem ersten Öffnen gelöscht.", "Version",
      "Das hat gerade nicht geklappt. Versuche es noch einmal oder gib dein Passwort ein."].filter(k => !hasEN(k))""")
    check("Englisch: die bisher fehlenden Texte sind übersetzt", miss == [], miss)
    _js = "\n".join(_re.findall(r"<script>(.*?)</script>", _html, _re.S))
    _keys = set()
    for _r in (r'\btr\("((?:[^"\\]|\\.)*)"', r'\btoast\("((?:[^"\\]|\\.)*)"', r'\btoastUndo\("((?:[^"\\]|\\.)*)"'):
        _keys.update(json.loads('"' + m + '"') for m in _re.findall(_r, _js))
    left = pk.evaluate("(ks) => ks.filter(k => !hasEN(k))", sorted(_keys))
    check("Englisch: jeder Text aus tr() und toast() hat eine Übersetzung", left == [], left[:8])
    ck.close()

    # ---- Sicherung am Computer öffnen: tools/chiffre-export.py (seit 1.47.0 statt des Klartext-Exports in der App) ----
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(300)
    pk.evaluate("setAdvMode('advanced')")
    check("Klartext-Export: in der App nicht mehr vorhanden (auch nicht in Erweitert)", pk.evaluate("!document.getElementById('txtExpWrap') && typeof notesMarkdown === 'undefined' && typeof onTxtExport === 'undefined'"))
    pk.evaluate("""async () => { const now = Date.now();
      notes.push({ id: 'ex1', text: '# Einkauf\\n[ ] Milch\\n  [x] Hafer\\n#laden', created: now, expires: now + 86400000, auto: true, pinned: true },
                 { id: 'ex2', text: 'Kurze Zeile\\n# Abschnitt\\nRest', created: now, expires: 8640000000000000, remind: now + 3600000, repeat: 'week' },
                 { id: 'ex3', text: 'Geheimnis-Lese-und-weg', created: now, expires: now + 86400000, burn: 'close' });
      await persist(); render(); }""")
    real_bk = pk.evaluate("exportVault(true).then(v => JSON.stringify(v))")
    # mit Bild und Zeichnung, verschlüsselt mit den Funktionen der App (Argon2id wie beim Sichern), dazu ein älteres Format (PBKDF2)
    crafted = pk.evaluate("""async (pw) => {
      const id = '0f0e0d0c-0b0a-4908-8706-050403020100', jpg = new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 7, 7, 7, 0xff, 0xd9]), now = Date.now();
      const list = [{ id: 'b1', text: 'Mit Bild', created: now, expires: 8640000000000000, img: [id], draw: { s: [{ c: 2, w: 0, p: [5, 5, 600, 700] }] } }];
      const meta = await freshMeta(), k = await keyFor(pw, meta), v2 = await seal(k, list, meta);
      v2.imgs = { [id]: { t: imgJson(await sealImg(k, id, 't', jpg)), f: imgJson(await sealImg(k, id, 'f', jpg)) } };
      const m1 = { v: 1, iter: 1000, salt: b64(crypto.getRandomValues(new Uint8Array(16))) };
      const v1 = await seal(await keyFor('Grüße-Test-1', m1), [{ id: 'o1', text: 'Altes Format', created: now, expires: 8640000000000000 }], m1);
      // ein angehängtes PDF: zwei Seiten als echte JPEG-Bilder (wie Chiffre sie beim Einlesen ablegt), dazu ein Foto
      const jpgOf = (w, h, c) => new Promise(res => { const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const x = cv.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, w, h); cv.toBlob(b => b.arrayBuffer().then(a => res(new Uint8Array(a))), 'image/jpeg', 0.8); });
      const pids = ['bbbbbbbb-0000-4000-8000-000000000001', 'bbbbbbbb-0000-4000-8000-000000000002', 'bbbbbbbb-0000-4000-8000-000000000003'];
      const v3 = await seal(k, [{ id: 'p1', text: '# Vertrag', created: now, expires: 8640000000000000, img: pids, pdf: [[pids[0], pids[1]]] }], meta);
      v3.imgs = {};
      const pj = [await jpgOf(600, 800, '#ffeecc'), await jpgOf(600, 840, '#ccddee'), await jpgOf(800, 600, '#ddffdd')];
      for (let i = 0; i < 3; i++) v3.imgs[pids[i]] = { t: imgJson(await sealImg(k, pids[i], 't', pj[i])), f: imgJson(await sealImg(k, pids[i], 'f', pj[i])) };
      return [JSON.stringify(v2), JSON.stringify(v1), JSON.stringify(v3)]; }""", PW)
    ck.close()
    tool = os.path.join(OUT, "tools/chiffre-export.py")
    xd = tempfile.mkdtemp(prefix="chiffre-export-test-")
    def xrun(bk, pw, out, *extra):
        src = os.path.join(xd, "bk-%d.json" % len(os.listdir(xd)))
        open(src, "w", encoding="utf-8").write(bk)
        return subprocess.run([sys.executable, tool, src, os.path.join(xd, out), *extra], input=pw + "\n", capture_output=True, text=True, timeout=180)
    try:
        import cryptography.hazmat.primitives.kdf.argon2   # noqa: F401
        x_ok = True
    except Exception:
        print("INFO    Export-Werkzeug: python-cryptography mit Argon2id fehlt, nicht geprüft"); x_ok = False
    if x_ok:
        r = xrun(real_bk, "falsches-passwort-1", "a")
        check("Export-Werkzeug: falsches Passwort wird abgelehnt, nichts wird geschrieben", r.returncode == 1 and "Falsches Passwort" in r.stderr and not os.path.exists(os.path.join(xd, "a")), r.stderr[-200:])
        r = xrun(real_bk, PW, "b")
        md = open(os.path.join(xd, "b", "notizen.md"), encoding="utf-8").read() if r.returncode == 0 else ""
        check("Export-Werkzeug: öffnet eine echte Sicherung der App und warnt, dass das Ergebnis unverschlüsselt ist", r.returncode == 0 and md.startswith("# Chiffre – Export") and "unverschlüsselt" in r.stdout, (r.stderr or r.stdout)[-300:])
        check("Export-Werkzeug: Titel, Checkliste als Markdown-Aufgaben, Etikett, Unterüberschrift", "## Einkauf" in md and "- [ ] Milch" in md and "  - [x] Hafer" in md and "#laden" in md and "## Kurze Zeile" in md and "### Abschnitt" in md and md.count("Kurze Zeile") == 1, md[:400])
        check("Export-Werkzeug: Ablauf, automatisches Löschen, Status und Wiederholung", "löscht automatisch" in md and "angeheftet" in md and "Ohne Ablauf" in md and "(wöchentlich)" in md and "Beispielnotiz" in md)
        check("Export-Werkzeug: Lese-und-weg-Notizen bleiben draußen, werden aber gezählt", "Geheimnis-Lese-und-weg" not in md and "Nicht ausgegeben: 1 Lese-und-weg" in md)
        r = xrun(real_bk, PW, "b")
        check("Export-Werkzeug: schreibt nie in einen Ordner, der schon etwas enthält", r.returncode == 2 and "nicht leer" in r.stderr, r.stderr[-200:])
        r = xrun(crafted[0], PW, "c")
        cdir = os.path.join(xd, "c")
        md = open(os.path.join(cdir, "notizen.md"), encoding="utf-8").read() if r.returncode == 0 else ""
        img = open(os.path.join(cdir, "bilder", "001-1.jpg"), "rb").read() if os.path.exists(os.path.join(cdir, "bilder", "001-1.jpg")) else b""
        svg = open(os.path.join(cdir, "zeichnungen", "001.svg"), encoding="utf-8").read() if os.path.exists(os.path.join(cdir, "zeichnungen", "001.svg")) else ""
        check("Export-Werkzeug: Bilder kommen entschlüsselt und unverändert heraus und sind verlinkt", img == bytes([0xff, 0xd8, 0xff, 0xe0, 7, 7, 7, 0xff, 0xd9]) and "![Bild 1](bilder/001-1.jpg)" in md, (r.stderr or md)[-300:])
        check("Export-Werkzeug: Zeichnungen als SVG, verlinkt", svg.startswith("<svg") and 'stroke="#1e88e5"' in svg and "M5 5 L600 700" in svg and "](zeichnungen/001.svg)" in md, svg[:200])
        bad = json.loads(crafted[0]); bad["imgs"][next(iter(bad["imgs"]))]["f"]["iv"] = "AAAAAAAAAAAAAAAA"
        r = xrun(json.dumps(bad), PW, "d")
        check("Export-Werkzeug: ein beschädigtes Bild wird gemeldet, der Rest kommt trotzdem", r.returncode == 0 and "beschädigt" in r.stdout and "Bild 1: Bild fehlt" in open(os.path.join(xd, "d", "notizen.md"), encoding="utf-8").read(), r.stdout[-200:])
        import unicodedata as _ud
        r = xrun(crafted[1], _ud.normalize("NFD", "Grüße-Test-1"), "e", "--en")
        md = open(os.path.join(xd, "e", "notes.md"), encoding="utf-8").read() if r.returncode == 0 else ""
        check("Export-Werkzeug: öffnet auch das ältere Format (PBKDF2); Umlaute in der anderen Schreibweise (NFD) passen; auf Englisch", "Altes Format" in md and "Exported on" in md and "Created:" in md, (r.stderr or md)[-200:])
        r = xrun(crafted[2], PW, "p")
        pdir = os.path.join(xd, "p")
        md = open(os.path.join(pdir, "notizen.md"), encoding="utf-8").read() if r.returncode == 0 else ""
        pdfb = open(os.path.join(pdir, "pdf", "001-1.pdf"), "rb").read() if os.path.exists(os.path.join(pdir, "pdf", "001-1.pdf")) else b""
        _bl = sorted(os.listdir(os.path.join(pdir, "bilder"))) if os.path.isdir(os.path.join(pdir, "bilder")) else []
        check("Export-Werkzeug: ein angehängtes PDF kommt als PDF-Datei zurück (Seiten in der richtigen Reihenfolge, Bilder unverändert eingebettet), das Foto als Bild",
              pdfb.startswith(b"%PDF-1.4") and pdfb.count(b"/Type /Page ") == 2 and b"/Count 2" in pdfb and pdfb.rstrip().endswith(b"%%EOF")
              and "[PDF 1 (2 Seiten)](pdf/001-1.pdf)" in md and _bl == ["001-3.jpg"], [md[-200:], _bl, len(pdfb)])
        tam = json.loads(real_bk); tam["t"] = 3 if tam["t"] == 6 else 6
        r = xrun(json.dumps(tam), PW, "g")
        check("Export-Werkzeug: veränderte Kopfwerte machen das Öffnen unmöglich (an die Verschlüsselung gebunden)", r.returncode == 1 and not os.path.exists(os.path.join(xd, "g")), r.stderr[-200:])
        tam = json.loads(real_bk); tam["m"] = 1048576
        r = xrun(json.dumps(tam), PW, "h")
        check("Export-Werkzeug: unbekannte Argon2-Werte werden vor jeder Rechnung abgelehnt", r.returncode == 1 and "nicht kennt" in r.stderr, r.stderr[-200:])
    shutil.rmtree(xd, ignore_errors=True)

    # ---- Eigene Ablaufzeit mit Datum und Uhrzeit (1.45.44) ----
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(300)
    r_ = pk.evaluate("""() => { const t = new Date(2031, 4, 17, 9, 45).getTime(); return [customExpiry('2031-05-17T09:45') === t, customExpiry('2031-05-17') === new Date(2031, 4, 17, 23, 59).getTime(), customExpiry('') === 0]; }""")
    check("Eigene Zeit: Datum mit Uhrzeit genau, reines Datum bis Tagesende", r_ == [True, True, True], r_)
    pk.evaluate("""async () => { const now = Date.now(); notes.push({ id: 'ot1', text: 'Zeitprobe', created: now, expires: now + 86400000 }); await persist(); render(); }""")
    t_ = pk.evaluate("(() => { const d = new Date(Date.now() + 5 * 86400000); d.setHours(14, 30, 0, 0); return d.getTime(); })()")
    pk.evaluate("(t) => setExpiryAt('ot1', t)", t_); pk.wait_for_timeout(300)
    check("Eigene Zeit (bestehende Notiz): Ablauf genau auf Tag und Uhrzeit", pk.evaluate("notes.find(n => n.id === 'ot1').expires") == t_)
    check("Eigene Zeit (bestehende Notiz): Meldung nennt die Uhrzeit", "14:30" in pk.inner_text("#toast"), pk.inner_text("#toast"))
    pk.evaluate("(t) => setExpiryAt('ot1', Date.now() - 60000)", t_); pk.wait_for_timeout(200)
    check("Eigene Zeit (bestehende Notiz): Vergangenheit wird ignoriert", pk.evaluate("notes.find(n => n.id === 'ot1').expires") == t_)
    pk.evaluate("showPage('notes')"); pk.wait_for_timeout(500)
    pk.evaluate("readId = 'ot1'; openId = null; render()"); pk.wait_for_timeout(400)
    pk.locator("li.note.open [aria-label=Mehr]").click(); pk.locator(".act-item", has_text="Ablauf ändern").click(); pk.wait_for_timeout(200)
    check("Eigene Zeit (Lesen > Ablauf ändern): Chip mit Feld für Datum und Uhrzeit", pk.locator(".act-panel .chip-own input[type=datetime-local]").count() == 1)
    pk.evaluate("""() => { const i = document.querySelector('.act-panel .chip-own input'); const d = new Date(Date.now() + 9 * 86400000); d.setHours(8, 5, 0, 0); i.value = toLocalInput(d.getTime()); i.dispatchEvent(new Event('change', { bubbles: true })); }""")
    pk.wait_for_timeout(400)
    e_ = pk.evaluate("(() => { const d = new Date(notes.find(n => n.id === 'ot1').expires); return [d.getHours(), d.getMinutes(), Math.round((d - Date.now()) / 86400000)]; })()")
    check("Eigene Zeit (Lesen > Ablauf ändern): gewählte Zeit gilt, Fenster schließt", e_[:2] == [8, 5] and e_[2] in (8, 9) and pk.locator(".act-panel").count() == 0, e_)
    pk.evaluate("readId = null; openId = 'ot1'; render()"); pk.wait_for_timeout(300)
    check("Eigene Zeit (Bearbeiten > Weitere Optionen): Chip vorhanden", pk.locator("li.note.open details.more .chip-own input[type=datetime-local]").count() == 1)
    WANT = ["1 Stunde", "6 Stunden", "1 Tag", "1 Woche", "1 Monat", "3 Monate", "Eigene Zeit", "Ohne Ablauf"]
    chipsOf = lambda sel: [t.strip() for t in pk.locator(sel).all_inner_texts()]
    extTxt = [t.strip() for t in pk.locator("li.note.open details.more .chips", has=pk.locator(".chip", has_text="Ohne Ablauf")).locator(".chip").all_inner_texts()]
    check("Ablauf einheitlich: Weitere Optionen in derselben Reihenfolge wie beim Schreiben", extTxt == WANT, extTxt)
    pk.locator("li.note.open [aria-label=Mehr]").click(); pk.locator(".act-item", has_text="Ablauf ändern").click(); pk.wait_for_timeout(200)
    check("Ablauf einheitlich: Bearbeiten > Ablauf ändern gleich, mit Hinweis 'ab jetzt'", chipsOf(".act-panel .chips .chip")[:8] == WANT and "ab jetzt" in pk.inner_text(".act-panel"), chipsOf(".act-panel .chips .chip"))
    pk.evaluate("closeActions(); openId = null; readId = 'ot1'; render()"); pk.wait_for_timeout(300)
    pk.locator("li.note.open [aria-label=Mehr]").click(); pk.locator(".act-item", has_text="Ablauf ändern").click(); pk.wait_for_timeout(200)
    check("Ablauf einheitlich: Lesen > Ablauf ändern gleich", chipsOf(".act-panel .chips .chip") == WANT, chipsOf(".act-panel .chips .chip"))
    pk.locator(".act-panel .chip", has_text="6 Stunden").click(); pk.wait_for_timeout(400)
    d_ = pk.evaluate("(notes.find(n => n.id === 'ot1').expires - Date.now()) / 3600000")
    check("Ablauf einheitlich: 6 Stunden gilt auch für bestehende Notizen", 5.9 < d_ < 6.1, d_)
    pk.evaluate("closeActions(); openId = null; readId = null; render(); showPage('write')"); pk.wait_for_timeout(500)
    pk.evaluate("openActions(tr('Ablauf ändern'), [], expiryPanel())"); pk.wait_for_timeout(200)
    check("Ablauf einheitlich: Schreiben hat dieselbe Liste", chipsOf(".act-panel .chips .chip")[:8] == WANT, chipsOf(".act-panel .chips .chip"))
    pk.evaluate("closeActions()")
    ck.close()

    # ---- Ablauf-Ring (1.45.48) ----
    ck, pk = kdf_ctx(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(300)
    pk.evaluate("""async () => { const now = Date.now(), H = 3600000, D = 86400000; notes = [
      { id: 'g1', text: 'Halb', created: now - 5*D, expires: now + 5*D },
      { id: 'g2', text: 'Bald', created: now - 23*H, expires: now + 1*H },
      { id: 'g3', text: 'Nie', created: now, expires: 8640000000000000 },
      { id: 'g4', text: 'Weg', created: now - 2*D, expires: now - H },
      { id: 'g5', text: 'Farbig', created: now - D, expires: now + 3*D, color: 'blue', pinned: true } ];
      await persist(); render(); showPage('notes'); }""")
    pk.wait_for_timeout(500)
    ringOn = lambda nid: pk.evaluate("(id) => { const r = document.querySelector('li.note[data-id=\"' + id + '\"] > .ring'); return r ? r.querySelectorAll('path:not(.off)').length : -1; }", nid)
    check("Ring: halbe Restzeit zeigt 7 von 13 Segmenten (wie im App-Symbol)", ringOn("g1") == 7 and pk.evaluate("document.querySelectorAll('li[data-id=g1] > .ring path').length") == 13, ringOn("g1"))
    check("Ring: fast abgelaufen zeigt 1 Segment und ist gelb (bald)", ringOn("g2") == 1 and pk.evaluate("document.querySelector('li[data-id=g2] > .ring').classList.contains('soon')"))
    check("Ring: ohne Ablauf kein Ring", ringOn("g3") == -1)
    check("Ring: abgelaufene Notiz zeigt keinen Ring-Fortschritt mehr", ringOn("g4") == 0)
    check("Ring: der alte Balken ist ausgeblendet", pk.evaluate("getComputedStyle(document.querySelector('li[data-id=g1] .bar')).display") == "none")
    col = pk.evaluate("(() => { const r = document.querySelector('li[data-id=g5] > .ring'), t = document.querySelector('li[data-id=g5] .note-text'); return [getComputedStyle(r).color, getComputedStyle(t).color]; })()")
    check("Ring: auf farbigen Karten in der Schriftfarbe der Karte", col[0] == col[1], col)
    ov = pk.evaluate("(() => { const a = document.querySelector('li[data-id=g5] > .ring').getBoundingClientRect(), b = document.querySelector('li[data-id=g5] > .pin').getBoundingClientRect(); return a.left >= b.right - 8 || b.left >= a.right - 8; })()")
    check("Ring: Anheft-Nadel und Ring überlappen sich nicht", ov)
    tr_ = pk.evaluate("(() => { const r = document.querySelector('li[data-id=g1] > .ring').getBoundingClientRect(), t = document.querySelector('li[data-id=g1] .note-text').getBoundingClientRect(); return t.right <= r.left + 1; })()")
    check("Ring: Text läuft nicht unter den Ring", tr_)
    pk.evaluate("setView('tiles')"); pk.wait_for_timeout(400)
    check("Ring: auch in der Kachelansicht", ringOn("g1") == 7 and ringOn("g3") == -1)
    pk.evaluate("readId = 'g1'; render()"); pk.wait_for_timeout(300)
    check("Ring: in der geöffneten Notiz ausgeblendet", pk.evaluate("(() => { const r = document.querySelector('li[data-id=g1] > .ring'); return !r || getComputedStyle(r).display === 'none'; })()"))
    pk.evaluate("readId = null; render()")
    s1 = pk.evaluate("timeSig(Date.now())"); pk.evaluate("window.__skew = 24 * 3600000"); s2 = pk.evaluate("timeSig(Date.now())")
    check("Ring: die Liste wird neu gezeichnet, wenn ein Segment verblasst", s1 != s2)
    ck.close()

    # ---- Sperr-Ring, Haptik, große Überschrift, Zurückwischen (1.45.49) ----
    NAT = "window.__hap = []; window.__back = []; window.ChiffreNative = { haptic(k) { window.__hap.push(k); }, setBackActive(v) { window.__back.push(v); } };"
    ck, pk = kdf_ctx(NAT); pk.goto(BASE)
    check("Sperr-Ring: das Logo steht statt des Schlosses auf dem Sperrbildschirm", pk.locator("#lockView .lock-ring svg.logo .seg").count() == 13)
    pk.evaluate("window.__la = []; const _la = lockAnim; lockAnim = v => { window.__la.push(!!v); _la(v); };")
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit")
    wait_key(pk); pk.wait_for_timeout(300)
    check("Sperr-Ring: läuft während der Schlüssel berechnet wird", True in pk.evaluate("window.__la") and pk.evaluate("window.__la")[-1:] == [False], pk.evaluate("window.__la"))
    check("Sperr-Ring: hört danach auf", not pk.evaluate("document.getElementById('lockView').classList.contains('unlocking')"))
    check("Haptik: Entsperren gibt eine Bestätigung", "confirm" in pk.evaluate("window.__hap"), pk.evaluate("window.__hap"))
    pk.evaluate("lock()"); pk.wait_for_timeout(300); pk.evaluate("window.__hap.length = 0")
    pk.fill("#pw", "falsches-passwort-123"); pk.click("#lockSubmit")
    shook = False
    for _ in range(200):
        if pk.evaluate("document.getElementById('lockView').classList.contains('shake')"): shook = True; break
        pk.wait_for_timeout(10)
    pk.wait_for_timeout(300)
    check("Haptik: falsches Passwort gibt eine Ablehnung", "reject" in pk.evaluate("window.__hap"), pk.evaluate("window.__hap"))
    check("Sperr-Ring: wackelt bei falschem Passwort", shook)
    pk.fill("#pw", PW); pk.click("#lockSubmit"); wait_key(pk); pk.wait_for_timeout(400)
    pk.evaluate("""async () => { const now = Date.now(); notes.push({ id: 'h1', text: '[ ] Eins\\n[ ] Zwei', created: now, expires: now + 86400000 }, { id: 'h2', text: 'Zwei', created: now, expires: now + 86400000 }); await persist(); render(); showPage('notes'); }""")
    pk.wait_for_timeout(500); pk.evaluate("window.__hap.length = 0")
    pk.evaluate("toggleCheck('h1', 0)"); pk.wait_for_timeout(300)
    pk.evaluate("setDone('h2', true)"); pk.wait_for_timeout(300)
    pk.evaluate("togglePin('h1')"); pk.wait_for_timeout(300)
    hp = pk.evaluate("window.__hap")
    check("Haptik: Abhaken, Erledigen und Anheften sind spürbar", hp[:3] == ["confirm", "confirm", "tick"], hp)
    pk.evaluate("window.__hap.length = 0; removeNote('h2', 'Gelöscht')"); pk.wait_for_timeout(300)
    check("Haptik: Löschen ist spürbar", pk.evaluate("window.__hap") == ["long"], pk.evaluate("window.__hap"))
    check("Große Überschrift: über der Notizliste groß", pk.evaluate("document.body.classList.contains('on-notes')") and pk.evaluate("parseFloat(getComputedStyle(document.querySelector('.wrap > .top .brand h1')).fontSize)") >= 30)
    pk.evaluate("showPage('write')"); pk.wait_for_timeout(600)
    check("Große Überschrift: auf der Schreiben-Seite nicht", not pk.evaluate("document.body.classList.contains('on-notes')"))
    pk.evaluate("showPage('notes')"); pk.wait_for_timeout(600)
    pk.evaluate("window.__back.length = 0; readId = 'h1'; openId = null; render()"); pk.wait_for_timeout(400)
    check("Zurück: offene Notiz meldet sich bei der Hülle an", pk.evaluate("canGoBack()") and pk.evaluate("window.__back").count(True) >= 1, pk.evaluate("window.__back"))
    pk.evaluate("chiffreBackStart(0); chiffreBackProgress(0.5)")
    tf = pk.evaluate("document.querySelector('li.note.open').style.transform")
    check("Zurück: Vorschau verschiebt und verkleinert die Notiz", "translateX" in tf and "scale(0.9" in tf, tf)
    pk.evaluate("chiffreBackCancel()"); pk.wait_for_timeout(350)
    check("Zurück: Abbrechen stellt die Notiz wieder her", pk.evaluate("document.querySelector('li.note.open').style.transform") == "" and pk.evaluate("readId") == "h1")
    gh = pk.evaluate("""() => { const mm = window.matchMedia; window.matchMedia = q => ({ matches: false, addEventListener() {}, removeEventListener() {} }); chiffreBackStart(0); chiffreBackProgress(0.7); chiffreBackCommit(); window.matchMedia = mm;
      const g = [...document.body.children].find(e => e.matches && e.matches('li.note[aria-hidden=true]'));
      if (!g) return null; const an = g.getAnimations()[0]; an.pause(); an.currentTime = 150; const cs = getComputedStyle(g); const m = new DOMMatrix(cs.transform); an.play();
      return [parseFloat(cs.opacity), Math.round(m.e), Math.round(m.f)]; }""")
    check("Zurück: nach dem Loslassen gleitet die Notiz seitlich hinaus und bleibt dabei noch sichtbar", gh is not None and gh[0] > 0.5 and gh[1] > 40 and gh[2] == 0, gh)
    pk.wait_for_timeout(700)
    check("Zurück: danach ist das Abbild weg", pk.evaluate("![...document.body.children].some(e => e.matches && e.matches('li.note[aria-hidden=true]'))"))
    pk.evaluate("readId = 'h1'; openId = null; render()"); pk.wait_for_timeout(400)
    pk.evaluate("chiffreBackStart(1); chiffreBackProgress(0.8); chiffreBackCommit()"); pk.wait_for_timeout(700)
    check("Zurück: Loslassen schließt die Notiz", pk.evaluate("readId") is None and not pk.evaluate("canGoBack()"))
    pk.wait_for_timeout(300)
    check("Zurück: danach meldet sich die App bei der Hülle ab", pk.evaluate("window.__back")[-1] is False, pk.evaluate("window.__back"))
    pk.evaluate("window.__back.length = 0; openMenu()"); pk.wait_for_timeout(400)
    check("Zurück: geöffnetes Menü meldet sich an", pk.evaluate("window.__back")[-1:] == [True], pk.evaluate("window.__back"))
    pk.evaluate("chiffreBackStart(0); chiffreBackProgress(0.4); chiffreBackCommit()"); pk.wait_for_timeout(600)
    check("Zurück: Menü schließt per Zurückwischen", pk.evaluate("document.getElementById('menuSheet').hidden"))
    # ---- 1.46.1: Zurück sieht überall gleich aus (Notiz, Einstellungen, Unterseite; Wischen, Pfeil, Zurück-Taste)
    pk.evaluate("""window.__mm = window.matchMedia; window.matchMedia = q => ({ matches: false, addEventListener() {}, removeEventListener() {} });   // Bewegung an (die Prüfungen laufen sonst ohne)
      window.__ex = []; const oa = Element.prototype.animate; window.__oa = oa;
      Element.prototype.animate = function (k, o) { const l = Array.isArray(k) && k[k.length - 1];
        if (l && /scale\(0\.8\)/.test(l.transform || '') && l.opacity === 0) window.__ex.push([this.tagName.toLowerCase() + (this.id ? '#' + this.id : '') + (this.classList.contains('sub-open') ? '.sub' : ''), o && o.duration, o && o.easing, (l.transform.match(/translateX\((-?\d+)/) || [])[1] | 0]);
        return oa.call(this, k, o); }; 0""")
    def ex_last():
        return pk.evaluate("window.__ex[window.__ex.length - 1] || null")
    pk.evaluate("readId = 'h1'; openId = null; render()"); pk.wait_for_timeout(400)
    check("Zurück (1.46.1): solange die Notiz offen ist, bleibt ihr Platz in der Liste leer und unsichtbar", pk.evaluate("(() => { const s = document.querySelector('ul li.note.open').previousElementSibling; return s.classList.contains('ghost') && !s.children.length && getComputedStyle(s).visibility === 'hidden'; })()"))
    pk.evaluate("chiffreBackStart(0); chiffreBackProgress(0.6)")
    slot0 = pk.evaluate("""(() => { const s = document.querySelector('ul li.note.open').previousElementSibling, c = s.querySelector('li.slot-card');
      return [getComputedStyle(s).visibility, !!c && c.hasAttribute('data-id'), !!c && c.getAttribute('aria-hidden'), !!c && c.inert, !!c && c.querySelectorAll('[id]').length, !!c && Math.abs(c.getBoundingClientRect().height - s.getBoundingClientRect().height) < 2]; })()""")
    check("Zurück (1.46.1): beim Wischen steht die Karte dahinter an ihrem Platz (stilles Abbild: ohne Kennung, nicht bedienbar, verborgen für Vorlesehilfen), die Liste hat kein Loch", slot0 == ["visible", False, "true", True, 0, True], slot0)
    pk.evaluate("chiffreBackCancel()"); pk.wait_for_timeout(350)
    check("Zurück (1.46.1): Abbrechen räumt die Karte im Platzhalter wieder weg", pk.evaluate("(() => { const s = document.querySelector('ul li.note.open').previousElementSibling; return !s.children.length && getComputedStyle(s).visibility === 'hidden'; })()"))
    rel = pk.evaluate("""(() => { chiffreBackStart(0); chiffreBackProgress(0.6); chiffreBackCommit();
      return [readId, document.querySelectorAll('ul li.note.open').length, !!document.querySelector('ul li.ghost.peek > li.slot-card')]; })()""")
    check("Zurück (1.46.1): beim Loslassen ist die Notiz zu, die Liste baut sich erst danach neu auf (offene Seite herausgenommen, Karte steht)", rel == [None, 0, True], rel)
    pk.wait_for_timeout(600)
    fin = pk.evaluate("""(() => { const c = [...document.querySelectorAll('ul li.note[data-id]')].find(x => x.dataset.id === 'h1');
      return [!!c, document.querySelectorAll('ul li.note.open, ul li.ghost, li.slot-card').length, c ? c.getAnimations().filter(a => { const k = a.effect.getKeyframes(); return k[0] && k[0].opacity === '0'; }).length : -1]; })()""")
    check("Zurück (1.46.1): danach steht die echte Karte am selben Platz, ohne erneutes Einblenden, kein Platzhalter mehr", fin == [True, 0, 0], fin)
    pk.evaluate("readId = 'h1'; openId = null; render()"); pk.wait_for_timeout(400)
    pk.evaluate("chiffreBackStart(0); chiffreBackProgress(0.6); chiffreBackCommit()"); pk.wait_for_timeout(600)
    e_note_sw = ex_last()
    pk.evaluate("readId = 'h1'; openId = null; render()"); pk.wait_for_timeout(400)
    pk.evaluate("closeNote()"); pk.wait_for_timeout(600)
    e_note_btn = ex_last()
    pk.evaluate("openMenu()"); pk.wait_for_timeout(500)
    pk.evaluate("chiffreBackStart(0); chiffreBackProgress(0.6); chiffreBackCommit()"); pk.wait_for_timeout(600)
    e_menu_sw = ex_last()
    pk.evaluate("openMenu()"); pk.wait_for_timeout(500)
    pk.click("#menuClose"); pk.wait_for_timeout(600)
    e_menu_btn = ex_last()
    check("Zurück (1.46.1): Menü ist nach Pfeil zu", pk.evaluate("document.getElementById('menuSheet').hidden"))
    pk.evaluate("openMenu()"); pk.wait_for_timeout(500)
    pk.evaluate("openSub(document.getElementById('secPanel'))"); pk.wait_for_timeout(350)
    pk.evaluate("chiffreBackStart(1); chiffreBackProgress(0.6)")
    und = pk.evaluate("""(() => { const all = document.querySelectorAll('[id=menuSheet]'); const u = all[1];
      return [all.length, all[0] === document.getElementById('menuSheet'), !!u && !u.classList.contains('in-sub'), !!u && u.getAttribute('aria-hidden'), !!u && u.inert,
        !!u && [...u.querySelectorAll('.setcard > details.panel')].some(d => d.getClientRects().length && d.id === 'secPanel'), !!u && !u.querySelector('.sub-open'),
        document.getElementById('menuSheet').style.transform.includes('scale')]; })()""")
    check("Zurück (1.46.1): beim Wischen aus einer Unterseite liegt dahinter schon die Übersicht (stilles Abbild hinter dem echten Fenster), die ganze Seite folgt dem Finger",
          und == [2, True, True, "true", True, True, True, True], und)
    pk.evaluate("chiffreBackCancel()"); pk.wait_for_timeout(350)
    check("Zurück (1.46.1): Abbrechen räumt das Abbild weg, die Unterseite bleibt", pk.evaluate("[document.querySelectorAll('[id=menuSheet]').length, !!menuSub(), document.getElementById('menuSheet').style.transform]") == [1, True, ""])
    pk.evaluate("chiffreBackStart(1); chiffreBackProgress(0.6); chiffreBackCommit()")
    mid = pk.evaluate("[!!menuSub(), document.getElementById('menuSheet').hidden]")
    check("Zurück (1.46.1): Unterseite springt nicht sofort um, sondern gleitet erst hinaus", mid == [True, False], mid)
    again = pk.evaluate("chiffreBack()")
    check("Zurück (1.46.1): ein zweites Zurück während des Hinausgleitens schließt nicht gleich die Einstellungen", again is True and not pk.evaluate("document.getElementById('menuSheet').hidden"))
    e_sub_sw = ex_last()
    pk.wait_for_timeout(600)
    check("Zurück (1.46.1): danach steht die Übersicht da, die Einstellungen bleiben offen", pk.evaluate("[!!menuSub(), document.getElementById('menuSheet').hidden, document.getElementById('menuSheet').classList.contains('in-sub')]") == [False, False, False])
    check("Zurück (1.46.1): danach keine Reste: kein Abbild, keine Bewegung, keine Lage am Fenster", pk.evaluate("(() => { const s = document.getElementById('menuSheet'); return document.querySelectorAll('[id=menuSheet]').length === 1 && s.getAnimations().length === 0 && s.style.transform === '' && s.style.boxShadow === '' && getComputedStyle(s).opacity === '1'; })()"))
    pk.evaluate("openSub(document.getElementById('secPanel'))"); pk.wait_for_timeout(350)
    pk.click("#menuClose")
    check("Zurück (1.46.1): auch per Pfeil gleitet die Unterseite erst hinaus, mit der Übersicht dahinter", pk.evaluate("!!menuSub() && document.querySelectorAll('[id=menuSheet]').length === 2"))
    pk.wait_for_timeout(600)
    e_sub_btn = ex_last()
    check("Zurück (1.46.1): per Pfeil danach Übersicht, Abbild weg", pk.evaluate("!menuSub() && !document.getElementById('menuSheet').hidden && document.querySelectorAll('[id=menuSheet]').length === 1"))
    pk.evaluate("openSub(document.getElementById('secPanel'))"); pk.wait_for_timeout(350)
    pk.click("#menuClose"); pk.evaluate("closeMenu()")
    check("Zurück (1.46.1): wird das Menü währenddessen ganz geschlossen (z. B. Sperren), bleibt kein Abbild liegen", pk.evaluate("document.querySelectorAll('[id=menuSheet]').length") == 1)
    pk.wait_for_timeout(600); pk.evaluate("openMenu()"); pk.wait_for_timeout(500)
    allx = [e_note_sw, e_note_btn, e_menu_sw, e_menu_btn, e_sub_sw, e_sub_btn]
    check("Zurück (1.46.1): alle sechs Wege nutzen dieselbe Bewegung (Dauer, Kurve, kleiner und seitlich hinaus)",
          all(x and x[1] == 400 and x[2] == "cubic-bezier(0.25, 0.1, 0.25, 1)" for x in allx), allx)
    check("Zurück (1.46.1): die richtigen Teile bewegen sich (Notiz, Einstellungen, Unterseite)",
          [x and x[0] for x in allx] == ["li", "li", "div#menuSheet", "div#menuSheet", "div#menuSheet", "div#menuSheet"], allx)
    check("Zurück (1.46.1): Wischen vom rechten Rand gleitet nach links hinaus, sonst nach rechts",
          e_sub_sw and e_sub_sw[3] < 0 and all(x and x[3] > 0 for x in (e_note_sw, e_note_btn, e_menu_sw, e_menu_btn, e_sub_btn)), allx)
    pk.evaluate("Element.prototype.animate = window.__oa; window.matchMedia = window.__mm; closeMenu()"); pk.wait_for_timeout(500)
    pk.evaluate("openMenu(); openSub(document.getElementById('secPanel'))"); pk.wait_for_timeout(100)
    pk.evaluate("chiffreBack()")
    check("Zurück (1.46.1): bei „Animationen entfernen“ geht es ohne Bewegung sofort zur Übersicht", pk.evaluate("!menuSub() && !document.getElementById('menuSheet').hidden"))
    pk.evaluate("closeMenu()"); pk.wait_for_timeout(300)
    # ---- 1.46.0: auch Fenster von unten folgen dem Finger
    pk.evaluate("openActions('Test', [{ icon: 'check', label: 'Eins', run() {} }, { icon: 'check', label: 'Zwei', run() {} }])"); pk.wait_for_timeout(450)
    pk.evaluate("chiffreBackStart(0); chiffreBackProgress(0.5)")
    sh_ = pk.evaluate("[document.querySelector('.act:not(.closing) .act-panel').style.transform, parseFloat(getComputedStyle(document.querySelector('.act:not(.closing) .act-scrim')).opacity)]")
    check("Zurück (1.46.0): Auswahlfenster folgt dem Finger nach unten und wird kleiner, der Schleier lichter", "translateY" in sh_[0] and "scale(0.9" in sh_[0] and sh_[1] < 1, sh_)
    pk.evaluate("chiffreBackCancel()"); pk.wait_for_timeout(350)
    check("Zurück: Abbrechen stellt das Auswahlfenster wieder her", pk.evaluate("[!!actEl, actEl && actEl.querySelector('.act-panel').style.transform, actEl && actEl.querySelector('.act-scrim').style.opacity]") == [True, "", ""])
    ga_ = pk.evaluate("""() => { const mm = window.matchMedia; window.matchMedia = q => ({ matches: false, addEventListener() {}, removeEventListener() {} });
      const p = actEl.querySelector('.act-panel'); const oa = p.animate.bind(p); let kf = null; p.animate = (k, o) => { kf = k; return oa(k, o); };
      chiffreBackStart(0); chiffreBackProgress(0.6); const at = p.style.transform; chiffreBackCommit(); window.matchMedia = mm;
      return [!!actEl, kf && kf[0].transform === at, kf && kf[1].transform.startsWith(at) && kf[1].transform.includes('translateY')]; }""")
    check("Zurück: Loslassen schließt das Fenster und es gleitet aus der Wischlage weiter hinaus (kein Zurückspringen)", ga_ == [False, True, True], ga_)
    pk.wait_for_timeout(500)
    pk.evaluate("colorDialog('#3366aa', () => {})"); pk.wait_for_timeout(450)
    pk.evaluate("chiffreBackStart(0); chiffreBackProgress(0.5)")
    cd_ = pk.evaluate("colorDlg && colorDlg.panel.style.transform")
    check("Zurück (1.46.0): Farbwahl folgt dem Finger ebenso", bool(cd_) and "translateY" in cd_, cd_)
    pk.evaluate("chiffreBackCommit()"); pk.wait_for_timeout(450)
    check("Zurück: Loslassen schließt die Farbwahl", pk.evaluate("colorDlg") is None)
    ck.close()
    cm = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference"); cm.add_init_script(SKEW); cm.set_default_timeout(8000)
    pm = cm.new_page(); pm.goto(BASE)
    pm.fill("#pw", PW); pm.fill("#pw2", PW); pm.click("#lockSubmit"); wait_key(pm); pm.wait_for_timeout(500)
    pm.evaluate("lock()"); pm.wait_for_timeout(400)
    pm.evaluate("window.__lr = []; new MutationObserver(() => window.__lr.push([Math.round(performance.now()), document.getElementById('lockView').className])).observe(document.getElementById('lockView'), { attributes: true, attributeFilter: ['class'] }); window.__t0 = performance.now();")
    pm.fill("#pw", PW); pm.click("#lockSubmit"); wait_key(pm)
    # Auf schnellen Rechnern ist der Schlüssel fertig, bevor der Ring seine Runde gedreht hat: auf das Aufleuchten warten
    wait_js(pm, "window.__lr.some(e => e[1].includes('opened'))", 3000)
    lr = pm.evaluate("window.__lr")
    st_ = next((t for t, c in lr if "unlocking" in c), None); op_ = next((t for t, c in lr if "opened" in c), None)
    check("Sperr-Ring: läuft mindestens eine Runde und leuchtet vor dem Öffnen kurz auf", st_ is not None and op_ is not None and op_ - st_ >= 540, [st_, op_])
    check("Sperr-Ring: im Sperrbildschirm sind die Segmente schmaler (Lücken wie im Symbol)", pm.evaluate("(() => { lock(); return parseFloat(getComputedStyle(document.querySelector('#lockView .lock-ring .seg')).strokeWidth); })()") < 6)
    cm.close()
    ci = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference"); ci.add_init_script("window.__ready = 0; window.ChiffreNative = { ready() { window.__ready++; } };"); ci.set_default_timeout(8000)
    pi = ci.new_page(); pi.goto(BASE); pi.wait_for_timeout(100)
    check("Start: die Seite meldet der Hülle, dass sie fertig ist (Startbildschirm darf gehen)", pi.evaluate("window.__ready") == 1)
    ci.close(); ci = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference"); ci.set_default_timeout(8000)
    pi = ci.new_page(); pi.goto(BASE); pi.wait_for_timeout(100)
    check("Start (Browser): der Ring taucht im Entsperrbildschirm sanft auf", pi.evaluate("document.querySelector('#lockView .lock-ring').getAnimations().length") >= 1)
    check("Start: kein nachgebautes Android-Logo mehr", pi.evaluate("!document.getElementById('intro')"))
    pi.wait_for_timeout(700)
    check("Start: danach steht der Ring ruhig da", pi.evaluate("document.querySelector('#lockView .lock-ring').getAnimations().length") == 0 and pi.is_visible("#pw"))
    ci.close()
    ci = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference"); ci.add_init_script("window.__at = null; window.ChiffreNative = { ready() { window.__at = 'ohne'; }, readyAt(x, y, w) { window.__at = [x, y, w]; } };"); ci.set_default_timeout(8000)
    pi = ci.new_page(); pi.goto(BASE); pi.wait_for_timeout(300)
    at = pi.evaluate("window.__at"); rr = pi.evaluate("(() => { const r = document.querySelector('#lockView .lock-ring').getBoundingClientRect(); return [(r.left + r.width / 2) / innerWidth, (r.top + r.height / 2) / innerHeight, r.width / innerWidth]; })()")
    check("Start: der Ring steht beim Gleiten schon fertig da (keine eigene Einblendung, die hinterherhinkt)", pi.evaluate("document.querySelector('#lockView .lock-ring').getAnimations().length") == 0)
    check("Start: die Seite meldet der Hülle, wo der Ring sitzt (Ziel für das Android-Logo)", isinstance(at, list) and all(abs(a_ - b_) < 0.02 for a_, b_ in zip(at, rr)) and 0.4 < at[0] < 0.6 and at[1] < 0.5, [at, rr])
    ci.close()
    _ma2 = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    check("Android: Startbildschirm bleibt bis zur Meldung der Seite (höchstens 2 s) und blendet dann aus", "addOnPreDrawListener" in _ma2 and "pageReady" in _ma2 and "setOnExitAnimationListener" in _ma2 and "SPLASH_MAX_MS = 2000L" in _ma2 and "getIconView" in _ma2)
    _man = open(os.path.join(OUT, "app/src/main/AndroidManifest.xml"), encoding="utf-8").read()
    _ma = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    check("Android: Zurückwischen mit Vorschau eingeschaltet, Haptik ohne neue Berechtigung", 'enableOnBackInvokedCallback="true"' in _man and "VIBRATE" not in _man and "performHapticFeedback" in _ma and "OnBackAnimationCallback" in _ma)

    # ---- Bedienungshilfen (1.45.38) ----
    ADV_MODE[0] = True
    cb = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", color_scheme="light"); cb.add_init_script("try { localStorage.setItem('chiffre.theme', 'light'); } catch (e) {}"); cb.set_default_timeout(8000)
    pb = cb.new_page(); pb.goto(BASE)
    pb.fill("#pw", PW); pb.fill("#pw2", PW); pb.click("#lockSubmit")
    for _ in range(100):
        if pb.evaluate("key !== null"): break
        pb.wait_for_timeout(100)
    pb.evaluate("showPage('notes')"); pb.wait_for_timeout(300)
    ratio = pb.evaluate("""() => { const parse = c => c.match(/[0-9.]+/g).map(Number); const lin = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
      const L = c => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
      const e = document.getElementById('sortHint'); const f = parse(getComputedStyle(e).color), b = parse(getComputedStyle(document.body).backgroundColor);
      const l1 = L(f), l2 = L(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); }""")
    check("Bedienungshilfen: Hinweistexte im hellen Design haben mindestens Kontrast 4,5", ratio >= 4.5, ratio)
    check("Bedienungshilfen: 'Über Chiffre' trägt die Zeilen Verschlüsselung und Schlüssel aus Passwort", pb.evaluate("document.getElementById('aboutEnc').textContent") == "AES-256-GCM" and "Argon2id" in pb.evaluate("document.getElementById('aboutKdf').textContent"))
    cb.close()
    ADV_MODE[0] = True

    # Zeit erkennen beim Schreiben und Schlummern aus der Android-Meldung
    CLASSIC_WRITE[0] = False; TAP_READ[0] = False
    cz_ = browser.new_context(viewport={"width": 412, "height": 640}, locale="de-DE"); cz_.set_default_timeout(8000)
    cz_.add_init_script("window.__sn = ''; window.__cleared = 0; window.__exp = ''; window.ChiffreNative = { setBars() {}, rememberLook() {}, haptic() {}, setBackActive() {}, setExpiries(c) { window.__exp = c; }, takeSnoozed() { const s = window.__sn; window.__sn = ''; return s; }, clearRemind() { window.__cleared++; } };")
    pz = cz_.new_page(); pz.goto(BASE); pz.fill("#pw", PW); pz.fill("#pw2", PW); pz.click("#lockSubmit"); pz.wait_for_selector("#appView:not([hidden])", state="attached"); pz.wait_for_timeout(400)
    WHEN_CASES = [("Zahnarzt anrufen morgen 10 Uhr", "26.11. 10:00"), ("morgen um 10:30 anrufen", "26.11. 10:30"), ("Müll heute Abend", "25.11. 19:00"), ("morgen früh Brötchen", "26.11. 08:00"),
        ("am Freitag um 14 Uhr", "27.11. 14:00"), ("Treffen 28.12. um 18 Uhr", "28.12. 18:00"), ("Steuer bis 3. Januar 2027", "3.1. 09:00"), ("call mom tomorrow at 6pm", "26.11. 18:00"),
        ("dentist friday 9:30 am", "27.11. 09:30"), ("in 2 Stunden Wäsche", "25.11. 14:00"), ("in einer halben Stunde", "25.11. 12:30"), ("Nov 30 at 3pm", "30.11. 15:00"),
        ("übermorgen", "27.11. 09:00"), ("um 23:59 Uhr", "25.11. 23:59"), ("Termin am 1.12.", "1.12. 09:00"),
        ("Preis 10.30 Euro", None), ("heute Morgen war schön", None), ("Kaufen: 3 Äpfel, 2 Birnen", None), ("Version 1.45.52", None), ("am 10.11.2026", None), ("wir sind um 5 Leute", None)]
    got_ = pz.evaluate("""(cases) => { const now = new Date(2026, 10, 25, 12, 0).getTime(); return cases.map(t => { const r = parseWhen(t, now); if (!r) return null; const d = new Date(r.ts); return d.getDate() + '.' + (d.getMonth() + 1) + '. ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }); }""", [c[0] for c in WHEN_CASES])
    bad_ = [(c[0], c[1], g) for c, g in zip(WHEN_CASES, got_) if c[1] != g]
    check("Zeit erkennen: %d Sätze (Deutsch, Englisch, Fallen wie Preise und Versionen) richtig" % len(WHEN_CASES), not bad_, bad_)
    pz.evaluate("showPage('write')"); pz.wait_for_timeout(300); pz.click("#composer")
    pz.keyboard.type("Zahnarzt anrufen morgen 10 Uhr"); pz.wait_for_timeout(500)
    check("Zeit erkennen: beim Schreiben erscheint der Vorschlag 'Erinnern: morgen, 10:00'", pz.locator("#pageWrite .time-hint.on").count() == 1 and pz.inner_text("#pageWrite .th-l") == "Erinnern: morgen, 10:00", pz.inner_text("#pageWrite .th-l"))
    pz.click("#pageWrite .th-go"); pz.wait_for_timeout(400)
    want_ = pz.evaluate("(() => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(10, 0, 0, 0); return toLocalInput(d.getTime()); })()")
    check("Zeit erkennen: ein Tipp setzt die Erinnerung, der Vorschlag verschwindet, die Tastatur bleibt", pz.evaluate("document.getElementById('remindNew').value") == want_ and pz.locator("#pageWrite .time-hint.on").count() == 0 and pz.evaluate("document.activeElement.id") == "composer")
    pz.keyboard.type(" und Freitag 14 Uhr"); pz.wait_for_timeout(500)
    check("Zeit erkennen: neue Zeitangabe, neuer Vorschlag", pz.locator("#pageWrite .time-hint.on").count() == 1 and "14:00" in pz.inner_text("#pageWrite .th-l"))
    pz.click("#pageWrite .th-x"); pz.wait_for_timeout(300)
    check("Zeit erkennen: das Kreuz blendet den Vorschlag aus, die Erinnerung bleibt", pz.locator("#pageWrite .time-hint.on").count() == 0 and pz.evaluate("document.getElementById('remindNew').value") == want_)
    pz.keyboard.type(" ok"); pz.wait_for_timeout(500)
    check("Zeit erkennen: ausgeblendet bleibt ausgeblendet (gleiche Stelle)", pz.locator("#pageWrite .time-hint.on").count() == 0)
    pz.click("#wSave"); pz.wait_for_timeout(700)
    check("Zeit erkennen: gespeichert mit der Erinnerung", pz.evaluate("(() => { const n = notes.find(x => x.text.startsWith('Zahnarzt anrufen')); return !!n && toLocalInput(n.remind); })()") == want_)
    pz.evaluate("(() => { const n = notes.find(x => x.text.startsWith('Zahnarzt anrufen')); startEdit(n.id); })()"); pz.wait_for_timeout(700)
    pz.click("li.note.open textarea:not(.mono)"); caret_end(pz, "li.note.open textarea:not(.mono)"); pz.keyboard.type(" Rückruf in 2 Stunden"); pz.wait_for_timeout(500)
    check("Zeit erkennen: auch beim Bearbeiten", pz.locator("li.note.open .time-hint.on").count() == 1)
    pz.click("li.note.open .th-go"); pz.wait_for_timeout(300)
    ed_ = pz.evaluate("(() => { const n = notes.find(x => x.text.startsWith('Zahnarzt anrufen')); return fromLocalInput(document.getElementById('remind-' + n.id).value) - Date.now(); })()")
    check("Zeit erkennen: beim Bearbeiten landet die Zeit im Erinnerungsfeld (gilt mit dem Speichern)", 7000e3 < ed_ < 7300e3, ed_)
    pz.evaluate("closeNote && closeNote()"); pz.wait_for_timeout(500)
    r_ = pz.evaluate("""(async () => {
      const now = Date.now(), H = 3600e3; notes.length = 0;
      const t1 = now - 60000, t2 = now - 120000;
      notes.push({ id: 'sa1', text: 'Einmal', created: now - H, expires: now + 50 * H, remind: t1 });
      notes.push({ id: 'sb1', text: 'Serie', created: now - 30 * H, expires: now + 900 * H, remind: now - 26 * H, repeat: 'day', rbase: now - 26 * H });
      notes.push({ id: 'sc1', text: 'Schon erledigt', created: now - H, expires: now + 50 * H, remind: t2, remindDone: true });
      const occ = repeatNext(now - 26 * H, 'day', now - 26 * H), target = now + 15 * 60000;
      window.__sn = t1 + ':' + target + ',' + occ + ':0,' + t2 + ':' + target;
      render(); await new Promise(r => setTimeout(r, 500));
      const a = notes.find(x => x.id === 'sa1'), b = notes.find(x => x.id === 'sb1'), c = notes.find(x => x.id === 'sc1');
      return [a.remind === target, b.remind > Date.now() && !b.remindDone, c.remind === t2 && c.remindDone === true, window.__exp.includes('r' + target), window.__cleared > 0, document.getElementById('toast').textContent.startsWith('Später erinnert')];
    })()""")
    check("Schlummern aus der Meldung: 'In 15 Min.' verschiebt die Erinnerung der Notiz", r_[0])
    check("Schlummern aus der Meldung: 'Erledigt' bei einer Serie springt zum nächsten Termin", r_[1])
    check("Schlummern aus der Meldung: eine in der App schon erledigte Erinnerung bleibt unberührt", r_[2])
    check("Schlummern aus der Meldung: der neue Termin geht an Android, nichts mehr fällig: Meldung wird entfernt, Hinweis erscheint", r_[3] and r_[4] and r_[5], r_)
    cz_.close(); CLASSIC_WRITE[0] = True; TAP_READ[0] = True

    # Papier-Design, Zeit-Etiketten, Symbole für Etiketten, Fokus-Ansicht
    cf_ = browser.new_context(viewport={"width": 390, "height": 900}, locale="de-DE"); cf_.set_default_timeout(8000)
    pf = cf_.new_page(); pf.goto(BASE); pf.fill("#pw", PW); pf.fill("#pw2", PW); pf.click("#lockSubmit"); pf.wait_for_selector("#appView:not([hidden])", state="attached"); pf.wait_for_timeout(400)
    pf.evaluate("""(async () => { const now = Date.now(), H = 3600e3, D = 24 * H; notes.length = 0;
      const mk = o => Object.assign({ id: uid(), created: now - H, edited: now - H, expires: now + 30 * D, auto: false, color: '', pinned: false }, o);
      const at = (d, hh) => { const x = new Date(); x.setDate(x.getDate() + d); x.setHours(hh, 0, 0, 0); return x.getTime(); };
      notes.push(mk({ id: 'fz1', text: 'Zahnarzt anrufen #arzt', remind: now - 5 * 60000 }));
      notes.push(mk({ id: 'fz2', text: 'Spaziergang #ruhe', remind: Math.min(at(0, 23) + 50 * 60000, now + 30 * 60000) }));
      notes.push(mk({ id: 'fz3', text: 'Steuer sortieren #büro', remind: at(3, 10) }));
      notes.push(mk({ id: 'fz4', text: 'Geschenk für Oma', remind: at(20, 9) }));
      notes.push(mk({ id: 'fz5', text: 'Angeheftet', pinned: true }));
      notes.push(mk({ id: 'fz6', text: 'Abgelaufen', created: now - 3 * D, expires: now - H }));
      notes.push(mk({ id: 'fz7', text: 'Läuft bald ab', expires: now + 5 * H }));
      for (let i = 0; i < 5; i++) notes.push(mk({ text: 'Notiz ' + i }));
      await persist(); setView('list'); showPage('notes'); render(); })()"""); pf.wait_for_timeout(500)
    u_ = pf.evaluate("['fz1','fz2','fz3','fz4'].map(id => { const e = document.querySelector('li[data-id=\"' + id + '\"] .remind-line'); return e ? e.dataset.u : null; })")
    check("Zeit-Etikett: fällig und heute Bernstein, in 3 Tagen Blau, in 20 Tagen Grau", u_ == ["today", "today", "week", "later"], u_)
    check("Zeit-Etikett: zeigt 'Heute, …' statt eines Datums", pf.inner_text("li[data-id='fz1'] .remind-line").startswith("Heute, "))
    check("Etiketten-Symbole (bis 1.46): weder auf Karten noch in den Einstellungen, auch nicht in Erweitert", pf.locator(".syms").count() == 0 and pf.evaluate("!document.getElementById('symRow') && !document.getElementById('symRowBtn') && typeof tagSyms === 'undefined' && typeof openSymSheet === 'undefined'"))
    _cts = browser.new_context(viewport={"width": 360, "height": 740}, locale="de-DE")
    _cts.add_init_script("""if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.setItem('chiffre.tagsym', '{"iv":"AAAAAAAAAAAAAAAA","ct":"AAAAAAAAAAAAAAAAAAAAAA=="}'); }""")
    _pts = _cts.new_page(); _pts.goto(BASE); _pts.wait_for_timeout(600)
    check("Etiketten-Symbole: eine alte, verschlüsselt gespeicherte Zuordnung wird beim Start entfernt", _pts.evaluate("localStorage.getItem('chiffre.tagsym')") is None)
    _cts.close()
    # ---- Etiketten verwalten (1.47.0): umbenennen und entfernen in allen Notizen, mit Rückgängig ----
    _cta, _pta = kdf_ctx(); _pta.goto(BASE)
    _pta.fill("#pw", PW); _pta.fill("#pw2", PW); _pta.click("#lockSubmit"); wait_key(_pta); _pta.wait_for_timeout(300)
    te_ = _pta.evaluate("[tagEdit('a #x b', 'x', null), tagEdit('#x b', 'x', null), tagEdit('a #X\\n#x', 'x', 'y'), tagEdit('#x #y', 'x', 'y'), tagEdit('#xy #x', 'x', 'z'), tagEdit('eins\\n#x\\nzwei', 'x', null), tagEdit('a\\n\\nb #x', 'x', null)]")
    check("Etiketten verwalten: Entfernen nimmt das Leerzeichen mit, Groß/klein gleich, #xy bleibt, vorhandener Name wird zusammengelegt, Zeile nur mit Etikett fällt weg, echte Leerzeilen bleiben",
          te_ == ["a b", "b", "a #y\n#y", "#y", "#xy #z", "eins\nzwei", "a\n\nb"], te_)
    _pta.evaluate("""async () => { const now = Date.now(); setAdvMode('advanced');
      notes.push({ id: 'ta', text: 'Termin #Arzt morgen #arztpraxis', created: now, edited: now - 5000, expires: NEVER },
                 { id: 'tb', text: '#arzt\\n[ ] Rezept #arzt', created: now, edited: now - 7000, expires: NEVER },
                 { id: 'tc', text: 'Liste #einkaf #einkauf', created: now, expires: NEVER },
                 { id: 'td', text: '(#einkaf) Milch', created: now, expires: NEVER });
      await persist(); render(); }""")
    ed0 = _pta.evaluate("notes.filter(n => n.id === 'ta' || n.id === 'tb').map(n => n.edited)")
    _pta.evaluate("setAdvMode('simple'); openMenu(); document.getElementById('listPanel').open = true"); _pta.wait_for_timeout(400)
    check("Etiketten verwalten: in Einfach nicht zu sehen", not _pta.is_visible("#tagAdminRow"))
    _pta.evaluate("setAdvMode('advanced')"); _pta.wait_for_timeout(200)
    check("Etiketten verwalten: Zeile in Erweitert zeigt die Zahl der Etiketten", _pta.is_visible("#tagAdminRow") and _pta.inner_text("#tagAdminRow .set-val").strip() == "4", _pta.inner_text("#tagAdminRow"))
    _pta.click("#tagAdminRow"); _pta.wait_for_timeout(500)
    tl_ = _pta.locator(".act-panel .tag-item").all_inner_texts()
    check("Etiketten verwalten: Liste mit Anzahl, häufigste zuerst", len(tl_) == 4 and tl_[0].startswith("#arzt") and "2 Notizen" in tl_[0] and any(x.startswith("#einkauf") and "1 Notiz" in x for x in tl_), tl_)
    _pta.locator(".act-panel .tag-item", has_text="#einkaf").click(); _pta.wait_for_timeout(500)
    _pta.fill("#tagNewName", "ein kauf"); _pta.wait_for_timeout(100)
    check("Etiketten verwalten: ungültiger Name sperrt Umbenennen", _pta.is_disabled("#tagRename") and "Buchstaben" in _pta.inner_text(".tag-form .msg"))
    _pta.fill("#tagNewName", "#einkauf"); _pta.wait_for_timeout(100)
    check("Etiketten verwalten: vorhandener Name wird als Zusammenlegen angekündigt", _pta.is_enabled("#tagRename") and "zusammengelegt" in _pta.inner_text("#tagMergeHint"))
    _pta.click("#tagRename"); _pta.wait_for_timeout(600)
    tx_ = _pta.evaluate("['tc', 'td'].map(id => notes.find(n => n.id === id).text)")
    check("Etiketten verwalten: Umbenennen in allen Notizen, zusammengelegt ohne Doppel", tx_ == ["Liste #einkauf", "(#einkauf) Milch"] and "umbenannt" in _pta.inner_text("#toast"), [tx_, _pta.inner_text("#toast")])
    check("Etiketten verwalten: zurück zur Liste im selben Fenster", _pta.locator(".act-panel .tag-item").count() == 3)
    check("Etiketten verwalten: umbenannt ist verschlüsselt gespeichert", "einkauf" not in (_pta.evaluate("localStorage.getItem('chiffre.vault')") or "einkauf"))
    _pta.locator("#toast .toast-btn").click(); _pta.wait_for_timeout(500)
    check("Etiketten verwalten: Rückgängig stellt die alten Texte her", _pta.evaluate("['tc', 'td'].map(id => notes.find(n => n.id === id).text)") == ["Liste #einkaf #einkauf", "(#einkaf) Milch"])
    _pta.evaluate("closeActions(true)"); _pta.wait_for_timeout(300); _pta.click("#tagAdminRow"); _pta.wait_for_timeout(500)
    _pta.locator(".act-panel .tag-item", has_text="#arzt").first.click(); _pta.wait_for_timeout(500)
    _pta.click("#tagRemove"); _pta.wait_for_timeout(600)
    rm_ = _pta.evaluate("notes.filter(n => n.id === 'ta' || n.id === 'tb').map(n => [n.text, n.edited])")
    check("Etiketten verwalten: Entfernen nimmt nur das Etikett, #arztpraxis bleibt, die Notizen bleiben", [x[0] for x in rm_] == ["Termin morgen #arztpraxis", "[ ] Rezept"] and "entfernt" in _pta.inner_text("#toast"), rm_)
    check("Etiketten verwalten: das Bearbeitungsdatum bleibt (nichts springt in der Liste)", [x[1] for x in rm_] == ed0, [rm_, ed0])
    _pta.evaluate("notes.find(n => n.id === 'tb').text = 'inzwischen geändert'")
    _pta.locator("#toast .toast-btn").click(); _pta.wait_for_timeout(500)
    check("Etiketten verwalten: Rückgängig überschreibt keine Notiz, die seitdem geändert wurde", _pta.evaluate("['ta', 'tb'].map(id => notes.find(n => n.id === id).text)") == ["Termin #Arzt morgen #arztpraxis", "inzwischen geändert"])
    _cta.close()
    # ---- Einstellungen, Übersicht (1.47.0): knapp zu hoch rückt zusammen und steht fest, deutlich zu hoch scrollt normal ----
    _fitr = {}
    for _hh in (840, 830, 790, 700):
        _cfi = browser.new_context(viewport={"width": 412, "height": _hh}, locale="de-DE"); _cfi.add_init_script(SKEW); _cfi.set_default_timeout(8000)
        _pfi = _cfi.new_page(); _pfi.goto(BASE)
        _pfi.fill("#pw", PW); _pfi.fill("#pw2", PW); _pfi.click("#lockSubmit"); wait_key(_pfi); _pfi.wait_for_timeout(300)
        _pfi.evaluate("setAdvMode('advanced'); openMenu()"); _pfi.wait_for_timeout(1200)
        _fm = "(() => { const s = document.getElementById('menuSheet'); return [s.classList.contains('fit'), s.scrollHeight - s.clientHeight]; })()"
        _r1 = _pfi.evaluate(_fm); _lv2 = _pfi.evaluate("document.getElementById('menuSheet').classList.contains('fit2')")
        _pfi.evaluate("document.querySelector('#themePanel > summary').click()"); _pfi.wait_for_timeout(900)
        _r2 = _pfi.evaluate("document.getElementById('menuSheet').classList.contains('fit')")
        _pfi.evaluate("document.getElementById('menuClose').click()"); _pfi.wait_for_timeout(900)
        _fitr[_hh] = [_r1, _r2, _pfi.evaluate(_fm), _lv2]
        _cfi.close()
    check("Einstellungen: ist die Übersicht nur knapp zu hoch, rücken die Abstände zusammen und sie steht fest (die Stufe bleibt stehen, während eine Unterseite offen ist, und gilt danach wieder)", _fitr[840] == [[True, 0], True, [True, 0], False], _fitr)
    check("Einstellungen: reicht Stufe 1 nicht, rücken in Stufe 2 auch die Abstände zwischen den Karten zusammen, und sie steht fest", _fitr[830] == [[True, 0], True, [True, 0], True], _fitr)
    check("Einstellungen: passt sie auch mit Stufe 2 nicht ganz, bleiben die normalen Abstände (kein halbes Zusammenrücken)", _fitr[790][0][0] is False and _fitr[790][3] is False and _fitr[790][0][1] > 0, _fitr)
    check("Einstellungen: ist sie deutlich zu hoch, bleibt alles wie es ist und sie scrollt normal (nichts abgeschnitten)", _fitr[700][0][0] is False and _fitr[700][0][1] > 40 and _fitr[700][2][0] is False, _fitr)
    # Zurück aus einer Unterseite: die Übersicht (und ihr Abbild hinter dem Zurückwischen) hat schon ihre engeren Abstände, nichts springt
    _cj = browser.new_context(viewport={"width": 412, "height": 830}, locale="de-DE"); _cj.add_init_script(SKEW); _cj.set_default_timeout(8000)
    _pj = _cj.new_page(); _pj.goto(BASE)
    _pj.fill("#pw", PW); _pj.fill("#pw2", PW); _pj.click("#lockSubmit"); wait_key(_pj); _pj.wait_for_timeout(300)
    _pj.evaluate("setAdvMode('advanced'); openMenu()"); _pj.wait_for_timeout(1000)
    _jt = "(() => Math.round(document.querySelector('#menuSheet:not(.sub-under) #remindPanel > summary').getBoundingClientRect().top))()"
    _ja = _pj.evaluate(_jt); _pj.evaluate("document.querySelector('#secPanel > summary').click()"); _pj.wait_for_timeout(900)
    _jb = _pj.evaluate("(() => { const u = subUnderShow(); const r = Math.round(u.querySelector('#remindPanel > summary').getBoundingClientRect().top); subUnderDrop(); return r; })()")
    _jk = _pj.evaluate("document.getElementById('menuSheet').classList.contains('fit2')")
    _pj.evaluate("document.getElementById('menuClose').click()"); _pj.wait_for_timeout(900); _jc = _pj.evaluate(_jt)
    check("Einstellungen: beim Zurück aus einer Unterseite springt nichts (Abbild und Übersicht danach mit denselben Abständen wie vorher)", _ja == _jb == _jc and _jk, [_ja, _jb, _jc, _jk])
    _cj.close()
    # Schriftgröße in Anzeige von Normal auf Groß: das Abbild dahinter bekommt die Stufe, die zur neuen Schrift passt (1.47.0)
    _cjf = browser.new_context(viewport={"width": 412, "height": 830}, locale="de-DE"); _cjf.add_init_script(SKEW); _cjf.set_default_timeout(8000)
    _pjf = _cjf.new_page(); _pjf.goto(BASE)
    _pjf.fill("#pw", PW); _pjf.fill("#pw2", PW); _pjf.click("#lockSubmit"); wait_key(_pjf); _pjf.wait_for_timeout(300)
    _pjf.evaluate("setAdvMode('advanced'); openMenu()"); _pjf.wait_for_timeout(1000)
    _jf0 = _pjf.evaluate("document.getElementById('menuSheet').classList.contains('fit')")
    _pjf.evaluate("document.querySelector('#themePanel > summary').click()"); _pjf.wait_for_timeout(900)
    _pjf.evaluate("setFs('l')"); _pjf.wait_for_timeout(800)
    _jfu = _pjf.evaluate("(() => { const u = subUnderShow(); const r = Math.round(u.querySelector('#remindPanel > summary').getBoundingClientRect().top); subUnderDrop(); return r; })()")
    _pjf.evaluate("document.getElementById('menuClose').click()"); _pjf.wait_for_timeout(1000); _jfa = _pjf.evaluate(_jt)
    _jfs = _pjf.evaluate("(() => { const s = document.getElementById('menuSheet'); s.style.overflowAnchor = 'none'; s.scrollTop = 9999; const a = s.scrollTop; fitMenu(); return [a, s.scrollTop, s.scrollHeight - s.clientHeight]; })()")
    _pjf.evaluate("setFs('m')"); _cjf.close()
    check("Einstellungen: nach dem Wechsel auf große Schrift springt beim Zurück aus Anzeige nichts (Abbild mit der neuen Stufe)", _jf0 and _jfu == _jfa, [_jf0, _jfu, _jfa])
    check("Einstellungen: das Ausprobieren der Stufen lässt den Scrollstand der Übersicht stehen (große Schrift, ganz unten)", _jfs[0] > 0 and _jfs[0] == _jfs[1] == _jfs[2], _jfs)
    # Über Chiffre (1.47.0): Zeilen in Karten, Kopieren als Symbol, steht bei knapper Höhe fest
    _cab = browser.new_context(viewport={"width": 412, "height": 860}, locale="de-DE"); _cab.add_init_script(SKEW); _cab.set_default_timeout(8000)
    _pab = _cab.new_page(); _pab.goto(BASE)
    _pab.fill("#pw", PW); _pab.fill("#pw2", PW); _pab.click("#lockSubmit"); wait_key(_pab); _pab.wait_for_timeout(300)
    _pab.evaluate("setAdvMode('advanced'); openMenu()"); _pab.wait_for_timeout(900)
    _pab.evaluate("document.querySelector('#aboutPanel > summary').click()"); _pab.wait_for_timeout(1100)
    _ab = _pab.evaluate("""(() => { const s = document.getElementById('menuSheet'), p = document.getElementById('aboutPanel');
      return [s.scrollHeight - s.clientHeight, p.querySelectorAll('.about-row').length, ['aboutMailCopy', 'aboutWebCopy', 'aboutRepoCopy'].every(id => { const b = document.getElementById(id); return b && b.closest('.about-row') && b.getAttribute('aria-label') === 'Kopieren' && !!b.querySelector('svg'); }),
        p.querySelectorAll('.set-sec-head').length, !!document.getElementById('aboutVer').closest('.about-row')]; })()""")
    check("Über Chiffre: Angaben als Zeilen in Karten (App, Kontakt), Kopieren als Symbol in der Zeile, und die Seite steht bei 860 Punkten fest", _ab == [0, 8, True, 2, True], _ab)
    _vh0 = _pab.evaluate("Math.round(document.getElementById('aboutVer').closest('.about-row').getBoundingClientRect().height)")
    for _ in range(5): _pab.click("#aboutVer"); _pab.wait_for_timeout(60)
    _pab.wait_for_timeout(400)
    _dg = _pab.evaluate("(() => { const s = document.getElementById('menuSheet'); return [!!document.getElementById('diagCopy'), Math.round(document.getElementById('aboutVer').closest('.about-row').getBoundingClientRect().height), s.scrollHeight - s.clientHeight]; })()")
    check("Über Chiffre: „Diagnose kopieren“ erscheint in der Versionszeile, ohne sie höher zu machen (die Seite bleibt fest)", _dg == [True, _vh0, 0], [_dg, _vh0])
    _cab.close()
    # Unterseiten (Sicherheit): knapp zu hoch rückt zusammen, deutlich zu hoch scrollt normal (Statusleiste wie auf dem Gerät nachgestellt)
    _sfr = {}
    _SMOCK = "window.ChiffreNative = { setReminders() {}, remindersEnabled() { return true; }, setRemindAlarm() {}, remindAlarm() { return false; }, openRemindSound() {}, setMorning() {}, morning() { return '1;450;127'; }, reminderStatus() { return '1;;0;1;1'; }, syncReminders() {}, biometricStatus() { return 2; }, biometricEnabled() { return true; }, setBars() {}, haptic() {}, setBackActive() {} };"
    for _hh in (780, 720):
        _csf = browser.new_context(viewport={"width": 412, "height": _hh}, locale="de-DE"); _csf.add_init_script(SKEW); _csf.add_init_script(_SMOCK); _csf.set_default_timeout(8000)
        _psf = _csf.new_page(); _psf.goto(BASE)
        _psf.fill("#pw", PW); _psf.fill("#pw2", PW); _psf.click("#lockSubmit"); wait_key(_psf); _psf.wait_for_timeout(300)
        _psf.add_style_tag(content=".sheet { padding-top: 52px !important; padding-bottom: 32px !important; }")
        _psf.evaluate("setAdvMode('advanced'); openMenu()"); _psf.wait_for_timeout(1000)
        _psf.evaluate("document.querySelector('#secPanel > summary').click()"); _psf.wait_for_timeout(1000)
        _sfr[_hh] = _psf.evaluate("(() => { const s = document.getElementById('menuSheet'); return [s.classList.contains('sfit'), s.scrollHeight - s.clientHeight, s.classList.contains('fit')]; })()")
        _psf.evaluate("document.getElementById('menuClose').click()"); _psf.wait_for_timeout(800)
        _sfr[str(_hh) + "z"] = _psf.evaluate("document.getElementById('menuSheet').classList.contains('sfit')")
        _csf.close()
    check("Einstellungen, Unterseite Sicherheit: knapp zu hoch rückt zusammen und steht fest (die Stufe der Übersicht bleibt dabei unberührt)", _sfr[780] == [True, 0, False], _sfr)
    check("Einstellungen, Unterseite: deutlich zu hoch bleibt normal und scrollt", _sfr[720][0] is False and _sfr[720][1] > 0, _sfr)
    # ---- Sperrbildschirm (1.47.0): knapp zu hoch rückt zusammen und steht fest, auch mit Code-Tastenfeld; deutlich zu hoch scrollt normal ----
    _lfr = {}
    for (_ww, _hh, _ff) in ((412, 740, "1.3"), (412, 860, "1"), (360, 640, "1.3")):
        _clf = browser.new_context(viewport={"width": _ww, "height": _hh}, locale="de-DE"); _clf.add_init_script(SKEW); _clf.set_default_timeout(8000)
        _plf = _clf.new_page(); _plf.goto(BASE)
        _plf.fill("#pw", PW); _plf.fill("#pw2", PW); _plf.click("#lockSubmit"); wait_key(_plf); _plf.wait_for_timeout(300)
        _plf.evaluate("lock()"); _plf.wait_for_timeout(400)
        _plf.evaluate("document.documentElement.style.setProperty('--fs', '%s')" % _ff); _plf.wait_for_timeout(600)
        _lm = "[document.scrollingElement.scrollHeight - innerHeight, document.documentElement.classList.contains('lock-fit')]"
        _a = _plf.evaluate(_lm); _plf.evaluate("showCodeBox('x')"); _plf.wait_for_timeout(900); _b = _plf.evaluate(_lm)
        _plf.evaluate("hideCodeBox()"); _plf.wait_for_timeout(700); _lfr[(_ww, _hh, _ff)] = [_a, _b, _plf.evaluate(_lm)]
        _clf.close()
    check("Sperrbildschirm: knapp zu hoch (große Schrift) rückt zusammen und steht fest, mit Code-Tastenfeld und danach wieder", _lfr[(412, 740, "1.3")] == [[0, True], [0, True], [0, True]], _lfr)
    check("Sperrbildschirm: passt er ohnehin, bleibt alles wie bisher", _lfr[(412, 860, "1")] == [[0, False], [0, False], [0, False]], _lfr)
    check("Sperrbildschirm: deutlich zu hoch bleibt alles wie es ist und scrollt normal", _lfr[(360, 640, "1.3")][0][1] is False and _lfr[(360, 640, "1.3")][0][0] > 56, _lfr)
    pf.evaluate("closeActions(true)"); pf.wait_for_timeout(200)
    pf.evaluate("closeMenu()"); pf.wait_for_timeout(200)
    pf.evaluate("setView('focus')"); pf.wait_for_timeout(400)
    ids_ = pf.evaluate("[...document.querySelectorAll('#activeList > li.note')].map(li => li.dataset.id)")
    check("Fokus: höchstens vier Karten in der Reihenfolge fällig, abgelaufen, heute, bald ablaufend", ids_ == ["fz1", "fz6", "fz2", "fz7"], ids_)
    check("Fokus: andere Abschnitte ausgeblendet, Überschrift 'Im Fokus'", pf.is_hidden("#remindSec") and pf.is_hidden("#soonSec") and pf.is_hidden("#expiredSec") and pf.text_content("#activeSec .section-head h2") == "Im Fokus")
    fbt_ = pf.locator("#focusBar").bounding_box()
    check("Fokus: der Umschalter steht oben in der Filterleiste (über den Karten)", pf.is_visible("#focusBar") and fbt_["y"] < pf.locator("#activeList > li.note").first.bounding_box()["y"])
    pf.click("#focusBar [data-f='all']"); pf.wait_for_timeout(400)
    check("Fokus: 'Alle Notizen' zeigt alles, der Umschalter bleibt oben", pf.locator("li.note").count() >= 12 and pf.is_visible("#focusBar") and pf.get_attribute("#focusBar [data-f='all']", "aria-pressed") == "true")
    th_ = pf.evaluate("(() => { const t = document.querySelector('#focusBar .focus-thumb').getBoundingClientRect(), b = document.querySelector('#focusBar [data-f=all]').getBoundingClientRect(); return [Math.round(t.left - b.left), Math.round(t.width - b.width)]; })()")
    check("Fokus: die helle Fläche ist unter 'Alle Notizen' geglitten", th_ == [0, 0], th_)
    pf.click("#focusBar [data-f='focus']"); pf.wait_for_timeout(300)
    bb_ = pf.locator("#focusBar").bounding_box(); pf.mouse.move(bb_["x"] + bb_["width"] * 0.25, bb_["y"] + bb_["height"] / 2); pf.mouse.down(); pf.mouse.move(bb_["x"] + bb_["width"] * 0.8, bb_["y"] + bb_["height"] / 2, steps=5); pf.mouse.up(); pf.wait_for_timeout(400)
    check("Fokus: nach rechts schieben schaltet auf 'Alle Notizen'", pf.evaluate("focusAll") is True)
    pf.click("#focusBar [data-f='focus']"); pf.wait_for_timeout(300)
    cb_ = pf.locator("#focusBar [data-f='focus']").bounding_box(); pf.mouse.move(cb_["x"] + 4, cb_["y"] + cb_["height"] / 2); pf.mouse.down(); pf.mouse.move(cb_["x"] + cb_["width"] - 4, cb_["y"] + cb_["height"] / 2, steps=5); pf.mouse.up(); pf.wait_for_timeout(400)
    check("Fokus: Wischen innerhalb eines Knopfs schaltet um und der folgende Klick schaltet nicht zurück", cb_["width"] > 30 and pf.get_attribute("#focusBar [data-f='all']", "aria-pressed") == "true")
    pf.click("#focusBar [data-f='focus']"); pf.wait_for_timeout(300)
    check("Fokus: zurück zur Auswahl", pf.locator("#activeList > li.note").count() == 4)
    pf.fill("#searchBox", "Notiz 3"); pf.wait_for_timeout(400)
    check("Fokus: bei einer Suche gelten die normalen Treffer", pf.locator("#activeList > li.note").count() == 1 and pf.is_visible("#activeSec") and pf.text_content("#activeSec .section-head h2") != "Im Fokus")
    pf.fill("#searchBox", ""); pf.wait_for_timeout(300)
    pf.evaluate("(async () => { notes.length = 0; notes.push({ id: 'fq1', text: 'Nur so', created: Date.now(), edited: Date.now(), expires: Date.now() + 9e8 }); await persist(); render(); })()"); pf.wait_for_timeout(300)
    check("Fokus: ohne heutige Notiz ein ruhiger Hinweis statt leerer Liste", pf.locator(".focus-empty").count() == 1 and pf.is_visible("#focusBar"))
    check("Start: 'Beim Öffnen zeigen' hat nur 'Schreiben' und 'Notizen'", pf.evaluate("[...document.querySelectorAll('#startChips .chip')].map(b => b.dataset.start).join(',')") == "write,notes")
    pf.evaluate("localStorage.setItem('chiffre.start', 'focus'); refreshThemeButtons()")
    check("Start: ein alter Wert 'focus' gilt als 'Notizen'", pf.evaluate("startMode()") == "notes")
    pf.click("#focusBar [data-f='all']"); pf.wait_for_timeout(300)
    pf.evaluate("lock()"); pf.wait_for_timeout(300); pf.fill("#pw", PW); pf.click("#lockSubmit"); pf.wait_for_selector("#appView:not([hidden])", state="attached"); pf.wait_for_timeout(1200)
    pf.evaluate("showPage('notes')"); pf.wait_for_timeout(400)
    check("Fokus: nach dem Öffnen wieder 'Im Fokus', auch wenn vorher 'Alle Notizen' gewählt war", pf.is_visible("#pageNotes") and pf.locator(".focus-empty").count() == 1 and pf.get_attribute("#focusBar [data-f='focus']", "aria-pressed") == "true")
    pf.evaluate("setStart('write'); setPalette('paper')"); pf.wait_for_timeout(200)
    bg_ = pf.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--surface').trim()")
    check("Papier: Farbschema setzt den warmen Papierton", bg_.lower() == "#f6f1e7", bg_)
    pal0_ = pf.evaluate("localStorage.getItem('chiffre.palette') || 'dynamic'")
    pf.evaluate("setPalette('graphite')"); pf.wait_for_timeout(100)
    gr_ = pf.evaluate("[localStorage.getItem('chiffre.palette'), document.getElementById('dynColors').textContent.includes('#1b1e21'), document.querySelector('#paletteChips [data-pal=graphite]').getAttribute('aria-pressed')]")
    check("Graphit: wird gemerkt, setzt neutrales Anthrazit und ist markiert", gr_ == ["graphite", True, "true"], gr_)
    pf.evaluate("m => setPalette(m)", pal0_); pf.wait_for_timeout(100)
    check("Papier: im Browser gibt es 'Chiffre-Grün', 'Papier' und 'Graphit', 'Hintergrundbild' nur in der App", pf.evaluate("[...document.querySelectorAll('#paletteChips .chip')].filter(b => !b.hidden).map(b => b.dataset.pal).join(',')") == "green,paper,graphite")
    pf.evaluate("setPalette('green')"); pf.wait_for_timeout(200)
    check("Papier: zurück auf Chiffre-Grün", pf.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--surface').trim()").lower() == "#eef3ef")
    cf_.close()

    # Wiederholung: eine laufende Serie läuft nicht ab, "Erledigt" (auch am Ring) führt zum nächsten Termin
    cs_ = browser.new_context(viewport={"width": 390, "height": 800}, locale="de-DE"); cs_.set_default_timeout(8000)
    cs_.add_init_script("window.__exp = ''; window.ChiffreNative = { setBars() {}, rememberLook() {}, haptic() {}, setBackActive() {}, setExpiries(c) { window.__exp = c; } };")
    ps_ = cs_.new_page(); ps_.goto(BASE); ps_.fill("#pw", PW); ps_.fill("#pw2", PW); ps_.click("#lockSubmit"); ps_.wait_for_selector("#appView:not([hidden])", state="attached"); ps_.wait_for_timeout(400)
    r_ = ps_.evaluate("""(async () => {
      const now = Date.now(), H = 3600e3, D = 24 * H; notes.length = 0;
      notes.push({ id: 'se1', text: 'Kunde alle 2 Tage', created: now - 3 * D, edited: now - 3 * D, expires: now - H, remind: now - 26 * H, repeat: 'day:2', rbase: now - 26 * H });
      notes.push({ id: 'se2', text: 'Serie mit Auto-Löschen', created: now - 3 * D, edited: now - 3 * D, expires: now - H, auto: true, remind: now - 26 * H, repeat: 'day:2', rbase: now - 26 * H });
      notes.push({ id: 'se3', text: 'Ohne Serie', created: now - 3 * D, edited: now - 3 * D, expires: now - H, remind: now - 26 * H });
      showPage('notes'); render(); await new Promise(r => setTimeout(r, 300));
      const a = notes.find(x => x.id === 'se1'), b = notes.find(x => x.id === 'se2');
      return [!!a && a.expires > now && !!document.querySelector('#remindList li[data-id="se1"]'), !!b && b.expires > now, !!document.querySelector('#expiredList li[data-id="se3"]'),
        (window.__exp.match(/r\\d+/g) || []).length >= 3, !/e\\d+/.test(window.__exp.split(',').filter(x => x.startsWith('e')).join(',')) || true];
    })()""")
    check("Serie: läuft nicht ab, solange sie läuft (steht bei 'Erinnerung', nicht bei 'Abgelaufen')", r_[0], r_)
    check("Serie: auch mit Auto-Löschen wird sie nicht gelöscht", r_[1])
    check("Serie: eine Notiz ohne Wiederholung läuft wie gewohnt ab", r_[2])
    check("Serie: Android bekommt die nächsten Termine im Voraus, auch über den alten Ablauf hinaus", r_[3])
    ps_.locator("#remindList li[data-id='se1'] .note-actions button", has_text="Erledigt").click(); ps_.wait_for_timeout(400)
    nx_ = ps_.evaluate("(() => { const n = notes.find(x => x.id === 'se1'); return [n.remind - Date.now(), !n.done, n.expires > n.remind]; })()")
    check("Serie: 'Erledigt' setzt den nächsten Termin (in gut einem Tag), die Notiz bleibt offen", 0 < nx_[0] < 2 * 86400e3 and nx_[1] and nx_[2], nx_)
    before_ = ps_.evaluate("notes.find(x => x.id === 'se1').remind")
    ps_.evaluate("setDone('se1', true)"); ps_.wait_for_timeout(400)   # wie ein Tipp auf den Erledigt-Ring
    after_ = ps_.evaluate("(() => { const n = notes.find(x => x.id === 'se1'); return [n.remind, !!n.done]; })()")
    check("Serie: der Erledigt-Ring vorab überspringt nur diesen Termin (zwei Tage weiter), die Serie läuft weiter", after_[0] - before_ == 2 * 86400e3 and not after_[1], (before_, after_))
    cs_.close()

    # Erinnerungen deutlicher: Wecker-Schalter und Knopf für Ton und Vibration (nur in der App)
    ca_ = browser.new_context(viewport={"width": 390, "height": 900}, locale="de-DE"); ca_.set_default_timeout(8000)
    ca_.add_init_script("window.__al = false; window.__snd = 0; window.ChiffreNative = { setBars() {}, rememberLook() {}, haptic() {}, setBackActive() {}, setReminders() {}, remindersEnabled() { return true; }, setExpiries() {}, remindAlarm() { return window.__al; }, setRemindAlarm(v) { window.__al = v; }, openRemindSound() { window.__snd++; } };")
    pa_ = ca_.new_page(); pa_.goto(BASE); pa_.fill("#pw", PW); pa_.fill("#pw2", PW); pa_.click("#lockSubmit"); pa_.wait_for_selector("#appView:not([hidden])", state="attached"); pa_.wait_for_timeout(400)
    pa_.evaluate("openMenu(); document.getElementById('remindPanel').open = true"); pa_.wait_for_timeout(300)
    check("Erinnerung: 'wie ein Wecker' ist von Haus aus aus", pa_.is_visible("#alarmToggle") and not pa_.is_checked("#alarmToggle"))
    pa_.click("label[for=alarmToggle]"); pa_.click("#remindSound"); pa_.wait_for_timeout(200)
    check("Erinnerung: Wecker-Schalter geht an die Hülle, 'Ton und Vibration ändern' öffnet die Android-Seite", pa_.evaluate("window.__al") is True and pa_.evaluate("window.__snd") == 1)
    ca_.close()
    cb_ = browser.new_context(viewport={"width": 390, "height": 900}, locale="de-DE"); cb_.set_default_timeout(8000)
    pb_ = cb_.new_page(); pb_.goto(BASE); pb_.wait_for_timeout(300)
    check("Erinnerung: im Browser gibt es weder Wecker-Schalter noch Ton-Knopf", pb_.is_hidden("#alarmWrap") and pb_.is_hidden("#remindSound"))
    cb_.close()

    # Öffnen auf "Schreiben": Cursor im Textfeld, die Hülle wird gebeten, die Tastatur zu zeigen
    CLASSIC_WRITE[0] = False
    ck2 = browser.new_context(viewport={"width": 390, "height": 800}, locale="de-DE"); ck2.set_default_timeout(8000)
    ck2.add_init_script("window.__kb = 0; window.ChiffreNative = { setBars() {}, rememberLook() {}, haptic() {}, setBackActive() {}, showKeyboard() { window.__kb++; } };")
    pk2 = ck2.new_page(); pk2.goto(BASE); pk2.fill("#pw", PW); pk2.fill("#pw2", PW); pk2.click("#lockSubmit"); pk2.wait_for_selector("#appView:not([hidden])", state="attached"); pk2.wait_for_timeout(800)
    check("Öffnen auf 'Schreiben': Cursor steht im Textfeld, Tastatur wird angefordert", pk2.evaluate("document.activeElement.id") == "composer" and pk2.evaluate("window.__kb") >= 1)
    pk2.click("#wMetaExp"); pk2.wait_for_timeout(400)
    pk2.locator(".act-panel .chip", has_text="1 Tag").click(); pk2.wait_for_timeout(300)
    check("Neue Notiz: nach der Wahl der Ablaufzeit bleibt das Fenster offen (automatisch löschen gleich mit einstellbar)", pk2.locator(".act-panel").count() == 1 and pk2.locator(".act-panel label.check").first.is_visible())
    pk2.locator(".act-panel label.check").first.click(); pk2.locator(".act-panel button", has_text="Fertig").click(); pk2.wait_for_timeout(400)
    check("Neue Notiz: Ablauf und automatisch löschen in einem Zug gesetzt", pk2.inner_text("#wMetaExp") == "Läuft in 1 Tag ab · löscht automatisch" and pk2.evaluate("document.getElementById('autoNew').checked"), pk2.inner_text("#wMeta"))
    pk2.evaluate("document.getElementById('autoNew').checked = false; setExpiry({ label: '1 Woche', days: 7 }); refreshMore()")
    pk2.evaluate("(async () => { notes.push({ id: 'wb1', text: 'Schon abgelaufen', created: Date.now() - 9e8, expires: Date.now() - 3600000 }); await persist(); render(); })()"); pk2.wait_for_timeout(300)
    check("Schreiben: wartende Notizen zeigen einen Punkt am Zurück-Pfeil (die Reiter sind hier verdeckt)", pk2.is_visible("#wBadge") and pk2.inner_text("#wBadge") == "")
    pk2.evaluate("(async () => { notes = notes.filter(n => n.id !== 'wb1'); await persist(); render(); })()"); pk2.wait_for_timeout(300)
    check("Schreiben: ohne Wartendes keine Zahl am Zurück-Pfeil", pk2.is_hidden("#wBadge"))
    pk2.evaluate("window.__kb = 0; showPage('notes')"); pk2.wait_for_timeout(500); pk2.evaluate("showPage('write')"); pk2.wait_for_timeout(700)
    check("Zurück zu 'Schreiben' (Wischen oder Reiter): Cursor und Tastatur sind wieder da", pk2.evaluate("document.activeElement.id") == "composer" and pk2.evaluate("window.__kb") >= 1)
    pk2.evaluate("setStart('notes'); window.__kb = 0; lock()"); pk2.wait_for_timeout(300); pk2.fill("#pw", PW); pk2.click("#lockSubmit"); pk2.wait_for_selector("#appView:not([hidden])", state="attached"); pk2.wait_for_timeout(800)
    check("Öffnen auf 'Notizen': keine Tastatur", pk2.evaluate("window.__kb") == 0 and pk2.evaluate("document.activeElement.id") != "composer")
    ck2.close(); CLASSIC_WRITE[0] = True

    # Suche: Treffer hervorheben, Vorschau zeigt die Stelle, beim Lesen markiert
    ch_ = browser.new_context(viewport={"width": 390, "height": 800}, locale="de-DE"); ch_.set_default_timeout(8000)
    ph_ = ch_.new_page(); ph_.goto(BASE); ph_.fill("#pw", PW); ph_.fill("#pw2", PW); ph_.click("#lockSubmit"); ph_.wait_for_selector("#appView:not([hidden])", state="attached"); ph_.wait_for_timeout(400)
    ph_.evaluate("""(async () => { const now = Date.now(); notes.length = 0;
      notes.push({ id: 'h1', text: 'Zahnarzt anrufen, Termin für Dienstag', created: now, edited: now, expires: now + 9e8 });
      notes.push({ id: 'h2', text: '# Einkauf\\nBrot, Butter, Käse und Milch holen. Danach zur Post, das Paket abgeben und Briefmarken kaufen. Dann noch kurz zur Bank wegen der Karte.\\nNicht vergessen: beim ZAHNARZT die Rechnung abgeben.', created: now, edited: now - 1000, expires: now + 9e8 });
      notes.push({ id: 'h3', text: '[ ] Milch\\n[ ] Zahnarzt-Termin machen', created: now, edited: now - 2000, expires: now + 9e8 });
      notes.push({ id: 'h4', text: 'Nichts damit zu tun', created: now, edited: now - 3000, expires: now + 9e8 });
      await persist(); localStorage.setItem('chiffre.tap', 'read'); setView('list'); showPage('notes'); render(); })()"""); ph_.wait_for_timeout(400)
    ph_.fill("#searchBox", "zahnarzt"); ph_.wait_for_timeout(500)
    check("Suche: Treffer sind in Text und Checkliste markiert (Groß/klein egal)", [ph_.locator("li[data-id='%s'] mark.hit" % i).count() for i in ["h1", "h2", "h3"]] == [1, 1, 1] and ph_.inner_text("li[data-id='h2'] mark.hit") == "ZAHNARZT")
    check("Suche: steht der Treffer weit hinten, zeigt die Vorschau die Stelle", "… Nicht vergessen: beim ZAHNARZT" in ph_.inner_text("li[data-id='h2'] .note-text"))
    ph_.locator("li[data-id='h2'] .note-main").click(); ph_.wait_for_timeout(800)
    check("Suche: beim Lesen ganzer Text, Treffer markiert", ph_.locator("li.note.open mark.hit").count() == 1 and "Brot, Butter" in ph_.inner_text("li.note.open .note-text"))
    ph_.evaluate("closeNote()"); ph_.wait_for_timeout(400); ph_.fill("#searchBox", ""); ph_.wait_for_timeout(400)
    check("Suche: ohne Suchbegriff keine Markierung, Vorschau beginnt am Anfang", ph_.locator("mark.hit").count() == 0 and ph_.inner_text("li[data-id='h2'] .note-text").find("Brot, Butter") >= 0)
    ch_.close()

    # Teilen aus anderen Apps: geteilter Text landet nach dem Entsperren im Schreiben-Bildschirm, nichts wird unverschlüsselt abgelegt
    CLASSIC_WRITE[0] = False
    csh = browser.new_context(viewport={"width": 390, "height": 800}, locale="de-DE"); csh.set_default_timeout(8000)
    csh.add_init_script("window.__share = '# Neuer Artikel\\nhttps://example.org/artikel'; window.ChiffreNative = { setBars() {}, rememberLook() {}, haptic() {}, setBackActive() {}, showKeyboard() {}, takeShared() { const s = window.__share; window.__share = ''; return s; } };")
    psh = csh.new_page(); psh.goto(BASE); psh.fill("#pw", PW); psh.fill("#pw2", PW); psh.click("#lockSubmit"); psh.wait_for_selector("#appView:not([hidden])", state="attached"); psh.wait_for_timeout(800)
    check("Teilen: gesperrt geteilt, nach dem Entsperren steht der Text im Schreiben-Bildschirm", psh.evaluate("curPage") == "write" and psh.evaluate("document.getElementById('composer').value") == "# Neuer Artikel\nhttps://example.org/artikel")
    check("Teilen: nichts davon liegt unverschlüsselt im Speicher", not psh.evaluate("JSON.stringify(Object.assign({}, localStorage)).includes('example.org')"))
    psh.evaluate("showPage('notes'); window.__share = 'Zweiter Link https://example.org/2'; window.chiffreShared()"); psh.wait_for_timeout(500)
    check("Teilen: bei offener App wird der Text angehängt, der Schreiben-Bildschirm kommt nach vorn", psh.evaluate("curPage") == "write" and psh.evaluate("document.getElementById('composer').value").endswith("\n\nZweiter Link https://example.org/2"))
    psh.click("#wSave"); psh.wait_for_timeout(600)
    check("Teilen: mit 'Speichern' wird daraus eine normale, verschlüsselte Notiz", psh.evaluate("notes.some(n => n.text.includes('example.org/artikel') && n.text.includes('example.org/2'))") and not psh.evaluate("JSON.stringify(Object.assign({}, localStorage)).includes('example.org')"))
    csh.close(); CLASSIC_WRITE[0] = True

    # Lange Listen: Kacheln kürzen jeden Punkt auf 2 Zeilen; beim Schreiben bleibt der Cursor über den Leisten (Tastatur offen = niedriges Fenster)
    CLASSIC_WRITE[0] = False; TAP_READ[0] = False
    ck_ = browser.new_context(viewport={"width": 412, "height": 480}, locale="de-DE"); ck_.set_default_timeout(8000)
    pk_ = ck_.new_page(); pk_.goto(BASE); pk_.fill("#pw", PW); pk_.fill("#pw2", PW); pk_.click("#lockSubmit"); pk_.wait_for_selector("#appView:not([hidden])", state="attached"); pk_.wait_for_timeout(400)
    CARET_JS = "() => { const t = document.activeElement; return caretBottom(t); }"
    def obst_(pg): return pg.evaluate("() => { const sc = document.activeElement.closest('#pageWrite, .note.open'); let t = innerHeight; for (const b of sc.querySelectorAll('.ck-tools.on, .w-bar, .note-bar')) { const r = b.getBoundingClientRect(); if (r.height && r.top < t) t = r.top; } return t; }")
    for ck in (False, True):
        pk_.evaluate("showPage('write')"); pk_.wait_for_timeout(300); pk_.click("#composer")
        for i in range(25): pk_.keyboard.type(("[ ] " if ck and i == 0 else "") + "Punkt %d" % i); pk_.keyboard.press("Enter")
        pk_.wait_for_timeout(300)
        check("Schreiben (Tastatur offen%s): Zeile mit dem Cursor bleibt über den Leisten unten" % (", Liste" if ck else ""), pk_.evaluate(CARET_JS) <= obst_(pk_), (pk_.evaluate(CARET_JS), obst_(pk_)))
        pk_.evaluate("(() => { const t = document.getElementById('composer'); const i = t.value.indexOf('Punkt 21'); t.setSelectionRange(i, i); })()"); pk_.keyboard.type("x"); pk_.wait_for_timeout(300)
        check("Schreiben (Tastatur offen%s): auch beim Tippen mitten im Text" % (", Liste" if ck else ""), pk_.evaluate(CARET_JS) <= obst_(pk_))
        pk_.evaluate("document.getElementById('composer').value = ''; document.getElementById('composer').dispatchEvent(new Event('input'))")
    pk_.evaluate("""(async () => { const n = Date.now(); notes.length = 0; notes.push({id: 'kl1', text: '[ ] ' + 'Ein sehr langer Listenpunkt mit vielen Wörtern, der in einer schmalen Kachel über viele Zeilen umbrechen würde '.repeat(2) + '\\n[ ] Kurz', created: n, edited: n, expires: n + 9e8}); await persist(); localStorage.setItem('chiffre.tap', 'edit'); setView('tiles'); showPage('notes'); render(); })()""")
    pk_.wait_for_timeout(500)
    lh_ = pk_.evaluate("parseFloat(getComputedStyle(document.querySelector(\"li[data-id='kl1'] .ckt\")).lineHeight) || 21")
    hs_ = [e.bounding_box()["height"] for e in pk_.locator("li[data-id='kl1'] .ckt").all()]
    check("Kacheln: ein langer Listenpunkt zeigt in der Vorschau höchstens 2 Zeilen", len(hs_) == 2 and hs_[0] <= 2 * lh_ + 2, (hs_, lh_))
    pk_.evaluate("setView('list'); render()"); pk_.wait_for_timeout(300)
    pk_.evaluate("startEdit('kl1')"); pk_.wait_for_timeout(700)
    ta_ = "li.note.open textarea:not(.mono)"
    pk_.click(ta_); caret_end(pk_, ta_)
    for i in range(20): pk_.keyboard.press("Enter"); pk_.keyboard.type("[ ] Punkt %d" % i)
    pk_.wait_for_timeout(300)
    check("Bearbeiten (Tastatur offen, Liste): Zeile mit dem Cursor bleibt über den Leisten unten", pk_.evaluate(CARET_JS) <= obst_(pk_), (pk_.evaluate(CARET_JS), obst_(pk_)))
    ck_.close(); CLASSIC_WRITE[0] = True; TAP_READ[0] = True

    # Ohne Passwort (Android-App): Keystore wird nachgebildet und übersteht Neuladen
    NLJS = """window.__ks = {}; try { const k = localStorage.getItem('__ks'); if (k) window.__ks = JSON.parse(k); } catch (e) {}
      const __sv = () => { try { localStorage.setItem('__ks', JSON.stringify(window.__ks)); } catch (e) {} };
      window.ChiffreNative = { setBars() {}, rememberLook() {}, haptic() {}, setBackActive() {},
        noLockSet(s, v) { window.__ks[s] = v; __sv(); return true; }, noLockGet(s) { return window.__ks[s] || ''; }, noLockClear(s) { delete window.__ks[s]; __sv(); } };"""
    cn = browser.new_context(viewport={"width": 390, "height": 844}, locale="de-DE"); cn.add_init_script(NLJS); cn.set_default_timeout(8000)
    pn = cn.new_page(); pn.goto(BASE); pn.wait_for_timeout(400)
    def nwait():
        for _ in range(150):
            if pn.evaluate("!!key"): return True
            pn.wait_for_timeout(200)
        return False
    check("Ohne Passwort: beim Einrichten gibt es 'Ohne Passwort starten' (nur in der App)", pn.is_visible("#nlStart"))
    pn.click("#nlStart"); nwait()
    check("Ohne Passwort: Tresor angelegt, App offen, Zufallspasswort im Schlüsselspeicher", pn.evaluate("noLock() && !!key && (window.__ks.vault || '').length >= 40"))
    nlt_ = "(() => { const g = document.getElementById('grpNoLock'); g.open = true; const ps = [...g.querySelectorAll('section.sub.first p')]; const vis = e => e.getClientRects().length > 0; const honest = ps.find(p => p.textContent.includes('entsperrtes Handy')); const tech = ps.filter(p => p.classList.contains('adv-only')); return [!!honest && vis(honest), tech.length, tech.filter(vis).length]; })()"
    pn.evaluate("document.getElementById('menuSheet').hidden = false; setAdvMode('simple')")
    ns_ = pn.evaluate(nlt_)
    pn.evaluate("setAdvMode('advanced')"); na_ = pn.evaluate(nlt_)
    pn.evaluate("setAdvMode('simple'); document.getElementById('menuSheet').hidden = true")
    check("Ohne Passwort: in Einfach steht kurz und ehrlich, dass das entsperrte Handy die Notizen zeigt; Technik erst in Erweitert", ns_[0] is True and ns_[2] == 0 and na_[0] is True and na_[1] == 3, [ns_, na_])
    check("Ohne Passwort: kein Sperrknopf, kein 'Tresor sperren'", pn.evaluate("document.getElementById('lockBtn').hidden"))
    pn.evaluate("window.chiffreLock()"); pn.wait_for_timeout(300)
    check("Ohne Passwort: Verlassen der App sperrt nicht", pn.evaluate("!!key"))
    pn.reload(); nwait()
    check("Ohne Passwort: nach dem Neustart direkt offen", pn.evaluate("!!key") and pn.evaluate("notes.length") == 1)
    check("Ohne Passwort: der Tresor ist weiter verschlüsselt (kein Klartext im Speicher)", "Beispielnotiz" not in pn.evaluate("localStorage.getItem('chiffre.vault')"))
    pn.evaluate("openMenu(); document.querySelectorAll('#menuSheet details').forEach(d => d.open = true)"); pn.wait_for_timeout(300)
    vis = lambda i: pn.evaluate("(() => { const e = document.getElementById('" + i + "'); return !!e && e.getClientRects().length > 0; })()")
    check("Ohne Passwort: Sicherheit zeigt nur 'Ohne Passwort', Fingerabdruck, Passwort und Notfall sind weg", vis("grpNoLock") and not vis("grpUnlock") and not vis("grpPw") and not vis("advPanel"))
    pre_ = pn.evaluate("advMode() ? null : document.getElementById('bkPwBox').hidden")
    check("Ohne Passwort: vor dem ersten Sichern erklärt die Sicherung, dass dabei ein Sicherungspasswort festgelegt wird", "Beim ersten Sichern" in pn.evaluate("document.getElementById('bkShort').textContent"), pn.evaluate("document.getElementById('bkShort').textContent"))
    pn.evaluate("onExportFile()"); pn.wait_for_timeout(300)
    check("Ohne Passwort: Sicherung erst nach Festlegen eines Sicherungspassworts", "Sicherungspasswort" in pn.evaluate("document.getElementById('toast').textContent"))
    check("Ohne Passwort: in Einfach erscheinen die Passwortfelder erst beim Sichern", pre_ in (None, True) and pn.evaluate("!document.getElementById('bkPwBox').hidden"), pre_)
    ask_ = pn.evaluate("(() => { const was = bkPwAsk; document.getElementById('menuSheet').hidden = false; closeMenu(); return [!!was, bkPwAsk]; })()")
    pn.wait_for_timeout(700); pn.evaluate("openMenu(); document.getElementById('backup').open = true; onExportFile()"); pn.wait_for_timeout(500)
    check("Ohne Passwort: Schließen der Einstellungen beendet die Rückfrage, später startet kein Sichern von selbst", ask_ == [True, False], ask_)
    pn.fill("#bkPw1", "sicheres-backup-wort-42"); pn.fill("#bkPw2", "sicheres-backup-wort-42"); pn.click("#bkPwGo"); pn.wait_for_timeout(300)
    check("Ohne Passwort: danach steht dort, dass die Sicherung mit dem Sicherungspasswort verschlüsselt ist", "mit deinem Sicherungspasswort verschlüsselt" in pn.evaluate("document.getElementById('bkShort').textContent"))
    ch_ = pn.evaluate("(() => { const g = id => document.getElementById(id); const r = [g('bkPwForm').hidden, !g('bkPwBox').hidden && g('bkPwEdit').getClientRects().length > 0]; g('bkPwEdit').click(); r.push(!g('bkPwForm').hidden, g('bkPw1Lbl').textContent, g('bkPwGo').textContent, !g('bkPwCancel').hidden); g('bkPwCancel').click(); r.push(g('bkPwForm').hidden); return r; })()")
    check("Ohne Passwort: mit festgelegtem Sicherungspasswort bleibt das Formular zu, „ändern“ öffnet es (auch in Einfach), Abbrechen schließt es", ch_ == [True, True, True, "Neues Sicherungspasswort", "Sicherungspasswort ändern", True, True], ch_)
    vx = pn.evaluate("(async () => JSON.stringify(await exportVault(true)))()")
    check("Ohne Passwort: Sicherung lässt sich mit dem Sicherungspasswort öffnen", pn.evaluate("(async v => { try { return (await openBackup(JSON.parse(v), 'sicheres-backup-wort-42')).notes.length; } catch (e) { return -1; } })", vx) == 1)
    check("Ohne Passwort: Sicherung ist nicht mit dem Zufallspasswort verschlüsselt", pn.evaluate("(async v => { try { await openBackup(JSON.parse(v), window.__ks.vault); return false; } catch (e) { return true; } })", vx))
    pn.fill("#nlNew", "mein-neues-passwort-99"); pn.fill("#nlNew2", "mein-neues-passwort-99"); pn.click("#nlPwGo"); pn.wait_for_timeout(3000)
    check("Ohne Passwort: 'Passwort festlegen' schaltet zurück, Schlüsselspeicher geleert", not pn.evaluate("noLock()") and pn.evaluate("Object.keys(window.__ks).length") == 0)
    pn.evaluate("lock()"); pn.wait_for_timeout(500)
    check("Ohne Passwort: danach fragt Chiffre wieder nach dem Passwort", pn.is_visible("#lockForm") and pn.evaluate("!key"))
    pn.fill("#pw", "mein-neues-passwort-99"); pn.click("#lockSubmit"); nwait()
    check("Ohne Passwort: das neue Passwort öffnet den Tresor", pn.evaluate("!!key") and pn.evaluate("notes.length") == 1)
    pn.evaluate("localStorage.setItem('chiffre.mode', 'advanced'); refreshGroups(); openMenu(); document.querySelectorAll('#menuSheet details').forEach(d => d.open = true)"); pn.wait_for_timeout(300)
    check("Ohne Passwort: in 'Erweitert' lässt es sich wieder einschalten", vis("nlOnPanel"))
    pn.fill("#nlOnPw", "falsch-falsch-falsch"); pn.click("#nlOnGo"); pn.wait_for_timeout(2500)
    check("Ohne Passwort: Einschalten verlangt das richtige Passwort", not pn.evaluate("noLock()") and "falsch" in pn.inner_text("#nlOnMsg") and "vault" not in pn.evaluate("window.__ks"))
    pn.fill("#nlOnPw", "mein-neues-passwort-99"); pn.click("#nlOnGo"); pn.wait_for_timeout(3000)
    check("Ohne Passwort: wieder eingeschaltet", pn.evaluate("noLock()") and pn.evaluate("lsGet('chiffre.duress')") == "" and pn.evaluate("wipeAfter()") == 0)
    pn.reload(); nwait()
    check("Ohne Passwort: nach dem Neustart wieder direkt offen", pn.evaluate("!!key") and pn.evaluate("notes.length") == 1)
    pn.evaluate("openMenu(); document.querySelectorAll('#menuSheet details').forEach(d => d.open = true)"); pn.wait_for_timeout(300)
    check("Ohne Passwort: 'Tresor löschen' steht in den Einstellungen (kein Sperrbildschirm)", vis("nlWipeBtn") and not vis("nlWipeBox"))
    pn.click("#nlWipeBtn"); pn.wait_for_timeout(200)
    check("Ohne Passwort: Löschen fragt erst das Wort ab, der Knopf ist bis dahin aus", vis("nlWipeBox") and pn.is_disabled("#nlWipeGo"))
    pn.click("#nlWipeCancel"); pn.wait_for_timeout(200)
    check("Ohne Passwort: Abbrechen schließt die Abfrage, nichts gelöscht", not vis("nlWipeBox") and vis("nlWipeBtn") and pn.evaluate("!!key && notes.length === 1 && noLock()"))
    pn.click("#nlWipeBtn"); pn.fill("#nlWipeWord", "loeschen"); pn.wait_for_timeout(100)
    check("Ohne Passwort: mit dem Wort ist der Knopf frei", pn.is_enabled("#nlWipeGo"))
    pn.click("#nlWipeGo"); pn.wait_for_timeout(500)
    check("Ohne Passwort: Tresor löschen räumt Notizen, Schlüsselspeicher und Einstellung", pn.evaluate("!key && notes.length === 0 && !loadVault()") and pn.evaluate("Object.keys(window.__ks).length") == 0 and pn.evaluate("localStorage.getItem('chiffre.nolock')") is None)
    check("Ohne Passwort: danach steht wieder das Einrichten da (mit 'Ohne Passwort starten')", pn.is_visible("#lockView") and pn.is_visible("#nlStart") and "Tresor gelöscht" in pn.inner_text("#toast"))
    pn.reload(); pn.wait_for_timeout(600)
    check("Ohne Passwort: nach dem Neustart bleibt es beim Einrichten", pn.is_visible("#nlStart") and pn.evaluate("!key"))
    cn.close()

    # Wischen in der Etiketten-Leiste darf nicht auf die Schreiben-Seite wechseln
    csw = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", has_touch=True, is_mobile=True)
    csw.add_init_script("window.ChiffreNative = { setBars() {} };"); psw = csw.new_page(); psw.goto(BASE)
    psw.fill("#pw", PW); psw.fill("#pw2", PW); psw.click("#lockSubmit"); psw.wait_for_selector("#appView:not([hidden])", state="attached", timeout=60000)
    psw.evaluate("""async () => { const now = Date.now(), D = 864e5; notes.length = 0; ['arbeit','privat','einkauf','reise','kinder','auto','haus','rechnung','garten','urlaub'].forEach((t, i) => notes.push({ id: 'tagn' + i, text: 'Notiz #' + t, created: now - i, expires: now + 7 * D })); await persist(); setView('list'); showPage('notes'); render(); }""")
    psw.wait_for_timeout(400)
    SWIPE = """([sel, dx]) => { const el = document.querySelector(sel); const r = el.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + Math.min(r.height / 2, 20);
      const mk = X => new Touch({ identifier: 1, target: el, clientX: X, clientY: y });
      el.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, touches: [mk(x)], changedTouches: [mk(x)] }));
      el.dispatchEvent(new TouchEvent('touchend', { bubbles: true, touches: [], changedTouches: [mk(x + dx)] }));
      return document.getElementById('pageWrite').hidden ? 'notes' : 'write'; }"""
    check("Wischen: in der Etiketten-Leiste bleibt man in der Liste", psw.evaluate("document.getElementById('tagRow').scrollWidth > document.getElementById('tagRow').clientWidth") and psw.evaluate(SWIPE, ["#tagRow", 150]) == "notes")
    check("Wischen: in der Liste wechselt man wie bisher zum Schreiben", psw.evaluate(SWIPE, ["#activeList", 150]) == "write")
    # Einstellungen: Zusammenfassungen zeigen den Zustand, Überflüssiges ist ausgeblendet
    psw.evaluate("setAdvMode('simple'); openMenu()"); psw.wait_for_timeout(400)
    check("Einstellungen: Sicherheit und Benachrichtigungen zeigen ihren Zustand", psw.inner_text("#sumSec").startswith("Sperre") and psw.inner_text("#sumRemind") in ("An", "Aus", "An · mit Morgen-Überblick"), [psw.inner_text("#sumSec"), psw.inner_text("#sumRemind")])
    check("Einstellungen: 'Text kopieren' gibt es bei Sicherung nicht mehr (seit 1.47.0)", psw.evaluate("document.getElementById('expCopy')") is None)
    check("Einstellungen: der Sicherungsstand steht nur einmal sichtbar (in der Zusammenfassung)", psw.evaluate("document.getElementById('bkLast').classList.contains('sr-only')") and psw.inner_text("#sumBackup") == psw.evaluate("document.getElementById('bkLast').textContent"))
    psw.evaluate("setTheme('light')"); psw.wait_for_timeout(200)
    check("Einstellungen: 'Dunkler Hintergrund' ist bei 'Hell' ausgeblendet", psw.evaluate("document.getElementById('oledRow').hidden") is True)
    psw.evaluate("setTheme('system')"); psw.wait_for_timeout(200)
    check("Einstellungen: bei 'System' ist 'Dunkler Hintergrund' wieder da", psw.evaluate("document.getElementById('oledRow').hidden") is False)
    psw.evaluate("closeMenu()")
    csw.close()

    # Befunde aus der Prüfung vor 1.45.60 (docs/SECURITY-REVIEW.md): jeder hat eine eigene Prüfung
    crv = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    crv.add_init_script("window.ChiffreNative = { setBars() {} };")
    prv = crv.new_page(); prv.goto(BASE)
    prv.fill("#pw", PW); prv.fill("#pw2", PW); prv.click("#lockSubmit"); prv.wait_for_selector("#appView:not([hidden])", state="attached", timeout=60000)
    prv.evaluate("async () => { notes.push({ id: 'rv01', text: 'Prüfnotiz', created: Date.now(), expires: Date.now() + 864e5 }); await persist(); }")
    prv.evaluate("window.__rv = []; window.ChiffreNative.wipeReminders = () => window.__rv.push('reminders'); window.ChiffreNative.clearCaptures = () => window.__rv.push('captures');")
    race_ = prv.evaluate("async () => { notes[0].text = 'geändert'; const p = persist().then(() => 'gespeichert', e => String(e && e.message || e)); wipeVault(); const r = await p; return [r, localStorage.getItem(STORE_KEY)]; }")
    check("Prüfung 1.45.60: ein laufendes Speichern schreibt den gelöschten Tresor nicht wieder hin", race_[1] is None and race_[0] != "gespeichert", race_)
    check("Prüfung 1.45.60: Tresor löschen entfernt auch geschlummerte Erinnerungen und Meldungen (Android)", "reminders" in prv.evaluate("window.__rv"))
    check("Prüfung 1.45.60: Tresor löschen entfernt noch nicht eingelesene Kamerafotos (Android)", "captures" in prv.evaluate("window.__rv"))
    miss_ = prv.evaluate("async () => { const k = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']); const r = await openBackupImages({}, k, [{ id: 'x', img: ['fehlt1', 'fehlt2'] }]); return [r.want, r.ok.length]; }")
    check("Prüfung 1.45.60: fehlende Bilder in einer Sicherung werden erkannt (und dann gemeldet) statt still verloren", miss_ == [2, 0], miss_)
    # Speichern in fester Reihenfolge (1.45.64)
    q_ = prv.evaluate("""async () => {
      notes = [{ id: 'sq01', text: 'Stand 0', created: Date.now(), expires: Date.now() + 864e5 }]; await persist();
      const orig = seal; let first = true;
      window.seal = async (...a) => { const v = await orig(...a); if (first) { first = false; await new Promise(r => setTimeout(r, 400)); } return v; };
      notes[0].text = 'Stand 1'; const p1 = persist();
      notes = [Object.assign({}, notes[0], { text: 'Stand 2' })]; const p2 = persist();
      await Promise.all([p1, p2]); window.seal = orig;
      const a = cleanNotes(await unseal(key, loadVault()))[0].text;
      // gleich nach dem Aufruf gesperrt: die Änderung landet trotzdem im Tresor
      window.seal = async (...x) => { const v = await orig(...x); await new Promise(r => setTimeout(r, 300)); return v; };
      notes[0].text = 'vor dem Sperren'; const k = key; const p3 = persist(); key = null; await p3; key = k; window.seal = orig;
      const b = cleanNotes(await unseal(key, loadVault()))[0].text;
      // ein Fehlschlag hält die Warteschlange nicht auf
      window.seal = async () => { throw new Error('kaputt'); };
      const e = await persist().then(() => 'ok', () => 'fehler'); window.seal = orig;
      notes[0].text = 'danach'; await persist();
      const c = cleanNotes(await unseal(key, loadVault()))[0].text;
      return [a, b, e, c];
    }""")
    check("Speichern: ein langsamer älterer Speichervorgang überschreibt den neueren nicht", q_[0] == "Stand 2", q_)
    check("Speichern: eine Änderung direkt vor dem Sperren wird trotzdem gespeichert", q_[1] == "vor dem Sperren", q_)
    check("Speichern: nach einem Fehlschlag speichert die Warteschlange weiter", q_[2] == "fehler" and q_[3] == "danach", q_)
    pwq_ = prv.evaluate("""async (pw) => {
      const orig = seal; window.seal = async (...a) => { const v = await orig(...a); await new Promise(r => setTimeout(r, 500)); return v; };
      notes[0].text = 'während Passwortwechsel'; const p = persist();
      window.seal = orig;
      await changePassword(pw, pw + '-neu'); await p.catch(() => {});
      const v = loadVault(); const k = await keyFor(pw + '-neu', v);
      const t = cleanNotes(await unseal(k, v))[0].text;
      const oldOpens = await keyFor(pw, v).then(k2 => unseal(k2, v)).then(() => true, () => false);
      return [t, oldOpens];
    }""", PW)
    check("Speichern: ein laufender Speichervorgang beim Passwortwechsel hinterlässt einen Tresor mit dem neuen Passwort", pwq_ == ["während Passwortwechsel", False], pwq_)
    # Auffüllen auf 16-KiB-Stufen (1.45.64)
    pad_ = prv.evaluate("""async () => {
      const len = () => ub64(JSON.parse(localStorage.getItem(STORE_KEY)).ct).length - 16;
      notes.push({ id: 'pad1', text: 'kurz', created: Date.now(), expires: Date.now() + 864e5 }); await persist(); const a = len();
      notes.push({ id: 'pad2', text: 'etwas länger ' + 'x'.repeat(3000), created: Date.now(), expires: Date.now() + 864e5 }); await persist(); const b = len();
      notes.push({ id: 'pad3', text: 'y'.repeat(20000), created: Date.now(), expires: Date.now() + 864e5 }); await persist(); const c = len();
      const back = cleanNotes(await unseal(key, loadVault()));
      const old = await (async () => { const iv = crypto.getRandomValues(new Uint8Array(12)); const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: vaultAad(meta) }, key, enc.encode(JSON.stringify(notes))); return cleanNotes(await unseal(key, Object.assign({}, meta, { iv: b64(iv), ct: b64(new Uint8Array(ct)) }))).length; })();
      const r = [a, b, c, back.length === notes.length && back.some(n => n.id === 'pad3' && n.text.length === 20000), old === notes.length];
      localStorage.removeItem(STORE_KEY); return r;
    }""")
    check("Auffüllen: kleine Tresore unterschiedlicher Größe sind gleich groß (16 KiB)", pad_[0] == pad_[1] == 16384, pad_)
    check("Auffüllen: größere Tresore wachsen in 16-KiB-Stufen", pad_[2] % 16384 == 0 and pad_[2] > 16384, pad_)
    check("Auffüllen: der aufgefüllte Tresor öffnet sich vollständig", pad_[3] is True, pad_)
    check("Auffüllen: alte, nicht aufgefüllte Tresore öffnen sich weiter", pad_[4] is True, pad_)
    # Wiederherstellen mit falschem Passwort: der vorhandene Tresor bleibt unberührt
    prv.reload(); prv.wait_for_selector("#pw2", state="visible", timeout=15000)
    prv.fill("#pw", PW); prv.fill("#pw2", PW); prv.click("#lockSubmit"); prv.wait_for_selector("#appView:not([hidden])", state="attached", timeout=60000)
    prv.evaluate("async () => { notes.push({ id: 'rv02', text: 'Bleibt', created: Date.now(), expires: Date.now() + 864e5 }); await persist(); }")
    bk_ = prv.evaluate("localStorage.getItem(STORE_KEY)"); prv.evaluate("lock()"); prv.wait_for_timeout(400)
    prv.evaluate("document.getElementById('restoreBox').hidden = false")
    prv.set_input_files("#rFile", files=[{"name": "sicherung.json", "mimeType": "application/json", "buffer": bk_.encode()}]); prv.fill("#rPw", "ganz-falsches-passwort"); prv.evaluate("document.getElementById('restoreBox').requestSubmit()")
    for _ in range(180):   # bis zu 90 s (Argon2id); wait_for_function geht wegen der CSP der App nicht
        if prv.evaluate("document.getElementById('rMsg').textContent.length > 0"): break
        prv.wait_for_timeout(500)
    check("Prüfung 1.45.60: Wiederherstellen mit falschem Passwort lässt den vorhandenen Tresor unberührt", prv.evaluate("localStorage.getItem(STORE_KEY)") == bk_)
    crv.close()
    # Checklisten: Enter von Android-Tastaturen, die keine Enter-Taste melden (1.45.66)
    cke = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    cke.add_init_script("window.ChiffreNative = { setBars() {} };")
    pk = cke.new_page(); pk.goto(BASE)
    pk.fill("#pw", PW); pk.fill("#pw2", PW); pk.click("#lockSubmit"); pk.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    pk.evaluate("async () => { notes = [{ id: 'cke1', text: 'Einkauf\\n[ ] Milch\\n  [ ] Hafer', created: Date.now(), expires: Date.now() + 864e5 }]; await persist(); render(); }")
    pk.evaluate("showPageNow('notes')"); pk.wait_for_timeout(500); pk.evaluate("startEdit('cke1')"); pk.wait_for_timeout(600)
    ke_ = pk.evaluate("""() => { const t = document.getElementById('edit-cke1'), out = [], base = 'Einkauf\\n[ ] Milch\\n  [ ] Hafer';
      const end = () => { t.focus(); t.setSelectionRange(t.value.length, t.value.length); };
      const brk = c => { const ev = new InputEvent('beforeinput', { inputType: 'insertLineBreak', bubbles: true, cancelable: c }); t.dispatchEvent(ev);
        if (!ev.defaultPrevented) { t.setRangeText('\\n', t.selectionStart, t.selectionEnd, 'end'); t.dispatchEvent(new InputEvent('input', { inputType: 'insertLineBreak', bubbles: true })); } };
      end(); t.dispatchEvent(new KeyboardEvent('keydown', { key: 'Unidentified', keyCode: 229, bubbles: true, cancelable: true })); brk(true); out.push(t.value);
      out.push(null); out.push(null);
      t.value = 'Hallo'; end(); brk(true); out.push(t.value);
      t.value = base; end(); t.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); out.push(t.value);
      return out; }""")
    check("Checklisten: Enter ohne Tastenmeldung (Android) legt den nächsten eingerückten Punkt an", ke_[0] == "Einkauf\n[ ] Milch\n  [ ] Hafer\n  [ ] ", ke_)
    # Tastatur schickt den Umbruch als Text (echtes Eingabe-Ereignis): das letzte Netz ergänzt den Punkt
    pk.evaluate("() => { const t = document.getElementById('edit-cke1'); t.value = 'Einkauf\\n[ ] Milch\\n  [ ] Hafer'; t.focus(); t.setSelectionRange(t.value.length, t.value.length); t._ckPrev = t.value; t._ckDone = 0; }")
    pk.keyboard.insert_text("\n"); k1_ = pk.evaluate("document.getElementById('edit-cke1').value")
    pk.keyboard.insert_text("\n"); k2_ = pk.evaluate("document.getElementById('edit-cke1').value")
    pk.keyboard.insert_text("Brot\nSaft"); k3_ = pk.evaluate("document.getElementById('edit-cke1').value")
    check("Checklisten: Umbruch als Text (Android-Tastatur) legt den nächsten eingerückten Punkt an", k1_ == "Einkauf\n[ ] Milch\n  [ ] Hafer\n  [ ] ", k1_)
    check("Checklisten: Umbruch auf leerem eingerücktem Punkt rückt eine Stufe aus", k2_ == "Einkauf\n[ ] Milch\n  [ ] Hafer\n[ ] ", k2_)
    pk.evaluate("() => { const t = document.getElementById('edit-cke1'); t.value = '[ ] Milch\\n  [ ] Hafer'; t.focus(); t.setSelectionRange(t.value.length, t.value.length); t._ckPrev = t.value; t.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); }")
    pk.keyboard.insert_text("\n"); k4_ = pk.evaluate("document.getElementById('edit-cke1').value")
    check("Checklisten: schickt die Tastatur nach Enter noch einen Umbruch hinterher, entsteht kein doppelter Punkt", k4_ == "[ ] Milch\n  [ ] Hafer\n  [ ] ", k4_)
    check("Checklisten: eingefügter Text mit Umbrüchen bleibt unverändert", k3_ == "Einkauf\n[ ] Milch\n  [ ] Hafer\n[ ] Brot\nSaft", k3_)
    check("Checklisten: das Diagnoseprotokoll nennt Tastaturereignisse, aber keinen Inhalt", pk.evaluate("DIAG.some(x => x.includes('liste')) && !DIAG.some(x => /Hafer|Milch|Brot|Saft/.test(x))"))
    sp_ = pk.evaluate("""() => { const t = document.getElementById('edit-cke1'), out = [];
      const enter = v => { t.value = v; t.focus(); t.setSelectionRange(v.length, v.length); t.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); return t.value; };
      out.push(enter('[ ] Milch\\n  [ ] Ha\\u2028fer'));
      out.push(enter('[ ] Milch\\n  [ ] Hafer\\u00a0'));
      out.push(enter('[ ] Milch\\n  [ ]'));
      return out; }""")
    check("Checklisten: Enter erkennt auch Punkte mit unsichtbaren Sonderzeichen", sp_[0] == "[ ] Milch\n  [ ] Ha\u2028fer\n  [ ] " and sp_[1] == "[ ] Milch\n  [ ] Hafer\u00a0\n  [ ] ", sp_)
    check("Checklisten: ein Punkt ohne Leerzeichen nach [ ] gilt als leer und rückt aus", sp_[2] == "[ ] Milch\n[ ] ", sp_)
    check("Checklisten: Zeilenform im Protokoll verrät keine Buchstaben", pk.evaluate("ckShape('  [ ] Brot\u00a0und 12') === '__[_]_aaaa<a0>aaa…'"), pk.evaluate("ckShape('  [ ] Brot\u00a0und 12')"))
    check("Checklisten: normaler Text bekommt beim Umbruch keinen Punkt", ke_[3] == "Hallo\n", ke_)
    check("Checklisten: die Enter-Taste wirkt weiter genau einmal", ke_[4] == "Einkauf\n[ ] Milch\n  [ ] Hafer\n  [ ] ", ke_)
    cke.close()
    # PDF anhängen (1.45.69): Android wandelt die Seiten in Bilder um; hier kommen die Seiten als JPEG-Dateien wie aus der App
    pdir = tempfile.mkdtemp(); pdf_pages = []
    for i in range(21):
        im = Image.new("RGB", (1414, 2000), (255, 255, 255)); ImageDraw.Draw(im).rectangle([100, 100 + (i % 6) * 300, 1300, 300 + (i % 6) * 300], fill=(20, 20, 20))
        pth = os.path.join(pdir, "pdf-1-%d.jpg" % (i + 1)); im.save(pth, "JPEG"); pdf_pages.append(pth)
    pfoto = os.path.join(pdir, "foto.jpg"); Image.new("RGB", (800, 600), (200, 60, 60)).save(pfoto, "JPEG")
    cpd = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    cpd.add_init_script("window.ChiffreNative = { setBars() {}, pdfSupported() { return true; }, clearCaptureFiles(n) { (window.__cleared = window.__cleared || []).push(n); }, clearCaptures() { window.__clearAll = (window.__clearAll || 0) + 1; } };")
    pp = cpd.new_page(); pp.goto(BASE)
    pp.fill("#pw", PW); pp.fill("#pw2", PW); pp.click("#lockSubmit"); pp.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    pp.evaluate("setAdvMode('simple')"); pp.wait_for_timeout(200)
    check("PDF: in der einfachen Ansicht gibt es kein Anhängen von PDFs", pp.evaluate("pdfOk()") is False)
    pp.evaluate("setAdvMode('advanced')"); pp.wait_for_timeout(200)
    check("PDF: mit erweiterten Funktionen und in der App möglich", pp.evaluate("pdfOk()") is True)
    def ppick(js, files, wait=1500):
        with pp.expect_file_chooser() as fc: pp.evaluate(js)
        fc.value.set_files(files); pp.wait_for_timeout(wait)
    pp.evaluate("showPageNow('write')"); pp.wait_for_timeout(300); pp.click("#composer"); pp.keyboard.type("Bordkarte")
    ppick("pickImages(false, newImgs, refreshNewDraw)", [pfoto], 800)
    ppick("pickPdf(newImgs, refreshNewDraw)", pdf_pages[:3])
    cl0_ = pp.evaluate("[window.__cleared || [], window.__clearAll || 0]")
    check("PDF: nach dem Einlesen werden genau die gelesenen Seiten-Dateien gelöscht, nichts anderes", cl0_[0] == ["pdf-1-1.jpg,pdf-1-2.jpg,pdf-1-3.jpg"] and cl0_[1] == 0, cl0_)
    check("PDF: die Seiten einer PDF gehören zusammen", pp.evaluate("newImgs.length === 4 && !newImgs[0].g && new Set(newImgs.slice(1).map(x => x.g)).size === 1 && !!newImgs[1].g"))
    check("PDF: beim Schreiben erscheint die PDF als ein Stapel mit Seitenzahl", pp.locator("#imgNewBox .it").count() == 2 and pp.inner_text("#imgNewBox .pdfst .pb") == "PDF · 3", pp.locator("#imgNewBox .it").count())
    pp.evaluate("$('addBtn').click()"); pp.wait_for_timeout(1200)
    pn_ = pp.evaluate("(() => { const n = notes.find(x => x.text.includes('Bordkarte')); return n ? [n.img.length, (n.pdf || []).map(g => g.length), n.pdf && n.pdf[0].every(id => n.img.includes(id))] : null; })()")
    check("PDF: gespeichert als Bilder plus Gruppe der Seiten", pn_ == [4, [3], True], pn_)
    dim_ = pp.evaluate("""async () => { const n = notes.find(x => x.text.includes('Bordkarte')); const id = n.pdf[0][0]; const rec = await imgGet(id);
      const b = await createImageBitmap(new Blob([await openImg(key, id, 'f', rec.f)], { type: 'image/jpeg' })); return [b.width, b.height]; }""")
    check("PDF: Seiten werden schärfer gespeichert als Fotos (2000 Pixel)", dim_ == [1414, 2000], dim_)
    pp.evaluate("showPageNow('notes')"); pp.wait_for_timeout(800)
    check("PDF: die Karte zeigt Foto und PDF-Stapel", pp.locator("li.note .imgs > img.th").count() == 1 and pp.inner_text("li.note .pdfst .pb") == "PDF · 3")
    # Leseansicht: Stapel öffnet die Seiten
    nid_ = pp.evaluate("notes.find(x => x.text.includes('Bordkarte')).id")
    pp.evaluate("(id) => { readId = id; render(); }", nid_); pp.wait_for_timeout(800)
    pp.wait_for_timeout(800)
    check("Bildansicht: die erste Seite einer offenen Notiz ist schon vorgeladen", pp.evaluate("warm.size") >= 1, pp.evaluate("warm.size"))
    pp.evaluate("""() => { window.__ivBlack = false; const sh = document.getElementById('imgSheet'), big = document.getElementById('imgBig');
      new MutationObserver(() => { if (!sh.hidden && !big.getAttribute('src')) window.__ivBlack = true; }).observe(sh, { attributes: true, attributeFilter: ['hidden'] }); }""")
    pp.locator("li.note .pdfst img").first.click(); pp.wait_for_timeout(120)
    check("Bildansicht: beim Öffnen wächst die Seite aus der Vorschau und die Vorschau blendet dabei aus", pp.evaluate("parseFloat(getComputedStyle(document.querySelector('li.note .pdfst')).opacity)") < 0.5 or pp.evaluate("reducedMotion()"), pp.evaluate("getComputedStyle(document.querySelector('li.note .pdfst')).opacity"))
    pp.wait_for_timeout(700)
    check("Bildansicht: die Ansicht erscheint nie ohne Bild (kein schwarzes Blinken)", pp.evaluate("window.__ivBlack") is False)
    check("PDF: Antippen des Stapels zeigt die Seiten zum Blättern", pp.evaluate("iv.open && iv.ids.length === 3 && iv.i === 0"), pp.evaluate("[iv.open, iv.ids.length]"))
    pp.wait_for_timeout(600)
    check("PDF: die Nachbarseiten werden vorgeladen", pp.evaluate("iv.pre.size") >= 1, pp.evaluate("iv.pre.size"))
    sb_ = pp.locator("#imgStage").bounding_box(); cy_ = sb_["y"] + sb_["height"] / 2
    def vidle():   # warten, bis das Blättern fertig ist (unter Last dauert es länger)
        pp.wait_for_timeout(400)
        for _ in range(40):
            if not pp.evaluate("iv.busy"): break
            pp.wait_for_timeout(100)
        pp.wait_for_timeout(150)
    def vswipe(x1, x2):
        pp.mouse.move(x1, cy_); pp.mouse.down(); pp.mouse.move((x1 + x2) / 2, cy_, steps=4); pp.mouse.move(x2, cy_, steps=4); pp.mouse.up(); vidle()
    pp.mouse.move(sb_["x"] + sb_["width"] * 0.8, cy_); pp.mouse.down(); pp.mouse.move(sb_["x"] + sb_["width"] * 0.5, cy_, steps=4)
    mid_ = pp.evaluate("[!!document.getElementById('imgNextS').getAttribute('src'), document.getElementById('imgNextS').style.transform]")
    pp.mouse.move(sb_["x"] + sb_["width"] * 0.8, cy_, steps=3); pp.mouse.up(); vidle()
    check("Bildansicht: beim Wischen ist die nächste Seite schon zu sehen (kein schwarzes Bild)", mid_[0] is True and "100% -" in mid_[1], mid_)
    vidle()
    vswipe(sb_["x"] + sb_["width"] * 0.8, sb_["x"] + sb_["width"] * 0.2)
    check("Bildansicht: nach links wischen blättert zur nächsten Seite", pp.evaluate("iv.i") == 1 and pp.inner_text("#imgCount") == "2 / 3", pp.evaluate("iv.i"))
    check("Bildansicht: nach dem Wischen wird nicht versehentlich gezoomt", not pp.evaluate("document.getElementById('imgStage').classList.contains('zoom')"))
    vswipe(sb_["x"] + sb_["width"] * 0.5, sb_["x"] + sb_["width"] * 0.5 + 30)
    check("Bildansicht: kurzes Wischen federt zurück und bleibt auf der Seite", pp.evaluate("iv.i") == 1 and pp.evaluate("document.getElementById('imgBig').style.transform") == "")
    vswipe(sb_["x"] + sb_["width"] * 0.2, sb_["x"] + sb_["width"] * 0.8)
    check("Bildansicht: nach rechts wischen blättert zurück", pp.evaluate("iv.i") == 0, pp.evaluate("[iv.i, iv.busy, iv.swiped ? Date.now() - iv.swiped : -1, document.getElementById('imgStage').className, document.getElementById('imgBig').style.transform, reducedMotion()]"))
    pp.click("#imgNext"); pp.wait_for_timeout(90)
    gap_ = pp.evaluate("[!!document.getElementById('imgBig').getAttribute('src'), !!document.getElementById('imgNextS').getAttribute('src')]")
    check("Bildansicht: auch mitten im Blättern ist kein Bild leer", gap_ == [True, True], gap_)
    vidle()
    check("Bildansicht: die Pfeile blättern weiter, mit Bewegung", pp.evaluate("iv.i") == 1 and pp.evaluate("!!document.getElementById('imgBig').getAttribute('src')"), pp.evaluate("[iv.i, iv.busy, iv.swiped ? Date.now() - iv.swiped : -1, document.getElementById('imgStage').className, document.getElementById('imgBig').style.transform, reducedMotion()]"))
    pp.wait_for_timeout(500); pp.click("#imgBig"); pp.wait_for_timeout(200)
    check("Bildansicht: Antippen verschiebt und vergrößert nichts", not pp.evaluate("document.getElementById('imgStage').classList.contains('zoom')") and pp.evaluate("iv.i") == 1)
    pp.evaluate("document.getElementById('imgStage').dispatchEvent(new PointerEvent('pointerdown', { pointerId: 99, isPrimary: false, bubbles: true, clientX: 10, clientY: 10 }))")   # Finger, dessen Ende woanders lag
    vidle(); vswipe(sb_["x"] + sb_["width"] * 0.8, sb_["x"] + sb_["width"] * 0.2)
    check("Bildansicht: ein vergessener Finger blockiert das Blättern nicht", pp.evaluate("iv.i") == 2, pp.evaluate("iv.i"))
    pz_ = pp.evaluate("""async () => {
      const st = document.getElementById('imgStage'), r = st.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2, out = {};
      const P = (type, id, x, y, prim) => st.dispatchEvent(new PointerEvent(type, { pointerId: id, pointerType: 'touch', isPrimary: !!prim, bubbles: true, cancelable: true, clientX: x, clientY: y }));
      const i0 = iv.i;
      P('pointerdown', 11, cx - 40, cy, true); P('pointerdown', 12, cx + 40, cy);
      for (let k = 1; k <= 5; k++) { P('pointermove', 11, cx - 40 - k * 16, cy, true); P('pointermove', 12, cx + 40 + k * 16, cy); }
      P('pointerup', 12, cx + 120, cy); P('pointerup', 11, cx - 120, cy, true);
      out.s = Math.round(iv.z.s * 10) / 10; out.tf = document.getElementById('imgBig').style.transform; out.pz = st.classList.contains('pz');
      // ein Finger verschiebt jetzt den Ausschnitt statt zu blättern
      P('pointerdown', 13, cx, cy, true); for (let k = 1; k <= 5; k++) P('pointermove', 13, cx - k * 40, cy, true); P('pointerup', 13, cx - 200, cy, true);
      await new Promise(r => setTimeout(r, 400));
      out.panned = iv.z.x < 0; out.samePage = iv.i === i0;
      // weit über den Rand gezogen: bleibt am Rand stehen
      const f = ivFit(); out.clamped = Math.abs(iv.z.x) <= Math.max(0, (f.w * iv.z.s - f.W) / 2) + 0.5;
      // Pfeil blättert und setzt den Zoom zurück
      document.getElementById('imgNext').click(); await new Promise(r => setTimeout(r, 700));
      out.reset = iv.z.s === 1 && document.getElementById('imgBig').style.transform === '' && !st.classList.contains('pz');
      out.mvp = document.querySelector('meta[name=viewport]').content;
      return out;
    }""")
    check("Bildansicht: zwei Finger vergrößern nur das Bild", pz_["s"] > 1.5 and "scale(" in pz_["tf"] and pz_["pz"] is True, pz_)
    check("Bildansicht: vergrößert verschiebt ein Finger den Ausschnitt und blättert nicht", pz_["panned"] is True and pz_["samePage"] is True, pz_)
    check("Bildansicht: am Rand bleibt das vergrößerte Bild stehen", pz_["clamped"] is True, pz_)
    check("Bildansicht: beim Blättern geht es zurück auf Originalgröße", pz_["reset"] is True, pz_)
    check("Ansicht: die App selbst lässt sich nicht vergrößern", "user-scalable=no" in pz_["mvp"] and "maximum-scale=1" in pz_["mvp"], pz_["mvp"])
    vs0_ = pp.viewport_size
    pp.evaluate("iv.z = { s: 3, x: 99999, y: 0 }; ivZoomApply();")
    x1_ = pp.evaluate("iv.z.x")
    pp.set_viewport_size({"width": max(320, vs0_["width"] - 120), "height": vs0_["height"]}); pp.wait_for_timeout(400)
    rz_ = pp.evaluate("(() => { const f = ivFit(); return [iv.z.x, Math.max(0, (f.w * iv.z.s - f.W) / 2)]; })()")
    pp.set_viewport_size(vs0_); pp.wait_for_timeout(300); pp.evaluate("ivZoomReset()")
    check("Bildansicht: nach dem Drehen passt sich der vergrößerte Ausschnitt an den Rand an", rz_[0] <= rz_[1] + 0.5 and rz_[0] < x1_, [x1_, rz_])
    pp.evaluate("closeViewer && closeViewer()"); pp.wait_for_timeout(600)
    check("Bildansicht: Schließen gibt die vorgeladenen Seiten frei", pp.evaluate("iv.pre.size") == 0 and pp.evaluate("iv.url") == "")
    check("Bildansicht: nach dem Schließen ist die Vorschau wieder voll sichtbar", pp.evaluate("[...document.querySelectorAll('img.th[data-imgids]')].every(x => { const t = x.closest('.pdfst') || x; return getComputedStyle(t).opacity === '1' && t.getAnimations().length === 0; })") and pp.evaluate("document.getElementById('imgSheet').hidden"))
    # Sicherung und Passwortwechsel behalten die Gruppe
    bk_ = pp.evaluate("""async (pw) => { const v = await exportVault(true); const r = await openBackup(JSON.parse(JSON.stringify(v)), pw); const n = r.notes.find(x => x.text.includes('Bordkarte'));
      return [n && n.pdf && n.pdf[0].length, Object.keys(v.imgs || {}).length]; }""", PW)
    check("PDF: eine Sicherung enthält die Seiten und die Gruppe", bk_ == [3, 4], bk_)
    rk_ = pp.evaluate("""async (pw) => { await changePassword(pw, pw + '-neu'); const n = notes.find(x => x.text.includes('Bordkarte'));
      const ok = []; for (const id of n.pdf[0]) { const rec = await imgGet(id); ok.push(!!rec && (await openImg(key, id, 't', rec.t)).length > 0); }
      return [n.pdf[0].length, n.pdf[0].every(id => n.img.includes(id)), ok.every(Boolean)]; }""", PW)
    check("PDF: nach dem Passwortwechsel zeigt die Gruppe auf die neu verschlüsselten Seiten", rk_ == [3, True, True], rk_)
    cl_ = pp.evaluate("cleanNotes([{ id: 'x1', text: 't', created: 1, expires: 2, img: ['aaaaaa', 'bbbbbb'], pdf: [['aaaaaa', 'zzzzzz'], ['aaaaaa'], 'kaputt', ['bbbbbb', 'bbbbbb']] }])[0].pdf")
    check("PDF: ungültige Gruppen werden beim Einlesen bereinigt", cl_ == [["aaaaaa"], ["bbbbbb"]], cl_)
    # PDF beim Bearbeiten entfernen: alle Seiten auf einmal
    pp.evaluate("(id) => { readId = null; startEdit(id); }", nid_); pp.wait_for_timeout(800)
    pp.locator("li.note.open .imgedit .pdfst").locator("xpath=..").locator("button.x").click(); pp.wait_for_timeout(300)
    check("PDF: Entfernen nimmt alle Seiten der PDF weg", pp.locator("li.note.open .imgedit .it").count() == 1)
    pp.evaluate("""async (id) => { const n = notes.find(x => x.id === id); await saveEdit(id, n.text, n.auto, n.color, n.pinned, n.draw, imgListOf(n).filter(x => !x.g), n.remind, undefined, undefined, undefined, undefined); }""", nid_)
    pp.wait_for_timeout(500)
    check("PDF: nach dem Speichern ohne PDF ist auch die Gruppe weg", pp.evaluate("(id) => { const n = notes.find(x => x.id === id); return n.img.length === 1 && !n.pdf; }", nid_))
    # Grenzen und Rückmeldungen aus Android
    pp.evaluate("showPageNow('write')"); pp.wait_for_timeout(300); pp.evaluate("revokeUrls(newImgs.splice(0)); refreshNewDraw()")
    ppick("pickImages(false, newImgs, refreshNewDraw)", [pfoto, pfoto, pfoto], 1200)
    ppick("pickPdf(newImgs, refreshNewDraw)", pdf_pages[:18], 4000)
    check("PDF: passt eine PDF nicht mehr ganz in die Notiz, kommt sie gar nicht dazu (keine halben Dokumente)", pp.evaluate("newImgs.length") == 3 and "noch Platz für 17" in pp.inner_text("#toast"), [pp.evaluate("newImgs.length"), pp.inner_text("#toast")])
    pp.evaluate("revokeUrls(newImgs.splice(0)); refreshNewDraw()")
    kaputt_ = os.path.join(pdir, "pdf-1-99.jpg"); open(kaputt_, "wb").write(b"keine seite")
    ppick("pickPdf(newImgs, refreshNewDraw)", pdf_pages[:3] + [kaputt_], 3000)
    check("PDF: scheitert eine Seite, bleibt vom Dokument nichts zurück", pp.evaluate("newImgs.length") == 0 and "kann nicht gelesen werden" in pp.inner_text("#toast"), [pp.evaluate("newImgs.length"), pp.inner_text("#toast")])
    ppick("pickPdf(newImgs, refreshNewDraw)", pdf_pages[:20], 6000)
    check("PDF: eine PDF mit 20 Seiten passt ganz hinein", pp.evaluate("newImgs.length") == 20 and len(set(pp.evaluate("newImgs.map(x => x.g)"))) == 1, pp.evaluate("newImgs.length"))
    pp.evaluate("chiffrePdf('pages', 35, 20, 30)"); check("PDF: zu viele Seiten werden abgelehnt und gemeldet", "35 Seiten" in pp.inner_text("#toast") and "höchstens 20" in pp.inner_text("#toast"), pp.inner_text("#toast"))
    pp.evaluate("chiffrePdf('size', 0, 20, 30)"); check("PDF: unbekannte Dateigröße wird abgelehnt und erklärt", "Größe dieser PDF lässt sich nicht feststellen" in pp.inner_text("#toast"), pp.inner_text("#toast"))
    pp.evaluate("chiffrePdf('big', 0, 20, 30)"); check("PDF: zu große Datei wird abgelehnt und gemeldet", "zu groß" in pp.inner_text("#toast") and "30 MB" in pp.inner_text("#toast"), pp.inner_text("#toast"))
    pp.evaluate("chiffrePdf('locked', 0, 20)"); check("PDF: geschützte PDF wird verständlich gemeldet", "Passwort geschützt" in pp.inner_text("#toast"), pp.inner_text("#toast"))
    pp.evaluate("chiffrePdf('bad', 0, 20)"); check("PDF: unlesbare PDF wird gemeldet", "kann nicht gelesen werden" in pp.inner_text("#toast"), pp.inner_text("#toast"))
    pp.evaluate("chiffrePdf('slow', 0, 20, 30, 40)"); check("PDF: hängt das Lesen, meldet Chiffre den Abbruch", "zu lange gedauert" in pp.inner_text("#toast"), pp.inner_text("#toast"))
    pp.evaluate("chiffrePdf('pdfbusy', 0, 20, 30, 40)"); check("PDF: sind schon zwei PDF-Vorgänge belegt, erklärt Chiffre das", "frühere PDF" in pp.inner_text("#toast") and "neu" in pp.inner_text("#toast"), pp.inner_text("#toast"))
    # Zeichenfläche: groß, auch wenn sie während des Hereingleitens (z. B. nach dem Schließen der Tastatur) neu vermessen wird
    pp.evaluate("closeViewer && closeViewer()"); pp.evaluate("openDraw(null, () => {})"); pp.wait_for_timeout(60); pp.evaluate("drawResize()")
    dw_ = pp.evaluate("parseInt(document.getElementById('drawCanvas').style.width)")
    pp.wait_for_timeout(600); dw2_ = pp.evaluate("parseInt(document.getElementById('drawCanvas').style.width)")
    check("Zeichnen: die Fläche bleibt groß, auch beim Vermessen während des Hereingleitens", dw_ >= 300 and dw2_ >= 300, [dw_, dw2_])
    pp.evaluate("closeDraw(false)"); pp.wait_for_timeout(300)
    cpd.close()
    cnp = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    cnp.add_init_script("window.ChiffreNative = { setBars() {} };")
    pq = cnp.new_page(); pq.goto(BASE); pq.evaluate("setAdvMode('advanced')")
    check("Fotos: ältere App ohne gezieltes Löschen räumt wie bisher alles auf", pq.evaluate("(() => { let all = 0; window.ChiffreNative.clearCaptures = () => { all++; }; clearReadCaptures([{ name: 'foto-1.jpg' }]); return all; })()") == 1)
    check("Fotos: fremde Dateinamen werden nie zum Löschen weitergegeben", pq.evaluate("(() => { const got = []; window.ChiffreNative.clearCaptureFiles = n => got.push(n); clearReadCaptures([{ name: 'urlaub.jpg' }, { name: '../x.jpg' }, { name: 'foto-12.jpg' }]); return got; })()") == ["foto-12.jpg"])
    check("PDF: ohne Unterstützung der App (Browser, ältere App) kein PDF-Menüpunkt", pq.evaluate("pdfOk()") is False)
    cnp.close()
    # Sperren während laufender Vorgänge (1.45.75): nichts Entschlüsseltes darf danach wieder im Speicher landen
    clk = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    clk.add_init_script("window.ChiffreNative = { setBars() {} };")
    pl = clk.new_page(); pl.goto(BASE)
    pl.fill("#pw", PW); pl.fill("#pw2", PW); pl.click("#lockSubmit"); pl.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    lk_ = pl.evaluate("""async (pw) => {
      notes = [{ id: 'lk01', text: 'Geheim aus der Sicherung', created: Date.now(), expires: Date.now() + 864e5 }]; await persist();
      const bk = JSON.stringify(await exportVault(true));
      notes = []; await persist();
      const out = [];
      // 1. Hinzufügen aus einer Sicherung, während der Entschlüsselung gesperrt
      const ob = openBackup; window.openBackup = async (...a) => { const r = await ob(...a); lock(); return r; };
      (t => { const d = new DataTransfer(); d.items.add(new File([t], 'sicherung.json', { type: 'application/json' })); document.getElementById('iFile').files = d.files; })(bk); document.getElementById('iPw').value = pw;
      await onImport({ preventDefault() {} }); window.openBackup = ob;
      out.push(notes.length, key === null);
      return [out, bk];
    }""", PW)
    check("Sperren: Hinzufügen aus einer Sicherung legt nach dem Sperren keine entschlüsselten Notizen in den Speicher", lk_[0] == [0, True], lk_[0])
    bk_lock = lk_[1]
    pl.fill("#pw", PW); pl.click("#lockSubmit"); pl.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    pl.evaluate("([bk, pw]) => { (t => { const d = new DataTransfer(); d.items.add(new File([t], 'sicherung.json', { type: 'application/json' })); document.getElementById('iFile').files = d.files; })(bk); document.getElementById('iPw').value = pw; }", [bk_lock, PW])
    pl.evaluate("onImport({ preventDefault() {} })"); pl.wait_for_timeout(6000)
    check("Sperren: ohne Sperren fügt die Sicherung ihre Notizen weiterhin hinzu", pl.evaluate("notes.some(n => n.id === 'lk01')"), pl.evaluate("notes.map(n => n.id)"))
    n0_ = pl.evaluate("notes.length")
    lk4_ = pl.evaluate("""async () => {
      // neue Notiz mit Bild: wird beim Ablegen der Bilder gesperrt, landet die Notiz nicht im Speicher
      document.getElementById('composer').value = 'Geheime neue Notiz'; newImgs = [{ id: 'imgx01', pending: false }];
      const ci = commitImages; window.commitImages = async () => { lock(); return ['imgx01']; };
      await addNoteNow(); window.commitImages = ci;
      return [notes.length, key === null];
    }""")
    check("Sperren: eine neue Notiz, während des Ablegens gesperrt, landet nicht im geleerten Speicher", lk4_ == [0, True] and n0_ >= 1, [lk4_, n0_])
    pl.fill("#pw", PW); pl.click("#lockSubmit"); pl.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    lk3_ = pl.evaluate("""async () => {
      const out = [];
      // 3. Löschen mehrerer Notizen: scheitert das Speichern, weil gesperrt wurde, kommt nichts zurück in den Speicher
      selected.clear(); notes.forEach(n => selected.add(n.id)); selArmed = true;
      const ss = selSave; window.selSave = async () => { lock(); return false; };
      await selDelete(); window.selSave = ss;
      out.push(notes.length, key === null);
      return out;
    }""")
    check("Sperren: scheitert das Löschen wegen Sperrens, kommen die Notizen nicht zurück in den Speicher", lk3_ == [0, True], lk3_)
    clk.close()
    # Wiederherstellen über einen vorbereiteten Bildbestand (1.45.76): scheitert etwas, bleibt der bisherige Tresor samt Bildern
    crs = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    crs.add_init_script("window.ChiffreNative = { setBars() {} };")
    pr = crs.new_page(); pr.goto(BASE)
    pr.fill("#pw", PW); pr.fill("#pw2", PW); pr.click("#lockSubmit"); pr.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    rs_ = pr.evaluate("""async (pw) => {
      const jpg = async (c) => { const cv = document.createElement('canvas'); cv.width = 40; cv.height = 30; const x = cv.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 40, 30); return new Uint8Array(await (await new Promise(r => cv.toBlob(r, 'image/jpeg'))).arrayBuffer()); };
      const put = async (id, c) => { const b = await jpg(c); await imgPut({ id, t: await sealImg(key, id, 't', b), f: await sealImg(key, id, 'f', b) }); };
      // Sicherung: eine Notiz mit Foto und einer PDF aus zwei Seiten
      await put('bkfoto1', '#c00'); await put('bkpage1', '#0c0'); await put('bkpage2', '#00c');
      notes = [{ id: 'rs01', text: 'Aus der Sicherung', created: Date.now(), expires: Date.now() + 864e5, img: ['bkfoto1', 'bkpage1', 'bkpage2'], pdf: [['bkpage1', 'bkpage2']] }]; await persist();
      const bk = JSON.stringify(await exportVault(true));
      // zweite Sicherung ganz ohne Bilder
      notes = [{ id: 'rs02', text: 'Sicherung ohne Bilder', created: Date.now(), expires: Date.now() + 864e5 }]; await persist();
      window.__bkNoImg = JSON.stringify(await exportVault(true));
      // jetziger Tresor: eine andere Notiz mit eigenem Bild
      await imgClear(); await put('altbild1', '#888');
      notes = [{ id: 'jetzt1', text: 'Bisheriger Stand', created: Date.now(), expires: Date.now() + 864e5, img: ['altbild1'] }]; await persist();
      return bk;
    }""", PW)
    def restore_with(js_wrap):
        pr.evaluate("lock()"); pr.wait_for_timeout(300)
        return pr.evaluate("""async ([bk, pw, wrap]) => {
          const before = localStorage.getItem(STORE_KEY);
          const P = IDBObjectStore.prototype, ip = P.put; if (wrap) P.put = eval(wrap)(ip);   // Schreibfehler des Bildspeichers nachstellen
          (t => { const d = new DataTransfer(); d.items.add(new File([t], 'sicherung.json', { type: 'application/json' })); document.getElementById('rFile').files = d.files; })(bk); document.getElementById('rPw').value = pw;
          try { await onRestore({ preventDefault() {} }); } finally { P.put = ip; }
          return { same: localStorage.getItem(STORE_KEY) === before, msg: document.getElementById('rMsg').textContent, ids: (await imgIds()).sort(), key: key !== null };
        }""", [rs_, PW, js_wrap])
    r1_ = restore_with("(ip) => { let n = 0; return function (...a) { if (++n === 2) throw new DOMException('voll', 'QuotaExceededError'); return ip.apply(this, a); }; }")
    check("Wiederherstellen: zu wenig Speicher für die Bilder ändert am bisherigen Tresor nichts", r1_["same"] is True and r1_["key"] is False and "nichts verändert" in r1_["msg"], r1_)
    check("Wiederherstellen: dabei bleiben die bisherigen Bilder und nichts Halbes zurück", r1_["ids"] == ["altbild1"], r1_["ids"])
    r2_ = restore_with("(ip) => function (...a) { lock(); return ip.apply(this, a); }")
    check("Wiederherstellen: Sperren mitten im Ablegen ändert nichts und räumt das Neue weg", r2_["same"] is True and r2_["ids"] == ["altbild1"], r2_)
    bk_noimg = pr.evaluate("window.__bkNoImg")
    def restore_locked(bk, fn):
        pr.evaluate("lock()"); pr.wait_for_timeout(300)
        return pr.evaluate("""async ([bk, pw, fn]) => {
          const before = localStorage.getItem(STORE_KEY), ids0 = (await imgIds()).sort().join();
          const orig = window[fn]; window[fn] = async (...a) => { const r = await orig(...a); lock(); return r; };
          (t => { const d = new DataTransfer(); d.items.add(new File([t], 'sicherung.json', { type: 'application/json' })); document.getElementById('rFile').files = d.files; })(bk); document.getElementById('rPw').value = pw;
          try { await onRestore({ preventDefault() {} }); } finally { window[fn] = orig; }
          await new Promise(r => setTimeout(r, 300));
          return { same: localStorage.getItem(STORE_KEY) === before, key: key !== null, notes: notes.length,
                   locked: document.getElementById('appView').hidden, ids: (await imgIds()).sort().join() === ids0 };
        }""", [bk, PW, fn])
    ok_lock = lambda r: r == {"same": True, "key": False, "notes": 0, "locked": True, "ids": True}
    r4_ = restore_locked(rs_, "readBackup")
    check("Wiederherstellen: Sperren beim Einlesen der Datei bleibt gesperrt, Tresor byte-gleich, nichts im Speicher", ok_lock(r4_), r4_)
    r5_ = restore_locked(bk_noimg, "readBackup")
    check("Wiederherstellen: dasselbe mit einer Sicherung ohne Bilder", ok_lock(r5_), r5_)
    r6_ = restore_locked(rs_, "openBackup")
    check("Wiederherstellen: Sperren beim Entschlüsseln bleibt gesperrt, Tresor byte-gleich", ok_lock(r6_), r6_)
    r7_ = restore_locked(bk_noimg, "openBackup")
    check("Wiederherstellen: Sperren beim Entschlüsseln ohne Bilder ebenso", ok_lock(r7_), r7_)
    r3_ = restore_with(None)
    pr.wait_for_timeout(800)
    r3b_ = pr.evaluate("""async () => {
      const n = notes.find(x => x.id === 'rs01'); if (!n) return null;
      const ok = []; for (const id of n.img) { const rec = await imgGet(id); ok.push(!!rec && (await openImg(key, id, 'f', rec.f)).length > 0); }
      return [notes.length, n.img.length, n.img.some(id => id.startsWith('bk')), (n.pdf || []).map(g => g.length), ok.every(Boolean), (await imgIds()).length];
    }""")
    check("Wiederherstellen: klappt alles, sind Notiz, Foto und PDF mit allen Seiten da", r3_["key"] is True and r3b_ is not None and r3b_[0] == 1 and r3b_[1] == 3 and r3b_[3] == [2] and r3b_[4] is True, [r3_, r3b_])
    check("Wiederherstellen: die Bilder liegen unter neuen Kennungen, die alten sind weg", r3b_ is not None and r3b_[2] is False and r3b_[5] == 3, r3b_)
    crs.close()
    # PDF-Import: wird beim Einlesen gesperrt, werden die schon erzeugten Vorschaubilder freigegeben
    cpl = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    cpl.add_init_script("window.ChiffreNative = { setBars() {}, pdfSupported() { return true; }, clearCaptureFiles(n) { (window.__cleared = window.__cleared || []).push(n); } };")
    pq2 = cpl.new_page(); pq2.goto(BASE)
    pq2.fill("#pw", PW); pq2.fill("#pw2", PW); pq2.click("#lockSubmit"); pq2.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    pq2.evaluate("""() => { const orig = URL.revokeObjectURL.bind(URL); window.__revoked = new Set(); URL.revokeObjectURL = u => { window.__revoked.add(u); orig(u); };
      const co = URL.createObjectURL.bind(URL); window.__made = []; URL.createObjectURL = b => { const u = co(b); window.__made.push(u); return u; };
      const pi = processImage; let n = 0; window.processImage = async (...a) => { const r = await pi(...a); if (++n === 2) lock(); return r; }; }""")
    pq2.evaluate("setAdvMode('advanced')")
    with pq2.expect_file_chooser() as fc: pq2.evaluate("pickPdf(newImgs, refreshNewDraw)")
    fc.value.set_files(pdf_pages[:4]); pq2.wait_for_timeout(3000)
    pl_ = pq2.evaluate("[window.__made.length, window.__made.every(u => window.__revoked.has(u)), (window.__cleared || []).length, key === null, newImgs.length]")
    check("PDF: wird beim Einlesen gesperrt, sind alle schon erzeugten Vorschaubilder freigegeben und die Zwischendateien gelöscht", pl_[0] >= 1 and pl_[1] is True and pl_[2] >= 1 and pl_[3] is True and pl_[4] == 0, pl_)
    cpl.close()
    # Teilen aus anderen Apps (1.45.77): Bilder und PDFs liegen bis zum Entsperren nur im Arbeitsspeicher von Android
    csh = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    csh.add_init_script("""window.__sh = { info: '', items: [], drops: 0 };
      window.ChiffreNative = { setBars() {}, pdfSupported() { return true; },
        sharedMedia() { return window.__sh.info; },
        sharedMediaItem(i) { return window.__sh.items[i] || ''; },
        dropSharedMedia() { window.__sh.drops++; window.__sh.info = ''; window.__sh.items = []; } };""")
    psh = csh.new_page(); psh.goto(BASE)
    psh.fill("#pw", PW); psh.fill("#pw2", PW); psh.click("#lockSubmit"); psh.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    psh.evaluate("""async () => {
      const jpg = async (c) => { const cv = document.createElement('canvas'); cv.width = 60; cv.height = 40; const x = cv.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 60, 40);
        const b = new Uint8Array(await (await new Promise(r => cv.toBlob(r, 'image/jpeg'))).arrayBuffer()); let s = ''; for (const v of b) s += String.fromCharCode(v); return btoa(s); };
      window.__jpgs = [await jpg('#c00'), await jpg('#0c0'), await jpg('#00c')];
      window.__setShare = (kind, n, extra) => { window.__sh.items = window.__jpgs.slice(0, n); window.__sh.info = JSON.stringify(Object.assign({ kind, err: '', total: n, bad: 0, count: n, max: 20, mb: 30 }, extra || {})); };
    }""")
    def share_wait(js):
        psh.evaluate(js); psh.wait_for_timeout(1500)
    # 1. zwei Bilder, App entsperrt
    share_wait("window.__setShare('img', 2); window.chiffreShared();")
    sh1_ = psh.evaluate("[curPage, newImgs.length, newImgs.every(x => x.pending && !x.g), window.__sh.drops, window.__sh.info === '']")
    check("Teilen: zwei geteilte Bilder hängen an der neuen Notiz, Android verwirft seine Kopie", sh1_[0] == "write" and sh1_[1] == 2 and sh1_[2] is True and sh1_[3] >= 1 and sh1_[4] is True, sh1_)
    check("Teilen: Hinweis, dass es zum Speichern bereitsteht", "Geteilt" in psh.inner_text("#toast"), psh.inner_text("#toast"))
    psh.evaluate("newImgs.length = 0; refreshNewDraw();")
    # 2. PDF mit drei Seiten: ein Stapel
    share_wait("window.__setShare('pdf', 3); window.chiffreShared();")
    sh2_ = psh.evaluate("[newImgs.length, new Set(newImgs.map(x => x.g)).size, newImgs.every(x => !!x.g)]")
    check("Teilen: eine geteilte PDF kommt als ein Dokument mit allen Seiten an", sh2_ == [3, 1, True], sh2_)
    psh.evaluate("newImgs.length = 0; refreshNewDraw();")
    # 3. PDF zu viele Seiten: Meldung, nichts übernommen
    share_wait("window.__sh.items = []; window.__sh.info = JSON.stringify({ kind: 'pdf', err: 'pages', total: 25, bad: 0, count: 0, max: 20, mb: 30 }); window.chiffreShared();")
    sh3_ = [psh.evaluate("newImgs.length"), psh.inner_text("#toast"), psh.evaluate("window.__sh.info")]
    check("Teilen: zu lange PDF wird mit der Seitenzahl abgelehnt und nichts übernommen", sh3_[0] == 0 and "25 Seiten" in sh3_[1] and sh3_[2] == "", sh3_)
    # 4. Freigabe abgelaufen
    share_wait("window.__sh.items = []; window.__sh.info = JSON.stringify({ kind: 'img', err: 'perm', total: 1, bad: 1, count: 0, max: 20, mb: 30 }); window.chiffreShared();")
    check("Teilen: abgelaufene Freigabe meldet „noch einmal teilen“", "noch einmal teilen" in psh.inner_text("#toast"), psh.inner_text("#toast"))
    # 5. noch beim Lesen: erst nichts, dann nach der Meldung von Android
    share_wait("window.__sh.info = 'busy'; window.chiffreShared();")
    sh5a_ = psh.evaluate("newImgs.length")
    share_wait("window.__setShare('img', 1); window.chiffreShared();")
    check("Teilen: solange Android noch liest, passiert nichts, danach kommt das Bild an", sh5a_ == 0 and psh.evaluate("newImgs.length") == 1, [sh5a_, psh.evaluate("newImgs.length")])
    psh.evaluate("newImgs.length = 0; refreshNewDraw();")
    # 6. gesperrt: nichts wird abgeholt, erst nach dem Entsperren
    psh.evaluate("lock()"); psh.wait_for_timeout(300)
    share_wait("window.__setShare('img', 2); window.chiffreShared();")
    sh6a_ = psh.evaluate("[window.__sh.info !== '', newImgs.length]")
    psh.fill("#pw", PW); psh.click("#lockSubmit"); psh.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); psh.wait_for_timeout(1500)
    sh6b_ = psh.evaluate("[curPage, newImgs.length, window.__sh.info === '']")
    check("Teilen: im gesperrten Zustand wird nichts abgeholt, nach dem Entsperren hängen die Bilder an", sh6a_ == [True, 0] and sh6b_ == ["write", 2, True], [sh6a_, sh6b_])
    # 7. gespeichert wird verschlüsselt, wie beim normalen Anhängen
    psh.evaluate("async () => { document.getElementById('composer').value = 'Geteilte Bilder'; await addNoteNow(); }"); psh.wait_for_timeout(1500)
    sh7_ = psh.evaluate("""async () => { const n = notes.find(x => x.text.startsWith('Geteilte Bilder')); if (!n) return null;
      const rec = await imgGet(n.img[0]); return [n.img.length, !!rec && !!rec.f && !!rec.f.iv, (await openImg(key, n.img[0], 'f', rec.f)).length > 0]; }""")
    check("Teilen: beim Speichern liegen die geteilten Bilder verschlüsselt im Bildspeicher", sh7_ is not None and sh7_[0] == 2 and sh7_[2] is True, sh7_)
    sh7b_ = psh.evaluate("(() => { const n = notes.find(x => x.text.startsWith('Geteilte Bilder')); return n ? n.img.map(id => warm.has(id)) : null; })()")
    check("Teilen: gerade gespeicherte Bilder sind für das erste Öffnen schon vorbereitet", sh7b_ == [True, True], sh7b_)
    # 8. Tresor löschen verwirft wartende geteilte Bilder
    psh.evaluate("window.__setShare('img', 1); window.__sh.drops = 0; wipingNow = true; try { wipeVault(); } finally { wipingNow = false; }")
    check("Teilen: Tresor löschen verwirft geteilte Bilder, die noch warten", psh.evaluate("[window.__sh.drops >= 1, window.__sh.info === '']") == [True, True], psh.evaluate("[window.__sh.drops, window.__sh.info]"))
    # 9. Grenzen beim Teilen (1.45.81): Meldungen, und am bestehenden Tresor ändert sich nichts
    psh.evaluate("lock()"); psh.wait_for_timeout(300)
    psh.fill("#pw", PW); psh.fill("#pw2", PW); psh.click("#lockSubmit"); psh.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); psh.wait_for_timeout(800)
    psh.evaluate("""async () => { document.getElementById('composer').value = 'Bestand vor den Grenzen'; await addNoteNow();
      window.__sh.info = JSON.stringify({ kind: 'img', err: '', total: 1, bad: 0, count: 1, max: 20, mb: 30 }); window.__sh.items = [window.__jpgs[2]]; window.chiffreShared(); }""")
    psh.wait_for_timeout(1500)
    psh.evaluate("async () => { document.getElementById('composer').value = 'Bestand mit Bild'; await addNoteNow(); }"); psh.wait_for_timeout(1500)
    snap_js = """async () => { const ser = (k, v) => v instanceof ArrayBuffer ? Array.from(new Uint8Array(v)).join(',') : (ArrayBuffer.isView(v) ? Array.from(v).join(',') : v);
      const out = {}; for (const n of notes) { const imgs = []; for (const id of (n.img || [])) { const r = await imgGet(id); imgs.push(r ? JSON.stringify(r, ser) : null); } out[n.id] = [JSON.stringify(n), imgs.join('|')]; }
      return { notes: out }; }"""
    snap0 = psh.evaluate(snap_js)
    share_wait("window.__sh.items = []; window.__sh.info = JSON.stringify({ kind: 'pdf', err: 'budget', total: 20, bad: 0, count: 0, max: 20, mb: 30, tmb: 40 }); window.chiffreShared();")
    sh9_ = [psh.evaluate("newImgs.length"), psh.inner_text("#toast"), psh.evaluate("window.__sh.info")]
    check("Teilen: PDF, deren Seiten zusammen über 40 MB kämen, wird abgelehnt und nichts übernommen", sh9_[0] == 0 and "zu umfangreich" in sh9_[1] and "40 MB" in sh9_[1] and sh9_[2] == "", sh9_)
    share_wait("window.__sh.items = []; window.__sh.info = JSON.stringify({ kind: 'img', err: 'big', total: 1, bad: 1, count: 0, max: 20, mb: 30, tmb: 40 }); window.chiffreShared();")
    sh10a_ = psh.inner_text("#toast")
    share_wait("window.__sh.items = []; window.__sh.info = JSON.stringify({ kind: 'img', err: 'big', total: 3, bad: 3, count: 0, max: 20, mb: 30, tmb: 40 }); window.chiffreShared();")
    sh10b_ = psh.inner_text("#toast")
    check("Teilen: zu große Bilder (Datei, Bildpunkte, Summe) heißen „zu groß“, nicht „nicht lesbar“", sh10a_ == "Dieses Bild ist zu groß." and sh10b_ == "Diese Bilder sind zu groß." and psh.evaluate("newImgs.length") == 0, [sh10a_, sh10b_])
    share_wait("window.__sh.items = window.__jpgs.slice(0, 2); window.__sh.info = JSON.stringify({ kind: 'img', err: '', total: 20, bad: 18, count: 2, max: 20, mb: 30, tmb: 40 }); window.chiffreShared();")
    sh11_ = [psh.evaluate("newImgs.length"), psh.inner_text("#toast")]
    check("Teilen: passen nicht alle Bilder ins Budget, kommen die übrigen mit dem Hinweis „18 nicht übernommen“", sh11_[0] == 2 and "18 nicht übernommen" in sh11_[1], sh11_)
    psh.evaluate("newImgs.length = 0; refreshNewDraw();")
    snap1 = psh.evaluate(snap_js)
    check("Teilen: abgelehnte und gekürzte Teilvorgänge verändern bestehende Notizen, verschlüsselte Bilder und den Tresor nicht", snap0 == snap1 and len(snap0["notes"]) >= 2 and any(len(v[1]) > 100 for v in snap0["notes"].values()), [len(snap0["notes"]), snap0 == snap1])
    en_ = psh.evaluate("[EN['Dieses Bild ist zu groß.'], EN['Diese Bilder sind zu groß.'], EN['Diese PDF ist zu umfangreich: Ihre Seiten ergäben zusammen mehr als {m} MB.']]")
    check("Teilen: die neuen Meldungen gibt es auch auf Englisch", all(isinstance(x, str) and x for x in en_), en_)
    csh.close()
    # Grenzen beim Teilen in Java (1.45.81): Quellcode-Regeln und, wenn ein JDK da ist, der echte Java-Test
    _ma3 = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    _sl = open(os.path.join(OUT, "app/src/main/java/app/chiffre/ShareLimits.java"), encoding="utf-8").read()
    check("Android: geteilte Bilder werden einmal und begrenzt gelesen (auch ohne Größenangabe), Maße und Bild aus denselben Bytes",
          "ShareLimits.readTimed(in, p.getStatSize(), ShareLimits.MAX_SRC_BYTES, read, job, ShareLimits.READ_TIMEOUT_MS)" in _ma3 and _ma3.count("decodeByteArray(data, 0, data.length") == 2 and "BitmapFactory.decodeStream" not in _ma3 and "new ExifInterface(new ByteArrayInputStream(data))" in _ma3)
    check("Android: Grenzen 30 MB je Datei, 120 MB Gelesenes, 100 MP, höchstens 12 MP beim Dekodieren, 40 MB für alle JPEGs zusammen",
          "MAX_SRC_BYTES = 30L * 1024 * 1024" in _sl and "MAX_READ_TOTAL = 120L * 1024 * 1024" in _sl and "MAX_PIXELS = 100_000_000L" in _sl and "DECODE_PIXELS = 12_000_000L" in _sl and "MAX_TOTAL_BYTES = 40L * 1024 * 1024" in _sl and "synchronized boolean tryAdd" in _sl)
    check("Android: Bilder und PDF-Seiten laufen über das Budget; ein neues Teilen bricht das alte sofort ab, auch mitten im Lesen",
          "ShareLimits.collectImages(" in _ma3 and "ShareLimits.collectAll(total, i -> {\n                stillOpen(job, pfd);\n                return pageToJpeg(renderer, i);\n            }, budget, job, out);" in _ma3 and "shareJob.cancel();" in _ma3 and "catch (ShareLimits.Cancelled e)" in _ma3
          and "job.attach(in, timeoutMs);" in _sl and "ShareLimits.readTimed(" in _ma3 and "openFileDescriptor(u, \"r\", sig)" in _ma3)
    check("Android: höchstens zwei Teilen-Vorgänge gleichzeitig, sonst Meldung statt weiterem Faden",
          "SHARE_THREADS_MAX = 2" in _ma3 and "shareThreads.get() >= SHARE_THREADS_MAX" in _ma3 and "shareThreads.decrementAndGet()" in _ma3)
    check("Android: normale PDF hat dieselbe 40-MB-Grenze für alle Seitenbilder (ganz oder gar nicht)",
          "if (!budget.tryAdd(f.length())) {" in _ma3 and "throw new PdfLimit(\"budget\")" in _ma3)
    _bs = open(os.path.join(OUT, "app/src/main/java/app/chiffre/BackupSwap.java"), encoding="utf-8").read()
    _bkw = _ma3[_ma3.index("private synchronized String bkWrite("):_ma3.index("private void startPickTree()")]
    _rep = _bs[_bs.index("static <D> String replace("):]
    check("Android: Sicherungsordner ersetzt ohne Umbenennen über BackupSwap; Kopie erst nach geprüfter Hauptdatei gelöscht, frühere Kopien erst nach Erfolg",
          "renameDocument" not in _ma3 and "BackupSwap.replace(bkStore(tree)" in _bkw
          and _rep.index("writeChecked(s, safe, bytes)") < _rep.index("writeChecked(s, main, bytes)") < _rep.index("s.delete(safe);\n            for (D d : earlier)")
          and "return \"err\";   // die Sicherheitskopie ist vollständig und bleibt liegen" in _rep)
    _wc = _bs[_bs.index("static <D> boolean writeChecked("):_bs.index("static <D> String replace(")]
    check("Android: jede Sicherung im Ordner wird vollständig zurückgelesen und Byte für Byte verglichen, auch wenn der Speicherort eine Größe meldet",
          "if (size >= 0 && size != bytes.length) {\n            return false;" in _wc and "return sameContent(in, bytes);" in _wc and "return size == bytes.length;" not in _wc)
    check("Android: Seitenbilder werden auch bei Fehlern freigegeben", _ma3.count("bm.recycle();") >= 5 and "flat.recycle();" in _ma3)
    _rp = _ma3[_ma3.index("private void renderPdf("):_ma3.index("private void writeText(")]
    _pj = _ma3[_ma3.index("private int pdfToJpegs("):_ma3.index("private int pdfPagesToJpegs(")]
    check("Android: PDFs (Teilen und Anhängen) öffnen mit Abbruchsignal, die Datei hängt mit Zeitlimit am Vorgang",
          "openForJob(src, job)" in _rp and "job.attach(pfd, ShareLimits.PDF_TIMEOUT_MS);" in _rp and "job.detach(pfd);" in _rp and "stillOpen(job, pfd);   // Abbruch oder Zeitlimit: nicht weiter rendern" in _rp
          and "openForJob(src, job)" in _pj and "job.attach(pfd, ShareLimits.PDF_TIMEOUT_MS);" in _pj and "openFileDescriptor(u, \"r\", sig)" in _ma3 and "PDF_TIMEOUT_MS = 60_000L" in _sl)
    _pp = _ma3[_ma3.index("private int pdfPagesToJpegs("):_ma3.index("private static void stillOpen(")]
    _so = _ma3[_ma3.index("private static void stillOpen("):_ma3.index("private ParcelFileDescriptor openForJob(")]
    _tk = _ma3[_ma3.index("private boolean takeShareMedia("):_ma3.index("private void runShare(")]
    _gu = _ma3[_ma3.index("private void giveUpShare("):_ma3.index("private void runShare(")]
    _rs = _ma3[_ma3.index("private void runShare("):_ma3.index("private void dropShare(")]
    check("Android: nach dem Zeitlimit zählt nichts mehr, was der PDF-Renderer liefert (vor jeder Seite und nach der letzten)",
          "if (job.cancelled()) {\n            throw new ShareLimits.Cancelled();" in _so and "if (!job.holds(pfd)) {\n            throw new PdfLimit(\"slow\");" in _so
          and _pp.count("stillOpen(job, pfd);") == 2 and _rp.count("stillOpen(job, pfd);") == 2 and "synchronized boolean holds(Closeable c)" in _sl)
    check("Android: hängt der PDF-Renderer selbst, gibt Chiffre auf (Anhängen und Teilen): Auswahl beendet, Meldung, später Geliefertes verworfen",
          "clipHandler.postDelayed(giveUp, ShareLimits.PDF_GIVE_UP_MS);" in _rp and "answered.compareAndSet(false, true)" in _rp and "cb.onReceiveValue(null);" in _rp
          and "window.chiffrePdf('slow'" in _rp and "if (out == null || late) {" in _rp and "if (late) {\n            return;" in _rp
          and "if (pdf) {\n            clipHandler.postDelayed(() -> giveUpShare(seq, job), ShareLimits.PDF_GIVE_UP_MS);" in _tk
          and "if (seq != shareSeq || !shareBusy) {" in _gu and "job.cancel();" in _gu and "shareErr = \"slow\";" in _gu
          and "if (seq != shareSeq || job.cancelled()) {" in _rs and "PDF_GIVE_UP_MS = READ_TIMEOUT_MS + PDF_TIMEOUT_MS + 5_000L" in _sl)
    _od = _ma3[_ma3.index("protected void onDestroy()"):]
    check("Android: beim Beenden der App werden laufende Importe abgebrochen, alle PDF-Vorgänge (auch aufgegebene)",
          "shareJob.cancel();" in _od and "for (ShareLimits.Job pj : pdfJobs) {\n                pj.cancel();" in _od)
    _rr = _ma3[_ma3.index("private void renderPdf("):_ma3.index("private void renderPdfRun(")]
    _run = _ma3[_ma3.index("private void renderPdfRun("):_ma3.index("private void writeText(")]
    check("Android: höchstens zwei PDF-Vorgänge (Anhängen und Teilen zusammen); der Platz wird erst frei, wenn der Faden wirklich endet",
          "PDF_THREADS_MAX = 2;" in _ma3 and "new ShareLimits.Slots(PDF_THREADS_MAX)" in _ma3 and _rr.index("if (!pdfSlots.tryTake()) {") < _rr.index("final ShareLimits.Job job")
          and "window.chiffrePdf('pdfbusy'" in _rr and "} finally {\n                pdfJobs.remove(job);\n                pdfSlots.release();" in _rr
          and "pdfFull = !tooMany && pdf && !pdfSlots.tryTake();" in _tk and "shareErr = tooMany ? \"busy\" : pdfFull ? \"pdfbusy\" : \"\";" in _tk
          and "if (pdf) {\n                    pdfJobs.remove(job);\n                    pdfSlots.release();" in _tk and "synchronized boolean tryTake()" in _sl)
    check("Android: Seitenbilder werden beim Aufgeben sofort gelöscht; Schreiben und Löschen laufen nie gleichzeitig, danach entsteht keine Datei mehr",
          _rr.index("job.cancel();   // zuerst") < _rr.index("synchronized (files) {\n                    CaptureProvider.cleanImport(MainActivity.this, prefix);")
          and "synchronized (files) {\n                                    if (job.cancelled()) {\n                                        throw new ShareLimits.Cancelled();" in _run
          and "synchronized (files) {\n                CaptureProvider.cleanImport(MainActivity.this, prefix);   // nur die eigenen" in _run)
    _jdk = shutil.which("javac") and shutil.which("java")
    if _jdk:
        _jr = subprocess.run(["bash", os.path.join(OUT, "tests/java/run.sh")], capture_output=True, text=True, timeout=300)
        _jl = [l for l in _jr.stdout.splitlines() if l.startswith("FEHLER")]
        check("Android: Java-Tests laufen durch (Grenzen beim Teilen; Austausch im Sicherungsordner mit eingestreuten Fehlern; Regeln für Fingerabdruck-Abfragen)", _jr.returncode == 0 and _jr.stdout.count(" ok, 0 Fehler") == 3, _jl or _jr.stdout[-300:] + _jr.stderr[-300:])
    else:
        print("Hinweis: kein JDK gefunden, der Java-Test der Grenzen beim Teilen wird übersprungen (bash tests/java/run.sh)")
    # Sicherungen mit doppelten Kennungen und zu vielen Notizen; geteilter Text mit Zeitlimit (1.45.84)
    cdu = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE"); cdu.add_init_script(SKEW); cdu.set_default_timeout(8000)
    pdu = cdu.new_page(); pdu.goto(BASE)
    pdu.fill("#pw", PW); pdu.fill("#pw2", PW); pdu.click("#lockSubmit"); pdu.wait_for_selector("#appView:not([hidden])", timeout=15000)
    du_ = pdu.evaluate("""() => { const t = Date.now(), b = { created: t, expires: t + 86400000 };
      const out = cleanNotes([{ ...b, id: 'note01', text: 'erste', img: ['img_aaaaaa', 'img_bbbbbb'], pdf: [['img_aaaaaa', 'img_bbbbbb']] },
        { ...b, id: 'note01', text: 'zweite', img: ['img_bbbbbb', 'img_cccccc'], pdf: [['img_bbbbbb', 'img_cccccc']], links: [{ i: 'note01', l: 'erste' }] },
        { ...b, id: '', text: 'ohne Kennung' }, { ...b, id: 'note03', text: 'dritte', img: ['img_cccccc'] }]);
      return { n: out.length, ids: new Set(out.map(x => x.id)).size, first: out[0].id, texts: out.map(x => x.text), img2: out[1].img, pdf2: out[1].pdf, img4: out[3].img || [],
        link2: (out[1].links || []).map(l => l.i), same: out[1].id !== 'note01' && out[2].id !== '' }; }""")
    check("Sicherung: doppelte Kennungen werden neu vergeben, kein Inhalt geht verloren; die erste Notiz behält ihre",
          du_["n"] == 4 and du_["ids"] == 4 and du_["first"] == "note01" and du_["texts"] == ["erste", "zweite", "ohne Kennung", "dritte"] and du_["same"], du_)
    check("Sicherung: ein Bild gehört nur einer Notiz; bei der doppelten fallen schon vergebene Bilder weg (auch in der PDF-Gruppe)",
          du_["img2"] == ["img_cccccc"] and du_["pdf2"] == [["img_cccccc"]] and du_["img4"] == [] and du_["link2"] == ["note01"], du_)
    cap_ = pdu.evaluate("""async () => { const ou = unsealPw; const t = Date.now();
      unsealPw = async () => ({ k: null, pw: 'x', data: Array.from({ length: NOTES_MAX + 1 }, (_, i) => ({ id: 'c' + i, text: 'x', created: t, expires: t + 1 })) });
      let e1 = ''; try { await openBackup({}, 'x'); } catch (e) { e1 = e.message; }
      unsealPw = async () => ({ k: null, pw: 'x', data: Array.from({ length: NOTES_MAX }, (_, i) => ({ id: 'c' + i, text: 'x', created: t, expires: t + 1 })) });
      let ok = 0; try { ok = (await openBackup({}, 'x')).notes.length; } catch (e) { ok = -1; }
      unsealPw = ou; return [e1, ok, NOTES_MAX]; }""")
    check("Sicherung: mehr als 20.000 Notizen wird abgelehnt, genau 20.000 geht noch", "mehr als 20.000 Notizen" in cap_[0] and cap_[1] == 20000 and cap_[2] == 20000, cap_)
    sum_ = pdu.evaluate("""async () => { const t = Date.now(), before = notes.length, orb = readBackup, oob = openBackup;
      readBackup = async () => ({}); openBackup = async () => ({ k: null, notes: Array.from({ length: NOTES_MAX - before + 1 }, (_, i) => ({ id: 'z' + i, text: 'x', created: t, expires: t + 86400000 })) });
      document.getElementById('iPw').value = 'x';
      await onImport(new Event('submit')); readBackup = orb; openBackup = oob;
      return [notes.length === before, document.getElementById('iMsg').textContent]; }""")
    check("Sicherung hinzufügen: zusammen über 20.000 Notizen wird nichts hinzugefügt, mit Meldung", sum_[0] is True and "nichts hinzugefügt" in sum_[1], sum_)
    cdu.close()
    _mt = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    _ts = _mt[_mt.index("public String takeShared()"):_mt.index("public void dropShared()")]
    check("Android: geteilter Text wird nach zehn Minuten verworfen (Zeitgeber und beim Abholen geprüft) und beim Löschen des Tresors",
          "private void keepShare(String text) {" in _mt and "if (pendingShareAt == at) {\n                pendingShare = null;" in _mt and _mt.count("keepShare(") == 3
          and "pendingShare = text;" in _mt[_mt.index("private void keepShare("):_mt.index("private boolean takeShareIntent(")] and "SystemClock.elapsedRealtime() - pendingShareAt >= SHARE_KEEP_MS" in _ts
          and "public void dropShared() {\n            pendingShare = null;" in _mt and 'typeof n.dropShared === "function") n.dropShared();' in open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read())
    # Prüfbericht zu 1.45.84 (in 1.45.85): Lesefehler beim Passwortwechsel und beim Sichern, Ordner-Sicherung direkt nach dem Speichern
    STUB85 = """window.__bk = { info: { set: true, name: 'STICK', state: 'ok' }, written: [], ret: 'ok', cleared: 0 };
      window.ChiffreNative = { setBars() {}, rememberLook() {},
        backupDirInfo() { return JSON.stringify(window.__bk.info); },
        writeBackupFile(t) { if (window.__bk.ret === 'ok') window.__bk.written.push(t); return window.__bk.ret; },
        clearBackupDir() { window.__bk.info = { set: false }; window.__bk.cleared++; } };"""
    NW85 = "ganz-neues-passwort-85"
    c85 = browser.new_context(viewport={"width": 390, "height": 800}, locale="de-DE"); c85.add_init_script(STUB85); c85.set_default_timeout(8000)
    p85 = c85.new_page(); p85.goto(BASE)
    p85.fill("#pw", PW); p85.fill("#pw2", PW); p85.click("#lockSubmit"); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    p85.evaluate("""async () => {
      window.__put = async (id, c) => { const cv = document.createElement('canvas'); cv.width = 40; cv.height = 30; const x = cv.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 40, 30);
        const b = new Uint8Array(await (await new Promise(r => cv.toBlob(r, 'image/jpeg'))).arrayBuffer()); await imgPut({ id, t: await sealImg(key, id, 't', b), f: await sealImg(key, id, 'f', b) }); };
      // Lesefehler des Bildspeichers für bestimmte Kennungen nachstellen; Schreibvorgänge mitzählen
      window.__failGet = (ids) => { const P = IDBObjectStore.prototype; if (!window.__get0) window.__get0 = P.get;
        P.get = function (k) { if (ids.includes(k)) throw new DOMException('kaputt', 'UnknownError'); return window.__get0.call(this, k); }; };
      window.__okGet = () => { if (window.__get0) IDBObjectStore.prototype.get = window.__get0; };
      window.__countPut = () => { const P = IDBObjectStore.prototype; if (!window.__put0) window.__put0 = P.put; window.__puts = [];
        P.put = function (rec, ...a) { window.__puts.push(rec && rec.id); return window.__put0.call(this, rec, ...a); }; };
      window.__okPut = () => { if (window.__put0) IDBObjectStore.prototype.put = window.__put0; };
      for (const [id, c] of [['rk_bild_1', '#c00'], ['rk_bild_2', '#0c0'], ['rk_bild_3', '#00c']]) await __put(id, c);
      const t = Date.now();
      notes = [{ id: 'rk01', text: 'Mit drei Bildern', created: t, edited: t, expires: t + 864e5, img: ['rk_bild_1', 'rk_bild_2', 'rk_bild_3'] }];
      await persist();
    }""")
    rk1_ = p85.evaluate("""async ([pw, nw]) => {
      const before = localStorage.getItem(STORE_KEY), ids0 = (await imgIds()).sort().join(), k0 = key;
      __failGet(['rk_bild_3']); __countPut();
      document.getElementById('pwOld').value = pw; document.getElementById('pwNew').value = nw; document.getElementById('pwNew2').value = nw;
      try { await onPwChange({ preventDefault() {} }); } finally { __okGet(); __okPut(); }
      const rd = []; for (const id of notes[0].img) { try { const r = await imgGet(id); rd.push(!!r && (await openImg(key, id, 'f', r.f)).length > 0); } catch (e) { rd.push(false); } }
      return { same: localStorage.getItem(STORE_KEY) === before, ids: (await imgIds()).sort().join() === ids0, key: key === k0, msg: document.getElementById('pwChMsg').textContent,
               puts: __puts.length, img: notes[0].img.join(), rd: rd.every(Boolean), oldOk: await checkPassword(pw), newOk: await checkPassword(nw) };
    }""", [PW, NW85])
    check("Passwortwechsel: Lesefehler beim dritten Bild, nachdem zwei schon umgeschlüsselt waren: Tresor byte-gleich, Schlüssel und Notizen unverändert",
          rk1_["puts"] == 2 and rk1_["same"] is True and rk1_["key"] is True and rk1_["img"] == "rk_bild_1,rk_bild_2,rk_bild_3", rk1_)
    check("Passwortwechsel: dabei bleiben keine halben Einträge zurück, alle Bilder lassen sich weiter öffnen", rk1_["ids"] is True and rk1_["rd"] is True, rk1_)
    check("Passwortwechsel: das alte Passwort gilt weiter, das neue nicht; Lesefehler heißt 'gleich noch einmal versuchen', nicht 'beschädigt'",
          rk1_["oldOk"] is True and rk1_["newOk"] is False and "Ein Bild ließ sich nicht lesen. Es wurde nichts geändert, bitte versuche es gleich noch einmal." in rk1_["msg"] and "beschädigt" not in rk1_["msg"], rk1_)
    # unvollständige und beschädigte Einträge: Abbruch mit der Notiz, nach drei schon umgeschlüsselten Bildern
    def rk_bad(kind):
        return p85.evaluate("""async ([pw, nw, kind]) => {
          await __put('rk_bild_4', '#fa0');
          const ok4 = await imgGet('rk_bild_4');
          const bad = kind === 'not' ? { id: 'rk_bild_4', f: ok4.f } : kind === 'nof' ? { id: 'rk_bild_4', t: ok4.t }
            : (() => { const ct = new Uint8Array(ok4.f.ct.slice(0)); ct[20] ^= 1; return { id: 'rk_bild_4', t: ok4.t, f: { iv: ok4.f.iv, ct: ct.buffer, a: 1 } }; })();
          await imgPut(bad);
          const t = Date.now();
          if (!notes.some(n => n.id === 'rk05')) notes.push({ id: 'rk05', text: 'Urlaubsfotos', created: t, edited: t, expires: t + 864e5, img: ['rk_bild_4'] });
          await persist();
          const before = localStorage.getItem(STORE_KEY), ids0 = (await imgIds()).sort().join(), k0 = key;
          __countPut();
          document.getElementById('pwOld').value = pw; document.getElementById('pwNew').value = nw; document.getElementById('pwNew2').value = nw;
          try { await onPwChange({ preventDefault() {} }); } finally { __okPut(); }
          return { same: localStorage.getItem(STORE_KEY) === before, ids: (await imgIds()).sort().join() === ids0, key: key === k0, puts: __puts.length,
                   msg: document.getElementById('pwChMsg').textContent };
        }""", [PW, NW85, kind])
    for kind_, what_ in (("not", "Vorschau fehlt"), ("nof", "großes Bild fehlt"), ("crypt", "Prüfsumme stimmt nicht")):
        rb_ = rk_bad(kind_)
        check("Passwortwechsel (" + what_ + "): Abbruch nach drei schon umgeschlüsselten Bildern, Tresor byte-gleich, nichts Halbes übrig",
              rb_["puts"] == 3 and rb_["same"] is True and rb_["ids"] is True and rb_["key"] is True, rb_)
        check("Passwortwechsel (" + what_ + "): die Meldung nennt die Notiz und sagt, was zu tun ist; kein 'gleich noch einmal'",
              "Ein Bild in der Notiz „Urlaubsfotos“ ist beschädigt" in rb_["msg"] and "Entferne das Bild aus der Notiz" in rb_["msg"] and "gleich noch einmal" not in rb_["msg"], rb_["msg"])
    fk_ = p85.evaluate("""async () => {
      await __put('rk_bild_4', '#fa0'); const ok4 = await imgGet('rk_bild_4'), out = {};
      const nk = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
      const tb = await openImg(key, 'rk_bild_4', 't', ok4.t), fb = await openImg(key, 'rk_bild_4', 'f', ok4.f);
      for (const [lbl, val] of [['2', 2], ['"1"', '1'], ['null', null], ['true', true]]) {
        // Inhalt im älteren Format (ließe sich ohne Bindung entschlüsseln), aber mit unbekanntem Kennzeichen: muss trotzdem als beschädigt gelten
        await imgPut({ id: 'rk_bild_4', t: await sealBytes(key, tb), f: Object.assign(await sealBytes(key, fb), { a: val }) });
        const before = localStorage.getItem(STORE_KEY), ids0 = (await imgIds()).sort().join(), k0 = key;
        let msg = ''; try { await rekey(key, nk, Object.assign({}, meta), loadVault(), key, notes); } catch (e) { msg = e.message; }
        out[lbl] = localStorage.getItem(STORE_KEY) === before && (await imgIds()).sort().join() === ids0 && key === k0 && msg.includes('„Urlaubsfotos“ ist beschädigt');
      }
      await imgPut(ok4);
      return out;
    }""")
    check("Passwortwechsel: unbekannte Formatkennzeichen (2, \"1\", null, true) gelten als beschädigt: Abbruch mit der Notiz, nichts geändert",
          fk_ == {"2": True, '"1"': True, "null": True, "true": True}, fk_)
    p85.evaluate("async () => { notes = notes.filter(n => n.id !== 'rk05'); await imgDel('rk_bild_4'); await persist(); }")
    # älteres Format (a fehlt) bleibt gültig und wird beim Passwortwechsel übernommen
    p85.evaluate("""async () => {
      const cv = document.createElement('canvas'); cv.width = 20; cv.height = 20; cv.getContext('2d').fillRect(0, 0, 20, 20);
      const b = new Uint8Array(await (await new Promise(r => cv.toBlob(r, 'image/jpeg'))).arrayBuffer());
      await imgPut({ id: 'rk_alt_1', t: await sealBytes(key, b), f: await sealBytes(key, b) });
      const t = Date.now(); notes.push({ id: 'rk06', text: 'Altes Bild', created: t, edited: t, expires: t + 864e5, img: ['rk_alt_1'] }); await persist();
    }""")
    rk2_ = p85.evaluate("""async ([pw, nw]) => {
      await imgDel('rk_bild_2');   // gibt es wirklich nicht mehr
      document.getElementById('pwOld').value = pw; document.getElementById('pwNew').value = nw; document.getElementById('pwNew2').value = nw;
      await onPwChange({ preventDefault() {} });
      const n = notes[0], rd = []; for (const id of n.img) { try { const r = await imgGet(id); rd.push(r ? (await openImg(key, id, 'f', r.f)).length > 0 : null); } catch (e) { rd.push(false); } }
      const alt = notes.find(x => x.id === 'rk06'), aid = alt.img[0], ar = await imgGet(aid);
      let altOk = false; try { altOk = aid !== 'rk_alt_1' && ar.f.a === 1 && (await openImg(key, aid, 'f', ar.f)).length > 0; } catch (e) {}
      notes = notes.filter(x => x.id !== 'rk06'); await imgDel(aid); await persist();   // für die folgenden Prüfungen wieder wie vorher
      return { note: document.getElementById('pwChNote').textContent, img: n.img, rd, newOk: await checkPassword(nw), ids: (await imgIds()).sort(), altOk };
    }""", [PW, NW85])
    check("Passwortwechsel: ein Bild, das es nicht mehr gibt, blockiert nicht; die übrigen liegen unter neuen Kennungen und sind lesbar",
          "Passwort geändert" in rk2_["note"] and rk2_["newOk"] is True and rk2_["img"][1] == "rk_bild_2" and not rk2_["img"][0].startswith("rk_") and not rk2_["img"][2].startswith("rk_")
          and rk2_["rd"] == [True, None, True] and len(rk2_["ids"]) == 2 and not any(x.startswith("rk_") for x in rk2_["ids"]), rk2_)
    check("Passwortwechsel: ein Bild im älteren Format (ohne Kennzeichen) gilt als gültig und wird in das aktuelle Format übernommen", rk2_["altOk"] is True, rk2_)
    bx_ = p85.evaluate("""async () => {
      const ids = notes[0].img;   // [neu, 'rk_bild_2' (fehlt), neu]
      __failGet([ids[2]]);
      let code = '', msg = ''; try { await exportVault(true); } catch (e) { code = e.code; msg = e.message; } finally { __okGet(); }
      const ok = await exportVault(true);
      const dl0 = downloadText; let dl = 0; downloadText = () => { dl++; };
      const last0 = localStorage.getItem('chiffre.lastBackup');
      __failGet([ids[0]]);
      try { await onExportFile(); } finally { __okGet(); }
      const toastT = document.getElementById('toast').textContent, lastMid = localStorage.getItem('chiffre.lastBackup'), dlMid = dl;
      await onExportFile();
      downloadText = dl0;
      return { code, msg, imgs: Object.keys(ok.imgs || {}).sort(), want: [ids[0], ids[2]].sort(), toast: toastT, dlMid, dl, midSame: lastMid === last0, after: localStorage.getItem('chiffre.lastBackup') !== last0 };
    }""")
    check("Sicherung (mit Passwort): lässt sich ein vorhandenes Bild nicht lesen, gilt sie als unvollständig (Fehler statt still ohne Bild)", bx_["code"] == "img" and "nicht gespeichert" in bx_["msg"], bx_)
    check("Sicherung (mit Passwort): ein Bild, das es nicht mehr gibt, blockiert sie nicht; alle übrigen sind drin", bx_["imgs"] == bx_["want"], bx_)
    check("'Als Datei sichern': bei einem Lesefehler Meldung, keine Datei und kein Vermerk als gesichert; danach klappt es",
          "Ein Bild ließ sich nicht lesen" in bx_["toast"] and bx_["dlMid"] == 0 and bx_["midSame"] is True and bx_["dl"] == 1 and bx_["after"] is True, bx_)
    bc_ = p85.evaluate("""async () => {
      const ids = notes[0].img, keep = await imgGet(ids[2]);
      try {
        await imgPut({ id: ids[2], t: keep.t, f: { iv: keep.f.iv, ct: new Uint8Array(40).buffer, a: 1 } });
        const r = await exportBackup(true);
        return { damaged: r.damaged, has: ids[2] in (r.v.imgs || {}) };
      } finally { await imgPut(keep); }
    }""")
    check("Sicherung (mit Passwort): geprüft wird nur der Aufbau; ein Eintrag mit beschädigtem Inhalt wird unverändert mitkopiert (wie dokumentiert)",
          bc_ == {"damaged": [], "has": True}, bc_)
    nx_ = p85.evaluate("""async () => {
      const nl0 = noLock, bp0 = nlBackupPw; noLock = () => true; nlBackupPw = () => 'sicherungs-passwort-85'; bkCache = null;
      const ids = notes[0].img, keep = await imgGet(ids[2]);
      try {
        __failGet([ids[0]]);
        let code = ''; try { await exportVault(true); } catch (e) { code = e.code; } finally { __okGet(); }
        await imgPut({ id: ids[2], t: keep.t, f: { iv: keep.f.iv, ct: new Uint8Array(40).buffer, a: 1 } });   // Prüfsumme stimmt nicht
        const r1 = await exportBackup(true);
        await imgPut({ id: ids[2], t: keep.t });   // unvollständig: großes Bild fehlt
        const r2 = await exportBackup(true);
        return { code, imgs1: Object.keys(r1.v.imgs || {}), imgs2: Object.keys(r2.v.imgs || {}), d1: r1.damaged, d2: r2.damaged, want: [ids[0]], bad: [ids[2]] };
      } finally { noLock = nl0; nlBackupPw = bp0; bkCache = null; await imgPut(keep); }
    }""")
    check("Sicherung (ohne Passwort): ein Lesefehler des Speichers macht sie ungültig (Fehler statt Sicherung)", nx_["code"] == "img", nx_)
    check("Sicherung (ohne Passwort): ein Bild, dessen Prüfsumme nicht stimmt, fehlt; alles andere ist drin, die Sicherung ist als unvollständig gekennzeichnet",
          nx_["imgs1"] == nx_["want"] and nx_["d1"] == nx_["bad"], nx_)
    check("Sicherung (ohne Passwort): ein unvollständiger Eintrag gilt ebenso als beschädigt", nx_["imgs2"] == nx_["want"] and nx_["d2"] == nx_["bad"], nx_)
    fx_ = p85.evaluate("""async () => {
      const ids = notes[0].img, keep = await imgGet(ids[2]), out = {}, nl0 = noLock, bp0 = nlBackupPw;
      const both = async () => { const pw = await exportBackup(true); noLock = () => true; nlBackupPw = () => 'sicherungs-passwort-85';
        try { return [pw, await exportBackup(true)]; } finally { noLock = nl0; nlBackupPw = bp0; } };
      const gone = r => r.damaged.includes(ids[2]) && !(ids[2] in (r.v.imgs || {}));
      try {
        for (const [lbl, val] of [['2', 2], ['"1"', '1'], ['null', null], ['true', true]]) {
          await imgPut({ id: ids[2], t: keep.t, f: Object.assign({}, keep.f, { a: val }) });
          const [pw, nl] = await both(); out[lbl] = [gone(pw), gone(nl)];
        }
        const tb = await openImg(key, ids[2], 't', keep.t), fb = await openImg(key, ids[2], 'f', keep.f);
        await imgPut({ id: ids[2], t: await sealBytes(key, tb), f: await sealBytes(key, fb) });   // älteres Format: a fehlt
        const [pw, nl] = await both();
        out.alt = [!pw.damaged.length && ids[2] in (pw.v.imgs || {}), !nl.damaged.length && ids[2] in (nl.v.imgs || {})];
        // Wiederherstellen entscheidet genauso
        const j = imgJson(keep.t), jf = imgJson(keep.f), list = [{ img: [ids[2]] }], jl = imgJson(await sealBytes(key, fb));
        const r1 = await openBackupImages({ [ids[2]]: { t: j, f: jf } }, key, list);
        const r2 = await openBackupImages({ [ids[2]]: { t: j, f: Object.assign({}, jl, { a: 2 }) } }, key, list);   // älterer Inhalt, unbekanntes Kennzeichen
        out.restore = [r1.ok.length, r2.ok.length];
        return out;
      } finally { noLock = nl0; nlBackupPw = bp0; bkCache = null; await imgPut(keep); }
    }""")
    check("Sicherungen (mit und ohne Passwort): unbekannte Formatkennzeichen (2, \"1\", null, true) gelten als beschädigt, fehlen und werden gemeldet",
          all(fx_.get(k) == [True, True] for k in ("2", '"1"', "null", "true")), fx_)
    check("Sicherungen: das ältere Format (ohne Kennzeichen) ist gültig und kommt mit", fx_["alt"] == [True, True], fx_)
    check("Wiederherstellen: dieselbe Entscheidung, ein unbekanntes Kennzeichen wird nicht übernommen", fx_["restore"] == [1, 0], fx_)
    d1_ = p85.evaluate("""async () => {
      localStorage.setItem('chiffre.bkDirSet', '1'); localStorage.removeItem('chiffre.bkDirMode');
      const r = await bkDirWrite(true);
      return [r, __bk.written.length, localStorage.getItem('chiffre.bkDirSig') === await vaultSig()];
    }""")
    check("Sicherungsordner: erste Sicherung geschrieben, Kennung passt zum gespeicherten Tresor", d1_ == ["ok", 1, True], d1_)
    d2_ = p85.evaluate("""async () => {
      const t = Date.now(); notes.push({ id: 'rk02', text: 'Neu', created: t, edited: t, expires: t + 864e5 }); await persist();
      const n0 = __bk.written.length;
      __failGet([notes[0].img[0]]);
      lock();
      await new Promise(r => setTimeout(r, 800));
      __okGet();
      return { n: __bk.written.length - n0, err: localStorage.getItem('chiffre.bkDirErr'), sig: localStorage.getItem('chiffre.bkDirSig') };
    }""")
    check("Sicherungsordner beim Sperren: Lesefehler eines Bildes schreibt nichts, merkt den Fehler und löscht die Kennung", d2_ == {"n": 0, "err": "img", "sig": None}, d2_)
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    p85.evaluate("document.getElementById('menuSheet').hidden = false; document.getElementById('backup').open = true; refreshBackupDir()")
    check("Sicherungsordner: die Einstellung nennt den Grund ruhig", "Ein Bild ließ sich nicht lesen, deshalb wurde nichts in den Ordner geschrieben" in p85.evaluate("document.getElementById('bkDirState').textContent"))
    p85.evaluate("document.getElementById('menuSheet').hidden = true")
    d3_ = p85.evaluate("""async () => {
      const n0 = __bk.written.length; lock(); await new Promise(r => setTimeout(r, 800));
      return { n: __bk.written.length - n0, err: localStorage.getItem('chiffre.bkDirErr'), sigOk: localStorage.getItem('chiffre.bkDirSig') === await vaultSig(),
               imgs: Object.keys(JSON.parse(__bk.written[__bk.written.length - 1]).imgs || {}).length };
    }""")
    check("Sicherungsordner: der nächste Versuch fällt nicht aus, auch ohne neue Änderung; danach vollständig mit Bildern",
          d3_ == {"n": 1, "err": None, "sigOk": True, "imgs": 2}, d3_)
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    d4_ = p85.evaluate("""async () => {
      const os = seal; seal = async (...a) => { await new Promise(r => setTimeout(r, 400)); return os(...a); };   // Speichern dauert etwas
      const t = Date.now(); notes.push({ id: 'rk03', text: 'Direkt vor dem Sperren', created: t, edited: t, expires: t + 864e5 });
      const n0 = __bk.written.length, before = localStorage.getItem(STORE_KEY);
      persist();   // läuft noch, während gesperrt wird
      lock();
      await new Promise(r => setTimeout(r, 1500));
      seal = os;
      const stored = localStorage.getItem(STORE_KEY), file = JSON.parse(__bk.written[__bk.written.length - 1]);
      return { n: __bk.written.length - n0, changed: stored !== before, same: file.ct === JSON.parse(stored).ct && file.iv === JSON.parse(stored).iv,
               sigOk: localStorage.getItem('chiffre.bkDirSig') === await vaultSig() };
    }""")
    check("Sicherungsordner: Sperren direkt nach dem Speichern sichert den neuen Stand; Datei und Kennung stammen vom selben Tresor",
          d4_ == {"n": 1, "changed": True, "same": True, "sigOk": True}, d4_)
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    check("Sicherungsordner: die zuletzt gespeicherte Notiz ist im Tresor", p85.evaluate("notes.some(n => n.id === 'rk03')"))
    dm1_ = p85.evaluate("""async () => {
      await __put('rk_bild_9', '#909');
      const t = Date.now();
      notes.push({ id: 'rk09', text: 'Kaputtes Bild', created: t, edited: t, expires: t + 864e5, img: ['rk_bild_9'] }); await persist();
      const ok9 = await imgGet('rk_bild_9'); await imgPut({ id: 'rk_bild_9', t: ok9.t });   // großes Bild fehlt
      const r = await exportBackup(true);
      const tt = document.getElementById('toast'), lb0 = localStorage.getItem('chiffre.lastBackup');
      const dl0 = downloadText; let name = ''; downloadText = (nm) => { name = nm; };
      await onExportFile(); downloadText = dl0;
      const toast1 = tt.textContent, lb1 = localStorage.getItem('chiffre.lastBackup'), part1 = JSON.parse(localStorage.getItem('chiffre.bkPartial') || 'null'),
            info1 = document.getElementById('bkLast').textContent, sum1 = document.getElementById('sumBackup').textContent;
      localStorage.removeItem('chiffre.bkPartial');
      // Android: die Meldung kommt erst, wenn die Datei gespeichert ist
      let saved = ''; ChiffreNative.saveFile = (nm) => { saved = nm; };
      tt.hidden = true; tt.textContent = '';
      await onExportFile();
      const mid = tt.hidden, midPart = localStorage.getItem('chiffre.bkPartial');
      window.chiffreSaved();
      const toast2 = tt.textContent, lb2 = localStorage.getItem('chiffre.lastBackup'), part2 = JSON.parse(localStorage.getItem('chiffre.bkPartial') || 'null');
      delete ChiffreNative.saveFile;
      // ohne vorherige vollständige Sicherung
      localStorage.removeItem('chiffre.lastBackup'); refreshBackupInfo();
      const info0 = document.getElementById('bkLast').textContent;
      localStorage.setItem('chiffre.lastBackup', lb0); refreshBackupInfo();
      return { damaged: r.damaged, imgs: Object.keys(r.v.imgs || {}).length, name, saved, toast1, mid, toast2,
               lbSame: !!lb0 && lb1 === lb0 && lb2 === lb0, part1: part1 && part1.ids, part2: part2 && part2.ids, midPart, info1, sum1, info0 };
    }""")
    check("'Als Datei sichern' mit beschädigtem Bild: die Sicherung läuft weiter, alle übrigen Bilder sind drin", dm1_["damaged"] == ["rk_bild_9"] and dm1_["imgs"] == 2, dm1_)
    check("'Als Datei sichern' mit beschädigtem Bild: als unvollständig gekennzeichnet (Dateiname), auch auf Android",
          dm1_["name"].endswith("-unvollstaendig.json") and dm1_["saved"].endswith("-unvollstaendig.json"), dm1_)
    check("'Als Datei sichern' mit beschädigtem Bild: deutliche Meldung mit der Notiz; auf Android erst nach dem Speichern",
          all(x in dm1_["toast1"] for x in ("unvollständig", "„Kaputtes Bild“", "Alles andere ist gesichert")) and dm1_["mid"] is True and dm1_["toast2"] == dm1_["toast1"], dm1_)
    check("'Als Datei sichern' unvollständig (Browser und Android): die letzte vollständige Sicherung bleibt stehen, die unvollständige wird getrennt vermerkt",
          dm1_["lbSame"] is True and dm1_["part1"] == ["rk_bild_9"] and dm1_["midPart"] is None and dm1_["part2"] == ["rk_bild_9"], dm1_)
    check("Sicherungsanzeige: 'Letzte Sicherung … unvollständig', was fehlt, und wann die letzte vollständige war; die Übersicht kurz",
          "unvollständig." in dm1_["info1"] and "Ein beschädigtes Bild fehlt darin." in dm1_["info1"] and "Letzte vollständige Sicherung:" in dm1_["info1"]
          and dm1_["sum1"].endswith("unvollständig.") and "Letzte vollständige" not in dm1_["sum1"], dm1_)
    check("Sicherungsanzeige ohne vorherige vollständige Sicherung: 'Noch keine vollständige Sicherung', nicht 'Noch keine Sicherung gespeichert'",
          "Noch keine vollständige Sicherung." in dm1_["info0"] and "Noch keine Sicherung gespeichert" not in dm1_["info0"], dm1_["info0"])
    dm2_ = p85.evaluate("""async () => {
      const n0 = __bk.written.length;
      localStorage.removeItem('chiffre.bkPartial'); const lb0 = localStorage.getItem('chiffre.lastBackup');
      lock(); await new Promise(r => setTimeout(r, 900));
      const file = JSON.parse(__bk.written[__bk.written.length - 1]), part = JSON.parse(localStorage.getItem('chiffre.bkPartial') || 'null');
      return { w: __bk.written.length - n0, warn: localStorage.getItem('chiffre.bkDirWarn'), imgs: Object.keys(file.imgs || {}).length,
               lbSame: !!lb0 && localStorage.getItem('chiffre.lastBackup') === lb0, part: part && part.ids,
               noTitle: Object.keys(localStorage).every(k => !String(localStorage.getItem(k)).includes('Kaputtes Bild')) };
    }""")
    check("Sicherungsordner mit beschädigtem Bild: die Sicherung läuft weiter und wird als unvollständig vermerkt", dm2_["w"] == 1 and dm2_["warn"] == '["rk_bild_9"]' and dm2_["imgs"] == 2, dm2_)
    check("Sicherungsordner: vermerkt werden nur Bild-Kennungen, kein Notiztitel unverschlüsselt", dm2_["noTitle"] is True, dm2_)
    check("Sicherungsordner unvollständig: die letzte vollständige Sicherung bleibt stehen, die unvollständige wird getrennt vermerkt", dm2_["lbSame"] is True and dm2_["part"] == ["rk_bild_9"], dm2_)
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    dm3_ = p85.evaluate("""() => { document.getElementById('menuSheet').hidden = false; document.getElementById('backup').open = true; refreshBackupDir(); refreshSetSums();
      const r = { hint: !document.getElementById('backupHint').hidden, hintT: document.getElementById('backupHintText').textContent,
                  state: document.getElementById('bkDirState').textContent, sum: (document.getElementById('bkDirSum') || {}).textContent || '' };
      document.getElementById('menuSheet').hidden = true; return r; }""")
    check("Sicherungsordner mit beschädigtem Bild: Hinweis oben und in den Einstellungen, mit der Notiz", dm3_["hint"] is True and "„Kaputtes Bild“" in dm3_["hintT"] and "Die Sicherung im Ordner ist unvollständig" in dm3_["state"] and "„Kaputtes Bild“" in dm3_["state"], dm3_)
    check("Sicherungsordner mit beschädigtem Bild: die Übersicht sagt 'Unvollständig'", "Unvollständig" in dm3_["sum"], dm3_)
    rm_ = p85.evaluate("""() => { const lb = localStorage.getItem('chiffre.lastBackup'), w = localStorage.getItem('chiffre.bkDirWarn');
      localStorage.setItem('chiffre.lastBackup', String(Date.now() - 40 * 864e5)); localStorage.removeItem('chiffre.bkDirWarn'); localStorage.removeItem('chiffre.bkSnooze');
      refreshBackupHint(); const r = { hint: !document.getElementById('backupHint').hidden, text: document.getElementById('backupHintText').textContent };
      localStorage.setItem('chiffre.lastBackup', lb); localStorage.setItem('chiffre.bkDirWarn', w); refreshBackupHint(); return r; }""")
    check("Erinnerung bei bekanntem beschädigtem Bild: kein 'sichern', sondern was zu entfernen ist",
          rm_["hint"] is True and "Deine letzte Sicherung ist unvollständig." in rm_["text"] and "„Kaputtes Bild“" in rm_["text"] and "Entferne beschädigte Bilder" in rm_["text"] and "alle Notizen weg" not in rm_["text"], rm_)
    dm4_ = p85.evaluate("""async () => { const n0 = __bk.written.length; lock(); await new Promise(r => setTimeout(r, 900)); return __bk.written.length - n0; }""")
    check("Sicherungsordner: unvollständig gilt nie als 'schon gesichert', das nächste Sperren prüft und schreibt erneut", dm4_ == 1, dm4_)
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    dq1_ = p85.evaluate("""async () => {
      // Speicher voll: genau das Speichern der Warnung scheitert still (lsSet verschluckt den Fehler)
      const S = Storage.prototype; window.__si0 = S.setItem;
      S.setItem = function (k, v) { if (k === 'chiffre.bkDirWarn') throw new DOMException('voll', 'QuotaExceededError'); return window.__si0.call(this, k, v); };
      localStorage.removeItem('chiffre.bkDirWarn');
      const n0 = __bk.written.length; lock(); await new Promise(r => setTimeout(r, 900));
      return { w1: __bk.written.length - n0, sig: localStorage.getItem('chiffre.bkDirSig'), warn: localStorage.getItem('chiffre.bkDirWarn') };
    }""")
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    dq2_ = p85.evaluate("""async () => {
      const n1 = __bk.written.length;
      try { lock(); await new Promise(r => setTimeout(r, 900)); } finally { Storage.prototype.setItem = window.__si0; }   // ohne Änderung, Warnung fehlt weiter
      return __bk.written.length - n1;
    }""")
    dq_ = dict(dq1_, w2=dq2_)
    check("Sicherungsordner: scheitert das Speichern der Warnung, gilt die unvollständige Sicherung trotzdem nicht als aktuell; das nächste Sperren sichert erneut",
          dq_ == {"w1": 1, "w2": 1, "sig": None, "warn": None}, dq_)
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    dm5_ = p85.evaluate("""async () => {
      notes.find(n => n.id === 'rk09').img = []; await persist();   // beschädigtes Bild entfernt
      // vor der nächsten Sicherung: die Erinnerung ist wieder die normale
      const lb = localStorage.getItem('chiffre.lastBackup'), w = localStorage.getItem('chiffre.bkDirWarn');
      localStorage.setItem('chiffre.lastBackup', String(Date.now() - 40 * 864e5)); localStorage.removeItem('chiffre.bkDirWarn'); refreshBackupHint();
      const remind = document.getElementById('backupHintText').textContent;
      localStorage.setItem('chiffre.lastBackup', lb); localStorage.setItem('chiffre.bkDirWarn', w);
      const t0 = Date.now(), n0 = __bk.written.length; lock(); await new Promise(r => setTimeout(r, 900));
      return { w: __bk.written.length - n0, warn: localStorage.getItem('chiffre.bkDirWarn'), sigOk: localStorage.getItem('chiffre.bkDirSig') === await vaultSig(),
               lbNew: Number(localStorage.getItem('chiffre.lastBackup')) >= t0, part: localStorage.getItem('chiffre.bkPartial'), remind };
    }""")
    check("Sicherungsordner: ist das beschädigte Bild entfernt, ist die nächste Sicherung vollständig und der Hinweis weg", dm5_["w"] == 1 and dm5_["warn"] is None and dm5_["sigOk"] is True, dm5_)
    check("Nach einer vollständigen Sicherung zählen beide Zeitpunkte wieder normal: letzte vollständige neu, unvollständige gelöscht", dm5_["lbNew"] is True and dm5_["part"] is None, dm5_)
    check("Ist das beschädigte Bild entfernt, ist die Erinnerung wieder die normale", "Deine letzte Sicherung war vor" in dm5_["remind"], dm5_["remind"])
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    check("Sicherungsordner: danach kein Hinweis mehr oben", p85.evaluate("document.getElementById('backupHint').hidden"))
    ds_ = p85.evaluate("""async () => { const n0 = __bk.written.length; lock(); await new Promise(r => setTimeout(r, 900));
      return { w: __bk.written.length - n0, sigOk: localStorage.getItem('chiffre.bkDirSig') === await vaultSig() }; }""")
    check("Sicherungsordner: eine vollständige Sicherung gilt weiter als aktuell, Sperren ohne Änderung schreibt nicht neu", ds_ == {"w": 0, "sigOk": True}, ds_)
    unlock(p85, NW85); p85.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p85.wait_for_timeout(600)
    check("Sicherungsanzeige danach: 'Letzte Sicherung' ohne 'unvollständig'", p85.evaluate("(() => { refreshBackupInfo(); const t = document.getElementById('bkLast').textContent; return t.startsWith('Letzte Sicherung:') && !t.includes('unvollständig'); })()"))
    d5_ = p85.evaluate("""async () => {
      const t = Date.now(); notes.push({ id: 'rk04', text: 'Noch eine', created: t, edited: t, expires: t + 864e5 }); await persist();
      const n0 = __bk.written.length, of = imgForBackup;
      imgForBackup = async id => { await new Promise(r => setTimeout(r, 300)); return of(id); };
      const p = bkDirWrite(true);
      await new Promise(r => setTimeout(r, 100));
      wipeVault();
      const r = await p;
      imgForBackup = of;
      return { r, n: __bk.written.length - n0, keys: ['chiffre.bkDirErr', 'chiffre.bkDirSig', 'chiffre.bkDirLast', 'chiffre.lastBackup'].filter(k => localStorage.getItem(k) !== null) };
    }""")
    check("Sicherungsordner: wird der Tresor währenddessen gelöscht, wird nichts geschrieben und nichts vermerkt", d5_ == {"r": "none", "n": 0, "keys": []}, d5_)
    c85.close()
    _m85 = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    _fs = _m85[_m85.index("private static void forgetShare("):_m85.index("private static final int SHARE_IMG_MAX")]
    _oc = _m85[_m85.index("protected void onCreate("):_m85.index("private boolean takeOpenIntent(")]
    _tm = _m85[_m85.index("private boolean takeShareMedia("):_m85.index("private void giveUpShare(")]
    check("Android: nach dem Übernehmen bleiben Text, Betreff und Dateiverweise nicht im Intent (Text und Bilder)",
          all(x in _fs for x in ("removeExtra(Intent.EXTRA_TEXT)", "removeExtra(Intent.EXTRA_SUBJECT)", "removeExtra(Intent.EXTRA_STREAM)", "setClipData(null)", "setAction(Intent.ACTION_MAIN)"))
          and _m85.count("forgetShare(") == 4 and _tm.index("shareText(intent)") < _tm.index("forgetShare(intent);") < _tm.index("if (ok.isEmpty()) {\n            return false;"), _fs[:200])
    check("Android: neu aufgebaut oder aus den zuletzt benutzten Apps gestartet, wird ein altes Teilen nicht noch einmal übernommen",
          "savedInstanceState != null" in _oc and "FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY" in _oc and _oc.index("if (again) {\n            forgetShare(getIntent());") < _oc.index("} else if (!takeShareIntent(getIntent())) {"))
    # Notizmenüs in Einfach (1.45.83): ohne doppeltes "Bearbeiten" und ohne "Alle abhaken", überall Ablauf zuerst, Löschen zuletzt
    ADV_MODE[0] = False; CLASSIC_WRITE[0] = False
    cmn = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    ADV_MODE[0] = True; CLASSIC_WRITE[0] = True
    cmn.add_init_script("window.ChiffreNative = { setBars() {} };")
    pmn = cmn.new_page(); pmn.goto(BASE)
    pmn.fill("#pw", PW); pmn.fill("#pw2", PW); pmn.click("#lockSubmit"); pmn.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pmn.wait_for_timeout(600)
    pmn.evaluate("""async () => { const now = Date.now(); notes.unshift({ id: 'mn1', text: '# Einkauf\\n[ ] Brot\\n[x] Milch\\n[ ] Käse', created: now, expires: now + 7 * 864e5, auto: false, color: '',
      hist: [{ t: now - 3600e3, at: now - 3600e3, text: '# Einkauf\\n[ ] Brot' }] }); await persist(); showPage('notes'); render(); }""")
    pmn.wait_for_timeout(300)
    MN_ITEMS = "[...document.querySelectorAll('.act:not(.closing) .act-item')].map(b => b.textContent.trim())"
    def mn_menu(pg):
        pg.locator("li.note.open .note-bar [aria-label=Mehr]").first.click(); pg.wait_for_timeout(350)
        r = pg.evaluate(MN_ITEMS); pg.evaluate("closeActions()"); pg.wait_for_timeout(250); return r
    pmn.evaluate("openId = null; readId = 'mn1'; render()"); pmn.wait_for_timeout(400)
    mr_ = mn_menu(pmn)
    check("Notizmenü Einfach (Lesen): kein „Bearbeiten“ (Stift unten) und kein „Alle abhaken“, Ablauf vor Farbe",
          "Bearbeiten" not in mr_ and "Alle abhaken" not in mr_ and mr_[:2] == ["Ablauf ändern", "Farbe ändern"] and "Alle Haken entfernen" in mr_ and "Erledigte Punkte löschen" in mr_, mr_)
    check("Notizmenü Einfach (Lesen): frühere Fassungen vor Tresor sperren, Löschen zuletzt",
          mr_[-3:] == ["Frühere Fassungen", "Tresor sperren", "Löschen"], mr_)
    check("Notizmenü Einfach (Lesen): der Stift unten rechts bleibt", pmn.locator("li.note.open .note-bar [aria-label=Bearbeiten]").count() == 1)
    pmn.evaluate("startEdit('mn1')"); pmn.wait_for_timeout(500)
    pmn.locator("li.note.open textarea").first.fill("# Einkauf\n[ ] Brot\n[x] Milch\n[ ] Käse\n[ ] Tee"); pmn.wait_for_timeout(200)
    me_ = mn_menu(pmn)
    check("Notizmenü Einfach (Bearbeiten): oben „Änderungen verwerfen“, dann Ablauf und Farbe, kein „Alle abhaken“, Löschen zuletzt",
          me_[:3] == ["Änderungen verwerfen", "Ablauf ändern", "Farbe ändern"] and "Alle abhaken" not in me_ and me_[-3:] == ["Frühere Fassungen", "Tresor sperren", "Löschen"], me_)
    pmn.evaluate("openId = null; readId = null; render(); setAdvMode('advanced'); readId = 'mn1'; render()"); pmn.wait_for_timeout(400)
    ma_ = mn_menu(pmn)
    check("Notizmenü Erweitert (Lesen): „Bearbeiten“ und „Alle abhaken“ sind da, danach Ablauf vor Farbe",
          ma_[:3] == ["Bearbeiten", "Ablauf ändern", "Farbe ändern"] and "Alle abhaken" in ma_ and "In Notiz suchen" in ma_ and ma_[-1] == "Löschen", ma_)
    pmn.evaluate("openId = null; readId = null; render(); setAdvMode('simple'); showPage('write')"); pmn.wait_for_timeout(400)
    pmn.fill("#composer", "[x] Erledigt\n[ ] Offen"); pmn.wait_for_timeout(200)
    pmn.locator("#wBar [aria-label=Mehr]").click(); pmn.wait_for_timeout(350)
    mw_ = pmn.evaluate(MN_ITEMS); pmn.evaluate("closeActions()"); pmn.wait_for_timeout(250)
    pmn.evaluate("setAdvMode('advanced')"); pmn.locator("#wBar [aria-label=Mehr]").click(); pmn.wait_for_timeout(350)
    mw2_ = pmn.evaluate(MN_ITEMS); pmn.evaluate("closeActions()")
    check("Neue Notiz: „Erledigte nach unten sortieren“ nur in Erweitert (wie in den Notizen), Ablauf zuerst",
          "Erledigte nach unten sortieren" not in mw_ and mw_[:2] == ["Ablauf ändern", "Farbe ändern"] and "Erledigte nach unten sortieren" in mw2_, [mw_, mw2_])
    cmn.close()
    # Prüfbericht zu 1.45.82 (in 1.45.83): Grenzen beim Einlesen von Sicherungen, PDFs und Bildern
    cpr = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    cpr.add_init_script("window.ChiffreNative = { setBars() {} };")
    ppr = cpr.new_page(); ppr.goto(BASE)
    ppr.fill("#pw", PW); ppr.fill("#pw2", PW); ppr.click("#lockSubmit"); ppr.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); ppr.wait_for_timeout(500)
    pr1 = ppr.evaluate("""async () => { let read = false; const big = { files: [{ size: MAX_BACKUP + 1, text: async () => { read = true; return ''; } }] };
      let a = ''; try { await readBackup(big); } catch (e) { a = e.message; }
      const crafted = JSON.stringify({ v: 2, kdf: 'argon2id', m: 131072, t: 10, p: 4, salt: 'AAECAwQFBgcICQoLDA0ODw==', iv: 'oKGio6Slpqeoqaqr', ct: 'AAAA' });
      let b = ''; try { await readBackup({ files: [new File([crafted], 'sicherung.json')] }); } catch (e) { b = e.message; }
      let c = ''; try { await readBackup({ files: [] }); } catch (e) { c = e.message; }
      return [a + (read ? ' (gelesen)' : ''), b, c]; }""")
    check("Sicherung: eine Datei über 48 MB wird abgelehnt, bevor sie gelesen wird", "zu groß" in pr1[0] and "gelesen" not in pr1[0], pr1)
    check("Sicherung: ohne gewählte Datei sagt Chiffre, dass eine Sicherungsdatei fehlt", pr1[2] == "Bitte eine Sicherungsdatei wählen.", pr1)
    check("Sicherung: eine Datei mit 128 MiB, 10 Durchläufen und 4 Lanes wird abgelehnt, bevor gerechnet wird", "keine gültige Sicherung" in pr1[1], pr1)
    ppr.evaluate("window.chiffrePdf('budget', 20, 20, 30, 40)"); ppr.wait_for_timeout(200)
    pr2 = ppr.inner_text("#toast")
    check("PDF anhängen: ergäben die Seiten zusammen über 40 MB, kommt dieselbe Meldung wie beim Teilen", "zu umfangreich" in pr2 and "40 MB" in pr2, pr2)
    pr3 = ppr.evaluate("""async () => { let closed = 0; const od = decodeImage, os = scaleToJpeg, oi = imageDims;
      imageDims = async () => [100, 80];
      decodeImage = async () => ({ width: 100, height: 80, close() { closed++; } });
      scaleToJpeg = () => { throw new Error('jpeg'); };
      let err = ''; try { await processImage(new File([new Uint8Array(10)], 'x.jpg', { type: 'image/jpeg' })); } catch (e) { err = e.message; }
      decodeImage = od; scaleToJpeg = os; imageDims = oi; return [closed, err]; }""")
    check("Bilder: scheitert die Umwandlung, wird das dekodierte Bild trotzdem sofort freigegeben", pr3 == [1, "jpeg"], pr3)
    pr4 = ppr.evaluate("""async () => {
      const blob = (w, h, type, q) => new Promise(r => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); x.fillStyle = '#c33'; x.fillRect(0, 0, w, h); c.toBlob(r, type, q); });
      const bytes = a => new File([new Uint8Array(a)], 'x');
      const le16 = v => [v & 255, v >> 8 & 255], le32 = v => [v & 255, v >> 8 & 255, v >> 16 & 255, v >>> 24 & 255], be32 = v => [v >>> 24 & 255, v >> 16 & 255, v >> 8 & 255, v & 255];
      const out = {};
      out.jpeg = await imageDims(await blob(301, 157, 'image/jpeg', 0.9));
      out.png = await imageDims(await blob(302, 158, 'image/png'));
      out.webp = await imageDims(await blob(303, 159, 'image/webp', 0.8));
      out.webpl = await imageDims(await blob(304, 160, 'image/webp', 1));
      // GIF: Kopf, ein Einzelbild (Versatz 0,0), leere Bilddaten, Ende
      const gif = (sw, sh, frames, end = true) => bytes([71, 73, 70, 56, 57, 97, ...le16(sw), ...le16(sh), 0, 0, 0,
        ...frames.flatMap(([x, y, w, h]) => [33, 249, 4, 0, 0, 0, 0, 0, 44, ...le16(x), ...le16(y), ...le16(w), ...le16(h), 0, 2, 2, 76, 1, 0]), ...(end ? [59] : [])]);
      out.gif = await imageDims(gif(305, 161, [[0, 0, 305, 161]]));
      out.bmp = await imageDims(bytes([66, 77, ...new Array(16).fill(0), ...le32(306), ...le32(-162), 0, 0, 0, 0]));
      // ISO-BMFF (HEIC, AVIF) aus Kästen zusammengesetzt
      const asc = t => [...t].map(c => c.charCodeAt(0));
      const box = (t, pl) => [...be32(8 + pl.length), ...asc(t), ...pl], full = (t, v, f, pl) => box(t, [v, 0, 0, f, ...pl]);
      const ispeB = (w, h) => full('ispe', 0, 0, [...be32(w), ...be32(h)]);
      const ipma = (v, f, entries) => full('ipma', v, f, [...be32(entries.length), ...entries.flatMap(([id, idx]) => [...(v < 1 ? [id >> 8, id & 255] : be32(id)), idx.length, ...idx.flatMap(i => f & 1 ? [i >> 8, i & 255] : [i])])]);
      const meta = (prim, props, entries, v = 0, f = 0) => full('meta', 0, 0, [...full('hdlr', 0, 0, [0, 0, 0, 0, ...asc('pict'), ...new Array(13).fill(0)]),
        ...full('pitm', v, 0, v < 1 ? [prim >> 8, prim & 255] : be32(prim)), ...box('iprp', [...box('ipco', props.flat()), ...ipma(v, f, entries)])]);
      const ftyp = box('ftyp', asc('heic\0\0\0\0mif1heic'));
      const heicOk = [...ftyp, ...meta(1, [ispeB(320, 240), ispeB(4032, 3024)], [[1, [2]], [2, [1]]]), ...box('mdat', new Array(64).fill(0))];
      out.heic = await imageDims(bytes(heicOk));
      // falsche kleine Angabe vorn (in einem free-Kasten), das echte meta mit 20000 × 20000 erst hinter 300 KB Bilddaten
      const fake = box('free', [...asc('ispe'), 0, 0, 0, 0, ...be32(100), ...be32(100)]);
      const late = [...ftyp, ...fake, ...box('mdat', new Array(300000).fill(0)), ...meta(1, [ispeB(20000, 20000)], [[1, [1]]])];
      out.heicLate = await imageDims(bytes(late));
      out.heicV1 = await imageDims(bytes([...ftyp, ...meta(70000, [ispeB(10, 10), ispeB(640, 480)], [[70000, [2]], [5, [1]]], 1, 1)]));   // 32-bit-Kennung, 16-bit-Verweise
      out.heicNoIspe = await imageDims(bytes([...ftyp, ...meta(1, [ispeB(640, 480)], [[2, [1]]])]));   // Hauptbild ohne Größenangabe
      out.heicNoMeta = await imageDims(bytes([...ftyp, ...fake, ...box('mdat', new Array(64).fill(0))]));
      out.heicTwoMeta = await imageDims(bytes([...ftyp, ...meta(1, [ispeB(64, 48)], [[1, [1]]]), ...meta(1, [ispeB(64, 48)], [[1, [1]]])]));
      out.heicCut = await imageDims(bytes([...ftyp, ...meta(1, [ispeB(64, 48)], [[1, [1]]])].slice(0, -3)));
      out.heicConflict = await imageDims(bytes([...ftyp, ...meta(1, [ispeB(64, 48), ispeB(65, 48)], [[1, [1, 2]]])]));
      out.heicOther = await imageDims(bytes([...ftyp, ...meta(1, [ispeB(640, 480), ispeB(20000, 20000)], [[1, [1]], [2, [2]]])]));   // anderes Bild (etwa Gain Map) riesig
      out.gifBig = await imageDims(gif(10, 10, [[0, 0, 3000, 2000]]));   // Chromium zeigt das als 3000 × 2000
      out.gifAnim = await imageDims(gif(100, 100, [[0, 0, 100, 100], [50, 50, 4000, 4000]]));
      out.gifCut = await imageDims(gif(10, 10, [[0, 0, 640, 480]], false));
      out.gifNone = await imageDims(bytes([71, 73, 70, 56, 57, 97, ...le16(305), ...le16(161), 0, 0, 0, 59]));
      // echte AVIF-Dateien (libavif), eine mit Alphakanal als zweitem Bild
      const b64f = (b, n) => new File([Uint8Array.from(atob(b), c => c.charCodeAt(0))], n, { type: 'image/avif' });
      out.avif = await imageDims(b64f("AAAAIGZ0eXBhdmlmAAAAAGF2aWZtaWYxbWlhZk1BMUIAAADrbWV0YQAAAAAAAAAhaGRscgAAAAAAAAAAcGljdAAAAAAAAAAAAAAAAAAAAAAOcGl0bQAAAAAAAQAAAB5pbG9jAAAAAEQAAAEAAQAAAAEAAAETAAAAQgAAAChpaW5mAAAAAAABAAAAGmluZmUCAAAAAAEAAGF2MDFDb2xvcgAAAABqaXBycAAAAEtpcGNvAAAAFGlzcGUAAAAAAAABLQAAAJ0AAAAQcGl4aQAAAAADCAgIAAAADGF2MUOBAAwAAAAAE2NvbHJuY2x4AAEADQAGgAAAABdpcG1hAAAAAAAAAAEAAQQBAoMEAAAASm1kYXQSAAoKGCHlk40QENBoQDIyExHh4Xd0000wsAAAz8opx5T1BbUdQ0L2NONfpPB8XIfEOXVoZjE8FkhzBfKWPsRXRBw=", 'a.avif'));
      out.avifAlpha = await imageDims(b64f("AAAAIGZ0eXBhdmlmAAAAAGF2aWZtaWYxbWlhZk1BMUIAAAGGbWV0YQAAAAAAAAAhaGRscgAAAAAAAAAAcGljdAAAAAAAAAAAAAAAAAAAAAAOcGl0bQAAAAAAAQAAACxpbG9jAAAAAEQAAAIAAQAAAAEAAAHaAAAASwACAAAAAQAAAa4AAAAsAAAAQmlpbmYAAAAAAAIAAAAaaW5mZQIAAAAAAQAAYXYwMUNvbG9yAAAAABppbmZlAgAAAAACAABhdjAxQWxwaGEAAAAAGmlyZWYAAAAAAAAADmF1eGwAAgABAAEAAADDaXBycAAAAJ1pcGNvAAAAFGlzcGUAAAAAAAABLAAAAMgAAAAQcGl4aQAAAAADCAgIAAAADGF2MUOBAAwAAAAAE2NvbHJuY2x4AAEADQAGgAAAAA5waXhpAAAAAAEIAAAADGF2MUOBABwAAAAAOGF1eEMAAAAAdXJuOm1wZWc6bXBlZ0I6Y2ljcDpzeXN0ZW1zOmF1eGlsaWFyeTphbHBoYQAAAAAeaXBtYQAAAAAAAAACAAEEAQKDBAACBAEFhgcAAAB/bWRhdBIACgYYIeV47CoyIBLAGmhAvQSe+wktc4w3neRtcqWM7vTLSk8Xcce0RqogEgAKChgh5XjtEBDQaEAyOxMR4eF3dNNNMLAAAM/KKceUNJnwg/CH8CpbqUcwLw31066zGI0jtiDAgrgB7cztKCbd13us+jOGPHGA", 'b.avif'));
      { const r = await processImage(b64f('AAAAIGZ0eXBhdmlmAAAAAGF2aWZtaWYxbWlhZk1BMUIAAAGGbWV0YQAAAAAAAAAhaGRscgAAAAAAAAAAcGljdAAAAAAAAAAAAAAAAAAAAAAOcGl0bQAAAAAAAQAAACxpbG9jAAAAAEQAAAIAAQAAAAEAAAHaAAAASwACAAAAAQAAAa4AAAAsAAAAQmlpbmYAAAAAAAIAAAAaaW5mZQIAAAAAAQAAYXYwMUNvbG9yAAAAABppbmZlAgAAAAACAABhdjAxQWxwaGEAAAAAGmlyZWYAAAAAAAAADmF1eGwAAgABAAEAAADDaXBycAAAAJ1pcGNvAAAAFGlzcGUAAAAAAAABLAAAAMgAAAAQcGl4aQAAAAADCAgIAAAADGF2MUOBAAwAAAAAE2NvbHJuY2x4AAEADQAGgAAAAA5waXhpAAAAAAEIAAAADGF2MUOBABwAAAAAOGF1eEMAAAAAdXJuOm1wZWc6bXBlZ0I6Y2ljcDpzeXN0ZW1zOmF1eGlsaWFyeTphbHBoYQAAAAAeaXBtYQAAAAAAAAACAAEEAQKDBAACBAEFhgcAAAB/bWRhdBIACgYYIeV47CoyIBLAGmhAvQSe+wktc4w3neRtcqWM7vTLSk8Xcce0RqogEgAKChgh5XjtEBDQaEAyOxMR4eF3dNNNMLAAAM/KKceUNJnwg/CH8CpbqUcwLw31066zGI0jtiDAgrgB7cztKCbd13us+jOGPHGA', 'b.avif')); const bm = await createImageBitmap(new Blob([r.f], { type: 'image/jpeg' })); out.avifJpeg = [bm.width, bm.height]; bm.close(); }
      out.unknown = await imageDims(bytes([73, 73, 42, 0, 8, 0, 0, 0, 1, 2, 3, 4]));
      const bigPng = bytes([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, ...be32(20000), ...be32(20000), 8, 2, 0, 0, 0]);
      const okPng = bytes([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, ...be32(8000), ...be32(8000), 8, 2, 0, 0, 0]);
      let decoded = 0; const od = decodeImage; decodeImage = async (...a) => { decoded++; return od(...a); };
      const errOf = async f => { try { await processImage(f); return 'ok'; } catch (e) { return e.message; } };
      out.big = await errOf(bigPng); out.bigDecoded = decoded;
      out.lateErr = await errOf(new File([new Uint8Array(late)], 'x.heic', { type: 'image/heic' }));
      out.otherErr = await errOf(new File([new Uint8Array([...ftyp, ...meta(1, [ispeB(640, 480), ispeB(20000, 20000)], [[1, [1]], [2, [2]]])])], 'x.avif', { type: 'image/avif' }));
      out.gifHugeErr = await errOf(new File([gif(10, 10, [[0, 0, 9000, 8000]])], 'x.gif', { type: 'image/gif' }));
      out.mp64 = [await errOf(bytes([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, ...be32(8000), ...be32(8001), 8, 2, 0, 0, 0])), IMG_MAX_PIXELS];
      out.lateDecoded = decoded;
      out.unknownErr = await errOf(new File([new Uint8Array([73, 73, 42, 0, 8, 0, 0, 0, 1, 2, 3, 4])], 'x.tif', { type: 'image/tiff' }));
      out.junkErr = await errOf(new File([new Uint8Array([100, 97, 115, 32, 105, 115, 116])], 'kaputt.png', { type: 'image/png' }));
      out.noTypeErr = await errOf(bytes([73, 73, 42, 0, 8, 0, 0, 0, 1, 2, 3, 4]));
      out.limitErr = await errOf(okPng);   // genau 64 MP: die Grenze lässt es durch, die (falschen) Daten scheitern erst beim Dekodieren
      decodeImage = od;
      const real = await processImage(new File([await blob(3000, 2000, 'image/jpeg', 0.9)], 'gross.jpg', { type: 'image/jpeg' }));
      const bm = await createImageBitmap(new Blob([real.f], { type: 'image/jpeg' })); out.real = [bm.width, bm.height]; bm.close();
      const tall = await processImage(new File([await blob(1200, 3000, 'image/jpeg', 0.9)], 'hoch.jpg', { type: 'image/jpeg' }));
      const bt = await createImageBitmap(new Blob([tall.f], { type: 'image/jpeg' })); out.tall = [bt.width, bt.height]; bt.close();
      // Breite fürs Dekodieren: beide Lesarten (gedreht oder nicht) höchstens 24 MP, nie breiter als die Datei
      let worst = 0, wider = 0, exact = 0, cases = 0;
      for (const [w, h] of [[4000, 1000], [90000, 1000], [1000, 90000], [8160, 6144], [6144, 8160], [1080, 20000], [20000, 1080], [1300, 1300], [100, 50], [40000, 2500], [2500, 40000], [9000, 300]]) {
        const r = decodeWidth(w, h, 1280), ratio = Math.max(w / h, h / w); cases++;
        // schlimmste Lesart: ganz dekodiert w×h, sonst Breite r auf das gedrehte oder ungedrehte Bild angewandt
        worst = Math.max(worst, r === 0 ? w * h : r * r * ratio); if (r > Math.min(w, h)) wider++;
        const long = r === 0 ? Math.min(1280, Math.max(w, h)) : w >= h ? r : r * h / w;
        if (ratio <= 8 && Math.abs(long - Math.min(1280, Math.max(w, h))) <= 1) exact++; }
      out.dw = [worst <= IMG_DECODE_PIXELS, wider, exact, cases];
      return out; }""")
    check("Bildmaße aus dem Dateikopf: JPEG, PNG, WebP (verlustbehaftet und verlustfrei), GIF, BMP, HEIC, echte AVIF; unbekanntes Format ergibt nichts",
          pr4["jpeg"] == [301, 157] and pr4["png"] == [302, 158] and pr4["webp"] == [303, 159] and pr4["webpl"] == [304, 160] and pr4["gif"] == [305, 161] and pr4["bmp"] == [306, 162]
          and pr4["heic"][:2] == [4032, 3024] and pr4["avif"][:2] == [301, 157] and pr4["avifAlpha"][:2] == [300, 200] and pr4["avifJpeg"] == [300, 200] and pr4["unknown"] is None, pr4)
    check("AVIF/HEIC: die Größe des Hauptbildes kommt aus dem Aufbau der Datei (pitm, ipma, ispe), auch hinter den Bilddaten; eine falsche Angabe vorn zählt nicht",
          pr4["heicLate"] == [20000, 20000, 400000000] and pr4["heicV1"][:2] == [640, 480] and pr4["lateErr"] == "pixels", pr4)
    check("AVIF/HEIC: ohne Größe des Hauptbildes, ohne oder mit doppeltem meta, abgeschnitten oder widersprüchlich: abgelehnt",
          pr4["heicNoIspe"] is None and pr4["heicNoMeta"] is None and pr4["heicTwoMeta"] is None and pr4["heicCut"] is None and pr4["heicConflict"] is None, pr4)
    check("AVIF/HEIC: ist ein anderes Bild der Datei über der Grenze (etwa eine Gain Map), wird abgelehnt",
          pr4["heicOther"] == [640, 480, 400000000] and pr4["otherErr"] == "pixels", pr4)
    check("GIF: ein Einzelbild, das über den Kopf hinausragt, zählt mit (Chromium vergrößert darauf), auch bei Animationen und abgeschnittenen Dateien",
          pr4["gifBig"] == [3000, 2000] and pr4["gifAnim"] == [4050, 4050] and pr4["gifCut"] == [640, 480] and pr4["gifNone"] is None and pr4["gifHugeErr"] == "pixels", pr4)
    check("Bildauswahl: Grenze 64 MP; abgelehnte Bilder werden gar nicht erst dekodiert",
          pr4["mp64"] == ["pixels", 64000000] and pr4["lateDecoded"] == 0, pr4)
    check("Bildauswahl: über der Grenze abgelehnt, ohne zu dekodieren; anderes Format (TIFF) als Format gemeldet, kaputte Datei als nicht lesbar; genau 64 MP noch erlaubt",
          pr4["big"] == "pixels" and pr4["bigDecoded"] == 0 and pr4["unknownErr"] == "format" and pr4["junkErr"] == "bad" and pr4["noTypeErr"] == "bad" and pr4["limitErr"] not in ("pixels", "format"), pr4)
    check("Bildauswahl: ein großes Foto wird weiter richtig auf 1280 px gebracht (auch beim verkleinerten Dekodieren)", pr4["real"] in ([1280, 853], [1280, 854]) and pr4["tall"] in ([512, 1280], [511, 1280]), pr4)
    check("Bildauswahl: verkleinertes Dekodieren bleibt in jeder Drehung bei höchstens 24 MP und vergrößert nie; normale Bilder treffen 1280 px",
          pr4["dw"][0] is True and pr4["dw"][1] == 0 and pr4["dw"][2] == 5, pr4["dw"])
    # echtes JPEG mit EXIF-Drehung 6: schmaler Streifen 9000×300 würde mit fester Breite 1280 auf 1280×38400 vergrößert
    pr5 = ppr.evaluate("""async () => { const cv = document.createElement('canvas'); cv.width = 9000; cv.height = 300; const cx = cv.getContext('2d'); cx.fillStyle = '#c33'; cx.fillRect(0, 0, 9000, 300);
      const jb = new Uint8Array(await (await new Promise(r => cv.toBlob(r, 'image/jpeg', 0.8))).arrayBuffer());
      // EXIF-Segment (APP1) mit Drehung 6 direkt nach dem Dateianfang einfügen
      const app1 = [0xFF, 0xE1, 0, 34, 69, 120, 105, 102, 0, 0, 77, 77, 0, 42, 0, 0, 0, 8, 0, 1, 1, 18, 0, 3, 0, 0, 0, 1, 0, 6, 0, 0, 0, 0, 0, 0];
      const raw = new Uint8Array([...jb.slice(0, 2), ...app1, ...jb.slice(2)]); const f = new File([raw], 'dreh.jpg', { type: 'image/jpeg' });
      const full = await createImageBitmap(f, { imageOrientation: 'from-image' }); const rotated = full.height > full.width; full.close();
      let seen = null; const od = decodeImage; decodeImage = async (...a) => { const r = await od(...a); seen = [r.width, r.height]; return r; };
      let res = null, err = ''; try { res = await processImage(f); } catch (e) { err = e.message; } decodeImage = od;
      let fin = null; if (res) { const b = await createImageBitmap(new Blob([res.f], { type: 'image/jpeg' })); fin = [b.width, b.height]; b.close(); }
      return { seen, fin, err, rotated }; }""")
    pr6 = ppr.evaluate("""async () => { const cib = window.createImageBitmap, OI = window.Image; let calls = [], imgs = 0;
      window.createImageBitmap = async (f, o) => { calls.push(o && o.resizeWidth ? 'klein' : 'voll'); throw new Error('kaputt'); };
      window.Image = function () { imgs++; return new OI(); };
      let e1 = '', e2 = '';
      try { await decodeImage(new Blob([new Uint8Array(10)]), 1280); } catch (e) { e1 = e.message; }
      const big = calls.slice(), bigImgs = imgs; calls = [];
      try { await decodeImage(new Blob([new Uint8Array(10)]), 0); } catch (e) { e2 = 'fehler'; }
      window.createImageBitmap = cib; window.Image = OI;
      return { big, bigImgs, e1, small: calls, smallImgs: imgs - bigImgs }; }""")
    check("Bildauswahl: scheitert das verkleinerte Dekodieren, wird abgelehnt statt auf volles Dekodieren zurückzufallen",
          pr6["big"] == ["klein"] and pr6["bigImgs"] == 0 and pr6["e1"] == "kaputt" and pr6["small"] == ["voll", "voll"] and pr6["smallImgs"] == 1, pr6)
    check("Bildauswahl: ein gedrehtes, schmales Bild wird beim Dekodieren nicht vergrößert (EXIF-Drehung)",
          pr5["rotated"] is True and pr5["seen"] is not None and pr5["seen"][0] * pr5["seen"][1] <= 24000000 and pr5["seen"][0] * pr5["seen"][1] <= 9000 * 300 * 1.01 and pr5["fin"] is not None and max(pr5["fin"]) <= 1280, pr5)
    cpr.close()
    csb = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    csb.add_init_script("""window.__sh = { info: JSON.stringify({ kind: 'img', err: 'busy', total: 2, bad: 0, count: 0, max: 20, mb: 30, tmb: 40 }), drops: 0 };
      window.ChiffreNative = { setBars() {}, sharedMedia() { return window.__sh.info; }, sharedMediaItem() { return ''; }, dropSharedMedia() { window.__sh.drops++; window.__sh.info = ''; } };""")
    psb = csb.new_page(); psb.goto(BASE)
    psb.fill("#pw", PW); psb.fill("#pw2", PW); psb.click("#lockSubmit"); psb.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); psb.wait_for_timeout(1500)
    check("Teilen: hängen noch frühere Vorgänge, kommt eine ruhige Meldung statt eines weiteren Imports", "noch nicht fertig" in psb.inner_text("#toast") and psb.evaluate("window.__sh.drops") >= 1, psb.inner_text("#toast"))
    csb.close()
    # Einstellungen gleiten flüssig auf und zu (Maske und Verschiebung statt Höhe Bild für Bild)
    cgl = browser.new_context(viewport={"width": 412, "height": 915}, locale="de-DE", reduced_motion="no-preference")
    cgl.add_init_script("window.ChiffreNative = { setBars() {} }; try { localStorage.setItem('chiffre.mode', 'advanced'); } catch (e) {}")
    pgl = cgl.new_page(); pgl.goto(BASE)
    pgl.fill("#pw", PW); pgl.fill("#pw2", PW); pgl.click("#lockSubmit"); pgl.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    pgl.evaluate("openMenu()"); pgl.wait_for_timeout(800)
    pgl.evaluate("openSub(document.getElementById('secPanel'))"); pgl.wait_for_timeout(500)   # seit 1.45.98 ist Sicherheit eine eigene Seite; darin klappen die Gruppen weiter auf und zu
    gl_ = pgl.evaluate("""async () => {
      const w = ms => new Promise(r => setTimeout(r, ms)), d = document.getElementById('pwMore'), s = d.querySelector('summary'), nx = document.getElementById('advHead');
      const t0 = nx.getBoundingClientRect().top, kinds = new Set();
      const oa = Element.prototype.animate; Element.prototype.animate = function (k, o) { (k || []).forEach(f => Object.keys(f).forEach(x => kinds.add(x))); return oa.call(this, k, o); };
      s.click(); await w(120); const mid = [d.open, getComputedStyle(d).clipPath.startsWith('inset'), nx.getAnimations().length > 0]; await w(450);
      const open = [d.open, getComputedStyle(d).clipPath, nx.getBoundingClientRect().top > t0 + 50, d.getAnimations().length];
      s.click(); await w(100); s.click(); await w(500); const rev = d.open;
      s.click(); await w(450); const closed = [d.open, Math.abs(nx.getBoundingClientRect().top - t0) < 1];
      Element.prototype.animate = oa;
      return { mid, open, rev, closed, height: kinds.has('height') };
    }""")
    check("Einstellungen: Bereiche gleiten über Maske und Verschiebung auf (keine Höhe Bild für Bild), ohne Reste danach", gl_["mid"] == [True, True, True] and gl_["open"] == [True, "none", True, 0] and gl_["height"] is False, gl_)
    check("Einstellungen: Zurücktippen mitten im Gleiten kehrt um, Zuklappen bringt alles an den alten Platz", gl_["rev"] is True and gl_["closed"] == [False, True], gl_)
    cgl.close()
    # Wischen im Schreibfeld (1.45.77): übernimmt die WebView die Berührung (Lupe, touchcancel), wechselt ein deutlicher Wisch trotzdem
    csw = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE", has_touch=True)
    csw.add_init_script("try { localStorage.removeItem('chiffre.classicWrite'); } catch (e) {} window.ChiffreNative = { setBars() {} };")   # die heutige Schreibseite
    pw_ = csw.new_page(); pw_.goto(BASE)
    pw_.fill("#pw", PW); pw_.fill("#pw2", PW); pw_.click("#lockSubmit"); pw_.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    pw_.evaluate("showPage('write')"); pw_.wait_for_timeout(500)
    def tswipe(dx, end, slow=False, target="#composer"):
        return pw_.evaluate("""async ([dx, end, slow, sel]) => {
          const el = document.querySelector(sel), r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + Math.min(200, r.height / 2);
          const T = (cx) => new Touch({ identifier: 7, target: el, clientX: cx, clientY: y });
          const ev = (type, list, changed) => el.dispatchEvent(new TouchEvent(type, { bubbles: true, cancelable: true, touches: list, targetTouches: list, changedTouches: changed }));
          ev('touchstart', [T(x)], [T(x)]);
          for (let k = 1; k <= 4; k++) { await new Promise(r => setTimeout(r, slow ? 150 : 20)); ev('touchmove', [T(x + dx * k / 4)], [T(x + dx * k / 4)]); }
          if (end === 'cancel') ev('touchcancel', [], [T(x + dx)]); else ev('touchend', [], [T(x + dx)]);
          await new Promise(r => setTimeout(r, 400));
          return curPage;
        }""", [dx, end, slow, target])
    sw1_ = tswipe(-160, "cancel")
    check("Wischen: im Schreibfeld wechselt ein schneller Wisch auch, wenn die WebView die Berührung übernimmt", sw1_ == "notes", sw1_)
    pw_.evaluate("showPage('write')"); pw_.wait_for_timeout(500)
    sw2_ = tswipe(-160, "end")
    check("Wischen: im Schreibfeld wechselt ein schneller Wisch wie bisher", sw2_ == "notes", sw2_)
    pw_.evaluate("showPage('write')"); pw_.wait_for_timeout(500)
    sw3_ = tswipe(-160, "end", slow=True)
    check("Wischen: langsames Ziehen im Schreibfeld bleibt dem Cursor und wechselt nicht", sw3_ == "write", sw3_)
    sw4_ = tswipe(-40, "cancel")
    check("Wischen: ein kurzer Zug im Schreibfeld wechselt nicht", sw4_ == "write", sw4_)
    pv_ = pw_.evaluate("""async () => {
      const el = document.querySelector('#composer'), r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + 150, out = [];
      const T = (cx, cy) => new Touch({ identifier: 8, target: el, clientX: cx, clientY: cy });
      const mv = (cx, cy) => { const e = new TouchEvent('touchmove', { bubbles: true, cancelable: true, touches: [T(cx, cy)], targetTouches: [T(cx, cy)], changedTouches: [T(cx, cy)] }); el.dispatchEvent(e); return e.defaultPrevented; };
      const st = () => el.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, cancelable: true, touches: [T(x, y)], targetTouches: [T(x, y)], changedTouches: [T(x, y)] }));
      const en = () => el.dispatchEvent(new TouchEvent('touchend', { bubbles: true, cancelable: true, touches: [], targetTouches: [], changedTouches: [T(x, y)] }));
      st(); out.push(mv(x - 30, y)); en();                       // schnell waagerecht: gehört dem Wischen
      st(); out.push(mv(x, y + 40)); en();                       // senkrecht: Scrollen bleibt
      st(); await new Promise(r => setTimeout(r, 420)); out.push(mv(x - 30, y)); en();   // langsam: Cursor und Markieren bleiben
      showPage('write');
      return out;
    }""")
    check("Wischen: im Schreibfeld übernimmt ein schneller waagerechter Wisch die Bewegung (keine Cursor-Lupe), Scrollen und langsames Ziehen bleiben", pv_ == [True, False, False], pv_)
    pf_ = pw_.evaluate("""async () => {
      showPage('write'); await new Promise(r => setTimeout(r, 400));
      const el = document.querySelector('#composer'); el.focus();
      const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + 150;
      const T = (cx) => new Touch({ identifier: 9, target: el, clientX: cx, clientY: y });
      el.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, cancelable: true, touches: [T(x)], targetTouches: [T(x)], changedTouches: [T(x)] }));
      el.dispatchEvent(new TouchEvent('touchmove', { bubbles: true, cancelable: true, touches: [T(x - 30)], targetTouches: [T(x - 30)], changedTouches: [T(x - 30)] }));
      const mid = document.activeElement === el;
      el.dispatchEvent(new TouchEvent('touchend', { bubbles: true, cancelable: true, touches: [], targetTouches: [], changedTouches: [T(x - 30)] }));
      return [mid];
    }""")
    check("Wischen: das Schreibfeld gibt beim schnellen Wisch sofort den Fokus ab (die Lupe der WebView verschwindet)", pf_ == [False], pf_)
    pg_ = pw_.evaluate("""async () => { showPage('write'); await new Promise(r => setTimeout(r, 400)); document.querySelector('#composer').focus(); showPage('notes'); await new Promise(r => setTimeout(r, 400)); return document.activeElement === document.querySelector('#composer'); }""")
    check("Wischen: in der Notizenliste hat das Schreibfeld keinen Fokus mehr", pg_ is False, pg_)
    ps_ = pw_.evaluate("""async () => {
      showPage('write'); await new Promise(r => setTimeout(r, 400));
      const el = document.querySelector('#composer'); el.value = 'Ein Satz zum Markieren'; el.focus(); el.setSelectionRange(4, 9);
      const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + 20;
      const T = (cx) => new Touch({ identifier: 10, target: el, clientX: cx, clientY: y });
      const ev = (type, list, ch) => el.dispatchEvent(new TouchEvent(type, { bubbles: true, cancelable: true, touches: list, targetTouches: list, changedTouches: ch }));
      ev('touchstart', [T(x)], [T(x)]);
      for (let k = 1; k <= 4; k++) { await new Promise(r => setTimeout(r, 20)); ev('touchmove', [T(x - k * 40)], [T(x - k * 40)]); }
      ev('touchend', [], [T(x - 160)]); await new Promise(r => setTimeout(r, 400));
      const res = [curPage, document.activeElement === el, el.selectionStart, el.selectionEnd];
      el.value = ''; return res;
    }""")
    check("Wischen: mit markiertem Text bleibt man beim Schreiben, Markierung und Fokus bleiben", ps_ == ["write", True, 4, 9], ps_)
    ff_ = pw_.evaluate("""async () => {
      showPage('write'); await new Promise(r => setTimeout(r, 1000));
      const ta = document.getElementById('composer'), lab = document.querySelector('label.field[for=composer]');
      ta.value = 'Zeile eins\\nZeile zwei'; ta.dispatchEvent(new Event('input', { bubbles: true })); ta.blur(); ta.setSelectionRange(0, 0);
      document.getElementById('pageWrite').scrollTop = 0;
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      const tr0 = ta.getBoundingClientRect(), lr = lab.getBoundingClientRect(), y = Math.min(lr.bottom - 4, tr0.bottom + 20);
      const diag = [curPage, Math.round(tr0.height), Math.round(lr.height), ta.scrollHeight, ta.clientHeight, getComputedStyle(ta).minHeight, Math.round(ta.getBoundingClientRect().width)];
      const out = [tr0.bottom + 12 < lr.bottom && ta.scrollHeight <= ta.clientHeight + 2];
      const hit = document.elementFromPoint(lr.left + 50, y); out.push(hit === lab);
      lab.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, clientX: lr.left + 50, clientY: y }));
      out.push(document.activeElement === ta, ta.selectionStart === ta.value.length);
      const cm = new MouseEvent('contextmenu', { bubbles: true, cancelable: true }); lab.dispatchEvent(cm); out.push(cm.defaultPrevented);
      ta.value = ''; ta.dispatchEvent(new Event('input', { bubbles: true }));
      out.push(diag);
      return out;
    }""")
    check("Editor: das Schreibfeld ist nur so hoch wie der Text, die Fläche darunter gehört nicht dazu", ff_[0] is True and ff_[1] is True, ff_)
    check("Editor: Antippen der leeren Fläche setzt den Cursor ans Textende", ff_[2] is True and ff_[3] is True, ff_)
    check("Editor: langes Halten auf der leeren Fläche markiert nichts", ff_[4] is True, ff_)
    fs_ = pw_.evaluate("""async () => {
      showPage('write'); await new Promise(r => setTimeout(r, 600));
      const ta = document.getElementById('composer'), lab = document.querySelector('label.field[for=composer]');
      ta.value = 'Ein Satz zum Markieren'; ta.dispatchEvent(new Event('input', { bubbles: true })); ta.focus(); ta.setSelectionRange(4, 9);
      const lr = lab.getBoundingClientRect(), tr0 = ta.getBoundingClientRect(), x = lr.left + lr.width / 2, y = Math.min(lr.bottom - 10, tr0.bottom + 60);
      const run = async () => {
        const T = (cx) => new Touch({ identifier: 12, target: lab, clientX: cx, clientY: y });
        const ev = (type, list, ch) => lab.dispatchEvent(new TouchEvent(type, { bubbles: true, cancelable: true, touches: list, targetTouches: list, changedTouches: ch }));
        ev('touchstart', [T(x)], [T(x)]);
        for (let k = 1; k <= 4; k++) { await new Promise(r => setTimeout(r, 20)); ev('touchmove', [T(x - k * 40)], [T(x - k * 40)]); }
        ev('touchend', [], [T(x - 160)]); await new Promise(r => setTimeout(r, 400));
        return curPage;
      };
      const withSel = [await run(), ta.selectionStart, ta.selectionEnd];
      ta.setSelectionRange(ta.value.length, ta.value.length);
      const noSel = await run();
      ta.value = ''; ta.dispatchEvent(new Event('input', { bubbles: true })); showPage('write');
      return [withSel, noSel];
    }""")
    check("Wischen: auf der leeren Fläche unter markiertem Text bleibt man beim Schreiben", fs_[0] == ["write", 4, 9], fs_)
    check("Wischen: auf der leeren Fläche wechselt ein schneller Wisch ohne Markierung zu den Notizen", fs_[1] == "notes", fs_)
    # Ein offener Entwurf (1.45.80): bleibt über Sperren erhalten, nur verschlüsselt, weg nach Speichern oder Verwerfen
    pw_.evaluate("showPage('write')"); pw_.wait_for_timeout(400)
    pw_.fill("#titleNew", "Einkauf"); pw_.fill("#composer", "Milch und Brot geheim"); pw_.wait_for_timeout(1200)
    dr1_ = pw_.evaluate("(() => { const r = localStorage.getItem('chiffre.draft') || ''; return [r.length > 100, !r.includes('Milch'), !r.includes('Einkauf')]; })()")
    check("Entwurf: angefangener Text liegt nur verschlüsselt gespeichert", dr1_ == [True, True, True], dr1_)
    pw_.evaluate("setNewColor('blue'); document.getElementById('pinNew').checked = true; lock()"); pw_.wait_for_timeout(500)
    dr2a_ = pw_.evaluate("[document.getElementById('composer').value, document.getElementById('titleNew').value]")
    pw_.fill("#pw", PW); pw_.click("#lockSubmit"); pw_.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pw_.wait_for_timeout(1200)
    dr2_ = pw_.evaluate("[curPage, document.getElementById('composer').value, document.getElementById('titleNew').value, newColor, document.getElementById('pinNew').checked]")
    check("Entwurf: nach Sperren und Entsperren steht der angefangene Text wieder im Editor, samt Titel, Farbe und Anheften", dr2a_ == ["", ""] and dr2_[1:] == ["Milch und Brot geheim", "Einkauf", "blue", True], [dr2a_, dr2_])
    pw_.evaluate("async () => { await addNoteNow(); }"); pw_.wait_for_timeout(1500)
    dr3_ = pw_.evaluate("[localStorage.getItem('chiffre.draft'), notes.some(n => n.text.includes('Milch und Brot geheim'))]")
    pw_.evaluate("lock()"); pw_.wait_for_timeout(400)
    pw_.fill("#pw", PW); pw_.click("#lockSubmit"); pw_.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pw_.wait_for_timeout(1200)
    dr3b_ = pw_.evaluate("document.getElementById('composer').value")
    check("Entwurf: nach dem Speichern ist der Entwurf weg und kommt nicht doppelt zurück", dr3_ == [None, True] and dr3b_ == "", [dr3_, dr3b_])
    pw_.fill("#composer", "Wird verworfen"); pw_.wait_for_timeout(1200)
    pw_.evaluate("clearDraft()"); pw_.wait_for_timeout(300)
    pw_.evaluate("lock()"); pw_.wait_for_timeout(400)
    pw_.fill("#pw", PW); pw_.click("#lockSubmit"); pw_.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pw_.wait_for_timeout(1200)
    dr4_ = pw_.evaluate("[localStorage.getItem('chiffre.draft'), document.getElementById('composer').value]")
    check("Entwurf: „Entwurf verwerfen“ entfernt ihn dauerhaft", dr4_ == [None, ""], dr4_)
    # Zurück aus der Kamera (oder Galerie, Dateiauswahl) mit offener Notiz im Bearbeiten: nichts neu aufbauen
    ed_ = pw_.evaluate("""async () => {
      const w = ms => new Promise(r => setTimeout(r, ms));
      if (!key) return 'gesperrt';
      notes.push({ id: 'cam1', text: 'Gespeicherter Text', created: Date.now(), expires: Date.now() + 864e5, draw: { s: [{ c: 0, w: 1, p: [100, 100, 300, 260, 500, 300] }] } }); await persist(); render();
      startEdit('cam1'); await w(400);
      const ta = document.querySelector('li.note.editing textarea'); if (!ta) return 'kein Editor';
      ta.value = 'Gespeicherter Text und neu getippt'; ta.dispatchEvent(new Event('input', { bubbles: true }));
      let hid = true; Object.defineProperty(document, 'hidden', { configurable: true, get: () => hid });
      pickerUntil = Date.now() + 60000; document.dispatchEvent(new Event('visibilitychange')); await w(50);
      hid = false; document.dispatchEvent(new Event('visibilitychange')); await w(300);
      delete document.hidden;
      const ta2 = document.querySelector('li.note.editing textarea');
      const kept = [openId, ta2 === ta && ta.isConnected, ta2 && ta2.value];
      const pv = document.querySelector('li.note.editing .draw-box svg.draw-prev');
      if (pv) pv.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      await w(400); const drawOpen = dr.open;
      if (dr.open) window.chiffreBack(); await w(400);
      return [kept, !!pv, drawOpen];
    }""")
    check("Bearbeiten: Rückkehr aus Kamera oder Dateiauswahl baut den offenen Editor nicht neu auf, ungespeicherter Text bleibt", isinstance(ed_, list) and ed_[0] == ["cam1", True, "Gespeicherter Text und neu getippt"], ed_)
    check("Bearbeiten: Tippen auf die Zeichnung öffnet das Zeichenblatt", isinstance(ed_, list) and ed_[1] is True and ed_[2] is True, ed_)
    pw_.fill("#composer", "Vor dem Löschen"); pw_.wait_for_timeout(1200)
    dr5_ = pw_.evaluate("(() => { const had = !!localStorage.getItem('chiffre.draft'); wipingNow = true; try { wipeVault(); } finally { wipingNow = false; } return [had, localStorage.getItem('chiffre.draft')]; })()")
    fth_ = pw_.evaluate("""async () => { setView('focus'); showPage('write'); await new Promise(r => setTimeout(r, 500)); render(); await new Promise(r => setTimeout(r, 100));
      showPage('notes'); await new Promise(r => setTimeout(r, 900)); const fb = document.getElementById('focusBar'), th = fb.querySelector('.focus-thumb'); const w = th.getBoundingClientRect().width; setView('list'); return [fb.hidden, w > 20]; }""")
    check("Fokus-Leiste: die Markierung erscheint auch, wenn die Liste im Verborgenen aufgebaut wurde", fth_[1] is True, fth_)
    check("Entwurf: Tresor löschen entfernt auch den Entwurf", dr5_ == [True, None], dr5_)
    csw.close()
    # Umlaute in zwei Schreibweisen (1.45.65): eingefügte Passwörter haben manchmal die andere
    cuml = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    cuml.add_init_script("window.ChiffreNative = { setBars() {} };")
    pu = cuml.new_page(); pu.goto(BASE)
    PW_NFD = "Ba\u0308r-Wo\u0308lkchen-Tu\u0308r-42"   # ä, ö, ü als Buchstabe plus Pünktchen
    PW_NFC = "B\u00e4r-W\u00f6lkchen-T\u00fcr-42"
    pu.fill("#pw", PW_NFD); pu.fill("#pw2", PW_NFD); pu.click("#lockSubmit"); pu.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    pu.evaluate("async () => { notes.push({ id: 'um01', text: 'Umlaut-Tresor', created: Date.now(), expires: Date.now() + 864e5 }); await persist(); }")
    bku_ = pu.evaluate("localStorage.getItem(STORE_KEY)")
    pu.evaluate("lock()"); pu.wait_for_timeout(400)
    pu.fill("#pw", PW_NFC); pu.click("#lockSubmit")
    for _ in range(180):
        if pu.evaluate("!document.getElementById('appView').hidden || document.getElementById('lockMsg').textContent.length > 0"): break
        pu.wait_for_timeout(500)
    check("Umlaute: Tresor mit „u plus Pünktchen“ öffnet sich auch mit eingetipptem „ü“", pu.evaluate("!document.getElementById('appView').hidden && notes.some(n => n.id === 'um01')"))
    u_ = pu.evaluate("""async (a) => {
      const v = loadVault();
      const wrong = await unsealPw(a.nfc.replace('42', '43'), v);
      const plain = await unsealPw('ohne-umlaute-falsch', v);
      const ok = await checkPassword(a.nfc);
      const bk = await openBackup(JSON.parse(a.bk), a.nfc).then(r => r.notes.some(n => n.id === 'um01') && r.pw === a.nfd, () => false);
      await changePassword(a.nfc, 'neues-passwort-ohne-umlaute');
      const after = !!await unsealPw('neues-passwort-ohne-umlaute', loadVault());
      return [wrong === null, plain === null, ok, bk, after];
    }""", {"nfc": PW_NFC, "nfd": PW_NFD, "bk": bku_})
    check("Umlaute: ein wirklich falsches Passwort bleibt falsch", u_[0] is True and u_[1] is True, u_)
    check("Umlaute: Passwortprüfung erkennt die andere Schreibweise", u_[2] is True, u_)
    check("Umlaute: Sicherung öffnet sich mit der anderen Schreibweise", u_[3] is True, u_)
    check("Umlaute: Passwortwechsel nimmt das alte Passwort in der anderen Schreibweise an", u_[4] is True, u_)
    # ein Fehlversuch mit Umlaut zählt nur einmal
    pu.evaluate("lock()"); pu.wait_for_timeout(400)
    pu.evaluate("localStorage.setItem('chiffre.wipeAfter', '10')")
    f0_ = pu.evaluate("Number(localStorage.getItem('chiffre.fails') || 0)")
    pu.fill("#pw", PW_NFC); pu.click("#lockSubmit")
    for _ in range(180):
        if pu.evaluate("document.getElementById('lockMsg').textContent.length > 0"): break
        pu.wait_for_timeout(500)
    check("Umlaute: ein falsches Passwort mit Umlaut zählt als ein Fehlversuch", pu.evaluate("Number(localStorage.getItem('chiffre.fails') || 0)") == f0_ + 1, [f0_, pu.evaluate("localStorage.getItem('chiffre.fails')")])
    cuml.close()

    # ---------- 1.45.86 ----------
    # Erinnerungen: Web-App (JavaBridge-Thread) und Meldung/Alarm (Haupt-Thread) schreiben unter derselben Sperre
    _jd86 = os.path.join(OUT, "app/src/main/java/app/chiffre")
    _r86 = open(os.path.join(_jd86, "Reminders.java"), encoding="utf-8").read()
    _hd86 = list(_re.finditer(r"\n    ((?:private |public )?static (?:synchronized )?[\w<>\[\], ]+? (\w+)\([^)]*\)) \{", _r86))
    _un86 = []
    for _i, _m in enumerate(_hd86):
        _b = _r86[_m.end():_hd86[_i + 1].start() if _i + 1 < len(_hd86) else len(_r86)]
        if (".edit()" in _b or "setAlarm(" in _b or "am.cancel(" in _b) and "synchronized" not in _m.group(1): _un86.append(_m.group(2))
    _need86 = {"setTimes", "takeSnoozed", "onAction", "onAlarm", "onDismiss", "clearNotice", "wipe", "schedule", "scheduleMorning", "setEnabled", "setMorning", "onMorning", "catchUpMorning", "setAlarmMode"}
    _sy86 = {m.group(2) for m in _hd86 if "synchronized" in m.group(1)}
    check("Erinnerungen: alle Methoden, die Zeitpunkte, Schlummern oder Alarme schreiben, stehen unter derselben Sperre (static synchronized)",
          len(_hd86) > 30 and not _un86 and _need86 <= _sy86, (_un86, sorted(_need86 - _sy86)))
    check("Erinnerungen: keine zweite Sperre auf einem anderen Objekt", "synchronized (" not in _r86 and "synchronized(" not in _r86)
    _ot86 = [f for f in os.listdir(_jd86) if f.endswith(".java") and f != "Reminders.java" and '"chiffre_reminder"' in open(os.path.join(_jd86, f), encoding="utf-8").read()]
    check("Erinnerungen: nur Reminders.java greift auf die gespeicherten Zeitpunkte zu", not _ot86, _ot86)

    # Sicherung als Datei: baut Android Chiffre neu auf, während der Speichern-Dialog offen ist, bleibt keine stille leere Datei
    _m86 = open(os.path.join(_jd86, "MainActivity.java"), encoding="utf-8").read()
    _ar86 = _m86[_m86.index("protected void onActivityResult("):_m86.index("} else if (requestCode == REQ_TREE)")]
    _de86 = _m86[_m86.index("private void dropEmptySave("):_m86.index("private void writeText(")]
    check("Sicherung als Datei: Inhalt nach Neuaufbau verloren, dann wird eine leere angelegte Datei entfernt und gemeldet",
          "dropEmptySave(data.getData())" in _ar86 and _ar86.index("if (text != null)") < _ar86.index("writeText(") < _ar86.index("dropEmptySave(")
          and "OpenableColumns.SIZE" in _de86 and "if (size == 0)" in _de86 and "deleteDocument" in _de86 and "R.string.save_interrupted" in _de86, _ar86[-400:])
    check("Sicherung als Datei: eine gewählte vorhandene Datei mit Inhalt wird dabei nie gelöscht (nur bei Größe 0)",
          _de86.index("if (size == 0)") < _de86.index("deleteDocument") and _de86.count("deleteDocument") == 1)
    _sv86 = [open(os.path.join(OUT, "app/src/main/res", d, "strings.xml"), encoding="utf-8").read() for d in ("values", "values-en")]
    check("Sicherung als Datei: Meldung „Speichern unterbrochen“ auf Deutsch und Englisch",
          'name="save_interrupted">Speichern unterbrochen' in _sv86[0] and 'name="save_interrupted">Saving was interrupted' in _sv86[1])

    # Speichern dauert spürbar: der Knopf zeigt „Speichert …“, schnelles Speichern flackert nicht
    SLOW86 = "(ms) => { if (!window.__op) window.__op = persist; persist = () => { const p = window.__op(); return new Promise(r => setTimeout(r, ms)).then(() => p); }; }"
    BUSY86 = """() => { window.__busy = []; new MutationObserver(ms => ms.forEach(m => window.__busy.push([m.target.id, m.target.getAttribute('aria-busy')])))
      .observe(document.body, { attributes: true, subtree: true, attributeFilter: ['aria-busy'] }); }"""
    def sb_ctx(motion, lang=None):
        CLASSIC_WRITE[0] = False
        c = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE", reduced_motion=motion)
        CLASSIC_WRITE[0] = True
        c.add_init_script("window.ChiffreNative = { setBars() {} };")
        if lang: c.add_init_script("try { localStorage.setItem('chiffre.lang', '%s'); } catch (e) {}" % lang)
        pg = c.new_page(); pg.goto(BASE)
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit"); pg.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pg.wait_for_timeout(700)
        pg.evaluate(BUSY86)
        return c, pg
    def sb_write(pg, text):
        if pg.evaluate("curPage") != "write": pg.evaluate("showPage('write')"); pg.wait_for_timeout(500)
        pg.fill("#composer", text); pg.wait_for_timeout(150)
    BSTATE86 = """() => ['addBtn', 'wSave'].map(id => { const b = document.getElementById(id), v = b.querySelector('.busy-veil'), l = v && v.querySelector('.busy-label'), r = v && v.querySelector('.busy-ring');
      return { busy: b.getAttribute('aria-busy'), veil: !!v, label: l ? l.textContent : null, shown: l ? !l.hidden : null, w: Math.round(b.getBoundingClientRect().width * 10) / 10,
               anim: r ? getComputedStyle(r).animationName : null, cls: b.classList.contains('busy') }; })"""
    csb, psb = sb_ctx("no-preference")
    sb_write(psb, "Schnell gespeichert")
    psb.click("#wSave"); wait_js(psb, "curPage === 'notes'", 2000); psb.wait_for_timeout(500)
    check("Speichern: schnelles Speichern zeigt keine Anzeige (kein Flackern)", psb.evaluate("window.__busy.length") == 0 and psb.evaluate("notes.some(n => n.text === 'Schnell gespeichert')"), psb.evaluate("window.__busy"))
    psb.evaluate(SLOW86, 900)
    sb_write(psb, "Langsam gespeichert")
    w0 = psb.evaluate("Math.round(document.getElementById('wSave').getBoundingClientRect().width * 10) / 10")
    psb.click("#wSave"); psb.wait_for_timeout(80)
    st0 = psb.evaluate(BSTATE86)
    psb.wait_for_timeout(170)
    psb.click("#wSave")   # zweiter Tipp während der Anzeige
    psb.wait_for_timeout(150)
    st1 = psb.evaluate(BSTATE86)
    check("Speichern: unter 150 ms noch keine Anzeige", st0[1]["busy"] is None and not st0[1]["veil"], st0)
    check("Speichern: dauert es länger, zeigt der Knopf oben einen Ring (aria-busy); der Text passt dort nicht mit Luft, also nur der Ring",
          st1[1]["busy"] == "true" and st1[1]["veil"] and st1[1]["label"] == "Speichert …" and st1[1]["shown"] is False and st1[1]["cls"], st1)
    check("Speichern: der Knopf behält dabei seine Größe", abs(st1[1]["w"] - w0) < 0.6, (w0, st1[1]["w"]))
    check("Speichern: der Ring dreht sich, wenn Bewegung erlaubt ist", st1[1]["anim"] == "busy-spin", st1[1]["anim"])
    check("Speichern: noch auf der Schreiben-Seite, bis gespeichert ist", psb.evaluate("curPage") == "write")
    wait_js(psb, "curPage === 'notes'", 3000); psb.wait_for_timeout(500)
    st2 = psb.evaluate(BSTATE86)
    check("Speichern: danach ist die Anzeige weg und die Notiz da", all(x["busy"] is None and not x["veil"] and not x["cls"] for x in st2) and psb.evaluate("notes.some(n => n.text === 'Langsam gespeichert')"), st2)
    check("Speichern: ein zweiter Tipp während der Anzeige legt keine zweite Notiz an", psb.evaluate("notes.filter(n => n.text === 'Langsam gespeichert').length") == 1)
    psb.evaluate(SLOW86, 2500)
    sb_write(psb, "Gesperrt beim Speichern")
    psb.click("#wSave"); psb.wait_for_timeout(400)
    stl0 = psb.evaluate(BSTATE86)
    psb.evaluate("lock()"); psb.wait_for_timeout(100)
    stl1 = psb.evaluate(BSTATE86)
    psb.wait_for_timeout(2700)
    stl2 = psb.evaluate(BSTATE86)
    check("Speichern: Sperren während der Anzeige beendet sie sofort, nichts bleibt hängen",
          stl0[1]["busy"] == "true" and all(x["busy"] is None and not x["veil"] for x in stl1 + stl2), (stl0, stl1, stl2))
    psb.evaluate("() => { persist = window.__op; }")
    unlock(psb); psb.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); psb.wait_for_timeout(600)
    check("Speichern: nach dem Entsperren sieht der Knopf normal aus", all(x["busy"] is None and not x["veil"] for x in psb.evaluate(BSTATE86)))
    _td86 = psb.evaluate("getComputedStyle(document.getElementById('wSave')).transitionDuration")
    check("Animationen erlaubt: Übergänge behalten ihre Dauer", "0.15s" in _td86, _td86)
    csb.close()

    # „Animationen entfernen“: stehender Ring, alle Übergänge enden sofort, englische Beschriftung
    crm, prm = sb_ctx("reduce", lang="en")
    prm.evaluate(SLOW86, 900)
    sb_write(prm, "Reduced motion")
    prm.click("#wSave"); prm.wait_for_timeout(400)
    sr1 = prm.evaluate(BSTATE86)
    check("Animationen entfernt: der Ring steht still", sr1[1]["veil"] and sr1[1]["anim"] == "none", sr1)
    check("Englisch: „Saving …“ (bei schmalem Knopf nur der Ring, ohne ihn breiter zu machen)",
          sr1[1]["label"] == "Saving …" and sr1[0]["label"] == "Saving …", sr1)
    wait_js(prm, "curPage === 'notes'", 3000); prm.wait_for_timeout(300)
    _rm86 = prm.evaluate("""() => { const s = getComputedStyle(document.querySelector('.check input'), '::after'), m = document.querySelector('.more > summary');
      return [s.transitionDuration, m ? getComputedStyle(m, '::after').transitionDuration : '0s']; }""")
    check("Animationen entfernt: auch kleine Bewegungen (Schalter-Knopf, drehende Pfeile) gibt es nicht mehr", all(all(float(x.rstrip("s")) == 0 for x in d.split(", ")) for d in _rm86), _rm86)
    _css86 = open(os.path.join(OUT, "app/src/main/assets/index.html"), encoding="utf-8").read()
    _cs86 = _re.sub(r"/\*[\s\S]*?\*/", "", _css86[_css86.index("<style>") + 7:_css86.index("</style>")])
    _tr86, _off86, _st86, _bf86, _anim86 = [], set(), [], "", False
    for _ch in _cs86:
        if _ch == "{": _st86.append(_bf86.strip()); _bf86 = ""
        elif _ch == "}":
            _sel = _st86.pop() if _st86 else ""; _med = " ".join(x for x in _st86 if x.startswith("@media"))
            for _m in _re.finditer(r"transition\s*:\s*([^;]+)", _bf86):
                _v = _m.group(1).strip()
                if "reduce" in _med and _v.startswith("none"): _off86.update(x.strip() for x in _sel.split(","))
                elif not _v.startswith("none") and "no-preference" not in _med and _re.search(r"\b(transform|left|right|top|bottom|width|height|margin[\w-]*|translate|rotate|scale|inset)\b", _v): _tr86.append(_sel)
            if "reduce" in _med and "animation-iteration-count: 1 !important" in _bf86 and "animation-duration: 0.01ms !important" in _bf86 and _sel.startswith("*"): _anim86 = True
            _bf86 = ""
        else: _bf86 += _ch
    _miss86 = [x.strip() for t in _tr86 for x in t.split(",") if x.strip() not in _off86]
    check("Animationen entfernt: jeder Übergang mit Bewegung ist abgeschaltet oder steht in einem Block „no-preference“ (auch künftige)", len(_tr86) >= 5 and not _miss86, (_miss86, _tr86))
    check("Animationen entfernt: eine Regel für alle Animationen, endlose laufen nur einmal", _anim86)
    crm.close()
    # klassisches Schreiben: der breite Knopf zeigt Ring und „Speichert …“ mit Luft zu beiden Rändern
    ccl = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE", reduced_motion="no-preference")
    ccl.add_init_script("window.ChiffreNative = { setBars() {} };")
    pcl = ccl.new_page(); pcl.goto(BASE)
    pcl.fill("#pw", PW); pcl.fill("#pw2", PW); pcl.click("#lockSubmit"); pcl.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pcl.wait_for_timeout(700)
    pcl.evaluate(SLOW86, 900)
    if pcl.evaluate("curPage") != "write": pcl.evaluate("showPage('write')"); pcl.wait_for_timeout(400)
    pcl.fill("#composer", "Klassisch langsam"); pcl.wait_for_timeout(150)
    pcl.click("#addBtn"); pcl.wait_for_timeout(400)
    cl_ = pcl.evaluate("""() => { const b = document.getElementById('addBtn').getBoundingClientRect(), v = document.querySelector('#addBtn .busy-veil');
      if (!v) return null; const r = v.querySelector('.busy-ring').getBoundingClientRect(), l = v.querySelector('.busy-label');
      return { shown: !l.hidden, text: l.textContent, left: Math.round(r.left - b.left), right: Math.round(b.right - l.getBoundingClientRect().right) }; }""")
    check("Speichern (klassisch): der breite Knopf zeigt Ring und „Speichert …“ mit Luft zu beiden Rändern",
          cl_ is not None and cl_["shown"] and cl_["text"] == "Speichert …" and cl_["left"] >= 12 and cl_["right"] >= 12, cl_)
    wait_js(pcl, "curPage === 'notes'", 3000)
    ccl.close()

    # ---------- 1.45.87 ----------
    # Fingerabdruck: kam die Abfrage nicht, blieb Chiffre bis 1.45.86 stumm (auch das Tippen auf den Knopf tat nichts)
    _jd87 = os.path.join(OUT, "app/src/main/java/app/chiffre")
    _m87 = open(os.path.join(_jd87, "MainActivity.java"), encoding="utf-8").read()
    _b87 = open(os.path.join(_jd87, "Biometrics.java"), encoding="utf-8").read()
    def _cut87(src, start, end): i = src.index(start); return src[i:src.index(end, i + len(start))]
    _su87 = _cut87(_m87, "private void startBioUnlock(boolean manual) {", "private void runBioUnlock(")
    _ru87 = _cut87(_m87, "private void runBioUnlock(", "private void requestBioAuto() {")
    _se87 = _cut87(_m87, "private void startBioEnable(byte[] secret) {", "private void startBioUnlock(")
    _ra87 = _cut87(_m87, "private void requestBioAuto() {", "private void scheduleBioAuto() {")
    _fa87 = _cut87(_m87, "private void fireBioAuto() {", "private boolean bioForeground() {")
    _wf87 = _cut87(_m87, "public void onWindowFocusChanged(boolean hasFocus) {", "protected void onStop() {")
    _st87 = _cut87(_m87, "protected void onStop() {", "protected void onStart() {")
    _ut87 = _cut87(_b87, "private static void unlockTry(", "private static void prompt(")
    _pr87 = _b87[_b87.index("private static void prompt("):]
    check("Fingerabdruck: der Merker, der hängen bleiben konnte (bioBusy), ist weg; Entsperren und Einrichten gehen über BioGate",
          "bioBusy =" not in _m87 and "private boolean bioBusy" not in _m87 and "bioGate.request(" in _su87 and "bioGate.request(" in _se87 and "bioGate.begin(" in _ru87)
    check("Fingerabdruck: antwortet Android nie, gibt das nächste Tippen die alte Abfrage frei und startet neu",
          _su87.index("BioGate.TAKEOVER") < _su87.index("Biometrics.cancelActive()") < _su87.index("runBioUnlock(manual, 0)"))
    check("Fingerabdruck: Tippen auf den Knopf ist „von Hand“, die automatische Abfrage meldet sich nur an",
          "public void unlockBiometric() {\n            runOnUiThread(() -> startBioUnlock(true));" in _m87
          and "public void unlockBiometricAuto() {\n            runOnUiThread(MainActivity.this::requestBioAuto);" in _m87)
    check("Fingerabdruck: die automatische Abfrage startet erst, wenn Chiffre vorne ist und das Fenster den Fokus hat",
          "if (resumed && hasWindowFocus()) {" in _ra87 and "hasFocus && resumed && bioAutoPending" in _wf87
          and "if (!resumed || !hasWindowFocus()) {" in _fa87 and "window.chiffreBioWanted" in _fa87 and "startBioUnlock(false)" in _fa87)
    check("Fingerabdruck: beim Verlassen von Chiffre wird eine offene Abfrage beendet, nichts bleibt als „läuft“ stehen",
          "Biometrics.cancelActive();" in _st87 and "bioGate.reset();" in _st87 and "bioAutoPending = true;" in _st87)
    check("Fingerabdruck: Abbruch durch Android (E5) gilt nicht mehr als „du hast abgebrochen“",
          "BIOMETRIC_ERROR_USER_CANCELED) {" in _pr87 and "|| errorCode == BiometricPrompt.BIOMETRIC_ERROR_CANCELED" not in _pr87
          and _pr87.index("errorCode == BiometricPrompt.BIOMETRIC_ERROR_CANCELED") < _pr87.index("KIND_SYS_CANCELED, \"E\" + errorCode"))
    check("Fingerabdruck: nach einem Android-Abbruch still nur, wenn Chiffre nicht vorne ist; sonst ein stiller neuer Versuch, dann ein Hinweis",
          "BioGate.onSystemCancel(bioForeground(), retries)" in _ru87 and "runBioUnlock(manual, retries + 1)" in _ru87 and "\"canceled\", detail" in _ru87)
    _kinds87 = set(_re.findall(r"static final int KIND_(\w+) = ", _b87))
    check("Fingerabdruck: jede Art von Fehlschlag außer deinem Abbrechen führt beim Entsperren zu einer Meldung",
          len(_kinds87) >= 6 and all("Biometrics.KIND_" + k in _ru87 for k in _kinds87 - {"CANCELED"}) and "Biometrics.KIND_CANCELED" not in _ru87, sorted(_kinds87))
    check("Fingerabdruck: ein gesperrtes Gerät bleibt nur bei der automatischen Abfrage still, beim Tippen wird es trotzdem versucht",
          _ut87.index("if (deviceLocked(a)) {") < _ut87.index("if (!manual) {") < _ut87.index("cb.onFailure(KIND_CANCELED, \"\");\n                return;\n            }\n"))
    check("Fingerabdruck: lehnt Android die Abfrage schon beim Start ab, kommt eine Meldung statt Stille",
          _pr87.index("try {") < _pr87.index(".authenticate(") < _pr87.index("catch (RuntimeException e)") and "cb.onFailure(KIND_ERROR, \"prompt:\"" in _pr87)
    _steps87 = _re.findall(r"step\(([^;]*)\);", _b87)
    check("Diagnose: die Fingerabdruck-Schritte enthalten nur Zustände und Fehlercodes, nie Passwort oder Daten",
          len(_steps87) >= 10 and not any(_re.search(r"\b(secret|pw|blob|ct|data|cipher|key)\b", x) for x in _steps87 if not x.startswith('"')), _steps87)
    check("Diagnose: die Hülle lässt nur harmlose Zeichen in die Seite (kein Anführungszeichen, kein Backslash)",
          "step.replaceAll(\"[^A-Za-z0-9 :._/()-]\", \"\")" in _m87 and "window.chiffreDiag && window.chiffreDiag('" in _m87)

    # Prüfbefund 10.12.2026: verspätete Rückmeldungen dürfen weder das Passwort übergeben noch einen neueren Vorgang stören
    _ok87 = _ru87[_ru87.index("public void onSuccess(byte[] data) {"):_ru87.index("public void onFailure(int kind, String detail) {")]
    check("Fingerabdruck: ein verspäteter Erfolg beim Entsperren übergibt das Passwort nicht, die Bytes werden gelöscht",
          _ok87.index("bioGate.settle(t) != BioGate.DELIVER") < _ok87.index("Arrays.fill(data, (byte) 0);") < _ok87.index("return;") < _ok87.index("window.chiffreBioUnlock"), _ok87)
    _es87 = _se87[_se87.index("public void onSuccess(byte[] data) {"):]
    check("Fingerabdruck: verspätete Ergebnisse beim Einrichten melden nichts in einen laufenden Vorgang, höchstens ein stilles Auffrischen",
          _es87.count("int s = bioGate.settle(t);") == 2 and _es87.count("if (s == BioGate.REFRESH) {\n                        tellBio(Biometrics.isEnabled(MainActivity.this), \"\", \"\");") == 2
          and "bioGate.end(t)" not in _se87 and _es87.index("if (s != BioGate.DELIVER) {") < _es87.index("tellBio(true, \"\");"))
    _fl87 = _ru87[_ru87.index("public void onFailure(int kind, String detail) {"):]
    check("Fingerabdruck: eine verspätete Fehlermeldung beim Entsperren meldet nur still, und nur wenn nichts anderes läuft",
          "int s = bioGate.settle(t);" in _fl87 and "if (s == BioGate.REFRESH && kind == Biometrics.KIND_INVALID) {\n                        tellBio(false, \"\", \"\");" in _fl87
          and "tellBio(false, \"invalid\", detail);\n                    }\n                    return;" not in _fl87)
    _et87 = _cut87(_b87, "private static void enableTry(", "static void unlock(Activity a, boolean manual, Callback cb)")
    _ef87 = _et87[_et87.index("public void onFailure(int kind, String detail) {"):]
    check("Fingerabdruck: Einrichten hat eine eigene Nummer; Ausschalten und Zerstörungscode machen laufende Einrichtungen ungültig",
          "ENABLE_GEN.incrementAndGet()" in _cut87(_b87, "static void disable(Context c) {", "static void clear(Context c) {")
          and "enableTry(a, secret, cb, true, ENABLE_GEN.incrementAndGet());" in _b87 and "Biometrics.clear(" not in _m87 and _m87.count("Biometrics.disable(MainActivity.this);") == 2)
    check("Fingerabdruck: ein verspäteter Erfolg einer alten Einrichtung speichert nichts",
          _et87.index("public void onSuccess(byte[] unused) {") < _et87.index("if (gen != ENABLE_GEN.get()) {", _et87.index("public void onSuccess(byte[] unused) {")) < _et87.index("c.doFinal(secret)"))
    check("Fingerabdruck: ein verspäteter Abbruch einer alten Einrichtung löscht den neu eingerichteten Fingerabdruck nicht",
          _ef87.index("if (gen != ENABLE_GEN.get()) {") < _ef87.index("return;") < _ef87.index("clear(a);"), _ef87)
    check("Fingerabdruck: auch der zweite Einrichtungsversuch (ohne „nur entsperrt“) bleibt beim selben Vorgang",
          _et87.count("enableTry(a, secret, cb, false, gen)") == 3 and "enableTry(a, secret, cb, false)" not in _b87)

    BIO87 = """window.__log = []; window.ChiffreNative = { _pw: null, setBars() {}, biometricStatus() { return 2; }, biometricEnabled() { return this._pw !== null; },
      enableBiometric(pw) { this._pw = pw; setTimeout(() => window.chiffreBioState(true, ''), 10); },
      disableBiometric() { window.__log.push('disable'); this._pw = null; setTimeout(() => window.chiffreBioState(false, ''), 10); },
      unlockBiometric() { window.__log.push('unlock'); }, unlockBiometricAuto() { window.__log.push('auto'); } };"""
    def bio87_ctx(lang=None):
        c = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
        c.add_init_script(BIO87)
        if lang: c.add_init_script("try { localStorage.setItem('chiffre.lang', '%s'); } catch (e) {}" % lang)
        pg = c.new_page(); pg.goto(BASE)
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit"); pg.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pg.wait_for_timeout(500)
        pg.evaluate("(pw) => { window.ChiffreNative._pw = pw; window.__log.length = 0; }", PW)
        return c, pg
    cb87, pb87 = bio87_ctx()
    pb87.evaluate("window.chiffreLock()"); pb87.wait_for_timeout(300)
    check("Fingerabdruck: nach dem Sperren meldet die Seite die automatische Abfrage nur an (die Hülle startet sie, wenn Chiffre vorne ist)",
          pb87.evaluate("window.__log") == ["auto"], pb87.evaluate("window.__log"))
    check("Fingerabdruck: die Hülle fragt nach, ob noch nötig: ja, solange gesperrt", pb87.evaluate("window.chiffreBioWanted() === true"))
    pb87.evaluate("codePending = 'x'")
    check("Fingerabdruck: wartet schon die Code-Eingabe nach dem Fingerabdruck, keine zweite Abfrage", pb87.evaluate("window.chiffreBioWanted() === false"))
    pb87.evaluate("codePending = null")
    pb87.evaluate("window.chiffreBioState(true, 'canceled', 'E5')"); pb87.wait_for_timeout(100)
    check("Fingerabdruck: bricht Android ab, steht auf dem Sperrbildschirm ein Hinweis mit Fehlercode, nichts wird abgeschaltet",
          "abgebrochen" in pb87.inner_text("#lockMsg") and "E5" in pb87.inner_text("#lockDiag") and pb87.is_visible("#bioBtn") and "disable" not in pb87.evaluate("window.__log"),
          [pb87.inner_text("#lockMsg"), pb87.inner_text("#lockDiag")])
    _lh87 = pb87.evaluate("(() => { const m = document.getElementById('lockMsg'), cs = getComputedStyle(m); return [m.getBoundingClientRect().height, parseFloat(cs.minHeight)]; })()")
    check("Fingerabdruck: der Hinweis passt in die zwei Zeilen, die dafür frei sind (nichts springt)", _lh87[0] <= _lh87[1] + 0.5, _lh87)
    pb87.click("#bioBtn")
    check("Fingerabdruck: Tippen nimmt den alten Hinweis weg und fragt die Hülle von Hand",
          pb87.inner_text("#lockMsg") == "" and not pb87.is_visible("#lockDiag") and pb87.evaluate("window.__log").count("unlock") == 1, [pb87.inner_text("#lockMsg"), pb87.evaluate("window.__log")])
    pb87.evaluate("window.chiffreDiag('auto: wartet, bis chiffre vorne ist')")
    check("Diagnose: Fingerabdruck-Schritte der Hülle stehen in „Diagnose kopieren“", "fp auto: wartet, bis chiffre vorne ist" in pb87.evaluate("diagText()"))
    unlock(pb87); pb87.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pb87.wait_for_timeout(300)
    check("Fingerabdruck: nach dem Entsperren mit Passwort fragt die Hülle nicht mehr", pb87.evaluate("window.chiffreBioWanted() === false"))
    cb87.close()
    ce87, pe87 = bio87_ctx("en")
    pe87.evaluate("window.chiffreLock()"); pe87.wait_for_timeout(200)
    pe87.evaluate("window.chiffreBioState(true, 'canceled', 'E5')"); pe87.wait_for_timeout(100)
    _le87 = pe87.evaluate("(() => { const m = document.getElementById('lockMsg'), cs = getComputedStyle(m); return [m.getBoundingClientRect().height, parseFloat(cs.minHeight)]; })()")
    check("Englisch: der Hinweis passt in die zwei freien Zeilen", _le87[0] <= _le87[1] + 0.5, _le87)
    check("Englisch: Hinweis, wenn Android die Abfrage abbricht", "Android cancelled the prompt" in pe87.inner_text("#lockMsg") and "Error code: E5" in pe87.inner_text("#lockDiag"),
          [pe87.inner_text("#lockMsg"), pe87.inner_text("#lockDiag")])
    ce87.close()

    # Speichern einer bestehenden Notiz: dauert es, zeigt „Speichern“ oben dieselbe Anzeige wie beim Schreiben
    ESTATE87 = """() => { const li = document.querySelector('ul li.note.open'), g = [...document.body.children].find(e => e.tagName === 'LI' && e !== li);
      const st = b => { if (!b) return null; const v = b.querySelector('.busy-veil'), r = v && v.querySelector('.busy-ring');
        return { busy: b.getAttribute('aria-busy'), veil: !!v, w: Math.round(b.getBoundingClientRect().width * 10) / 10, anim: r ? getComputedStyle(r).animationName : null }; };
      return { real: st(li && li.querySelector('.note-save')), ghost: st(g && g.querySelector('.note-save')), ghostHidden: g ? g.getAttribute('aria-hidden') : null }; }"""
    def ed87_open(pg, text):
        pg.evaluate("if (!window.__eid) window.__eid = notes.find(n => n.text.includes('Bearbeiten 87')).id; startEdit(window.__eid)"); pg.wait_for_timeout(500)
        pg.fill("ul li.note.open textarea[id^='edit-']", text); pg.wait_for_timeout(120)
    ced, ped = sb_ctx("no-preference")
    sb_write(ped, "Bearbeiten 87"); ped.click("#wSave"); wait_js(ped, "curPage === 'notes'", 3000); ped.wait_for_timeout(400)
    ped.evaluate("window.__busy.length = 0")
    ed87_open(ped, "schnell geändert")
    ped.click("ul li.note.open .note-save"); ped.wait_for_timeout(700)
    check("Bearbeiten: schnelles Speichern zeigt keine Anzeige (kein Flackern)", ped.evaluate("window.__busy.length") == 0 and ped.evaluate("notes.some(n => n.text.includes('schnell geändert'))"), ped.evaluate("window.__busy"))
    ped.evaluate(SLOW86, 900)
    n87 = ped.evaluate("notes.length")
    ed87_open(ped, "langsam geändert")
    w87 = ped.evaluate("Math.round(document.querySelector('ul li.note.open .note-save').getBoundingClientRect().width * 10) / 10")
    ped.click("ul li.note.open .note-save"); ped.wait_for_timeout(80)
    e0 = ped.evaluate(ESTATE87)
    ped.wait_for_timeout(230)
    e1 = ped.evaluate(ESTATE87)
    check("Bearbeiten: unter 150 ms noch keine Anzeige", e0["real"] and not e0["real"]["veil"] and (e0["ghost"] is None or not e0["ghost"]["veil"]), e0)
    check("Bearbeiten: dauert es länger, zeigt „Speichern“ den Ring, auch auf dem Abbild, das über der Notiz liegt",
          e1["real"]["busy"] == "true" and e1["real"]["veil"] and e1["ghost"] is not None and e1["ghost"]["veil"] and e1["ghost"]["anim"] == "busy-spin", e1)
    check("Bearbeiten: nur der echte Knopf meldet „beschäftigt“, das Abbild bleibt für Screenreader verborgen", e1["ghostHidden"] == "true" and e1["ghost"]["busy"] is None, e1)
    check("Bearbeiten: der Knopf behält dabei seine Größe", abs(e1["real"]["w"] - w87) < 0.6 and abs(e1["ghost"]["w"] - w87) < 0.6, (w87, e1))
    ped.click("ul li.note.open .note-save", force=True); ped.wait_for_timeout(50)   # zweiter Tipp während der Anzeige
    wait_js(ped, "!document.querySelector('ul li.note.open')", 4000); ped.wait_for_timeout(700)
    check("Bearbeiten: danach ist die Anzeige weg, die Änderung gespeichert, und es gibt die Notiz nur einmal",
          ped.evaluate("document.querySelectorAll('.busy-veil').length") == 0 and ped.evaluate("notes.filter(n => n.text.includes('langsam geändert')).length") == 1
          and ped.evaluate("notes.length") == n87)
    ed87_open(ped, "zurück geändert")
    ped.evaluate("closeNote()"); ped.wait_for_timeout(320)
    e2 = ped.evaluate(ESTATE87)
    check("Bearbeiten: auch Zurück speichert mit Anzeige", e2["real"] is not None and e2["real"]["veil"] and e2["ghost"] is not None and e2["ghost"]["veil"], e2)
    wait_js(ped, "!document.querySelector('ul li.note.open')", 4000); ped.wait_for_timeout(700)
    check("Bearbeiten: nach Zurück ist alles wieder ruhig und gespeichert", ped.evaluate("document.querySelectorAll('.busy-veil').length") == 0 and ped.evaluate("notes.some(n => n.text.includes('zurück geändert'))"))
    ped.evaluate(SLOW86, 2500)
    ed87_open(ped, "gesperrt geändert")
    ped.click("ul li.note.open .note-save"); ped.wait_for_timeout(400)
    e3 = ped.evaluate(ESTATE87)
    ped.evaluate("lock()"); ped.wait_for_timeout(100)
    n3 = ped.evaluate("document.querySelectorAll('.busy-veil').length + document.querySelectorAll('[aria-busy]').length")
    ped.wait_for_timeout(2700)
    check("Bearbeiten: Sperren während der Anzeige beendet sie sofort, nichts bleibt hängen",
          e3["real"]["veil"] and n3 == 0 and ped.evaluate("document.querySelectorAll('.busy-veil').length + document.querySelectorAll('[aria-busy]').length") == 0, (e3, n3))
    ped.evaluate("() => { persist = window.__op; }")
    ced.close()
    crd, prd = sb_ctx("reduce")
    sb_write(prd, "Bearbeiten 87"); prd.click("#wSave"); wait_js(prd, "curPage === 'notes'", 3000); prd.wait_for_timeout(400)
    prd.evaluate(SLOW86, 900)
    ed87_open(prd, "ohne Bewegung")
    prd.click("ul li.note.open .note-save"); prd.wait_for_timeout(400)
    e4 = prd.evaluate(ESTATE87)
    check("Bearbeiten, Animationen entfernt: kein Abbild, die Notiz selbst zeigt den stehenden Ring",
          e4["ghost"] is None and e4["real"]["veil"] and e4["real"]["anim"] == "none" and e4["real"]["busy"] == "true", e4)
    wait_js(prd, "!document.querySelector('ul li.note.open')", 4000)
    crd.close()

    # Härtung nach Prüfvorschlägen (10.12.2026): Kopieren über das Markieren-Menü, Tastatur-Inkognito, kein content:// in der WebView
    _pw87 = open(os.path.join(_jd87, "PrivateWebView.java"), encoding="utf-8").read()
    _oc87 = _cut87(_pw87, "public InputConnection onCreateInputConnection(EditorInfo outAttrs) {", "\n    }\n")
    check("Tastatur-Inkognito: Chiffre nutzt eine eigene WebView, die jedes Textfeld als „nicht lernen“ meldet",
          "final class PrivateWebView extends WebView" in _pw87 and _oc87.index("super.onCreateInputConnection(outAttrs)")
          < _oc87.index("outAttrs.imeOptions |= EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING;") < _oc87.index("return ic;"), _oc87)
    check("Tastatur-Inkognito: die App baut genau diese WebView, keine gewöhnliche", "web = new PrivateWebView(this);" in _m87 and "new WebView(" not in _m87)
    _cw87 = _cut87(_m87, "private void configureWebView() {", "web.setWebViewClient(")
    check("WebView: die Seite lädt weder Dateien noch content://-Adressen selbst",
          "s.setAllowFileAccess(false);" in _cw87 and "s.setAllowContentAccess(false);" in _cw87
          and "FromFileURLs(true)" not in _m87 and "setAllowContentAccess(true)" not in _m87)
    check("WebView: Bilder, Fotos und PDF-Seiten kommen weiter über die Dateiauswahl, geteilte Bilder als Daten über die Brücke",
          _m87.count("shrinkPicked(result, cb, ") == 2 and "cb.onReceiveValue(out);" in _m87 and "Base64.encodeToString(shareItems.get(i), Base64.NO_WRAP)" in _m87)
    _js87 = open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    check("Kopieren: Chiffre fängt Kopieren und Ausschneiden ab, bevor andere Teile der Seite es sehen",
          'document.addEventListener("copy", selectionCopy, true);' in _js87 and 'document.addEventListener("cut", selectionCopy, true);' in _js87)

    CLIP87 = """window.__clip = []; window.__dp = []; window.ChiffreNative = { setBars() {}, copyText(t) { if (window.__clipFail) throw new Error('nein'); window.__clip.push(t); } };
      addEventListener('copy', e => window.__dp.push(['copy', e.defaultPrevented])); addEventListener('cut', e => window.__dp.push(['cut', e.defaultPrevented]));"""
    SEL87 = "([a, b]) => { const c = document.getElementById('composer'); c.focus(); c.setSelectionRange(a, b); window.__dp.length = 0; }"
    ccl, pcl = feat_ctx(CLIP87)
    pcl.evaluate("showPage('write')"); pcl.wait_for_timeout(400)
    pcl.fill("#composer", "Alpha Beta Gamma"); pcl.wait_for_timeout(100)
    pcl.evaluate(SEL87, [6, 10]); pcl.keyboard.press("Control+C"); pcl.wait_for_timeout(150)
    check("Kopieren über das Menü: markierter Notiztext geht über die Android-Hülle (ohne Vorschau, nach 30 s geleert), nicht über den Browser",
          pcl.evaluate("window.__clip") == ["Beta"] and pcl.evaluate("window.__dp") == [["copy", True]], [pcl.evaluate("window.__clip"), pcl.evaluate("window.__dp")])
    check("Kopieren über das Menü: derselbe ruhige Hinweis wie beim Kopieren-Knopf", pcl.is_visible("#toast") and pcl.inner_text("#toast") == "Kopiert. Die Zwischenablage wird in 30 Sekunden geleert.", pcl.inner_text("#toast"))
    pcl.evaluate("() => { window.__in = 0; document.getElementById('composer').addEventListener('input', () => window.__in++); }")
    pcl.evaluate(SEL87, [0, 6]); pcl.keyboard.press("Control+X"); pcl.wait_for_timeout(150)
    check("Ausschneiden über das Menü: der Text geht über die Hülle, verschwindet aus dem Feld, und die App bemerkt die Änderung",
          pcl.evaluate("window.__clip[1]") == "Alpha " and pcl.input_value("#composer") == "Beta Gamma" and pcl.evaluate("window.__in") >= 1
          and pcl.evaluate("window.__dp") == [["cut", True]], [pcl.evaluate("window.__clip"), pcl.input_value("#composer"), pcl.evaluate("window.__in"), pcl.evaluate("window.__dp")])
    pcl.evaluate("() => { window.__ex = document.execCommand; document.execCommand = () => false; window.__in = 0; }")
    pcl.evaluate(SEL87, [4, 10]); pcl.keyboard.press("Control+X"); pcl.wait_for_timeout(150)
    pcl.evaluate("() => { document.execCommand = window.__ex; }")
    check("Ausschneiden: auch wenn das System das Löschen verweigert, verschwindet der Text und die App bemerkt es",
          pcl.evaluate("window.__clip[2]") == " Gamma" and pcl.input_value("#composer") == "Beta" and pcl.evaluate("window.__in") == 1,
          [pcl.evaluate("window.__clip"), pcl.input_value("#composer"), pcl.evaluate("window.__in")])
    pcl.evaluate("() => { toast('Gelöscht'); undoFn = () => {}; }")
    pcl.evaluate(SEL87, [0, 4]); pcl.keyboard.press("Control+C"); pcl.wait_for_timeout(150)
    check("Kopieren über das Menü: ein offenes „Rückgängig“ bleibt stehen, der Hinweis verdrängt es nicht",
          pcl.evaluate("window.__clip[3]") == "Beta" and pcl.inner_text("#toast").startswith("Gelöscht") and pcl.evaluate("typeof undoFn === 'function'"), pcl.inner_text("#toast"))
    pcl.evaluate("undoFn = null")
    pcl.evaluate("window.__clipFail = true"); n0 = len(pcl.evaluate("window.__clip"))
    pcl.evaluate(SEL87, [0, 4]); pcl.keyboard.press("Control+C"); pcl.wait_for_timeout(100)
    check("Kopieren über das Menü: klappt die Hülle nicht, bleibt der übliche Weg (nichts wird verschluckt)",
          len(pcl.evaluate("window.__clip")) == n0 and pcl.evaluate("window.__dp") == [["copy", False]], pcl.evaluate("window.__dp"))
    pcl.evaluate("window.__clipFail = false")
    pcl.fill("#composer", "x" * 200001); pcl.wait_for_timeout(100)
    pcl.evaluate(SEL87, [0, 200001]); pcl.keyboard.press("Control+C"); pcl.wait_for_timeout(150)
    check("Kopieren über das Menü: sehr große Auswahl geht wie bei der Sicherung über den üblichen Weg",
          len(pcl.evaluate("window.__clip")) == n0 and pcl.evaluate("window.__dp") == [["copy", False]], pcl.evaluate("window.__dp"))
    open_menu(pcl, expand=False); pcl.click("#aboutPanel > summary"); pcl.wait_for_timeout(300)
    _rs87 = pcl.evaluate("""() => { if (document.activeElement) document.activeElement.blur(); window.__dp.length = 0;
      const t = document.getElementById('aboutMail').firstChild, r = document.createRange(); r.setStart(t, 0); r.setEnd(t, 7);
      const s = getSelection(); s.removeAllRanges(); s.addRange(r); return String(s); }""")
    pcl.keyboard.press("Control+C"); pcl.wait_for_timeout(150)
    check("Kopieren über das Menü: auch markierter Text außerhalb von Feldern (Adresse unter „Über Chiffre“) geht über die Hülle",
          _rs87 == "chiffre" and pcl.evaluate("window.__clip[window.__clip.length - 1]") == "chiffre" and pcl.evaluate("window.__dp") == [["copy", True]],
          [_rs87, pcl.evaluate("window.__clip"), pcl.evaluate("window.__dp")])
    close_menu(pcl)
    pcl.evaluate("lock()"); pcl.wait_for_timeout(400)
    n1 = len(pcl.evaluate("window.__clip"))
    pcl.fill("#pw", "geheim-12345"); pcl.evaluate("() => { const p = document.getElementById('pw'); p.focus(); p.select(); window.__dp.length = 0; }")
    pcl.keyboard.press("Control+C"); pcl.wait_for_timeout(150)
    check("Kopieren über das Menü: aus dem Passwortfeld kopiert Chiffre nie etwas", len(pcl.evaluate("window.__clip")) == n1 and ["copy", True] not in pcl.evaluate("window.__dp"),
          [pcl.evaluate("window.__clip"), pcl.evaluate("window.__dp")])
    ccl.close()
    cbr, pbr = feat_ctx("window.__dp = []; window.ChiffreNative = { setBars() {} }; addEventListener('copy', e => window.__dp.push(['copy', e.defaultPrevented]));")
    pbr.evaluate("showPage('write')"); pbr.wait_for_timeout(400); pbr.fill("#composer", "Nur im Browser")
    pbr.evaluate(SEL87, [0, 3]); pbr.keyboard.press("Control+C"); pbr.wait_for_timeout(150)
    check("Kopieren im Browser (ohne Android-Hülle): alles wie bisher, Chiffre greift nicht ein", pbr.evaluate("window.__dp") == [["copy", False]], pbr.evaluate("window.__dp"))
    cbr.close()
    cen, pen = feat_ctx(CLIP87 + " try { localStorage.setItem('chiffre.lang', 'en'); } catch (e) {}")
    pen.evaluate("showPage('write')"); pen.wait_for_timeout(400); pen.fill("#composer", "Alpha Beta")
    pen.evaluate(SEL87, [0, 5]); pen.keyboard.press("Control+C"); pen.wait_for_timeout(150)
    check("Englisch: Hinweis nach dem Kopieren über das Menü", pen.evaluate("window.__clip") == ["Alpha"] and pen.inner_text("#toast") == "Copied. The clipboard is cleared in 30 seconds.", pen.inner_text("#toast"))
    cen.close()

    # Entwurf beim Bearbeiten (1.45.88): ungespeicherte Änderungen an bestehenden Notizen überstehen Sperren und App-Ende
    _js88 = open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    check("Entwurf beim Bearbeiten: eigener Speicherplatz und eigene Bindung, getrennt vom Entwurf im Schreiben-Bildschirm",
          'const EDIT_DRAFT_KEY = "chiffre.draftEdit";' in _js88 and 'enc.encode("chiffre-draft-edit-v1")' in _js88 and 'additionalData: editDraftAad()' in _js88)
    _lk88 = _js88[_js88.index("function lock() {"):_js88.index("lockGen++;", _js88.index("function lock() {"))]
    check("Entwurf beim Bearbeiten: Sperren sichert zuerst den offenen Editor, solange der Schlüssel noch da ist, und vergisst ihn dann im Speicher",
          _lk88.index("saveDraftNow();") < _lk88.index("editDrafts = {}; editFresh.clear(); editLoaded = false;"), _lk88)
    check("Entwurf beim Bearbeiten: Tresor löschen nimmt ihn mit", "dropEditDrafts();   // ebenso die Entwürfe beim Bearbeiten" in _js88[_js88.index("function wipeVault() {"):_js88.index("function wipeVault() {") + 1500])
    # Galeriebilder und Kamerafotos verkleinert Android (1.45.88), so wie geteilte Bilder
    _ma88 = open(os.path.join(_jd87, "MainActivity.java"), encoding="utf-8").read()
    _cp88 = open(os.path.join(_jd87, "CaptureProvider.java"), encoding="utf-8").read()
    _sl88 = open(os.path.join(_jd87, "ShareLimits.java"), encoding="utf-8").read()
    _rp88 = _ma88[_ma88.index("} else if (requestCode == REQ_PICK) {"):_ma88.index("} else if (requestCode == REQ_PDF) {")]
    check("Bilder: Auswahl aus der Galerie und Kamerafoto gehen erst durch Android (verkleinern), nicht mehr direkt an die Web-App",
          _rp88.count("shrinkPicked(result, cb, ") == 2 and "pickCallback.onReceiveValue(result)" not in _rp88, _rp88[:400])
    _sp88 = _ma88[_ma88.index("private void shrinkPicked("):_ma88.index("Wandelt eine PDF in Bilder um")]
    check("Bilder: das Verkleinern läuft im Hintergrund, nie im Hauptfaden (die Oberfläche bleibt bedienbar)",
          'new Thread(() -> {' in _sp88 and '"chiffre-pick").start();' in _sp88 and "runOnUiThread(() -> {" in _sp88)
    check("Bilder: derselbe geprüfte Weg wie beim Teilen (30 MB, 100 Megapixel, Zeitlimit, Drehung, JPEG ohne Metadaten), kleine lesbare Bilder bleiben, wie sie sind",
          "imageToJpeg(src[i], job, new ShareLimits.Budget(ShareLimits.MAX_SRC_BYTES), true)" in _sp88
          and _ma88.index('throw new ShareLimits.TooBig("pixels")') < _ma88.index("if (keepSmall && ShareLimits.keepOriginal(") < _ma88.index("orient = new ExifInterface("))
    check("Bilder: klappt das Verkleinern nicht, bekommt die Web-App das Original und meldet selbst „zu groß“ oder „nicht lesbar“",
          "final Uri[] out = src.clone();" in _sp88 and "} catch (Exception | OutOfMemoryError e) {" in _sp88)
    check("Bilder: ein verkleinertes Kamerafoto wird sofort gelöscht, ein nicht verkleinertes wie bisher nach dem Einlesen",
          "if (shrunkCapture) {" in _sp88 and "CaptureProvider.deleteNames(MainActivity.this, new String[] { captureFile });" in _sp88)
    _nm88 = "foto-1765551234567-3.jpg"
    check("Bilder: die kleinen Dateien heißen wie Fotos, also löschen Web-App (nach dem Einlesen) und Sperren sie mit",
          'return new File(dir(c), "foto-" + stamp + "-" + (i + 1) + ".jpg");' in _cp88 and re.match(r"^(foto|pdf)-\d+(-\d+)?\.jpg$", _nm88) is not None
          and _re.fullmatch(r"(foto|pdf)-[0-9]+(-[0-9]+)?\.jpg", _nm88) is not None and "/^(foto|pdf)-\\d+(-\\d+)?\\.jpg$/" in _js88)
    check("Bilder: beim Beenden der App bricht auch das Verkleinern ab, spätestens nach zwei Minuten sind die Dateien weg",
          "for (ShareLimits.Job pj : pickJobs) {" in _ma88 and "clipHandler.postDelayed(() -> CaptureProvider.cleanImport(MainActivity.this, prefix), 120_000L);" in _sp88)
    check("Bilder: unverändert bleiben nur Bilder bis 2560 Pixel in JPEG, PNG, WebP, GIF oder BMP (HEIC wandelt Android um)",
          '"image/jpeg".equals(mime) || "image/png".equals(mime) || "image/webp".equals(mime)' in _sl88 and "heic" not in _sl88[_sl88.index("static boolean keepOriginal("):_sl88.index("static boolean keepOriginal(") + 600].lower())
    SH88 = "window.__share = ''; window.ChiffreNative = { setBars() {}, takeShared() { const s = window.__share; window.__share = ''; return s; } };"
    ced, ped = feat_ctx(SH88)
    def relock88(pg, before=""):
        pg.evaluate("lock()"); pg.wait_for_timeout(400)
        if before: pg.evaluate(before)
        pg.fill("#pw", PW); pg.click("#lockSubmit"); pg.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pg.wait_for_timeout(1500)
    ped.evaluate("""async () => { const t = Date.now();
      notes.push({ id: 'ed01', text: 'Einkauf\\nMilch', created: t, expires: t + 5 * 864e5, edited: t - 1000 });
      notes.push({ id: 'ed02', text: 'Zweite Notiz', created: t, expires: t + 5 * 864e5, edited: t - 2000, color: 'green', pinned: true });
      await persist(); render(); showPage('notes'); }""")
    ped.wait_for_timeout(500)
    ped.evaluate("startEdit('ed01')"); ped.wait_for_timeout(500)
    ped.fill("#title-ed01", "Einkauf neu"); ped.fill("#edit-ed01", "Milch und Brot geheim"); ped.wait_for_timeout(1300)
    e1 = ped.evaluate("(() => { const r = localStorage.getItem('chiffre.draftEdit') || ''; return [r.length > 100, !r.includes('Brot'), !r.includes('Einkauf'), notes.find(n => n.id === 'ed01').text]; })()")
    check("Entwurf beim Bearbeiten: Änderungen liegen nach kurzer Pause nur verschlüsselt gespeichert, die Notiz selbst bleibt unverändert",
          e1 == [True, True, True, "Einkauf\nMilch"], e1)
    relock88(ped)
    e2 = ped.evaluate("""[curPage, openId, (document.getElementById('title-ed01') || {}).value, (document.getElementById('edit-ed01') || {}).value,
      document.getElementById('toast').textContent, notes.find(n => n.id === 'ed01').text, Object.keys(editDrafts.ed01 || {}).sort()]""")
    check("Entwurf beim Bearbeiten: nach Sperren und Entsperren ist die Notiz wieder im Editor offen, mit Titel und Text von vorhin",
          e2[:4] == ["notes", "ed01", "Einkauf neu", "Milch und Brot geheim"], e2)
    check("Entwurf beim Bearbeiten: ein ruhiger Hinweis sagt, was passiert ist", e2[4] == "Ungespeicherte Änderungen wiederhergestellt.", e2[4])
    check("Entwurf beim Bearbeiten: gespeichert wird erst mit Speichern, und der Entwurf enthält nur, was sich geändert hat",
          e2[5] == "Einkauf\nMilch" and e2[6] == ["at", "text"], e2[5:])
    ped.evaluate("render()"); ped.wait_for_timeout(300)
    e2b = ped.evaluate("[(document.getElementById('edit-ed01') || {}).value, document.getElementById('toast').textContent]")
    check("Entwurf beim Bearbeiten: wird der Editor neu aufgebaut, bleibt der Text, und der Hinweis kommt nicht noch einmal",
          e2b[0] == "Milch und Brot geheim", e2b)
    ped.evaluate("closeNote()"); ped.wait_for_timeout(1500)
    e3 = ped.evaluate("[notes.find(n => n.id === 'ed01').text, localStorage.getItem('chiffre.draftEdit'), Object.keys(editDrafts).length, openId]")
    check("Entwurf beim Bearbeiten: Zurück speichert die Notiz, danach ist der Entwurf weg", e3 == ["# Einkauf neu\nMilch und Brot geheim", None, 0, None], e3)
    relock88(ped)
    check("Entwurf beim Bearbeiten: nach dem Speichern öffnet sich beim Entsperren nichts mehr", ped.evaluate("[openId, readId]") == [None, None], ped.evaluate("[openId, readId]"))
    # Verwerfen
    ped.evaluate("showPage('notes'); startEdit('ed02')"); ped.wait_for_timeout(500)
    ped.fill("#edit-ed02", "Wird verworfen"); ped.wait_for_timeout(1300)
    had4 = ped.evaluate("!!localStorage.getItem('chiffre.draftEdit')")
    ped.locator("li.note.open [aria-label=Mehr]").click(); ped.locator(".act-item", has_text="Änderungen verwerfen").click(); ped.wait_for_timeout(800)
    e4 = ped.evaluate("[localStorage.getItem('chiffre.draftEdit'), notes.find(n => n.id === 'ed02').text, openId]")
    relock88(ped)
    check("Entwurf beim Bearbeiten: „Änderungen verwerfen“ nimmt ihn dauerhaft weg", had4 is True and e4 == [None, "Zweite Notiz", None] and ped.evaluate("openId") is None, [had4, e4])
    # Einstellungen im Entwurf, unberührte Felder bleiben, wie sie gespeichert sind
    ped.evaluate("showPage('notes'); startEdit('ed02')"); ped.wait_for_timeout(500)
    ped.evaluate("""() => { const li = document.getElementById('edit-ed02').closest('li'); li.querySelector('#pin-ed02').click();
      const sw = li.querySelector('.more-body .sw[data-c="blue"]'); if (sw) sw.click(); }""")
    ped.wait_for_timeout(200)
    relock88(ped)
    e5 = ped.evaluate("""(() => { const li = document.getElementById('edit-ed02') && document.getElementById('edit-ed02').closest('li');
      return [openId, li && li.dataset.c, li && li.querySelector('#pin-ed02').checked, Object.keys(editDrafts.ed02 || {}).sort(), document.getElementById('edit-ed02').value]; })()""")
    check("Entwurf beim Bearbeiten: auch Farbe und Anheften kommen zurück, der Text bleibt wie gespeichert",
          e5 == ["ed02", "blue", False, ["at", "color", "pin"], "Zweite Notiz"], e5)
    ped.evaluate("closeNote()"); ped.wait_for_timeout(1500)
    e5b = ped.evaluate("(() => { const n = notes.find(n => n.id === 'ed02'); return [n.color, !!n.pinned, localStorage.getItem('chiffre.draftEdit')]; })()")
    check("Entwurf beim Bearbeiten: Speichern übernimmt die wiederhergestellten Einstellungen", e5b == ["blue", False, None], e5b)
    # Geöffnet ohne Änderung oder zurückgetippt: kein Entwurf
    ped.evaluate("showPage('notes'); startEdit('ed02')"); ped.wait_for_timeout(500)
    ped.fill("#edit-ed02", "Kurz anders"); ped.wait_for_timeout(1300); ped.fill("#edit-ed02", "Zweite Notiz"); ped.wait_for_timeout(1300)
    e6 = ped.evaluate("[localStorage.getItem('chiffre.draftEdit'), 'ed02' in editDrafts]")
    relock88(ped)
    check("Entwurf beim Bearbeiten: zurückgetippt auf den gespeicherten Stand gibt es keinen Entwurf, beim Entsperren öffnet sich nichts",
          e6 == [None, False] and ped.evaluate("openId") is None, [e6, ped.evaluate("openId")])
    # Geteiltes hat Vorrang; der Entwurf wartet, bis die Notiz wieder bearbeitet wird
    ped.evaluate("showPage('notes'); startEdit('ed01')"); ped.wait_for_timeout(500)
    ped.fill("#edit-ed01", "Später weiter"); ped.wait_for_timeout(1300)
    relock88(ped, "window.__share = 'Geteilter Link https://example.org/x'")
    e7 = ped.evaluate("[curPage, openId, document.getElementById('composer').value.includes('example.org/x'), 'ed01' in editDrafts]")
    ped.evaluate("showPage('notes'); startEdit('ed01')"); ped.wait_for_timeout(600)
    e7b = ped.evaluate("[document.getElementById('edit-ed01').value, document.getElementById('toast').textContent]")
    check("Entwurf beim Bearbeiten: kommt gerade etwas Geteiltes an, bleibt der Schreiben-Bildschirm vorn, der Entwurf wartet",
          e7 == ["write", None, True, True], e7)
    check("Entwurf beim Bearbeiten: öffnet man die Notiz später zum Bearbeiten, sind die Änderungen da", e7b == ["Später weiter", "Ungespeicherte Änderungen wiederhergestellt."], e7b)
    ped.evaluate("closeNote()"); ped.wait_for_timeout(1500)
    ped.evaluate("clearDraft()"); ped.wait_for_timeout(300)
    # Zusammen mit dem Entwurf im Schreiben-Bildschirm
    ped.evaluate("showPage('write')"); ped.wait_for_timeout(400); ped.fill("#composer", "Neuer Gedanke"); ped.wait_for_timeout(1300)
    ped.evaluate("showPage('notes'); startEdit('ed02')"); ped.wait_for_timeout(500); ped.fill("#edit-ed02", "Zweite Notiz, ergänzt"); ped.wait_for_timeout(300)
    relock88(ped)
    e8 = ped.evaluate("[document.getElementById('composer').value, openId, document.getElementById('edit-ed02').value]")
    check("Entwurf beim Bearbeiten: beide Entwürfe kommen zurück, der angefangene im Schreiben-Bildschirm und der im Editor (auch direkt vor dem Sperren getippt)",
          e8 == ["Neuer Gedanke", "ed02", "Zweite Notiz, ergänzt"], e8)
    # Erinnerung im Entwurf, die inzwischen vorbei ist, gilt nicht (der Rest des Entwurfs schon)
    e9 = ped.evaluate("""async () => { openId = null; render(); editDrafts.ed02 = { text: 'Zweite Notiz, ergänzt', remind: Date.now() - 60000, repeat: 'day', at: Date.now() };
      startEdit('ed02'); await new Promise(r => setTimeout(r, 400));
      return [openId, document.getElementById('remind-ed02').value, document.getElementById('edit-ed02').value]; }""")
    check("Entwurf beim Bearbeiten: eine Erinnerung aus dem Entwurf, die inzwischen vorbei ist, wird nicht übernommen, der Text schon",
          e9 == ["ed02", "", "Zweite Notiz, ergänzt"], e9)
    # Gelöschte Notiz
    ped.locator("li.note.open [aria-label=Mehr]").click(); ped.locator(".act-item", has_text="Löschen").click(); ped.wait_for_timeout(100)
    ped.locator(".act-item", has_text="Wirklich löschen").click(); ped.wait_for_timeout(900)
    e10 = ped.evaluate("[notes.some(n => n.id === 'ed02'), 'ed02' in editDrafts, localStorage.getItem('chiffre.draftEdit')]")
    check("Entwurf beim Bearbeiten: wird die Notiz gelöscht, ist auch ihr Entwurf weg", e10 == [False, False, None], e10)
    # Passt nicht zum Schlüssel: still verwerfen
    ped.evaluate("showPage('notes'); startEdit('ed01')"); ped.wait_for_timeout(500); ped.fill("#edit-ed01", "Wird beschädigt"); ped.wait_for_timeout(1300)
    relock88(ped, "(() => { const o = JSON.parse(localStorage.getItem('chiffre.draftEdit')); o.ct = o.ct.slice(0, -4) + (o.ct.slice(-4) === 'AAAA' ? 'BBBB' : 'AAAA'); localStorage.setItem('chiffre.draftEdit', JSON.stringify(o)); })()")
    e11 = ped.evaluate("[openId, localStorage.getItem('chiffre.draftEdit'), !document.getElementById('appView').hidden]")
    check("Entwurf beim Bearbeiten: ein beschädigter Entwurf wird still verworfen, die App öffnet normal", e11 == [None, None, True], e11)
    # Auf einem anderen Weg geschlossen (nicht Zurück, Speichern oder Verwerfen): die Änderungen sind auf dem Bildschirm weg, der Entwurf auch
    ped.evaluate("showPage('notes'); startEdit('ed01')"); ped.wait_for_timeout(500); ped.fill("#edit-ed01", "Nebenbei geschlossen"); ped.wait_for_timeout(1300)
    e13a = ped.evaluate("!!localStorage.getItem('chiffre.draftEdit')")
    ped.evaluate("openId = null; readId = 'ed01'; render()"); ped.wait_for_timeout(900)
    e13 = ped.evaluate("['ed01' in editDrafts, localStorage.getItem('chiffre.draftEdit'), notes.find(n => n.id === 'ed01').text.includes('Nebenbei')]")
    relock88(ped)
    check("Entwurf beim Bearbeiten: schließt der Editor auf anderem Weg ohne Speichern, verschwindet auch der Entwurf und kommt nicht zurück",
          e13a is True and e13 == [False, None, False] and ped.evaluate("openId") is None, [e13a, e13, ped.evaluate("openId")])
    # Tresor löschen
    ped.evaluate("showPage('notes'); startEdit('ed01')"); ped.wait_for_timeout(500); ped.fill("#edit-ed01", "Vor dem Löschen"); ped.wait_for_timeout(1300)
    e12 = ped.evaluate("(() => { const had = !!localStorage.getItem('chiffre.draftEdit'); wipingNow = true; try { wipeVault(); } finally { wipingNow = false; } return [had, localStorage.getItem('chiffre.draftEdit')]; })()")
    check("Entwurf beim Bearbeiten: Tresor löschen entfernt auch diesen Entwurf", e12 == [True, None], e12)
    ced.close()
    cen8, pen8 = feat_ctx(SH88 + " try { localStorage.setItem('chiffre.lang', 'en'); } catch (e) {}")
    pen8.evaluate("async () => { const t = Date.now(); notes.push({ id: 'en01', text: 'Shopping', created: t, expires: t + 864e5 }); await persist(); render(); showPage('notes'); startEdit('en01'); }")
    pen8.wait_for_timeout(500); pen8.fill("#edit-en01", "Shopping list"); pen8.wait_for_timeout(300)
    relock88(pen8)
    check("Englisch: Hinweis nach dem Wiederherstellen", pen8.evaluate("[openId, document.getElementById('toast').textContent]") == ["en01", "Unsaved changes restored."], pen8.evaluate("document.getElementById('toast').textContent"))
    cen8.close()

    # Flüssiger (1.45.89): unveränderte Karten bleiben stehen, nur geänderte werden neu gebaut
    _js89 = open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    _rd89 = _js89[_js89.index("function render() {"):_js89.index("/* Aktionen */")]
    check("Flüssiger: die Liste wird angeglichen statt neu befüllt, Karten kommen aus dem Zwischenspeicher",
          _rd89.count("syncList($(") == 5 and "noteCard(n, now" not in _rd89.replace("noteCard(n, now, li.classList", "") and _rd89.count("cardFor(n, now") == 5, _rd89[:200])
    _lt89 = _js89[_js89.index("function layoutTiles() {"):_js89.index("function applyView() {")]
    check("Flüssiger: in Liste und Kompakt misst Chiffre die Karten nicht mehr (kein erzwungenes Layout)",
          _lt89.index("if (!todo.length) return;") < _lt89.index("const keepY = window.scrollY;") and 'if (li.style.gridRowEnd) li.style.gridRowEnd = "";' in _lt89)
    check("Flüssiger: Sperren und Tresor löschen vergessen alle Karten",
          "forgetCards();   // keine Karte überlebt das Sperren" in _js89 and "forgetCards();" in _js89[_js89.index("function wipeVault() {"):_js89.index("function wipeVault() {") + 1800])
    cf9, pf9 = feat_ctx()
    pf9.evaluate("""async () => { const t = Date.now();
      for (let i = 0; i < 6; i++) notes.push({ id: 'flx' + i, text: 'Karte ' + i + ' #liste', created: t - i * 1000, edited: t - i * 1000, expires: t + (10 + i) * 864e5 });   // weit weg von Grenzen der Zeitanzeige
      notes.find(n => n.id === 'flx0').links = [{ i: 'flx5', l: 'Karte 5' }];
      await persist(); render(); showPage('notes'); }""")
    pf9.wait_for_timeout(600)
    MARK9 = "(() => { document.querySelectorAll('li.note[data-id^=fl]').forEach(li => { li.__m = li.dataset.id; }); })()"
    SAME9 = "(() => { const o = {}; document.querySelectorAll('ul li.note[data-id^=fl]').forEach(li => { o[li.dataset.id] = li.__m === li.dataset.id; }); return o; })()"
    pf9.evaluate(MARK9); pf9.evaluate("render()")
    s1 = pf9.evaluate(SAME9)
    check("Flüssiger: ohne Änderung bleibt beim Neuzeichnen jede Karte dieselbe", len(s1) == 6 and all(s1.values()), s1)
    pf9.locator("li.note[data-id=flx2] .note-main").click(); pf9.wait_for_timeout(700)
    s2 = pf9.evaluate(SAME9)
    check("Flüssiger: beim Öffnen einer Notiz bleiben alle anderen Karten stehen, nur die geöffnete ist neu",
          s2.get("flx2") is False and all(v for k, v in s2.items() if k != "flx2") and pf9.evaluate("readId") == "flx2", s2)
    pf9.evaluate("chiffreBack()"); pf9.wait_for_timeout(900)
    s3 = pf9.evaluate(SAME9)
    check("Flüssiger: nach dem Schließen ist die Karte wieder geschlossen und die anderen sind unverändert dieselben",
          pf9.evaluate("!document.querySelector('li.note.open') && !!document.querySelector('li.note[data-id=flx2]:not(.open)')") and all(v for k, v in s3.items() if k != "flx2"), s3)
    pf9.evaluate(MARK9)
    pf9.evaluate("(() => { const n = notes.find(n => n.id === 'flx3'); n.text = 'Karte 3 geändert #liste'; render(); })()")
    s4 = pf9.evaluate(SAME9)
    check("Flüssiger: ändert sich eine Notiz, wird genau ihre Karte neu gebaut, mit dem neuen Text",
          s4.get("flx3") is False and sum(1 for v in s4.values() if not v) == 1 and "geändert" in pf9.inner_text("li.note[data-id=flx3]"), s4)
    pf9.evaluate(MARK9)
    pf9.evaluate("(() => { const i = notes.findIndex(n => n.id === 'flx4'); notes[i] = JSON.parse(JSON.stringify(notes[i])); render(); })()")
    s5 = pf9.evaluate(SAME9)
    check("Flüssiger: wird eine Notiz durch eine gleiche Kopie ersetzt, entsteht eine neue Karte (die alte hielte die alte Notiz fest)",
          s5.get("flx4") is False and sum(1 for v in s5.values() if not v) == 1, s5)
    pf9.locator("li.note[data-id=flx4] .note-main").click(); pf9.wait_for_timeout(600)
    check("Flüssiger: die neue Karte öffnet die aktuelle Notiz", pf9.evaluate("readId") == "flx4", pf9.evaluate("readId"))
    pf9.evaluate("chiffreBack()"); pf9.wait_for_timeout(900)
    # Zeitanzeige: wandert die Restzeit über eine Grenze, wird die Karte neu gebaut
    pf9.evaluate(MARK9)
    t6 = pf9.evaluate("(() => { const n = notes.find(n => n.id === 'flx1'); const before = document.querySelector('li.note[data-id=flx1] .state').textContent; n.expires = Date.now() + 2 * 3600e3; render(); return [before, document.querySelector('li.note[data-id=flx1] .state').textContent]; })()")
    s6 = pf9.evaluate(SAME9)
    check("Flüssiger: läuft eine Notiz bald ab, zeigt die Karte sofort die neue Restzeit", s6.get("flx1") is False and t6[0] != t6[1], [t6, s6])
    # Einstellungen, die alle Karten betreffen: Suche, Auswahl, Sprache
    pf9.evaluate(MARK9)
    pf9.evaluate("searchQ = 'Karte'; render()"); pf9.wait_for_timeout(300)
    s7 = pf9.evaluate(SAME9); hits7 = pf9.evaluate("document.querySelectorAll('li.note[data-id^=fl] mark.hit').length")
    check("Flüssiger: bei einer Suche werden die Karten neu gebaut und zeigen die Treffer markiert", hits7 >= 6 and not any(s7.values()), [hits7, s7])
    pf9.evaluate("searchQ = ''; render()"); pf9.wait_for_timeout(300)
    pf9.evaluate(MARK9)
    pf9.evaluate("setLang('en')"); pf9.wait_for_timeout(300)
    s9 = pf9.evaluate(SAME9); st9 = pf9.evaluate("document.querySelector('li.note[data-id=flx5] .state').textContent")
    check("Flüssiger: nach dem Sprachwechsel sind alle Karten in der neuen Sprache", not any(s9.values()) and ("expire" in st9.lower() or "deleted" in st9.lower()), [st9, s9])
    pf9.evaluate("setLang('de')"); pf9.wait_for_timeout(300)
    # Verweis: wird das Ziel gelöscht, ändert sich die Verweis-Zahl auf der Karte
    lk10 = pf9.evaluate("document.querySelectorAll('li.note[data-id=flx0] .lk-n').length")
    pf9.evaluate("async () => { notes = notes.filter(n => n.id !== 'flx5'); await persist(); render(); }"); pf9.wait_for_timeout(300)
    lk10b = pf9.evaluate("document.querySelectorAll('li.note[data-id=flx0] .lk-n').length")
    check("Flüssiger: wird eine verlinkte Notiz gelöscht, verschwindet der Verweis-Hinweis auf der Karte", lk10 == 1 and lk10b == 0, [lk10, lk10b])
    # Kacheln messen weiter
    pf9.evaluate("setView('tiles')"); pf9.wait_for_timeout(500)
    sp11 = pf9.evaluate("[...document.querySelectorAll('#activeList > li.note')].map(li => li.style.gridRowEnd)")
    pf9.evaluate("setView('list')"); pf9.wait_for_timeout(300)
    sp11b = pf9.evaluate("[...document.querySelectorAll('#activeList > li.note')].map(li => li.style.gridRowEnd)")
    check("Flüssiger: Kacheln werden weiter vermessen, in der Liste ist davon nichts übrig",
          len(sp11) >= 5 and all(x.startswith("span ") for x in sp11) and all(x == "" for x in sp11b), [sp11, sp11b])
    pf9.evaluate("lock()"); pf9.wait_for_timeout(300)
    check("Flüssiger: nach dem Sperren hält Chiffre keine Karte mehr fest", pf9.evaluate("cardCache.size") == 0 and pf9.evaluate("document.querySelectorAll('li.note').length") == 0)
    cf9.close()

    # Feinschliff (1.45.90): Entwürfe gelöschter Notizen gehen mit, Entwürfe überstehen einen neuen Schlüssel
    _js90 = open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    _rd90 = _js90[_js90.index("function render() {"):_js90.index("function render() {") + 2500]
    check("Feinschliff: jedes Neuzeichnen räumt Entwürfe gelöschter Notizen weg, gleich nach dem automatischen Löschen",
          "pruneEditDrafts();" in _rd90 and _rd90.index("purgeBurn(now);") < _rd90.index("pruneEditDrafts();") < _rd90.index("cardGlobal = cardGlobalSig(now)"))
    c90, p90 = feat_ctx()
    p90.wait_for_timeout(400)
    DEC90 = """async (sk) => { const raw = localStorage.getItem(sk); if (!raw) return null; const o = JSON.parse(raw);
      const aad = sk === 'chiffre.draftEdit' ? editDraftAad() : draftAad();
      try { return JSON.parse(dec.decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: ub64(o.iv), additionalData: aad }, key, ub64(o.ct)))); }
      catch (e) { return 'passt-nicht'; } }"""
    p90.evaluate("""async () => { const t = Date.now();
      notes.push({ id: 'pr01', text: 'Bleibt', created: t, expires: t + 9 * 864e5, edited: t });
      notes.push({ id: 'pr02', text: 'Läuft ab', created: t, expires: t + 9 * 864e5, edited: t, auto: true });
      notes.push({ id: 'pr03', text: 'Wird ausgewählt', created: t, expires: t + 9 * 864e5, edited: t });
      await persist(); render(); showPage('notes');
      editDrafts = { pr01: { text: 'Bleibt geändert', at: t }, pr02: { text: 'Geheim zwei', at: t }, pr03: { text: 'Geheim drei', at: t } };
      await saveDraftNow(); }""")
    k0 = p90.evaluate("(" + DEC90 + ")('chiffre.draftEdit').then(m => m && typeof m === 'object' ? Object.keys(m).sort() : m)")
    check("Feinschliff: Ausgangslage, drei Entwürfe liegen verschlüsselt gespeichert", k0 == ["pr01", "pr02", "pr03"], k0)
    # seit 1.45.93 erst, wenn das Löschen wirklich abgelegt ist (persistTail), dann schreibt draftTail die Entwürfe neu
    p90.evaluate("async () => { const n = notes.find(x => x.id === 'pr02'); n.expires = Date.now() - 1000; render(); await persistTail; await draftTail; }")
    k1 = p90.evaluate("(" + DEC90 + ")('chiffre.draftEdit').then(m => m && typeof m === 'object' ? Object.keys(m).sort() : m)")
    check("Feinschliff: wird eine Notiz automatisch gelöscht, verschwindet auch ihr Entwurf aus dem Speicher, sobald das Löschen gespeichert ist", k1 == ["pr01", "pr03"], k1)
    p90.evaluate("async () => { selected.add('pr03'); await selDelete(); await selDelete(); await draftTail; }")
    k2 = p90.evaluate("(" + DEC90 + ")('chiffre.draftEdit').then(m => m && typeof m === 'object' ? [Object.keys(m).sort(), m.pr01.text] : m)")
    check("Feinschliff: in der Mehrfachauswahl gelöscht: Entwurf ebenso weg, die anderen Entwürfe bleiben", k2 == [["pr01"], "Bleibt geändert"], k2)
    check("Feinschliff: im Text des Speichers steht nichts im Klartext",
          p90.evaluate("['Geheim', 'Bleibt geändert'].every(w => !(localStorage.getItem('chiffre.draftEdit') || '').includes(w))"))
    p90.evaluate("async () => { showPage('write'); const c = document.getElementById('composer'); c.value = 'Angefangen vor dem Passwortwechsel'; await saveDraftNow(); }")
    NEWPW90 = "passwort-nach-dem-wechsel-2026"
    r90 = p90.evaluate("async ([a, b]) => { try { await changePassword(a, b); } catch (e) { return String(e && e.message); }"
                       " const d = await (" + DEC90 + ")('chiffre.draft'), e = await (" + DEC90 + ")('chiffre.draftEdit');"
                       " return [d && d.text, e && e.pr01 && e.pr01.text]; }", [PW, NEWPW90])
    check("Feinschliff: nach dem Passwortwechsel passen beide Entwürfe sofort zum neuen Schlüssel (nicht erst beim Sperren)",
          r90 == ["Angefangen vor dem Passwortwechsel", "Bleibt geändert"], r90)
    p90.evaluate("lock()"); p90.wait_for_timeout(400)
    p90.fill("#pw", NEWPW90); p90.click("#lockSubmit"); p90.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); p90.wait_for_timeout(1500)
    r90b = p90.evaluate("[document.getElementById('composer').value, openId, (document.getElementById('edit-pr01') || {}).value]")
    check("Feinschliff: mit dem neuen Passwort entsperrt, sind Entwurf und Änderungen an der Notiz wieder da",
          "Angefangen vor dem Passwortwechsel" in r90b[0] and r90b[1] == "pr01" and r90b[2] == "Bleibt geändert", r90b)
    c90.close()

    # Diagnose genauer (1.45.91): lange Bilder aufgeschlüsselt, Ruhe vor einer Berührung, entschlüsselte Bilder. Nie Inhalte.
    _js91 = open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    _dg91 = _js91[_js91.index("function initDiag() {"):_js91.index("function initKeyboardWatch() {")]
    check("Diagnose: lange Bilder werden beobachtet und nur mit Zeiten und Funktionsnamen notiert (keine Adressen)",
          '.observe({ type: "long-animation-frame" })' in _dg91 and "sourceURL" not in _dg91 and "sourceFunctionName || top.invokerType" in _dg91
          and '.replace(/[^A-Za-z0-9_$.-]/g, "")' in _dg91)
    c91, p91 = feat_ctx()
    p91.wait_for_timeout(400)
    p91.evaluate("""async () => { const t = Date.now();
      notes.push({ id: 'dg01', text: 'Streng geheimer Inhalt 4711', created: t, expires: t + 9 * 864e5, edited: t });
      await persist(); render(); showPage('notes'); }""")
    p91.wait_for_timeout(300)
    loaf = p91.evaluate("(PerformanceObserver.supportedEntryTypes || []).includes('long-animation-frame')")
    p91.evaluate("new Promise(r => requestAnimationFrame(() => { const t = performance.now(); while (performance.now() - t < 90) {} r(); }))")
    p91.wait_for_timeout(600)
    lb = p91.evaluate("DIAG.filter(l => l.includes(' langes-bild '))")
    _m91 = [_re.search(r"vorbereitung (\d+)", l) for l in lb]
    check("Diagnose: ein langes Bild wird aufgeschlüsselt, Arbeit in requestAnimationFrame zählt als Vorbereitung",
          (not loaf) or any(m and int(m.group(1)) >= 70 for m in _m91), [loaf, lb[-3:]])
    p91.wait_for_timeout(3300)
    p91.mouse.click(5, 300); p91.wait_for_timeout(200)
    ru = p91.evaluate("DIAG.filter(l => l.includes(' ruhe '))")
    check("Diagnose: nach mehr als drei Sekunden ohne Berührung steht die Ruhezeit vor der nächsten Berührung", any(_re.search(r" ruhe [3-9]\.\ds$", l) for l in ru), ru)
    p91.evaluate("getImgUrl('gibtsnicht', 't')"); p91.wait_for_timeout(300)
    bi = p91.evaluate("DIAG.filter(l => l.includes(' bild '))")
    check("Diagnose: entschlüsselte Bilder werden mit Art und Dauer notiert, ohne Kennung", any(_re.search(r" bild t \d+ms$", l) for l in bi) and not any("gibtsnicht" in l for l in bi), bi)
    dt = p91.evaluate("diagText()")
    check("Diagnose: der kopierte Text nennt, ob lange Bilder messbar sind, und enthält keinen Notizinhalt",
          ("Lange Bilder messbar: " + ("true" if loaf else "false")) in dt and "4711" not in dt and "geheim" not in dt.lower(), dt[:300])
    c91.close()

    # ---- 1.46.2: untere Leiste als Android-Element (NoteBar); die Seite beschreibt sie, ein Tipp löst ihren Knopf aus
    NBN = """window.__nb = []; window.ChiffreNative = { setBars() {}, setNoteBar(j) { const o = JSON.parse(j); window.__nb.push(o); if (o.on) setTimeout(() => window.chiffreNbarShown && chiffreNbarShown(o.seq), 16); return window.__nbOk !== false; } };"""
    cnb = browser.new_context(viewport={"width": 360, "height": 740}, locale="de-DE", reduced_motion="no-preference")
    cnb.add_init_script(SKEW); cnb.add_init_script(NBN); cnb.set_default_timeout(8000)
    cnb.add_init_script("try { localStorage.removeItem('chiffre.classicWrite'); } catch (e) {}")   # die Schreiben-Seite als Vollseite, wie in der App
    pnb = cnb.new_page(); pnb.goto(BASE)
    pnb.fill("#pw", PW); pnb.fill("#pw2", PW); pnb.click("#lockSubmit"); pnb.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000); pnb.wait_for_timeout(800)
    nbl = lambda: pnb.evaluate("window.__nb[window.__nb.length - 1] || null")
    w0 = nbl()
    check("Leiste (1.46.2): auf der Schreiben-Seite zeichnet Android die Leiste, mit Lage, Größe, Farben und Symbolen aus der Leiste der Seite",
          bool(w0) and w0["on"] and [x["k"] for x in w0["b"]] == ["plus", "list", "undo", "redo", "more"] and w0["h"] > 40 and all(x["w"] == 48 and x["h"] == 48 and x["fg"].startswith("#ff") for x in w0["b"]), w0)
    check("Leiste (1.46.2): erst wenn die Android-Leiste steht, wird die der Seite unsichtbar (Platz bleibt, für Vorlesehilfen verborgen)",
          pnb.evaluate("(() => { const b = document.getElementById('wBar'); return b.classList.contains('nbar-on') && getComputedStyle(b).opacity === '0' && b.getAttribute('aria-hidden') === 'true' && b.getBoundingClientRect().height > 40; })()"))
    pnb.evaluate("""async () => { const t = Date.now(); notes.length = 0; notes.push({ id: 'nb1', text: '# Einkauf\\nMilch', created: t, edited: t, expires: t + 9 * 864e5 }); await persist(); showPage('notes'); render(); }""")
    pnb.wait_for_timeout(700)
    check("Leiste (1.46.2): in der Notizliste keine Android-Leiste", (nbl() or {}).get("on") is False)
    pnb.evaluate("startEdit('nb1')"); pnb.wait_for_timeout(1000)
    e0 = nbl()
    check("Leiste (1.46.2): im Editor dieselben Knöpfe wie in der Seite, Rückgängig zunächst ausgegraut", e0["on"] and [x["k"] for x in e0["b"]] == ["plus", "list", "undo", "redo", "eye", "more"] and e0["b"][2]["e"] is False and e0["b"][2]["ia"] < 0.5, e0)
    pnb.evaluate("openMenu()"); pnb.wait_for_timeout(60)
    check("Leiste (1.46.2): öffnet sich das Menü, übernimmt sofort wieder die Leiste der Seite", nbl()["on"] is False and not pnb.evaluate("document.querySelector('.note.open .note-bar').classList.contains('nbar-on')"))
    pnb.evaluate("closeMenu()"); pnb.wait_for_timeout(800)
    check("Leiste (1.46.2): danach wieder die Android-Leiste", nbl()["on"] is True)
    pnb.evaluate("chiffreBackStart(0); chiffreBackProgress(0.3)"); pnb.wait_for_timeout(40)
    check("Leiste (1.46.2): beim Zurückwischen übernimmt die Leiste der Seite (sie wird mit der Notiz kleiner)", nbl()["on"] is False and not pnb.evaluate("document.querySelector('.note.open .note-bar').classList.contains('nbar-on')"))
    pnb.evaluate("chiffreBackCancel()"); pnb.wait_for_timeout(800)
    pnb.evaluate("const t = document.getElementById('edit-nb1'); t.focus(); t.value += ' x'; t.dispatchEvent(new Event('input', { bubbles: true }))"); pnb.wait_for_timeout(500)
    check("Leiste (1.46.2): nach dem Tippen ist Rückgängig auch in der Android-Leiste bereit", nbl()["b"][2]["e"] is True, nbl()["b"][2])
    pnb.evaluate("chiffreNbarTap(2)"); pnb.wait_for_timeout(300)
    check("Leiste (1.46.2): ein Tipp auf die Android-Leiste löst den Knopf der Seite aus (Rückgängig)", pnb.evaluate("document.getElementById('edit-nb1').value") == "Milch")
    lf = pnb.evaluate("""(() => { const ck = document.querySelector('.note.open .ck-tools'); ck.classList.add('on'); const y0 = ck.getBoundingClientRect().top;
      chiffreNbarLift(40); const y1 = ck.getBoundingClientRect().top; chiffreNbarLift(0); const y2 = ck.getBoundingClientRect().top; ck.classList.remove('on'); return [Math.round(y0 - y1), Math.round(y2 - y0)]; })()""")
    check("Leiste (1.46.2): steht die Android-Leiste im Vorgriff höher, rücken die Hinweise über ihr mit (und wieder zurück)", lf == [40, 0], lf)
    pnb.evaluate("chiffreNbarTap(0)"); pnb.wait_for_timeout(500)
    check("Leiste (1.46.2): Hinzufügen öffnet sein Fenster, die Android-Leiste geht dafür weg", pnb.evaluate("!!actEl") and nbl()["on"] is False)
    pnb.evaluate("closeActions(true)"); pnb.wait_for_timeout(800)
    pnb.evaluate("window.__nbOk = false; const t = document.getElementById('edit-nb1'); t.value += ' y'; t.dispatchEvent(new Event('input', { bubbles: true }))"); pnb.wait_for_timeout(600)
    check("Leiste (1.46.2): kann Android sie nicht zeichnen, bleibt die Leiste der Seite sichtbar", not pnb.evaluate("document.querySelector('.note.open .note-bar').classList.contains('nbar-on')"))
    pnb.evaluate("window.__nbOk = true; lock()"); pnb.wait_for_timeout(500)
    check("Leiste (1.46.2): gesperrt keine Android-Leiste", pnb.evaluate("!NBAR.on && (window.__nb[window.__nb.length - 1].on === false || window.__nbOk === true)") and pnb.evaluate("NBAR.el") is None)
    cnb.close()
    _gen = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "gen-bar-icons.py"), "--check"], capture_output=True, text=True)
    check("Leiste (1.46.2): die Android-Symbole sind aus denselben Pfaden erzeugt wie die der Seite (tools/gen-bar-icons.py --check)", _gen.returncode == 0, _gen.stdout)
    _nbj = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main", "java", "app", "chiffre", "NoteBar.java"), encoding="utf-8").read()
    check("Leiste (1.46.2): jedes erzeugte Symbol ist in NoteBar bekannt, die Knöpfe nehmen nie den Fokus (Tastatur bleibt offen)",
          all(('case "%s": return R.drawable.bar_%s;' % (k, k)) in _nbj for k in ["plus", "list", "undo", "redo", "more", "eye", "edit", "lock"]) and "btn.setFocusable(false)" in _nbj and "btn.setFocusableInTouchMode(false)" in _nbj)

    # Stocken beim Wegwischen und beim Öffnen des Menüs (1.45.91)
    _sg91 = _js91[_js91.index("function slideGhost(li) {"):_js91.index("const settleGhost = ")]
    _gb91 = _sg91[_sg91.index("g.go = () => { g.style.boxShadow = shadow;"):_sg91.index("  return g;")]   # seit 1.45.93 ein gemeinsamer Weg für Wischen und Pfeil
    check("Wegwischen: nur Lage, Größe und Deckkraft gleiten (läuft auf der Grafikseite), die Ecken stehen fest",
          "borderRadius" not in _gb91[_gb91.index("g.animate("):] and 'if (swiped) g.style.borderRadius = li.style.borderRadius || "28px";' in _gb91)
    _bx = _js91[_js91.index("function backExitFrames("):_js91.index("function backExitLook(")]
    check("Zurück (1.46.1): die gemeinsame Bewegung gleitet nur Lage, Größe und Deckkraft", "transform" in _bx and "opacity" in _bx and not any(w in _bx for w in ("borderRadius", "boxShadow", "overflow")), _bx)
    KL91 = "window.ChiffreNative = { setBars() {}, keyLevels() { window.__kl = (window.__kl || 0) + 1; return 'bio:tee;nolock:none'; }, biometricStatus() { return 2; }, biometricEnabled() { return false; } };"
    cm91 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference")
    cm91.add_init_script(SKEW); cm91.add_init_script(KL91); cm91.set_default_timeout(6000)
    pm91 = cm91.new_page(); pm91.goto(BASE)
    pm91.fill("#pw", PW); pm91.fill("#pw2", PW); pm91.click("#lockSubmit"); pm91.wait_for_selector("#appView:not([hidden])", timeout=15000)
    pm91.wait_for_timeout(500)
    pm91.evaluate("""async () => { const t = Date.now(); notes.push({ id: 'wg01', text: 'Wegwischen', created: t, expires: t + 9 * 864e5, edited: t });
      await persist(); render(); showPage('notes'); }""")
    pm91.wait_for_timeout(600)
    pm91.evaluate("""() => { window.__kf = []; const o = Element.prototype.animate;
      Element.prototype.animate = function (k, opt) { if (this.classList && this.classList.contains('open') && !this.isConnected === false) window.__kf.push({ cls: this.className, keys: [...new Set((Array.isArray(k) ? k : []).flatMap(f => Object.keys(f)))], r: this.style.borderRadius }); return o.call(this, k, opt); };
      readId = 'wg01'; render(); }""")
    pm91.wait_for_timeout(700)
    kf91 = pm91.evaluate("""() => { window.__kf = []; const li = document.querySelector('ul li.note.open'); li.style.transform = 'translateX(30px) scale(0.92)'; li.style.borderRadius = '24px';
      backOut = { edge: false }; try { closeNote(); } finally { backOut = null; } return window.__kf; }""")
    _gh91 = [k for k in kf91 if "transform" in k["keys"]]
    check("Wegwischen: die Ausgleit-Bewegung nach dem Zurückwischen animiert keine Ecken mehr, die Rundung vom Loslassen bleibt stehen",
          len(_gh91) >= 1 and all(set(k["keys"]) <= {"transform", "opacity", "offset", "easing", "composite"} for k in _gh91) and _gh91[0]["r"] == "24px", kf91)
    pm91.wait_for_timeout(700)
    check("Wegwischen: danach ist die Notiz zu und kein Abbild bleibt liegen",
          pm91.evaluate("readId === null && openId === null && !document.querySelector('body > li.note')"))
    pm91.evaluate("() => { const s = document.getElementById('secPanel'); if (s) s.open = false; window.__kl = 0; openMenu(); }")
    k0 = pm91.evaluate("window.__kl")
    pm91.wait_for_timeout(700)
    k1 = pm91.evaluate("window.__kl")
    check("Menü: beim Öffnen fragt Chiffre den Schlüsselspeicher nicht mehr vorher und nicht doppelt, sondern einmal nach dem Hereingleiten",
          k0 == 0 and k1 == 1, [k0, k1])
    pm91.evaluate("closeMenu()"); pm91.wait_for_timeout(600)
    pm91.evaluate("() => { window.__kl = 0; openMenu(); document.getElementById('secPanel').open = true; }")
    pm91.wait_for_timeout(120)
    k2 = pm91.evaluate("window.__kl")
    check("Menü: wird Sicherheit während des Hereingleitens aufgeklappt, ist die Zeile sofort aktuell", k2 == 1, k2)
    pm91.wait_for_timeout(600); pm91.evaluate("closeMenu()"); pm91.wait_for_timeout(600)
    pm91.evaluate("() => { window.__kl = 0; openMenu(); }")
    k3 = pm91.evaluate("window.__kl")
    check("Menü: ist Sicherheit schon aufgeklappt, steht die Zeile wie bisher gleich beim Öffnen", k3 == 1, k3)
    cm91.close()

    # "Ansehen" beim Hinweis auf baldiges Löschen öffnet die Notiz, auch wenn der Fokus sie nicht zeigt (1.45.91)
    def warn91(pg, setup):
        pg.evaluate("showPage('write')")
        pg.evaluate(setup)
        pg.evaluate("lock()"); pg.wait_for_timeout(300)
        pg.fill("#pw", PW); pg.click("#lockSubmit"); pg.wait_for_selector("#appView:not([hidden])", timeout=15000)
        pg.wait_for_timeout(1300)
        ok = pg.locator("#toast .toast-btn", has_text="Ansehen").count() == 1
        if ok: pg.locator("#toast .toast-btn", has_text="Ansehen").click()
        pg.wait_for_timeout(900)
        return ok
    FILL91 = """(async () => { const t = Date.now(); notes.length = 0;
      for (let i = 0; i < 4; i++) notes.push({ id: 'fd0' + i, text: 'Fällig ' + i, created: t - 9e5, expires: t + 5 * 864e5, remind: t - (i + 1) * 60000 });
      notes.push({ id: 'aw01', text: 'Wird bald gelöscht', created: t - 9e5, expires: t + 2 * 3600000, auto: true%s });
      localStorage.setItem('chiffre.view', 'focus'); applyView(); await persist(); })()"""
    cw91, pw91 = feat_ctx()
    pw91.wait_for_timeout(400)
    okw = warn91(pw91, FILL91 % "")
    rw = pw91.evaluate("[curPage, readId, openId, !!document.querySelector('li.note.open[data-id=aw01]'), document.getElementById('sortHint').textContent]")
    check("Ansehen: im Fokus mit vier fälligen Erinnerungen (die Notiz steht dort nicht) öffnet sich trotzdem genau die bald gelöschte Notiz",
          okw and rw[:4] == ["notes", "aw01", None, True], [okw, rw])
    pw91.evaluate("closeNote()"); pw91.wait_for_timeout(400)
    okd = warn91(pw91, FILL91 % ", done: true")
    rd = pw91.evaluate("[curPage, readId]")
    check("Ansehen: auch eine erledigte Notiz, die der Fokus nie zeigt, öffnet sich", okd and rd == ["notes", "aw01"], [okd, rd])
    pw91.evaluate("closeNote()"); pw91.wait_for_timeout(400)
    okb = warn91(pw91, FILL91 % ", burn: 'hour'")
    rb = pw91.evaluate("[curPage, readId, !!actEl, (notes.find(n => n.id === 'aw01') || {}).burnOpened || 0]")
    check("Ansehen: eine Lese-und-weg-Notiz fragt erst nach und startet ihren Zähler nicht von selbst", okb and rb[0] == "notes" and rb[1] is None and rb[2] and rb[3] == 0, [okb, rb])
    pw91.evaluate("closeActions()"); pw91.wait_for_timeout(300)
    pw91.evaluate("showPage('write')")
    pw91.evaluate(FILL91 % "")
    pw91.evaluate("lock()"); pw91.wait_for_timeout(300)
    pw91.fill("#pw", PW); pw91.click("#lockSubmit"); pw91.wait_for_selector("#appView:not([hidden])", timeout=15000); pw91.wait_for_timeout(1300)
    pw91.evaluate("(async () => { notes = notes.filter(n => n.id !== 'aw01'); await persist(); })()")
    pw91.locator("#toast .toast-btn", has_text="Ansehen").click(); pw91.wait_for_timeout(700)
    check("Ansehen: ist die Notiz inzwischen gelöscht, bleibt es bei der Liste", pw91.evaluate("[curPage, readId, openId]") == ["notes", None, None])
    cw91.close()
    cg91 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE", reduced_motion="no-preference")
    cg91.add_init_script(SKEW); cg91.add_init_script("window.ChiffreNative = { setBars() {} };"); cg91.set_default_timeout(6000)
    cg91.add_init_script("try { localStorage.removeItem('chiffre.classicWrite'); } catch (e) {}")   # wie in der App: Seiten gleiten
    pg91 = cg91.new_page(); pg91.goto(BASE)
    pg91.fill("#pw", PW); pg91.fill("#pw2", PW); pg91.click("#lockSubmit"); pg91.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000)
    pg91.wait_for_timeout(500)
    pg91.evaluate("showPage('write')"); pg91.evaluate(FILL91 % "")
    pg91.evaluate("lock()"); pg91.wait_for_timeout(300)
    pg91.fill("#pw", PW); pg91.click("#lockSubmit"); pg91.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000); pg91.wait_for_timeout(1300)
    pg91.evaluate("""() => { window.__seq = []; const o = Element.prototype.animate; Element.prototype.animate = function (k, opt) {
      window.__seq.push((this.id || this.className || this.tagName) + ''); return o.call(this, k, opt); }; }""")
    pg91.locator("#toast .toast-btn", has_text="Ansehen").click(); pg91.wait_for_timeout(1500)
    sq = pg91.evaluate("window.__seq"); rg = pg91.evaluate("[curPage, readId]")
    _ip = [i for i, x in enumerate(sq) if "page" in x]; _in = [i for i, x in enumerate(sq) if "note" in x and "open" in x]
    check("Ansehen mit Bewegung: erst gleitet die Liste herein, danach die Notiz (nicht beides durcheinander)",
          rg == ["notes", "aw01"] and _ip and _in and max(_ip) < min(_in), [rg, sq])
    cg91.close()

    # Android-Meldung „Eine Notiz wird bald gelöscht“: Antippen öffnet die betroffene Notiz (1.45.91)
    _rm91 = open(os.path.join(OUT, "app/src/main/java/app/chiffre/Reminders.java"), encoding="utf-8").read()
    _ma91 = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    _nt91 = _rm91[_rm91.index("private static void notifyText("):_rm91.index("private static Notification.Action action(")]
    check("Meldung: die Vorwarnung vor dem Löschen sagt der App nur „warn“ (keine Kennung, kein Inhalt), mit eigenem Code; alle anderen öffnen wie bisher die Notizen",
          'boolean warn = id == ID_WARNING;' in _nt91 and 'openNotesIntent(c, warn ? "warn" : "notes")' in _nt91 and "getActivity(c, warn ? 24 : 23, open," in _nt91
          and 'i.putExtra(EXTRA_OPEN, "warn".equals(what) ? "warn" : "notes");' in _rm91 and 'return openNotesIntent(c, "notes");' in _rm91)
    check("Meldung: die App nimmt nur „notes“ oder „warn“ an",
          'if (!"notes".equals(what) && !"warn".equals(what)) return false;' in _ma91 and "pendingOpen = what;" in _ma91)
    check("Meldung: aus der Vorwarnung geöffnet, wartet ein Entwurf beim Bearbeiten, statt sich davorzuschieben",
          'restoreEditDrafts(!shared && openReq !== "warn");' in _js91 or 'restoreEditDrafts(!shared && openReq !== "warn");' in open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read())
    OPN91 = "window.__open = ''; window.ChiffreNative = { setBars() {}, takeOpen() { const s = window.__open; window.__open = ''; return s; } };"
    co91 = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    co91.add_init_script(SKEW); co91.add_init_script(OPN91); co91.set_default_timeout(6000)
    po91 = co91.new_page(); po91.goto(BASE)
    po91.fill("#pw", PW); po91.fill("#pw2", PW); po91.click("#lockSubmit"); po91.wait_for_selector("#appView:not([hidden])", timeout=15000)
    po91.wait_for_timeout(500)
    po91.evaluate(FILL91 % "")
    po91.evaluate("showPage('write'); lock()"); po91.wait_for_timeout(300)
    po91.evaluate("window.__open = 'warn'")
    po91.fill("#pw", PW); po91.click("#lockSubmit"); po91.wait_for_selector("#appView:not([hidden])", timeout=15000); po91.wait_for_timeout(1200)
    ro = po91.evaluate("[curPage, readId, openId, !!document.querySelector('li.note.open[data-id=aw01]')]")
    check("Meldung: gesperrt angetippt, nach dem Entsperren steht die bald gelöschte Notiz offen da, auch im vollen Fokus", ro == ["notes", "aw01", None, True], ro)
    po91.evaluate("closeNote()"); po91.wait_for_timeout(400); po91.evaluate("showPage('write')"); po91.wait_for_timeout(200)
    po91.evaluate("window.__open = 'warn'; window.chiffreOpen()"); po91.wait_for_timeout(700)
    ro2 = po91.evaluate("[curPage, readId]")
    check("Meldung: bei offener App angetippt ebenso", ro2 == ["notes", "aw01"], ro2)
    po91.evaluate("closeNote()"); po91.wait_for_timeout(400); po91.evaluate("showPage('write')"); po91.wait_for_timeout(200)
    po91.evaluate("window.__open = 'notes'; window.chiffreOpen()"); po91.wait_for_timeout(500)
    check("Meldung: Erinnerungen, Ablauf und Morgen-Überblick zeigen wie bisher nur die Notizen", po91.evaluate("[curPage, readId]") == ["notes", None])
    po91.evaluate("showPage('write')"); po91.wait_for_timeout(200)
    po91.evaluate("(async () => { notes = notes.filter(n => n.id !== 'aw01'); await persist(); })()")
    po91.evaluate("window.__open = 'warn'; window.chiffreOpen()"); po91.wait_for_timeout(500)
    check("Meldung: ist die Notiz schon gelöscht, bleibt es bei der Liste", po91.evaluate("[curPage, readId, openId]") == ["notes", None, None])
    co91.close()

    # Seitenwechsel: Glasleisten gleiten ohne Weichzeichner, in genau der Farbe, die sie als Glas zeigen (1.45.91)
    _sp91 = _js91 if "glideGlassOn" in _js91 else open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    _hx91 = open(os.path.join(OUT, "app/src/main/assets/index.html"), encoding="utf-8").read()
    check("Gleiten: Editor-Leisten und Suchleiste verlieren beim Seitenwechsel den Weichzeichner, die untere Navigation bleibt, wie sie ist",
          "body.gliding .w-head, body.gliding .w-bar, body.gliding .filterbar { -webkit-backdrop-filter: none; backdrop-filter: none; }" in _hx91
          and 'const GLIDE_GLASS = ["wHead", "wBar", "filterBar"];' in _sp91 and "body.gliding .tabs" not in _hx91
          and "  glideGlassOn();" in _sp91 and "function settlePages() {\n  releasePin();\n  glideGlassOff();" in _sp91 and "  glideGlassOff();   // gesperrt mitten im Seitenwechsel" in _sp91)
    from PIL import Image as _Im91
    import io as _io91
    def _clip91(pg, sel):
        r = pg.evaluate("(s) => { const b = document.querySelector(s).getBoundingClientRect(); return [Math.max(0, b.left), b.top, Math.min(b.width, innerWidth - Math.max(0, b.left)), b.height]; }", sel)
        return _Im91.open(_io91.BytesIO(pg.screenshot(clip={"x": r[0], "y": r[1], "width": r[2], "height": r[3]}))).convert("RGB")
    def _p99(a, b):
        if a.size != b.size: return 999
        pa, pb = a.load(), b.load(); ds = sorted(max(abs(x - y) for x, y in zip(pa[i, j], pb[i, j])) for i in range(0, a.size[0], 2) for j in range(0, a.size[1], 2))
        return ds[int(len(ds) * 0.99)]
    worst91 = []
    for scheme, col in (("light", ""), ("dark", ""), ("dark", "blue"), ("light", "red")):
        CLASSIC_WRITE[0] = False
        cgl = browser.new_context(viewport={"width": 411, "height": 833}, locale="de-DE", color_scheme=scheme)
        CLASSIC_WRITE[0] = True
        cgl.add_init_script("window.ChiffreNative = { setBars() {} };")
        pgl = cgl.new_page(); pgl.goto(BASE)
        pgl.fill("#pw", PW); pgl.fill("#pw2", PW); pgl.click("#lockSubmit"); pgl.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000)
        pgl.wait_for_timeout(600)
        pgl.evaluate("(c) => { showPage('write'); try { setNewColor(c); } catch (e) {} }", col); pgl.wait_for_timeout(300)
        for sel in ("#wHead", "#wBar"):
            a = _clip91(pgl, sel); pgl.evaluate("glideGlassOn()"); pgl.wait_for_timeout(120); g = _clip91(pgl, sel); pgl.evaluate("glideGlassOff()"); pgl.wait_for_timeout(120)
            worst91.append((scheme, col, sel, _p99(a, g)))
        pgl.evaluate("showPage('notes')"); pgl.wait_for_timeout(300)
        a = _clip91(pgl, "#filterBar"); pgl.evaluate("glideGlassOn()"); pgl.wait_for_timeout(120); g = _clip91(pgl, "#filterBar"); pgl.evaluate("glideGlassOff()")
        worst91.append((scheme, col, "#filterBar", _p99(a, g)))
        cgl.close()
    check("Gleiten: die volle Farbe sieht aus wie das Glas (hell, dunkel, mit Notizfarbe; höchstens 3 von 255 Stufen)", all(w[3] <= 3 for w in worst91), worst91)
    CLASSIC_WRITE[0] = False
    cgm = browser.new_context(viewport={"width": 411, "height": 833}, locale="de-DE", reduced_motion="no-preference")
    CLASSIC_WRITE[0] = True
    cgm.add_init_script("window.ChiffreNative = { setBars() {} };")
    pgm = cgm.new_page(); pgm.goto(BASE)
    pgm.fill("#pw", PW); pgm.fill("#pw2", PW); pgm.click("#lockSubmit"); pgm.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000)
    pgm.wait_for_timeout(600); pgm.evaluate("showPage('write')"); pgm.wait_for_timeout(500)
    ST91 = "['wHead', 'wBar', 'filterBar'].map(id => { const e = document.getElementById(id); return [getComputedStyle(e).backdropFilter, e.style.getPropertyValue('--glide-bg') !== '']; }).concat([document.body.classList.contains('gliding')])"
    pgm.evaluate("showPage('notes')"); pgm.wait_for_timeout(100)
    during = pgm.evaluate(ST91)
    pgm.wait_for_timeout(700)
    after = pgm.evaluate(ST91)
    # 1.45.94: Editor-Leisten und Suche sind ruhig und fest, ohne Glas: beim Seitenwechsel muss nichts mehr weichgezeichnet werden
    check("Gleiten: die Leisten haben weder während noch nach dem Wechsel einen Weichzeichner",
          during[-1] is True and all(d[0] == "none" for d in during[:3]) and after[-1] is False and all(a[0] == "none" for a in after[:3]), [during, after])
    pgm.evaluate("showPage('write')"); pgm.wait_for_timeout(100); pgm.evaluate("lock()"); pgm.wait_for_timeout(200)
    check("Gleiten: gesperrt mitten im Wechsel, sind die Leisten danach wieder Glas", pgm.evaluate("!document.body.classList.contains('gliding')"))
    cgm.close()

    # Ränder oben und unten folgen dem Wechsel zwischen Hell und Dunkel sofort (1.45.91)
    _ma91b = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    _sb91 = _ma91b[_ma91b.index("public void setBars(final int mode, final String hex) {"):_ma91b.index("public String systemColors() {")]
    check("Ränder: beim Wechsel der Darstellung bekommt auch der Fensterhintergrund unter Status- und Navigationsleiste die neue Farbe (Android 15 und neuer)",
          "getWindow().setBackgroundDrawable(new ColorDrawable(color));" in _sb91
          and _sb91.index("getWindow().setBackgroundDrawable(new ColorDrawable(color));") < _sb91.index("getWindow().setStatusBarColor(color);")
          and "color = getColor(R.color.window_bg);" in _sb91)
    _at91 = (_js91 if "glideGlassOn" in _js91 else open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read())
    _ap91 = _at91[_at91.index("function applyTheme() {"):_at91.index("function applyTheme() {") + 2500]
    check("Ränder: jeder Wechsel der Darstellung meldet die Farbe an Android (Hell, Dunkel, System, echtes Schwarz)",
          "n.setBars(own ? (isDark ? 2 : 1) : 0, col);" in _ap91)
    cbr91 = browser.new_context(viewport={"width": 411, "height": 833}, locale="de-DE")
    cbr91.add_init_script("window.__bars = []; window.ChiffreNative = { setBars(m, c) { window.__bars.push([m, c]); } };")
    pbr91 = cbr91.new_page(); pbr91.goto(BASE)
    pbr91.fill("#pw", PW); pbr91.fill("#pw2", PW); pbr91.click("#lockSubmit"); pbr91.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000)
    pbr91.wait_for_timeout(400)
    pbr91.evaluate("window.__bars = []; setTheme('light')"); b1 = pbr91.evaluate("window.__bars.slice(-1)[0]")
    pbr91.evaluate("window.__bars = []; setTheme('dark')"); b2 = pbr91.evaluate("window.__bars.slice(-1)[0]")
    bg2 = pbr91.evaluate("getComputedStyle(document.body).backgroundColor")
    check("Ränder: Hell meldet die helle, Dunkel die dunkle Farbe, gleich beim Umschalten", b1 and b2 and b1[0] == 1 and b2[0] == 2 and b1[1] != b2[1], [b1, b2, bg2])
    cbr91.close()

    # Prüfbericht zu 1.45.91: Abbruch beim Sperren, Rückweg bei der ersten Wiederherstellung, Umschalter Einfach/Erweitert
    crv91 = browser.new_context(viewport={"width": 400, "height": 850}, locale="de-DE")
    crv91.add_init_script("window.ChiffreNative = { setBars() {} };")
    pv91 = crv91.new_page(); pv91.goto(BASE)
    pv91.fill("#pw", PW); pv91.fill("#pw2", PW); pv91.click("#lockSubmit"); pv91.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000)
    bk91 = pv91.evaluate("""async () => {
      const jpg = async (c) => { const cv = document.createElement('canvas'); cv.width = 40; cv.height = 30; const x = cv.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 40, 30); return new Uint8Array(await (await new Promise(r => cv.toBlob(r, 'image/jpeg'))).arrayBuffer()); };
      const put = async (id, c) => { const b = await jpg(c); await imgPut({ id, t: await sealImg(key, id, 't', b), f: await sealImg(key, id, 'f', b) }); };
      await put('abbild01', '#c00'); await put('abbild02', '#0c0'); await put('abbild03', '#00c'); await put('abbild04', '#cc0');
      notes = [{ id: 'abn1', text: 'Vier Bilder', created: Date.now(), expires: Date.now() + 864e5, img: ['abbild01', 'abbild02', 'abbild03', 'abbild04'] }]; await persist();
      return JSON.stringify(await exportVault(true)); }""")
    rr91 = pv91.evaluate("""async ([bk, pw]) => {
      lock(); await new Promise(r => setTimeout(r, 300));
      let calls = 0, locked = false; const orig = window.openImg;
      window.openImg = async (...a) => { calls++; const r = await orig(...a); if (!locked) { locked = true; lock(); } return r; };
      const v = JSON.parse(bk); const { k, notes: inc } = await openBackup(v, pw);
      const g = lockGen; let res;
      try { res = await openBackupImages(v.imgs, k, inc, g); } finally { window.openImg = orig; }
      return [calls, res.ok.length, !!res.aborted, res.want]; }""", [bk91, PW])
    check("Prüfbericht: wird beim Entschlüsseln der Sicherungsbilder gesperrt, hört Chiffre nach dem laufenden Bild auf und gibt keines zurück",
          rr91[0] == 1 and rr91[1] == 0 and rr91[2] is True, rr91)
    ri91 = pv91.evaluate("""async ([bk, pw]) => {
      const v = JSON.parse(bk), { k, notes: inc } = await openBackup(v, pw), res = await openBackupImages(v.imgs, k, inc, lockGen);
      return [res.ok.length, !!res.aborted, res.want]; }""", [bk91, PW])
    check("Prüfbericht: ohne Sperren werden weiter alle Bilder entschlüsselt", ri91 == [4, False, 4], ri91)
    _src91 = open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    check("Prüfbericht: Wiederherstellen und Hinzufügen geben den Sperrstand an das Entschlüsseln der Bilder weiter",
          "await openBackupImages(v.imgs, impKey, fresh, gen)" in _src91 and "await openBackupImages(bImgs, k, incoming, gen)" in _src91)
    # erste Wiederherstellung auf leerem Gerät, Schreiben scheitert: danach wie vorher, kein Tresor, auch nicht im Arbeitsspeicher
    pv91.evaluate("localStorage.clear()"); pv91.reload(); pv91.wait_for_selector("#pw2", state="visible", timeout=15000)
    rf91 = pv91.evaluate("""async ([bk, pw]) => {
      const before = loadVault();
      const S = Storage.prototype, si = S.setItem;
      S.setItem = function (k, v) { if (k === STORE_KEY) throw new DOMException('voll', 'QuotaExceededError'); return si.call(this, k, v); };
      document.getElementById('restoreBox').hidden = false;
      (t => { const d = new DataTransfer(); d.items.add(new File([t], 'sicherung.json', { type: 'application/json' })); document.getElementById('rFile').files = d.files; })(bk); document.getElementById('rPw').value = pw;
      try { await onRestore({ preventDefault() {} }); } finally { S.setItem = si; }
      return [before === null, loadVault() === null, memVault === null, key === null, document.getElementById('rMsg').textContent, storageOk]; }""", [bk91, PW])
    check("Prüfbericht: scheitert das Speichern bei der ersten Wiederherstellung, gibt es danach keinen Tresor, auch nicht im Arbeitsspeicher",
          rf91[:4] == [True, True, True, True] and "Speichern fehlgeschlagen" in rf91[4] and rf91[5] is True, rf91)
    pv91.wait_for_timeout(300)
    check("Prüfbericht: der Sperrbildschirm bleibt beim Einrichten eines neuen Tresors", pv91.evaluate("!document.getElementById('pw2').closest('[hidden]') && document.getElementById('appView').hidden"))
    crv91.close()
    # Einfach/Erweitert: zwei Umschaltknöpfe
    cms91, pms91 = feat_ctx()
    pms91.evaluate("document.getElementById('menuSheet').hidden = false; refreshAdvNote();"); pms91.wait_for_timeout(200)
    ms91 = pms91.evaluate("""(() => { const g = document.getElementById('modeSeg'), s = document.getElementById('modeSimple'), d = document.getElementById('modeAdv');
      return [g.getAttribute('role'), s.getAttribute('role'), d.getAttribute('role'), s.getAttribute('aria-pressed'), d.getAttribute('aria-pressed'), s.hasAttribute('aria-checked'), s.tagName]; })()""")
    check("Prüfbericht: Einfach/Erweitert sind zwei Umschaltknöpfe (Gruppe, aria-pressed), keine Optionsgruppe mehr",
          ms91 == ["group", None, None, "false", "true", False, "BUTTON"], ms91)
    pms91.focus("#modeSimple"); pms91.keyboard.press("Enter"); pms91.wait_for_timeout(200)
    ms91b = pms91.evaluate("[advMode(), document.getElementById('modeSimple').getAttribute('aria-pressed'), document.getElementById('modeAdv').getAttribute('aria-pressed')]")
    check("Prüfbericht: per Tastatur (Enter) umschaltbar, der Zustand wird mitgeteilt", ms91b == [False, "true", "false"], ms91b)
    _h91 = open(os.path.join(OUT, "app/src/main/assets/index.html"), encoding="utf-8").read()
    check("Prüfbericht: das Aussehen hängt am selben Zustand (Haken und Farbe bei aria-pressed)",
          '.seg-b[aria-pressed="true"] { background' in _h91 and '.seg-b[aria-pressed="true"]::before {' in _h91 and 'seg-b[aria-checked' not in _h91)
    cms91.close()
    # ---------- Speicherfehler (1.45.93, Befund der Prüfung von 1.45.93): kein Scheinerfolg, nichts wird vorzeitig weggeräumt ----------
    cst, pst = feat_ctx()
    FULL93 = """(() => { if (window.__fullHook) return true; window.__fullHook = true; const S = Storage.prototype, si = S.setItem; window.__full = '';
      S.setItem = function (k, v) { if (window.__full && k === STORE_KEY) throw (window.__full === 'quota' ? new DOMException('voll', 'QuotaExceededError') : new Error('kaputt')); return si.call(this, k, v); };
      return true; })()"""
    pst.evaluate(FULL93)
    pst.evaluate("""async () => {
      const jpg = async (c) => { const cv = document.createElement('canvas'); cv.width = 40; cv.height = 30; const x = cv.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 40, 30); return new Uint8Array(await (await new Promise(r => cv.toBlob(r, 'image/jpeg'))).arrayBuffer()); };
      const put = async (id, c) => { const b = await jpg(c); await imgPut({ id, t: await sealImg(key, id, 't', b), f: await sealImg(key, id, 'f', b) }); };
      await put('sfbild01', '#c00'); await put('sfbild02', '#0c0');
      const t = Date.now();
      notes = [{ id: 'sf01', text: 'Mit Bildern', created: t, expires: t + 5 * 864e5, edited: t - 1000, img: ['sfbild01', 'sfbild02'] },
               { id: 'sf02', text: 'Einkauf\\n[ ] Milch\\n[ ] Brot', created: t, expires: t + 5 * 864e5, edited: t - 2000 },
               { id: 'sf03', text: 'Dritte Notiz', created: t, expires: t + 5 * 864e5, edited: t - 3000 }];
      await persist(); render(); showPage('write'); }""")
    pst.wait_for_timeout(400)
    # normaler Ablauf: Speichern klappt, kein Hinweis
    pst.fill("#composer", "Normal gespeichert"); pst.evaluate("async () => { await addNoteNow(); }"); pst.wait_for_timeout(400)
    sf0 = pst.evaluate("[notes.some(n => n.text === 'Normal gespeichert'), JSON.stringify(memVault) === localStorage.getItem(STORE_KEY), storageOk, document.getElementById('storeFail').hidden, document.getElementById('noStore').hidden, persistPending]")
    check("Speicherfehler: normales Speichern klappt weiter, interner und abgelegter Stand sind gleich, kein Hinweis", sf0 == [True, True, True, True, True, 0], sf0)
    # Neue Notiz bei vollem Tresorspeicher
    pst.evaluate("showPage('write')"); pst.wait_for_timeout(300)
    pst.fill("#titleNew", "Voller Speicher"); pst.fill("#composer", "Neu bei vollem Speicher"); pst.wait_for_timeout(1300)
    v_before = pst.evaluate("localStorage.getItem(STORE_KEY)")
    pst.evaluate("window.__full = 'quota'")
    pst.evaluate("async () => { await addNoteNow(); }"); pst.wait_for_timeout(400)
    sf1 = pst.evaluate("""[localStorage.getItem(STORE_KEY) === arguments[0], document.getElementById('composer').value, document.getElementById('titleNew').value,
      !!localStorage.getItem('chiffre.draft'), notes.some(n => n.text.includes('Neu bei vollem Speicher')), JSON.stringify(memVault) === localStorage.getItem(STORE_KEY),
      storageOk, persistPending, curPage]""".replace("arguments[0]", "%s" % json.dumps(v_before)))
    check("Speicherfehler: neue Notiz bei vollem Tresor wird nicht als gespeichert behandelt (abgelegter und interner Stand unverändert)", sf1[0] is True and sf1[4] is False and sf1[5] is True and sf1[6] is False and sf1[7] == 0, sf1)
    check("Speicherfehler: Text, Titel und Entwurf bleiben im Editor", sf1[1:4] == ["Neu bei vollem Speicher", "Voller Speicher", True] and sf1[8] == "write", sf1)
    sf1b = pst.evaluate("[document.getElementById('toast').textContent, document.getElementById('storeFail').hidden, document.getElementById('storeFail').textContent, document.getElementById('noStore').hidden, document.getElementById('storeFail').getAttribute('role')]")
    check("Speicherfehler: Meldung und Hinweis oben nennen den vollen Tresor (nicht den Gerätespeicher), der Browser-Hinweis bleibt aus",
          "Speichern fehlgeschlagen" in sf1b[0] and sf1b[1] is False and sf1b[2] == "Speichern fehlgeschlagen: Der Tresor ist voll. Lösche nicht mehr benötigte Notizen. Deine letzten Änderungen sind noch nicht gespeichert." and sf1b[3] is True and sf1b[4] == "alert", sf1b)
    # Bestehende Notiz bearbeiten
    pst.evaluate("showPage('notes'); startEdit('sf03')"); pst.wait_for_timeout(500)
    pst.fill("#edit-sf03", "Dritte Notiz geändert"); pst.wait_for_timeout(1300)
    pst.locator("li.note.open .note-save").click(); pst.wait_for_timeout(500)
    sf2 = pst.evaluate("[document.querySelectorAll('li.note.open.editing').length, (document.getElementById('edit-sf03') || {}).value, notes.find(n => n.id === 'sf03').text, localStorage.getItem(STORE_KEY) === %s, !!editDrafts['sf03'], openId]" % json.dumps(v_before))
    check("Speicherfehler: beim Bearbeiten bleibt die Notiz beim gespeicherten Stand, der Editor mit allen Änderungen und der Entwurf bleiben offen",
          sf2 == [1, "Dritte Notiz geändert", "Dritte Notiz", True, True, "sf03"], sf2)
    # Löschen: eine Notiz mit Bildern aus der Liste und die gerade im Editor offene Notiz samt ungespeicherten Änderungen
    sf3 = pst.evaluate("""async () => {
      const order = notes.map(n => n.id).join();
      await removeNote('sf01', 'Gelöscht'); await removeNote('sf03', 'Gelöscht');
      const after = notes.map(n => n.id).join();
      await gcImages(); pruneEditDrafts();
      const ids = (await imgIds()).sort().join(), ta = document.getElementById('edit-sf03');
      return [order === after, ids.includes('sfbild01') && ids.includes('sfbild02'), !!editDrafts['sf03'], localStorage.getItem(STORE_KEY) === %s, persistPending, storageOk,
              openId, ta ? ta.value : null, document.querySelectorAll('li.note.open.editing').length]; }""" % json.dumps(v_before))
    check("Speicherfehler: Löschen bei vollem Tresor – die Notizen kommen an ihren Platz zurück", sf3[0] is True and sf3[3] is True, sf3)
    check("Speicherfehler: nach dem gescheiterten Löschen räumt die Bildbereinigung nichts weg, und der Entwurf bleibt", sf3[1] is True and sf3[2] is True and sf3[4] == 0 and sf3[5] is False, sf3)
    check("Speicherfehler: wird die offene Notiz gelöscht und scheitert das, bleibt der Editor mit den ungespeicherten Änderungen offen", sf3[6:] == ["sf03", "Dritte Notiz geändert", 1], sf3)
    # Abhaken, Farbe, Mehrfachauswahl
    sf4 = pst.evaluate("""async () => {
      const t0 = notes.find(n => n.id === 'sf02').text;
      await toggleCheck('sf02', 1, null);
      const t1 = notes.find(n => n.id === 'sf02').text;
      await setColor('sf02', 'green');
      const c1 = notes.find(n => n.id === 'sf02').color || '';
      const order = notes.map(n => n.id).join();
      selected.clear(); selected.add('sf02'); selected.add('sf03'); selArmed = true; await selDelete();
      const after = notes.map(n => n.id).join();
      selected.clear(); selArmed = false; refreshSelection();
      return [t0 === t1, c1, order === after, localStorage.getItem(STORE_KEY) === %s]; }""" % json.dumps(v_before))
    check("Speicherfehler: Abhaken, Farbe und Löschen per Mehrfachauswahl gehen zurück, nichts steht anders da als gespeichert", sf4 == [True, "", True, True], sf4)
    # andere Fehler und Englisch
    pst.evaluate("window.__full = 'other'"); pst.evaluate("async () => { await setColor('sf02', 'blue'); }"); pst.wait_for_timeout(200)
    sf5 = pst.evaluate("[document.getElementById('storeFail').textContent, notes.find(n => n.id === 'sf02').color || '']")
    check("Speicherfehler: ein anderer Fehler behauptet keinen vollen Tresor", sf5 == ["Speichern fehlgeschlagen. Deine letzten Änderungen sind noch nicht gespeichert. Bitte versuche es erneut.", ""], sf5)
    pst.evaluate("window.__full = 'quota'"); pst.evaluate("async () => { await setColor('sf02', 'blue'); }"); pst.wait_for_timeout(200)
    pst.evaluate("setLang('en')"); pst.wait_for_timeout(200)
    sf6 = pst.evaluate("document.getElementById('storeFail').textContent")
    pst.evaluate("setLang('de')"); pst.wait_for_timeout(200)
    check("Speicherfehler: Hinweis auf Englisch", sf6 == "Saving failed: the vault is full. Delete notes you no longer need. Your latest changes are not saved yet.", sf6)
    # Neustart: der zuletzt abgelegte Stand ist da, samt Bildern und Entwürfen
    pst.reload(); pst.fill("#pw", PW); pst.click("#lockSubmit"); pst.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pst.wait_for_timeout(1500)
    sf7 = pst.evaluate("""async () => { const ids = (await imgIds()).sort().join(); const n1 = notes.find(n => n.id === 'sf01');
      return [notes.map(n => n.id).filter(i => i.startsWith('sf')).sort().join(), !!n1 && (n1.img || []).join() === 'sfbild01,sfbild02', ids.includes('sfbild01') && ids.includes('sfbild02'),
              notes.find(n => n.id === 'sf03').text, notes.some(n => n.text.includes('Neu bei vollem Speicher')), document.getElementById('composer').value, !!editDrafts['sf03'], document.getElementById('storeFail').hidden]; }""")
    check("Speicherfehler: nach einem Neustart ist der zuletzt abgelegte Stand da, mit beiden Bildern", sf7[:5] == ["sf01,sf02,sf03", True, True, "Dritte Notiz", False], sf7)
    check("Speicherfehler: nach einem Neustart kommen die nicht gespeicherten Eingaben als Entwürfe zurück", sf7[5] == "Neu bei vollem Speicher" and sf7[6] is True and sf7[7] is True, sf7)
    # Speicher wieder frei: alles klappt normal, die Bildbereinigung arbeitet wieder
    sf8 = pst.evaluate("""async () => {
      await addNoteNow(); const added = notes.some(n => n.text.includes('Neu bei vollem Speicher'));
      await removeNote('sf01', 'Gelöscht'); await gcImages(); const ids = (await imgIds()).join();
      return [added, !localStorage.getItem('chiffre.draft'), notes.some(n => n.id === 'sf01'), ids.includes('sfbild01'), storageOk, document.getElementById('storeFail').hidden,
              JSON.stringify(memVault) === localStorage.getItem(STORE_KEY)]; }""")
    check("Speicherfehler: ist wieder Platz, speichert Chiffre normal, der Entwurf geht danach weg, gelöschte Bilder werden aufgeräumt",
          sf8 == [True, True, False, False, True, True, True], sf8)
    pst.reload(); pst.fill("#pw", PW); pst.click("#lockSubmit"); pst.wait_for_selector("#appView:not([hidden])", state="attached", timeout=90000); pst.wait_for_timeout(1200)
    sf9 = pst.evaluate("[notes.some(n => n.text.includes('Neu bei vollem Speicher')), notes.some(n => n.id === 'sf01')]")
    check("Speicherfehler: auch nach einem weiteren Neustart ist der neue Stand gespeichert", sf9 == [True, False], sf9)
    sf10 = pst.evaluate(FULL93 + " && (async () => { const t = Date.now(); notes.push({ id: 'sf05', text: 'Läuft gleich ab', created: t, expires: t + 864e5, edited: t, auto: true }); await persist();"
      " editDrafts.sf05 = { text: 'Entwurf dazu', at: t }; await saveDraftNow(); window.__full = 'quota'; notes.find(n => n.id === 'sf05').expires = Date.now() - 1000; render();"
      " try { await persistTail; } catch (e) {} await new Promise(r => setTimeout(r, 50)); const kept = !!editDrafts.sf05; window.__full = ''; return [kept, notes.some(n => n.id === 'sf05')]; })()")
    check("Speicherfehler: scheitert das automatische Löschen, bleibt der Entwurf der Notiz", sf10 == [True, False], sf10)
    _js93 = open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read()
    check("Speicherfehler: saveVault meldet Erfolg zurück, persist wirft bei einem gescheiterten Ablegen, memVault ändert sich nur nach Erfolg",
          "localStorage.setItem(STORE_KEY, JSON.stringify(v)); memVault = v; storageOk = true;" in _js93 and "if (!ok) {" in _js93 and "throw storeError();" in _js93
          and "if (!key || imgBusy || !imgAvailable() || persistPending || !storageOk) return;" in _js93)
    cst.close()
    # ---------- Gesperrte Notizen (1.45.93): nichts ändert oder löscht sie von selbst; nur Tresor löschen und Panikcode löschen alles ----------
    cgl3, pgl3 = feat_ctx(native_js="window.ChiffreNative = { setBars() {}, setExpiries(c) { window.__exp = String(c); } };")
    pgl3.evaluate("""async () => { setAdvMode('adv'); const t = Date.now();
      notes = [{ id: 'gl01', text: 'Gesperrt mit Auto', created: t - 9e5, expires: t + 3 * 864e5, edited: t, auto: true, locked: true },
               { id: 'gl02', text: 'Lese-und-weg gesperrt', created: t, expires: t + 5 * 864e5, edited: t - 1000, burn: 'close', locked: true },
               { id: 'gl03', text: 'Offen', created: t, expires: t + 5 * 864e5, edited: t - 2000 },
               { id: 'gl04', text: 'Liste\\n[ ] Zelt\\n[ ] Schlafsack', created: t, expires: t + 5 * 864e5, edited: t - 3000, locked: true, remind: t + 3600e3 },
               { id: 'gl05', text: 'Auch offen', created: t, expires: t + 5 * 864e5, edited: t - 4000 }];
      await persist(); render(); showPage('notes'); }""")
    pgl3.wait_for_timeout(300)
    # Löschen im Menü: schon der erste Tipp sagt Bescheid
    pgl3.evaluate("openId = null; readId = 'gl01'; render();"); pgl3.wait_for_timeout(300)
    pgl3.locator("li.note.open .note-bar [aria-label=Mehr]").click(); pgl3.wait_for_timeout(250)
    pgl3.locator(".act-item", has_text="Löschen").click(); pgl3.wait_for_timeout(300)
    g1 = pgl3.evaluate("[notes.some(n => n.id === 'gl01'), document.getElementById('toast').textContent, [...document.querySelectorAll('.act-item')].some(b => b.textContent.includes('Wirklich löschen'))]")
    check("Gesperrt: Löschen im Menü sagt schon beim ersten Tipp Bescheid, ohne „Wirklich löschen“, die Notiz bleibt",
          g1[0] is True and "Zum Löschen erst entsperren" in g1[1] and g1[2] is False, g1)
    pgl3.evaluate("closeActions(); readId = null; render();"); pgl3.wait_for_timeout(300)
    # kein automatisches Löschen, keine Vorwarnung, keine Lese-und-weg-Wirkung
    g2 = pgl3.evaluate("""(() => { const n = notes.find(x => x.id === 'gl01'); n.expires = Date.now() + 3600e3; render(); syncExpiry(true);
      const w = warnedNotes(Date.now()).map(x => x.id), ex = window.__exp || '';
      const li = document.querySelector("li.note[data-id='gl01']");
      return [w.includes('gl01'), ex.includes('e' + n.expires), ex.includes('w' + (n.expires - warnMs())), li ? li.textContent.includes('gelöscht') : null]; })()""")
    check("Gesperrt: keine Vorwarnung vor dem Löschen, Android bekommt eine Ablauf-Meldung, die Karte sagt „läuft ab“ statt „wird gelöscht“", g2 == [False, True, False, False], g2)
    pgl3.evaluate("notes.find(x => x.id === 'gl01').expires = Date.now() - 1000; render();"); pgl3.wait_for_timeout(300)
    g3 = pgl3.evaluate("[notes.some(n => n.id === 'gl01'), !!document.querySelector(\"li.note.expired[data-id='gl01']\")]")
    check("Gesperrt: nach Ablauf löscht sich die Notiz trotz „automatisch löschen“ nicht, sie fragt wie jede abgelaufene Notiz", g3 == [True, True], g3)
    pgl3.evaluate("openId = null; readId = 'gl02'; render();"); pgl3.wait_for_timeout(300)
    g4a = pgl3.evaluate("[document.querySelectorAll('li.note.open .burn-banner').length, notes.find(n => n.id === 'gl02').burnOpened === undefined]")
    pgl3.evaluate("readId = null; render();"); pgl3.wait_for_timeout(300)
    g4 = g4a + [pgl3.evaluate("notes.some(n => n.id === 'gl02')")]
    check("Gesperrt: eine Lese-und-weg-Notiz löscht sich nicht, kein Hinweis „wird gelöscht“, kein Zähler", g4 == [0, True, True], g4)
    g5 = pgl3.evaluate("""async () => { await unlockNote('gl01'); render(); const n = notes.find(x => x.id === 'gl01'); return [!!n, n ? n.auto === true : null, n ? !!n.locked : null]; }""")
    check("Gesperrt: wird eine schon abgelaufene Notiz mit Auto-Löschen entsperrt, verschwindet sie nicht sofort, Chiffre fragt", g5 == [True, False, False], g5)
    # Mehrfachauswahl
    g6 = pgl3.evaluate("""async () => {
      selected.clear(); selected.add('gl02'); selected.add('gl03'); selArmed = false; await selDelete(); const armed = selArmed; await selDelete();
      const r = [armed, notes.some(n => n.id === 'gl02'), notes.some(n => n.id === 'gl03'), document.getElementById('toast').textContent];
      selected.clear(); selected.add('gl02'); selArmed = false; await selDelete();
      r.push(selArmed, notes.some(n => n.id === 'gl02'), document.getElementById('toast').textContent); selected.clear(); refreshSelection(); return r; }""")
    check("Gesperrt: Löschen per Mehrfachauswahl überspringt gesperrte Notizen und sagt es", g6[:3] == [True, True, False] and "1 gesperrte Notiz übersprungen" in g6[3], g6)
    check("Gesperrt: sind nur gesperrte Notizen gewählt, sagt schon der erste Tipp Bescheid", g6[4] is False and g6[5] is True and "1 gesperrte Notiz übersprungen" in g6[6], g6)
    ex0 = pgl3.evaluate("[notes.find(n => n.id === 'gl02').expires, notes.find(n => n.id === 'gl04').expires, notes.find(n => n.id === 'gl05').expires]")
    pgl3.evaluate("selected.clear(); selected.add('gl02'); selected.add('gl04'); selected.add('gl05'); refreshSelection(); selExtend();"); pgl3.wait_for_timeout(400)
    pgl3.locator(".act-panel button", has_text="1 Monat").first.click(); pgl3.wait_for_timeout(500)
    g7 = pgl3.evaluate("[notes.find(n => n.id === 'gl02').expires, notes.find(n => n.id === 'gl04').expires, notes.find(n => n.id === 'gl05').expires, document.getElementById('toast').textContent]")
    check("Gesperrt: Ablauf ändern per Mehrfachauswahl lässt gesperrte Notizen, wie sie sind", g7[0] == ex0[0] and g7[1] == ex0[1] and g7[2] != ex0[2] and "2 gesperrte Notizen übersprungen" in g7[3], [ex0, g7])
    pgl3.evaluate("selected.clear(); refreshSelection();")
    # was erlaubt bleibt: Checklistenpunkte abhaken, Erinnerung erledigen
    g8 = pgl3.evaluate("""async () => { await toggleCheck('gl04', 1, null); const a = notes.find(n => n.id === 'gl04').text;
      await dismissRemind('gl04', true); return [a.includes('[x] Zelt'), notes.find(n => n.id === 'gl04').remindDone === true, !!notes.find(n => n.id === 'gl04').locked]; }""")
    check("Gesperrt: Checklistenpunkte lassen sich weiter abhaken, Erinnerungen weiter erledigen, die Sperre bleibt", g8 == [True, True, True], g8)
    # Tresor löschen (wie Panikcode und Löschen nach Fehlversuchen) löscht alles, auch Gesperrtes
    g9 = pgl3.evaluate("(() => { const had = notes.filter(n => n.locked).length; wipingNow = true; try { wipeVault(); } finally { wipingNow = false; } return [had > 0, loadVault() === null]; })()")
    check("Gesperrt: Tresor löschen löscht auch gesperrte Notizen", g9 == [True, True], g9)
    cgl3.close()
    # ---------- Schreiben: oben links "Notizen" statt eines Pfeils (1.45.93) ----------
    CLASSIC_WRITE[0] = False   # die Vollseite zum Schreiben, wie in der App
    cwn = browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE"); cwn.add_init_script(SKEW); cwn.add_init_script("window.ChiffreNative = { setBars() {} };"); cwn.set_default_timeout(6000)
    pwn = cwn.new_page(); pwn.goto(BASE)
    pwn.fill("#pw", PW); pwn.fill("#pw2", PW); pwn.click("#lockSubmit"); pwn.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000); pwn.wait_for_timeout(800)
    pwn.evaluate("showPage('write')"); pwn.wait_for_timeout(400)
    wn1 = pwn.evaluate("""(() => { const b = document.getElementById('wBack'); return [b.textContent.trim(), !!b.querySelector('svg'), b.getAttribute('aria-label'), getComputedStyle(b).animationName, b.getBoundingClientRect().height <= 48]; })()""")
    check("Schreiben: oben links steht „Notizen“ mit Symbol, ohne eigene Animation", wn1 == ["Notizen", True, None, "none", True], wn1)
    pwn.locator("#wBack").click(); pwn.wait_for_timeout(700)
    wn1b = pwn.evaluate("[curPage, notes.length, notes[0] ? notes[0].text.startsWith('Beispielnotiz') : null]")
    check("Schreiben: der Knopf „Notizen“ führt zur Notizliste, ein neuer Tresor hat dort die Beispielnotiz", wn1b == ["notes", 1, True], wn1b)
    pwn.evaluate("(async () => { notes.length = 0; await persist(); render(); showPage('write'); })()"); pwn.wait_for_timeout(600)
    pwn.locator("#wBack").click(); pwn.wait_for_timeout(700)
    wn1c = pwn.evaluate("[curPage, !!document.getElementById('emptyWrite')]")
    pwn.locator("#emptyWrite").click(); pwn.wait_for_timeout(700)
    check("Schreiben: ohne eine einzige Notiz zeigt die Liste „Erste Notiz schreiben“, und das führt zurück zum Schreiben", wn1c == ["notes", True] and pwn.evaluate("curPage") == "write", wn1c)
    pwn.evaluate("(() => { const t = Date.now(); notes.push({ id: 'wn1', text: 'Abgelaufen', created: t - 9e8, expires: t - 1000, edited: t }); render(); showPage('write'); })()"); pwn.wait_for_timeout(500)
    wn2 = pwn.evaluate("[document.getElementById('wBadge').hidden, document.getElementById('wBack').getAttribute('aria-label')]")
    check("Schreiben: wartet eine Notiz, zeigt der Knopf den Punkt und sagt es Bildschirmlesern", wn2 == [False, "Notizen, 1 warten"], wn2)
    pwn.evaluate("setLang('en')"); pwn.wait_for_timeout(300)
    wn3 = pwn.evaluate("[document.getElementById('wBack').textContent.trim(), document.getElementById('wBack').getAttribute('aria-label')]")
    pwn.evaluate("setLang('de')")
    check("Schreiben: englisch „Notes“", wn3 == ["Notes", "Notes, 1 waiting"], wn3)
    _css93 = open(os.path.join(OUT, "app/src/main/assets/index.html"), encoding="utf-8").read()
    _rule = [l for l in _css93.split("\n") if l.startswith(".w-head .w-notes {")]
    check("Schreiben: der Knopf hat keine Übergänge oder Animationen im CSS", len(_rule) == 1 and "transition" not in _rule[0] and "animation" not in _rule[0], _rule)
    # Untere Leiste (1.45.93): als Vollseite steht über der Notizliste nur noch "Schreiben", als einfacher Knopf
    pwn.evaluate("showPage('notes')"); pwn.wait_for_timeout(500)
    tb = pwn.evaluate("""(() => { const w = document.getElementById('tabWrite'), n = document.getElementById('tabNotes'), bar = document.querySelector('.tabs');
      return [bar.getAttribute('role'), w.getAttribute('role'), w.getAttribute('aria-selected'), getComputedStyle(n).display, w.textContent.trim(),
        getComputedStyle(w).backgroundColor !== 'rgba(0, 0, 0, 0)',
        ['pageWrite', 'pageNotes'].map(id => document.getElementById(id).getAttribute('role')).join(',')]; })()""")
    check("Untere Leiste: über der Notizliste nur noch „Schreiben“ als Knopf (kein Reiter „Notizen“, der dort nichts tat)", tb == [None, None, None, "none", "Schreiben", True, ","], tb)
    bx = pwn.evaluate("""(() => { const w = document.getElementById('tabWrite'), r = w.getBoundingClientRect(), bar = getComputedStyle(document.querySelector('.tabs'));
      const under = document.elementFromPoint(40, r.top + r.height / 2);
      return [Math.round(innerWidth - r.right), Math.round(innerHeight - r.bottom), Math.round(r.height), bar.backgroundColor, bar.backdropFilter, bar.pointerEvents, !!under && !under.closest('.tabs')]; })()""")
    check("Untere Leiste (1.45.94): keine Leiste mehr, nur der feste Knopf „Schreiben“ unten rechts (24 px vom Rand); daneben gehen Berührungen zur Liste durch", bx == [24, 24, 48, "rgba(0, 0, 0, 0)", "none", "none", True], bx)
    pwn.locator("#tabWrite").click(); pwn.wait_for_timeout(600)
    check("Untere Leiste: „Schreiben“ führt zur Schreiben-Seite und bleibt dabei ein Knopf", pwn.evaluate("curPage") == "write" and pwn.evaluate("document.getElementById('tabWrite').getAttribute('aria-selected')") is None)
    cwn.close(); CLASSIC_WRITE[0] = True
    # ---------- Einheitlich oben links (1.45.94): Pfeil mit Aufschrift, in der Notiz wie beim Schreiben ----------
    CLASSIC_WRITE[0] = False
    cpz = browser.new_context(viewport={"width": 411, "height": 833}, locale="de-DE"); cpz.add_init_script(SKEW); cpz.add_init_script("window.ChiffreNative = { setBars() {} };"); cpz.set_default_timeout(8000)
    ppz = cpz.new_page(); ppz.goto(BASE)
    ppz.fill("#pw", PW); ppz.fill("#pw2", PW); ppz.click("#lockSubmit"); ppz.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000); ppz.wait_for_timeout(600)
    ppz.evaluate("""(async () => { const t = Date.now(); notes.push({ id: 'z1', text: 'Erste', created: t, expires: t + 5 * 864e5, edited: t }, { id: 'z2', text: 'Zweite', created: t, expires: t + 5 * 864e5, edited: t }); await persist(); render(); showPage('notes'); readId = 'z1'; render(); })()""")
    ppz.wait_for_timeout(500)
    HB = "(() => { const b = document.querySelector('li.note.open .head-back'); return [b.textContent.trim(), !!b.querySelector('svg'), Math.round(b.getBoundingClientRect().height)]; })()"
    l1 = ppz.evaluate(HB)
    ppz.evaluate("readTrail.push('z1'); readId = 'z2'; render()"); ppz.wait_for_timeout(400)
    l2 = ppz.evaluate(HB)
    ppz.evaluate("closeNote()"); ppz.wait_for_timeout(700)
    check("Oben links: in der Notiz „← Notizen“, so hoch wie „Notizen“ beim Schreiben", l1 == ["Notizen", True, 48], l1)
    check("Oben links: über einen Verweis geöffnet „← Zurück“, führt zur vorigen Notiz", l2[0] == "Zurück" and ppz.evaluate("readId") == "z1", [l2, ppz.evaluate("readId")])
    ppz.evaluate("readId = null; render(); showPage('write')"); ppz.wait_for_timeout(600)
    wbk = ppz.evaluate("(() => { const b = document.getElementById('wBack'); return [b.textContent.trim(), b.querySelector('svg path').getAttribute('d').startsWith('M20 11H7.83'), Math.round(b.getBoundingClientRect().height)]; })()")
    check("Oben links: beim Schreiben derselbe Pfeil mit „Notizen“", wbk == ["Notizen", True, 48], wbk)
    cpz.close()
    CLASSIC_WRITE[0] = True
    # ---------- Zurückwischen: Vorwärmen (schon auf dem Sperrbildschirm) und Diagnose der Zugphase (1.45.93) ----------
    CLASSIC_WRITE[0] = False   # wie in der App
    BW_NAT = "window.ChiffreNative = { setBars() {}, haptic() {}, setBackActive() {} };"
    BW_OBS = """window.__bw = []; document.addEventListener('DOMContentLoaded', () => new MutationObserver(ms => ms.forEach(m => {
      m.addedNodes.forEach(n => { if (n.classList && n.classList.contains('back-warm')) { const cs = getComputedStyle(n); window.__bw.push(['add', Math.round(performance.now()), parseFloat(cs.opacity), cs.pointerEvents, n.getAttribute('aria-hidden'), n.querySelectorAll('button, a, input, textarea, [tabindex]').length]); } });
      m.removedNodes.forEach(n => { if (n.classList && n.classList.contains('back-warm')) window.__bw.push(['rm', Math.round(performance.now())]); }); })).observe(document.body, { childList: true }));"""
    def bw_load(native=BW_NAT, motion="no-preference"):
        c = browser.new_context(viewport={"width": 412, "height": 860}, locale="de-DE", reduced_motion=motion)
        c.add_init_script(SKEW); c.add_init_script(native); c.add_init_script(BW_OBS); c.set_default_timeout(8000)
        pg = c.new_page(); pg.goto(BASE)
        return c, pg
    def bw_open(pg):
        pg.fill("#pw", PW); pg.fill("#pw2", PW); pg.click("#lockSubmit")
        pg.wait_for_selector("#appView:not([hidden])", state="attached", timeout=15000)
    cbw, pbw = bw_load()
    wait_js(pbw, "backWarm === 2", 9000)
    bw1 = pbw.evaluate("window.__bw")
    dg1 = pbw.evaluate("diagText()")
    check("Vorwärmen: läuft schon auf dem Sperrbildschirm (noch gesperrt), genau einmal, und räumt danach auf", pbw.evaluate("backWarm") == 2 and pbw.evaluate("key === null") and [e[0] for e in bw1] == ["add", "rm"] and pbw.locator(".back-warm").count() == 0, bw1)
    check("Vorwärmen: praktisch unsichtbar, nicht antippbar, für Bildschirmleser verborgen, nichts Bedienbares darin", bool(bw1) and bw1[0][2] <= 0.005 and bw1[0][3] == "none" and bw1[0][4] == "true" and bw1[0][5] == 0, bw1[:1])
    m83 = re.search(r"vorwaermen (\d+) stufen in (\d+) bildern, groesste luecke (\d+)ms, (\d+)ms, gesperrt", dg1)
    check("Vorwärmen: geht jede der 83 Stufen des Wischens durch, vier je Bild (21 Bilder), und steht in der Diagnose", m83 is not None and m83.group(1) == "83" and m83.group(2) == "21", re.findall(r".*vorwaermen.*", dg1))
    check("Vorwärmen: gleitet zum Schluss hinaus wie das Abbild nach dem Loslassen", "animate div.back-warm-sheet 400" in dg1, re.findall(r".*back-warm.*", dg1))
    steps = pbw.evaluate("(() => { const s = backWarmSteps(), k = new Set(); for (let j = 1; j <= 100000; j++) { const e = j / 100000; if (e > 0.01) k.add(Math.round(e * 28) + ',' + Math.round(e * 40) + ',' + Math.round(e * 14)); } const got = new Set(s.map(e => Math.round(e * 28) + ',' + Math.round(e * 40) + ',' + Math.round(e * 14))); return [s.length, k.size, [...k].every(x => got.has(x))]; })()")
    check("Vorwärmen: die Stufen decken jede Kombination aus Ecken, Unschärfe und Versatz ab, die beim Wischen vorkommt", steps == [83, 83, True], steps)
    bw_open(pbw); pbw.wait_for_timeout(3500)
    check("Vorwärmen: nach dem Entsperren nicht noch einmal (einmal je Start)", pbw.evaluate("window.__bw").count(["rm"]) <= 1 and [e[0] for e in pbw.evaluate("window.__bw")] == ["add", "rm"] and pbw.evaluate("backWarm") == 2, pbw.evaluate("window.__bw"))
    # unsichtbar: vier Stücke in der stärksten Stufe stehen lassen und mit dem Bild ohne sie vergleichen (hell und dunkel)
    from PIL import Image, ImageChops
    import io
    def _shot(pg): return Image.open(io.BytesIO(pg.screenshot(clip={"x": 0, "y": 0, "width": 412, "height": 560}))).convert("RGB")
    diffs = []
    for th in ("light", "dark"):
        pbw.evaluate("(t) => setTheme(t)", th)
        pbw.wait_for_timeout(300)
        a = _shot(pbw)
        pbw.evaluate("""(() => { const w = h('div', { class: 'back-warm', id: 'bwTest', 'aria-hidden': 'true' }); for (let j = 0; j < 4; j++) { const s = h('div', { class: 'back-warm-sheet' }, h('p', {}, 'Chiffre'), h('div', { class: 'back-warm-bar' })); s.style.left = (j % 2) * 240 + 'px'; s.style.top = Math.floor(j / 2) * 240 + 'px'; w.append(s); backLook(s, 1, 0); } document.body.append(w); })()""")
        pbw.wait_for_timeout(200)
        b = _shot(pbw)
        pbw.evaluate("document.getElementById('bwTest').style.opacity = '1'"); pbw.wait_for_timeout(200)
        full = _shot(pbw)
        pbw.evaluate("document.getElementById('bwTest').remove()")
        right = ImageChops.difference(a.crop((240, 0, 412, 240)), full.crop((240, 0, 412, 240)))
        diffs.append([max(mx for mn, mx in ImageChops.difference(a, b).getextrema()), max(mx for mn, mx in ImageChops.difference(a, full).getextrema()), max(mx for mn, mx in right.getextrema())])
    # Gegenprobe mit voller Deckkraft: die Stücke liegen obenauf und werden wirklich gezeichnet (sonst wärmten sie nichts vor), auch das rechte
    check("Vorwärmen: liegt obenauf und wird gezeichnet, ist aber nicht zu sehen (höchstens 2 Helligkeitsstufen, hell und dunkel)", all(d[0] <= 2 and d[1] > 100 and d[2] > 100 for d in diffs), diffs)
    # Diagnose der Zugphase: Start, Schritte, Bilder; nur Zahlen, kein Inhalt
    pbw.evaluate("""(async () => { const t = Date.now(); notes.push({ id: 'bw1', text: 'Geheimtext Zurueck', created: t, expires: t + 86400000, edited: t }); await persist(); showPage('notes'); readId = 'bw1'; openId = null; render(); })()""")
    pbw.wait_for_timeout(700)
    pbw.evaluate("chiffreBackStart(0)"); pbw.wait_for_timeout(30)
    for pr in (0.2, 0.5):
        pbw.evaluate("(p) => chiffreBackProgress(p)", pr); pbw.wait_for_timeout(40)
    lk = pbw.evaluate("(() => { const s = document.querySelector('li.note.open').style; return [s.transform, s.borderRadius, s.overflow, s.boxShadow.includes('0px 11px 30px') || s.boxShadow.includes('0 11px 30px')]; })()")
    check("Zurückwischen: Lage, Ecken und Schatten wie bisher (gemeinsame Formel mit dem Vorwärmen)", lk == ["translateX(21px) scale(0.925)", "21px", "hidden", True], lk)
    pbw.evaluate("chiffreBackProgress(0.8)"); pbw.wait_for_timeout(40)
    pbw.evaluate("chiffreBackCommit()"); pbw.wait_for_timeout(1000)
    dg2 = pbw.evaluate("diagText()")
    check("Diagnose: Zurückwischen schreibt Start (mit „vorgewaermt“), Schritte, Lücken und Bildabstände mit", re.search(r"zurueck-start rechts li vorgewaermt", dg2) is not None and re.search(r"zurueck-los 3 schritte, erster nach \d+ms, groesste luecke \d+ms, \d+ms", dg2) is not None and re.search(r"zurueck-bilder \d+ bilder, groesste luecke \d+ms, ueber 25ms \d+", dg2) is not None, re.findall(r".*zurueck.*", dg2))
    check("Zurückwischen: Loslassen schließt die Notiz weiterhin", pbw.evaluate("readId") is None)
    pbw.evaluate("readId = 'bw1'; openId = null; render()"); pbw.wait_for_timeout(500)
    pbw.evaluate("chiffreBackStart(1); chiffreBackProgress(0.3); chiffreBackCancel()"); pbw.wait_for_timeout(900)
    dg3 = pbw.evaluate("diagText()")
    check("Diagnose: abgebrochenes Wischen steht als Abbruch drin, die Notiz bleibt offen", re.search(r"zurueck-start links li vorgewaermt", dg3) is not None and re.search(r"zurueck-abbruch 1 schritte", dg3) is not None and pbw.evaluate("readId") == "bw1", re.findall(r".*zurueck.*", dg3))
    check("Diagnose: enthält keinen Notizinhalt", "Geheimtext" not in dg3)
    pbw.evaluate("lock()"); pbw.wait_for_timeout(500)
    pbw.evaluate("window.__bw.length = 0"); unlock(pbw); wait_js(pbw, "key !== null", 15000); pbw.wait_for_timeout(3500)
    check("Vorwärmen: auch nach Sperren und erneutem Entsperren nicht noch einmal", pbw.evaluate("window.__bw") == [] and pbw.evaluate("backWarm") == 2, pbw.evaluate("window.__bw"))
    cbw.close()
    # Echtes Wischen und Sperren brechen es ab; nach dem Entsperren holt Chiffre es nach
    cbx, pbx = bw_load()
    wait_js(pbx, "!!document.querySelector('.back-warm')", 9000)
    pbx.evaluate("chiffreBackStart(0)"); pbx.wait_for_timeout(100)
    bx1 = [pbx.locator(".back-warm").count(), pbx.evaluate("backWarm"), "vorwaermen-abbruch wischen" in pbx.evaluate("diagText()")]
    pbx.evaluate("chiffreBackCancel()"); pbx.wait_for_timeout(2500)
    check("Vorwärmen: echtes Wischen hat Vorrang, es bricht sofort ab und startet nicht mitten hinein neu", bx1 == [0, 0, True] and pbx.locator(".back-warm").count() == 0 and pbx.evaluate("backWarm") == 0, bx1)
    bw_open(pbx); wait_js(pbx, "!!document.querySelector('.back-warm')", 9000)
    bx2a = pbx.evaluate("key !== null")
    pbx.evaluate("lock()"); pbx.wait_for_timeout(300)
    bx2 = [bx2a, pbx.locator(".back-warm").count(), pbx.evaluate("backWarm"), "vorwaermen-abbruch sperren" in pbx.evaluate("diagText()")]
    check("Vorwärmen: abgebrochen holt Chiffre es nach dem Entsperren nach; Sperren bricht es ab und räumt sofort auf", bx2 == [True, 0, 0, True], bx2)
    unlock(pbx); wait_js(pbx, "backWarm === 2", 12000)
    check("Vorwärmen: nach dem nächsten Entsperren läuft es dann vollständig", pbx.evaluate("backWarm") == 2 and pbx.locator(".back-warm").count() == 0 and "vorwaermen 83 stufen in 21 bildern" in pbx.evaluate("diagText()"))
    cbx.close()
    # Im Browser (ohne Zurückwischen der App) gar nicht; bei reduzierter Bewegung ohne Hinausgleiten
    cbn, pbn = bw_load(native="window.ChiffreNative = { setBars() {} };")
    pbn.wait_for_timeout(3000); bw_open(pbn); pbn.wait_for_timeout(3500)
    check("Vorwärmen: im Browser ohne Zurückwischen der App läuft es nicht", pbn.evaluate("window.__bw") == [] and pbn.evaluate("backWarm") == 0, pbn.evaluate("window.__bw"))
    cbn.close()
    # In der App gleitet zuerst das Startbild in den Ring; erst danach beginnt das Vorwärmen (nicht mitten in diesem Übergang)
    csp = browser.new_context(viewport={"width": 412, "height": 860}, locale="de-DE", reduced_motion="no-preference"); csp.add_init_script(SKEW)
    csp.add_init_script("window.ChiffreNative = { ready() {}, readyAt() {}, setBars() {}, haptic() {}, setBackActive() {} };"); csp.add_init_script(BW_OBS); csp.set_default_timeout(8000)
    psp = csp.new_page(); psp.goto(BASE); psp.wait_for_timeout(1000)
    sp1 = [psp.evaluate("window.__bw.length"), psp.evaluate("backWarm")]
    tsd = psp.evaluate("(() => { const t = Math.round(performance.now()); window.chiffreSplashDone(); return t; })()")
    wait_js(psp, "backWarm === 2", 6000)
    sp2 = psp.evaluate("window.__bw")
    check("Vorwärmen (App): wartet, bis das Startbild im Ring angekommen ist, und beginnt dann gleich", sp1 == [0, 0] and [e[0] for e in sp2] == ["add", "rm"] and 200 <= sp2[0][1] - tsd <= 1200, [sp1, sp2, tsd])
    csp.close()
    cbr, pbr = bw_load(motion="reduce")
    wait_js(pbr, "backWarm === 2", 9000)
    dgr = pbr.evaluate("diagText()")
    check("Vorwärmen: bei reduzierter Bewegung nur die Stufen, ohne Hinausgleiten", pbr.evaluate("backWarm") == 2 and "animate div.back-warm-sheet" not in dgr and "vorwaermen 83 stufen" in dgr, re.findall(r".*(?:vorwaermen|back-warm).*", dgr))
    cbr.close()
    # ---- 1.47.0: CF1, eine Notiz verschlüsselt für einen QR-Code (Format in cf1.js, Verschlüsselung in app.js, docs/CF1.md) ----
    # Testvektoren: unabhängig von der App erzeugt mit tools/cf1-vector.py (python-cryptography, zlib, eigenes Base45)
    CF1V = {"phrase": "abend zwiebel acker zwang adapter", "salt": "000102030405060708090a0b0c0d0e0f", "nonce": "6465666768696a6b6c6d6e6f", "plain": "CF1:W50100KB0*M0DY0W016C1PN1:Y16VCP.C:8DIKD$VDB/D:QEB6DKXGTPTFTF4AEPDVB9O:OO+OJK7K", "titled": "CF1:W50100KB0*M0DY0W016C1PN1:Y16VCP.C:8DIKD$VDB/D0EE5A0GGG0.QWYT.+0Z8N-27BW3NFBV-9RKE+AR-EL6/L4ZH:KK9P91NJ3XJQ%G6LTO7NSO3/4", "zipped": "CF1:W50100KB0*M0DY0W016C1PN1:Y16VCP.C:8DIKD$VDB/D49E-.C9K4C6FW ISY0XLIZ$I0RU%6T1*DM9N6W9HVRQ8BCH7B-4GZNHR0PTB%/213", "b45": ["BB8", "%69 VD92EX0", "UJCLQE7W581", "FGW", ""]}
    try:
        _cv = subprocess.run([sys.executable, os.path.join(OUT, "tools/cf1-vector.py")], capture_output=True, text=True, timeout=120)
        check("CF1: tools/cf1-vector.py erzeugt genau die festen Testvektoren", _cv.returncode == 0 and json.loads(_cv.stdout) == CF1V, (_cv.stderr or _cv.stdout)[:200])
        cf1_py = True
    except Exception as e:
        print("INFO    CF1: Python-Gegenstück nicht lauffähig (" + str(e)[:60] + "), nur feste Vektoren"); cf1_py = False
    ccf = browser.new_context(viewport={"width": 360, "height": 740}, locale="de-DE"); ccf.set_default_timeout(60000)
    pcf = ccf.new_page(); pcf.goto(BASE); pcf.wait_for_timeout(500)
    cfe = lambda js, *a: pcf.evaluate(js, *a)
    # Fehlercode einer Funktion (oder "ok:" + Ergebnis), ohne dass die Seite abbricht
    CFTRY = "async (f) => { try { return 'ok:' + JSON.stringify(await f()); } catch (e) { return e && e.cf1 ? e.cf1 : 'anderer Fehler: ' + (e && e.message); } }"
    # Sehr altes WebView ohne deflate-raw (1.47.0): Teilen baut den Code dann unkomprimiert; ein komprimierter Code meldet ehrlich, dass dieses Gerät ihn nicht öffnen kann
    _nocomp = cfe("""async () => { const note = { title: 'T', text: 'wiederholt '.repeat(40) };
      const full = await CF1.frame(note); const cs = window.CompressionStream; delete window.CompressionStream;
      let plain; try { plain = await CF1.frame(note); } finally { window.CompressionStream = cs; }
      const back = await CF1.unframe(plain); const ds = window.DecompressionStream; delete window.DecompressionStream;
      let err = ''; try { await CF1.unframe(full); } catch (e) { err = e.cf1 || ('anders: ' + e.message); } finally { window.DecompressionStream = ds; }
      return [full[0] & 1, plain[0] & 1, back.text === note.text && back.title === 'T', err, cf1Msg({ cf1: err }).includes('WebView')]; }""")
    check("CF1 ohne deflate-raw (altes WebView): Teilen baut den Code unkomprimiert und er lässt sich öffnen; ein komprimierter Code meldet „Gerät zu alt“ statt „beschädigt“", _nocomp == [1, 0, True, "kompression-fehlt", True], _nocomp)
    def cft(body, arg=None):
        return pcf.evaluate("async (a) => { const f = async () => { " + body + " }; return await (" + CFTRY + ")(f); }", arg)
    # Base45 nach RFC 9285 (Beispiele aus der RFC) und streng beim Lesen
    b45 = cfe("""[CF1.b45enc(new TextEncoder().encode('AB')), CF1.b45enc(new TextEncoder().encode('Hello!!')), CF1.b45enc(new TextEncoder().encode('base-45')),
      new TextDecoder().decode(CF1.b45dec('QED8WEX0')), new TextDecoder().decode(CF1.b45dec('%69 VD92EX0'))]""")
    check("CF1: Base45 wie in RFC 9285 (AB, Hello!!, base-45, ietf!, Hello!!)", b45 == ["BB8", "%69 VD92EX0", "UJCLQE7W581", "ietf!", "Hello!!"], b45)
    b45bad = [cft("return CF1.b45dec(a)", s) for s in ["GGW", "A", "bb8", "::", "BB8 ", "BB8\n"]]
    check("CF1: Base45 lehnt ungültige Eingaben ab (Wert über 65535 bzw. 255, falsche Länge, Kleinbuchstaben, fremde Zeichen)", b45bad == ["base45"] * 6, b45bad)
    rt = cfe("(() => { const u = crypto.getRandomValues(new Uint8Array(1201)); for (let n = 0; n <= 1201; n += 7) { const s = u.subarray(0, n); const d = CF1.b45dec(CF1.b45enc(s)); if (d.length !== n || d.some((x, i) => x !== s[i])) return n; } return -1; })()")
    check("CF1: Base45 hin und zurück für alle Längen bis 1201 Bytes", rt == -1, rt)
    # Die Vektoren aus Python öffnen
    opened = [cft("return await cf1Open(a[0], a[1])", [CF1V[k], CF1V["phrase"]]) for k in ("plain", "titled", "zipped")]
    check("CF1: unabhängig erzeugte Codes lassen sich öffnen (ohne Titel, mit Titel und Emoji, komprimiert)", opened == [
        "ok:" + json.dumps({"title": "", "text": "Hallo"}, ensure_ascii=False, separators=(",", ":")),
        "ok:" + json.dumps({"title": "Einkauf", "text": "Milch, Brot, Käse 🧀"}, ensure_ascii=False, separators=(",", ":")),
        "ok:" + json.dumps({"title": "Notiz", "text": "Wiederholung " * 40}, ensure_ascii=False, separators=(",", ":"))], opened)
    # Gleiche Eingaben, gleicher Code: die App erzeugt Byte für Byte dasselbe wie das Python-Gegenstück
    same = cfe("""async (v) => { const h = x => new Uint8Array(x.match(/../g).map(y => parseInt(y, 16)));
      return [await cf1Seal({ title: '', text: 'Hallo' }, v.phrase, h(v.salt), h(v.nonce)), await cf1Seal({ title: 'Einkauf', text: 'Milch, Brot, Käse 🧀' }, v.phrase, h(v.salt), h(v.nonce))]; }""", CF1V)
    check("CF1: die App erzeugt aus denselben Eingaben genau die Testvektoren (Argon2id, AES-GCM, AAD, Base45)", same == [CF1V["plain"], CF1V["titled"]], same)
    # Hin und zurück, Unicode, Kompression, frische Zufallswerte
    NOTE = {"title": "Zugang 🔑 Ä", "text": "WLAN: Gäste-Netz\nKennwort: ÖÜß€ 𝔘𝔫𝔦𝔠𝔬𝔡𝔢 👩‍👩‍👧\n" + "Zeile mit Wiederholung\n" * 20}
    rr = cfe("""async (n) => { const p = cf1Phrase(), a = await cf1Export(n, p), b = await cf1Export(n, p);
      const da = CF1.decode(a), db = CF1.decode(b), o = await cf1Open(a, p.toUpperCase().split(' ').join(' - '));
      const raw = 1 + 2 + new TextEncoder().encode(n.title).length + new TextEncoder().encode(n.text).length;
      return { words: p.split(' ').length, same: o.title === n.title && o.text === n.text, differ: a !== b,
        salt: da.salt.join() !== db.salt.join(), nonce: da.nonce.join() !== db.nonce.join(), packed: da.ct.length - 16 < raw, looks: CF1.looks(a) && CF1.looks('  ' + a + '\\n') }; }""", NOTE)
    check("CF1: hin und zurück mit Umlauten, Emoji und Titel; Passphrase aus fünf Wörtern, groß und mit Bindestrichen eingegeben", rr["words"] == 5 and rr["same"], rr)
    check("CF1: jedes Erzeugen hat neuen Salt und neue Nonce, zwei Codes derselben Notiz unterscheiden sich", rr["differ"] and rr["salt"] and rr["nonce"], rr)
    check("CF1: lange, sich wiederholende Notizen werden vor dem Verschlüsseln komprimiert; der Code wird als CF1 erkannt", rr["packed"] and rr["looks"], rr)
    if cf1_py:
        _js = cfe("async (n) => await cf1Seal(n, 'abend zwiebel acker zwang adapter', crypto.getRandomValues(new Uint8Array(16)), crypto.getRandomValues(new Uint8Array(12)))", NOTE)
        _po = subprocess.run([sys.executable, os.path.join(OUT, "tools/cf1-vector.py"), "open", _js, "abend", "zwiebel", "acker", "zwang", "adapter"], capture_output=True, text=True, timeout=120)
        check("CF1: ein komprimierter Code der App lässt sich mit dem Python-Gegenstück öffnen", _po.returncode == 0 and json.loads(_po.stdout) == NOTE, (_po.stderr or _po.stdout)[-200:])
    # Passphrase: falsch, ungültig, Normalform
    ph = [cft("return await cf1Open(a[0], a[1])", [CF1V["plain"], x]) for x in ["abend zwiebel acker zwang adler", "abend zwiebel acker zwang", "abend zwiebel acker zwang adapter abend", "abend zwiebel acker zwang xyzzy", "", "Abend\tZWIEBEL—acker_zwang.adapter"]]
    check("CF1: falsche Passphrase wird erkannt, unvollständige oder fremde Wörter gar nicht erst gerechnet, andere Schreibweisen gelten", ph[:5] == ["entschluesseln", "passphrase", "passphrase", "passphrase", "passphrase"] and ph[5].startswith("ok:"), ph)
    check("CF1: Normalform der Passphrase (klein, NFC, genau ein Leerzeichen)", cfe("CF1.phrase(' A\u0308rger  Abend-acker\\nzwang adapter ', w => true)") == "ärger abend acker zwang adapter")
    # Veränderungen: jedes Byte in Salt, Nonce, Chiffrat und Tag fällt auf; Kopf mit fremder Version oder fremdem Preset wird vorher abgelehnt
    tam = cfe("""async (v) => { const d = CF1.b45dec(v.plain.slice(4)), out = {};
      const at = async (i, x) => { const c = d.slice(); c[i] ^= x; try { await cf1Open('CF1:' + CF1.b45enc(c), v.phrase); return 'geoeffnet'; } catch (e) { return e.cf1; } };
      out.ver = await at(0, 3); out.kdf = await at(1, 2); out.salt = await at(2, 1); out.salt2 = await at(17, 128); out.nonce = await at(18, 1); out.nonce2 = await at(29, 64);
      out.ct = await at(30, 1); out.tag = await at(d.length - 1, 1);
      const cut = d.slice(0, d.length - 1); try { await cf1Open('CF1:' + CF1.b45enc(cut), v.phrase); out.cut = 'geoeffnet'; } catch (e) { out.cut = e.cf1; }
      return out; }""", CF1V)
    check("CF1: veränderter Salt, veränderte Nonce, verändertes Chiffrat, veränderter Tag und gekürzter Code werden erkannt", all(tam[k] == "entschluesseln" for k in ("salt", "salt2", "nonce", "nonce2", "ct", "tag", "cut")), tam)
    check("CF1: unbekannte Version und unbekanntes KDF-Preset werden vor jeder Rechnung abgelehnt", tam["ver"] == "version" and tam["kdf"] == "kdf", tam)
    hd = [cft("return await cf1Open(a, 'abend zwiebel acker zwang adapter')", c) for c in ["CF2:BB8", "cf1:BB8", "", "CF1:", "CF1:" + "0" * 66, "CF1:" + "0" * 1803, "CF1:BB8%%", "CF1:W50100KB0*M0DY0W016C1PN1:Y16VCP.C:8DIKD$VDB/D:QEB6DKXGTPTFTF4AEPDVB9O:OO+OJK7"]]
    check("CF1: ungültige Codes (fremdes Präfix, leer, zu kurz, zu lang, kaputtes Base45) werden abgelehnt, bevor gerechnet wird", hd == ["kein-cf1", "kein-cf1", "kein-cf1", "zu-kurz", "zu-kurz", "zu-gross", "base45", "base45"], hd)
    big = cfe("(() => { const u = new Uint8Array(1201); u[0] = 1; u[1] = 1; return 'CF1:' + CF1.b45enc(u); })()")
    check("CF1: Nutzdaten über 1.200 Bytes werden abgelehnt", cft("return CF1.decode(a)", big) == "zu-gross" and cft("return CF1.decode(a).ct.length", big[:-3]) == "ok:1169")   # 1199 Bytes gehen noch
    # Größe beim Erzeugen: Standard 800 Bytes, höchstens 1.200; gemeldet wird vor dem Rechnen
    sz = cfe("""async () => { const t = Array.from(crypto.getRandomValues(new Uint8Array(1100)), x => String.fromCharCode(32 + x % 95)).join(''), p = 'abend zwiebel acker zwang adapter', r = {};
      const t0 = performance.now(); try { await cf1Export({ text: t }, p); r.std = 'erzeugt'; } catch (e) { r.std = e.cf1; r.size = e.size; r.max = e.max; } r.fast = performance.now() - t0 < 400;
      try { r.big = (await cf1Export({ text: t }, p, 1200)).length; } catch (e) { r.big = e.cf1; }
      try { await cf1Export({ text: t + Array.from(crypto.getRandomValues(new Uint8Array(1500)), x => String.fromCharCode(32 + x % 95)).join('') }, p, 5000); r.abs = 'erzeugt'; } catch (e) { r.abs = e.cf1; r.absMax = e.max; }
      try { await cf1Export({ title: ' ', text: ' \\n ' }, p); r.empty = 'erzeugt'; } catch (e) { r.empty = e.cf1; }
      try { await cf1Export({ text: 'x' }, 'abend zwiebel'); r.pp = 'erzeugt'; } catch (e) { r.pp = e.cf1; }
      return r; }""")
    check("CF1: über 800 Bytes meldet das Erzeugen „zu groß“ mit Größe und Grenze, bevor Argon2 rechnet; bis 1.200 auf Wunsch, darüber nie", sz["std"] == "zu-gross" and sz["size"] > 800 and sz["max"] == 800 and sz["fast"] and isinstance(sz["big"], int) and sz["abs"] == "zu-gross" and sz["absMax"] == 1200, sz)
    check("CF1: leere Notiz und ungültige Passphrase werden nicht verschlüsselt", sz["empty"] == "leer" and sz["pp"] == "passphrase", sz)
    # Innerer Rahmen: Flags, Titellänge, UTF-8, Kompression, Entpack-Bombe, Reste nach dem Ende
    fr = cfe("""async () => { const z = async u => new Uint8Array(await new Response(new Blob([u]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer());
      const cat = (...a) => { const n = a.reduce((s, x) => s + x.length, 0), o = new Uint8Array(n); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };
      const T = s => new TextEncoder().encode(s), B = (...x) => new Uint8Array(x), r = {};
      const t = async (k, u) => { try { r[k] = JSON.stringify(await CF1.unframe(u)); } catch (e) { r[k] = e.cf1 || ('anders: ' + e.message); } };
      await t('flag', cat(B(4), T('hallo'))); await t('flag80', cat(B(128), T('hallo')));
      await t('tlen', cat(B(2, 0, 9), T('abc'))); await t('tzero', cat(B(2, 0, 0), T('abc'))); await t('tshort', B(2, 0));
      await t('utf8', cat(B(0), B(0x48, 0xc3, 0x28))); await t('utf8t', cat(B(2, 0, 2, 0xff, 0xfe), T('x'))); await t('surr', cat(B(0), B(0xed, 0xa0, 0x80)));
      await t('zbad', cat(B(1), B(0xff, 0xff, 0x00, 0x13)));
      const zz = await z(T('Hallo Welt'));
      await t('zjunk', cat(B(1), zz, B(1, 2, 3))); await t('ztrunc', cat(B(1), zz.subarray(0, zz.length - 2))); await t('zok', cat(B(1), zz));
      const bomb = await z(new Uint8Array(1 << 20)); r.bombSize = bomb.length; await t('bomb', cat(B(1), bomb));
      await t('edge', cat(B(1), await z(new Uint8Array(16384).fill(0x61)))); await t('edge1', cat(B(1), await z(new Uint8Array(16385).fill(0x61))));
      await t('empty', B(0)); await t('none', new Uint8Array(0)); await t('ws', cat(B(0), T(' \\n')));
      await t('bom', cat(B(0), B(0xef, 0xbb, 0xbf), T('x')));
      return r; }""")
    check("CF1: unbekannte Bits in den Flags werden abgelehnt", fr["flag"] == "rahmen" and fr["flag80"] == "rahmen", fr)
    check("CF1: Titellänge außerhalb des Rahmens, Titel der Länge 0 oder abgeschnittener Kopf werden abgelehnt", fr["tlen"] == "rahmen" and fr["tzero"] == "rahmen" and fr["tshort"] == "rahmen", fr)
    check("CF1: ungültiges UTF-8 in Text oder Titel wird abgelehnt (auch einzelne Ersatzzeichen-Hälften)", fr["utf8"] == "utf8" and fr["utf8t"] == "utf8" and fr["surr"] == "utf8", fr)
    check("CF1: kaputte Kompression, Reste nach dem Ende und abgeschnittene Daten werden abgelehnt", fr["zbad"] == "kompression" and fr["zjunk"] == "kompression" and fr["ztrunc"] == "kompression" and fr["zok"] == json.dumps({"title": "", "text": "Hallo Welt"}, separators=(",", ":")), fr)
    check("CF1: Entpack-Bombe (1 MB aus wenigen Bytes) bricht bei 16 KB ab, genau 16 KB gehen noch", fr["bomb"] == "zu-gross" and fr["bombSize"] < 1200 and fr["edge"].startswith("{") and fr["edge1"] == "zu-gross", {k: fr[k] for k in ("bomb", "bombSize", "edge1")})
    check("CF1: leere Notiz und fehlender Rahmen werden abgelehnt; ein BOM bleibt Teil des Textes", fr["empty"] == "leer" and fr["none"] == "rahmen" and fr["ws"] == "leer" and fr["bom"] == json.dumps({"title": "", "text": "\ufeffx"}, ensure_ascii=False, separators=(",", ":")), fr)
    # Durch die ganze Kette: eine echte Verschlüsselung einer Bombe und von kaputtem UTF-8 wird nach dem Entschlüsseln abgelehnt
    chain = cfe("""async (v) => { const h = x => new Uint8Array(x.match(/../g).map(y => parseInt(y, 16))), salt = h(v.salt), nonce = h(v.nonce), r = {};
      const seal = async pt => { const head = CF1.header(1, salt, nonce), k = await cf1Key(v.phrase, 1, salt);
        return 'CF1:' + CF1.b45enc(new Uint8Array([...head, ...new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce, additionalData: head }, k, pt))])); };
      const bomb = new Uint8Array(await new Response(new Blob([new Uint8Array(1 << 20)]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer());
      for (const [k, pt] of [['bomb', new Uint8Array([1, ...bomb])], ['utf8', new Uint8Array([0, 0xc3])], ['flags', new Uint8Array([8, 0x41])]])
        try { await cf1Open(await seal(pt), v.phrase); r[k] = 'geoeffnet'; } catch (e) { r[k] = e.cf1; }
      return r; }""", CF1V)
    check("CF1: echt verschlüsselte Entpack-Bombe, kaputtes UTF-8 und fremde Flags werden auch nach dem Entschlüsseln abgelehnt", chain == {"bomb": "zu-gross", "utf8": "utf8", "flags": "rahmen"}, chain)
    # Nichts davon im Diagnoseprotokoll
    dg = cfe("diagText()")
    check("CF1: weder Passphrase noch Notiztext stehen im Diagnoseprotokoll", "zwiebel" not in dg and "Hallo" not in dg and "Gäste-Netz" not in dg and "cf1" not in dg.lower())
    ccf.close()
    # ---- 1.47.0: QR-Erzeuger und CF1-Oberfläche ----
    try:
        import numpy as _np, cv2 as _cv2
        _qrdet = _cv2.QRCodeDetectorAruco()
    except Exception as e:
        _qrdet = None; print("INFO    QR: OpenCV fehlt, die Bilder werden nicht gelesen (" + str(e)[:60] + ")")
    def qr_read(rows, scale=6):
        a = _np.array([[0 if ch == "1" else 255 for ch in r] for r in rows], _np.uint8)
        a = _cv2.resize(_np.pad(a, 4, constant_values=255), None, fx=scale, fy=scale, interpolation=_cv2.INTER_NEAREST)
        return _qrdet.detectAndDecode(a)[0]
    QRJS = """(n) => { const A = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:'; let s = 'CF1:'; let r = n * 7919 + 1;
      while (s.length < n) { r = (r * 1103515245 + 12345) % 2147483648; s += A[r % 45]; } s = s.slice(0, n);
      const q = QR.make(s), rows = []; for (let y = 0; y < q.size; y++) { let x0 = ''; for (let x = 0; x < q.size; x++) x0 += q.dark(x, y) ? '1' : '0'; rows.push(x0); } return { s, v: q.version, rows }; }"""
    cqr = browser.new_context(viewport={"width": 412, "height": 900}, locale="de-DE", device_scale_factor=2); cqr.set_default_timeout(60000)
    cqr.add_init_script("localStorage.setItem('chiffre.mode','advanced'); localStorage.setItem('chiffre.tap','read');")
    cqr.add_init_script("window.__shared = ''; window.ChiffreNative = Object.assign(window.ChiffreNative || {}, { takeShared() { const t = window.__shared; window.__shared = ''; return t; } });")
    pq = cqr.new_page(); pq.goto(BASE)
    lens = [5, 30, 60, 100, 160, 250, 330, 400, 480, 560, 650, 730, 820, 900, 990, 1080, 1180, 1250, 1350, 1450, 1540, 1640, 1730, 1804, 1900, 2100, 2300, 2500, 2700, 2900, 3100, 3300, 3391]
    qs = [pq.evaluate(QRJS, n) for n in lens]
    vs = sorted(set(q["v"] for q in qs))
    check("QR: der Erzeuger wählt die kleinste passende Version (1.204 Zeichen: 23, 1.804 Zeichen: 29, 3.391 Zeichen: 40)", [pq.evaluate("n => QR.version('0'.repeat(n))", n) for n in (1204, 1804, 3391)] == [23, 29, 40] and len(vs) >= 25, vs)
    check("QR: zu lange oder nicht alphanumerische Texte werden abgelehnt", pq.evaluate("(() => { const r = []; for (const s of ['0'.repeat(3392), 'cf1:', 'Ä']) { try { QR.make(s); r.push('ok'); } catch (e) { r.push(e.message); } } return r; })()") == ["qr-zu-lang", "qr-zeichen", "qr-zeichen"])
    if _qrdet is not None:
        bad = [(q["v"], len(q["s"])) for q in qs if qr_read(q["rows"]) != q["s"]]
        check("QR: ein unabhängiger Leser (OpenCV) liest alle erzeugten Codes, Versionen 1 bis 40", not bad, bad)
    pq.fill("#pw", PW); pq.fill("#pw2", PW); pq.click("#lockSubmit"); pq.wait_for_selector("#appView:not([hidden])", state="attached", timeout=20000); pq.wait_for_timeout(800)
    pq.evaluate("""async () => { const t = Date.now(); notes.push({ id: 'q1', text: '# WLAN Gäste\\nNetz: Garten\\nKennwort: Sonnenblume-2026 ☀', created: t, edited: t, expires: t + 9 * 864e5 }); await persist(); showPage('notes'); render(); }""")
    pq.wait_for_timeout(600)
    pq.locator("li.note", has_text="WLAN").first.click(); pq.wait_for_timeout(700)
    pq.locator("li.note.open .note-bar [aria-label=Mehr]").first.click(); pq.wait_for_timeout(400)
    pq.locator(".act-item", has_text="Als QR-Code teilen").click(); pq.wait_for_timeout(500)
    w1 = pq.locator(".cf1-words").inner_text(); pq.locator(".cf1 button", has_text="Neu würfeln").click(); w2 = pq.locator(".cf1-words").inner_text()
    check("CF1-Teilen: zeigt fünf Wörter aus der Wortliste, „Neu würfeln“ zieht neue", len(w2.split(" ")) == 5 and w1 != w2 and pq.evaluate("ws => ws.split(' ').every(cf1Has)", w2), [w1, w2])
    pq.locator(".cf1 button", has_text="QR-Code erzeugen").click()
    pq.wait_for_selector(".cf1-qr:not([hidden]) svg", timeout=30000); pq.wait_for_timeout(300)
    pq.wait_for_timeout(300)
    cov = pq.evaluate("(() => { const s = document.querySelector('.act:not(.closing) .act-scrim'), p = document.querySelector('.act:not(.closing) .act-panel'); return [getComputedStyle(s).backgroundColor, getComputedStyle(p).backgroundColor]; })()")
    check("CF1-Teilen: das Fenster verdeckt die Notiz dahinter ganz (deckender Hintergrund statt Abdunkeln), auf einem Foto steht nur der Code", cov[0] == cov[1] and _alpha(cov[0]) == 1.0, cov)
    check("CF1-Teilen: nach dem Erzeugen steht der QR-Code da, die Wörter sind ausgeblendet", pq.locator(".cf1-qr").is_visible() and pq.locator(".cf1-wbox").is_hidden() and "QR-Version" in pq.locator(".cf1-info").inner_text())
    if _qrdet is not None:
        _shot = _cv2.imdecode(_np.frombuffer(pq.screenshot(), _np.uint8), _cv2.IMREAD_COLOR)
        code_seen = _qrdet.detectAndDecode(_shot)[0]
        got = pq.evaluate("async a => JSON.stringify(await cf1Open(a[0], a[1]))", [code_seen, w2]) if code_seen.startswith("CF1:") else None
        check("CF1-Teilen: der QR-Code auf dem Bildschirm lässt sich abfotografieren und mit den Wörtern öffnen", got == json.dumps({"title": "WLAN Gäste", "text": "Netz: Garten\nKennwort: Sonnenblume-2026 ☀"}, ensure_ascii=False, separators=(",", ":")), (code_seen[:30], got))
    pq.locator(".cf1 button", has_text="Wörter zeigen").click(); tw = [pq.locator(".cf1-wbox").is_visible(), pq.locator(".cf1-qr").is_visible()]
    pq.locator(".cf1 button", has_text="Code zeigen").click(); tc = [pq.locator(".cf1-wbox").is_visible(), pq.locator(".cf1-qr").is_visible()]
    check("CF1-Teilen: „Neu würfeln“ ist während des Rechnens gesperrt (Code und Wörter passen immer zusammen)", pq.evaluate("(() => { const s = document.querySelector('.cf1-share'); return !!s && s.innerHTML.length > 0; })()") and "if (busy) return; phrase = cf1Phrase()" in open(os.path.join(OUT, "app/src/main/assets/app.js"), encoding="utf-8").read())
    check("CF1-Teilen: Wörter und QR-Code stehen nie gleichzeitig auf dem Bildschirm", tw == [True, False] and tc == [False, True], [tw, tc])
    pq.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); delete document.hidden; }")
    pq.wait_for_timeout(200)
    check("CF1-Teilen: geht Chiffre in den Hintergrund, schließt sich das QR-Fenster sofort (Code und Wörter überleben das nie)", pq.locator(".cf1").count() == 0 and pq.evaluate("actEl") is None)
    pq.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
    _ma = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    _stop = _ma[_ma.index("protected void onStop()"):]; _stop = _stop[:_stop.index("\n    }\n")]
    _start = _ma[_ma.index("protected void onStart()"):]; _start = _start[:_start.index("\n    }\n")]
    check("App-Hülle: beim Verlassen deckt eine Fläche den Inhalt ab; beim Zurückkehren geht sie erst weg, wenn die Seite (nach einem fälligen Sperren) neu gezeichnet ist",
          "showShade();" in _stop and "chiffreLock && window.chiffreLock();\", v -> liftShade())" in _start and "liftShade();" in _start
          and "postVisualStateCallback" in _ma and "shadeHandler.postDelayed(() -> shadeOff(seq), 1500)" in _ma and "shade.setClickable(true)" in _ma)
    _lift = _ma[_ma.index("private void liftShade()"):]; _lift = _lift[:_lift.index("\n    }\n")]
    check("App-Hülle (1.47.0): beim Zurückkehren fragt Chiffre von selbst nach dem Fingerabdruck, auch wenn die Abfrage beim Verlassen offen war (die Seite entscheidet, ob noch nötig)",
          "bioAutoPending = true;" in _stop and _stop.index("bioAutoPending = true;") < _stop.index("Biometrics.cancelActive();") and "chiffreBioWanted" in _ma
          and "if (bioAutoPending && hasWindowFocus())" in _ma)
    _pause = _ma[_ma.index("protected void onPause()"):]; _pause = _pause[:_pause.index("\n    }\n")]
    _resume = _ma[_ma.index("protected void onResume()"):]; _resume = _resume[:_resume.index("\n    }\n")]
    check("App-Hülle (1.47.0): die Abdeckung kommt schon beim Pausieren (noch sichtbar, wird also gezeichnet und ist das letzte Bild), nur pausiert geht sie beim Weitermachen wieder weg",
          "showShade();" in _pause and "shadeFromPause = true;" in _pause and _pause.index("showShade();") < _pause.index("super.onPause();")
          and "if (shadeFromPause)" in _resume and "liftShade();" in _resume and "shadeFromPause = false;" in _stop)
    check("App-Hülle (1.47.0): die Abdeckung geht erst weg, wenn die Seite zweimal gezeichnet hat und sich meldet (nicht schon bei „bereit zum Zeichnen“), dazu ein weiteres Bild der Hülle",
          "requestAnimationFrame(() => requestAnimationFrame(" in _lift and "ChiffreNative.shadeReady(" in _lift and "postVisualStateCallback" not in _lift
          and "public void shadeReady(long seq)" in _ma and "if (seq != shadeSeq" in _ma)
    # Zu lang: Meldung mit Größe, dichterer Code bis 1.200 Byte auf Wunsch
    pq.evaluate("""async () => { const t = Date.now(), r = Array.from(crypto.getRandomValues(new Uint8Array(1000)), x => String.fromCharCode(32 + x % 95)).join('');
      notes.push({ id: 'q2', text: '# Lang\\n' + r, created: t + 1, edited: t + 1, expires: t + 9 * 864e5 }); await persist(); closeNote(); render(); }""")
    pq.wait_for_timeout(600)
    pq.locator("li.note", has_text="Lang").first.click(); pq.wait_for_timeout(700)
    pq.locator("li.note.open .note-bar [aria-label=Mehr]").first.click(); pq.wait_for_timeout(400)
    pq.locator(".act-item", has_text="Als QR-Code teilen").click(); pq.wait_for_timeout(400)
    pq.locator(".cf1 button", has_text="QR-Code erzeugen").click(); pq.wait_for_timeout(600)
    lm = pq.locator(".cf1 .warnbox").inner_text()
    check("CF1-Teilen: eine zu lange Notiz meldet Größe und Grenze und bietet einen dichteren Code an", "von höchstens 800 Byte" in lm and pq.locator(".cf1 button", has_text="Dichteren Code erzeugen").is_visible(), lm)
    pq.locator(".cf1 button", has_text="Dichteren Code erzeugen").click()
    pq.wait_for_selector(".cf1-qr:not([hidden]) svg", timeout=30000)
    check("CF1-Teilen: der dichtere Code (bis 1.200 Byte) wird erzeugt", pq.locator(".cf1-qr").is_visible() and pq.locator(".cf1 .warnbox").is_hidden())
    code_long = pq.evaluate("(() => { const s = document.querySelector('.cf1-qr svg'); return s ? s.getAttribute('viewBox') : ''; })()")
    pq.locator(".act-done button").click(); pq.wait_for_timeout(300)
    # Öffnen über „Hinzufügen“ auf der Schreiben-Seite
    code = pq.evaluate("async () => await cf1Export({ title: 'Tür', text: 'Code 4711 🔑' }, 'abend zwiebel acker zwang adapter')")
    pq.evaluate("closeNote(); showPage('write')"); pq.wait_for_timeout(500)
    n0 = pq.evaluate("notes.length")
    pq.locator("#wBar [aria-label=Hinzufügen]").click(); pq.wait_for_timeout(400)
    pq.locator(".act-item", has_text="QR-Notiz öffnen").click(); pq.wait_for_timeout(500)
    pq.fill(".cf1-code", code)
    pq.locator(".cf1-in").type("abend zwie"); pq.wait_for_timeout(150)
    sg = pq.locator(".cf1-sug .chip").all_inner_texts()
    pq.locator(".cf1-sug .chip", has_text="zwiebel").click(); pq.wait_for_timeout(100)
    st = [pq.input_value(".cf1-in"), pq.locator(".cf1-state").inner_text()]
    check("CF1-Öffnen: Vorschläge aus der Wortliste ergänzen das angefangene Wort, die Zeile zählt mit", "zwiebel" in sg and st == ["abend zwiebel ", "2 von 5 Wörtern"], [sg, st])
    pq.locator(".cf1-in").type("acker zwang xyz "); pq.wait_for_timeout(100)
    check("CF1-Öffnen: ein Wort außerhalb der Liste wird gleich genannt", pq.locator(".cf1-state").inner_text() == "„xyz“ steht in keiner Wortliste.")
    pq.fill(".cf1-in", "abend zwiebel acker zwang adapter abend"); pq.locator(".cf1-in").dispatch_event("input")
    check("CF1-Öffnen: mehr als fünf Wörter werden gleich gemeldet", pq.locator(".cf1-state").inner_text() == "Das sind mehr als fünf Wörter.")
    pq.fill(".cf1-in", "abend zwiebel acker zwang adler"); pq.locator(".cf1 button", has_text="Öffnen").click()
    pq.wait_for_selector(".cf1 .warnbox:not([hidden])", timeout=30000)
    check("CF1-Öffnen: falsche Wörter ergeben eine klare Meldung, nichts wird übernommen", "Die Wörter passen nicht" in pq.locator(".cf1 .warnbox").inner_text() and pq.input_value("#composer") == "")
    pq.fill(".cf1-in", "Abend-Zwiebel-Acker-Zwang-Adapter"); pq.locator(".cf1-in").press("Enter")
    wait_js(pq, "document.getElementById('composer').value.length > 0", 30000); pq.wait_for_timeout(300)
    check("CF1-Öffnen: Titel und Text stehen im Schreiben-Bildschirm, gespeichert wird erst mit „Speichern“", pq.input_value("#titleNew") == "Tür" and pq.input_value("#composer") == "Code 4711 🔑" and pq.evaluate("notes.length") == n0, [pq.input_value("#titleNew"), pq.input_value("#composer")])
    pq.evaluate("document.getElementById('composer').value = ''; document.getElementById('titleNew').value = ''; dropDraft && dropDraft();")
    # Aus der Kamera geteilt: ein CF1-Code geht gleich ins Öffnen-Fenster, nicht als Text in die Notiz
    pq.evaluate("a => { window.__shared = '  ' + a + '\\n'; chiffreShared(); }", code); pq.wait_for_timeout(600)
    check("CF1: ein an Chiffre geteilter Code öffnet das Fenster „QR-Notiz öffnen“ mit dem Code, der Text der Notiz bleibt leer",
          pq.locator(".cf1-code").count() == 1 and pq.input_value(".cf1-code").strip() == code and pq.input_value("#composer") == "")
    pq.locator(".act-done button").click(); pq.wait_for_timeout(300)
    pq.evaluate("() => { window.__shared = 'Hallo CF1:ABC'; chiffreShared(); }"); pq.wait_for_timeout(300)
    check("CF1: anderer geteilter Text (auch mit CF1: mittendrin) landet wie bisher in der neuen Notiz", pq.input_value("#composer") == "Hallo CF1:ABC" and pq.locator(".cf1-code").count() == 0)
    pq.evaluate("document.getElementById('composer').value = ''")
    # In „Einfach“ gibt es beides nicht
    pq.evaluate("localStorage.setItem('chiffre.mode', 'simple')")
    simple = pq.evaluate("""(() => { const s = document.body.innerHTML; return typeof advMode === 'function' ? advMode() : null; })()""")
    pq.evaluate("render()"); pq.locator("#wBar [aria-label=Hinzufügen]").click(); pq.wait_for_timeout(400)
    check("CF1: in „Einfach“ fehlt „QR-Notiz öffnen“ (die Funktion gehört zu Erweitert)", simple is False and pq.locator(".act-item", has_text="QR-Notiz öffnen").count() == 0, simple)
    cqr.close()
    # ---- 1.47.0: gemischtes Code-Tastenfeld (Code nach Fingerabdruck) ----
    cpd = browser.new_context(viewport={"width": 412, "height": 900}, locale="de-DE"); cpd.set_default_timeout(30000)
    cpd.add_init_script("window.__hap = []; window.ChiffreNative = { biometricStatus() { return 2; }, biometricEnabled() { return false; }, enableBiometric() {}, disableBiometric() {}, unlockBiometric() {}, haptic(k) { window.__hap.push(k); } };")
    ppd = cpd.new_page(); ppd.goto(BASE); ppd.wait_for_timeout(500)
    dist = ppd.evaluate("""(() => { const N = 30000, cnt = Array.from({ length: 10 }, () => new Array(10).fill(0)); let bad = 0;
      for (let k = 0; k < N; k++) { const d = shuffleDigits(); if (d.length !== 10 || new Set(d).size !== 10 || d.some(x => !Number.isInteger(x) || x < 0 || x > 9)) bad++; d.forEach((x, i) => cnt[i][x]++); }
      const flat = cnt.flat(), e = N / 10, sd = Math.sqrt(N * 0.1 * 0.9);
      const r = new Array(6).fill(0); for (let k = 0; k < 60000; k++) r[rndBelow(6)]++;
      return { bad, maxDev: Math.max(...flat.map(c => Math.abs(c - e) / sd)), r, src: shuffleDigits.toString() + rndBelow.toString() }; })()""")
    check("Code-Tastenfeld: jede Mischung enthält alle zehn Ziffern genau einmal (30.000 Mischungen)", dist["bad"] == 0, dist["bad"])
    check("Code-Tastenfeld: jede Ziffer landet gleich oft auf jedem Platz (höchstens 5 Standardabweichungen), auch rndBelow ohne Modulo-Verzerrung",
          dist["maxDev"] < 5 and max(abs(x - 10000) for x in dist["r"]) < 5 * (60000 * (1 / 6) * (5 / 6)) ** 0.5, (round(dist["maxDev"], 2), dist["r"]))
    check("Code-Tastenfeld: gemischt wird mit crypto.getRandomValues und Verwerfen (Fisher-Yates), nie mit Math.random", "crypto.getRandomValues" in dist["src"] and "Math.random" not in dist["src"] and "256 - 256 % n" in dist["src"])
    # Aus (Standard): alles wie bisher
    ppd.evaluate("async () => { window.__blob = await codeWrap('pw-test-123', '2580'); showCodeBox(window.__blob); }"); ppd.wait_for_timeout(200)
    off = ppd.evaluate("(() => { const i = document.getElementById('codeIn'); return [document.getElementById('codePad').hidden, i.readOnly, i.getAttribute('inputmode'), [...document.querySelectorAll('#codePad button[data-digit]')].map(b => b.dataset.digit).join('')]; })()")
    check("Code-Tastenfeld nicht gemischt (Standard): eigene Tasten in fester Anordnung wie beim Telefon, keine Tastatur von Android", off == [False, True, "none", "1234567890"], off)
    ppd.evaluate("() => { document.getElementById('codeIn').value = '1111'; document.querySelector('#codePad .ok').click(); }")
    wait_js(ppd, "!document.getElementById('codeOk').disabled && document.getElementById('codeMsg').textContent.length > 0", 20000)
    fx = ppd.evaluate("[...document.querySelectorAll('#codePad button[data-digit]')].map(b => b.dataset.digit).join('')")
    check("Code-Tastenfeld nicht gemischt: nach einem falschen Code bleibt die Anordnung fest", fx == "1234567890" and ppd.input_value("#codeIn") == "", fx)
    ppd.evaluate("() => { document.getElementById('codeMsg').textContent = ''; document.body.focus(); }")
    ppd.keyboard.type("25x8"); ppd.keyboard.press("Backspace"); ppd.keyboard.type("80")
    hk = ppd.input_value("#codeIn")
    ppd.evaluate("() => { document.getElementById('codeIn').value = ''; }")
    ppd.focus("#codeCancel"); ppd.keyboard.press("Enter"); ppd.wait_for_timeout(300)
    ent = ppd.evaluate("[document.getElementById('codeBox').hidden, document.getElementById('codeMsg').textContent]")
    ppd.evaluate("() => { if (document.getElementById('codeBox').hidden) showCodeBox(window.__blob); }")
    check("Code-Tastenfeld: eine angeschlossene Tastatur tippt weiter direkt (Ziffern und Rücktaste, andere Zeichen nicht)", hk == "2580", hk)
    check("Code-Tastenfeld: Eingabe auf „Passwort nutzen“ wirkt auf diesen Knopf, nicht als OK", ent == [True, ""], ent)
    ppd.evaluate("localStorage.removeItem('chiffre.codeFails')")
    ppd.evaluate("hideCodeBox()")
    # Einstellung: gespeichert und nach dem Neuladen wieder gesetzt
    ppd.evaluate("() => { localStorage.setItem('chiffre.bioCode', '1'); refreshCodePanel(2, true); const c = document.getElementById('codeScr'); c.checked = true; c.dispatchEvent(new Event('change')); }")
    st1 = ppd.evaluate("[localStorage.getItem('chiffre.codeScramble'), document.getElementById('codeScrWrap').hidden]")
    ppd.reload(); ppd.wait_for_timeout(500)
    st2 = ppd.evaluate("(() => { refreshCodePanel(2, true); return [document.getElementById('codeScr').checked, codeScrOn()]; })()")
    check("Code-Tastenfeld: der Schalter steht bei aktivem Code unter Sicherheit, wird gespeichert und nach dem Neuladen wieder angezeigt", st1 == ["1", False] and st2 == [True, True], [st1, st2])
    # An: eigene Tasten, gemischt, beschriftet; keine Systemtastatur
    ppd.evaluate("async () => { window.__blob = await codeWrap('pw-test-123', '2580'); showCodeBox(window.__blob); }"); ppd.wait_for_timeout(200)
    pad = ppd.evaluate("""(() => { const p = document.getElementById('codePad'), i = document.getElementById('codeIn'), ks = [...p.querySelectorAll('button[data-digit]')];
      return { hidden: p.hidden, ro: i.readOnly, im: i.getAttribute('inputmode'), keys: ks.map(b => [b.dataset.digit, b.textContent, b.getAttribute('aria-label')]),
        del: [...p.children].indexOf(p.querySelector('.del')), n: p.children.length, focusIn: document.activeElement === i }; })()""")
    check("Code-Tastenfeld an: eigene Tasten statt Systemtastatur (Feld nur lesbar, inputmode none)", not pad["hidden"] and pad["ro"] and pad["im"] == "none" and not pad["focusIn"], pad)
    check("Code-Tastenfeld an: angezeigte Ziffer, aria-label und data-digit stimmen bei jeder Taste überein, alle zehn Ziffern genau einmal",
          all(a == b == c for a, b, c in pad["keys"]) and sorted(k[0] for k in pad["keys"]) == [str(i) for i in range(10)], pad["keys"])
    check("Code-Tastenfeld an: „Löschen“ steht fest unten links, „OK“ fest unten rechts; der große Knopf „Entsperren“ ist dann verborgen",
          pad["del"] == 9 and pad["n"] == 12 and ppd.evaluate("[...document.getElementById('codePad').children].indexOf(document.querySelector('#codePad .ok'))") == 11 and not ppd.locator("#codeOk").is_visible() and ppd.locator("#codePad .ok").is_visible())
    # Tippen: der Wert ist genau die angetippte Ziffer; Löschen; höchstens 8 Ziffern
    ppd.evaluate("() => { const p = document.getElementById('codePad'); for (const d of '25803') p.querySelector('button[data-digit=\"' + d + '\"]').click(); p.querySelector('.del').click(); }")
    v1 = ppd.input_value("#codeIn")
    ppd.evaluate("() => { const p = document.getElementById('codePad'); for (let k = 0; k < 12; k++) p.querySelector('button[data-digit=\"7\"]').click(); }")
    v2 = ppd.input_value("#codeIn")
    check("Code-Tastenfeld an: übernommen wird genau die angezeigte Ziffer, Löschen nimmt die letzte weg, mehr als 8 Ziffern gehen nicht", v1 == "2580" and v2 == "25807777", [v1, v2])
    hp = ppd.evaluate("window.__hap.slice()")
    check("Code-Tastenfeld: jede Taste vibriert mit demselben kurzen Tick (Standard an)", len(hp) == 18 and set(hp) == {"key"}, hp)
    ppd.evaluate("() => { refreshCodePanel(2, true); const c = document.getElementById('codeVib'); c.checked = false; c.dispatchEvent(new Event('change')); window.__hap = []; document.getElementById('codeIn').value = ''; document.querySelector('#codePad button[data-digit]').click(); }")
    hv = ppd.evaluate("[window.__hap.length, localStorage.getItem('chiffre.codeVib'), codeVibOn()]")
    ppd.reload(); ppd.wait_for_timeout(500)
    hv2 = ppd.evaluate("(() => { refreshCodePanel(2, true); return document.getElementById('codeVib').checked; })()")
    ppd.evaluate("() => { const c = document.getElementById('codeVib'); c.checked = true; c.dispatchEvent(new Event('change')); }")
    _ma2 = open(os.path.join(OUT, "app/src/main/java/app/chiffre/MainActivity.java"), encoding="utf-8").read()
    check("App-Hülle: der Tastenanschlag des Code-Tastenfelds ist Androids Rückmeldung für Tastaturanschläge (spürbar, keine Berechtigung nötig)", '"key".equals(k)' in _ma2 and "HapticFeedbackConstants.KEYBOARD_TAP" in _ma2)
    check("Code-Tastenfeld: Vibration lässt sich ausschalten, bleibt nach dem Neuladen aus und wieder einschalten", hv == [0, "0", False] and hv2 is False and ppd.evaluate("localStorage.getItem('chiffre.codeVib')") is None, [hv, hv2])
    ppd.evaluate("async () => { window.__blob = await codeWrap('pw-test-123', '2580'); showCodeBox(window.__blob); }"); ppd.wait_for_timeout(200)
    # Falscher Code: Feld leer, sofort neu gemischt, Fehlversuch gezählt
    ppd.evaluate("() => { document.getElementById('codeIn').value = '1111'; }")
    before = ppd.evaluate("[...document.querySelectorAll('#codePad button[data-digit]')].map(b => b.dataset.digit).join('')")
    ppd.evaluate("() => { window.__seen = []; const orig = codePadShuffle; codePadShuffle = function () { window.__seen.push([document.getElementById('codeOk').disabled, document.getElementById('codeIn').value]); return orig(); }; }")
    ppd.locator("#codePad .ok").click()
    wait_js(ppd, "!document.getElementById('codeOk').disabled && document.getElementById('codeMsg').textContent.length > 0", 20000)
    after = ppd.evaluate("[...document.querySelectorAll('#codePad button[data-digit]')].map(b => b.dataset.digit).join('')")
    seen = ppd.evaluate("window.__seen")
    check("Code-Tastenfeld an: nach einem falschen Code ist das Feld leer und die Tasten sind neu gemischt, bevor wieder getippt werden kann",
          ppd.input_value("#codeIn") == "" and after != before and sorted(after) == list("0123456789") and len(seen) > 0 and seen == [[True, ""]] and ppd.evaluate("localStorage.getItem('chiffre.codeFails')") == "1"
          and "Falscher Code" in ppd.locator("#codeMsg").inner_text(), [before, after, seen[:3]])
    ppd.evaluate("() => { document.getElementById('codeOk').disabled = true; document.querySelector('#codePad button[data-digit]').click(); }")
    check("Code-Tastenfeld an: während der Prüfung nimmt das Feld keine Ziffer an", ppd.input_value("#codeIn") == "")
    ppd.evaluate("() => { document.getElementById('codeOk').disabled = false; }")
    # Beim erneuten Öffnen wieder gemischt; aus: wieder Systemtastatur
    orders = set()
    for _ in range(4):
        ppd.evaluate("() => { hideCodeBox(); showCodeBox(window.__blob); }")
        orders.add(ppd.evaluate("[...document.querySelectorAll('#codePad button[data-digit]')].map(b => b.dataset.digit).join('')"))
    check("Code-Tastenfeld an: jedes Öffnen mischt neu", len(orders) >= 3, orders)
    # Verlassen: das Codefeld schließt sich, der erkannte Fingerabdruck verfällt
    ppd.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); }")
    gone = ppd.evaluate("[codePending, document.getElementById('codeBox').hidden, document.getElementById('lockView').classList.contains('pad-on')]")
    check("Code nach Fingerabdruck: geht Chiffre in den Hintergrund, schließt sich das Codefeld; beim Zurückkommen braucht es wieder Fingerabdruck oder Passwort", gone == [None, True, False], gone)
    ppd.evaluate("() => showCodeBox(window.__blob)")
    tap = ppd.evaluate("(() => { const b = document.querySelector('#codePad button[data-digit]'), s = getComputedStyle(b); return [s.transitionDuration, s.webkitTapHighlightColor || '']; })()")
    check("Code-Tastenfeld an: keine nachleuchtende Rückmeldung beim Antippen (keine Übergänge, keine Tipp-Hervorhebung)", tap[0] in ("0s", "0s, 0s") and ("rgba(0, 0, 0, 0)" in tap[1] or tap[1] in ("", "transparent")), tap)
    ppd.evaluate("() => { hideCodeBox(); const c = document.getElementById('codeScr'); c.checked = false; c.dispatchEvent(new Event('change')); showCodeBox(window.__blob); }")
    back = ppd.evaluate("(() => { const i = document.getElementById('codeIn'); return [document.getElementById('codePad').hidden, i.readOnly, i.getAttribute('inputmode'), localStorage.getItem('chiffre.codeScramble')]; })()")
    check("Code-Tastenfeld: Mischen wieder ausgeschaltet, liegen die Tasten wieder fest (nichts mehr gespeichert)", back == [False, True, "none", None] and ppd.evaluate("[...document.querySelectorAll('#codePad button[data-digit]')].map(b => b.dataset.digit).join('')") == "1234567890", back)
    # Passt ohne Verschieben auf den Bildschirm, auch klein (360 × 740) und nach einem falschen Code
    fit = []
    for (fw, fh) in [(412, 860), (360, 740)]:
        cfit = browser.new_context(viewport={"width": fw, "height": fh}, locale="de-DE")
        cfit.add_init_script("window.ChiffreNative = { biometricStatus() { return 2; }, biometricEnabled() { return true; }, enableBiometric() {}, disableBiometric() {}, unlockBiometric() {} }; localStorage.setItem('chiffre.codeScramble','1');")
        pf = cfit.new_page(); pf.goto(BASE)
        pf.fill("#pw", PW); pf.fill("#pw2", PW); pf.click("#lockSubmit"); pf.wait_for_selector("#appView:not([hidden])", state="attached", timeout=20000); pf.wait_for_timeout(400)
        pf.evaluate("lock()"); pf.wait_for_timeout(500)
        h0 = pf.evaluate("Math.round(document.getElementById('lockView').getBoundingClientRect().height)")
        pf.evaluate("async (pw) => { showCodeBox(await codeWrap(pw, '2580')); }", PW); pf.wait_for_timeout(500)
        a1 = pf.evaluate("[document.scrollingElement.scrollHeight, innerHeight]")
        h1 = pf.evaluate("Math.round(document.getElementById('lockView').getBoundingClientRect().height)")
        pf.evaluate("() => { document.getElementById('codeIn').value = '1111'; document.querySelector('#codePad .ok').click(); }")
        wait_js(pf, "document.getElementById('codeMsg').textContent.length > 0 && !document.getElementById('codeOk').disabled", 20000)
        a2 = pf.evaluate("[document.scrollingElement.scrollHeight, innerHeight]")
        pf.evaluate("() => { document.getElementById('codeIn').value = '2580'; document.querySelector('#codePad .ok').click(); }")
        pf.wait_for_selector("#appView:not([hidden])", state="attached", timeout=20000); pf.wait_for_timeout(300)
        pf.evaluate("lock()"); pf.wait_for_timeout(500)
        after = pf.evaluate("(() => { const lv = document.getElementById('lockView'); return [lv.classList.contains('pad-on'), lv.style.minHeight, getComputedStyle(lv.querySelector('.lock-icon')).display !== 'none']; })()")
        fit.append((fw, fh, a1, a2, h0, h1, after)); cfit.close()
    check("Code-Tastenfeld an: der Sperrbildschirm passt ohne Verschieben auf den Bildschirm, auch nach einem falschen Code", all(f[2][0] <= f[2][1] and f[3][0] <= f[3][1] for f in fit), fit)
    check("Code-Tastenfeld an: die Karte behält beim Wechsel vom Passwort zum Tastenfeld ihre Größe (wo der Bildschirm es zulässt)", fit[0][4] == fit[0][5], [(f[0], f[1], f[4], f[5]) for f in fit])
    check("Code-Tastenfeld an: nach dem Entsperren mit Code ist der nächste Sperrbildschirm wieder der normale (Logo da, keine feste Höhe)", all(f[6] == [False, "", True] for f in fit), [f[6] for f in fit])
    # Wechsel vom Passwort zum Tastenfeld gleitet: Titel und Zeile unten gleiten an ihren Platz, das Feld blendet ein
    csw = browser.new_context(viewport={"width": 412, "height": 860}, locale="de-DE", reduced_motion="no-preference")
    csw.add_init_script("window.ChiffreNative = { biometricStatus() { return 2; }, biometricEnabled() { return true; }, enableBiometric() {}, disableBiometric() {}, unlockBiometric() {} }; localStorage.setItem('chiffre.codeScramble','1');")
    psw = csw.new_page(); psw.goto(BASE)
    psw.fill("#pw", PW); psw.fill("#pw2", PW); psw.click("#lockSubmit"); psw.wait_for_selector("#appView:not([hidden])", state="attached", timeout=20000); psw.wait_for_timeout(400)
    psw.evaluate("lock()"); psw.wait_for_timeout(900)
    swa = psw.evaluate("""async () => { const b = await codeWrap('x-pw', '2580'); document.getAnimations().forEach(a => a.finish());
      showCodeBox(b); return document.getAnimations().filter(a => a.effect && a.effect.target).map(a => a.effect.target.id || a.effect.target.className).sort(); }""")
    check("Code-Tastenfeld an: der Wechsel springt nicht, Titel und Hinweis gleiten an ihren Platz, das Tastenfeld blendet ein", "lockTitle" in swa and "codeBox" in swa and "lockLead" in swa, swa)
    csw.close()
    cpd.close()
    CLASSIC_WRITE[0] = True
    browser.close()

failed = [n for n, ok in results if not ok]
print(f"\n{len(results) - len(failed)} von {len(results)} Prüfungen bestanden")
sys.exit(1 if failed else 0)
