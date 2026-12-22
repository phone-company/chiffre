package app.chiffre;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;

/**
 * Gibt der Kamera-App genau eine Datei im Cache der App zum Beschreiben frei (Foto aus Chiffre heraus).
 * Das Foto landet so nicht in der Galerie. Nicht exportiert, nur per Berechtigung für die Kamera-App.
 */
public class CaptureProvider extends ContentProvider {

    private static final String DIR = "capture";

    static String authority(Context c) {
        return c.getPackageName() + ".capture";
    }

    private static File dir(Context c) {
        File d = new File(c.getCacheDir(), DIR);
        if (!d.exists()) {
            d.mkdirs();
        }
        return d;
    }

    /** Zehn Minuten: so alt wird keine Datei, die gerade eingelesen wird. Ältere sind Reste und dürfen weg. */
    private static final long STALE_MS = 10 * 60 * 1000L;
    private static long lastId = 0;

    /** Eindeutige Kennung je Import (Foto oder PDF): jeder Import räumt nur seine eigenen Dateien auf. */
    static synchronized long nextId() {
        lastId = Math.max(System.currentTimeMillis(), lastId + 1);
        return lastId;
    }

    /** Neue, noch leere Zieldatei für ein Foto. Räumt nur alte Reste weg, nie einen laufenden Import. */
    static File newFile(Context c) {
        File d = dir(c);
        cleanOlderThan(c, System.currentTimeMillis() - STALE_MS);
        return new File(d, "foto-" + nextId() + ".jpg");
    }

    /** Löscht die Dateien eines Imports (Name beginnt mit prefix, z. B. "foto-123" oder "pdf-123-"). */
    static void cleanImport(Context c, String prefix) {
        File[] list = dir(c).listFiles();
        if (list == null || prefix == null || prefix.isEmpty()) {
            return;
        }
        for (File f : list) {
            if (f.getName().startsWith(prefix)) {
                f.delete();
            }
        }
    }

    /** Löscht genau diese Dateien (Namen, wie die Web-App sie gesehen hat). Andere Namen werden ignoriert. */
    static void deleteNames(Context c, String[] names) {
        if (names == null) {
            return;
        }
        File d = dir(c);
        for (String n : names) {
            if (n != null && n.matches(NAME_PATTERN)) {
                new File(d, n).delete();
            }
        }
    }

    /** Alte Reste vor einem neuen Import entfernen (nicht die Dateien eines Imports, der gerade läuft). */
    static void cleanStale(Context c) {
        cleanOlderThan(c, System.currentTimeMillis() - STALE_MS);
    }

    /** Zieldatei für eine Seite einer angehängten PDF (als Bild). Räumt nicht auf: das macht der Aufrufer vorher. */
    static File pdfPageFile(Context c, long stamp, int page) {
        return new File(dir(c), "pdf-" + stamp + "-" + (page + 1) + ".jpg");
    }

    /**
     * Zieldatei für ein ausgewähltes oder fotografiertes Bild, das Android verkleinert hat (seit 1.45.88). Gleiches
     * Namensmuster wie Fotos ("foto-Kennung-Nummer.jpg"): die Web-App löscht sie nach dem Einlesen, Sperren löscht alle.
     */
    static File pickFile(Context c, long stamp, int i) {
        return new File(dir(c), "foto-" + stamp + "-" + (i + 1) + ".jpg");
    }

    static Uri uriFor(Context c, File f) {
        return Uri.parse("content://" + authority(c) + "/" + f.getName());
    }

    /** Löscht übrig gebliebene Fotos. */
    static void cleanAll(Context c) {
        File[] list = dir(c).listFiles();
        if (list == null) {
            return;
        }
        for (File f : list) {
            f.delete();
        }
    }

    /**
     * Löscht übrig gebliebene Fotos, die vor dem Zeitpunkt t entstanden sind. Für das Aufräumen beim Start im
     * Hintergrund: ein Foto, das danach entsteht, bleibt sicher unberührt.
     */
    static void cleanOlderThan(Context c, long t) {
        File[] list = dir(c).listFiles();
        if (list == null) {
            return;
        }
        for (File f : list) {
            if (f.lastModified() < t) {
                f.delete();
            }
        }
    }

    private static final String NAME_PATTERN = "(foto|pdf)-[0-9]+(-[0-9]+)?\\.jpg";

    private File resolve(Uri uri) throws FileNotFoundException {
        String name = uri.getLastPathSegment();
        if (name == null || !name.matches(NAME_PATTERN)) {
            throw new FileNotFoundException();
        }
        Context c = getContext();
        if (c == null) {
            throw new FileNotFoundException();
        }
        File d = dir(c);
        File f = new File(d, name);
        try {
            String dirPath = d.getCanonicalPath() + File.separator;
            if (!f.getCanonicalPath().startsWith(dirPath)) {
                throw new FileNotFoundException();
            }
        } catch (IOException e) {
            throw new FileNotFoundException();
        }
        return f;
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        File f = resolve(uri);
        int m = mode != null && mode.contains("w")
                ? ParcelFileDescriptor.MODE_READ_WRITE | ParcelFileDescriptor.MODE_CREATE
                : ParcelFileDescriptor.MODE_READ_ONLY;
        return ParcelFileDescriptor.open(f, m);
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] selectionArgs, String sortOrder) {
        try {
            File f = resolve(uri);
            MatrixCursor cur = new MatrixCursor(new String[] { OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE });
            cur.addRow(new Object[] { f.getName(), f.length() });
            return cur;
        } catch (FileNotFoundException e) {
            return null;
        }
    }

    @Override
    public String getType(Uri uri) {
        return "image/jpeg";
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        return 0;
    }
}
