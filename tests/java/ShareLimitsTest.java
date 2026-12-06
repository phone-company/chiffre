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
            byte[] d = ShareLimits.readAll(new Source(size), hint, ShareLimits.MAX_SRC_BYTES);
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
            ShareLimits.readAll(s200, -1, max);
        } catch (ShareLimits.TooBig e) {
            // erwartet
        }
        check(s200.served <= max + 1, "unbekannte Größe, 200 MB: höchstens 30 MB + 1 Byte gelesen (" + s200.served + ")");
        check(readErr(max, max).isEmpty(), "genau 30 MB mit Größenangabe: wird gelesen");
        check(readErr(max, -1).isEmpty(), "genau 30 MB ohne Größenangabe: wird gelesen");
        check("big".equals(readErr(max + 1, max + 1)), "30 MB + 1 Byte mit Größenangabe: abgelehnt");
        Source pre = new Source(max + 1);
        try {
            ShareLimits.readAll(pre, max + 1, max);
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
        boolean same = true;
        int[][] usual = {{4080, 3072}, {3072, 4080}, {8160, 6144}, {4000, 3000}, {1920, 1080}, {1080, 2400},
            {12000, 8000}, {2560, 2560}, {5119, 3000}, {640, 480}, {1, 1}, {9000, 300}};
        for (int[] d : usual) {
            int a = ShareLimits.sampleFor(d[0], d[1], 2560);
            int b = oldSample(d[0], d[1], 2560);
            if (a != b) {
                same = false;
                System.out.println("        anders bei " + d[0] + "×" + d[1] + ": " + a + " statt " + b);
            }
        }
        check(same, "übliche Fotos (Pixel 12,5 MP und 50 MP, 12 MP, Full HD …): dieselbe Verkleinerung wie bisher");
        long worst = 0;
        Random r = new Random(1);
        for (int k = 0; k < 200000; k++) {
            int w = 1 + r.nextInt(20000), h = 1 + r.nextInt(20000);
            int s = ShareLimits.sampleFor(w, h, 2560);
            if (s > 0) {
                worst = Math.max(worst, ((w + (long) s - 1) / s) * ((h + (long) s - 1) / s));
            } else if (s == 0 || (long) w * h <= ShareLimits.MAX_PIXELS) {
                worst = Long.MAX_VALUE;
            }
        }
        check(worst <= ShareLimits.DECODE_PIXELS, "200.000 zufällige Maße: nie mehr als 16 MP im Speicher (höchstens " + worst / 1_000_000.0 + " MP)");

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

        System.out.println();
        System.out.println(ok + " ok, " + bad + " Fehler");
        System.exit(bad == 0 ? 0 : 1);
    }
}
