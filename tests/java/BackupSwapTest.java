package app.chiffre;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Random;

/*
 * Prüft den Austausch der Sicherung im Sicherungsordner (app/src/main/java/app/chiffre/BackupSwap.java) mit einem
 * nachgebauten Speicherort, der Fehler einstreuen kann: abbrechendes Schreiben, still verfälschtes oder gekürztes
 * Schreiben, keine Größenangabe, kein Löschen, keine Erlaubnis. Aufruf aus dem Projektordner: bash tests/java/run.sh
 */
public final class BackupSwapTest {
    private static int ok = 0;
    private static int bad = 0;

    private static void check(boolean cond, String what) {
        if (cond) {
            ok++;
            System.out.println("ok      " + what);
        } else {
            bad++;
            System.out.println("FEHLER  " + what);
        }
    }

    /** Ein Speicherort im Arbeitsspeicher. Fehler werden für den n-ten Schreibvorgang eingestellt (ab 1 gezählt). */
    private static final class Fake implements BackupSwap.Store<String> {
        final Map<String, byte[]> files = new HashMap<>();
        boolean reportSize = true;
        boolean deleteFails = false;
        boolean createFails = false;
        boolean noPermission = false;
        boolean openFails = false;
        boolean sizeThrows = false;
        int writes = 0;
        int failAt = 0;       // bricht nach der Hälfte mit IOException ab
        int corruptAt = 0;    // verfälscht still ein Byte
        int truncateAt = 0;   // schreibt still ein Byte zu wenig
        int padAt = 0;        // schreibt still ein Byte zu viel

        @Override
        public String find(String name) {
            return files.containsKey(name) ? name : null;
        }

        @Override
        public java.util.List<String> findAll(String prefix) {
            java.util.List<String> out = new java.util.ArrayList<>();
            for (String k : files.keySet()) {
                if (k.startsWith(prefix)) {
                    out.add(k);
                }
            }
            return out;
        }

        @Override
        public String create(String name) {
            if (noPermission) {
                throw new SecurityException("keine Erlaubnis");
            }
            if (createFails) {
                return null;
            }
            String n = name;
            int k = 1;
            while (files.containsKey(n)) {
                n = name + " (" + k++ + ")";   // wie Android bei schon vorhandenem Namen
            }
            files.put(n, new byte[0]);
            return n;
        }

        @Override
        public boolean write(String doc, byte[] bytes) throws IOException {
            writes++;
            if (writes == failAt) {
                files.put(doc, Arrays.copyOf(bytes, bytes.length / 2));
                throw new IOException("Stick gezogen");
            }
            byte[] b = bytes.clone();
            if (writes == corruptAt && b.length > 0) {
                b[b.length / 2] ^= 0x5a;
            }
            if (writes == truncateAt) {
                b = Arrays.copyOf(b, Math.max(0, b.length - 1));
            }
            if (writes == padAt) {
                b = Arrays.copyOf(b, b.length + 1);
            }
            files.put(doc, b);
            return true;
        }

        @Override
        public long size(String doc) {
            if (sizeThrows) {
                throw new IllegalStateException("Anbieter kann keine Größe");
            }
            return reportSize ? files.get(doc).length : -1;
        }

        @Override
        public InputStream open(String doc) {
            return openFails ? null : new ByteArrayInputStream(files.get(doc));
        }

        @Override
        public void delete(String doc) {
            if (!deleteFails) {
                files.remove(doc);
            }
        }

        boolean has(String name, byte[] content) {
            return files.containsKey(name) && Arrays.equals(files.get(name), content);
        }

        int copiesWith(byte[] content) {
            int k = 0;
            for (Map.Entry<String, byte[]> e : files.entrySet()) {
                if (e.getKey().startsWith(BackupSwap.TMP_PREFIX) && Arrays.equals(e.getValue(), content)) {
                    k++;
                }
            }
            return k;
        }

        boolean anyComplete(byte[]... contents) {
            for (byte[] f : files.values()) {
                for (byte[] c : contents) {
                    if (Arrays.equals(f, c)) {
                        return true;
                    }
                }
            }
            return false;
        }
    }

    private static byte[] data(int seed, int len) {
        byte[] b = new byte[len];
        new Random(seed).nextBytes(b);
        return b;
    }

    public static void main(String[] args) throws Exception {
        final String F = BackupSwap.FILE, T = BackupSwap.TMP;
        byte[] v1 = data(1, 200_000), v2 = data(2, 210_000), v3 = data(3, 190_000), v4 = data(4, 205_000);

        System.out.println("— Normalfall");
        Fake s = new Fake();
        check("ok".equals(BackupSwap.replace(s, v1)) && s.has(F, v1) && s.files.size() == 1, "erste Sicherung: nur die fertige Datei liegt im Ordner");
        check("ok".equals(BackupSwap.replace(s, v2)) && s.has(F, v2) && s.files.size() == 1, "zweite Sicherung ersetzt die erste, keine Kopie bleibt liegen");

        System.out.println("— Speicherort ohne Größenangabe: vollständig zurücklesen");
        Fake n = new Fake();
        n.reportSize = false;
        n.files.put(F, v1);
        check("ok".equals(BackupSwap.replace(n, v2)) && n.has(F, v2) && n.files.size() == 1, "ohne Größenangabe: Zurücklesen bestätigt, alte Kopie weg");
        n.corruptAt = n.writes + 2;   // die eigentliche Datei wird still verfälscht
        String r = BackupSwap.replace(n, v3);
        check("err".equals(r) && n.has(T, v3) && !n.has(F, v3), "ohne Größenangabe, Datei still verfälscht: Fehler gemeldet, vollständige Sicherheitskopie bleibt (" + r + ")");
        Fake n2 = new Fake();
        n2.reportSize = false;
        n2.files.put(F, v1);
        n2.truncateAt = 2;
        r = BackupSwap.replace(n2, v2);
        check("err".equals(r) && n2.has(T, v2), "ohne Größenangabe, ein Byte zu wenig geschrieben: Fehler, Kopie bleibt (" + r + ")");
        Fake n3 = new Fake();
        n3.reportSize = false;
        n3.files.put(F, v1);
        n3.padAt = 2;
        r = BackupSwap.replace(n3, v2);
        check("err".equals(r) && n3.has(T, v2), "ohne Größenangabe, ein Byte zu viel: Fehler, Kopie bleibt (" + r + ")");
        Fake n4 = new Fake();
        n4.reportSize = false;
        n4.files.put(F, v1);
        n4.corruptAt = 1;   // schon die Sicherheitskopie ist verfälscht
        r = BackupSwap.replace(n4, v2);
        check("err".equals(r) && n4.has(F, v1) && !n4.files.containsKey(T), "ohne Größenangabe, Kopie verfälscht: Fehler, die alte Sicherung bleibt unberührt (" + r + ")");
        Fake n5 = new Fake();
        n5.reportSize = false;
        n5.openFails = true;
        n5.files.put(F, v1);
        r = BackupSwap.replace(n5, v2);
        check("err".equals(r) && n5.has(F, v1), "ohne Größenangabe und ohne Zurücklesen: kein „ok“ ins Blaue, alte Sicherung bleibt (" + r + ")");

        Fake n6 = new Fake();
        n6.sizeThrows = true;
        n6.files.put(F, v1);
        check("ok".equals(BackupSwap.replace(n6, v2)) && n6.has(F, v2) && n6.files.size() == 1, "Größenabfrage wirft eine Ausnahme: Chiffre liest zurück statt abzubrechen");
        Fake n7 = new Fake();
        n7.sizeThrows = true;
        n7.files.put(F, v1);
        n7.corruptAt = 2;
        r = BackupSwap.replace(n7, v2);
        check("err".equals(r) && n7.has(T, v2), "Größenabfrage wirft, Datei still verfälscht: Zurücklesen erkennt es, Kopie bleibt (" + r + ")");

        System.out.println("— Speicherort mit richtiger Größe: trotzdem vollständig zurücklesen");
        Fake rs1 = new Fake();
        rs1.files.put(F, v1);
        rs1.corruptAt = 2;   // gleiche Länge, falscher Inhalt: an der Größe nicht zu erkennen
        r = BackupSwap.replace(rs1, v2);
        check("err".equals(r) && rs1.has(T, v2) && !rs1.has(F, v2), "richtige Größe, Datei still verfälscht: Zurücklesen erkennt es, Kopie bleibt (" + r + ")");
        Fake rs2 = new Fake();
        rs2.files.put(F, v1);
        rs2.corruptAt = 1;
        r = BackupSwap.replace(rs2, v2);
        check("err".equals(r) && rs2.has(F, v1) && !rs2.files.containsKey(T), "richtige Größe, Kopie verfälscht: Fehler, die alte Sicherung bleibt unberührt (" + r + ")");
        Fake rs3 = new Fake();
        rs3.files.put(F, v1);
        rs3.openFails = true;
        r = BackupSwap.replace(rs3, v2);
        check("err".equals(r) && rs3.has(F, v1), "richtige Größe, aber Zurücklesen unmöglich: kein „ok“, alte Sicherung bleibt (" + r + ")");

        System.out.println("— Abbrüche und Wiederholung");
        Fake a = new Fake();
        a.files.put(F, v1);
        a.failAt = 1;
        r = BackupSwap.replace(a, v2);
        check("away".equals(r) && a.has(F, v1) && !a.files.containsKey(T), "Abbruch beim Schreiben der Kopie: alte Sicherung heil, halbe Kopie weg (" + r + ")");
        Fake b = new Fake();
        b.files.put(F, v1);
        b.failAt = 2;
        r = BackupSwap.replace(b, v2);
        check("away".equals(r) && b.has(T, v2), "Abbruch beim Überschreiben der Datei: die vollständige Kopie bleibt (" + r + ")");
        r = BackupSwap.replace(b, v3);
        check("ok".equals(r) && b.has(F, v3) && b.files.size() == 1, "nächster Lauf nach dem Abbruch: neue Kopie unter eigenem Namen, danach alles aufgeräumt");
        Fake c = new Fake();
        c.files.put(F, v1);
        c.failAt = 2;
        BackupSwap.replace(c, v2);   // erster Fehlschlag: Kopie (v2) vollständig, Datei halb
        c.failAt = c.writes + 2;
        r = BackupSwap.replace(c, v3);   // zweiter Fehlschlag: die erste Kopie bleibt, die neue kommt unter den zweiten Namen
        check("away".equals(r) && c.has(T, v2) && c.copiesWith(v3) == 1, "zwei Fehlschläge hintereinander: beide vollständigen Kopien bleiben, keine wird überschrieben (" + r + ")");
        r = BackupSwap.replace(c, v4);
        check("ok".equals(r) && c.has(F, v4) && c.files.size() == 1, "danach erfolgreich: Datei neu, beide Kopien weg");

        System.out.println("— Sonderfälle");
        Fake d = new Fake();
        d.files.put(F, v1);
        d.deleteFails = true;
        r = BackupSwap.replace(d, v2);
        check("ok".equals(r) && d.has(F, v2), "Löschen klappt nicht: Sicherung trotzdem richtig, die Kopie räumt ein späterer Lauf weg");
        d.deleteFails = false;
        r = BackupSwap.replace(d, v3);
        check("ok".equals(r) && d.has(F, v3) && d.files.size() == 1, "späterer Lauf räumt die liegengebliebene Kopie auf");
        Fake e = new Fake();
        e.files.put(F, v1);
        e.noPermission = true;
        check("perm".equals(BackupSwap.replace(e, v2)) && e.has(F, v1), "keine Erlaubnis: „perm“, alte Sicherung unberührt");
        Fake g = new Fake();
        g.createFails = true;
        g.files.put(F, v1);
        check("away".equals(BackupSwap.replace(g, v2)) && g.has(F, v1), "Datei lässt sich nicht anlegen: „away“, alte Sicherung unberührt");
        Fake h = new Fake();
        h.files.put(F, v1);
        h.files.put(T, Arrays.copyOf(v3, 100));   // halbe Kopie eines früheren Laufs, die sich nicht löschen ließ
        h.files.put(BackupSwap.TMP_PREFIX + "-2.json", v3);   // Rest aus 1.45.83-Testständen
        r = BackupSwap.replace(h, v2);
        check("ok".equals(r) && h.has(F, v2) && h.files.size() == 1, "liegengebliebene Kopien früherer Läufe werden erst nach Erfolg und dann alle aufgeräumt");
        Fake k = new Fake();
        k.files.put(F, v1);
        k.files.put(T, Arrays.copyOf(v1, 50));   // unvollständige Kopie, die sich nicht löschen ließ
        k.reportSize = false;
        k.writes = 0;
        k.corruptAt = 2;
        BackupSwap.replace(k, v2);   // Kopie (neu angelegt) ist heil, Datei verfälscht: "err"
        k.failAt = k.writes + 1;
        r = BackupSwap.replace(k, v3);   // nächster Lauf scheitert schon an der Kopie
        check("away".equals(r) && k.copiesWith(v2) == 1, "die heile Kopie eines gescheiterten Laufs übersteht auch einen weiteren Fehlschlag (" + r + ")");

        System.out.println("— sameContent");
        check(BackupSwap.sameContent(new ByteArrayInputStream(v1), v1), "gleiche Bytes: gleich");
        check(!BackupSwap.sameContent(new ByteArrayInputStream(Arrays.copyOf(v1, v1.length - 1)), v1), "ein Byte zu wenig: ungleich");
        check(!BackupSwap.sameContent(new ByteArrayInputStream(Arrays.copyOf(v1, v1.length + 1)), v1), "ein Byte zu viel: ungleich");
        byte[] flip = v1.clone();
        flip[v1.length - 1] ^= 1;
        check(!BackupSwap.sameContent(new ByteArrayInputStream(flip), v1), "letztes Byte anders: ungleich");
        check(BackupSwap.sameContent(new ByteArrayInputStream(new byte[0]), new byte[0]), "leer und leer: gleich");

        System.out.println("— Zufällige Fehler: nie ohne vollständige Sicherung");
        boolean always = true;
        boolean okMeansDone = true;
        for (int seed = 1; seed <= 10 && always; seed++) {
        Random rnd = new Random(seed);
        Fake z = new Fake();
        z.files.put(F, v1);
        byte[] lastGood = v1;
        java.util.List<byte[]> since = new java.util.ArrayList<>();
        for (int run = 0; run < 3000; run++) {
            byte[] now = data(seed * 100_000 + run, 1000 + rnd.nextInt(3000));
            z.reportSize = rnd.nextBoolean();
            z.deleteFails = rnd.nextInt(10) == 0;
            z.openFails = rnd.nextInt(20) == 0;
            int w = z.writes;
            z.failAt = rnd.nextInt(4) == 0 ? w + 1 + rnd.nextInt(2) : 0;
            // still verfälschter Inhalt bei gleicher Größe: wird jetzt immer durch Zurücklesen erkannt, auch mit Größenangabe
            z.corruptAt = rnd.nextInt(6) == 0 ? w + 1 + rnd.nextInt(2) : 0;
            z.truncateAt = rnd.nextInt(8) == 0 ? w + 1 + rnd.nextInt(2) : 0;
            String res = BackupSwap.replace(z, now);
            since.add(now);
            if ("ok".equals(res)) {
                if (!z.has(F, now)) {
                    okMeansDone = false;
                }
                lastGood = now;
                since.clear();
            }
            byte[][] acceptable = new byte[since.size() + 1][];
            acceptable[0] = lastGood;
            for (int i = 0; i < since.size(); i++) {
                acceptable[i + 1] = since.get(i);
            }
            if (!z.anyComplete(acceptable)) {
                always = false;
                System.out.println("        Reihe " + seed + ", Lauf " + run + ": keine vollständige Sicherung mehr");
                break;
            }
        }
        }
        check(okMeansDone, "10 × 3000 Läufe mit zufälligen Fehlern: „ok“ heißt immer, die Datei enthält genau die neue Sicherung");
        check(always, "10 × 3000 Läufe mit zufälligen Fehlern: nach jedem Lauf liegt eine vollständige Sicherung im Ordner (die letzte gute oder eine neuere)");

        System.out.println();
        System.out.println(ok + " ok, " + bad + " Fehler");
        System.exit(bad == 0 ? 0 : 1);
    }
}
