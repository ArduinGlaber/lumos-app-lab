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
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

@RunWith(AndroidJUnit4.class)
public final class ForceStopPersistenceVerifyTest {
    private ActivityScenario<MainActivity> scenario;

    @Before
    public void launchActivity() {
        scenario = ActivityScenario.launch(MainActivity.class);
    }

    @After
    public void closeActivity() {
        if (scenario != null) scenario.close();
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
        assertTrue("WebView JavaScript evaluation timed out", completed.await(10, TimeUnit.SECONDS));
        return result.get();
    }

    private void waitFor(String condition) throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(30);
        String last = "false";
        while (System.nanoTime() < deadline) {
            last = evaluate("Boolean(" + condition + ")");
            if ("true".equals(last)) return;
            Thread.sleep(200);
        }
        throw new AssertionError("Timed out waiting for: " + condition + " (last=" + last + ")");
    }

    @Test
    public void noteSurvivesExternalForceStopAndFreshProcess() throws Exception {
        waitFor("window.__lumosAuthReady === true");
        waitFor("document.querySelector('#notes').innerText.includes('Force-stop persistence E2E')");
        assertTrue("Persisted note body must survive process restart",
                "true".equals(evaluate("document.querySelector('#notes').innerText.includes('Stored before the app process is killed')")));
        assertTrue("Persisted note must be removable after restart",
                "true".equals(evaluate("document.querySelector('[data-del]').click(), true")));
        waitFor("!document.querySelector('#notes').innerText.includes('Force-stop persistence E2E')");
    }
}
