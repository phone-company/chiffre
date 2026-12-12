package app.chiffre;

import android.content.Context;
import android.util.AttributeSet;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.webkit.WebView;

/**
 * WebView für Chiffre: sagt der Tastatur bei jedem Textfeld, dass sie hier nichts lernen soll (wie im Inkognito-Modus
 * eines Browsers). Wörter aus Notizen landen so nicht im Wörterbuch der Tastatur und tauchen später nicht als
 * Vorschlag in anderen Apps auf. Vorschläge und Autokorrektur funktionieren weiter.
 *
 * Die Tastatur befolgt das freiwillig (Gboard, die AOSP-Tastatur und die meisten anderen halten sich daran).
 * Manche Tastaturen zeigen dabei ein Inkognito-Symbol oder ein dunkleres Aussehen. Passwortfelder lernen Tastaturen
 * ohnehin nicht.
 */
final class PrivateWebView extends WebView {

    PrivateWebView(Context context) {
        super(context);
    }

    PrivateWebView(Context context, AttributeSet attrs) {
        super(context, attrs);
    }

    @Override
    public InputConnection onCreateInputConnection(EditorInfo outAttrs) {
        InputConnection ic = super.onCreateInputConnection(outAttrs);
        outAttrs.imeOptions |= EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING;
        return ic;
    }
}
