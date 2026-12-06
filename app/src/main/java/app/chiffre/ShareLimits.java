package app.chiffre;

import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.List;

/*
 * Grenzen für Bilder und PDFs, die eine andere App mit Chiffre teilt. Bewusst ohne Android, damit sich jede Grenze
 * auf einem normalen Rechner mit echten Zahlen prüfen lässt (tests/java/ShareLimitsTest.java).
 *
 * - Eine Quelldatei wird höchstens MAX_SRC_BYTES weit gelesen, auch wenn die andere App keine Größe nennt oder eine
 *   falsche. Gelesen wird genau einmal; Maße, Bild und Drehung kommen aus denselben Bytes, die andere App kann also
 *   nicht zwischen Prüfen und Dekodieren ein anderes Bild unterschieben.
 * - Ein Bild mit mehr als MAX_PIXELS Bildpunkten wird gar nicht erst dekodiert. Dekodiert wird verkleinert, nie mehr
 *   als DECODE_PIXELS Bildpunkte auf einmal.
 * - Alle erzeugten JPEGs eines Teilens zusammen bleiben unter MAX_TOTAL_BYTES. Geprüft und gebucht wird in einem
 *   Schritt (Budget.tryAdd), bevor ein JPEG in die Liste kommt.
 * - Wird das Teilen verworfen oder durch ein neues ersetzt, hört die Arbeit beim nächsten Bild bzw. der nächsten
 *   Seite auf und gibt alles frei.
 */
final class ShareLimits {
    static final long MAX_SRC_BYTES = 30L * 1024 * 1024;
    static final long MAX_PIXELS = 100_000_000L;
    static final long DECODE_PIXELS = 16_000_000L;
    static final long MAX_TOTAL_BYTES = 40L * 1024 * 1024;

    private ShareLimits() {
    }

    /** Eine Grenze ist überschritten: "big" (Datei), "pixels" (Bildpunkte) oder "budget" (Summe der JPEGs). */
    static final class TooBig extends IOException {
        TooBig(String what) {
            super(what);
        }
    }

    /** Das Teilen wurde unterwegs verworfen oder ersetzt. */
    static final class Cancelled extends IOException {
        Cancelled() {
            super("cancelled");
        }
    }

    interface Cancel {
        boolean cancelled();
    }

    /** Erzeugt das JPEG Nummer i (ein Bild oder eine PDF-Seite). */
    interface Item {
        byte[] make(int i) throws IOException;
    }

    /**
     * Liest den ganzen Strom, höchstens max Bytes. hint ist die Größe, die die andere App nennt (-1: unbekannt); sie
     * spart nur Kopieren, verlassen wird sich nicht darauf. Genau max Bytes sind erlaubt, ein Byte mehr nicht.
     */
    static byte[] readAll(InputStream in, long hint, long max) throws IOException {
        if (hint > max) {
            throw new TooBig("big");
        }
        byte[] buf = new byte[hint >= 0 ? (int) Math.max(hint, 1) : (int) Math.min(256 * 1024, Math.max(max, 1))];
        int n = 0;
        while (true) {
            if (n == buf.length) {
                int b = in.read();
                if (b < 0) {
                    return buf;
                }
                if (n + 1L > max) {
                    throw new TooBig("big");
                }
                buf = Arrays.copyOf(buf, (int) Math.min(Math.max(buf.length * 2L, n + 1L), max));
                buf[n++] = (byte) b;
                continue;
            }
            int r = in.read(buf, n, buf.length - n);
            if (r < 0) {
                return n == buf.length ? buf : Arrays.copyOf(buf, n);
            }
            n += r;
        }
    }

    private static long ceilDiv(int a, int s) {
        return (a + (long) s - 1) / s;
    }

    /**
     * Verkleinerung beim Dekodieren (Zweierpotenz). 0: keine gültigen Maße; -1: mehr als MAX_PIXELS Bildpunkte.
     * Wie bisher wird nie kleiner als longSide dekodiert (die lange Seite bleibt unter 2 * longSide); zusätzlich
     * nie mehr als DECODE_PIXELS Bildpunkte.
     */
    static int sampleFor(int w, int h, int longSide) {
        if (w <= 0 || h <= 0 || longSide <= 0) {
            return 0;
        }
        if ((long) w * h > MAX_PIXELS) {
            return -1;
        }
        int s = 1;
        while (Math.max(w, h) / (s * 2L) >= longSide) {
            s *= 2;
        }
        while (ceilDiv(w, s) * ceilDiv(h, s) > DECODE_PIXELS) {
            s *= 2;
        }
        return s;
    }

    /** Wie viele Bytes alle JPEGs eines Teilens zusammen haben dürfen. Prüfen und Buchen in einem Schritt. */
    static final class Budget {
        private final long max;
        private long used;

        Budget(long max) {
            this.max = max;
        }

        synchronized boolean tryAdd(long n) {
            if (n < 0 || n > max - used) {
                return false;
            }
            used += n;
            return true;
        }

        synchronized void release(long n) {
            used = Math.max(0, used - Math.max(0, n));
        }

        synchronized long used() {
            return used;
        }

        synchronized long left() {
            return max - used;
        }
    }

    /** Ergebnis beim Übernehmen geteilter Bilder. */
    static final class Images {
        int skipped;       // nicht lesbar, zu groß oder passte nicht mehr ins Budget
        boolean perm;      // mindestens eines: Freigabe der anderen App abgelaufen
        boolean big;       // mindestens eines: Datei, Bildpunkte oder Budget zu groß
    }

    /**
     * Geteilte Bilder nacheinander: höchstens maxItems übernehmen. Ein Bild, das nicht lesbar oder zu groß ist oder
     * nicht mehr ins Budget passt, wird übersprungen; die übrigen kommen trotzdem.
     */
    static Images collectImages(int count, int maxItems, Item item, Budget budget, Cancel cancel, List<byte[]> out)
            throws Cancelled {
        Images res = new Images();
        for (int i = 0; i < count; i++) {
            if (cancel.cancelled()) {
                out.clear();
                throw new Cancelled();
            }
            if (out.size() >= maxItems) {
                res.skipped += count - i;
                break;
            }
            byte[] jpg = null;
            try {
                jpg = item.make(i);
                if (jpg == null || jpg.length == 0) {
                    res.skipped++;
                } else if (!budget.tryAdd(jpg.length)) {
                    res.skipped++;
                    res.big = true;
                } else {
                    out.add(jpg);
                }
            } catch (SecurityException e) {
                res.perm = true;
                res.skipped++;
            } catch (TooBig e) {
                res.big = true;
                res.skipped++;
            } catch (IOException | RuntimeException | OutOfMemoryError e) {
                res.skipped++;
            } finally {
                jpg = null;   // nicht übernommene Bytes sofort loslassen
            }
        }
        if (cancel.cancelled()) {
            out.clear();
            throw new Cancelled();
        }
        return res;
    }

    /**
     * Alle Seiten einer PDF: ganz oder gar nicht. Passt eine Seite nicht mehr ins Budget, ist die ganze PDF
     * abgelehnt (TooBig "budget"); ihre Seiten verschwinden wieder aus out und aus dem Budget.
     */
    static void collectAll(int count, Item item, Budget budget, Cancel cancel, List<byte[]> out) throws IOException {
        int start = out.size();
        boolean ok = false;
        try {
            for (int i = 0; i < count; i++) {
                if (cancel.cancelled()) {
                    throw new Cancelled();
                }
                byte[] jpg = item.make(i);
                if (jpg == null || jpg.length == 0) {
                    throw new IOException("leer");
                }
                if (!budget.tryAdd(jpg.length)) {
                    throw new TooBig("budget");
                }
                out.add(jpg);
            }
            if (cancel.cancelled()) {
                throw new Cancelled();
            }
            ok = true;
        } finally {
            if (!ok) {
                List<byte[]> mine = out.subList(start, out.size());
                for (byte[] b : mine) {
                    budget.release(b.length);
                }
                mine.clear();
            }
        }
    }
}
