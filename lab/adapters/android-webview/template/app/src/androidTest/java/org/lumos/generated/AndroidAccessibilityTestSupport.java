package org.lumos.generated;

import android.content.Context;
import android.util.Log;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.BySelector;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.UiObject2;
import androidx.test.uiautomator.Until;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;

/**
 * Shared selectors for actionable WebView controls exposed through Android accessibility.
 *
 * WebView may expose the same HTML control through different native class mappings.
 * Match the exact accessible name and clickability, not a guessed native class.
 */
final class AndroidAccessibilityTestSupport {
    private AndroidAccessibilityTestSupport() {}

    static BySelector button(String accessibleName) {
        return By.clickable(true).text(accessibleName);
    }

    static UiObject2 requireUniqueButton(
            UiDevice device, String accessibleName, long timeoutMillis) {
        BySelector textSelector = button(accessibleName);
        BySelector descriptionSelector =
                By.clickable(true).desc(accessibleName);

        boolean found = device.wait(Until.hasObject(textSelector), timeoutMillis);
        List<UiObject2> matches = device.findObjects(textSelector);
        if (matches.isEmpty()) {
            if (!found) {
                device.wait(Until.hasObject(descriptionSelector), 1_000);
            }
            matches = device.findObjects(descriptionSelector);
        }

        if (matches.isEmpty()) {
            String currentPackage = device.getCurrentPackageName();
            String hierarchy = dumpHierarchy(device);
            Log.e("LumosAccessibility", "Missing control '" + accessibleName
                    + "'. Current package: " + currentPackage + "\nHierarchy:\n" + hierarchy);
            throw new AssertionError(
                    "Clickable accessible control not found by exact text or description: "
                            + accessibleName + "\nCurrent package: " + currentPackage
                            + "\nAccessibility hierarchy:\n" + hierarchy);
        }
        if (matches.size() != 1) {
            throw new AssertionError(
                    "Expected exactly one clickable control named '"
                            + accessibleName + "' but found " + matches.size());
        }
        return matches.get(0);
    }

    static void tapUniqueButton(
            UiDevice device, String accessibleName, long timeoutMillis) {
        requireUniqueButton(device, accessibleName, timeoutMillis).click();
    }

    private static String dumpHierarchy(UiDevice device) {
        File dump = null;
        try {
            Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
            dump = File.createTempFile("lumos-accessibility-", ".xml", context.getCacheDir());
            device.dumpWindowHierarchy(dump);
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            try (FileInputStream input = new FileInputStream(dump)) {
                byte[] buffer = new byte[4096];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    output.write(buffer, 0, count);
                }
            }
            String value = new String(output.toByteArray(), StandardCharsets.UTF_8);
            return value.length() > 12_000 ? value.substring(0, 12_000) + "\n[truncated]" : value;
        } catch (Exception error) {
            return "Unable to capture hierarchy: " + error.getClass().getSimpleName()
                    + ": " + error.getMessage();
        } finally {
            if (dump != null) dump.delete();
        }
    }

}
