package org.lumos.generated;

import androidx.test.uiautomator.By;
import androidx.test.uiautomator.BySelector;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.UiObject2;
import androidx.test.uiautomator.Until;
import java.util.List;

/**
 * Shared selectors for actionable WebView controls exposed through Android accessibility.
 *
 * Match the native accessibility class and the exact accessible name. Never select a
 * control by ambiguous text alone: headings and other static nodes may expose the same text.
 */
final class AndroidAccessibilityTestSupport {
    private AndroidAccessibilityTestSupport() {}

    static BySelector button(String accessibleName) {
        return By.clazz("android.widget.Button").text(accessibleName);
    }

    static UiObject2 requireUniqueButton(
            UiDevice device, String accessibleName, long timeoutMillis) {
        BySelector selector = button(accessibleName);
        if (!device.wait(Until.hasObject(selector), timeoutMillis)) {
            throw new AssertionError(
                    "Accessible button not found: " + accessibleName);
        }
        List<UiObject2> matches = device.findObjects(selector);
        if (matches.size() != 1) {
            throw new AssertionError(
                    "Expected exactly one accessible button named '"
                            + accessibleName + "' but found " + matches.size());
        }
        return matches.get(0);
    }

    static void tapUniqueButton(
            UiDevice device, String accessibleName, long timeoutMillis) {
        requireUniqueButton(device, accessibleName, timeoutMillis).click();
    }
}
