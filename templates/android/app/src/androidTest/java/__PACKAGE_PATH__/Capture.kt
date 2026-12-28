package __APPLICATION_ID__

import android.graphics.Bitmap
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import androidx.core.graphics.Insets
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File

// Saves the pictures the visual references in `spec/ui` are compared with.

private val instrumentation get() = InstrumentationRegistry.getInstrumentation()

private fun setNight(mode: String) {
    val command = instrumentation.uiAutomation.executeShellCommand("cmd uimode night $mode")
    val answer = ParcelFileDescriptor.AutoCloseInputStream(command).use { it.readBytes().decodeToString() }
    check("Night mode: $mode" in answer) { "this device cannot change to night mode $mode: $answer" }
}

/** Runs the steps of a scenario with the device in light or dark mode. Launch the activity inside. */
fun inMode(dark: Boolean, steps: () -> Unit) {
    setNight(if (dark) "yes" else "no")
    try {
        steps()
    } finally {
        setNight("no")
    }
}

/** Saves what the app shows now as `<reference>.png`, without the system bars. */
fun capture(reference: String, scenario: ActivityScenario<*>) {
    val folder = checkNotNull(InstrumentationRegistry.getArguments().getString("additionalTestOutputDir")) {
        "run the tests with ./run-tests.sh"
    }
    var bars = Insets.NONE
    scenario.onActivity { activity ->
        ViewCompat.getRootWindowInsets(activity.window.decorView)?.let {
            bars = it.getInsets(WindowInsetsCompat.Type.systemBars())
        }
    }
    val screen = stillScreen()
    val app = Bitmap.createBitmap(
        screen,
        bars.left,
        bars.top,
        screen.width - bars.left - bars.right,
        screen.height - bars.top - bars.bottom,
    )
    File(folder).mkdirs()
    File(folder, "$reference.png").outputStream().use { app.compress(Bitmap.CompressFormat.PNG, 100, it) }
}

/** The screen once it has stopped moving: two pictures in a row are the same. */
private fun stillScreen(): Bitmap {
    var last = instrumentation.uiAutomation.takeScreenshot()
    repeat(20) {
        instrumentation.waitForIdleSync()
        SystemClock.sleep(250)
        val next = instrumentation.uiAutomation.takeScreenshot()
        if (next.sameAs(last)) return next
        last = next
    }
    error("the screen never stopped moving")
}
