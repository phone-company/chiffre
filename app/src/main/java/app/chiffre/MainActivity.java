package app.chiffre;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.NotificationManager;
import android.content.ActivityNotFoundException;
import android.Manifest;
import android.annotation.SuppressLint;
import android.annotation.TargetApi;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.SharedPreferences;
import android.content.UriPermission;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.media.ExifInterface;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.graphics.drawable.ColorDrawable;
import android.net.Uri;
import android.database.Cursor;
import android.provider.DocumentsContract;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.os.Build;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.os.PersistableBundle;
import android.os.StatFs;
import android.os.SystemClock;
import android.util.Base64;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.view.ViewTreeObserver;
import android.view.ViewGroup;
import android.view.Gravity;
import android.view.WindowInsets;
import android.view.WindowInsetsAnimation;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.view.animation.PathInterpolator;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;
import android.window.BackEvent;
import android.window.OnBackAnimationCallback;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;
import android.window.SplashScreenView;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.Closeable;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Chiffre: zeigt die mitgelieferte Web-App in einem WebView.
 *
 * - Optional meldet die App neutral, wenn eine Notiz abgelaufen ist (siehe Reminders).
 * - Die App hat keine Internet-Berechtigung. Alle Dateien kommen aus den Assets.
 * - Der Inhalt läuft unter einer festen https-Adresse, damit WebCrypto und localStorage
 *   wie im Browser funktionieren. Die Adresse wird nur lokal bedient, nie über das Netz.
 * - Jede Navigation und jede fremde Anfrage wird blockiert.
 * - Screenshots und die Vorschau in der App-Übersicht sind abgeschaltet (FLAG_SECURE).
 */
public class MainActivity extends Activity {

    /** ".invalid" ist reserviert und wird nie aufgelöst. */
    private static final String HOST = "chiffre.invalid";
    private static final String START_URL = "https://" + HOST + "/index.html";

    private static final int REQ_PICK = 1;
    private static final int REQ_SAVE = 2;
    private static final int REQ_NOTIFICATIONS = 3;
    private static final int REQ_CAPTURE = 4;
    private static final int REQ_TREE = 5;
    private static final int REQ_PDF = 6;
    /** PDF anhängen: höchstens so viele Seiten, jede als Bild mit dieser langen Seite in Pixeln. */
    private static final int PDF_MAX_PAGES = 20;
    private static final int PDF_LONG_SIDE = 2000;
    private static final long PDF_MAX_BYTES = 30L * 1024 * 1024;
    private static final String PREFS_BK = "chiffre_bk";

    /** Größte Sicherung, die gespeichert wird (Zeichen). */
    private static final int MAX_SAVE_CHARS = 32 * 1024 * 1024;

    /** Standard: So lange darf die App im Hintergrund sein, bevor sie sich sperrt. */
    private static final int DEFAULT_LOCK_SECONDS = 60;
    private static final String PREFS_LOCK = "chiffre_lock";

    private WebView web;
    /** Untere Leiste im Editor als Android-Element (seit 1.46.2), siehe NoteBar. */
    private NoteBar noteBar;
    /** Zurückwischen ab Android 13: der Rückruf ist nur angemeldet, solange in der Web-App etwas zu schließen ist (sonst übernimmt das System). */
    private Object backCallback;
    private boolean backActive = false;
    private ValueCallback<Uri[]> pickCallback;
    private Uri captureUri;
    private String captureName;
    private String pendingSave;
    private long stoppedAt = 0L;
    /** Gilt nur für einen Rückweg: Dateiauswahl oder Speichern des Systems soll nicht sperren. */
    private boolean skipLockOnce = false;
    /*
     * Abdeckung (seit 1.47.0): Beim Verlassen legt sich eine deckende Fläche in der Farbe der Seite über den Inhalt. Android zeigt
     * beim Zurückkehren sonst zuerst das letzte Bild von vorher (eine offene Notiz, einen QR-Code), bis die Seite neu gezeichnet
     * ist, also auch dann, wenn Chiffre gleich sperrt. Die Fläche geht erst weg, wenn das Bild nach dem Zurückkehren (und nach
     * einem fälligen Sperren) wirklich gezeichnet ist; spätestens nach 1,5 Sekunden, damit sie nie hängen bleibt.
     */
    private View shade;
    private long shadeSeq = 0L;
    private boolean shadeFromPause = false;   // nur pausiert, nicht verlassen: beim Weitermachen gleich wieder weg
    private final Handler shadeHandler = new Handler(Looper.getMainLooper());

    /** Kopierte Notiztexte werden nach dieser Zeit wieder aus der Zwischenablage entfernt. */
    private static final long CLIP_CLEAR_MS = 30_000L;
    private final Handler clipHandler = new Handler(Looper.getMainLooper());
    private int clipToken = 0;
    private long ownClipAt = 0L;
    private boolean clipListening = false;
    /**
     * Fingerabdruck-Abfragen: ob eine läuft, ob sie hängt, welche Rückmeldung noch zählt (BioGate). Ersetzt den
     * früheren Merker bioBusy, der hängen bleiben konnte, wenn Android nicht antwortete (dann tat der Knopf nichts mehr).
     */
    private final BioGate bioGate = new BioGate();
    private final Handler bioHandler = new Handler(Looper.getMainLooper());
    /** Chiffre ist im Vordergrund (zwischen onResume und onPause). */
    private boolean resumed = false;
    /** Die automatische Abfrage wartet, bis Chiffre wirklich vorne ist und das Fenster den Fokus hat. */
    private boolean bioAutoPending = false;
    private boolean bioAutoScheduled = false;
    /** Kurz warten, nachdem Chiffre vorne ist: sonst bricht Android ein Fenster ab, das noch im Übergang startet. */
    private static final long BIO_AUTO_DELAY_MS = 250L;
    /** Nach einem Abbruch durch Android kurz prüfen, ob Chiffre noch vorne ist (Bildschirm aus, App verlassen). */
    private static final long BIO_CANCEL_CHECK_MS = 350L;
    /** Abstand vor dem stillen zweiten Versuch, damit das erste Fenster ganz zu ist. */
    private static final long BIO_RETRY_MS = 500L;
    private final Biometrics.StepLog bioStepLog = this::bioLog;
    private final Runnable bioAutoRun = this::fireBioAuto;
    /** Die Seite meldet, dass der erste Bildschirm fertig ist. Bis dahin bleibt der Android-Startbildschirm stehen (sonst sieht man kurz eine leere Fläche). */
    private volatile boolean pageReady = false;
    /** Wo der Ring im Entsperrbildschirm sitzt (Anteile der Seitenbreite/-höhe), damit das Logo des Startbildschirms dorthin gleiten kann. */
    private volatile double ringX = -1, ringY = -1, ringW = -1;
    private static final long SPLASH_MAX_MS = 2000L;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Biometrics.log = bioStepLog;
        // Übrig gebliebene Kamerafotos aufräumen, im Hintergrund, damit der Start nicht darauf wartet.
        // Gelöscht wird nur, was vor diesem Moment entstanden ist; ein neues Foto bleibt unberührt.
        final long startedAt = System.currentTimeMillis();
        final Context app = getApplicationContext();
        Thread cleaner = new Thread(() -> CaptureProvider.cleanOlderThan(app, startedAt), "chiffre-clean");
        cleaner.setPriority(Thread.MIN_PRIORITY);
        cleaner.start();

        getWindow().setFlags(
                WindowManager.LayoutParams.FLAG_SECURE,
                WindowManager.LayoutParams.FLAG_SECURE);

        FrameLayout root = new FrameLayout(this);
        // Tastatur-Inkognito: die Tastatur lernt aus Chiffre keine Wörter (siehe PrivateWebView)
        web = new PrivateWebView(this);
        web.setBackgroundColor(Color.TRANSPARENT);
        root.addView(web, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        noteBar = new NoteBar(this, i -> web.evaluateJavascript("window.chiffreNbarTap && window.chiffreNbarTap(" + i + ")", null));
        root.addView(noteBar, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 1, Gravity.BOTTOM));
        shade = new View(this);
        shade.setVisibility(View.GONE);
        shade.setClickable(true);   // solange sie liegt, geht kein Tipp an die Seite darunter
        shade.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        root.addView(shade, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        // Die Leiste fährt beim Aufgehen der Tastatur durch den unteren Rand (dort, wo die Tastatur gleich sein wird): dort nicht
        // abschneiden, sonst ist sie während der Bewegung unsichtbar und erscheint erst oben
        root.setClipToPadding(false);
        root.setClipChildren(false);
        setContentView(root);
        holdSplashUntilReady(root);
        // Letzte Hintergrundfarbe der Seite sofort malen, damit beim Start nichts aufblitzt
        applyStoredLook();
        // Notizinhalt gehört nicht dem Autofill-Dienst des Systems; das spart außerdem den Aufbau beim ersten Fokus im Textfeld
        root.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        web.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        applyInsets(root);

        configureWebView();
        web.loadUrl(START_URL);
        // Neu aufgebaut (etwa nach Wechsel auf dunkel) oder aus den zuletzt benutzten Apps gestartet: Android liefert dann
        // den ursprünglichen Teilen-Intent noch einmal, samt Text und Dateiverweisen. Das ist kein neues Teilen.
        boolean again = savedInstanceState != null
                || (getIntent() != null && (getIntent().getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0);
        if (again) {
            forgetShare(getIntent());
        } else if (!takeShareIntent(getIntent())) {
            takeShareMedia(getIntent());
        }
        takeOpenIntent(getIntent());
    }

    /** Was die App nach dem Entsperren zeigen soll, wenn eine Meldung das vorgibt: "notes" oder "warn" (die bald gelöschte Notiz). */
    private volatile String pendingOpen = null;

    private boolean takeOpenIntent(Intent intent) {
        String what = intent == null ? null : intent.getStringExtra(Reminders.EXTRA_OPEN);
        if (!"notes".equals(what) && !"warn".equals(what)) return false;
        // aus den zuletzt benutzten Apps neu gestartet: Android liefert den alten Intent noch einmal, das ist kein neues Antippen
        if ((intent.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) return false;
        pendingOpen = what;
        intent.removeExtra(Reminders.EXTRA_OPEN);   // nicht noch einmal, wenn Android die Activity neu aufbaut
        return true;
    }

    /**
     * Geteilter Text aus einer anderen App. Er bleibt nur im Arbeitsspeicher, bis die Web-App ihn nach dem
     * Entsperren abholt (takeShared) und als verschlüsselte Notiz speichert; er wird nie unverschlüsselt abgelegt.
     * Wie geteilte Bilder: Holt ihn niemand ab, wird er nach zehn Minuten verworfen, ebenso beim Löschen des Tresors.
     */
    private volatile String pendingShare = null;
    private volatile long pendingShareAt = 0L;

    private void keepShare(String text) {
        pendingShare = text;
        final long at = SystemClock.elapsedRealtime();
        pendingShareAt = at;
        clipHandler.postDelayed(() -> {
            if (pendingShareAt == at) {
                pendingShare = null;   // nur dieser Text, nicht ein später geteilter
            }
        }, SHARE_KEEP_MS);
    }
    private static final int SHARE_MAX = 20000;

    private boolean takeShareIntent(Intent intent) {
        if (intent == null || !Intent.ACTION_SEND.equals(intent.getAction())) return false;
        String type = intent.getType();
        if (type == null || !type.startsWith("text/")) return false;
        String text = shareText(intent);
        if (text.isEmpty()) return false;
        keepShare(text);
        forgetShare(intent);
        return true;
    }

    /**
     * Nach dem Übernehmen (seit 1.45.85): Text und Dateiverweise nicht im Intent der Activity liegen lassen, sonst
     * blieben sie dort länger als die zehn Minuten, die Chiffre geteilte Inhalte aufhebt. Die Aktion wird MAIN, damit
     * derselbe Intent nicht noch einmal übernommen wird.
     */
    private static void forgetShare(Intent intent) {
        if (intent == null) {
            return;
        }
        String a = intent.getAction();
        if (!Intent.ACTION_SEND.equals(a) && !Intent.ACTION_SEND_MULTIPLE.equals(a)) {
            return;
        }
        intent.setAction(Intent.ACTION_MAIN);
        try {
            intent.removeExtra(Intent.EXTRA_TEXT);
            intent.removeExtra(Intent.EXTRA_HTML_TEXT);
            intent.removeExtra(Intent.EXTRA_SUBJECT);
            intent.removeExtra(Intent.EXTRA_STREAM);
            intent.setClipData(null);
        } catch (RuntimeException e) {
            // fremde Extras, die sich nicht entpacken lassen: dann alle weg
            intent.replaceExtras((Bundle) null);
        }
    }

    /*
     * Geteilte Bilder oder eine geteilte PDF aus einer anderen App. Android erlaubt das Lesen nur, solange der
     * Teilen-Vorgang läuft, deshalb liest Chiffre sofort: Bilder werden verkleinert, gedreht und ohne Metadaten
     * (etwa Ort) neu als JPEG kodiert, PDF-Seiten wie beim Anhängen in Bilder umgewandelt. Alles bleibt nur im
     * Arbeitsspeicher, es entsteht keine Datei. Die Web-App holt die Bilder nach dem Entsperren ab, verschlüsselt
     * sie und lässt sie danach verwerfen (dropSharedMedia). Holt sie niemand ab, sind sie nach zehn Minuten weg.
     * Die Grenzen (Dateigröße auch ohne Angabe, Bildpunkte, Summe aller JPEGs) stehen in ShareLimits.
     */
    private static final int SHARE_IMG_MAX = 20;
    private static final int SHARE_IMG_LONG = 2560;
    private static final long SHARE_KEEP_MS = 10 * 60 * 1000L;
    private final Object shareLock = new Object();
    private int shareSeq = 0;
    private boolean shareBusy = false;
    private String shareKind = null;   // "img" oder "pdf"
    private String shareErr = "";
    private int shareTotal = 0;
    private int shareBad = 0;
    private List<byte[]> shareItems = null;
    private ShareLimits.Job shareJob = null;   // der laufende Vorgang; ein neues Teilen bricht ihn ab
    private volatile ShareLimits.Job pdfJob = null;   // laufendes Anhängen einer PDF (Dateiauswahl)
    private static final int SHARE_THREADS_MAX = 2;
    // PDF-Vorgänge (Anhängen und Teilen zusammen). Ein Faden, der nach dem Aufgeben noch in Androids Renderer hängt, zählt
    // weiter mit: Der Renderer lässt sich nicht von außen beenden, und weitere PDFs würden ohnehin auf ihn warten.
    private static final int PDF_THREADS_MAX = 2;
    private final ShareLimits.Slots pdfSlots = new ShareLimits.Slots(PDF_THREADS_MAX);
    private final Set<ShareLimits.Job> pdfJobs = Collections.synchronizedSet(new HashSet<>());   // alle laufenden PDF-Vorgänge
    private final Set<ShareLimits.Job> pickJobs = Collections.synchronizedSet(new HashSet<>());   // Bilder, die gerade verkleinert werden
    /** Höchstens so viele Bilder einer Auswahl verkleinert Android (mehr nimmt eine Notiz ohnehin nicht). */
    private static final int PICK_SHRINK_MAX = 20;
    private final AtomicInteger shareThreads = new AtomicInteger();

    /** Nur fremde Inhalte: content-Adressen anderer Apps, nie file:// und nie Dateien von Chiffre selbst. */
    private boolean foreignUri(Uri u) {
        if (u == null || !"content".equals(u.getScheme())) {
            return false;
        }
        String a = u.getAuthority();
        return a != null && !a.startsWith(getPackageName());
    }

    @SuppressWarnings("deprecation")
    private boolean takeShareMedia(Intent intent) {
        if (intent == null) {
            return false;
        }
        String action = intent.getAction();
        boolean multi = Intent.ACTION_SEND_MULTIPLE.equals(action);
        if (!multi && !Intent.ACTION_SEND.equals(action)) {
            return false;
        }
        String type = intent.getType();
        if (type == null) {
            return false;
        }
        final boolean pdf = "application/pdf".equals(type);
        if (!pdf && !type.startsWith("image/")) {
            return false;
        }
        final List<Uri> uris = new ArrayList<>();
        try {
            if (multi) {
                ArrayList<Uri> l = intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
                if (l != null) {
                    uris.addAll(l);
                }
            } else {
                Uri u = intent.getParcelableExtra(Intent.EXTRA_STREAM);
                if (u != null) {
                    uris.add(u);
                }
            }
        } catch (RuntimeException e) {
            uris.clear();
        }
        if (uris.isEmpty() && intent.getClipData() != null) {
            ClipData clip = intent.getClipData();
            for (int i = 0; i < clip.getItemCount(); i++) {
                uris.add(clip.getItemAt(i).getUri());
            }
        }
        List<Uri> ok = new ArrayList<>();
        for (Uri u : uris) {
            if (foreignUri(u)) {
                ok.add(u);
            }
        }
        // Text, den die andere App mitschickt (Bildunterschrift, Link): kommt wie geteilter Text in die neue Notiz
        String caption = ok.isEmpty() ? "" : shareText(intent);
        forgetShare(intent);   // nicht noch einmal übernehmen und nichts davon im Intent liegen lassen
        if (ok.isEmpty()) {
            return false;
        }
        if (!caption.isEmpty()) {
            keepShare(caption);
        }
        final int seq;
        final ShareLimits.Job job = new ShareLimits.Job();
        final boolean tooMany;
        final boolean pdfFull;
        synchronized (shareLock) {
            seq = ++shareSeq;
            if (shareJob != null) {
                shareJob.cancel();   // ein älteres Teilen hört sofort auf, auch mitten im Lesen
            }
            shareJob = job;
            // Hängen schon zwei frühere Vorgänge in einer fremden App, startet kein weiterer: Meldung statt neuem Faden
            tooMany = shareThreads.get() >= SHARE_THREADS_MAX;
            // eine PDF braucht außerdem einen PDF-Platz (gemeinsam mit dem Anhängen, hängende Fäden zählen mit)
            pdfFull = !tooMany && pdf && !pdfSlots.tryTake();
            shareBusy = !tooMany && !pdfFull;
            shareKind = pdf ? "pdf" : "img";
            shareErr = tooMany ? "busy" : pdfFull ? "pdfbusy" : "";
            shareTotal = 0;
            shareBad = 0;
            shareItems = null;
        }
        if (tooMany || pdfFull) {
            job.cancel();
            if (web != null) {
                web.evaluateJavascript("window.chiffreShared && window.chiffreShared();", null);
            }
            clipHandler.postDelayed(() -> dropShare(seq), SHARE_KEEP_MS);
            return true;
        }
        final List<Uri> src = ok;
        shareThreads.incrementAndGet();
        if (pdf) {
            pdfJobs.add(job);
        }
        new Thread(() -> {
            try {
                runShare(seq, job, pdf, src);
            } finally {
                shareThreads.decrementAndGet();
                if (pdf) {
                    pdfJobs.remove(job);
                    pdfSlots.release();   // erst wenn der Faden wirklich endet
                }
            }
        }).start();
        if (pdf) {
            clipHandler.postDelayed(() -> giveUpShare(seq, job), ShareLimits.PDF_GIVE_UP_MS);
        }
        return true;
    }

    /**
     * Hängt eine geteilte PDF in Androids Renderer, lässt sich das von außen nicht beenden. Dann gibt Chiffre auf:
     * Fehler melden, den Vorgang abbrechen und verwerfen, was der Faden später noch liefert.
     */
    private void giveUpShare(int seq, ShareLimits.Job job) {
        synchronized (shareLock) {
            if (seq != shareSeq || !shareBusy) {
                return;   // längst fertig, verworfen oder neu geteilt
            }
            job.cancel();
            shareBusy = false;
            shareErr = "slow";
            shareItems = null;
        }
        if (web != null) {
            web.evaluateJavascript("window.chiffreShared && window.chiffreShared();", null);
        }
        clipHandler.postDelayed(() -> dropShare(seq), SHARE_KEEP_MS);
    }

    /** Liest die geteilten Dateien (im eigenen Faden). job bricht ab, sobald das Teilen verworfen oder ersetzt wird. */
    private void runShare(int seq, ShareLimits.Job job, boolean pdf, List<Uri> src) {
        List<byte[]> out = new ArrayList<>();
        ShareLimits.Budget budget = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
        ShareLimits.Budget read = new ShareLimits.Budget(ShareLimits.MAX_READ_TOTAL);
        String err = "";
        int total = 0;
        int bad = 0;
        try {
            if (pdf) {
                try {
                    total = pdfToJpegs(src.get(0), out, budget, job);
                } catch (ShareLimits.Cancelled e) {
                    throw e;
                } catch (PdfLimit | ShareLimits.TooBig e) {
                    err = e.getMessage();   // "budget": die Seiten ergäben zusammen zu viel
                } catch (IOException | RuntimeException | OutOfMemoryError e) {
                    err = "bad";
                }
                if (!err.isEmpty()) {
                    out.clear();
                }
            } else {
                total = src.size();
                ShareLimits.Images r = ShareLimits.collectImages(src.size(), SHARE_IMG_MAX,
                        i -> imageToJpeg(src.get(i), job, read), budget, job, out);
                bad = r.skipped;
                if (out.isEmpty()) {
                    err = r.perm ? "perm" : r.big ? "big" : "bad";
                }
            }
        } catch (ShareLimits.Cancelled e) {
            out.clear();
            return;   // nichts melden: das Teilen gibt es nicht mehr
        }
        synchronized (shareLock) {
            if (seq != shareSeq || job.cancelled()) {
                return;   // inzwischen verworfen, neu geteilt oder aufgegeben
            }
            shareBusy = false;
            shareErr = err;
            shareTotal = total;
            shareBad = bad;
            shareItems = out.isEmpty() ? null : out;
        }
        runOnUiThread(() -> {
            if (web != null) {
                web.evaluateJavascript("window.chiffreShared && window.chiffreShared();", null);
            }
            clipHandler.postDelayed(() -> dropShare(seq), SHARE_KEEP_MS);
        });
    }

    private void dropShare(int seq) {
        synchronized (shareLock) {
            if (seq >= 0 && seq != shareSeq) {
                return;
            }
            shareSeq++;
            if (shareJob != null) {
                shareJob.cancel();
                shareJob = null;
            }
            shareBusy = false;
            shareKind = null;
            shareErr = "";
            shareTotal = 0;
            shareBad = 0;
            shareItems = null;
        }
    }

    /**
     * Ein geteiltes Bild: einmal lesen (höchstens 30 MB, auch ohne Größenangabe), Bildpunkte prüfen, verkleinert
     * dekodieren, nach der Kamera-Angabe drehen und als JPEG ohne Metadaten neu kodieren.
     */
    private byte[] imageToJpeg(Uri u, ShareLimits.Job job, ShareLimits.Budget read) throws IOException {
        return imageToJpeg(u, job, read, false);
    }

    /** keepSmall: ein kleines Bild in einem Format, das die Web-App selbst liest, bleibt unverändert (Ergebnis null). */
    private byte[] imageToJpeg(Uri u, ShareLimits.Job job, ShareLimits.Budget read, boolean keepSmall) throws IOException {
        byte[] data;
        ParcelFileDescriptor p = openForJob(u, job);
        if (p == null) {
            throw new IOException("keine Datei");
        }
        InputStream in = new ParcelFileDescriptor.AutoCloseInputStream(p);
        try {
            // Zeitlimit während des Lesens: die Datei gilt als gescheitert, auch wenn das Lesen gerade noch endete
            data = ShareLimits.readTimed(in, p.getStatSize(), ShareLimits.MAX_SRC_BYTES, read, job, ShareLimits.READ_TIMEOUT_MS);
        } finally {
            ShareLimits.closeQuietly(in);
        }
        if (job.cancelled()) {
            throw new ShareLimits.Cancelled();
        }
        BitmapFactory.Options bounds = new BitmapFactory.Options();
        bounds.inJustDecodeBounds = true;
        BitmapFactory.decodeByteArray(data, 0, data.length, bounds);
        int sample = ShareLimits.sampleFor(bounds.outWidth, bounds.outHeight, SHARE_IMG_LONG);
        if (sample == 0) {
            throw new IOException("kein Bild");
        }
        if (sample < 0) {
            throw new ShareLimits.TooBig("pixels");   // über 100 Megapixel: gar nicht erst dekodieren
        }
        if (keepSmall && ShareLimits.keepOriginal(bounds.outWidth, bounds.outHeight, bounds.outMimeType, SHARE_IMG_LONG)) {
            return null;
        }
        int orient = ExifInterface.ORIENTATION_NORMAL;
        try {
            orient = new ExifInterface(new ByteArrayInputStream(data))
                    .getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL);
        } catch (IOException | RuntimeException e) {
            // ohne Angabe: so lassen
        }
        if (job.cancelled()) {
            throw new ShareLimits.Cancelled();
        }
        BitmapFactory.Options opts = new BitmapFactory.Options();
        opts.inSampleSize = sample;
        Bitmap bm = BitmapFactory.decodeByteArray(data, 0, data.length, opts);
        data = null;   // die gelesene Datei wird nicht mehr gebraucht
        if (bm == null) {
            throw new IOException("kein Bild");
        }
        try {
            Matrix m = new Matrix();
            float scale = SHARE_IMG_LONG / (float) Math.max(bm.getWidth(), bm.getHeight());
            if (scale < 1f) {
                m.postScale(scale, scale);
            }
            switch (orient) {
                case ExifInterface.ORIENTATION_FLIP_HORIZONTAL: m.postScale(-1, 1); break;
                case ExifInterface.ORIENTATION_ROTATE_180: m.postRotate(180); break;
                case ExifInterface.ORIENTATION_FLIP_VERTICAL: m.postScale(1, -1); break;
                case ExifInterface.ORIENTATION_TRANSPOSE: m.postRotate(90); m.postScale(-1, 1); break;
                case ExifInterface.ORIENTATION_ROTATE_90: m.postRotate(90); break;
                case ExifInterface.ORIENTATION_TRANSVERSE: m.postRotate(-90); m.postScale(-1, 1); break;
                case ExifInterface.ORIENTATION_ROTATE_270: m.postRotate(270); break;
                default: break;
            }
            if (!m.isIdentity()) {
                Bitmap r = Bitmap.createBitmap(bm, 0, 0, bm.getWidth(), bm.getHeight(), m, true);
                if (r != bm) {
                    bm.recycle();
                    bm = r;
                }
            }
            if (bm.hasAlpha()) {
                // JPEG kennt keine Durchsichtigkeit: auf Weiß legen wie beim Anhängen, sonst wird der Hintergrund schwarz
                Bitmap flat = Bitmap.createBitmap(bm.getWidth(), bm.getHeight(), Bitmap.Config.ARGB_8888);
                try {
                    flat.eraseColor(Color.WHITE);
                    new Canvas(flat).drawBitmap(bm, 0, 0, null);
                } catch (RuntimeException | OutOfMemoryError e) {
                    flat.recycle();
                    throw e;
                }
                bm.recycle();
                bm = flat;
            }
            ByteArrayOutputStream bo = new ByteArrayOutputStream();
            if (!bm.compress(Bitmap.CompressFormat.JPEG, 90, bo)) {
                throw new IOException("jpeg");
            }
            return bo.toByteArray();
        } finally {
            bm.recycle();   // auch bei Fehlern: kein Bild bleibt im Speicher hängen
        }
    }

    /**
     * Eine geteilte PDF: dieselben Grenzen wie beim Anhängen, die Seiten als JPEG im Arbeitsspeicher. Ganz oder gar
     * nicht, auch beim Budget: ergäben die Seiten zusammen mehr als 40 MB, wird die PDF abgelehnt ("budget").
     */
    private int pdfToJpegs(Uri src, List<byte[]> out, ShareLimits.Budget budget, ShareLimits.Job job)
            throws IOException {
        ParcelFileDescriptor opened;
        try {
            opened = openForJob(src, job);
        } catch (SecurityException e) {
            throw new PdfLimit("perm");   // Freigabe der anderen App ist abgelaufen
        }
        if (opened == null) {
            throw new IOException("keine Datei");
        }
        try (ParcelFileDescriptor pfd = opened) {
            // Abbruch oder Zeitlimit schließen die Datei: hängt das Lesen in der fremden App, scheitert das Rendern
            job.attach(pfd, ShareLimits.PDF_TIMEOUT_MS);
            try {
                return pdfPagesToJpegs(pfd, out, budget, job);
            } finally {
                job.detach(pfd);
            }
        }
    }

    private int pdfPagesToJpegs(ParcelFileDescriptor pfd, List<byte[]> out, ShareLimits.Budget budget, ShareLimits.Job job)
            throws IOException {
        long size = pfd.getStatSize();
        if (size < 0) {
            throw new PdfLimit("size");
        }
        if (size > PDF_MAX_BYTES) {
            throw new PdfLimit("big");
        }
        PdfRenderer opener;
        try {
            opener = new PdfRenderer(pfd);
        } catch (SecurityException e) {
            throw new PdfLimit("locked");   // mit Passwort geschützt
        }
        try (PdfRenderer renderer = opener) {
            int total = renderer.getPageCount();
            if (total < 1) {
                throw new IOException("leer");
            }
            if (total > PDF_MAX_PAGES) {
                throw new PdfLimit("pages");
            }
            ShareLimits.collectAll(total, i -> {
                stillOpen(job, pfd);
                return pageToJpeg(renderer, i);
            }, budget, job, out);
            stillOpen(job, pfd);   // auch die letzte Seite muss vor dem Zeitlimit fertig sein
            return total;
        }
    }

    /**
     * Vor jeder Seite und am Ende: Nach Abbruch oder Zeitlimit ist die PDF geschlossen, und was der Renderer danach
     * liefert, wird nicht übernommen. Abbruch bleibt still, das Zeitlimit wird gemeldet ("slow").
     */
    private static void stillOpen(ShareLimits.Job job, ParcelFileDescriptor pfd) throws IOException {
        if (job.cancelled()) {
            throw new ShareLimits.Cancelled();
        }
        if (!job.holds(pfd)) {
            throw new PdfLimit("slow");
        }
    }

    /** Öffnet eine fremde Datei so, dass Abbruch und Zeitlimit auch ein Öffnen beenden, das in der anderen App hängt. */
    private ParcelFileDescriptor openForJob(Uri u, ShareLimits.Job job) throws IOException {
        CancellationSignal sig = new CancellationSignal();
        Closeable stop = sig::cancel;
        job.attach(stop, ShareLimits.READ_TIMEOUT_MS);
        try {
            return getContentResolver().openFileDescriptor(u, "r", sig);
        } finally {
            job.detach(stop);
        }
    }

    /** Eine PDF-Seite als JPEG im Arbeitsspeicher; das Seitenbild wird auch bei Fehlern freigegeben. */
    private static byte[] pageToJpeg(PdfRenderer renderer, int i) throws IOException {
        try (PdfRenderer.Page page = renderer.openPage(i)) {
            Bitmap bm = renderPage(page);
            try {
                ByteArrayOutputStream bo = new ByteArrayOutputStream();
                if (!bm.compress(Bitmap.CompressFormat.JPEG, 92, bo)) {
                    throw new IOException("jpeg");
                }
                return bo.toByteArray();
            } finally {
                bm.recycle();
            }
        }
    }

    /** Eine PDF-Seite als Bild, längste Seite PDF_LONG_SIDE, auf weißem Grund. */
    private static Bitmap renderPage(PdfRenderer.Page page) {
        int pw = Math.max(1, page.getWidth()), ph = Math.max(1, page.getHeight());
        float scale = PDF_LONG_SIDE / (float) Math.max(pw, ph);
        int w = Math.max(1, Math.round(pw * scale)), h = Math.max(1, Math.round(ph * scale));
        Bitmap bm = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        try {
            bm.eraseColor(Color.WHITE);
            page.render(bm, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
        } catch (RuntimeException | OutOfMemoryError e) {
            bm.recycle();
            throw e;
        }
        return bm;
    }

    /** Mitgeschickter Text (Betreff als Überschrift, dann der Text), höchstens SHARE_MAX Zeichen, sonst "". */
    private static String shareText(Intent intent) {
        CharSequence body = null;
        String subject = null;
        try {
            body = intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
            subject = intent.getStringExtra(Intent.EXTRA_SUBJECT);
        } catch (RuntimeException e) {
            // fremde Extras, die sich nicht lesen lassen: ohne Text weiter
        }
        String text = body == null ? "" : body.toString().trim();
        if (subject != null && !subject.trim().isEmpty() && !text.contains(subject.trim())) {
            text = "# " + subject.trim() + (text.isEmpty() ? "" : "\n" + text);
        }
        if (text.length() > SHARE_MAX) text = text.substring(0, SHARE_MAX);
        return text;
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (takeShareIntent(intent)) {
            if (web != null) {
                web.evaluateJavascript("window.chiffreShared && window.chiffreShared();", null);
            }
        } else {
            takeShareMedia(intent);   // meldet sich selbst, sobald die Bilder bereitliegen
        }
        if (takeOpenIntent(intent) && web != null) {
            web.evaluateJavascript("window.chiffreOpen && window.chiffreOpen();", null);
        }
    }

    private static final String LOOK_PREFS = "chiffre_look";

    private boolean nightNow() {
        return (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
    }

    /** Malt beim Start die zuletzt gemeldete Farbe der Seite als Fensterhintergrund und für die Leisten. */
    @SuppressWarnings("deprecation")
    private void applyStoredLook() {
        try {
            SharedPreferences p = getSharedPreferences(LOOK_PREFS, MODE_PRIVATE);
            if (!p.contains("color")) {
                return;
            }
            boolean explicit = p.getBoolean("explicit", false);
            if (!explicit && p.getBoolean("sysnight", false) != nightNow()) {
                return; // Das System ist inzwischen zwischen Hell und Dunkel gewechselt
            }
            int color = p.getInt("color", 0);
            boolean dark = p.getBoolean("dark", false);
            getWindow().setBackgroundDrawable(new ColorDrawable(color));
            getWindow().setStatusBarColor(color);
            getWindow().setNavigationBarColor(color);
            View decor = getWindow().getDecorView();
            int flags = decor.getSystemUiVisibility();
            int mask = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            mask |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            decor.setSystemUiVisibility(dark ? (flags & ~mask) : (flags | mask));
        } catch (RuntimeException e) {
            // Optik ist nicht wichtig genug, um den Start zu stören
        }
    }

    /** Ab Android 13: Startbildschirm für den nächsten Start passend zur Seite wählen (Farbschema Grün, echtes Schwarz). */
    @SuppressLint("NewApi")
    private void rememberSplash(boolean green, boolean black) {
        if (Build.VERSION.SDK_INT < 33) {
            return;
        }
        try {
            getSplashScreen().setSplashScreenTheme(black
                    ? (green ? R.style.Theme_Chiffre_SplashBlackGreen : R.style.Theme_Chiffre_SplashBlack)
                    : (green ? R.style.Theme_Chiffre_SplashGreen : R.style.Theme_Chiffre));
        } catch (RuntimeException e) {
            // ohne Folgen
        }
    }

    // Tastatur (seit 1.46.2, Android 15+): die Seite nimmt wie bisher sofort ihre Endhöhe an. Die untere Leiste ist ein
    // Android-Element (NoteBar) und wird im selben Bild wie die Tastatur verschoben.
    // Vorgriff (lift): Manche Tastaturen kommen erst niedriger und wachsen einen Augenblick später ohne Bewegung um ihre
    // Vorschlagsleiste. Android meldet diesen Sprung ein, zwei Bilder zu spät, die Leiste sprang dann hinterher. Deshalb merkt
    // sich Chiffre die volle Höhe der Tastatur (je Fenstergröße) und stellt die Leiste gleich dorthin; den Raum darunter füllt sie
    // in ihrer Farbe. Kommt die Vorschlagsleiste, schiebt sie sich darunter, ohne dass die Knöpfe sich bewegen. Bleibt sie dreimal
    // hintereinander aus, gilt die niedrigere Höhe.
    private boolean imeMoving = false;
    private int imeFull = 0, imeFullKey = 0, imeMiss = 0, lift = 0;

    private void applyLift(View root) {
        if (noteBar == null) return;
        noteBar.setRide(-lift, lift);
        if (web != null) {
            float d = getResources().getDisplayMetrics().density;
            web.evaluateJavascript("window.chiffreNbarLift && window.chiffreNbarLift(" + Math.round(lift / d) + ")", null);
        }
    }

    private void updateLift(View v, WindowInsets insets, int bottom) {
        int key = v.getWidth() * 100003 + v.getHeight();   // je Fenstergröße (Drehen, geteilter Bildschirm)
        if (key != imeFullKey) {   // gemerkte Höhe für diese Fenstergröße (überdauert den Neustart; nur eine Zahl in Pixeln)
            imeFullKey = key; imeMiss = 0;
            imeFull = getSharedPreferences("chiffre_ui", MODE_PRIVATE).getInt("ime_full_" + key, 0);
        }
        int fullWas = imeFull;
        int was = lift;
        if (insets.isVisible(WindowInsets.Type.ime())) {
            int ime = insets.getInsets(WindowInsets.Type.ime()).bottom;
            if (ime >= imeFull) { imeFull = ime; imeMiss = 0; }
            int gap = imeFull - ime, limit = Math.round(160 * getResources().getDisplayMetrics().density);
            lift = gap > 0 && gap <= limit ? gap : 0;
            if (gap > limit) imeFull = ime;
        } else {
            lift = 0;
        }
        if (imeFull != fullWas) saveImeFull();
        if (!imeMoving && (lift != was || noteBar != null && noteBar.getTranslationY() != -lift)) applyLift(v);
    }

    private void saveImeFull() {
        if (imeFullKey != 0) getSharedPreferences("chiffre_ui", MODE_PRIVATE).edit().putInt("ime_full_" + imeFullKey, imeFull).apply();
    }

    /** Nach dem Aufgehen der Tastatur: kam die Vorschlagsleiste wieder nicht, zählt das; nach drei Malen gilt die niedrigere Höhe. */
    private void settleLift(View root) {
        WindowInsets w = root.getRootWindowInsets();
        if (w == null || !w.isVisible(WindowInsets.Type.ime())) return;
        int ime = w.getInsets(WindowInsets.Type.ime()).bottom;
        if (ime < imeFull) {
            if (++imeMiss >= 3) { imeFull = ime; imeMiss = 0; lift = 0; saveImeFull(); applyLift(root); }
        } else {
            imeMiss = 0;
        }
    }

    private void applyInsets(View root) {
        if (Build.VERSION.SDK_INT >= 35) {
            root.setWindowInsetsAnimationCallback(new WindowInsetsAnimation.Callback(WindowInsetsAnimation.Callback.DISPATCH_MODE_CONTINUE_ON_SUBTREE) {
                private int startBottom = -1, endBottom = 0;
                private float liftStart = 0, liftEnd = 0;

                private int bottomOf(WindowInsets w) {
                    return w.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime()).bottom;
                }

                private void ride(int now) {
                    if (noteBar == null || startBottom < 0) return;
                    float f = endBottom == startBottom ? 1f : Math.max(0f, Math.min(1f, (now - startBottom) / (float) (endBottom - startBottom)));
                    float l = liftStart + (liftEnd - liftStart) * f;   // der Vorgriff wächst bzw. schwindet mit der Bewegung
                    noteBar.setRide(endBottom - now - l, l);
                }

                @Override
                public void onPrepare(WindowInsetsAnimation animation) {
                    if ((animation.getTypeMask() & WindowInsets.Type.ime()) == 0) return;
                    imeMoving = true;
                    startBottom = -1;
                    liftStart = lift;
                    WindowInsets w = root.getRootWindowInsets();
                    if (w != null) startBottom = bottomOf(w);
                }

                @Override
                public WindowInsetsAnimation.Bounds onStart(WindowInsetsAnimation animation, WindowInsetsAnimation.Bounds bounds) {
                    if ((animation.getTypeMask() & WindowInsets.Type.ime()) == 0) return bounds;
                    endBottom = root.getPaddingBottom();   // die Seite hat schon ihre Endhöhe
                    liftEnd = lift;
                    ride(startBottom);
                    return bounds;
                }

                @Override
                public WindowInsets onProgress(WindowInsets insets, List<WindowInsetsAnimation> running) {
                    for (WindowInsetsAnimation a : running) {
                        if ((a.getTypeMask() & WindowInsets.Type.ime()) != 0) { ride(bottomOf(insets)); break; }
                    }
                    return insets;
                }

                @Override
                public void onEnd(WindowInsetsAnimation animation) {
                    if ((animation.getTypeMask() & WindowInsets.Type.ime()) == 0) return;
                    imeMoving = false;
                    applyLift(root);
                    if (endBottom > startBottom) root.postDelayed(() -> settleLift(root), 1500);   // wächst sie noch nach, ist das bis dahin passiert
                }
            });
        }
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            int left;
            int top;
            int right;
            int bottom;
            if (Build.VERSION.SDK_INT >= 30) {
                int types = WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout();
                if (Build.VERSION.SDK_INT >= 35) {
                    types |= WindowInsets.Type.ime();
                }
                android.graphics.Insets i = insets.getInsets(types);
                left = i.left;
                top = i.top;
                right = i.right;
                bottom = i.bottom;
                v.setPadding(left, top, right, bottom);
                if (Build.VERSION.SDK_INT >= 35) updateLift(v, insets, bottom);
                return WindowInsets.CONSUMED;
            }
            left = insets.getSystemWindowInsetLeft();
            top = insets.getSystemWindowInsetTop();
            right = insets.getSystemWindowInsetRight();
            bottom = insets.getSystemWindowInsetBottom();
            v.setPadding(left, top, right, bottom);
            return insets.consumeSystemWindowInsets();
        });
    }

    private void configureWebView() {
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        // Auch content://-Adressen lädt die Seite nicht selbst. Ausgewählte Bilder, Fotos und PDF-Seiten kommen als
        // Dateien über die Dateiauswahl, geteilte Bilder als Daten über die Brücke; beides bleibt davon unberührt.
        s.setAllowContentAccess(false);
        s.setGeolocationEnabled(false);
        s.setSupportMultipleWindows(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        // Die App selbst lässt sich nicht vergrößern; Bilder zoomt die Bildansicht selbst
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri u = request.getUrl();
                if ("https".equals(u.getScheme()) && HOST.equals(u.getHost())
                        && "GET".equalsIgnoreCase(request.getMethod())) {
                    return loadAsset(u.getPath());
                }
                return emptyResponse(403, "Forbidden");
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return true; // keine Navigation, auch nicht zu Links
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                if (pickCallback != null) {
                    pickCallback.onReceiveValue(null);
                }
                pickCallback = callback;
                String[] types = params.getAcceptTypes();
                boolean images = types != null && types.length > 0 && types[0] != null
                        && types[0].startsWith("image/");
                boolean pdf = types != null && types.length > 0 && "application/pdf".equals(types[0]);
                Intent intent = null;
                int req = REQ_PICK;
                if (pdf) {
                    // PDF: Android wandelt die Seiten in Bilder um (PdfRenderer), siehe onActivityResult
                    intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType("application/pdf");
                    req = REQ_PDF;
                } else if (images && params.isCaptureEnabled()) {
                    try {
                        File file = CaptureProvider.newFile(MainActivity.this);
                        captureName = file.getName();
                        captureUri = CaptureProvider.uriFor(MainActivity.this, file);
                        intent = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
                        intent.putExtra(MediaStore.EXTRA_OUTPUT, captureUri);
                        intent.setClipData(ClipData.newRawUri("", captureUri));
                        intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                                | Intent.FLAG_GRANT_READ_URI_PERMISSION);
                        req = REQ_CAPTURE;
                    } catch (RuntimeException e) {
                        intent = null;
                        captureUri = null;
                        req = REQ_PICK;
                    }
                }
                if (intent == null) {
                    intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType(images ? "image/*" : "*/*");
                    if (images && params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE) {
                        intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                    }
                }
                try {
                    skipLockOnce = true;
                    startActivityForResult(intent, req);
                } catch (ActivityNotFoundException e) {
                    skipLockOnce = false;
                    pickCallback = null;
                    captureUri = null;
                    callback.onReceiveValue(null);
                }
                return true;
            }
        });

        web.addJavascriptInterface(new Bridge(), "ChiffreNative");
    }

    /** Liefert eine Datei aus den Assets, sonst 404. */
    private WebResourceResponse loadAsset(String path) {
        String name = (path == null || path.length() <= 1) ? "index.html" : path.substring(1);
        if (name.contains("..") || name.contains("//") || name.startsWith("/")) {
            return emptyResponse(404, "Not Found");
        }
        try {
            InputStream in = getAssets().open(name);
            return new WebResourceResponse(mimeType(name), encodingFor(name), in);
        } catch (IOException e) {
            return emptyResponse(404, "Not Found");
        }
    }

    private static WebResourceResponse emptyResponse(int status, String reason) {
        return new WebResourceResponse("text/plain", "utf-8", status, reason,
                Collections.<String, String>emptyMap(), new ByteArrayInputStream(new byte[0]));
    }

    private static String mimeType(String name) {
        String n = name.toLowerCase(Locale.ROOT);
        if (n.endsWith(".html")) return "text/html";
        if (n.endsWith(".js")) return "text/javascript";
        if (n.endsWith(".css")) return "text/css";
        if (n.endsWith(".json") || n.endsWith(".webmanifest")) return "application/manifest+json";
        if (n.endsWith(".png")) return "image/png";
        if (n.endsWith(".svg")) return "image/svg+xml";
        return "application/octet-stream";
    }

    private static String encodingFor(String name) {
        return mimeType(name).startsWith("image/") || "application/octet-stream".equals(mimeType(name))
                ? null : "utf-8";
    }

    /** Brücke für die Web-App. Nur Dateien der App selbst laufen im WebView. */
    private final class Bridge {
        /**
         * Untere Leiste als Android-Element (seit 1.46.2). Die Seite beschreibt sie als JSON (siehe NoteBar). Rückgabe false:
         * nicht darstellbar (etwa ein unbekanntes Symbol), dann behält die Seite ihre eigene Leiste. Ist sie sichtbar, meldet
         * die Hülle das mit window.chiffreNbarShown(seq); erst dann blendet die Seite ihre eigene Leiste aus.
         */
        @JavascriptInterface
        public boolean setNoteBar(String json) {
            if (json == null || json.length() > 20000) return false;
            final org.json.JSONObject spec;
            try {
                spec = new org.json.JSONObject(json);
            } catch (org.json.JSONException e) {
                return false;
            }
            final boolean ok = NoteBar.usable(spec);
            final boolean on = ok && spec.optBoolean("on");
            final long seq = spec.optLong("seq", 0);
            runOnUiThread(() -> {
                if (noteBar == null) return;
                if (!on) { noteBar.setVisibility(View.GONE); return; }
                noteBar.apply(spec);
                noteBar.post(() -> web.evaluateJavascript("window.chiffreNbarShown && window.chiffreNbarShown(" + seq + ")", null));
            });
            return ok;
        }

        @JavascriptInterface
        public void saveFile(String name, String text) {
            if (name == null || text == null || text.length() > MAX_SAVE_CHARS) {
                return;
            }
            final String safeName = name.replaceAll("[^A-Za-z0-9._-]", "_");
            final String content = text;
            runOnUiThread(() -> startSave(safeName, content));
        }

        /** Wie lange die App im Hintergrund bleiben darf, bevor sie sich sperrt: 0, 60 oder 300 Sekunden. */
        @JavascriptInterface
        public void setLockDelay(int seconds) {
            int s = seconds <= 0 ? 0 : (seconds <= 60 ? 60 : 300);
            getSharedPreferences(PREFS_LOCK, MODE_PRIVATE).edit().putInt("seconds", s).apply();
        }

        /** Freier Speicher im internen Speicher der App in MB, oder -1, wenn er sich nicht ermitteln lässt. */
        @JavascriptInterface
        public int freeSpaceMb() {
            try {
                return (int) Math.min(Integer.MAX_VALUE, new StatFs(getFilesDir().getPath()).getAvailableBytes() / (1024L * 1024L));
            } catch (RuntimeException e) {
                return -1;
            }
        }

        /** Sicherungsordner: öffnet die Ordnerauswahl von Android (die App sieht nur den gewählten Ordner). */
        @JavascriptInterface
        public void pickBackupDir() {
            runOnUiThread(() -> startPickTree());
        }

        /** Stand des Sicherungsordners als JSON: {set, name, state} mit state ok, away (nicht erreichbar) oder perm (Freigabe verloren). */
        @JavascriptInterface
        public String backupDirInfo() {
            return bkInfo();
        }

        @JavascriptInterface
        public void clearBackupDir() {
            bkClear();
        }

        /** Schreibt die Sicherung in den Ordner. Antwort: ok, none, perm, away oder err. */
        @JavascriptInterface
        public String writeBackupFile(String text) {
            if (text == null || text.length() > MAX_SAVE_CHARS) {
                return "err";
            }
            return bkWrite(text);
        }

        /** Kopiert einen Notiztext. Android blendet ihn nicht in der Vorschau ein und er wird nach 30 s geleert. */
        @JavascriptInterface
        public void copyText(final String text) {
            if (text == null || text.length() > 200_000) {
                return;
            }
            runOnUiThread(() -> copyToClipboard(text));
        }

        @JavascriptInterface
        public boolean remindersEnabled() {
            return Reminders.isEnabled(MainActivity.this);
        }

        /** Schaltet die Erinnerung ein oder aus. Beim Einschalten wird ggf. die Erlaubnis erfragt. */
        @JavascriptInterface
        public void setReminders(final boolean on) {
            runOnUiThread(() -> changeReminders(on));
        }

        /** Künftige Zeitpunkte mit Art (e/w/r), kommagetrennt, in Millisekunden. Nie Text von Notizen. */
        /** Spürbare Rückmeldung (Vibration) über die Ansicht selbst: braucht keine Berechtigung und folgt der Systemeinstellung „Haptisches Feedback“. */
        @JavascriptInterface
        public void haptic(String kind) {
            final String k = kind == null ? "" : kind;
            runOnUiThread(() -> {
                if (web == null) return;
                int c;
                if ("confirm".equals(k)) c = Build.VERSION.SDK_INT >= 30 ? HapticFeedbackConstants.CONFIRM : HapticFeedbackConstants.VIRTUAL_KEY;
                else if ("reject".equals(k)) c = Build.VERSION.SDK_INT >= 30 ? HapticFeedbackConstants.REJECT : HapticFeedbackConstants.LONG_PRESS;
                else if ("long".equals(k)) c = HapticFeedbackConstants.LONG_PRESS;
                // Tastenanschlag (seit 1.47.0, Code-Tastenfeld): deutlich spürbarer als der Uhr-Tick, gleich für jede Taste
                else if ("key".equals(k)) c = Build.VERSION.SDK_INT >= 27 ? HapticFeedbackConstants.KEYBOARD_TAP : HapticFeedbackConstants.VIRTUAL_KEY;
                else c = HapticFeedbackConstants.CLOCK_TICK;
                web.performHapticFeedback(c);
            });
        }

        /** Welcher Startbildschirm beim nächsten Start passt: Farbschema Grün, echtes Schwarz. */
        @JavascriptInterface
        public void splashStyle(boolean green, boolean black) {
            runOnUiThread(() -> rememberSplash(green, black));
        }

        /** Der erste Bildschirm der Seite ist gezeichnet: der Startbildschirm darf gehen. */
        @JavascriptInterface
        public void ready() {
            pageReady = true;
        }

        /** Wie ready(), dazu die Lage des Rings (Mitte x, Mitte y, Breite als Anteil der Seite). */
        @JavascriptInterface
        public void readyAt(double x, double y, double w) {
            if (x >= 0 && x <= 1 && y >= 0 && y <= 1 && w > 0 && w < 1) { ringX = x; ringY = y; ringW = w; }
            pageReady = true;
        }

        /** Die Web-App meldet, ob Zurück gerade etwas in ihr schließt (Notiz, Menü, Fenster). */
        @JavascriptInterface
        public void setBackActive(boolean on) {
            runOnUiThread(() -> updateBack(on));
        }

        @JavascriptInterface
        public void setExpiries(String csv) {
            if (csv != null && csv.length() > 20_000) {
                return;
            }
            Reminders.setTimes(MainActivity.this, csv);
        }

        /** Schlummern und Erledigen aus der Meldung, für die App vorgemerkt: "t:s,t:s" (s = 0: erledigt). */
        @JavascriptInterface
        public String takeSnoozed() {
            return Reminders.takeSnoozed(MainActivity.this);
        }

        /**
         * Tastatur zeigen: Beim Öffnen auf "Schreiben" steht der Cursor schon im Textfeld. Android öffnet die
         * Tastatur bei einem Fokus aus JavaScript nicht von selbst, deshalb hilft die Hülle nach.
         */
        @JavascriptInterface
        public void showKeyboard() {
            runOnUiThread(() -> {
                if (web == null || isFinishing()) return;
                web.requestFocus();
                if (Build.VERSION.SDK_INT >= 30 && web.getWindowInsetsController() != null) {
                    web.getWindowInsetsController().show(WindowInsets.Type.ime());
                } else {
                    InputMethodManager imm = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
                    if (imm != null) imm.showSoftInput(web, InputMethodManager.SHOW_IMPLICIT);
                }
            });
        }

        /** Erinnerungen wie ein Wecker (Ton über den Wecker-Kanal, wiederholt sich bis zur Reaktion). */
        @JavascriptInterface
        public boolean remindAlarm() {
            return Reminders.alarmMode(MainActivity.this);
        }

        @JavascriptInterface
        public void setRemindAlarm(final boolean on) {
            Reminders.setAlarmMode(MainActivity.this, on);
        }

        /** Öffnet die Android-Seite für Ton und Vibration der Erinnerungen. */
        @JavascriptInterface
        public void openRemindSound() {
            runOnUiThread(() -> {
                try {
                    Reminders.ensureChannels(MainActivity.this);
                    Intent i = new Intent(android.provider.Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                            .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, getPackageName())
                            .putExtra(android.provider.Settings.EXTRA_CHANNEL_ID, Reminders.remindChannel(MainActivity.this));
                    startActivity(i);
                } catch (RuntimeException e) {
                    // keine Einstellungsseite: nichts tun
                }
            });
        }

        /** Wo die Schlüssel liegen: "bio:tee;nolock:none" (siehe KeyLevel). */
        @JavascriptInterface
        public String keyLevels() {
            return "bio:" + KeyLevel.of(Biometrics.KEY_ALIAS) + ";nolock:" + KeyLevel.of(NoLock.KEY_ALIAS);
        }

        /** Kamerafotos aus dem Cache löschen, sobald Chiffre sie eingelesen hat (und beim Sperren). */
        @JavascriptInterface
        public boolean pdfSupported() {
            return true;
        }

        @JavascriptInterface
        public void clearCaptures() {
            CaptureProvider.cleanAll(MainActivity.this);   // beim Sperren und Löschen: alles weg
        }

        /** Nach dem Einlesen: genau die Dateien löschen, die die Web-App gerade gelesen hat (kommagetrennt). */
        @JavascriptInterface
        public void clearCaptureFiles(String names) {
            if (names == null || names.length() > 4000) {
                return;
            }
            CaptureProvider.deleteNames(MainActivity.this, names.split(","));
        }

        /** Morgen-Überblick: "an;Minuten;Wochentage" lesen und setzen. */
        @JavascriptInterface
        public String morningState() {
            return Reminders.morningState(MainActivity.this);
        }

        @JavascriptInterface
        public void setMorning(final boolean on, final int minutes, final int days) {
            Reminders.setMorning(MainActivity.this, on, minutes, days);
        }

        /** Seite, die eine Meldung vorgibt, abholen (danach leer). */
        @JavascriptInterface
        public String takeOpen() {
            String s = pendingOpen;
            pendingOpen = null;
            return s == null ? "" : s;
        }

        /** Geteilten Text abholen (danach leer). Älter als zehn Minuten: verworfen, auch wenn der Zeitgeber nicht lief. */
        @JavascriptInterface
        public String takeShared() {
            String s = pendingShare;
            pendingShare = null;
            if (s != null && SystemClock.elapsedRealtime() - pendingShareAt >= SHARE_KEEP_MS) {
                s = null;
            }
            return s == null ? "" : s;
        }

        /** Geteilten Text verwerfen, der noch auf das Entsperren wartet (beim Löschen des Tresors). */
        @JavascriptInterface
        public void dropShared() {
            pendingShare = null;
        }

        /** Geteilte Bilder oder PDF: "" (nichts), "busy" (wird noch gelesen) oder JSON mit Art, Fehler und Anzahl. */
        @JavascriptInterface
        public String sharedMedia() {
            synchronized (shareLock) {
                if (shareBusy) {
                    return "busy";
                }
                if (shareKind == null) {
                    return "";
                }
                try {
                    org.json.JSONObject o = new org.json.JSONObject();
                    o.put("kind", shareKind);
                    o.put("err", shareErr == null ? "" : shareErr);
                    o.put("total", shareTotal);
                    o.put("bad", shareBad);
                    o.put("count", shareItems == null ? 0 : shareItems.size());
                    o.put("max", PDF_MAX_PAGES);
                    o.put("mb", PDF_MAX_BYTES / (1024 * 1024));
                    o.put("tmb", ShareLimits.MAX_TOTAL_BYTES / (1024 * 1024));
                    return o.toString();
                } catch (org.json.JSONException e) {
                    return "";
                }
            }
        }

        /** Ein geteiltes Bild als Base64-JPEG, leer, wenn es nicht (mehr) da ist. */
        @JavascriptInterface
        public String sharedMediaItem(int i) {
            synchronized (shareLock) {
                if (shareBusy || shareItems == null || i < 0 || i >= shareItems.size()) {
                    return "";
                }
                return Base64.encodeToString(shareItems.get(i), Base64.NO_WRAP);
            }
        }

        /** Geteilte Bilder verwerfen: nach dem Abholen, beim Löschen des Tresors. */
        @JavascriptInterface
        public void dropSharedMedia() {
            dropShare(-1);
        }

        /** Tresor gelöscht: Zeitpunkte, Schlummern und Meldungen räumen. */
        @JavascriptInterface
        public void wipeReminders() {
            Reminders.wipe(MainActivity.this);
        }

        /** Keine Erinnerung ist mehr fällig: die stehende Meldung entfernen. */
        @JavascriptInterface
        public void clearRemind() {
            Reminders.clearNotice(MainActivity.this);
        }

        /**
         * Systemfarben (Material You) als JSON mit vier Farbreihen (Akzent 1, Akzent 2, neutral 1, neutral 2),
         * je 13 Töne. Leer vor Android 12. Nur Farbwerte, nichts aus dem Tresor.
         */
        /**
         * Darstellung (0 = System, 1 = Hell, 2 = Dunkel): Statusleiste und Navigationsleiste
         * passen sich der gewählten Darstellung an, sonst blieben sie in der Farbe des Systems.
         */
        /** Merkt die Farbe der Seite für den nächsten Start (leer = nichts merken, Standard gilt). */
        @JavascriptInterface
        public void rememberLook(final String hex, final boolean dark, final boolean explicit) {
            runOnUiThread(() -> {
                SharedPreferences.Editor e = getSharedPreferences(LOOK_PREFS, MODE_PRIVATE).edit();
                int color = 0;
                boolean ok;
                try {
                    color = Color.parseColor(hex);
                    ok = true;
                } catch (RuntimeException ex) {
                    ok = false;
                }
                if (ok) {
                    e.putInt("color", color).putBoolean("dark", dark).putBoolean("explicit", explicit)
                            .putBoolean("sysnight", nightNow());
                } else {
                    e.clear();
                }
                e.apply();
            });
        }

        @JavascriptInterface
        @SuppressWarnings("deprecation")
        public void setBars(final int mode, final String hex) {
            runOnUiThread(() -> {
                int color;
                boolean light;
                if (mode == 0) {
                    color = getColor(R.color.window_bg);
                    int night = getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK;
                    light = night != Configuration.UI_MODE_NIGHT_YES;
                } else {
                    try {
                        color = Color.parseColor(hex);
                    } catch (RuntimeException e) {
                        return;
                    }
                    light = mode == 1;
                }
                // Ab Android 15 zeichnet die App bis unter Status- und Navigationsleiste, deren eigene Farbe gilt dann nicht mehr.
                // Unter den Leisten ist der Fensterhintergrund zu sehen: der wechselt jetzt sofort mit (seit 1.45.91; vorher
                // blieb er bis zum nächsten Start in der Farbe, die beim Start galt, etwa hell oben und unten bei dunkler Seite).
                getWindow().setBackgroundDrawable(new ColorDrawable(color));
                getWindow().setStatusBarColor(color);
                getWindow().setNavigationBarColor(color);
                View decor = getWindow().getDecorView();
                int flags = decor.getSystemUiVisibility();
                int mask = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
                mask |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
                decor.setSystemUiVisibility(light ? (flags | mask) : (flags & ~mask));
            });
        }

        @JavascriptInterface
        @SuppressLint("NewApi")
        public String systemColors() {
            if (Build.VERSION.SDK_INT < 31) {
                return "";
            }
            int[][] ids = {
                {android.R.color.system_accent1_0, android.R.color.system_accent1_10, android.R.color.system_accent1_50,
                 android.R.color.system_accent1_100, android.R.color.system_accent1_200, android.R.color.system_accent1_300,
                 android.R.color.system_accent1_400, android.R.color.system_accent1_500, android.R.color.system_accent1_600,
                 android.R.color.system_accent1_700, android.R.color.system_accent1_800, android.R.color.system_accent1_900,
                 android.R.color.system_accent1_1000},
                {android.R.color.system_accent2_0, android.R.color.system_accent2_10, android.R.color.system_accent2_50,
                 android.R.color.system_accent2_100, android.R.color.system_accent2_200, android.R.color.system_accent2_300,
                 android.R.color.system_accent2_400, android.R.color.system_accent2_500, android.R.color.system_accent2_600,
                 android.R.color.system_accent2_700, android.R.color.system_accent2_800, android.R.color.system_accent2_900,
                 android.R.color.system_accent2_1000},
                {android.R.color.system_neutral1_0, android.R.color.system_neutral1_10, android.R.color.system_neutral1_50,
                 android.R.color.system_neutral1_100, android.R.color.system_neutral1_200, android.R.color.system_neutral1_300,
                 android.R.color.system_neutral1_400, android.R.color.system_neutral1_500, android.R.color.system_neutral1_600,
                 android.R.color.system_neutral1_700, android.R.color.system_neutral1_800, android.R.color.system_neutral1_900,
                 android.R.color.system_neutral1_1000},
                {android.R.color.system_neutral2_0, android.R.color.system_neutral2_10, android.R.color.system_neutral2_50,
                 android.R.color.system_neutral2_100, android.R.color.system_neutral2_200, android.R.color.system_neutral2_300,
                 android.R.color.system_neutral2_400, android.R.color.system_neutral2_500, android.R.color.system_neutral2_600,
                 android.R.color.system_neutral2_700, android.R.color.system_neutral2_800, android.R.color.system_neutral2_900,
                 android.R.color.system_neutral2_1000}
            };
            String[] names = {"a1", "a2", "n1", "n2"};
            try {
                StringBuilder sb = new StringBuilder("{");
                for (int k = 0; k < ids.length; k++) {
                    if (k > 0) sb.append(',');
                    sb.append('"').append(names[k]).append("\":[");
                    for (int t = 0; t < ids[k].length; t++) {
                        if (t > 0) sb.append(',');
                        sb.append("\"#").append(String.format(Locale.ROOT, "%06x", MainActivity.this.getColor(ids[k][t]) & 0xFFFFFF)).append('"');
                    }
                    sb.append(']');
                }
                return sb.append('}').toString();
            } catch (RuntimeException e) {
                return "";
            }
        }

        /** Abdeckung beim Zurückkehren (seit 1.47.0): die Seite hat ihren Stand gezeichnet. Nur die Nummer des laufenden Vorgangs zählt. */
        @JavascriptInterface
        public void shadeReady(long seq) {
            runOnUiThread(() -> shadeReadyUi(seq));
        }

        /** "an;nächster;anzahl;erlaubt;genau", nur Zeitpunkte und Zahlen, nie Text von Notizen. */
        @JavascriptInterface
        public String reminderStatus() {
            return Reminders.status(MainActivity.this);
        }

        /** 0 = nicht möglich, 1 = kein Fingerabdruck eingerichtet, 2 = bereit. */
        @JavascriptInterface
        public int biometricStatus() {
            return Biometrics.status(MainActivity.this);
        }

        @JavascriptInterface
        public boolean biometricEnabled() {
            return Biometrics.isEnabled(MainActivity.this);
        }

        /**
         * Die Sprache, die die Web-App gerade zeigt ("de" oder "en"). Benachrichtigungen, Kanalnamen, Morgen-Überblick,
         * Fingerabdruck-Fenster und kurze Meldungen folgen ihr statt der Systemsprache. Bei einem Wechsel bekommen die
         * Benachrichtigungskanäle gleich ihre neuen Namen.
         */
        @JavascriptInterface
        public void setLanguage(String lang) {
            if (Lang.set(MainActivity.this, lang)) {
                Reminders.ensureChannels(MainActivity.this);
            }
        }

        /** Merkt das Passwort, geschützt durch den Fingerabdruck. Das Passwort bleibt auf dem Gerät. */
        @JavascriptInterface
        public void enableBiometric(String password) {
            if (password == null || password.isEmpty() || password.length() > 1024) {
                return;
            }
            final byte[] secret = password.getBytes(StandardCharsets.UTF_8);
            runOnUiThread(() -> startBioEnable(secret));
        }

        /**
         * Zerstörungscode, letzte Stufe: Android löscht alle Daten der App, wie "Speicher löschen" in den
         * Android-Einstellungen. Die App beendet sich dabei. Vorher wird alles Wichtige einzeln entfernt,
         * damit auch ein Fehlschlag dieses Aufrufs nichts übrig lässt.
         */
        @JavascriptInterface
        public void wipeAppData() {
            runOnUiThread(() -> {
                try {
                    Reminders.setTimes(MainActivity.this, "");
                } catch (RuntimeException e) {
                    // weiter
                }
                try {
                    Biometrics.disable(MainActivity.this);
                } catch (RuntimeException e) {
                    // weiter
                }
                try {
                    bkClear();
                } catch (RuntimeException e) {
                    // weiter
                }
                try {
                    NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
                    if (nm != null) {
                        nm.cancelAll();
                    }
                } catch (RuntimeException e) {
                    // weiter
                }
                try {
                    ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
                    if (am != null) {
                        am.clearApplicationUserData();
                    }
                } catch (RuntimeException e) {
                    // die einzelnen Schritte oben sind schon erledigt
                }
            });
        }

        /** "Ohne Passwort" (siehe NoLock): Geheimnis ablegen, lesen, löschen. Fächer "vault" und "backup". */
        @JavascriptInterface
        public boolean noLockSet(String slot, String secret) {
            return NoLock.put(MainActivity.this, slot, secret);
        }

        @JavascriptInterface
        public String noLockGet(String slot) {
            return NoLock.get(MainActivity.this, slot);
        }

        @JavascriptInterface
        public void noLockClear(String slot) {
            NoLock.clear(MainActivity.this, slot);
        }

        @JavascriptInterface
        public void disableBiometric() {
            runOnUiThread(() -> {
                Biometrics.disable(MainActivity.this);
                tellBio(false, "");
            });
        }

        /** Du hast auf "Mit Fingerabdruck entsperren" getippt: Chiffre antwortet immer (Fenster oder Hinweis). */
        @JavascriptInterface
        public void unlockBiometric() {
            runOnUiThread(() -> startBioUnlock(true));
        }

        /**
         * Automatische Abfrage beim Öffnen oder Zurückkehren. Sie startet erst, wenn Chiffre wirklich vorne ist und das
         * Fenster den Fokus hat; vorher lehnt Android das Fenster ab oder antwortet gar nicht.
         */
        @JavascriptInterface
        public void unlockBiometricAuto() {
            runOnUiThread(MainActivity.this::requestBioAuto);
        }
    }

    private void startBioEnable(byte[] secret) {
        int r = bioGate.request(SystemClock.elapsedRealtime());
        if (r == BioGate.IGNORE) {
            bioLog("einrichten: laeuft schon");
            Arrays.fill(secret, (byte) 0);
            return;
        }
        if (r == BioGate.TAKEOVER) {
            bioLog("einrichten: haengende abfrage freigegeben");
            Biometrics.cancelActive();
        }
        final int t = bioGate.begin(SystemClock.elapsedRealtime());
        bioLog("einrichten");
        Biometrics.enable(this, secret, new Biometrics.Callback() {
            @Override
            public void onSuccess(byte[] data) {
                int s = bioGate.settle(t);
                if (s != BioGate.DELIVER) {
                    // verspätet: läuft etwas Neueres, meldet das sein Ergebnis; sonst die Seite still auf den Stand bringen
                    bioLog("einrichten: alte erfolgsmeldung " + (s == BioGate.DROP ? "verworfen" : "still"));
                    if (s == BioGate.REFRESH) {
                        tellBio(Biometrics.isEnabled(MainActivity.this), "", "");
                    }
                    return;
                }
                bioLog("eingerichtet");
                tellBio(true, "");
            }

            @Override
            public void onFailure(int kind, String detail) {
                int s = bioGate.settle(t);
                if (s != BioGate.DELIVER) {
                    // gehört zu einer abgelösten Abfrage: nie in einen laufenden Vorgang hineinfunken
                    bioLog("einrichten: alte rueckmeldung " + kind + (s == BioGate.DROP ? " verworfen" : " still"));
                    if (s == BioGate.REFRESH) {
                        tellBio(Biometrics.isEnabled(MainActivity.this), "", "");
                    }
                    return;
                }
                if (kind == Biometrics.KIND_CANCELED) {
                    tellBio(false, "", "");
                } else if (kind == Biometrics.KIND_SYS_CANCELED) {
                    // Android hat abgebrochen: still, wenn Chiffre verlassen wurde, sonst ein Hinweis
                    bioHandler.postDelayed(() -> tellBio(false, bioForeground() ? "canceled" : "", bioForeground() ? detail : ""),
                            BIO_CANCEL_CHECK_MS);
                } else if (kind == Biometrics.KIND_LOCKOUT) {
                    tellBio(false, "lockout", detail);
                } else {
                    tellBio(false, "error", detail);
                }
            }
        });
    }

    /** Fingerabdruck zum Entsperren. manual: du hast getippt (dann gibt es immer eine Antwort). */
    private void startBioUnlock(boolean manual) {
        if (web == null) {
            return;
        }
        int r = bioGate.request(SystemClock.elapsedRealtime());
        if (r == BioGate.IGNORE) {
            bioLog((manual ? "tippen" : "auto") + ": laeuft schon");
            return;
        }
        if (r == BioGate.TAKEOVER) {
            // Eine frühere Abfrage hat nie geantwortet. Bis 1.45.86 blieb der Knopf danach stumm.
            bioLog((manual ? "tippen" : "auto") + ": haengende abfrage freigegeben");
            Biometrics.cancelActive();
        }
        runBioUnlock(manual, 0);
    }

    private void runBioUnlock(final boolean manual, final int retries) {
        if (web == null) {
            return;
        }
        final int t = bioGate.begin(SystemClock.elapsedRealtime());
        bioLog((manual ? "tippen" : "auto") + (retries > 0 ? " (neuer versuch)" : ""));
        Biometrics.unlock(this, manual, new Biometrics.Callback() {
            @Override
            public void onSuccess(byte[] data) {
                if (bioGate.settle(t) != BioGate.DELIVER) {
                    // verspäteter Erfolg (App inzwischen verlassen oder neuere Abfrage): Passwort nicht übergeben
                    Arrays.fill(data, (byte) 0);
                    bioLog("alte erfolgsmeldung verworfen");
                    return;
                }
                bioLog("entsperrt");
                String b64 = Base64.encodeToString(data, Base64.NO_WRAP);
                Arrays.fill(data, (byte) 0);
                if (web != null) {
                    web.evaluateJavascript("window.chiffreBioUnlock && window.chiffreBioUnlock('"
                            + b64 + "');", null);
                }
            }

            @Override
            public void onFailure(int kind, String detail) {
                if (!bioGate.current(t)) {
                    // abgelöste Abfrage: nie in eine laufende hineinfunken. Läuft nichts mehr, und der Schlüssel ist
                    // ungültig geworden, erfährt es die Seite still (sonst meldet es die laufende Abfrage selbst).
                    int s = bioGate.settle(t);
                    bioLog("alte rueckmeldung " + kind + (s == BioGate.DROP ? " verworfen" : " still"));
                    if (s == BioGate.REFRESH && kind == Biometrics.KIND_INVALID) {
                        tellBio(false, "", "");
                    }
                    return;
                }
                if (kind == Biometrics.KIND_SYS_CANCELED) {
                    // Android hat abgebrochen, nicht du. Kurz warten, ob Chiffre noch vorne ist (Bildschirm aus, App
                    // verlassen: still). Sonst einmal still neu versuchen, danach ein Hinweis mit Fehlercode.
                    bioHandler.postDelayed(() -> {
                        if (!bioGate.current(t)) {
                            return;
                        }
                        int d = BioGate.onSystemCancel(bioForeground(), retries);
                        if (d == BioGate.RETRY) {
                            bioLog("android-abbruch, neuer versuch");
                            bioHandler.postDelayed(() -> {
                                if (bioGate.current(t)) {
                                    runBioUnlock(manual, retries + 1);
                                }
                            }, BIO_RETRY_MS);
                            return;
                        }
                        bioGate.end(t);
                        if (d == BioGate.REPORT) {
                            bioLog("android-abbruch gemeldet");
                            tellBio(Biometrics.isEnabled(MainActivity.this), "canceled", detail);
                        } else {
                            bioLog("android-abbruch, chiffre nicht vorne: still");
                        }
                    }, BIO_CANCEL_CHECK_MS);
                    return;
                }
                bioGate.end(t);
                if (kind == Biometrics.KIND_INVALID) {
                    tellBio(false, "invalid", detail);
                } else if (kind == Biometrics.KIND_LOCKOUT) {
                    tellBio(Biometrics.isEnabled(MainActivity.this), "lockout", detail);
                } else if (kind == Biometrics.KIND_ERROR) {
                    tellBio(Biometrics.isEnabled(MainActivity.this), "error", detail);
                } else if (kind == Biometrics.KIND_RESEAL) {
                    // Schlüssel unbrauchbar, obwohl das Gerät entsperrt ist: nach der nächsten Passworteingabe neu einrichten
                    tellBio(Biometrics.isEnabled(MainActivity.this), "reseal", detail);
                }
                // Nur dein eigenes Abbrechen (und die automatische Abfrage bei gesperrtem Gerät) bleibt ohne Meldung.
            }
        });
    }

    /** Automatische Abfrage anmelden: läuft sofort, wenn Chiffre vorne ist, sonst sobald das Fenster den Fokus bekommt. */
    private void requestBioAuto() {
        if (web == null) {
            return;
        }
        bioAutoPending = true;
        if (resumed && hasWindowFocus()) {
            scheduleBioAuto();
        } else {
            bioLog("auto: wartet, bis chiffre vorne ist");
        }
    }

    private void scheduleBioAuto() {
        bioAutoPending = false;
        bioAutoScheduled = true;
        bioHandler.removeCallbacks(bioAutoRun);
        bioHandler.postDelayed(bioAutoRun, BIO_AUTO_DELAY_MS);
    }

    private void fireBioAuto() {
        bioAutoScheduled = false;
        if (web == null) {
            return;
        }
        if (!resumed || !hasWindowFocus()) {
            bioAutoPending = true;   // gleich wieder verdeckt: beim nächsten Fokus
            return;
        }
        // Die Seite entscheidet, ob noch gefragt werden soll (inzwischen mit Passwort entsperrt? Code offen?)
        web.evaluateJavascript("window.chiffreBioWanted ? window.chiffreBioWanted() === true : false", v -> {
            if ("true".equals(v)) {
                startBioUnlock(false);
            } else {
                bioLog("auto: nicht noetig");
            }
        });
    }

    /** Chiffre ist zu sehen: im Vordergrund, Bildschirm an, Gerät entsperrt. */
    private boolean bioForeground() {
        if (!resumed || isFinishing()) {
            return false;
        }
        try {
            android.os.PowerManager pm = (android.os.PowerManager) getSystemService(Context.POWER_SERVICE);
            if (pm != null && !pm.isInteractive()) {
                return false;
            }
            android.app.KeyguardManager km = (android.app.KeyguardManager) getSystemService(Context.KEYGUARD_SERVICE);
            return km == null || !km.isDeviceLocked();
        } catch (RuntimeException e) {
            return true;
        }
    }

    /** Fingerabdruck-Schritt in die Diagnose der Seite (Einstellungen > Über Chiffre, 5 x auf die Version tippen). */
    private void bioLog(String step) {
        if (step == null) {
            return;
        }
        String s = step.replaceAll("[^A-Za-z0-9 :._/()-]", "");
        if (s.length() > 80) {
            s = s.substring(0, 80);
        }
        final String js = "window.chiffreDiag && window.chiffreDiag('" + s + "');";
        runOnUiThread(() -> {
            if (web != null) {
                web.evaluateJavascript(js, null);
            }
        });
    }

    private void tellBio(boolean enabled, String code) {
        tellBio(enabled, code, "");
    }

    private void tellBio(boolean enabled, String code, String detail) {
        if (web != null) {
            // detail wird in ein JavaScript-Textstück gesetzt: nur harmlose Zeichen durchlassen
            String d = detail == null ? "" : detail.replaceAll("[^A-Za-z0-9:._/-]", "");
            if (d.length() > 60) {
                d = d.substring(0, 60);
            }
            web.evaluateJavascript("window.chiffreBioState && window.chiffreBioState("
                    + enabled + ",'" + code + "','" + d + "');", null);
        }
    }

    private void changeReminders(boolean on) {
        if (!on) {
            Reminders.setEnabled(this, false);
            return;
        }
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[] { Manifest.permission.POST_NOTIFICATIONS },
                    REQ_NOTIFICATIONS);
            return;
        }
        finishEnable();
    }

    private void finishEnable() {
        boolean ok = Reminders.canNotify(this);
        Reminders.setEnabled(this, ok);
        tellWeb(ok, !ok);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_NOTIFICATIONS) {
            finishEnable();
        }
    }

    private void tellWeb(boolean on, boolean denied) {
        if (web != null) {
            web.evaluateJavascript("window.chiffreReminderState && window.chiffreReminderState("
                    + on + "," + denied + ");", null);
        }
    }

    private void copyToClipboard(String text) {
        final ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm == null) {
            return;
        }
        if (!clipListening) {
            clipListening = true;
            // Kopiert die Person danach selbst etwas anderes, wird das nicht mehr gelöscht.
            cm.addPrimaryClipChangedListener(() -> {
                if (SystemClock.elapsedRealtime() - ownClipAt > 1500L) {
                    clipToken++;
                }
            });
        }
        ClipData clip = ClipData.newPlainText("Chiffre", text);
        if (Build.VERSION.SDK_INT >= 33) {
            PersistableBundle extras = new PersistableBundle();
            extras.putBoolean("android.content.extra.IS_SENSITIVE", true);
            clip.getDescription().setExtras(extras);
        }
        ownClipAt = SystemClock.elapsedRealtime();
        cm.setPrimaryClip(clip);
        final int token = ++clipToken;
        clipHandler.postDelayed(() -> {
            if (token != clipToken) {
                return;
            }
            if (Build.VERSION.SDK_INT >= 28) {
                cm.clearPrimaryClip();
            } else {
                cm.setPrimaryClip(ClipData.newPlainText("", ""));
            }
        }, CLIP_CLEAR_MS);
    }

    private int lockDelaySeconds() {
        return getSharedPreferences(PREFS_LOCK, MODE_PRIVATE).getInt("seconds", DEFAULT_LOCK_SECONDS);
    }

    // ---- Sicherungsordner: nur der gewählte Ordner, nur über die Android-Ordnerauswahl, ohne Internet ----
    private Uri bkTree() {
        String raw = getSharedPreferences(PREFS_BK, MODE_PRIVATE).getString("tree", null);
        return raw == null ? null : Uri.parse(raw);
    }

    private boolean bkHasPermission(Uri tree) {
        try {
            for (UriPermission p : getContentResolver().getPersistedUriPermissions()) {
                if (p.getUri().equals(tree) && p.isWritePermission()) {
                    return true;
                }
            }
        } catch (RuntimeException e) {
            return false;
        }
        return false;
    }

    private Uri bkDirUri(Uri tree) {
        return DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
    }

    /** Anzeigename des Ordners, oder null, wenn er gerade nicht erreichbar ist (zum Beispiel Stick nicht gesteckt). */
    private String bkDirName(Uri tree) {
        try (Cursor c = getContentResolver().query(bkDirUri(tree), new String[] {
                DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_FLAGS }, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                int flags = c.getInt(1);
                if ((flags & DocumentsContract.Document.FLAG_DIR_SUPPORTS_CREATE) == 0) {
                    return null;
                }
                String n = c.getString(0);
                return n == null ? "" : n;
            }
        } catch (RuntimeException e) {
            return null;
        }
        return null;
    }

    private String bkInfo() {
        try {
            org.json.JSONObject o = new org.json.JSONObject();
            Uri tree = bkTree();
            if (tree == null) {
                o.put("set", false);
                return o.toString();
            }
            o.put("set", true);
            if (!bkHasPermission(tree)) {
                o.put("name", "");
                o.put("state", "perm");
                return o.toString();
            }
            String name = bkDirName(tree);
            o.put("name", name == null ? getSharedPreferences(PREFS_BK, MODE_PRIVATE).getString("name", "") : name);
            o.put("state", name == null ? "away" : "ok");
            return o.toString();
        } catch (org.json.JSONException | RuntimeException e) {
            return "{\"set\":false}";
        }
    }

    private void bkClear() {
        Uri tree = bkTree();
        if (tree != null) {
            try {
                getContentResolver().releasePersistableUriPermission(tree,
                        Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            } catch (RuntimeException e) {
                // schon weg
            }
        }
        getSharedPreferences(PREFS_BK, MODE_PRIVATE).edit().clear().apply();
    }

    private Uri bkFind(Uri tree, String name) {
        Uri kids = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
        try (Cursor c = getContentResolver().query(kids, new String[] {
                DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME }, null, null, null)) {
            while (c != null && c.moveToNext()) {
                if (name.equals(c.getString(1))) {
                    return DocumentsContract.buildDocumentUriUsingTree(tree, c.getString(0));
                }
            }
        } catch (RuntimeException e) {
            return null;
        }
        return null;
    }

    /** Alle Dateien im Ordner, deren Name so beginnt. */
    private List<Uri> bkFindAll(Uri tree, String prefix) {
        List<Uri> out = new ArrayList<>();
        Uri kids = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
        try (Cursor c = getContentResolver().query(kids, new String[] {
                DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME }, null, null, null)) {
            while (c != null && c.moveToNext()) {
                String name = c.getString(1);
                if (name != null && name.startsWith(prefix)) {
                    out.add(DocumentsContract.buildDocumentUriUsingTree(tree, c.getString(0)));
                }
            }
        } catch (RuntimeException e) {
            // nicht lesbar: dann wird eben nichts aufgeräumt
        }
        return out;
    }

    private void bkDelete(Uri doc) {
        if (doc == null) {
            return;
        }
        try {
            DocumentsContract.deleteDocument(getContentResolver(), doc);
        } catch (Exception e) {
            // bleibt stehen; der nächste Lauf räumt auf
        }
    }

    /* Der Sicherungsordner als Speicherort für BackupSwap: der Android-Dokumentanbieter (SAF). */
    private BackupSwap.Store<Uri> bkStore(final Uri tree) {
        return new BackupSwap.Store<Uri>() {
            @Override
            public Uri find(String name) {
                return bkFind(tree, name);
            }

            @Override
            public List<Uri> findAll(String prefix) {
                return bkFindAll(tree, prefix);
            }

            @Override
            public Uri create(String name) throws IOException {
                return DocumentsContract.createDocument(getContentResolver(), bkDirUri(tree), "application/json", name);
            }

            @Override
            public boolean write(Uri doc, byte[] bytes) throws IOException {
                try (OutputStream out = getContentResolver().openOutputStream(doc, "wt")) {
                    if (out == null) {
                        return false;
                    }
                    out.write(bytes);
                    out.flush();
                }
                return true;
            }

            @Override
            public long size(Uri doc) {
                try (Cursor c = getContentResolver().query(doc, new String[] { DocumentsContract.Document.COLUMN_SIZE }, null, null, null)) {
                    return c != null && c.moveToFirst() && !c.isNull(0) ? c.getLong(0) : -1;
                }
            }

            @Override
            public InputStream open(Uri doc) throws IOException {
                return getContentResolver().openInputStream(doc);
            }

            @Override
            public void delete(Uri doc) {
                bkDelete(doc);
            }
        };
    }

    /** Ersetzt die Sicherung im Ordner, ohne dass dort zwischendurch keine vollständige liegt (Ablauf in BackupSwap). */
    private synchronized String bkWrite(String text) {
        Uri tree = bkTree();
        if (tree == null) {
            return "none";
        }
        if (!bkHasPermission(tree)) {
            return "perm";
        }
        if (bkDirName(tree) == null) {
            return "away";
        }
        return BackupSwap.replace(bkStore(tree), text.getBytes(StandardCharsets.UTF_8));
    }

    private void startPickTree() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION);
        try {
            skipLockOnce = true;
            startActivityForResult(intent, REQ_TREE);
        } catch (ActivityNotFoundException e) {
            skipLockOnce = false;
            Toast.makeText(this, Lang.of(this).getString(R.string.backup_failed), Toast.LENGTH_LONG).show();
        }
    }

    private void startSave(String name, String text) {
        pendingSave = text;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("application/json");
        intent.putExtra(Intent.EXTRA_TITLE, name);
        try {
            skipLockOnce = true;
            startActivityForResult(intent, REQ_SAVE);
        } catch (ActivityNotFoundException e) {
            skipLockOnce = false;
            pendingSave = null;
            Toast.makeText(this, Lang.of(this).getString(R.string.backup_failed), Toast.LENGTH_LONG).show();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_SAVE) {
            String text = pendingSave;
            pendingSave = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                if (text != null) {
                    writeText(data.getData(), text);
                } else {
                    // Android hat Chiffre neu aufgebaut, während der Speichern-Dialog offen war (etwa beim Wechsel auf dunkel
                    // oder bei knappem Speicher): Der Inhalt ist weg, die Datei hat Android aber schon angelegt. Eine leere
                    // Datei wird wieder entfernt, eine gewählte vorhandene Datei mit Inhalt bleibt unberührt.
                    dropEmptySave(data.getData());
                }
            }
        } else if (requestCode == REQ_TREE) {
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                Uri tree = data.getData();
                try {
                    getContentResolver().takePersistableUriPermission(tree,
                            Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                    Uri old = bkTree();
                    if (old != null && !old.equals(tree)) {
                        try {
                            getContentResolver().releasePersistableUriPermission(old,
                                    Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                        } catch (RuntimeException e) {
                            // schon weg
                        }
                    }
                    String name = bkDirName(tree);
                    getSharedPreferences(PREFS_BK, MODE_PRIVATE).edit()
                            .putString("tree", tree.toString()).putString("name", name == null ? "" : name).apply();
                    if (web != null) {
                        web.evaluateJavascript("window.chiffreBackupDir && window.chiffreBackupDir();", null);
                    }
                } catch (SecurityException e) {
                    Toast.makeText(this, Lang.of(this).getString(R.string.backup_failed), Toast.LENGTH_LONG).show();
                }
            }
        } else if (requestCode == REQ_PICK) {
            Uri[] result = null;
            if (resultCode == RESULT_OK && data != null) {
                ClipData clip = data.getClipData();
                if (clip != null && clip.getItemCount() > 0) {
                    result = new Uri[clip.getItemCount()];
                    for (int i = 0; i < result.length; i++) {
                        result[i] = clip.getItemAt(i).getUri();
                    }
                } else if (data.getData() != null) {
                    result = new Uri[] { data.getData() };
                }
            }
            final ValueCallback<Uri[]> cb = pickCallback;
            pickCallback = null;
            if (cb != null) {
                shrinkPicked(result, cb, null);   // große Bilder verkleinert Android vorher, siehe dort
            }
        } else if (requestCode == REQ_CAPTURE) {
            Uri[] result = null;
            if (resultCode == RESULT_OK && captureUri != null) {
                result = new Uri[] { captureUri };
            }
            captureUri = null;
            // Das Foto liegt nur kurz im Cache der App: Android verkleinert es, löscht das Original gleich danach, und
            // Chiffre liest das kleine Bild sofort ein. Spätestens nach zwei Minuten wird genau dieses Foto gelöscht
            // (nicht die Dateien eines späteren Imports).
            final String name = captureName;
            captureName = null;
            final ValueCallback<Uri[]> cb = pickCallback;
            pickCallback = null;
            if (cb != null) {
                shrinkPicked(result, cb, name);
            }
            if (name != null) {
                clipHandler.postDelayed(() -> CaptureProvider.cleanImport(MainActivity.this, name), 120_000L);
            }
        } else if (requestCode == REQ_PDF) {
            final ValueCallback<Uri[]> cb = pickCallback;
            pickCallback = null;
            if (resultCode != RESULT_OK || data == null || data.getData() == null) {
                if (cb != null) {
                    cb.onReceiveValue(null);
                }
                return;
            }
            renderPdf(data.getData(), cb);
        }
    }

    /**
     * Ausgewählte Bilder (Galerie) und Kamerafotos (seit 1.45.88): Android verkleinert große Bilder selbst, bevor die
     * Web-App sie bekommt, so wie bei geteilten Bildern (höchstens 2560 Pixel an der langen Seite, gedreht nach der
     * Kamera-Angabe, als JPEG ohne Metadaten). Die Web-App muss so kein Foto mit 30 MB mehr lesen und dekodieren.
     * Kleine Bilder in Formaten, die die Web-App selbst liest, bleiben unverändert. Klappt das Verkleinern nicht (zu groß,
     * kein Bild, Zeitlimit), bekommt die Web-App das Original wie bisher und meldet den Fehler selbst. Die kleinen Bilder
     * liegen wie Fotos im Cache der App: die Web-App löscht sie nach dem Einlesen, Sperren löscht alle, spätestens nach
     * zwei Minuten sind sie weg. Ein verkleinertes Kamerafoto (captureFile) wird sofort gelöscht.
     */
    private void shrinkPicked(final Uri[] src, final ValueCallback<Uri[]> cb, final String captureFile) {
        if (src == null || src.length == 0) {
            cb.onReceiveValue(src);
            return;
        }
        final long importId = CaptureProvider.nextId();
        final String prefix = "foto-" + importId + "-";
        final ShareLimits.Job job = new ShareLimits.Job();
        pickJobs.add(job);
        new Thread(() -> {
            final Uri[] out = src.clone();
            boolean shrunkCapture = false;
            try {
                CaptureProvider.cleanStale(MainActivity.this);   // nur alte Reste, nie einen laufenden Import
                for (int i = 0; i < out.length && i < PICK_SHRINK_MAX && !job.cancelled(); i++) {
                    try {
                        byte[] jpeg = imageToJpeg(src[i], job, new ShareLimits.Budget(ShareLimits.MAX_SRC_BYTES), true);
                        if (jpeg == null || job.cancelled()) {
                            continue;   // klein genug (oder abgebrochen): das Original wie bisher
                        }
                        File f = CaptureProvider.pickFile(MainActivity.this, importId, i);
                        try (FileOutputStream fo = new FileOutputStream(f)) {
                            fo.write(jpeg);
                        } catch (IOException e) {
                            f.delete();
                            throw e;
                        }
                        out[i] = CaptureProvider.uriFor(MainActivity.this, f);
                        if (captureFile != null && i == 0) {
                            shrunkCapture = true;
                        }
                    } catch (Exception | OutOfMemoryError e) {
                        // dieses Bild bekommt die Web-App unverändert und meldet selbst "zu groß" oder "nicht lesbar"
                    }
                }
            } finally {
                pickJobs.remove(job);
                if (shrunkCapture) {
                    CaptureProvider.deleteNames(MainActivity.this, new String[] { captureFile });   // Originalfoto sofort weg
                }
            }
            runOnUiThread(() -> {
                if (job.cancelled() || web == null) {
                    CaptureProvider.cleanImport(MainActivity.this, prefix);   // App beendet: nichts mehr ausliefern
                    return;
                }
                cb.onReceiveValue(out);
                clipHandler.postDelayed(() -> CaptureProvider.cleanImport(MainActivity.this, prefix), 120_000L);
            });
        }, "chiffre-pick").start();
    }

    /**
     * Wandelt eine PDF in Bilder um, eine JPEG-Datei je Seite im Cache der App (wie ein Kamerafoto), und gibt sie
     * der Web-App wie ausgewählte Bilder. Die PDF selbst wird nicht kopiert. Die Bilder liest Chiffre sofort ein,
     * verschlüsselt sie und löscht die Dateien (clearCaptures), spätestens nach zwei Minuten werden sie hier gelöscht.
     */
    /** Grenze einer PDF überschritten (Größe oder Seitenzahl): wird als eigener Fehler gemeldet. */
    private static final class PdfLimit extends IOException {
        PdfLimit(String what) {
            super(what);
        }
    }

    private void renderPdf(final Uri src, final ValueCallback<Uri[]> cb) {
        // höchstens zwei PDF-Vorgänge (Anhängen und Teilen zusammen); ein Faden, der nach dem Aufgeben noch in Androids
        // Renderer hängt, belegt seinen Platz weiter, bis er wirklich endet
        if (!pdfSlots.tryTake()) {
            if (cb != null) {
                cb.onReceiveValue(null);
            }
            if (web != null) {
                web.evaluateJavascript("window.chiffrePdf && window.chiffrePdf('pdfbusy', 0, " + PDF_MAX_PAGES + ", "
                        + (PDF_MAX_BYTES / (1024 * 1024)) + ", " + (ShareLimits.MAX_TOTAL_BYTES / (1024 * 1024)) + ");", null);
            }
            return;
        }
        final long importId = CaptureProvider.nextId();
        final String prefix = "pdf-" + importId + "-";
        final ShareLimits.Job job = new ShareLimits.Job();
        final Object files = new Object();   // Seitenbilder dieses Imports: Schreiben und Aufräumen nie gleichzeitig
        pdfJobs.add(job);
        ShareLimits.Job before = pdfJob;
        if (before != null) {
            before.cancel();
        }
        pdfJob = job;
        // Hängt der Renderer selbst, gibt Chiffre auf: Auswahl beenden, Fehler melden, Seitenbilder löschen, später
        // Geliefertes verwerfen
        final AtomicBoolean answered = new AtomicBoolean(false);
        final Runnable giveUp = () -> {
            if (!answered.compareAndSet(false, true)) {
                return;
            }
            job.cancel();   // zuerst: danach legt der Faden keine Seitenbilder mehr an
            if (pdfJob == job) {
                pdfJob = null;
            }
            new Thread(() -> {
                synchronized (files) {
                    CaptureProvider.cleanImport(MainActivity.this, prefix);
                }
            }).start();
            if (web == null) {
                return;   // App beendet
            }
            if (cb != null) {
                cb.onReceiveValue(null);
            }
            web.evaluateJavascript("window.chiffrePdf && window.chiffrePdf('slow', 0, " + PDF_MAX_PAGES + ", "
                    + (PDF_MAX_BYTES / (1024 * 1024)) + ", " + (ShareLimits.MAX_TOTAL_BYTES / (1024 * 1024)) + ");", null);
        };
        clipHandler.postDelayed(giveUp, ShareLimits.PDF_GIVE_UP_MS);
        new Thread(() -> {
            try {
                renderPdfRun(src, cb, job, importId, prefix, files, answered, giveUp);
            } finally {
                pdfJobs.remove(job);
                pdfSlots.release();   // erst jetzt ist der Platz frei
            }
        }).start();
    }

    /** Der Faden von renderPdf: Seiten rendern, ausliefern oder nach dem Aufgeben verwerfen. */
    private void renderPdfRun(Uri src, ValueCallback<Uri[]> cb, ShareLimits.Job job, long importId, String prefix,
            Object files, AtomicBoolean answered, Runnable giveUp) {
        Uri[] out = null;
        String err = "";
        int total = 0;
        try (ParcelFileDescriptor pfd = openForJob(src, job)) {
            if (pfd == null) {
                throw new IOException("keine Datei");
            }
            // wie beim Teilen: Abbruch oder Zeitlimit schließen die Datei, ein hängendes Rendern scheitert dann
            job.attach(pfd, ShareLimits.PDF_TIMEOUT_MS);
            try {
                long size = pfd.getStatSize();
                if (size < 0) {
                    throw new PdfLimit("size");   // Größe unbekannt: lieber ablehnen, die Grenze soll immer greifen
                }
                if (size > PDF_MAX_BYTES) {
                    throw new PdfLimit("big");   // zu große Datei: gar nicht erst öffnen
                }
                try (PdfRenderer renderer = new PdfRenderer(pfd)) {
                    total = renderer.getPageCount();
                    if (total < 1) {
                        throw new IOException("leer");
                    }
                    if (total > PDF_MAX_PAGES) {
                        throw new PdfLimit("pages");   // ganz oder gar nicht: keine abgeschnittenen Dokumente
                    }
                    int n = total;
                    CaptureProvider.cleanStale(MainActivity.this);   // nur alte Reste, nie einen laufenden Import
                    long stamp = importId;
                    // dieselbe Grenze wie beim Teilen: alle Seitenbilder zusammen höchstens 40 MB, sonst ganz abgelehnt
                    ShareLimits.Budget budget = new ShareLimits.Budget(ShareLimits.MAX_TOTAL_BYTES);
                    Uri[] pages = new Uri[n];
                    for (int i = 0; i < n; i++) {
                        stillOpen(job, pfd);   // Abbruch oder Zeitlimit: nicht weiter rendern
                        try (PdfRenderer.Page page = renderer.openPage(i)) {
                            Bitmap bm = renderPage(page);
                            try {
                                // Schreiben und Aufräumen nie gleichzeitig: nach dem Aufgeben entsteht keine Datei mehr
                                synchronized (files) {
                                    if (job.cancelled()) {
                                        throw new ShareLimits.Cancelled();
                                    }
                                    File f = CaptureProvider.pdfPageFile(MainActivity.this, stamp, i);
                                    try (FileOutputStream fo = new FileOutputStream(f)) {
                                        if (!bm.compress(Bitmap.CompressFormat.JPEG, 92, fo)) {
                                            throw new IOException("jpeg");
                                        }
                                    }
                                    if (!budget.tryAdd(f.length())) {
                                        throw new PdfLimit("budget");
                                    }
                                    pages[i] = CaptureProvider.uriFor(MainActivity.this, f);
                                }
                            } finally {
                                bm.recycle();
                            }
                        }
                    }
                    stillOpen(job, pfd);   // auch die letzte Seite muss vor dem Zeitlimit fertig sein
                    out = pages;
                }
            } finally {
                job.detach(pfd);
            }
        } catch (PdfLimit e) {
            err = e.getMessage();
            out = null;
        } catch (SecurityException e) {
            err = "locked";   // mit Passwort geschützte PDF
            out = null;
        } catch (IOException | RuntimeException | OutOfMemoryError e) {
            err = "bad";
            out = null;
        }
        final boolean late = !answered.compareAndSet(false, true);   // schon aufgegeben: nichts mehr ausliefern
        if (out == null || late) {
            synchronized (files) {
                CaptureProvider.cleanImport(MainActivity.this, prefix);   // nur die eigenen, halb fertigen Seiten
            }
        }
        if (late) {
            return;
        }
        clipHandler.removeCallbacks(giveUp);
        final Uri[] result = out;
        final String error = err;
        final int pages = total;
        final boolean quiet = job.cancelled();   // abgebrochen (neue PDF gewählt, App beendet): keine Meldung
        if (pdfJob == job) {
            pdfJob = null;
        }
        runOnUiThread(() -> {
            if (cb != null) {
                cb.onReceiveValue(result);
            }
            if (web != null && !quiet) {
                web.evaluateJavascript("window.chiffrePdf && window.chiffrePdf('" + error + "', " + pages + ", "
                        + PDF_MAX_PAGES + ", " + (PDF_MAX_BYTES / (1024 * 1024)) + ", "
                        + (ShareLimits.MAX_TOTAL_BYTES / (1024 * 1024)) + ");", null);
            }
            clipHandler.postDelayed(() -> CaptureProvider.cleanImport(MainActivity.this, prefix), 120_000L);
        });
    }

    /** Speichern unterbrochen: eine leere, gerade angelegte Datei löschen und Bescheid geben. Nie eine Datei mit Inhalt. */
    private void dropEmptySave(final Uri uri) {
        new Thread(() -> {
            long size = -1;
            try (Cursor c = getContentResolver().query(uri, new String[] { OpenableColumns.SIZE }, null, null, null)) {
                if (c != null && c.moveToFirst() && !c.isNull(0)) {
                    size = c.getLong(0);
                }
            } catch (RuntimeException e) {
                size = -1;
            }
            if (size == 0) {
                try {
                    DocumentsContract.deleteDocument(getContentResolver(), uri);
                } catch (Exception e) {
                    // bleibt als leere Datei stehen; die Meldung sagt trotzdem, dass nichts gespeichert wurde
                }
            }
            runOnUiThread(() -> Toast.makeText(this, Lang.of(this).getString(R.string.save_interrupted),
                    Toast.LENGTH_LONG).show());
        }).start();
    }

    private void writeText(final Uri uri, final String text) {
        new Thread(() -> {
            boolean ok = false;
            try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                if (out != null) {
                    out.write(text.getBytes(StandardCharsets.UTF_8));
                    out.flush();
                    ok = true;
                }
            } catch (IOException | RuntimeException e) {
                ok = false;
            }
            final boolean done = ok;
            runOnUiThread(() -> {
                Toast.makeText(this, Lang.of(this).getString(done ? R.string.backup_saved : R.string.backup_failed),
                        Toast.LENGTH_SHORT).show();
                if (done && web != null) {
                    web.evaluateJavascript("window.chiffreSaved && window.chiffreSaved();", null);
                }
            });
        }).start();
    }

    /** Android 12+: Startbildschirm stehen lassen, bis die Seite fertig ist (höchstens 2 s), dann weich ausblenden. */
    private void holdSplashUntilReady(final View root) {
        if (Build.VERSION.SDK_INT < 31) return;
        final long start = SystemClock.elapsedRealtime();
        root.getViewTreeObserver().addOnPreDrawListener(new ViewTreeObserver.OnPreDrawListener() {
            @Override
            public boolean onPreDraw() {
                if (pageReady || SystemClock.elapsedRealtime() - start > SPLASH_MAX_MS) {
                    root.getViewTreeObserver().removeOnPreDrawListener(this);
                    return true;
                }
                root.postDelayed(root::invalidate, 50);
                return false;
            }
        });
        SplashApi.fadeOut(this);
    }

    /** Ausgang des Startbildschirms: das Logo gleitet an die Stelle des Rings und wird dabei kleiner, der Hintergrund blendet aus. */
    @TargetApi(31)
    private static final class SplashApi {
        static void fadeOut(MainActivity a) {
            a.getSplashScreen().setOnExitAnimationListener((SplashScreenView v) -> {
                PathInterpolator ease = new PathInterpolator(0.2f, 0f, 0f, 1f);
                View icon = v.getIconView();
                WebView w = a.web;
                if (icon != null && w != null && a.ringW > 0 && icon.getWidth() > 0) {
                    int[] wl = new int[2], il = new int[2];
                    w.getLocationOnScreen(wl);
                    icon.getLocationOnScreen(il);
                    float tx = wl[0] + (float) (a.ringX * w.getWidth()), ty = wl[1] + (float) (a.ringY * w.getHeight());
                    float cx = il[0] + icon.getWidth() / 2f, cy = il[1] + icon.getHeight() / 2f;
                    // Das Startlogo ist derselbe Ring: Mittellinie 68 von 150 Einheiten der Symbolfläche,
                    // im Sperrbildschirm 68 von 100 Einheiten seines Kastens. So landet es deckungsgleich.
                    float sc = (float) (a.ringW * w.getWidth() * 0.68 / (icon.getWidth() * (68.0 / 150.0)));
                    sc = Math.max(0.2f, Math.min(1.5f, sc));
                    icon.animate().translationX(tx - cx).translationY(ty - cy).scaleX(sc).scaleY(sc)
                            .setDuration(420L).setInterpolator(ease).start();
                    // Erst wenn das Logo auf dem Ring liegt, blendet der Startbildschirm aus: dann ist darunter derselbe Ring
                    v.animate().alpha(0f).setStartDelay(380L).setDuration(220L).setInterpolator(new android.view.animation.LinearInterpolator())
                            .withEndAction(() -> { v.remove(); a.js("window.chiffreSplashDone && window.chiffreSplashDone();"); }).start();
                } else {
                    v.animate().alpha(0f).setDuration(260L).withEndAction(() -> { v.remove(); a.js("window.chiffreSplashDone && window.chiffreSplashDone();"); }).start();
                }
            });
        }
    }

    private void js(String code) {
        if (web != null) web.evaluateJavascript(code, null);
    }

    @TargetApi(33)
    private void updateBack(boolean on) {
        if (Build.VERSION.SDK_INT < 33 || on == backActive) return;
        backActive = on;
        OnBackInvokedDispatcher d = getOnBackInvokedDispatcher();
        if (on) {
            if (backCallback == null) backCallback = Build.VERSION.SDK_INT >= 34 ? BackApi.animated(this) : BackApi.simple(this);
            d.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, (OnBackInvokedCallback) backCallback);
        } else if (backCallback != null) {
            d.unregisterOnBackInvokedCallback((OnBackInvokedCallback) backCallback);
        }
    }

    /** Rückrufe für das Zurückwischen. Ab Android 14 mit Vorschau: die offene Notiz folgt dem Finger, dahinter erscheint die Liste. */
    @TargetApi(33)
    private static final class BackApi {
        static OnBackInvokedCallback simple(MainActivity a) {
            return () -> a.js("window.chiffreBack && window.chiffreBack();");
        }

        @TargetApi(34)
        static OnBackInvokedCallback animated(MainActivity a) {
            return new OnBackAnimationCallback() {
                @Override
                public void onBackStarted(BackEvent e) {
                    a.js("window.chiffreBackStart && window.chiffreBackStart(" + (e.getSwipeEdge() == BackEvent.EDGE_RIGHT ? 1 : 0) + ");");
                }

                @Override
                public void onBackProgressed(BackEvent e) {
                    a.js("window.chiffreBackProgress && window.chiffreBackProgress(" + e.getProgress() + ");");
                }

                @Override
                public void onBackCancelled() {
                    a.js("window.chiffreBackCancel && window.chiffreBackCancel();");
                }

                @Override
                public void onBackInvoked() {
                    a.js("window.chiffreBackCommit ? window.chiffreBackCommit() : (window.chiffreBack && window.chiffreBack());");
                }
            };
        }
    }

    /**
     * Zurück bis Android 12: schließt zuerst Menüs und Notizen in der Web-App, sonst verhält sich die App wie üblich.
     * Ab Android 13 läuft Zurück über OnBackInvokedCallback (updateBack), dort ruft Android diese Methode nicht auf.
     */
    @SuppressLint("GestureBackNavigation")
    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        if (web == null) {
            super.onBackPressed();
            return;
        }
        web.evaluateJavascript("window.chiffreBack ? window.chiffreBack() : false", value -> {
            if (!"true".equals(value)) {
                MainActivity.super.onBackPressed();
            }
        });
    }

    @Override
    protected void onResume() {
        super.onResume();
        resumed = true;
        if (shadeFromPause) {   // nur kurz pausiert (etwas lag darüber), Chiffre war nie weg: Abdeckung gleich wieder weg
            shadeFromPause = false;
            liftShade();
        }
        if (bioAutoPending && hasWindowFocus()) {
            scheduleBioAuto();
        }
    }

    @Override
    protected void onPause() {
        resumed = false;
        // Abdeckung schon hier, solange Chiffre noch sichtbar ist (seit 1.47.0): Nur so wird sie noch gezeichnet und ist das letzte
        // Bild, das Android aufhebt. Erst in onStop war das Fenster schon unsichtbar; beim Zurückkehren über das App-Symbol zeigte
        // die Öffnen-Animation dann gelegentlich das alte Bild (die offene Notiz), bevor der Sperrbildschirm kam.
        showShade();
        shadeFromPause = true;
        super.onPause();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        // Erst jetzt ist Chiffre wirklich vorne: eine wartende automatische Fingerabdruck-Abfrage darf starten
        if (hasFocus && resumed && bioAutoPending) {
            scheduleBioAuto();
        }
    }

    @Override
    protected void onStop() {
        super.onStop();
        stoppedAt = SystemClock.elapsedRealtime();
        showShade();
        shadeFromPause = false;   // wirklich verlassen: onStart entscheidet (sperren, dann Abdeckung weg)
        // Chiffre ist nicht mehr zu sehen: eine offene Fingerabdruck-Abfrage beenden und nichts als "läuft" stehen
        // lassen. Eine geplante automatische Abfrage wartet auf die Rückkehr.
        if (bioAutoScheduled) {
            bioHandler.removeCallbacks(bioAutoRun);
            bioAutoScheduled = false;
        }
        if (bioGate.busy()) {
            bioLog("app verlassen: abfrage beendet");
        }
        // Seit 1.47.0: Beim Zurückkehren fragt Chiffre von selbst nach dem Fingerabdruck, auch wenn die Abfrage beim Verlassen
        // schon offen war (Android beendet sie dann, oft schon vor onStop, als hättest du sie selbst abgebrochen; bis 1.46
        // musste man danach auf „Fingerabdruck“ tippen). Ob wirklich gefragt wird, entscheidet die Seite (chiffreBioWanted:
        // noch gesperrt, Fingerabdruck an, kein Code offen); ist Chiffre entsperrt, passiert nichts.
        bioAutoPending = true;
        Biometrics.cancelActive();
        bioGate.reset();
    }

    @Override
    protected void onStart() {
        super.onStart();
        if (stoppedAt != 0L && web != null && !skipLockOnce
                && SystemClock.elapsedRealtime() - stoppedAt >= lockDelaySeconds() * 1000L) {
            web.evaluateJavascript("window.chiffreLock && window.chiffreLock();", v -> liftShade());
        } else {
            liftShade();
        }
        skipLockOnce = false;
        stoppedAt = 0L;
    }

    private void showShade() {
        if (shade == null) {
            return;
        }
        shadeSeq++;
        shadeHandler.removeCallbacksAndMessages(null);
        int c = nightNow() ? 0xFF121514 : 0xFFF6F8F7;
        android.graphics.drawable.Drawable bg = getWindow().getDecorView().getBackground();
        if (bg instanceof ColorDrawable) {
            c = ((ColorDrawable) bg).getColor() | 0xFF000000;   // die Farbe der Seite, immer deckend
        }
        shade.setBackgroundColor(c);
        shade.setVisibility(View.VISIBLE);
    }

    /**
     * Nimmt die Abdeckung weg, sobald die Seite ihren jetzigen Stand (nach einem fälligen Sperren) wirklich gezeichnet hat.
     * Seit 1.47.0 meldet sich die Seite dafür selbst: nach zwei gezeichneten Bildern ruft sie shadeReady. Erst dann, und nach
     * einem weiteren Bild der Hülle (VisualStateCallback), geht die Fläche weg. Nur "bereit zum Zeichnen" reichte nicht: Für
     * einen Augenblick war noch das alte Bild (die offene Notiz) zu sehen. Spätestens nach 1,5 Sekunden geht sie trotzdem weg.
     */
    private void liftShade() {
        if (shade == null || shade.getVisibility() != View.VISIBLE) {
            return;
        }
        final long seq = ++shadeSeq;
        shadeHandler.removeCallbacksAndMessages(null);
        shadeHandler.postDelayed(() -> shadeOff(seq), 1500);
        web.evaluateJavascript("requestAnimationFrame(() => requestAnimationFrame(() => { try { window.ChiffreNative.shadeReady(" + seq
                + "); } catch (e) {} }));", null);
    }

    private void shadeOff(long seq) {
        if (seq == shadeSeq && shade != null) {
            shade.setVisibility(View.GONE);
        }
    }

    /** Die Seite hat zweimal gezeichnet: noch ein Bild der Hülle abwarten, dann die Abdeckung wegnehmen. */
    private void shadeReadyUi(long seq) {
        if (seq != shadeSeq || shade == null || shade.getVisibility() != View.VISIBLE) {
            return;
        }
        web.postVisualStateCallback(seq, new WebView.VisualStateCallback() {
            @Override
            public void onComplete(long requestId) {
                shadeHandler.post(() -> shadeOff(requestId));
            }
        });
    }

    @Override
    protected void onDestroy() {
        // laufende Importe abbrechen: offene fremde Dateien werden geschlossen, Ergebnisse danach verworfen
        synchronized (shareLock) {
            if (shareJob != null) {
                shareJob.cancel();
            }
        }
        // alle PDF-Vorgänge, auch aufgegebene, die noch in Androids Renderer hängen
        synchronized (pdfJobs) {
            for (ShareLimits.Job pj : pdfJobs) {
                pj.cancel();
            }
        }
        synchronized (pickJobs) {   // ebenso Bilder, die gerade verkleinert werden
            for (ShareLimits.Job pj : pickJobs) {
                pj.cancel();
            }
        }
        bioHandler.removeCallbacksAndMessages(null);
        if (Biometrics.log == bioStepLog) {
            Biometrics.log = null;
        }
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
