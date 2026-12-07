package app.chiffre;

import java.io.IOException;
import java.io.InputStream;
import java.util.List;

/*
 * Ersetzt die Sicherung im Sicherungsordner so, dass dort zu jedem Zeitpunkt eine vollständige Sicherung liegt.
 * Bewusst ohne Android: Der Speicherort steckt hinter Store, damit sich der Ablauf samt Fehlerfällen auf einem normalen
 * Rechner prüfen lässt (tests/java/BackupSwapTest.java). In der App ist Store der Android-Dokumentanbieter.
 *
 * 1. Die neue Sicherung wird komplett als Sicherheitskopie geschrieben und geprüft.
 * 2. Erst dann wird die eigentliche Datei überschrieben und ebenso geprüft.
 * 3. Erst danach werden die Sicherheitskopien gelöscht.
 *
 * Geprüft wird über die Größe, die der Speicherort meldet. Meldet er keine (oder scheitert die Abfrage), liest Chiffre
 * die Datei vollständig zurück und vergleicht sie Byte für Byte. Umbenennen ist nicht nötig, das können nicht alle Speicherorte. Schlägt Schritt 2
 * fehl, ist das Ergebnis "err", und die Sicherheitskopie bleibt als vollständige Sicherung liegen.
 *
 * Eine vorhandene Datei wird nie gelöscht oder überschrieben, bevor der ganze Austausch geklappt hat: Die Kopie ist
 * immer eine neu angelegte Datei (der Speicherort vergibt bei gleichem Namen einen eigenen), und Kopien früherer,
 * gescheiterter Läufe verschwinden erst nach einem erfolgreichen Lauf. Gelöscht wird vorher nur eine eigene Kopie,
 * deren Schreiben gerade gescheitert ist.
 */
final class BackupSwap {
    static final String FILE = "chiffre-sicherung.json";
    static final String TMP = "chiffre-sicherung-neu.json";
    static final String TMP_PREFIX = "chiffre-sicherung-neu";

    private BackupSwap() {
    }

    /** Der Speicherort. D ist ein Verweis auf eine Datei (in der App ein Uri). */
    interface Store<D> {
        /** Die Datei mit diesem Namen oder null. */
        D find(String name) throws IOException;

        /** Alle Dateien, deren Name so beginnt (auch "chiffre-sicherung-neu (1).json"). */
        List<D> findAll(String prefix) throws IOException;

        /** Legt eine neue, leere Datei an, nie eine vorhandene; null, wenn das nicht geht. */
        D create(String name) throws IOException;

        /** Schreibt den Inhalt neu (vorher abgeschnitten); false, wenn sich die Datei nicht öffnen ließ. */
        boolean write(D doc, byte[] bytes) throws IOException;

        /** Die Größe, die der Speicherort meldet, oder -1, wenn er keine meldet. */
        long size(D doc) throws IOException;

        /** Zum Zurücklesen; null, wenn das nicht geht. */
        InputStream open(D doc) throws IOException;

        /** Löscht, ohne zu klagen (bleibt etwas liegen, räumt der nächste erfolgreiche Lauf auf). */
        void delete(D doc);
    }

    /** true, wenn in genau dieselben Bytes wie expected liefert, nicht mehr und nicht weniger. */
    static boolean sameContent(InputStream in, byte[] expected) throws IOException {
        byte[] buf = new byte[64 * 1024];
        int pos = 0;
        while (true) {
            int r = in.read(buf, 0, (int) Math.min(buf.length, expected.length - pos + 1L));
            if (r < 0) {
                return pos == expected.length;
            }
            if (pos + (long) r > expected.length) {
                return false;
            }
            for (int i = 0; i < r; i++) {
                if (buf[i] != expected[pos + i]) {
                    return false;
                }
            }
            pos += r;
        }
    }

    /**
     * Schreibt und prüft: immer durch vollständiges Zurücklesen und Vergleichen Byte für Byte. Meldet der Speicherort
     * eine falsche Größe, ist das schon vorher ein Fehler; ohne Größe oder bei scheiternder Abfrage zählt nur der Inhalt.
     */
    static <D> boolean writeChecked(Store<D> s, D doc, byte[] bytes) throws IOException {
        if (!s.write(doc, bytes)) {
            return false;
        }
        long size;
        try {
            size = s.size(doc);
        } catch (IOException | RuntimeException e) {
            size = -1;   // Größe lässt sich nicht abfragen: dann entscheidet allein der Inhalt
        }
        if (size >= 0 && size != bytes.length) {
            return false;
        }
        InputStream in = s.open(doc);
        if (in == null) {
            return false;
        }
        try {
            return sameContent(in, bytes);
        } finally {
            try {
                in.close();
            } catch (IOException e) {
                // nur gelesen
            }
        }
    }

    /** "ok", "err" (Schreiben oder Prüfen gescheitert), "away" (Speicherort weg) oder "perm" (keine Erlaubnis). */
    static <D> String replace(Store<D> s, byte[] bytes) {
        D safe = null;
        boolean safeDone = false;
        try {
            List<D> earlier = s.findAll(TMP_PREFIX);   // Kopien früherer, gescheiterter Läufe: bleiben bis zum Erfolg
            safe = s.create(TMP);
            if (safe == null) {
                return "away";
            }
            if (!writeChecked(s, safe, bytes)) {
                s.delete(safe);
                return "err";
            }
            safeDone = true;
            D main = s.find(FILE);
            if (main == null) {
                main = s.create(FILE);
            }
            if (main == null || !writeChecked(s, main, bytes)) {
                return "err";   // die Sicherheitskopie ist vollständig und bleibt liegen
            }
            s.delete(safe);
            for (D d : earlier) {
                s.delete(d);
            }
            return "ok";
        } catch (SecurityException e) {
            if (!safeDone && safe != null) {
                s.delete(safe);
            }
            return "perm";
        } catch (IOException | RuntimeException e) {
            if (!safeDone && safe != null) {
                s.delete(safe);   // halb geschriebene Kopie weg; eine vollständige bleibt liegen
            }
            return "away";
        }
    }
}
