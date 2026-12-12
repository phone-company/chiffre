package app.chiffre;

/**
 * Wann eine Fingerabdruck-Abfrage starten darf und was nach einem Abbruch durch Android geschieht.
 *
 * Bis 1.45.86 konnte eine Abfrage still hängen bleiben: Antwortete Android nicht (Abfrage gestartet, bevor Chiffre
 * wirklich vorne war), galt sie weiter als "läuft", und jedes Tippen auf "Mit Fingerabdruck entsperren" wurde ohne
 * Meldung verschluckt. Hier steht die Entscheidung, damit sie sich ohne Android prüfen lässt (tests/java).
 *
 * Reines Java ohne Android-Klassen. Alle Methoden laufen auf dem Haupt-Thread; synchronized schadet nicht.
 */
final class BioGate {

    /**
     * So lange gilt eine laufende Abfrage als echt. Solange das Fenster von Android offen ist, deckt es den Knopf ab;
     * kommt nach dieser Zeit trotzdem ein Tippen an, ist kein Fenster da: die alte Abfrage hängt und wird freigegeben.
     */
    static final long STALE_MS = 2000L;
    /** So oft versucht Chiffre es nach einem Abbruch durch Android still neu, bevor ein Hinweis erscheint. */
    static final int MAX_SYS_RETRIES = 1;

    /** Antwort auf eine neue Anfrage. */
    static final int START = 0;
    /** Eine Abfrage läuft gerade erst an (Doppeltippen): nichts tun. */
    static final int IGNORE = 1;
    /** Die laufende Abfrage hängt: abbrechen und neu starten. */
    static final int TAKEOVER = 2;

    /** Nach einem Abbruch durch Android: still bleiben (Chiffre ist nicht mehr vorne). */
    static final int SILENT = 0;
    /** Nach einem Abbruch durch Android: einmal still neu versuchen. */
    static final int RETRY = 1;
    /** Nach einem Abbruch durch Android: Hinweis mit Fehlercode zeigen. */
    static final int REPORT = 2;

    private boolean busy;
    private long since;
    private int token;

    /** Neue Anfrage zur Zeit now (ms, monoton): START, IGNORE oder TAKEOVER. */
    synchronized int request(long now) {
        if (!busy) {
            return START;
        }
        return now - since >= STALE_MS || now < since ? TAKEOVER : IGNORE;
    }

    /** Eine Abfrage beginnt. Liefert ihre Kennung; Rückmeldungen älterer Abfragen ändern danach nichts mehr. */
    synchronized int begin(long now) {
        busy = true;
        since = now;
        return ++token;
    }

    /** Ist t die aktuelle Abfrage? */
    synchronized boolean current(int t) {
        return t == token;
    }

    /** Die Abfrage t ist fertig. true, wenn es die aktuelle war (dann ist der Weg frei für die nächste). */
    synchronized boolean end(int t) {
        if (t != token) {
            return false;
        }
        busy = false;
        return true;
    }

    /** Rückmeldung der aktuellen Abfrage: normal weiter (Passwort übergeben, Meldung zeigen). */
    static final int DELIVER = 0;
    /** Verspätete Rückmeldung, und es läuft nichts anderes: höchstens die Seite still auf den Stand bringen. */
    static final int REFRESH = 1;
    /** Verspätete Rückmeldung, eine neuere Abfrage läuft: verwerfen, die neuere meldet ihr eigenes Ergebnis. */
    static final int DROP = 2;

    /**
     * Was mit einer Rückmeldung der Abfrage t geschieht. Bei der aktuellen ist die Abfrage danach fertig (DELIVER).
     * Eine verspätete Rückmeldung ändert nichts am Zustand; ein verspäteter Erfolg beim Entsperren übergibt nie das
     * Passwort (DROP und REFRESH heißen dort beide: Bytes löschen, verwerfen).
     */
    synchronized int settle(int t) {
        if (t == token) {
            busy = false;
            return DELIVER;
        }
        return busy ? DROP : REFRESH;
    }

    /** Chiffre wurde verlassen: nichts läuft mehr, späte Rückmeldungen gehören zu keiner aktuellen Abfrage. */
    synchronized void reset() {
        busy = false;
        token++;
    }

    synchronized boolean busy() {
        return busy;
    }

    /**
     * Android hat die Abfrage abgebrochen, nicht du (dein Abbrechen bleibt immer still).
     *
     * @param foreground Chiffre ist noch vorne, der Bildschirm an und das Gerät entsperrt
     * @param retries    wie oft es nach einem solchen Abbruch schon still neu versucht wurde
     */
    static int onSystemCancel(boolean foreground, int retries) {
        if (!foreground) {
            return SILENT;
        }
        return retries < MAX_SYS_RETRIES ? RETRY : REPORT;
    }
}
