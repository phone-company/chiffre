package app.chiffre;

import java.io.Closeable;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/*
 * Grenzen für Bilder und PDFs, die eine andere App mit Chiffre teilt, und für PDFs, die man anhängt. Bewusst ohne
 * Android, damit sich jede Grenze auf einem normalen Rechner mit echten Zahlen prüfen lässt (tests/java).
 *
 * - Eine Quelldatei wird höchstens MAX_SRC_BYTES weit gelesen, auch wenn die andere App keine Größe nennt oder eine
 *   falsche. Gelesen wird genau einmal; Maße, Bild und Drehung kommen aus denselben Bytes, die andere App kann also
 *   nicht zwischen Prüfen und Dekodieren ein anderes Bild unterschieben.
 * - Alles, was ein Teilen liest, zusammen höchstens MAX_READ_TOTAL; versucht werden höchstens so viele Dateien, wie
 *   übernommen werden dürfen.
 * - Ein Bild mit mehr als MAX_PIXELS Bildpunkten wird gar nicht erst dekodiert. Dekodiert wird verkleinert, nie mehr
 *   als DECODE_PIXELS Bildpunkte auf einmal (gespeichert werden ohnehin höchstens 1280 px).
 * - Alle erzeugten JPEGs zusammen bleiben unter MAX_TOTAL_BYTES. Geprüft und gebucht wird in einem Schritt
 *   (Budget.tryAdd), bevor ein JPEG in die Liste kommt. Ist das Budget fast voll, wird nichts mehr gelesen.
 * - Wird das Teilen verworfen oder ersetzt, schließt Job.cancel() die gerade offene Datei: ein hängendes Lesen endet
 *   sofort. Zusätzlich hat jede Datei ein Zeitlimit (READ_TIMEOUT_MS), eine PDF eines für das ganze Dokument
 *   (PDF_TIMEOUT_MS); dann wird die Datei geschlossen, und was danach noch gerendert wird, zählt nicht. Hängt der
 *   Renderer selbst, gibt Chiffre nach PDF_GIVE_UP_MS auf.
 */
final class ShareLimits {
    static final long MAX_SRC_BYTES = 30L * 1024 * 1024;
    static final long MAX_READ_TOTAL = 120L * 1024 * 1024;
    static final long MAX_PIXELS = 100_000_000L;
    static final long DECODE_PIXELS = 12_000_000L;
    static final long MAX_TOTAL_BYTES = 40L * 1024 * 1024;
    static final long MIN_LEFT = 64L * 1024;
    static final long READ_TIMEOUT_MS = 30_000L;
    static final long PDF_TIMEOUT_MS = 60_000L;   // eine ganze PDF (Öffnen und alle Seiten)
    /**
     * Hängt das Rendern in Androids PDF-Renderer selbst, lässt es sich von außen nicht beenden. Dann gibt Chiffre nach
     * dieser Zeit auf (Öffnen plus PDF plus etwas Luft), meldet einen Fehler und verwirft, was später noch kommt.
     */
    static final long PDF_GIVE_UP_MS = READ_TIMEOUT_MS + PDF_TIMEOUT_MS + 5_000L;

    private ShareLimits() {
    }

    /** Eine Grenze ist überschritten: "big" (Datei), "read" (Gelesenes), "pixels" (Bildpunkte) oder "budget" (JPEGs). */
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

    /** Das Zeitlimit einer Datei ist abgelaufen, während sie gelesen wurde. Nur diese Datei scheitert. */
    static final class TimedOut extends IOException {
        TimedOut() {
            super("timeout");
        }
    }

    interface Cancel {
        boolean cancelled();
    }

    /** Erzeugt das JPEG Nummer i (ein Bild oder eine PDF-Seite). */
    interface Item {
        byte[] make(int i) throws IOException;
    }

    static void closeQuietly(Closeable c) {
        if (c == null) {
            return;
        }
        try {
            c.close();
        } catch (IOException | RuntimeException e) {
            // schon zu
        }
    }

    /**
     * Ein Teilen-Vorgang. Merkt sich die gerade gelesene Datei, damit ein Abbruch oder das Zeitlimit sie schließen kann:
     * Ein Lesen, das in einer fremden App hängt, endet dann mit einem Fehler statt ewig zu warten.
     */
    /**
     * Begrenzte Plätze, etwa für PDF-Vorgänge. Ein Platz wird erst mit release wieder frei; wer ihn hält, bis sein Faden
     * wirklich endet, zählt also auch dann weiter, wenn der Vorgang längst aufgegeben ist.
     */
    static final class Slots {
        private final int max;
        private int used;

        Slots(int max) {
            this.max = max;
        }

        synchronized boolean tryTake() {
            if (used >= max) {
                return false;
            }
            used++;
            return true;
        }

        synchronized void release() {
            if (used > 0) {
                used--;
            }
        }

        synchronized int used() {
            return used;
        }
    }

    static final class Job implements Cancel {
        private static final ScheduledExecutorService WATCH = watchdog();
        private boolean cancelled;
        private Closeable open;
        private ScheduledFuture<?> timer;

        private static ScheduledExecutorService watchdog() {
            ScheduledThreadPoolExecutor ex = new ScheduledThreadPoolExecutor(1, r -> {
                Thread t = new Thread(r, "chiffre-share-watch");
                t.setDaemon(true);
                return t;
            });
            ex.setRemoveOnCancelPolicy(true);
            return ex;
        }

        @Override
        public synchronized boolean cancelled() {
            return cancelled;
        }

        /** Die Datei, die jetzt gelesen wird. Ist der Vorgang schon abgebrochen, wird sie sofort geschlossen. */
        void attach(Closeable c, long timeoutMs) throws Cancelled {
            synchronized (this) {
                if (!cancelled) {
                    open = c;
                    timer = WATCH.schedule(() -> expire(c), timeoutMs, TimeUnit.MILLISECONDS);
                    return;
                }
            }
            closeQuietly(c);
            throw new Cancelled();
        }

        /**
         * Ist c noch die offene Datei? Nach Abbruch oder Zeitlimit nicht mehr; was danach noch gelesen oder gerendert
         * wurde, zählt nicht.
         */
        synchronized boolean holds(Closeable c) {
            return !cancelled && c != null && open == c;
        }

        /** Fertig gelesen: das Zeitlimit gilt nicht mehr. */
        synchronized void detach(Closeable c) {
            if (open == c) {
                open = null;
                if (timer != null) {
                    timer.cancel(false);
                    timer = null;
                }
            }
        }

        /** Abbrechen: schließt die offene Datei, jede weitere Arbeit endet beim nächsten Schritt. */
        void cancel() {
            Closeable c;
            synchronized (this) {
                cancelled = true;
                c = open;
                open = null;
                if (timer != null) {
                    timer.cancel(false);
                    timer = null;
                }
            }
            closeQuietly(c);
        }

        private void expire(Closeable c) {
            synchronized (this) {
                if (open != c) {
                    return;
                }
                open = null;
                timer = null;
            }
            closeQuietly(c);   // nur diese Datei scheitert, die übrigen kommen trotzdem
        }
    }

    /**
     * Liest den ganzen Strom, höchstens max Bytes. hint ist die Größe, die die andere App nennt (-1: unbekannt); sie
     * spart nur Kopieren, verlassen wird sich nicht darauf. Genau max Bytes sind erlaubt, ein Byte mehr nicht. Jedes
     * gelesene Stück wird von read abgebucht (Gesamtmenge eines Teilens); angefordert wird nie mehr als der Rest plus
     * ein Byte, über die Grenze hinaus wird also höchstens ein Byte gelesen. cancel wird bei jedem Stück geprüft.
     */
    static byte[] readAll(InputStream in, long hint, long max, Budget read, Cancel cancel) throws IOException {
        if (hint > max) {
            throw new TooBig("big");
        }
        long first = hint >= 0 ? Math.max(hint, 1) : Math.min(256L * 1024, Math.max(max, 1));
        byte[] buf = new byte[(int) Math.min(first, Math.max(1, Math.min(max, read.left() + 1)))];
        int n = 0;
        while (true) {
            if (cancel.cancelled()) {
                throw new Cancelled();
            }
            if (n == buf.length) {
                int b = in.read();
                if (b < 0) {
                    return buf;
                }
                if (n + 1L > max) {
                    throw new TooBig("big");
                }
                if (!read.tryAdd(1)) {
                    throw new TooBig("read");
                }
                buf = Arrays.copyOf(buf, (int) Math.min(Math.max(buf.length * 2L, n + 1L), max));
                buf[n++] = (byte) b;
                continue;
            }
            // nie mehr anfordern, als die Gesamtmenge noch erlaubt, plus ein Byte: das zeigt nur, ob die Datei weitergeht
            int want = (int) Math.min(buf.length - n, read.left() + 1);
            int r = in.read(buf, n, want);
            if (r < 0) {
                return n == buf.length ? buf : Arrays.copyOf(buf, n);
            }
            if (!read.tryAdd(r)) {
                throw new TooBig("read");
            }
            n += r;
        }
    }

    /**
     * Liest eine geöffnete Datei mit Zeitlimit (seit 1.45.85). Hat das Zeitlimit während des Lesens zugeschlagen, gilt
     * die Datei als gescheitert (TimedOut), auch wenn das Lesen danach scheinbar fertig wurde: Je nach Datei endet ein
     * Lesen, dessen Datei gerade geschlossen wurde, wie ein normales Dateiende, und es kämen abgeschnittene Bytes zurück.
     * Ein Abbruch bleibt ein Abbruch (Cancelled). Danach gilt das Zeitlimit nicht mehr.
     */
    static byte[] readTimed(InputStream in, long hint, long max, Budget read, Job job, long timeoutMs) throws IOException {
        job.attach(in, timeoutMs);
        try {
            byte[] data = readAll(in, hint, max, read, job);
            if (!job.holds(in)) {
                if (job.cancelled()) {
                    throw new Cancelled();
                }
                throw new TimedOut();
            }
            return data;
        } finally {
            job.detach(in);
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

    /**
     * Ein ausgewähltes Bild (Galerie oder Kamera) bleibt unverändert, wenn es klein genug ist und die Web-App sein
     * Format selbst lesen kann. Sonst verkleinert Android es vorher (seit 1.45.88): große Fotos, HEIC und Unbekanntes.
     */
    static boolean keepOriginal(int w, int h, String mime, int longSide) {
        if (w <= 0 || h <= 0 || longSide <= 0 || Math.max(w, h) > longSide) {
            return false;
        }
        return "image/jpeg".equals(mime) || "image/png".equals(mime) || "image/webp".equals(mime)
                || "image/gif".equals(mime) || "image/bmp".equals(mime);
    }

    /** Wie viele Bytes zusammen erlaubt sind (JPEGs oder Gelesenes). Prüfen und Buchen in einem Schritt. */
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
        int skipped;       // nicht lesbar, zu groß, nicht mehr versucht oder passte nicht mehr ins Budget
        boolean perm;      // mindestens eines: Freigabe der anderen App abgelaufen
        boolean big;       // mindestens eines: Datei, Gelesenes, Bildpunkte oder Budget zu groß
    }

    /**
     * Geteilte Bilder nacheinander: höchstens maxItems Dateien werden versucht. Ein Bild, das nicht lesbar oder zu groß
     * ist oder nicht mehr ins Budget passt, wird übersprungen; die übrigen kommen trotzdem. Ist das Budget fast
     * aufgebraucht (weniger als MIN_LEFT), wird nichts mehr gelesen.
     */
    static Images collectImages(int count, int maxItems, Item item, Budget budget, Cancel cancel, List<byte[]> out)
            throws Cancelled {
        Images res = new Images();
        for (int i = 0; i < count; i++) {
            if (cancel.cancelled()) {
                out.clear();
                throw new Cancelled();
            }
            if (i >= maxItems) {
                res.skipped += count - i;
                break;
            }
            if (budget.left() < MIN_LEFT) {
                res.skipped += count - i;
                res.big = true;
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
