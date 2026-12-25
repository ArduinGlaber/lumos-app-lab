package org.lumos.generated;

import android.webkit.WebView;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.Until;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import java.lang.reflect.Field;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.io.File;
import java.nio.file.Files;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

/** Verifies Activity recreation cannot let a stale owner stop the new Python session. */
@RunWith(AndroidJUnit4.class)
public final class ActivityLifecycleAndTouchTest {
    private String tokenOf(MainActivity activity) throws Exception {
        Field field = MainActivity.class.getDeclaredField("apiToken");
        field.setAccessible(true);
        return (String) field.get(activity);
    }

    private String evaluate(ActivityScenario<MainActivity> scenario, String script)
            throws Exception {
        CountDownLatch completed = new CountDownLatch(1);
        AtomicReference<String> result = new AtomicReference<>();
        scenario.onActivity(activity -> {
            WebView view = activity.findViewById(R.id.lumos_webview);
            assertNotNull("Activity must expose its WebView", view);
            view.evaluateJavascript(script, value -> {
                result.set(value);
                completed.countDown();
            });
        });
        assertTrue("WebView JavaScript evaluation timed out",
                completed.await(10, TimeUnit.SECONDS));
        return result.get();
    }

    private void waitFor(ActivityScenario<MainActivity> scenario, String condition)
            throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(30);
        String last = "false";
        while (System.nanoTime() < deadline) {
            last = evaluate(scenario, "Boolean(" + condition + ")");
            if ("true".equals(last)) return;
            Thread.sleep(200);
        }
        throw new AssertionError("Timed out waiting for " + condition + "; last=" + last);
    }

    @Test
    public void recreatedActivityRejectsStaleServerShutdown() throws Exception {
        try (ActivityScenario<MainActivity> scenario =
                     ActivityScenario.launch(MainActivity.class)) {
            waitFor(scenario, "window.__lumosAuthReady === true");

            AtomicReference<String> oldToken = new AtomicReference<>();
            scenario.onActivity(activity -> {
                try {
                    oldToken.set(tokenOf(activity));
                } catch (Exception error) {
                    throw new AssertionError(error);
                }
            });
            assertNotNull(oldToken.get());

            scenario.recreate();
            waitFor(scenario, "window.__lumosAuthReady === true");

            AtomicReference<String> newToken = new AtomicReference<>();
            scenario.onActivity(activity -> {
                try {
                    newToken.set(tokenOf(activity));
                } catch (Exception error) {
                    throw new AssertionError(error);
                }
            });
            assertNotNull(newToken.get());
            assertNotEquals("Recreation must create a fresh Activity session",
                    oldToken.get(), newToken.get());

            PyObject server = Python.getInstance().getModule("server");
            String staleStopResult = server.callAttr("stop_server", oldToken.get()).toString();
            assertEquals("False", staleStopResult);

            // The replacement Activity must still complete an authenticated API request.
            waitFor(scenario, "window.__lumosAuthReady === true");
            evaluate(scenario, "api('/api/notes').then(rows=>{window.__staleProbe=Array.isArray(rows)}).catch(()=>{window.__staleProbe=false})");
            waitFor(scenario, "window.__staleProbe !== undefined");
            assertEquals("The replacement session must still authorize API reads", "true",
                    evaluate(scenario, "window.__staleProbe === true"));
        }
    }

    private void recoverTransientLauncherAnr(UiDevice device) throws Exception {
        // The hosted Pixel AVD can occasionally surface a launcher ANR overlay while
        // the app under test remains healthy. Recover only this explicit system dialog;
        // never treat an app crash or an arbitrary dialog as a passing UI interaction.
        if (device.wait(Until.hasObject(
                androidx.test.uiautomator.By.text("Pixel Launcher isn't responding")), 500)) {
            androidx.test.uiautomator.UiObject2 waitButton = device.wait(
                    Until.findObject(androidx.test.uiautomator.By.res("android", "aerr_wait")),
                    2_000);
            assertNotNull("Launcher ANR dialog must expose its Wait action", waitButton);
            waitButton.click();
            assertTrue("Launcher ANR dialog should dismiss after choosing Wait",
                    device.wait(Until.gone(
                            androidx.test.uiautomator.By.text("Pixel Launcher isn't responding")),
                            10_000));
            // Reuse the Activity owned by ActivityScenario instead of creating a
            // second standard-mode instance that the scenario cannot observe.
            device.executeShellCommand(
                    "am start --activity-clear-top --activity-single-top -n org.lumos.generated/.MainActivity");
            assertTrue("Field Notes must return to foreground after launcher recovery",
                    device.wait(Until.hasObject(
                            androidx.test.uiautomator.By.pkg("org.lumos.generated")), 10_000));
        }
    }

    @Test
    public void saveAndDeleteButtonsRespondToRealDeviceTaps() throws Exception {
        try (ActivityScenario<MainActivity> scenario =
                     ActivityScenario.launch(MainActivity.class)) {
            waitFor(scenario, "window.__lumosAuthReady === true");
            UiDevice device = UiDevice.getInstance(
                    InstrumentationRegistry.getInstrumentation());
            // Recovery may relaunch MainActivity. Complete it before seeding the form,
            // otherwise the relaunch discards the values prepared for the real tap.
            recoverTransientLauncherAnr(device);
            waitFor(scenario, "window.__lumosAuthReady === true");
            evaluate(scenario, "(function(){"
                    + "document.querySelector('#title').value='UI Automator tap';"
                    + "document.querySelector('#body').value='Saved with a device tap';"
                    + "return true;})()");

            // Resolve by semantic control class and exact accessible name, never text alone.
            try {
                AndroidAccessibilityTestSupport.tapUniqueButton(device, "Save note", 10_000);
            } catch (AssertionError error) {
                File hierarchy = new File(
                        InstrumentationRegistry.getInstrumentation()
                                .getTargetContext().getFilesDir(),
                        "lumos-window-hierarchy.xml");
                device.dumpWindowHierarchy(hierarchy);
                String dump = new String(Files.readAllBytes(hierarchy.toPath()));
                android.util.Log.e("LumosUiHierarchy", dump);
                throw new AssertionError(
                        "Save control not uniquely exposed to Android accessibility. "
                                + "Hierarchy: " + dump, error);
            }
            waitFor(scenario,
                    "document.querySelector('#notes').innerText.includes('UI Automator tap')");

            // The saved note is below the initial viewport. Scroll the actual WebView
            // accessibility tree until its Delete control is visible, then tap it.
            boolean deleteVisible = false;
            for (int attempt = 0; attempt < 6 && !deleteVisible; attempt++) {
                deleteVisible = device.wait(Until.hasObject(AndroidAccessibilityTestSupport.button("Delete")), 1_000);
                if (!deleteVisible) {
                    device.swipe(device.getDisplayWidth() / 2,
                            device.getDisplayHeight() * 3 / 4,
                            device.getDisplayWidth() / 2,
                            device.getDisplayHeight() / 4, 12);
                }
            }
            assertTrue("Delete must be exposed to Android accessibility after scrolling",
                    deleteVisible);
            AndroidAccessibilityTestSupport.tapUniqueButton(device, "Delete", 1_000);
            waitFor(scenario,
                    "document.querySelector('#notes [data-del]') === null"
                    + " && document.querySelector('#empty').hidden === false");
        }
    }
}
