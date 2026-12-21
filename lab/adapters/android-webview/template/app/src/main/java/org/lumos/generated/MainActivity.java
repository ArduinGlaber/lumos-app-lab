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

public final class MainActivity extends Activity {
    private WebView webView;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        TextView loading = new TextView(this);
        loading.setText("Starting Python…");
        loading.setPadding(32, 32, 32, 32);
        setContentView(loading);
        try {
            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            PyObject server = Python.getInstance().getModule("server");
            String url = server.callAttr("start_server", getFilesDir().getAbsolutePath()).toString();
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
