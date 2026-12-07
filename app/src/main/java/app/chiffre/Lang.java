package app.chiffre;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Configuration;

import java.util.Locale;

/**
 * Die Sprache, die Chiffre zeigt. Die Web-App hat eine eigene Spracheinstellung (Deutsch, Englisch oder wie das
 * System); was Android selbst baut (Benachrichtigungen, Kanalnamen, Morgen-Überblick, Fingerabdruck-Fenster, kurze
 * Meldungen), soll dieselbe Sprache haben und nicht die des Systems. Die Web-App meldet deshalb die Sprache, die sie
 * gerade zeigt; sie wird hier gemerkt, damit auch Meldungen bei geschlossener App stimmen.
 */
final class Lang {

    private static final String PREFS = "chiffre_lang";
    private static final String K_LANG = "lang";

    private Lang() {}

    /** Nur "de" oder "en"; alles andere heißt: wie das System (leer). */
    static String norm(String lang) {
        if (lang == null) {
            return "";
        }
        String l = lang.trim().toLowerCase(Locale.ROOT);
        return "de".equals(l) || "en".equals(l) ? l : "";
    }

    private static SharedPreferences prefs(Context c) {
        return c.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static String get(Context c) {
        return norm(prefs(c).getString(K_LANG, ""));
    }

    /** Merkt die Sprache; true, wenn sie sich geändert hat. */
    static boolean set(Context c, String lang) {
        String l = norm(lang);
        if (l.equals(get(c))) {
            return false;
        }
        prefs(c).edit().putString(K_LANG, l).apply();
        return true;
    }

    /**
     * Ein Context nur für Texte (getString) in der Sprache von Chiffre. Für alles andere (Dienste, Intents) bleibt
     * der ursprüngliche Context zuständig. Ohne gemerkte Sprache: der ursprüngliche Context, also die des Systems.
     */
    static Context of(Context c) {
        String l = get(c);
        if (l.isEmpty()) {
            return c;
        }
        Configuration cfg = new Configuration(c.getResources().getConfiguration());
        cfg.setLocale(Locale.forLanguageTag(l));
        return c.createConfigurationContext(cfg);
    }
}
