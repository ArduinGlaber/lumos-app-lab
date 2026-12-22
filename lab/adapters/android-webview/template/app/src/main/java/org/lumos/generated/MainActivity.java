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
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

public final class MainActivity extends Activity {
    private WebView webView;
    private String apiToken;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        TextView loading = new TextView(this);
        loading.setText("Starting Python…");
        loading.setPadding(32, 32, 32, 32);
        setContentView(loading);
        try {
            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            PyObject server = Python.getInstance().getModule("server");
            PyObject serverInfo = server.callAttr("start_server", getFilesDir().getAbsolutePath());
            String url = serverInfo.get("url").toString();
            apiToken = serverInfo.get("token").toString();

            // Debug-only access for the emulator smoke-test harness. Never persist release tokens.
            if (BuildConfig.DEBUG) {
                try (FileOutputStream output = openFileOutput("lumos-debug-token", MODE_PRIVATE)) {
                    output.write(apiToken.getBytes(StandardCharsets.UTF_8));
                }
            } else {
                deleteFile("lumos-debug-token");
            }

            webView = new WebView(this);
            webView.getSettings().setJavaScriptEnabled(true);
            webView.getSettings().setDomStorageEnabled(true);
            webView.getSettings().setAllowFileAccess(false);
            webView.getSettings().setAllowContentAccess(false);
            webView.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                    Uri uri = request.getUrl();
                    boolean trustedLocalOrigin = "http".equals(uri.getScheme())
                            && "127.0.0.1".equals(uri.getHost()) && uri.getPort() == 8765;
                    return !trustedLocalOrigin;
                }

                @Override public void onPageFinished(WebView view, String pageUrl) {
                    Uri uri = Uri.parse(pageUrl);
                    boolean trustedLocalOrigin = "http".equals(uri.getScheme())
                            && "127.0.0.1".equals(uri.getHost()) && uri.getPort() == 8765;
                    if (trustedLocalOrigin && apiToken != null) {
                        String script = "window.dispatchEvent(new CustomEvent('lumos-auth-token',{detail:"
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
