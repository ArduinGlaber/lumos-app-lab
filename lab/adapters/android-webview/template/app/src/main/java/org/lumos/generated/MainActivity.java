package org.lumos.generated;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.WebResourceRequest;
import android.webkit.WebChromeClient;
import android.webkit.ValueCallback;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.TextView;
import android.view.ViewGroup;
import androidx.core.content.FileProvider;
import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import org.json.JSONObject;
import java.security.SecureRandom;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

public final class MainActivity extends Activity {
    private WebView webView;
    private String apiToken;
    private ValueCallback<Uri[]> pendingFileChooser;
    private static final int PHOTO_PICKER_REQUEST = 4107;
    private static final int CAMERA_CAPTURE_REQUEST = 4108;
    private Uri pendingCameraUri;
    private File pendingCameraFile;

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
            // WebView needs content:// access to read URIs returned by the native photo picker.
            webView.getSettings().setAllowContentAccess(true);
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
            cleanExpiredCameraCaptures();
            webView.setWebChromeClient(new WebChromeClient() {
                @Override public boolean onShowFileChooser(
                        WebView view,
                        ValueCallback<Uri[]> filePathCallback,
                        FileChooserParams fileChooserParams) {
                    android.util.Log.i("LumosFileChooser",
                            "onShowFileChooser captureEnabled=" + fileChooserParams.isCaptureEnabled()
                                    + " acceptTypes=" + java.util.Arrays.toString(fileChooserParams.getAcceptTypes()));
                    if (pendingFileChooser != null) {
                        pendingFileChooser.onReceiveValue(null);
                    }
                    pendingFileChooser = filePathCallback;
                    if (fileChooserParams.isCaptureEnabled()
                            && launchCameraCapture()) {
                        return true;
                    }
                    Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                    picker.addCategory(Intent.CATEGORY_OPENABLE);
                    picker.setType("image/*");
                    picker.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                    picker.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    try {
                        android.content.pm.ResolveInfo handler =
                                getPackageManager().resolveActivity(picker, 0);
                        android.util.Log.i("LumosFileChooser",
                                "Launching document picker handler="
                                        + (handler == null ? "none" : handler.activityInfo.packageName)
                                        + " action=" + picker.getAction() + " type=" + picker.getType());
                        startActivityForResult(picker, PHOTO_PICKER_REQUEST);
                    } catch (Exception error) {
                        pendingFileChooser = null;
                        filePathCallback.onReceiveValue(null);
                        android.util.Log.e("Lumos", "Could not open photo picker", error);
                    }
                    return true;
                }
            });
            setContentView(webView);
            webView.loadUrl(url);
        } catch (Exception error) {
            stopPythonServer();
            deleteFile("lumos-debug-token");
            TextView failure = new TextView(this);
            failure.setText("Could not start the application: " + error.getMessage());
            failure.setPadding(32, 32, 32, 32);
            setContentView(failure);
        }
    }


    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == CAMERA_CAPTURE_REQUEST) {
            ValueCallback<Uri[]> callback = pendingFileChooser;
            pendingFileChooser = null;
            if (callback != null && resultCode == RESULT_OK
                    && pendingCameraUri != null && pendingCameraFile != null
                    && pendingCameraFile.isFile() && pendingCameraFile.length() > 0) {
                callback.onReceiveValue(new Uri[] { pendingCameraUri });
            } else if (callback != null) {
                callback.onReceiveValue(null);
            }
            pendingCameraUri = null;
            pendingCameraFile = null;
            return;
        }
        if (requestCode != PHOTO_PICKER_REQUEST) return;
        android.util.Log.i("LumosFileChooser",
                "Document picker resultCode=" + resultCode + " data=" + (data == null ? "null" : data.getData()));
        ValueCallback<Uri[]> callback = pendingFileChooser;
        pendingFileChooser = null;
        if (callback == null) return;
        if (resultCode != RESULT_OK || data == null) {
            callback.onReceiveValue(null);
            return;
        }
        ClipData clip = data.getClipData();
        if (clip != null && clip.getItemCount() > 0) {
            Uri[] selected = new Uri[clip.getItemCount()];
            for (int i = 0; i < clip.getItemCount(); i++) {
                selected[i] = clip.getItemAt(i).getUri();
            }
            callback.onReceiveValue(selected);
            return;
        }
        Uri selected = data.getData();
        callback.onReceiveValue(selected == null ? null : new Uri[] { selected });
    }

    private boolean launchCameraCapture() {
        Intent camera = new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE);
        PackageManager manager = getPackageManager();
        if (camera.resolveActivity(manager) == null) return false;
        try {
            File directory = new File(getCacheDir(), "camera-captures");
            if (!directory.exists() && !directory.mkdirs()) return false;
            pendingCameraFile = File.createTempFile("lumos-camera-", ".jpg", directory);
            pendingCameraUri = FileProvider.getUriForFile(
                    this, getPackageName() + ".fileprovider", pendingCameraFile);
            camera.putExtra(android.provider.MediaStore.EXTRA_OUTPUT, pendingCameraUri);
            camera.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                    | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            camera.setClipData(ClipData.newUri(getContentResolver(), "Lumos camera output", pendingCameraUri));
            startActivityForResult(camera, CAMERA_CAPTURE_REQUEST);
            return true;
        } catch (Exception error) {
            if (pendingCameraFile != null) pendingCameraFile.delete();
            pendingCameraFile = null;
            pendingCameraUri = null;
            android.util.Log.e("Lumos", "Could not launch camera capture", error);
            return false;
        }
    }

    private void cleanExpiredCameraCaptures() {
        File directory = new File(getCacheDir(), "camera-captures");
        File[] files = directory.listFiles();
        if (files == null) return;
        long cutoff = System.currentTimeMillis() - 24L * 60L * 60L * 1000L;
        for (File file : files) {
            if (file.isFile() && file.lastModified() < cutoff) file.delete();
        }
    }

    private void stopPythonServer() {
        String sessionToken = apiToken;
        apiToken = null;
        if (sessionToken == null || !Python.isStarted()) return;
        try {
            Python.getInstance().getModule("server").callAttr("stop_server", sessionToken);
        } catch (Exception error) {
            android.util.Log.e("Lumos", "Could not stop the embedded Python server", error);
        }
        deleteFile("lumos-debug-token");
    }

    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if (pendingFileChooser != null) {
            pendingFileChooser.onReceiveValue(null);
            pendingFileChooser = null;
        }
        if (pendingCameraFile != null && pendingCameraFile.exists()) {
            pendingCameraFile.delete();
            pendingCameraFile = null;
            pendingCameraUri = null;
        }
        if (webView != null) {
            // Stop and destroy the WebView before shutting down its loopback API.
            // This prevents in-flight page requests from racing server teardown.
            webView.stopLoading();
            // WebView.destroy() must run only after detaching it from its parent.
            // Destroying an attached WebView emits runtime warnings and can destabilize
            // renderer teardown across repeated ActivityScenario launches.
            if (webView.getParent() instanceof ViewGroup) {
                ((ViewGroup) webView.getParent()).removeView(webView);
            }
            webView.destroy();
            webView = null;
        }
        stopPythonServer();
        super.onDestroy();
    }
}
