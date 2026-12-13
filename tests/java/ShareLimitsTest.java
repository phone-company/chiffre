package app.chiffre;

import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

/*
 * Prüft die Grenzen beim Teilen in Chiffre (app/src/main/java/app/chiffre/ShareLimits.java) mit echtem Java,
 * ohne Android. Aufruf aus dem Projektordner:  bash tests/java/run.sh
 */
public final class ShareLimitsTest {
    private static int ok = 0;
    private static int bad = 0;
    private static final long MB = 1024L * 1024;

    private static void check(boolean cond, String what) {
        if (cond) {
            ok++;
            System.out.println("ok      " + what);
        } else {
            bad++;
            System.out.println("FEHLER  " + what);
        }
    }

    /** Liefert n Bytes in zufälligen Stücken wie eine Pipe, ohne sie vorher anzulegen. */
    private static final class Source extends InputStream {
        private final long n;
        private long pos = 0;
        private final Random rnd = new Random(7);
        long served = 0;

        Source(long n) {
            this.n = n;
        }

        @Override
        public int read() {
            if (pos >= n) {
                return -1;
            }
            served++;
            return (int) (pos++ & 0xff);
        }

        @Override
        public int read(byte[] b, int off, int len) {
            if (len == 0) {
                return 0;
            }
            if (pos >= n) {
                return -1;
            }
            int k = (int) Math.min(Math.min(len, 1 + rnd.nextInt(256 * 1024)), n - pos);
            for (int i = 0; i < k; i++) {
                b[off + i] = (byte) (pos + i);
            }
            pos += k;
            served += k;
            return k;
        }
    }

    private static String readErr(long size, long hint) {
        try {
            byte[] d = ShareLimits.readAll(new Source(size), hint, ShareLimits.MAX_SRC_BYTES, unlimited(), NEVER);
            if (d.length != size) {
                return "len " + d.length;
            }
            for (int i = 0; i < d.length; i += 4093) {
                if (d[i] != (byte) i) {
                    return "inhalt";
                }
            }
            return "";
        } catch (ShareLimits.TooBig e) {
            return e.getMessage();
        } catch (IOException e) {
            return "io";
        }
    }

    private static final ShareLimits.Cancel NEVER = () -> false;

    private static String readErrWith(long size, long hint, ShareLimits.Budget read) {
        try {
            byte[] d = ShareLimits.readAll(new Source(size), hint, ShareLimits.MAX_SRC_BYTES, read, () -> false);
            return d.length == size ? "" : "len";
        } catch (ShareLimits.TooBig e) {
            return e.getMessage();
        } catch (IOException e) {
            return "io";
        }
    }

    private static ShareLimits.Budget unlimited() {
        return new ShareLimits.Budget(Long.MAX_VALUE / 4);
    }

    /** Ein Lesen, das hängt, bis jemand den Strom schließt (wie eine fremde App, die nichts liefert). */
    private static final class Blocking extends InputStream {
        private boolean closed;
        volatile boolean wasClosed;

        @Override
        public synchronized int read() throws IOException {
            while (!closed) {
                try {
                    wait();
                } catch (InterruptedException e) {
                    throw new java.io.InterruptedIOException();
                }
            }
            throw new IOException("geschlossen");
        }

        @Override
        public int read(byte[] b, int off, int len) throws IOException {
            return read();
        }

        @Override
        public synchronized void close() {
            closed = true;
            wasClosed = true;
            notifyAll();
        }
    }

    /**
     * Liefert langsam Bytes (alle stepMs ein Stück). Wird der Strom geschlossen, endet das Lesen wie ein normales
     * Dateiende (-1), so wie es eine Pipe tun kann: Wer nicht prüft, bekäme abgeschnittene Bytes als vollständig.
     */
    private static final class EofOnClose extends InputStream {
        private final int total;
        private final long stepMs;
        private int pos = 0;
        private volatile boolean closed;

        EofOnClose(int total, long stepMs) {
            this.total = total;
            this.stepMs = stepMs;
        }

        @Override
        public int read() throws IOException {
            byte[] one = new byte[1];
            int r = read(one, 0, 1);
            return r < 0 ? -1 : one[0] & 0xff;
        }

        @Override
        public int read(byte[] b, int off, int len) throws IOException {
            if (closed || pos >= total) {
                return -1;
            }
            try {
                Thread.sleep(stepMs);
            } catch (InterruptedException e) {
                throw new java.io.InterruptedIOException();
            }
            if (closed) {
                return -1;
            }
            int k = Math.min(Math.min(len, 1000), total - pos);
            pos += k;
            return k;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    /** Liest mit readTimed in einem eigenen Faden: "ok:<Bytes>", "zeitlimit", "abgebrochen" oder "fehler". */
    private static String readTimedInThread(InputStream in, ShareLimits.Job job, long timeoutMs, long cancelAfterMs) throws Exception {
        final String[] res = { "läuft" };
        Thread th = new Thread(() -> {
            try {
                byte[] d = ShareLimits.readTimed(in, -1, ShareLimits.MAX_SRC_BYTES, unlimited(), job, timeoutMs);
                res[0] = "ok:" + d.length;
            } catch (ShareLimits.TimedOut e) {
                res[0] = "zeitlimit";
            } catch (ShareLimits.Cancelled e) {
                res[0] = "abgebrochen";
            } catch (IOException e) {
                res[0] = "fehler";
            }
        });
        th.start();
        if (cancelAfterMs > 0) {
            Thread.sleep(cancelAfterMs);
            job.cancel();
        }
        th.join(10_000);
        return res[0];
    }

    /** Liest in einem eigenen Faden und gibt zurück, wie es endete ("ok", Fehlertext) und nach wie vielen ms. */
    private static Object[] readInThread(InputStream in, ShareLimits.Job job, long timeoutMs, Runnable meanwhile) throws Exception {
        final Object[] res = { "läuft", 0L };
        long t0 = System.currentTimeMillis();
        Thread th = new Thread(() -> {
            try {
                job.attach(in, timeoutMs);
                try {
                    ShareLimits.readAll(in, -1, ShareLimits.MAX_SRC_BYTES, unlimited(), job);
                    res[0] = "ok";
                } finally {
                    job.detach(in);
                }
            } catch (ShareLimits.Cancelled e) {
                res[0] = "abgebrochen";
            } catch (IOException e) {
                res[0] = "fehler";
            }
            res[1] = System.currentTimeMillis() - t0;
        });
        th.start();
        if (meanwhile != null) {
            Thread.sleep(200);
            meanwhile.run();
        }
        th.join(5000);
        return res;
    }

    private static ShareLimits.Item sized(long... sizes) {
        return i -> new byte[(int) sizes[i]];
    }

    private static long sum(List<byte[]> l) {
        long s = 0;
        for (byte[] b : l) {
            s += b.length;
        }
        return s;
    }

    /** Die Regel bis 1.45.80: so lange halbieren, bis die lange Seite unter 2 * longSide liegt. */
    private static int oldSample(int w, int h, int longSide) {
        int s = 1;
        while (Math.max(w, h) / (s * 2) >= longSide) {
            s *= 2;
        }
        return s;
    }

    public static void main(String[] args) throws Exception {
        final long max = ShareLimits.MAX_SRC_BYTES;

        System.out.println("— Dateigröße (30 MB), auch ohne Angabe");
        check(readErr(10 * MB, -1).isEmpty(), "unbekannte Größe, 10 MB: wird gelesen");
        check("big".equals(readErr(max + 1, -1)), "unbekannte Größe, 30 MB + 1 Byte: abgelehnt");
        check("big".equals(readErr(200 * MB, -1)), "unbekannte Größe, 200 MB: abgelehnt");
        Source s200 = new Source(200 * MB);
        try {
            ShareLimits.readAll(s200, -1, max, unlimited(), NEVER);
        } catch (ShareLimits.TooBig e) {
            // erwartet
        }
        check(s200.served <= max + 1, "unbekannte Größe, 200 MB: höchstens 30 MB + 1 Byte gelesen (" + s200.served + ")");
        check(readErr(max, max).isEmpty(), "genau 30 MB mit Größenangabe: wird gelesen");
        check(readErr(max, -1).isEmpty(), "genau 30 MB ohne Größenangabe: wird gelesen");
        check("big".equals(readErr(max + 1, max + 1)), "30 MB + 1 Byte mit Größenangabe: abgelehnt");
        Source pre = new Source(max + 1);
        try {
            ShareLimits.readAll(pre, max + 1, max, unlimited(), NEVER);
        } catch (ShareLimits.TooBig e) {
            // erwartet
        }
        check(pre.served == 0, "30 MB + 1 Byte mit Größenangabe: abgelehnt, ohne zu lesen");
        check("big".equals(readErr(max + 1, 1024)), "falsche Angabe (1 KB), liefert 30 MB + 1 Byte: abgelehnt");
        check(readErr(5 * MB, 1024).isEmpty(), "falsche Angabe (1 KB), liefert 5 MB: richtig gelesen");
        check(readErr(1024, 5 * MB).isEmpty(), "falsche Angabe (5 MB), liefert 1 KB: richtig gelesen");
        check(readErr(0, -1).isEmpty() && readErr(0, 0).isEmpty(), "leere Datei: leer gelesen (später „kein Bild“)");

        System.out.println("— Bildpunkte (100 MP) und Verkleinerung");
        check(ShareLimits.sampleFor(10001, 10000, 2560) == -1, "Bild mit 100,01 MP: abgelehnt");
        check(ShareLimits.sampleFor(16320, 12240, 2560) == -1, "Bild mit 200 MP: abgelehnt");
        check(ShareLimits.sampleFor(100000, 100000, 2560) == -1, "Bild mit 10.000 MP (Bombe): abgelehnt");
        check(ShareLimits.sampleFor(Integer.MAX_VALUE, Integer.MAX_VALUE, 2560) == -1, "Maße am Zahlenende: abgelehnt, kein Überlauf");
        int s100 = ShareLimits.sampleFor(10000, 10000, 2560);
        long d100 = (long) Math.ceil(10000.0 / s100) * (long) Math.ceil(10000.0 / s100);
        check(s100 > 0 && d100 <= ShareLimits.DECODE_PIXELS, "Bild mit genau 100 MP: erlaubt, dekodiert " + d100 / 1_000_000.0 + " MP");
        int s99 = ShareLimits.sampleFor(11500, 8600, 2560);
        long d99 = (long) Math.ceil(11500.0 / s99) * (long) Math.ceil(8600.0 / s99);
        check(s99 > 0 && d99 <= ShareLimits.DECODE_PIXELS, "Bild knapp unter der Grenze (98,9 MP): erlaubt, dekodiert " + d99 / 1_000_000.0 + " MP");
        check(ShareLimits.sampleFor(0, 100, 2560) == 0 && ShareLimits.sampleFor(100, -1, 2560) == 0, "ungültige Maße: kein Bild");
        boolean enough = true;
        int[][] usual = {{4080, 3072}, {3072, 4080}, {8160, 6144}, {4000, 3000}, {1920, 1080}, {1080, 2400},
            {12000, 8000}, {2560, 2560}, {5119, 3000}, {640, 480}, {1, 1}, {9000, 300}, {4608, 3456}, {5712, 4284}};
        for (int[] d : usual) {
            int sm = ShareLimits.sampleFor(d[0], d[1], 2560);
            long lng = (Math.max(d[0], d[1]) + (long) sm - 1) / sm;
            if (lng < Math.min(Math.max(d[0], d[1]), 1280)) {
                enough = false;
                System.out.println("        zu klein bei " + d[0] + "×" + d[1] + ": " + lng + " px");
            }
        }
        check(enough, "übliche Fotos (Pixel 12,5 und 50 MP, iPhone 24 MP, 16 MP, Full HD …): dekodiert immer mindestens 1280 px, so groß wird gespeichert");
        long worst = 0;
        long smallest = Long.MAX_VALUE;
        Random r = new Random(1);
        for (int k = 0; k < 200000; k++) {
            int w = 1 + r.nextInt(20000), h = 1 + r.nextInt(20000);
            int s = ShareLimits.sampleFor(w, h, 2560);
            if (s > 0) {
                worst = Math.max(worst, ((w + (long) s - 1) / s) * ((h + (long) s - 1) / s));
                long lng = (Math.max(w, h) + (long) s - 1) / s;
                smallest = Math.min(smallest, lng - Math.min(Math.max(w, h), 1280));
            } else if (s == 0 || (long) w * h <= ShareLimits.MAX_PIXELS) {
                worst = Long.MAX_VALUE;
            }
        }
        check(ShareLimits.DECODE_PIXELS == 12_000_000L && worst <= ShareLimits.DECODE_PIXELS, "200.000 zufällige Maße: nie mehr als 12 MP im Speicher (höchstens " + worst / 1_000_000.0 + " MP)");
        check(smallest >= 0, "200.000 zufällige Maße: die lange Seite reicht immer für die gespeicherten 1280 px");

        System.out.println("— Summe aller JPEGs (40 MB), atomar");
        long[] three = new long[20];
        java.util.Arrays.fill(three, 3 * MB);
        List<byte[]> out = new ArrayList<>();
        ShareLimits.Budget b1 = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        ShareLimits.Images res = ShareLimits.collectImages(20, 20, sized(three), b1, NEVER, out);
        check(out.size() == 13 && res.skipped == 7 && res.big, "20 Bilder à 3 MB (60 MB): 13 übernommen, 7 nicht übernommen");
        check(sum(out) <= 40 * MB && b1.used() == sum(out), "dabei nie über 40 MB (" + sum(out) / MB + " MB gebucht)");
        long[] mixed = new long[20];
        java.util.Arrays.fill(mixed, 6 * MB);
        mixed[19] = 1 * MB;
        out.clear();
        ShareLimits.Budget b2 = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        res = ShareLimits.collectImages(20, 20, sized(mixed), b2, NEVER, out);
        check(out.size() == 7 && b2.used() == 37 * MB && res.skipped == 13, "19 große Bilder und ein kleines am Ende: das kleine passt noch hinein");
        long[] exact = {20 * MB, 20 * MB, 1};
        out.clear();
        ShareLimits.Budget b3 = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        ShareLimits.collectImages(3, 20, sized(exact), b3, NEVER, out);
        check(out.size() == 2 && b3.used() == 40 * MB, "genau 40 MB passen, ein Byte mehr nicht");
        long[] many = new long[25];
        java.util.Arrays.fill(many, 100 * 1024);
        out.clear();
        res = ShareLimits.collectImages(25, 20, sized(many), new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), NEVER, out);
        check(out.size() == 20 && res.skipped == 5, "25 kleine Bilder: höchstens 20 übernommen, 5 gezählt");
        AtomicInteger tried = new AtomicInteger();
        out.clear();
        res = ShareLimits.collectImages(25, 20, i -> {
            tried.incrementAndGet();
            if (i < 5) {
                throw new IOException("kein Bild");
            }
            return new byte[1000];
        }, new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), NEVER, out);
        check(tried.get() == 20 && out.size() == 15 && res.skipped == 10, "25 Dateien, die ersten 5 unlesbar: nur 20 versucht, 15 übernommen, 10 gezählt");
        tried.set(0);
        out.clear();
        ShareLimits.Budget full = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        full.tryAdd(ShareLimits.MAX_TOTAL_BYTES - 10 * 1024);
        res = ShareLimits.collectImages(10, 20, i -> {
            tried.incrementAndGet();
            return new byte[1000];
        }, full, NEVER, out);
        check(tried.get() == 0 && res.skipped == 10 && res.big, "Budget fast voll (weniger als 64 KB frei): keine Datei wird mehr gelesen");
        ShareLimits.Budget shared = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        AtomicInteger wins = new AtomicInteger();
        CountDownLatch go = new CountDownLatch(1);
        List<Thread> ts = new ArrayList<>();
        for (int t = 0; t < 8; t++) {
            Thread th = new Thread(() -> {
                try {
                    go.await();
                } catch (InterruptedException e) {
                    return;
                }
                for (int k = 0; k < 1000; k++) {
                    if (shared.tryAdd(1 * MB / 8)) {
                        wins.incrementAndGet();
                    }
                }
            });
            ts.add(th);
            th.start();
        }
        go.countDown();
        for (Thread th : ts) {
            th.join();
        }
        check(wins.get() == 320 && shared.used() == 40 * MB, "8 Threads gleichzeitig: genau 40 MB gebucht, nie mehr (" + wins.get() + " Buchungen)");

        System.out.println("— PDF: ganz oder gar nicht, auch beim Budget");
        ShareLimits.Budget b4 = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        b4.tryAdd(35 * MB);
        List<byte[]> pdf = new ArrayList<>();
        String err = "";
        try {
            ShareLimits.collectAll(5, sized(2 * MB, 2 * MB, 2 * MB, 2 * MB, 2 * MB), b4, NEVER, pdf);
        } catch (ShareLimits.TooBig e) {
            err = e.getMessage();
        }
        check("budget".equals(err) && pdf.isEmpty() && b4.used() == 35 * MB, "PDF über dem restlichen Budget: abgelehnt, nichts bleibt übrig, Budget zurück");
        List<byte[]> big = new ArrayList<>();
        err = "";
        try {
            long[] pages = new long[20];
            java.util.Arrays.fill(pages, 2100 * 1024);
            ShareLimits.collectAll(20, sized(pages), new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), NEVER, big);
        } catch (ShareLimits.TooBig e) {
            err = e.getMessage();
        }
        check("budget".equals(err) && big.isEmpty(), "PDF mit 20 Seiten à 2,05 MB (41 MB): abgelehnt");
        List<byte[]> fine = new ArrayList<>();
        long[] pages = new long[20];
        java.util.Arrays.fill(pages, 1900 * 1024);
        ShareLimits.Budget b5 = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        ShareLimits.collectAll(20, sized(pages), b5, NEVER, fine);
        check(fine.size() == 20 && b5.used() <= 40 * MB, "PDF mit 20 Seiten à 1,86 MB (37 MB): alle Seiten übernommen");
        err = "";
        List<byte[]> broken = new ArrayList<>();
        try {
            ShareLimits.collectAll(4, i -> {
                if (i == 2) {
                    throw new IOException("kaputt");
                }
                return new byte[1000];
            }, new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), NEVER, broken);
        } catch (IOException e) {
            err = e.getMessage();
        }
        check("kaputt".equals(err) && broken.isEmpty(), "PDF mit kaputter Seite: abgelehnt, keine halben Dokumente");

        System.out.println("— Bilder und PDF zusammen");
        ShareLimits.Budget both = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        List<byte[]> all = new ArrayList<>();
        long[] ten = new long[10];
        java.util.Arrays.fill(ten, 3 * MB);
        ShareLimits.collectImages(10, 20, sized(ten), both, NEVER, all);
        err = "";
        try {
            ShareLimits.collectAll(6, sized(2 * MB, 2 * MB, 2 * MB, 2 * MB, 2 * MB, 2 * MB), both, NEVER, all);
        } catch (ShareLimits.TooBig e) {
            err = e.getMessage();
        }
        check("budget".equals(err) && all.size() == 10 && both.used() == 30 * MB, "10 Bilder (30 MB), dann PDF mit 12 MB: PDF abgelehnt, Bilder bleiben unverändert");
        ShareLimits.collectAll(4, sized(2 * MB, 2 * MB, 2 * MB, 2 * MB), both, NEVER, all);
        check(all.size() == 14 && both.used() == 38 * MB, "danach PDF mit 8 MB: passt, zusammen 38 MB");
        List<byte[]> mix = new ArrayList<>();
        res = ShareLimits.collectImages(4, 20, i -> {
            if (i == 1) {
                throw new IOException("kein Bild");   // eine PDF unter Bildern: lässt sich nicht als Bild lesen
            }
            if (i == 2) {
                throw new ShareLimits.TooBig("pixels");
            }
            return new byte[1000];
        }, new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), NEVER, mix);
        check(mix.size() == 2 && res.skipped == 2 && res.big && !res.perm, "PDF und zu großes Bild zwischen Bildern: beide übersprungen, die Bilder kommen");
        res = ShareLimits.collectImages(3, 20, i -> {
            if (i == 0) {
                throw new SecurityException("abgelaufen");
            }
            if (i == 1) {
                throw new OutOfMemoryError("zu wenig Speicher");
            }
            return new byte[1000];
        }, new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), NEVER, mix);
        check(res.perm && res.skipped == 2, "abgelaufene Freigabe und Speichermangel: übersprungen, es geht weiter");

        System.out.println("— Gesamtmenge des Gelesenen (120 MB)");
        ShareLimits.Budget readAllB = new ShareLimits.Budget(ShareLimits.MAX_READ_TOTAL);
        int okFiles = 0;
        String stop = "";
        for (int k = 0; k < 5; k++) {
            try {
                ShareLimits.readAll(new Source(max), -1, max, readAllB, NEVER);
                okFiles++;
            } catch (ShareLimits.TooBig e) {
                stop = e.getMessage();
                break;
            }
        }
        check(okFiles == 4 && "read".equals(stop) && readAllB.used() <= ShareLimits.MAX_READ_TOTAL, "5 Dateien à 30 MB: nach 120 MB Gelesenem ist Schluss (" + okFiles + " gelesen)");
        ShareLimits.Budget readSome = new ShareLimits.Budget(ShareLimits.MAX_READ_TOTAL);
        readSome.tryAdd(ShareLimits.MAX_READ_TOTAL - 1024);
        Source tail = new Source(10 * MB);
        stop = "";
        try {
            ShareLimits.readAll(tail, 10 * MB, max, readSome, NEVER);
        } catch (ShareLimits.TooBig e) {
            stop = e.getMessage();
        }
        check("read".equals(stop) && tail.served <= 1024 + 256 * 1024, "Rest der Gesamtmenge zu klein: das Lesen hört gleich auf (" + tail.served + " Bytes)");

        ShareLimits.Budget used110 = new ShareLimits.Budget(ShareLimits.MAX_READ_TOTAL);
        used110.tryAdd(110 * MB);
        Source s30 = new Source(30 * MB);
        stop = "";
        try {
            ShareLimits.readAll(s30, -1, max, used110, NEVER);
        } catch (ShareLimits.TooBig e) {
            stop = e.getMessage();
        }
        check("read".equals(stop) && 110 * MB + s30.served <= ShareLimits.MAX_READ_TOTAL + 1,
                "110 MB verbraucht, Datei ohne Größenangabe mit 30 MB: höchstens 120 MB + 1 Byte gelesen (" + (110 * MB + s30.served) + " Bytes)");
        ShareLimits.Budget rest10 = new ShareLimits.Budget(ShareLimits.MAX_READ_TOTAL);
        rest10.tryAdd(110 * MB);
        String ex = readErrWith(10 * MB, -1, rest10);
        check(ex.isEmpty() && rest10.left() == 0, "genau der Rest (10 MB) passt noch, ohne Größenangabe");
        ShareLimits.Budget exact2 = new ShareLimits.Budget(ShareLimits.MAX_READ_TOTAL);
        exact2.tryAdd(110 * MB);
        check("read".equals(readErrWith(10 * MB + 1, -1, exact2)), "ein Byte über den Rest: abgelehnt");

        System.out.println("— Abbruch und Zeitlimit beim Lesen");
        ShareLimits.Job jobA = new ShareLimits.Job();
        Blocking bA = new Blocking();
        Object[] ra = readInThread(bA, jobA, 30_000, jobA::cancel);
        check(bA.wasClosed && !"läuft".equals(ra[0]) && (long) ra[1] < 2000, "hängendes Lesen: Abbrechen schließt die Datei, das Lesen endet sofort (" + ra[0] + ", " + ra[1] + " ms)");
        ShareLimits.Job jobB = new ShareLimits.Job();
        Blocking bB = new Blocking();
        Object[] rb = readInThread(bB, jobB, 300, null);
        check(bB.wasClosed && "fehler".equals(rb[0]) && (long) rb[1] < 2000 && !jobB.cancelled(), "hängendes Lesen: nach dem Zeitlimit scheitert nur diese Datei (" + rb[1] + " ms), der Vorgang läuft weiter");
        ShareLimits.Job jobC = new ShareLimits.Job();
        jobC.cancel();
        Blocking bC = new Blocking();
        boolean refused = false;
        try {
            jobC.attach(bC, 30_000);
        } catch (ShareLimits.Cancelled e) {
            refused = true;
        }
        check(refused && bC.wasClosed, "schon abgebrochen: eine neue Datei wird gar nicht erst gelesen, sondern gleich geschlossen");
        ShareLimits.Job jobD = new ShareLimits.Job();
        Blocking bD = new Blocking();
        jobD.attach(bD, 300);
        jobD.detach(bD);
        Thread.sleep(600);
        check(!bD.wasClosed, "fertig gelesen: das Zeitlimit schließt danach nichts mehr");
        // PDF: nach Abbruch oder Zeitlimit zählt nicht mehr, was der Renderer noch liefert (holds)
        ShareLimits.Job jobH = new ShareLimits.Job();
        Blocking bH = new Blocking();
        jobH.attach(bH, 300);
        boolean heldBefore = jobH.holds(bH);
        Thread.sleep(600);
        check(heldBefore && !jobH.holds(bH) && bH.wasClosed && !jobH.cancelled(), "PDF: nach dem Zeitlimit ist die Datei zu und zählt nicht mehr (holds)");
        ShareLimits.Job jobI = new ShareLimits.Job();
        Blocking bI = new Blocking();
        jobI.attach(bI, 30_000);
        jobI.cancel();
        check(!jobI.holds(bI) && bI.wasClosed, "PDF: nach Abbruch zählt die Datei nicht mehr");
        ShareLimits.Job jobJ = new ShareLimits.Job();
        Blocking bJ = new Blocking();
        Blocking other = new Blocking();
        jobJ.attach(bJ, 30_000);
        boolean wrong = jobJ.holds(other) || jobJ.holds(null);
        jobJ.detach(bJ);
        check(!wrong && !jobJ.holds(bJ) && !bJ.wasClosed, "PDF: nur die gerade offene Datei zählt; nach dem Fertiglesen keine mehr");
        // Zeitlimit während des Lesens (1.45.85): eine Datei, die beim Schließen wie ein Dateiende endet
        ShareLimits.Job jobT = new ShareLimits.Job();
        String rt = readTimedInThread(new EofOnClose(100_000, 30), jobT, 300, 0);
        check("zeitlimit".equals(rt) && !jobT.cancelled(), "Zeitlimit mitten im Lesen: die Datei gilt als gescheitert, obwohl das Lesen scheinbar endete (" + rt + ")");
        ShareLimits.Job jobT0 = new ShareLimits.Job();
        EofOnClose cut = new EofOnClose(100_000, 30);
        jobT0.attach(cut, 300);
        byte[] cutData;
        try {
            cutData = ShareLimits.readAll(cut, -1, ShareLimits.MAX_SRC_BYTES, unlimited(), jobT0);
        } finally {
            jobT0.detach(cut);
        }
        check(cutData.length > 0 && cutData.length < 100_000, "Gegenprobe: ohne diese Prüfung kämen abgeschnittene Bytes zurück (" + cutData.length + " von 100000)");
        ShareLimits.Job jobT2 = new ShareLimits.Job();
        String rt2 = readTimedInThread(new EofOnClose(5_000, 10), jobT2, 2_000, 0);
        check("ok:5000".equals(rt2), "rechtzeitig fertig: alle Bytes kommen an (" + rt2 + ")");
        ShareLimits.Job jobT3 = new ShareLimits.Job();
        String rt3 = readTimedInThread(new EofOnClose(100_000, 30), jobT3, 30_000, 200);
        check("abgebrochen".equals(rt3), "Abbruch mitten im Lesen bleibt ein Abbruch, auch wenn der Strom wie ein Dateiende endet (" + rt3 + ")");
        ShareLimits.Job jobT4 = new ShareLimits.Job();
        EofOnClose done4 = new EofOnClose(2_000, 5);
        byte[] d4 = ShareLimits.readTimed(done4, -1, ShareLimits.MAX_SRC_BYTES, unlimited(), jobT4, 300);
        Thread.sleep(600);
        check(d4.length == 2_000 && !done4.closed && !jobT4.holds(done4), "nach readTimed gilt das Zeitlimit nicht mehr und schließt nichts nachträglich");
        ShareLimits.Job jobT5 = new ShareLimits.Job();
        String rt5 = readTimedInThread(new Blocking(), jobT5, 300, 0);
        check("fehler".equals(rt5) || "zeitlimit".equals(rt5), "hängendes Lesen mit readTimed: nach dem Zeitlimit scheitert die Datei (" + rt5 + ")");
        // PDF-Plätze: höchstens zwei, auch wenn viele gleichzeitig wollen; frei erst nach release
        ShareLimits.Slots slots = new ShareLimits.Slots(2);
        AtomicInteger got = new AtomicInteger();
        List<Thread> slotThreads = new ArrayList<>();
        java.util.concurrent.CountDownLatch slotGo = new java.util.concurrent.CountDownLatch(1);
        for (int k = 0; k < 50; k++) {
            Thread t = new Thread(() -> {
                try {
                    slotGo.await();
                } catch (InterruptedException e) {
                    return;
                }
                if (slots.tryTake()) {
                    got.incrementAndGet();
                }
            });
            slotThreads.add(t);
            t.start();
        }
        slotGo.countDown();
        for (Thread t : slotThreads) {
            t.join();
        }
        check(got.get() == 2 && slots.used() == 2 && !slots.tryTake(), "PDF-Plätze: von 50 gleichzeitigen Versuchen bekommen genau zwei einen Platz");
        // ein aufgegebener Vorgang, dessen Faden noch hängt, gibt seinen Platz nicht frei; erst wenn der Faden endet
        ShareLimits.Job hung = new ShareLimits.Job();
        hung.cancel();
        boolean stillFull = !slots.tryTake();
        slots.release();
        boolean oneFree = slots.tryTake() && !slots.tryTake();
        slots.release();
        slots.release();
        slots.release();   // zu oft freigegeben: bleibt bei null
        check(stillFull && oneFree && slots.used() == 0 && slots.tryTake() && slots.tryTake() && !slots.tryTake(),
                "PDF-Plätze: aufgegeben heißt nicht frei; frei wird ein Platz erst, wenn sein Faden endet");
        check(ShareLimits.PDF_GIVE_UP_MS > ShareLimits.READ_TIMEOUT_MS + ShareLimits.PDF_TIMEOUT_MS
                && ShareLimits.PDF_GIVE_UP_MS <= 120_000L, "PDF: aufgegeben wird erst nach Öffnen und PDF-Zeitlimit, spätestens nach 2 Minuten");
        ShareLimits.Job jobE = new ShareLimits.Job();
        AtomicInteger madeE = new AtomicInteger();
        List<byte[]> outE = new ArrayList<>();
        boolean cancelledE = false;
        try {
            ShareLimits.collectImages(10, 20, i -> {
                if (madeE.incrementAndGet() == 3) {
                    jobE.cancel();
                }
                return new byte[1000];
            }, new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), jobE, outE);
        } catch (ShareLimits.Cancelled e) {
            cancelledE = true;
        }
        check(cancelledE && outE.isEmpty() && madeE.get() == 3, "neues Teilen bricht das alte ab: nach dem laufenden Bild ist Schluss, nichts bleibt übrig");

        System.out.println("— Abbruch während des Imports");
        AtomicInteger made = new AtomicInteger();
        List<byte[]> part = new ArrayList<>();
        boolean cancelled = false;
        try {
            ShareLimits.collectImages(20, 20, i -> {
                made.incrementAndGet();
                return new byte[(int) MB];
            }, new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), () -> made.get() >= 5, part);
        } catch (ShareLimits.Cancelled e) {
            cancelled = true;
        }
        check(cancelled && part.isEmpty() && made.get() == 5, "Bilder: nach dem 5. abgebrochen, nichts bleibt in der Liste");
        made.set(0);
        part.clear();
        cancelled = false;
        ShareLimits.Budget b6 = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        try {
            ShareLimits.collectAll(20, i -> {
                made.incrementAndGet();
                return new byte[(int) MB];
            }, b6, () -> made.get() >= 3, part);
        } catch (ShareLimits.Cancelled e) {
            cancelled = true;
        }
        check(cancelled && part.isEmpty() && made.get() == 3 && b6.used() == 0, "PDF: nach der 3. Seite abgebrochen, nichts bleibt, Budget frei");
        made.set(0);
        part.clear();
        cancelled = false;
        try {
            ShareLimits.collectImages(1, 20, i -> {
                made.incrementAndGet();
                return new byte[10];
            }, new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES), () -> made.get() >= 1, part);
        } catch (ShareLimits.Cancelled e) {
            cancelled = true;
        }
        check(cancelled && part.isEmpty(), "Abbruch während des letzten Bildes: auch dann nichts übrig");

        System.out.println("— Ausgewählte Bilder (seit 1.45.88): klein und lesbar bleiben unverändert, sonst verkleinert Android");
        check(ShareLimits.keepOriginal(1080, 2400, "image/png", 2560), "Bildschirmfoto 1080 × 2400 (PNG): bleibt unverändert");
        check(ShareLimits.keepOriginal(2560, 1920, "image/jpeg", 2560), "Foto genau 2560 Pixel lang (JPEG): bleibt unverändert");
        check(!ShareLimits.keepOriginal(2561, 1920, "image/jpeg", 2560), "ein Pixel länger: wird verkleinert");
        check(!ShareLimits.keepOriginal(4080, 3072, "image/jpeg", 2560), "Pixel-Foto 12,5 MP: wird verkleinert");
        check(!ShareLimits.keepOriginal(8160, 6144, "image/jpeg", 2560), "Pixel-Foto 50 MP: wird verkleinert");
        check(!ShareLimits.keepOriginal(1200, 900, "image/heif", 2560), "kleines HEIC-Foto: Android wandelt es um (die Web-App liest HEIC nicht überall)");
        check(!ShareLimits.keepOriginal(1200, 900, null, 2560), "unbekanntes Format: Android versucht es");
        check(ShareLimits.keepOriginal(800, 600, "image/webp", 2560) && ShareLimits.keepOriginal(500, 500, "image/gif", 2560), "WebP und GIF, klein: bleiben unverändert");
        check(!ShareLimits.keepOriginal(0, 600, "image/jpeg", 2560) && !ShareLimits.keepOriginal(600, -1, "image/jpeg", 2560), "ohne gültige Maße: nicht unverändert durchreichen");

        System.out.println();
        System.out.println(ok + " ok, " + bad + " Fehler");
        System.exit(bad == 0 ? 0 : 1);
    }
}
