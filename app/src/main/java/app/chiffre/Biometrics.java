package app.chiffre;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.KeyguardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.hardware.biometrics.BiometricManager;
import android.hardware.biometrics.BiometricPrompt;
import android.os.Build;
import android.os.CancellationSignal;
import android.os.Handler;
import android.os.Looper;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyPermanentlyInvalidatedException;
import android.security.keystore.KeyProperties;
import android.security.keystore.UserNotAuthenticatedException;
import android.util.Base64;

import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.UnrecoverableKeyException;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/**
 * Entsperren per Fingerabdruck.
 *
 * Das Passwort wird mit einem Schlüssel aus dem Android Keystore verschlüsselt. Dieser Schlüssel
 * liegt in der Sicherheits-Hardware, ist nur nach einem erfolgreichen Fingerabdruck (starke
 * Biometrie) benutzbar und wird ungültig, sobald auf dem Gerät ein Fingerabdruck dazukommt.
 * Das Passwort selbst funktioniert immer weiter.
 */
final class Biometrics {

    static final int KIND_CANCELED = 0;
    static final int KIND_ERROR = 1;
    static final int KIND_INVALID = 2;
    static final int KIND_LOCKOUT = 3;
    /**
     * Der Schlüssel ist da, Android lässt ihn aber nicht benutzen, obwohl das Gerät entsperrt ist ("User not
     * authenticated" schon beim Start). Ein Neueinrichten hilft dann. Schlüssel und gemerktes Passwort bleiben, bis das
     * nach der nächsten Passworteingabe geschieht.
     */
    static final int KIND_RESEAL = 4;
    /**
     * Android hat die Abfrage selbst abgebrochen (BIOMETRIC_ERROR_CANCELED), nicht du. Das passiert, wenn Chiffre in
     * den Hintergrund geht, der Bildschirm ausgeht oder eine andere Abfrage noch nicht ganz zu ist. MainActivity
     * entscheidet (BioGate), ob still, ein zweiter Versuch oder ein Hinweis folgt.
     */
    static final int KIND_SYS_CANCELED = 5;
    /** So lange wird vor dem zweiten Versuch gewartet: direkt nach dem Entsperren des Handys kann es ein Moment sein. */
    static final long RETRY_MS = 600L;

    /** Schritte für die Diagnose (nur Zustände und Fehlercodes, nie Passwort oder Notizinhalt). */
    interface StepLog {
        void step(String s);
    }

    /** Wird von MainActivity gesetzt, solange sie lebt. */
    static volatile StepLog log;

    private static void step(String s) {
        StepLog l = log;
        if (l != null) {
            try {
                l.step(s);
            } catch (RuntimeException ignored) {
                // Diagnose darf nie stören
            }
        }
    }

    /** Die offene Abfrage, damit sie beim Verlassen von Chiffre oder bei einem Hänger beendet werden kann. */
    private static CancellationSignal active;

    /** Beendet eine offene Abfrage. Android meldet dann BIOMETRIC_ERROR_CANCELED (siehe KIND_SYS_CANCELED). */
    static void cancelActive() {
        CancellationSignal s = active;
        active = null;
        if (s != null) {
            try {
                s.cancel();
                step("abfrage beendet");
            } catch (RuntimeException ignored) {
                // war schon zu
            }
        }
    }

    static final int STATUS_UNSUPPORTED = 0;
    static final int STATUS_NOT_ENROLLED = 1;
    static final int STATUS_READY = 2;

    interface Callback {
        /** Beim Einrichten ist data leer, beim Entsperren das Passwort. */
        void onSuccess(byte[] data);

        /** detail ist ein kurzer Fehlercode für die Anzeige, z. B. "E7" oder "init:KeyStoreException". */
        void onFailure(int kind, String detail);
    }

    /** Rückruf, der den von der Abfrage freigegebenen Cipher mitbekommt. */
    private abstract static class Authed implements Callback {
        Cipher authed;
    }

    private static final String KEYSTORE = "AndroidKeyStore";
    static final String KEY_ALIAS = "chiffre_bio_v1";
    private static final String PREFS = "chiffre_bio";
    private static final String K_BLOB = "blob";
    private static final String K_IV = "iv";
    private static final String TRANSFORMATION = "AES/GCM/NoPadding";

    private Biometrics() {}

    private static SharedPreferences prefs(Context c) {
        return c.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static boolean isEnabled(Context c) {
        return prefs(c).getString(K_BLOB, null) != null && prefs(c).getString(K_IV, null) != null;
    }

    /**
     * Nummer des laufenden Einrichtens. Jedes neue Einrichten und jedes Ausschalten zählt weiter. Ergebnisse älterer
     * Vorgänge (verspätete Rückmeldung von Android) speichern und löschen danach nichts mehr: sie könnten sonst einen
     * inzwischen neu eingerichteten Fingerabdruck überschreiben oder löschen.
     */
    private static final java.util.concurrent.atomic.AtomicInteger ENABLE_GEN = new java.util.concurrent.atomic.AtomicInteger();

    /** Fingerabdruck ausschalten (auch beim Zerstörungscode): löscht alles und macht laufende Einrichtungen ungültig. */
    static void disable(Context c) {
        ENABLE_GEN.incrementAndGet();
        clear(c);
    }

    /** Löscht Schlüssel und gemerktes Passwort. */
    static void clear(Context c) {
        prefs(c).edit().remove(K_BLOB).remove(K_IV).remove(K_FAILS).apply();
        try {
            KeyStore ks = KeyStore.getInstance(KEYSTORE);
            ks.load(null);
            ks.deleteEntry(KEY_ALIAS);
        } catch (Exception ignored) {
            // nichts zu löschen
        }
    }

    static int status(Context c) {
        if (Build.VERSION.SDK_INT < 28) {
            return STATUS_UNSUPPORTED;
        }
        if (Build.VERSION.SDK_INT >= 29) {
            BiometricManager bm = c.getSystemService(BiometricManager.class);
            if (bm == null) {
                return STATUS_UNSUPPORTED;
            }
            int r;
            if (Build.VERSION.SDK_INT >= 30) {
                r = bm.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG);
            } else {
                r = bm.canAuthenticate();
            }
            if (r == BiometricManager.BIOMETRIC_SUCCESS) {
                return STATUS_READY;
            }
            if (r == BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED) {
                return STATUS_NOT_ENROLLED;
            }
            return STATUS_UNSUPPORTED;
        }
        return c.getPackageManager().hasSystemFeature(PackageManager.FEATURE_FINGERPRINT)
                ? STATUS_READY : STATUS_UNSUPPORTED;
    }

    /**
     * Legt den Schlüssel für den Fingerabdruck an. Kann das Gerät es, liegt er im eigenen Sicherheitschip (StrongBox), sonst im TEE
     * (seit 1.45.97, wie in NoLock). Manche Geräte melden StrongBox und lehnen den Schlüssel dann doch ab: Lässt er sich nicht für
     * das Verschlüsseln vorbereiten, wird er gelöscht und ohne StrongBox neu angelegt. Bestehende Schlüssel bleiben unberührt.
     */
    private static SecretKey createKey(boolean unlockedRequired) throws GeneralSecurityException {
        if (Build.VERSION.SDK_INT >= 28) {
            try {
                SecretKey k = generateKey(unlockedRequired, true);
                Cipher probe = Cipher.getInstance(TRANSFORMATION);
                probe.init(Cipher.ENCRYPT_MODE, k);
                step("schluessel strongbox");
                return k;
            } catch (Exception e) {
                step("strongbox nicht nutzbar: " + e.getClass().getSimpleName());
                deleteKey();
            }
        }
        SecretKey k = generateKey(unlockedRequired, false);
        step("schluessel tee");
        return k;
    }

    private static SecretKey generateKey(boolean unlockedRequired, boolean strongBox) throws GeneralSecurityException {
        KeyGenerator kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, KEYSTORE);
        KeyGenParameterSpec.Builder b = new KeyGenParameterSpec.Builder(KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .setUserAuthenticationRequired(true)
                .setInvalidatedByBiometricEnrollment(true);
        if (Build.VERSION.SDK_INT >= 30) {
            b.setUserAuthenticationParameters(0, KeyProperties.AUTH_BIOMETRIC_STRONG);
        } else {
            b.setUserAuthenticationValidityDurationSeconds(-1);
        }
        if (unlockedRequired && Build.VERSION.SDK_INT >= 28) {
            b.setUnlockedDeviceRequired(true);
        }
        if (strongBox && Build.VERSION.SDK_INT >= 28) {
            b.setIsStrongBoxBacked(true);
        }
        kg.init(b.build());
        return kg.generateKey();
    }

    private static void deleteKey() {
        try {
            KeyStore ks = KeyStore.getInstance(KEYSTORE);
            ks.load(null);
            ks.deleteEntry(KEY_ALIAS);
        } catch (Exception ignored) {
            // nichts zu löschen
        }
    }

    private static boolean deviceLocked(Context c) {
        try {
            KeyguardManager km = (KeyguardManager) c.getSystemService(Context.KEYGUARD_SERVICE);
            return km != null && km.isDeviceLocked();
        } catch (Exception e) {
            return false;
        }
    }

    /** Kurzer Fehlercode, z. B. "IllegalBlockSizeException/KeyStoreException:-26". Die Zahl ist der Keystore-Code (ab Android 13). */
    private static String describe(Throwable e) {
        String s = e.getClass().getSimpleName();
        Throwable c = e.getCause();
        if (c != null && c != e) {
            s += "/" + c.getClass().getSimpleName();
        }
        for (Throwable t = e; t != null; t = t.getCause() == t ? null : t.getCause()) {
            if (Build.VERSION.SDK_INT >= 33 && t instanceof android.security.KeyStoreException) {
                s += ":" + ((android.security.KeyStoreException) t).getNumericErrorCode();
                break;
            }
        }
        return s;
    }

    /** Steckt irgendwo in der Kette eine Ausnahme dieser Art? */
    private static boolean has(Throwable e, Class<?> k) {
        for (Throwable t = e; t != null; t = t.getCause() == t ? null : t.getCause()) {
            if (k.isInstance(t)) return true;
        }
        return false;
    }

    /** Fehlschläge nach erfolgreichem Fingerabdruck in Folge. Erst nach mehreren wird aufgegeben. */
    private static final String K_FAILS = "fails";
    private static final int MAX_FAILS = 3;

    private static SecretKey loadKey() throws Exception {
        KeyStore ks = KeyStore.getInstance(KEYSTORE);
        ks.load(null);
        return (SecretKey) ks.getKey(KEY_ALIAS, null);
    }

    /** Richtet den Fingerabdruck ein: Schlüssel anlegen, Fingerabdruck abfragen, Passwort verschlüsseln. */
    static void enable(Activity a, byte[] secret, Callback cb) {
        if (Build.VERSION.SDK_INT < 28) {
            Arrays.fill(secret, (byte) 0);
            cb.onFailure(KIND_ERROR, "api");
            return;
        }
        enableTry(a, secret, cb, true, ENABLE_GEN.incrementAndGet());
    }

    /**
     * Ein Versuch des Einrichtens. Erst mit "nur bei entsperrtem Gerät": manche Geräte lehnen das beim Anlegen ab,
     * melden "User not authenticated" beim Start oder erst beim Verschlüsseln nach dem Fingerabdruck
     * (IllegalBlockSizeException/KeyStoreException). Dann folgt ein zweiter Versuch ohne diese Zusatzbedingung,
     * mit einer zweiten Abfrage. Der Schlüssel braucht auch dann bei jeder Benutzung einen Fingerabdruck.
     */
    private static void enableTry(Activity a, byte[] secret, Callback cb, boolean strict, int gen) {
        if (gen != ENABLE_GEN.get()) {
            // inzwischen neu eingerichtet oder ausgeschaltet: diesen Vorgang nicht fortsetzen
            Arrays.fill(secret, (byte) 0);
            step("einrichten veraltet, abgebrochen");
            cb.onFailure(KIND_CANCELED, "stale");
            return;
        }
        final Cipher cipher;
        String step = "key";
        try {
            clear(a);
            SecretKey key;
            try {
                key = createKey(strict);
            } catch (Exception e) {
                if (!strict) throw e;
                enableTry(a, secret, cb, false, gen);
                return;
            }
            step = "init";
            Cipher c = Cipher.getInstance(TRANSFORMATION);
            try {
                c.init(Cipher.ENCRYPT_MODE, key);
            } catch (Exception e) {
                if (!strict) throw e;
                enableTry(a, secret, cb, false, gen);
                return;
            }
            cipher = c;
        } catch (Exception e) {
            clear(a);
            Arrays.fill(secret, (byte) 0);
            cb.onFailure(KIND_ERROR, step + ":" + describe(e));
            return;
        }
        prompt(a, Lang.of(a).getString(R.string.bio_title_enable), cipher, new Authed() {
            @SuppressLint("ApplySharedPref")   // bewusst commit(): erst gespeichert, dann "eingerichtet" melden
            @Override
            public void onSuccess(byte[] unused) {
                if (gen != ENABLE_GEN.get()) {
                    // verspäteter Erfolg eines abgelösten Vorgangs: nichts speichern, nichts löschen
                    Arrays.fill(secret, (byte) 0);
                    step("einrichten veraltet, nichts gespeichert");
                    cb.onFailure(KIND_CANCELED, "stale");
                    return;
                }
                Cipher c = authed != null ? authed : cipher;
                try {
                    byte[] ct = c.doFinal(secret);
                    prefs(a).edit()
                            .putString(K_BLOB, Base64.encodeToString(ct, Base64.NO_WRAP))
                            .putString(K_IV, Base64.encodeToString(c.getIV(), Base64.NO_WRAP))
                            .putInt(K_FAILS, 0)
                            .commit();
                    if (!isEnabled(a)) {
                        throw new IllegalStateException("prefs");
                    }
                    Arrays.fill(secret, (byte) 0);
                    cb.onSuccess(new byte[0]);
                } catch (Exception e) {
                    clear(a);
                    if (strict) {
                        // Schlüssel ohne "nur bei entsperrtem Gerät" probieren (zweite Abfrage). Kurz warten,
                        // bis die erste Abfrage ganz zu ist, sonst bricht Android die zweite gleich wieder ab.
                        new Handler(Looper.getMainLooper()).postDelayed(() -> enableTry(a, secret, cb, false, gen), 400L);
                        return;
                    }
                    Arrays.fill(secret, (byte) 0);
                    cb.onFailure(KIND_ERROR, "seal:" + describe(e));
                }
            }

            @Override
            public void onFailure(int kind, String detail) {
                Arrays.fill(secret, (byte) 0);
                if (gen != ENABLE_GEN.get()) {
                    // verspäteter Abbruch eines abgelösten Vorgangs: den neueren Fingerabdruck nicht löschen
                    step("einrichten veraltet, nichts geloescht");
                    cb.onFailure(kind, detail);
                    return;
                }
                clear(a);
                cb.onFailure(kind, detail);
            }
        });
    }

    /**
     * Fragt den Fingerabdruck ab und liefert bei Erfolg das gemerkte Passwort.
     *
     * @param manual du hast auf "Mit Fingerabdruck entsperren" getippt. Dann antwortet Chiffre immer: mit dem Fenster
     *               von Android oder mit einem Hinweis. Die automatische Abfrage beim Öffnen bleibt bei einem gesperrten
     *               Gerät still.
     */
    static void unlock(Activity a, boolean manual, Callback cb) {
        unlockTry(a, manual, cb, 0);
    }

    private static void unlockTry(Activity a, boolean manual, Callback cb, int attempt) {
        if (a.isFinishing() || a.isDestroyed()) {
            step("app wird beendet");
            cb.onFailure(KIND_CANCELED, "");
            return;
        }
        if (Build.VERSION.SDK_INT < 28 || !isEnabled(a)) {
            step("nicht eingerichtet");
            cb.onFailure(KIND_ERROR, "na");
            return;
        }
        if (deviceLocked(a)) {
            if (!manual) {
                // Der Schlüssel ist bei gesperrtem Gerät nicht benutzbar. Das ist kein Defekt: still bleiben,
                // nichts löschen. Der Knopf "Mit Fingerabdruck entsperren" geht später wieder.
                step("auto: geraet gesperrt, still");
                cb.onFailure(KIND_CANCELED, "");
                return;
            }
            // Du hast getippt, also ist Chiffre zu sehen. Meldet Android trotzdem "gesperrt", trotzdem versuchen:
            // klappt es nicht, kommt eine Meldung statt Stille.
            step("tippen: geraet meldet gesperrt, versuche trotzdem");
        }
        final Cipher cipher;
        final byte[] blob;
        try {
            SecretKey key = loadKey();
            if (key == null) {
                step("kein schluessel");
                clear(a);
                cb.onFailure(KIND_INVALID, "nokey");
                return;
            }
            byte[] iv = Base64.decode(prefs(a).getString(K_IV, ""), Base64.NO_WRAP);
            blob = Base64.decode(prefs(a).getString(K_BLOB, ""), Base64.NO_WRAP);
            cipher = Cipher.getInstance(TRANSFORMATION);
            cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, iv));
        } catch (KeyPermanentlyInvalidatedException | UnrecoverableKeyException e) {
            // Android hat den Schlüssel ungültig gemacht (neuer Fingerabdruck, geänderte Displaysperre)
            step("schluessel ungueltig");
            clear(a);
            cb.onFailure(KIND_INVALID, "");
            return;
        } catch (IllegalArgumentException e) {
            // gemerkte Daten beschädigt
            step("daten beschaedigt");
            clear(a);
            cb.onFailure(KIND_INVALID, "data");
            return;
        } catch (UserNotAuthenticatedException e) {
            // Android lässt den Schlüssel gerade nicht benutzen, obwohl das Gerät entsperrt ist. Direkt nach dem
            // Entsperren des Handys kann das ein Moment sein: einmal still noch einmal versuchen. Bleibt es so, hilft
            // nur Neueinrichten; das übernimmt die Web-App nach der nächsten Passworteingabe. Nichts wird gelöscht.
            step("init: nicht angemeldet, versuch " + (attempt + 1));
            if (attempt == 0) {
                new Handler(Looper.getMainLooper()).postDelayed(() -> unlockTry(a, manual, cb, 1), RETRY_MS);
                return;
            }
            cb.onFailure(KIND_RESEAL, "init:" + describe(e));
            return;
        } catch (Exception e) {
            // Alles andere kann vorübergehend sein. Schlüssel und Passwort bleiben erhalten.
            step("init fehler " + describe(e));
            cb.onFailure(KIND_ERROR, "init:" + describe(e));
            return;
        }
        step("abfrage oeffnet");
        prompt(a, Lang.of(a).getString(R.string.bio_title_unlock), cipher, new Authed() {
            @Override
            public void onSuccess(byte[] unused) {
                Cipher c = authed != null ? authed : cipher;
                byte[] pw;
                try {
                    pw = c.doFinal(blob);
                } catch (Exception e) {
                    // Nur wenn sicher ist, dass Schlüssel oder Daten kaputt sind, wird gelöscht. Ein Keystore-Fehler
                    // nach erfolgreichem Fingerabdruck kann ein Aussetzer sein: dann bleibt alles, erst nach
                    // mehreren Fehlschlägen in Folge wird aufgegeben.
                    boolean broken = has(e, KeyPermanentlyInvalidatedException.class)
                            || has(e, javax.crypto.AEADBadTagException.class);
                    step("entschluesseln fehler " + describe(e));
                    int fails = prefs(a).getInt(K_FAILS, 0) + 1;
                    if (broken || fails >= MAX_FAILS) {
                        clear(a);
                        prefs(a).edit().remove(K_FAILS).apply();
                        cb.onFailure(KIND_INVALID, "final:" + describe(e));
                    } else {
                        prefs(a).edit().putInt(K_FAILS, fails).apply();
                        cb.onFailure(KIND_ERROR, "final:" + describe(e));
                    }
                    return;
                }
                prefs(a).edit().putInt(K_FAILS, 0).apply();
                cb.onSuccess(pw);
            }

            @Override
            public void onFailure(int kind, String detail) {
                cb.onFailure(kind, detail);
            }
        });
    }

    private static void prompt(Activity a, String title, Cipher cipher, Callback cb) {
        if (Build.VERSION.SDK_INT < 28) {
            cb.onFailure(KIND_ERROR, "api");
            return;
        }
        final CancellationSignal sig = new CancellationSignal();
        BiometricPrompt.Builder builder = new BiometricPrompt.Builder(a)
                .setTitle(title)
                .setNegativeButton(Lang.of(a).getString(R.string.bio_cancel), a.getMainExecutor(),
                        (dialog, which) -> {
                            if (active == sig) active = null;
                            step("abgebrochen (knopf)");
                            cb.onFailure(KIND_CANCELED, "");
                        });
        if (Build.VERSION.SDK_INT >= 30) {
            builder.setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG);
        }
        active = sig;
        try {
            builder.build().authenticate(new BiometricPrompt.CryptoObject(cipher), sig,
                    a.getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
                        @Override
                        public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult result) {
                            if (active == sig) active = null;
                            step("abfrage ok");
                            // Mit dem Cipher weiterarbeiten, den die Abfrage freigegeben hat
                            Cipher c = null;
                            try {
                                BiometricPrompt.CryptoObject o = result.getCryptoObject();
                                if (o != null) c = o.getCipher();
                            } catch (Exception ignored) {
                            }
                            if (cb instanceof Authed) ((Authed) cb).authed = c;
                            cb.onSuccess(new byte[0]);
                        }

                        @Override
                        public void onAuthenticationError(int errorCode, CharSequence errString) {
                            if (active == sig) active = null;
                            step("abfrage fehler E" + errorCode);
                            // Der Knopf "Abbrechen" ruft den eigenen Listener auf, nicht diese Methode.
                            if (errorCode == BiometricPrompt.BIOMETRIC_ERROR_USER_CANCELED) {
                                // du hast abgebrochen (Zurück, neben das Fenster getippt): still
                                cb.onFailure(KIND_CANCELED, "");
                            } else if (errorCode == BiometricPrompt.BIOMETRIC_ERROR_CANCELED) {
                                // Android hat abgebrochen. Ob still, neu oder mit Hinweis, entscheidet MainActivity (BioGate)
                                cb.onFailure(KIND_SYS_CANCELED, "E" + errorCode);
                            } else if (errorCode == BiometricPrompt.BIOMETRIC_ERROR_LOCKOUT
                                    || errorCode == BiometricPrompt.BIOMETRIC_ERROR_LOCKOUT_PERMANENT) {
                                cb.onFailure(KIND_LOCKOUT, "E" + errorCode);
                            } else {
                                cb.onFailure(KIND_ERROR, "E" + errorCode);
                            }
                        }
                    });
        } catch (RuntimeException e) {
            // Android lehnt die Abfrage schon beim Start ab: lieber eine Meldung als nichts
            if (active == sig) active = null;
            step("abfrage start fehler " + describe(e));
            cb.onFailure(KIND_ERROR, "prompt:" + describe(e));
        }
    }
}
