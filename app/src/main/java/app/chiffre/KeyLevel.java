package app.chiffre;

import android.os.Build;
import android.security.keystore.KeyInfo;
import android.security.keystore.KeyProperties;

import java.security.Key;
import java.security.KeyStore;

import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;

/**
 * Wo liegt ein Schlüssel im Android-Keystore wirklich? Für die Anzeige in den Einstellungen:
 * "strongbox" (eigener Sicherheitschip), "tee" (abgeschirmter Bereich des Prozessors), "secure" (Hardware, Art unbekannt),
 * "software" (kein Hardwareschutz), "none" (kein Schlüssel angelegt), "unknown" (nicht feststellbar).
 */
final class KeyLevel {
    private KeyLevel() {
    }

    static String of(String alias) {
        try {
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            Key k = ks.getKey(alias, null);
            if (!(k instanceof SecretKey)) {
                return "none";
            }
            SecretKeyFactory f = SecretKeyFactory.getInstance(k.getAlgorithm(), "AndroidKeyStore");
            KeyInfo info = (KeyInfo) f.getKeySpec((SecretKey) k, KeyInfo.class);
            if (Build.VERSION.SDK_INT >= 31) {
                int lvl = info.getSecurityLevel();
                if (lvl == KeyProperties.SECURITY_LEVEL_STRONGBOX) return "strongbox";
                if (lvl == KeyProperties.SECURITY_LEVEL_TRUSTED_ENVIRONMENT) return "tee";
                if (lvl == KeyProperties.SECURITY_LEVEL_UNKNOWN_SECURE) return "secure";
                if (lvl == KeyProperties.SECURITY_LEVEL_SOFTWARE) return "software";
                return "unknown";
            }
            return info.isInsideSecureHardware() ? "secure" : "software";
        } catch (Exception e) {
            return "unknown";
        }
    }
}
