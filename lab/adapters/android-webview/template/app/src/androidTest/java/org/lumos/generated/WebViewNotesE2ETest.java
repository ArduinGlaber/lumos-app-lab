package org.lumos.generated;

import android.webkit.WebView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

/**
 * Exercises the real bundled WebView frontend, its authenticated fetch client,
 * the loopback Python API and SQLite persistence on an Android emulator.
 */
@RunWith(AndroidJUnit4.class)
public final class WebViewNotesE2ETest {
    private ActivityScenario<MainActivity> scenario;

    @Before
    public void launchActivity() {
        scenario = ActivityScenario.launch(MainActivity.class);
    }

    @After
    public void closeActivity() {
        if (scenario != null) {
            scenario.close();
        }
    }

    private String evaluate(String script) throws Exception {
        CountDownLatch completed = new CountDownLatch(1);
        AtomicReference<String> result = new AtomicReference<>();
        scenario.onActivity(activity -> {
            WebView view = activity.findViewById(R.id.lumos_webview);
            assertNotNull("MainActivity must expose its WebView", view);
            view.evaluateJavascript(script, value -> {
                result.set(value);
                completed.countDown();
            });
        });
        assertTrue("WebView JavaScript evaluation timed out",
                completed.await(10, TimeUnit.SECONDS));
        return result.get();
    }

    private void waitFor(String condition) throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(30);
        String last = "false";
        while (System.nanoTime() < deadline) {
            last = evaluate("Boolean(" + condition + ")");
            if ("true".equals(last)) {
                return;
            }
            Thread.sleep(200);
        }
        fail("Timed out waiting for WebView condition: " + condition + " (last=" + last + ")");
    }

    private void submitNote(String title, String body) throws Exception {
        String script = "(function(){"
                + "document.querySelector('#title').value=" + org.json.JSONObject.quote(title) + ";"
                + "document.querySelector('#body').value=" + org.json.JSONObject.quote(body) + ";"
                + "document.querySelector('#form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));"
                + "return true;})()";
        assertEquals("true", evaluate(script));
    }

    @Test
    public void createSearchUpdateDeleteThroughAuthenticatedWebView() throws Exception {
        waitFor("window.__lumosAuthReady === true");

        submitNote("Lumos E2E", "Created through the Android WebView");
        waitFor("document.querySelectorAll('#notes [data-edit]').length === 1");

        submitNote("Unrelated note", "Must be filtered from the search");
        waitFor("document.querySelectorAll('#notes [data-edit]').length === 2");

        assertEquals("true", evaluate("(function(){"
                + "const search=document.querySelector('#search');"
                + "search.value='Lumos';"
                + "search.dispatchEvent(new Event('input',{bubbles:true}));"
                + "return true;})()"));
        waitFor("document.querySelectorAll('#notes [data-edit]').length === 1"
                + " && document.querySelector('#notes').innerText.includes('Lumos E2E')");

        assertEquals("true", evaluate("document.querySelector('[data-edit]').click(), true"));
        waitFor("document.querySelector('#title').value === 'Lumos E2E'");

        submitNote("Updated Lumos E2E", "Updated through authenticated WebView JavaScript");
        waitFor("document.querySelector('#notes').innerText.includes('Updated Lumos E2E')");

        assertEquals("true", evaluate("document.querySelector('[data-del]').click(), true"));
        waitFor("document.querySelector('#empty').hidden === false");

        assertEquals("true", evaluate("(function(){"
                + "const search=document.querySelector('#search');"
                + "search.value='';"
                + "search.dispatchEvent(new Event('input',{bubbles:true}));"
                + "return true;})()"));
        waitFor("document.querySelectorAll('#notes [data-edit]').length === 1"
                + " && document.querySelector('#notes').innerText.includes('Unrelated note')");

        assertEquals("true", evaluate("document.querySelector('[data-del]').click(), true"));
        waitFor("document.querySelector('#empty').hidden === false"
                + " && document.querySelectorAll('#notes [data-edit]').length === 0");
    }
}
