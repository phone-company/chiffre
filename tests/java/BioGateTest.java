package app.chiffre;

/*
 * Prüft, wann eine Fingerabdruck-Abfrage starten darf und was nach einem Abbruch durch Android geschieht
 * (app/src/main/java/app/chiffre/BioGate.java). Bis 1.45.86 konnte eine Abfrage, auf die Android nie antwortete, den
 * Knopf "Mit Fingerabdruck entsperren" dauerhaft stumm machen. Aufruf aus dem Projektordner: bash tests/java/run.sh
 */
public final class BioGateTest {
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

    public static void main(String[] args) {
        BioGate g = new BioGate();
        check(g.request(1000) == BioGate.START && !g.busy(), "frei: eine Anfrage startet sofort");

        int t1 = g.begin(1000);
        check(g.busy() && g.current(t1), "nach dem Start läuft genau diese Abfrage");
        check(g.request(1000 + 300) == BioGate.IGNORE, "Doppeltippen kurz danach wird ignoriert (das Fenster baut sich gerade auf)");
        check(g.request(1000 + BioGate.STALE_MS - 1) == BioGate.IGNORE, "knapp unter der Grenze: weiter ignorieren");
        check(g.request(1000 + BioGate.STALE_MS) == BioGate.TAKEOVER, "antwortet Android nicht, gibt das nächste Tippen die Abfrage frei (kein stummer Knopf mehr)");
        check(g.request(1000 + 60_000) == BioGate.TAKEOVER, "auch nach einer Minute: freigeben statt hängen");
        check(g.request(500) == BioGate.TAKEOVER, "eine Zeit vor dem Start (Uhr zurückgesetzt) gilt als hängend, nie als dauerhaft belegt");

        int t2 = g.begin(5000);
        check(t2 != t1 && g.current(t2) && !g.current(t1), "neue Abfrage: die alte zählt nicht mehr");
        check(!g.end(t1) && g.busy(), "eine späte Rückmeldung der alten Abfrage gibt die neue nicht frei");
        check(g.end(t2) && !g.busy(), "die Rückmeldung der aktuellen Abfrage gibt frei");
        check(g.request(5001) == BioGate.START, "danach startet die nächste sofort");

        int t3 = g.begin(9000);
        g.reset();
        check(!g.busy() && !g.current(t3), "App verlassen: nichts läuft mehr, die offene Abfrage gehört zu keiner aktuellen");
        check(!g.end(t3) && !g.busy(), "ihre späte Rückmeldung ändert nichts");
        check(g.request(9001) == BioGate.START, "zurück in der App: sofort frei");

        // Eine Folge, die es bis 1.45.86 gab: Start im Übergang, Android antwortet nie, danach wird mehrmals getippt
        BioGate h = new BioGate();
        int lost = h.begin(0);
        int[] answers = new int[5];
        for (int i = 0; i < answers.length; i++) {
            answers[i] = h.request(3000L + i * 1000L);
        }
        check(answers[0] == BioGate.TAKEOVER, "verlorene Abfrage: schon das erste Tippen danach bekommt eine neue");
        int fresh = h.begin(3000);
        check(!h.end(lost) && h.busy() && h.current(fresh), "die verlorene meldet sich doch noch: die neue läuft weiter");

        // Verspätete Rückmeldungen (Prüfbefund 10.12.2026): nur die aktuelle Abfrage darf weitermachen
        BioGate s = new BioGate();
        int a1 = s.begin(0);
        check(s.settle(a1) == BioGate.DELIVER && !s.busy(), "Rückmeldung der aktuellen Abfrage: weiter, danach frei");
        int a2 = s.begin(100);
        int a3 = s.begin(2500);   // a2 hing und wurde abgelöst
        check(s.settle(a2) == BioGate.DROP && s.busy() && s.current(a3), "verspäteter Erfolg, während eine neuere läuft: verwerfen, die neuere läuft weiter");
        check(s.settle(a3) == BioGate.DELIVER && !s.busy(), "die neuere meldet danach ganz normal");
        check(s.settle(a2) == BioGate.REFRESH && !s.busy(), "kommt die alte noch später, läuft nichts mehr: höchstens still auffrischen, nichts starten");
        int a4 = s.begin(9000);
        s.reset();   // App verlassen
        check(s.settle(a4) == BioGate.REFRESH && !s.busy(), "Erfolg nach dem Verlassen der App: gilt nicht mehr als aktuell (kein Passwort an die Seite)");
        check(s.settle(a1) != BioGate.DELIVER && s.settle(a2) != BioGate.DELIVER, "eine alte Kennung bekommt nie wieder DELIVER");
        int a5 = s.begin(10000);
        check(s.settle(a4) == BioGate.DROP && s.current(a5) && s.busy(), "eine alte Rückmeldung ändert an einer laufenden Abfrage nichts");

        // Abbruch durch Android
        check(BioGate.onSystemCancel(false, 0) == BioGate.SILENT, "Android bricht ab, Chiffre ist nicht mehr vorne (Bildschirm aus, App verlassen): still");
        check(BioGate.onSystemCancel(false, 5) == BioGate.SILENT, "nicht vorne: auch nach Versuchen still");
        check(BioGate.onSystemCancel(true, 0) == BioGate.RETRY, "Android bricht ab, Chiffre ist zu sehen: zuerst ein stiller neuer Versuch");
        check(BioGate.onSystemCancel(true, BioGate.MAX_SYS_RETRIES) == BioGate.REPORT, "bricht Android wieder ab: Hinweis mit Fehlercode statt Stille");
        check(BioGate.onSystemCancel(true, 7) == BioGate.REPORT, "nie eine Endlosschleife aus neuen Versuchen");
        check(BioGate.MAX_SYS_RETRIES == 1 && BioGate.STALE_MS >= 1000 && BioGate.STALE_MS <= 5000, "Grenzen: ein stiller neuer Versuch, Hänger nach 1 bis 5 Sekunden erkannt");

        System.out.println();
        System.out.println(ok + " ok, " + bad + " Fehler");
        System.exit(bad == 0 ? 0 : 1);
    }
}
