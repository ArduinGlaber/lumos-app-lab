package org.lumos.generated;

import android.webkit.WebView;
import android.view.accessibility.AccessibilityEvent;
import android.view.View;
import android.content.Intent;
import android.content.pm.ResolveInfo;
import androidx.test.core.app.ActivityScenario;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.Until;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.json.JSONObject;
import org.json.JSONTokener;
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

    private void prepareNativeButton(String selector) throws Exception {
        String quoted = JSONObject.quote(selector);
        assertEquals("true", evaluate("(function(){"
                + "const element=document.querySelector(" + quoted + ");"
                + "if(!element)return false;"
                + "element.scrollIntoView({block:'center',inline:'nearest'});"
                + "element.focus();"
                + "return true;})()"));
        waitFor("(function(){const element=document.querySelector(" + quoted + ");"
                + "if(!element)return false;"
                + "const rect=element.getBoundingClientRect();"
                + "return rect.width>0 && rect.height>0 && rect.bottom>0"
                + " && rect.top<window.innerHeight && document.activeElement===element;})()");
    }

    private void refreshWebViewAccessibilityTree(UiDevice device) throws Exception {
        scenario.onActivity(activity -> {
            WebView view = activity.findViewById(R.id.lumos_webview);
            assertNotNull("MainActivity must expose its WebView", view);
            view.requestLayout();
            view.invalidate();
            view.sendAccessibilityEvent(AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED);
        });
        try { device.waitForIdle(1_000); } catch (Exception ignored) { }
    }

    private void tapNativeButton(UiDevice device, String selector, String accessibleName)
            throws Exception {
        String domState = evaluate("(function(){const element=document.querySelector("
                + JSONObject.quote(selector) + ");if(!element)return 'missing';"
                + "const rect=element.getBoundingClientRect();const style=getComputedStyle(element);"
                + "return JSON.stringify({text:element.textContent,aria:element.getAttribute('aria-label'),"
                + "hidden:element.hidden,display:style.display,visibility:style.visibility,"
                + "opacity:style.opacity,focused:document.activeElement===element,"
                + "rect:{x:rect.x,y:rect.y,width:rect.width,height:rect.height},"
                + "scrollY:window.scrollY,viewport:window.innerHeight,viewportWidth:window.innerWidth});})()");
        AssertionError lastAccessibilityFailure = null;
        // A Chromium renderer restart can leave WebView's native accessibility snapshot
        // temporarily incomplete even after the DOM has recovered. Retry only the
        // accessibility refresh/lookup; activation remains a real UiAutomator tap.
        for (int attempt = 1; attempt <= 4; attempt++) {
            refreshWebViewAccessibilityTree(device);
            try {
                AndroidAccessibilityTestSupport.tapUniqueButton(
                        device, accessibleName, attempt == 1 ? 2_000 : 1_500);
                return;
            } catch (AssertionError error) {
                lastAccessibilityFailure = error;
                if (attempt < 4) {
                    Thread.sleep(750L * attempt);
                }
            }
        }
        // Chromium can expose a visible, focused DOM control while its native
        // accessibility snapshot omits the corresponding node. In that case,
        // derive the tap point from that exact unique DOM element (not a guessed
        // screen coordinate) and translate WebView CSS pixels to screen pixels.
        JSONObject dom = new JSONObject((String) new JSONTokener(domState).nextValue());
        String text = dom.optString("text", "").trim();
        String aria = dom.optString("aria", "").trim();
        assertTrue("DOM control name must match the requested accessible name",
                accessibleName.equals(text) || accessibleName.equals(aria));
        assertTrue("DOM control must be visible and opaque",
                !dom.optBoolean("hidden", true)
                        && "visible".equals(dom.optString("visibility"))
                        && !"none".equals(dom.optString("display"))
                        && Double.parseDouble(dom.optString("opacity", "0")) > 0);
        JSONObject rect = dom.getJSONObject("rect");
        double width = rect.getDouble("width");
        double height = rect.getDouble("height");
        assertTrue("DOM control must have a non-empty visible rectangle",
                width > 0 && height > 0
                        && rect.getDouble("y") + height > 0
                        && rect.getDouble("y") < dom.getDouble("viewport"));
        int[] location = new int[2];
        AtomicReference<Integer> viewWidth = new AtomicReference<>(0);
        AtomicReference<Integer> viewHeight = new AtomicReference<>(0);
        scenario.onActivity(activity -> {
            WebView view = activity.findViewById(R.id.lumos_webview);
            assertNotNull("MainActivity must expose its WebView", view);
            view.getLocationOnScreen(location);
            viewWidth.set(view.getWidth());
            viewHeight.set(view.getHeight());
        });
        // getBoundingClientRect() and window.innerWidth share CSS-pixel coordinates.
        // Map that viewport to the actual measured WebView width instead of multiplying
        // density by getScale(): getScale() can already include viewport/page scaling,
        // which otherwise double-counts it and can produce off-display coordinates.
        double viewportWidth = dom.getDouble("viewportWidth");
        assertTrue("WebView and DOM viewport widths must be positive",
                viewWidth.get() > 0 && viewportWidth > 0);
        double cssToScreen = viewWidth.get() / viewportWidth;
        int x = location[0] + (int) Math.round(
                (rect.getDouble("x") + width / 2.0) * cssToScreen);
        int y = location[1] + (int) Math.round(
                (rect.getDouble("y") + height / 2.0) * cssToScreen);
        int displayWidth = device.getDisplayWidth();
        int displayHeight = device.getDisplayHeight();
        assertTrue("DOM-derived tap point must be inside the WebView",
                x >= location[0] && x < location[0] + viewWidth.get()
                        && y >= location[1] && y < location[1] + viewHeight.get());
        assertTrue("DOM-derived tap point must be inside physical display: point=("
                        + x + "," + y + "), display=(" + displayWidth + "," + displayHeight
                        + "), webViewOrigin=(" + location[0] + "," + location[1]
                        + "), webViewSize=(" + viewWidth.get() + "," + viewHeight.get()
                        + "), cssViewportWidth=" + viewportWidth,
                x >= 0 && x < displayWidth && y >= 0 && y < displayHeight);
        assertTrue("Real tap at the exact DOM control must be dispatched",
                device.click(x, y));
        device.waitForIdle();

    }

    private void submitNote(String title, String body) throws Exception {
        String script = "(function(){"
                + "document.querySelector('#title').value=" + org.json.JSONObject.quote(title) + ";"
                + "document.querySelector('#body').value=" + org.json.JSONObject.quote(body) + ";"
                + "document.querySelector('#form').requestSubmit();"
                + "return true;})()";
        assertEquals("true", evaluate(script));
    }

    @Test
    public void createSearchUpdateDeleteThroughAuthenticatedWebView() throws Exception {
        waitFor("window.__lumosAuthReady === true");

        submitNote("Lumos E2E", "Created through the Android WebView");
        waitFor("document.querySelector('#notes').innerText.includes('Lumos E2E')");

        submitNote("Unrelated note", "Must be filtered from the search");
        waitFor("document.querySelector('#notes').innerText.includes('Lumos E2E')"
                + " && document.querySelector('#notes').innerText.includes('Unrelated note')");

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
        waitFor("!document.querySelector('#notes').innerText.includes('Unrelated note')");
    }


    @Test
    public void controlledValidationErrorDoesNotBreakWebViewOrPythonServer() throws Exception {
        waitFor("window.__lumosAuthReady === true");
        evaluate("(async function(){"
                + "const response=await fetch('/api/notes',{method:'POST',"
                + "headers:{'Content-Type':'application/json','Authorization':'Bearer '+authToken},"
                + "body:JSON.stringify({title:'   ',body:'invalid'})});"
                + "const body=await response.json();"
                + "window.__controlledErrorProbe={status:response.status,error:body.error};"
                + "})()");
        waitFor("window.__controlledErrorProbe !== undefined");
        assertEquals("true", evaluate("window.__controlledErrorProbe.status === 400"
                + " && window.__controlledErrorProbe.error === 'Title is required'"));

        submitNote("After controlled error", "WebView and Python server remain responsive");
        waitFor("document.querySelector('#notes').innerText.includes('After controlled error')");
        evaluate("document.querySelector('[data-del]').click(), true");
        waitFor("!document.querySelector('#notes').innerText.includes('After controlled error')");
    }

    @Test
    public void photoAttachmentsArePrivateReadableAndRemovedWithTheirNote() throws Exception {
        waitFor("window.__lumosAuthReady === true");
        evaluate("(async function(){"
                + "const note=await api('/api/notes',{method:'POST',body:JSON.stringify({title:'Photo attachment E2E',body:'Private image'})});"
                + "const photo=await api('/api/notes/'+note.id+'/photos',{method:'POST',body:JSON.stringify({mime_type:'image/png',data:'iVBORw0KGgp0ZXN0LWltYWdlLXBheWxvYWQ='})});"
                + "await refresh();"
                + "const response=await fetch('/api/photos/'+photo.id,{headers:{Authorization:'Bearer '+authToken}});"
                + "window.__photoAttachmentProbe={noteId:note.id,photoId:photo.id,ok:response.ok,mime:response.headers.get('Content-Type'),listed:document.querySelectorAll('#notes img[data-photo]').length};"
                + "})()");
        waitFor("window.__photoAttachmentProbe !== undefined");
        assertEquals("true", evaluate("window.__photoAttachmentProbe.ok"
                + " && window.__photoAttachmentProbe.mime === 'image/png'"
                + " && window.__photoAttachmentProbe.listed === 1"));
        JSONObject photoProbe = new JSONObject(
                evaluate("window.__photoAttachmentProbe"));
        int noteId = photoProbe.getInt("noteId");
        int photoId = photoProbe.getInt("photoId");

        // Recreating the Activity must not lose locally stored note/photo data.
        scenario.recreate();
        waitFor("window.__lumosAuthReady === true");
        evaluate("(async function(){const rows=await api('/api/notes');"
                + "const note=rows.find(item=>item.id===" + noteId + ");"
                + "window.__photoPersisted=!!note && note.photos.length===1;})()");
        waitFor("window.__photoPersisted === true");

        evaluate("(async function(){"
                + "await api('/api/photos/" + photoId + "',{method:'DELETE'});"
                + "await refresh();"
                + "window.__photoRemovalProbe=document.querySelectorAll('#notes img[data-photo]').length===0;"
                + "const second=await api('/api/notes/" + noteId + "/photos',{method:'POST',body:JSON.stringify({mime_type:'image/png',data:'iVBORw0KGgp0ZXN0LWltYWdlLXBheWxvYWQ='})});"
                + "await api('/api/notes/" + noteId + "',{method:'DELETE'});"
                + "const missing=await fetch('/api/photos/'+second.id,{headers:{Authorization:'Bearer '+authToken}});"
                + "window.__photoCascadeProbe=missing.status===404;"
                + "})()");
        waitFor("window.__photoRemovalProbe === true && window.__photoCascadeProbe === true");
    }

    @Test
    public void cameraCaptureInputIsAvailableToTheFrontend() throws Exception {
        waitFor("window.__lumosAuthReady === true");
        assertEquals("true", evaluate("document.querySelector('#camera-photo').accept === 'image/*'"
                + " && document.querySelector('#camera-photo').getAttribute('capture') === 'environment'"
                + " && document.querySelector('#take-photo').getAttribute('aria-label') === 'Take photo'"));
    }

    @Test
    public void takePhotoLaunchesTheNativeSystemCamera() throws Exception {
        waitFor("window.__lumosAuthReady === true");
        Intent intent = new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE);
        ResolveInfo camera = InstrumentationRegistry.getInstrumentation().getTargetContext()
                .getPackageManager().resolveActivity(intent, 0);
        assertNotNull("The Android test image must provide a camera activity", camera);
        UiDevice device = UiDevice.getInstance(
                InstrumentationRegistry.getInstrumentation());
        // Scroll and focus the actual button so WebView can refresh its native accessibility node.
        // The activation itself remains a real UiAutomator tap.
        prepareNativeButton("#take-photo");
        tapNativeButton(device, "#take-photo", "Take photo");
        assertTrue("Take photo must open the system camera activity",
                device.wait(Until.hasObject(By.pkg(camera.activityInfo.packageName)), 10_000));

        // Capture through the native camera UI, not by fabricating a WebView file input.
        String cameraPackage = camera.activityInfo.packageName;
        androidx.test.uiautomator.UiObject2 shutter = device.wait(
                Until.findObject(By.res(cameraPackage, "shutter_button")), 10_000);
        assertNotNull("The system camera must expose its shutter control", shutter);
        shutter.click();

        // Camera capture intents commonly show a review screen with an explicit Done action.
        androidx.test.uiautomator.UiObject2 done = device.wait(
                Until.findObject(By.res(cameraPackage, "done_button")), 5_000);
        if (done == null) done = device.wait(Until.findObject(By.text("Done")), 3_000);
        if (done == null) done = device.wait(Until.findObject(By.desc("Done")), 3_000);
        assertNotNull("The camera review screen must expose a confirmation action", done);
        done.click();

        waitFor("window.__lumosAuthReady === true"
                + " && document.querySelector('#camera-photo').files.length === 1");
        assertEquals("true", evaluate("document.querySelector('#camera-photo').files[0].size > 0"
                + " && document.querySelector('#camera-photo').files[0].type === 'image/jpeg'"));

        evaluate("(function(){document.querySelector('#title').value='Camera capture E2E';"
                + "document.querySelector('#body').value='Captured by Android system camera';"
                + "document.querySelector('#form').requestSubmit();return true;})()");
        waitFor("document.querySelector('#notes').innerText.includes('Camera capture E2E')");
        waitFor("document.querySelectorAll('#notes [data-photo]').length === 1");
        evaluate("(async function(){const rows=await api('/api/notes');"
                + "const note=rows.find(item=>item.title==='Camera capture E2E');"
                + "const photo=note && note.photos[0];"
                + "const response=photo?await fetch('/api/photos/'+photo.id,{headers:{Authorization:'Bearer '+authToken}}):null;"
                + "window.__cameraCaptureProbe={saved:!!photo,ok:!!response&&response.ok,"
                + "mime:response&&response.headers.get('Content-Type'),size:photo&&photo.size_bytes,"
                + "noteId:note&&note.id};})()");
        waitFor("window.__cameraCaptureProbe !== undefined");
        assertEquals("true", evaluate("window.__cameraCaptureProbe.saved"
                + " && window.__cameraCaptureProbe.ok"
                + " && window.__cameraCaptureProbe.mime === 'image/jpeg'"
                + " && window.__cameraCaptureProbe.size > 0"));
        evaluate("(async function(){await api('/api/notes/'+window.__cameraCaptureProbe.noteId,"
                + "{method:'DELETE'});await refresh();"
                + "window.__cameraCaptureCleanup=!document.querySelector('#notes').innerText"
                + ".includes('Camera capture E2E');})()");
        waitFor("window.__cameraCaptureCleanup === true");
    }

    @Test
    public void webViewPhotoInputOpensNativeAndroidDocumentPicker() throws Exception {
        waitFor("window.__lumosAuthReady === true");
        UiDevice device = UiDevice.getInstance(
                InstrumentationRegistry.getInstrumentation());
        // Resolve the handler on this emulator instead of assuming one DocumentsUI package.
        Intent pickerIntent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        pickerIntent.addCategory(Intent.CATEGORY_OPENABLE);
        pickerIntent.setType("image/*");
        ResolveInfo pickerHandler = InstrumentationRegistry.getInstrumentation()
                .getTargetContext().getPackageManager().resolveActivity(pickerIntent, 0);
        assertNotNull("The emulator must provide a handler for ACTION_OPEN_DOCUMENT image/*",
                pickerHandler);
        String pickerPackage = pickerHandler.activityInfo.packageName;

        // Scroll and focus the actual button so WebView can refresh its native accessibility node.
        // A real tap preserves Android's user-activation requirement for file chooser UI.
        prepareNativeButton("#choose-photos");
        tapNativeButton(device, "#choose-photos", "Choose photos");
        boolean pickerOpened = device.wait(
                Until.hasObject(By.pkg(pickerPackage)), 10_000);
        if (!pickerOpened) {
            String foreground = device.getCurrentPackageName();
            java.io.File hierarchy = new java.io.File(
                    InstrumentationRegistry.getInstrumentation()
                            .getTargetContext().getFilesDir(),
                    "lumos-photo-picker-hierarchy.xml");
            device.dumpWindowHierarchy(hierarchy);
            String dump = new String(java.nio.file.Files.readAllBytes(hierarchy.toPath()));
            fail("Photo picker handler " + pickerPackage
                    + " was not opened; foreground=" + foreground
                    + "; hierarchy=" + dump);
        }
        device.pressBack();
        waitFor("window.__lumosAuthReady === true");
    }

}
