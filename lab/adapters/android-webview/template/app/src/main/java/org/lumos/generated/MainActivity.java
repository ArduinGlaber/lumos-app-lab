package org.lumos.generated;

import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.WebResourceRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.TextView;
import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import org.json.JSONObject;
import java.security.SecureRandom;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

public final class MainActivity extends Activity {
    private WebView webView;
    private String apiToken;

    private static String createSessionToken() {
        byte[] bytes = new byte[32];
        new SecureRandom().nextBytes(bytes);
        char[] hex = "0123456789abcdef".toCharArray();
        char[] encoded = new char[bytes.length * 2];
        for (int i = 0; i < bytes.length; i++) {
            int value = bytes[i] & 0xff;
            encoded[i * 2] = hex[value >>> 4];
            encoded[i * 2 + 1] = hex[value & 0x0f];
        }
        return new String(encoded);
    }

    private boolean isTrustedLocalUrl(String value) {
        Uri uri = Uri.parse(value);
        return "http".equals(uri.getScheme())
                && "127.0.0.1".equals(uri.getHost())
                && uri.getPort() == 8765;
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        TextView loading = new TextView(this);
        loading.setText("Starting Python…");
        loading.setPadding(32, 32, 32, 32);
        setContentView(loading);
        try {
            apiToken = createSessionToken();
            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            PyObject server = Python.getInstance().getModule("server");
            String url = server.callAttr(
                    "start_server", getFilesDir().getAbsolutePath(), apiToken
            ).toString();

            // Debug-only private file for the emulator smoke-test harness; never persist release tokens.
            if (BuildConfig.DEBUG) {
                try (FileOutputStream output = openFileOutput("lumos-debug-token", MODE_PRIVATE)) {
                    output.write(apiToken.getBytes(StandardCharsets.UTF_8));
                }
            } else {
                deleteFile("lumos-debug-token");
            }

            webView = new WebView(this);
            webView.setId(R.id.lumos_webview);
            webView.getSettings().setJavaScriptEnabled(true);
            webView.getSettings().setDomStorageEnabled(true);
            webView.getSettings().setAllowFileAccess(false);
            webView.getSettings().setAllowContentAccess(false);
            webView.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(
                        WebView view, WebResourceRequest request) {
                    return !isTrustedLocalUrl(request.getUrl().toString());
                }

                @Override public void onPageFinished(WebView view, String pageUrl) {
                    if (isTrustedLocalUrl(pageUrl) && apiToken != null) {
                        String script = "window.dispatchEvent(new CustomEvent("
                                + "'lumos-auth-token',{detail:"
                                + JSONObject.quote(apiToken) + "}));";
                        view.evaluateJavascript(script, null);
                    }
                }
            });
            webView.setWebChromeClient(new WebChromeClient());
            setContentView(webView);
            webView.loadUrl(url);
        } catch (Exception error) {
            TextView failure = new TextView(this);
            failure.setText("Could not start the application: " + error.getMessage());
            failure.setPadding(32, 32, 32, 32);
            setContentView(failure);
        }
    }

    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if (webView != null) webView.destroy();
        super.onDestroy();
    }
}
