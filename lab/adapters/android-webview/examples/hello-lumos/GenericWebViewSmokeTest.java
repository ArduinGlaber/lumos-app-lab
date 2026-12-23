package org.lumos.generated;

import android.webkit.WebView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.json.JSONArray;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public final class GenericWebViewSmokeTest {
    private String evaluate(ActivityScenario<MainActivity> scenario, String script)
            throws Exception {
        AtomicReference<String> result = new AtomicReference<>();
        CountDownLatch latch = new CountDownLatch(1);
        scenario.onActivity(activity -> {
            WebView view = activity.findViewById(R.id.lumos_webview);
            assertNotNull("MainActivity must host a WebView", view);
            view.evaluateJavascript(script, value -> {
                result.set(value);
                latch.countDown();
            });
        });
        assertTrue("WebView JavaScript callback timed out", latch.await(5, TimeUnit.SECONDS));
        String encoded = result.get();
        if (encoded == null || "null".equals(encoded)) return null;
        return new JSONArray("[" + encoded + "]").getString(0);
    }

    @Test public void independentFrontendLoadsAndCallsItsOwnApi() throws Exception {
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            String result = null;
            for (int attempt = 0; attempt < 20; attempt++) {
                result = evaluate(scenario,
                        "(function(){"
                        + "if(window.__lumosSmokeResult)return window.__lumosSmokeResult;"
                        + "if(!window.__lumosSmokeStarted && window.lumosSmokeApi && window.__lumosAuthReady===true){"
                        + "window.__lumosSmokeStarted=true;"
                        + "window.lumosSmokeApi('/api/health').then(function(health){"
                        + "window.__lumosSmokeResult=JSON.stringify({title:document.title,"
                        + "heading:document.querySelector('h1')?.textContent,health:health});"
                        + "}).catch(function(error){window.__lumosSmokeResult=JSON.stringify({error:String(error)});});"
                        + "}"
                        + "return 'waiting';})()");
                if (result != null && result.startsWith("{")) break;
                Thread.sleep(250);
            }
            assertNotNull("Generic app page or API did not become ready", result);
            assertTrue(result, result.contains("Hello Lumos"));
            assertTrue(result, result.contains("Hello, Lumos."));
            assertTrue(result, result.contains("hello-lumos"));
            assertTrue(result, result.contains("Independent app host is running"));
        }
    }
}
