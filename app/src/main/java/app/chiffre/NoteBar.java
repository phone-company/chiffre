package app.chiffre;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.ImageView;

import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Die untere Leiste im Editor und auf der Schreiben-Seite als Android-Element (seit 1.46.2).
 *
 * Warum: Die Oberfläche ist eine Webseite. Was an deren Unterkante klebt, kann der Tastatur nur mit Verzögerung folgen, weil
 * Android die Seite erst nach der Bewegung über ihre neue Höhe unterrichtet. Diese Leiste dagegen verschiebt die Hülle im selben
 * Bild wie die Tastatur (setRide), wie bei anderen Android-Apps.
 *
 * Die Seite bleibt zuständig für alles, was die Leiste zeigt und tut: Sie beschreibt die Leiste (Lage, Größe und Farben jedes
 * Knopfs, Symbol, Beschriftung) aus ihrer eigenen, weiter vorhandenen Leiste, und ein Tipp hier löst genau den Knopf der Seite aus.
 * So sieht die Leiste aus wie bisher, und an den Funktionen ändert sich nichts. Die Knöpfe nehmen nie den Fokus, damit die
 * Tastatur beim Tippen offen bleibt.
 */
final class NoteBar extends FrameLayout {
    interface Tap { void tap(int index); }

    private static final int MAX_BUTTONS = 12;
    private final Tap onTap;
    private String lastShape = "";
    private float ride = 0, below = 0;
    private final Paint fill = new Paint(), under = new Paint();

    NoteBar(Context c, Tap onTap) {
        super(c);
        this.onTap = onTap;
        setVisibility(GONE);
        setClickable(true);   // Tipps neben die Knöpfe landen nicht in der Seite dahinter
        setFocusable(false);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
        setWillNotDraw(false);
        fill.setColor(Color.TRANSPARENT);
        under.setColor(Color.TRANSPARENT);
    }

    /** Symbol zu einem Schlüssel der Seite (IC in app.js); 0 = unbekannt, dann zeigt die Seite ihre eigene Leiste. */
    static int icon(String key) {
        switch (key) {
            case "plus": return R.drawable.bar_plus;
            case "list": return R.drawable.bar_list;
            case "undo": return R.drawable.bar_undo;
            case "redo": return R.drawable.bar_redo;
            case "more": return R.drawable.bar_more;
            case "eye": return R.drawable.bar_eye;
            case "edit": return R.drawable.bar_edit;
            case "lock": return R.drawable.bar_lock;
            default: return 0;
        }
    }

    /** Prüft eine Beschreibung, ohne etwas zu zeichnen: alle Symbole bekannt, Werte im Rahmen. */
    static boolean usable(JSONObject s) {
        if (!s.optBoolean("on")) return true;
        JSONArray b = s.optJSONArray("b");
        if (b == null || b.length() == 0 || b.length() > MAX_BUTTONS) return false;
        for (int i = 0; i < b.length(); i++) {
            JSONObject o = b.optJSONObject(i);
            if (o == null || icon(o.optString("k")) == 0) return false;
        }
        double h = s.optDouble("h", 0);
        return h > 20 && h < 200;
    }

    private static int argb(String hex, int fallback) {
        try {
            return Color.parseColor(hex);
        } catch (RuntimeException e) {
            return fallback;
        }
    }

    private static float clamp(double v, double lo, double hi) {
        return (float) Math.max(lo, Math.min(hi, v));
    }

    /** Zeigt, versteckt oder aktualisiert die Leiste (auf dem UI-Thread aufrufen). */
    void apply(JSONObject s) {
        if (!s.optBoolean("on") || !usable(s)) {
            setVisibility(GONE);
            return;
        }
        final float d = getResources().getDisplayMetrics().density;
        JSONArray b = s.optJSONArray("b");
        // Aufbau nur neu, wenn sich Zahl oder Art der Knöpfe ändert; sonst nur Farben, Lage und Zustände
        StringBuilder shape = new StringBuilder();
        for (int i = 0; i < b.length(); i++) shape.append(b.optJSONObject(i).optString("k")).append(',');
        boolean rebuild = !shape.toString().equals(lastShape) || getChildCount() != b.length();
        if (rebuild) {
            removeAllViews();
            lastShape = shape.toString();
        }
        setBackgroundColor(argb(s.optString("bg"), Color.TRANSPARENT));
        under.setColor(argb(s.optString("bg"), Color.TRANSPARENT));
        fill.setColor(argb(s.optString("pg"), Color.TRANSPARENT));
        ViewGroupParams.height(this, Math.round(clamp(s.optDouble("h"), 20, 200) * d));
        for (int i = 0; i < b.length(); i++) {
            JSONObject o = b.optJSONObject(i);
            FrameLayout btn;
            ImageView img;
            if (rebuild) {
                btn = new FrameLayout(getContext());
                img = new ImageView(getContext());
                btn.addView(img);
                btn.setFocusable(false);
                btn.setFocusableInTouchMode(false);
                btn.setTag(o.optInt("i", i));
                btn.setOnClickListener(v -> {
                    Object t = v.getTag();
                    if (t instanceof Integer) onTap.tap((Integer) t);
                });
                addView(btn);
            } else {
                btn = (FrameLayout) getChildAt(i);
                img = (ImageView) btn.getChildAt(0);
                btn.setTag(o.optInt("i", i));
            }
            int w = Math.round(clamp(o.optDouble("w"), 1, 200) * d), h = Math.round(clamp(o.optDouble("h"), 1, 200) * d);
            FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(w, h, Gravity.TOP | Gravity.START);
            lp.leftMargin = Math.round(clamp(o.optDouble("x"), -50, 4000) * d);
            lp.topMargin = Math.round(clamp(o.optDouble("y"), -50, 200) * d);
            btn.setLayoutParams(lp);
            int fg = argb(o.optString("fg"), Color.BLACK);
            GradientDrawable shapeBg = new GradientDrawable();
            shapeBg.setShape(GradientDrawable.RECTANGLE);
            shapeBg.setCornerRadius(clamp(o.optDouble("r"), 0, 100) * d);
            shapeBg.setColor(argb(o.optString("bg"), Color.TRANSPARENT));
            GradientDrawable mask = new GradientDrawable();
            mask.setShape(GradientDrawable.RECTANGLE);
            mask.setCornerRadius(clamp(o.optDouble("r"), 0, 100) * d);
            mask.setColor(Color.WHITE);
            int ripple = Color.argb(51, Color.red(fg), Color.green(fg), Color.blue(fg));
            btn.setBackground(new RippleDrawable(ColorStateList.valueOf(ripple), shapeBg, mask));
            btn.setAlpha(clamp(o.optDouble("ba", 1), 0, 1));
            btn.setContentDescription(o.optString("l"));
            btn.setEnabled(o.optBoolean("e", true));
            int sz = Math.round(clamp(o.optDouble("s", 24), 8, 64) * d);
            img.setLayoutParams(new FrameLayout.LayoutParams(sz, sz, Gravity.CENTER));
            img.setImageResource(icon(o.optString("k")));
            img.setImageTintList(ColorStateList.valueOf(fg));
            img.setAlpha(clamp(o.optDouble("ia", 1), 0, 1));
            img.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }
        setVisibility(VISIBLE);
    }

    /**
     * Lage der Leiste, im selben Bild wie die Tastatur: px ist die Verschiebung gegenüber ihrem Platz am unteren Rand der Seite
     * (positiv: tiefer, die Tastatur kommt noch; negativ: höher), extra der Raum unter ihr, den sie in ihrer eigenen Farbe füllt
     * (Vorgriff auf eine Tastatur, die gleich noch wächst).
     */
    void setRide(float px, float extra) {
        setTranslationY(px);
        if (px != ride || extra != below) {
            ride = px;
            below = Math.max(0, extra);
            invalidate();
        }
    }

    /**
     * Geht die Tastatur auf, ist die Seite schon kleiner, während die Leiste noch mit der Tastatur nach oben fährt. Den Streifen
     * zwischen Seite und Leiste füllt die Leiste in der Farbe der Seite (über sich, so weit sie gerade tiefer steht), den Raum
     * unter sich beim Vorgriff in ihrer eigenen Farbe: so ist nirgends eine Kante oder ein fremder Hintergrund zu sehen.
     */
    @Override
    public void draw(Canvas canvas) {
        if (ride > 0 && Color.alpha(fill.getColor()) > 0) canvas.drawRect(0, -ride, getWidth(), 0, fill);
        if (below > 0 && Color.alpha(under.getColor()) > 0) canvas.drawRect(0, getHeight(), getWidth(), getHeight() + below, under);
        super.draw(canvas);
    }

    /** Kleine Hilfe: Höhe setzen, ohne die übrigen Angaben (Ausrichtung unten) zu verlieren. */
    private static final class ViewGroupParams {
        static void height(View v, int h) {
            android.view.ViewGroup.LayoutParams p = v.getLayoutParams();
            if (p != null && p.height != h) {
                p.height = h;
                v.setLayoutParams(p);
            }
        }
    }
}
