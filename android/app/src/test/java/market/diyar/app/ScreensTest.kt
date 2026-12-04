package market.diyar.app

import android.content.Intent
import android.net.Uri
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Renders the real screens against a local test server (gradle -Pdiyar.baseUrl=http://127.0.0.1:8000) and saves pictures,
 * so the screens can be checked without a phone. DIYAR_TEST_TOKEN signs in as the demo account.
 */
@RunWith(AndroidJUnit4::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h891dp-xxhdpi")
class ScreensTest {
    @get:Rule val compose = createEmptyComposeRule()

    private fun open(path: String? = null): ActivityScenario<MainActivity> {
        org.robolectric.shadows.ShadowLog.stream = System.out
        val ctx = ApplicationProvider.getApplicationContext<android.content.Context>()
        val i = Intent(ctx, MainActivity::class.java)
        if (path != null) i.action = Intent.ACTION_VIEW
        if (path != null) i.data = Uri.parse(BuildConfig.BASE_URL + path)
        return ActivityScenario.launch(i)
    }

    private fun waitFor(text: String, ms: Long = 30_000) {
        compose.waitUntil(ms) { compose.onAllNodesWithText(text, substring = true).fetchSemanticsNodes().isNotEmpty() }
        Thread.sleep(2500); compose.waitForIdle()      // pictures
    }

    private fun shot(name: String) = compose.onRoot().captureRoboImage("build/shots/$name.png")

    private fun signIn() {
        System.getenv("DIYAR_TEST_TOKEN")?.let { (ApplicationProvider.getApplicationContext<DiyarApp>()).session.save(it) }
    }

    @Test fun explore() { open(); waitFor("homes"); shot("01-explore") }

    @Test fun listing() {
        open(); waitFor("homes")
        compose.onAllNodesWithText("demo", substring = true).onFirst().performClick()
        waitFor("How the price"); shot("02-listing")
    }

    @Test fun mine() { signIn(); open("/app/"); waitFor("My properties"); shot("03-mine") }

    @Test fun property() {
        signIn(); open("/app/"); waitFor("My properties")
        compose.onAllNodesWithText("paid of", substring = true).onFirst().performClick()
        waitFor("Paid so far"); shot("04-property")
    }

    @Test fun messages() { signIn(); open("/messages/"); waitFor("Messages"); waitFor("Owner"); shot("05-messages") }

    @Test fun more() { signIn(); open(); waitFor("homes"); compose.onAllNodesWithText("More").onFirst().performClick(); waitFor("Tools"); shot("06-more") }

    @Test fun tax() { open("/app/tax/"); waitFor("Estimated tax"); shot("07-tax") }

    @Test fun guides() { open("/guide/"); waitFor("Developers"); shot("08-guides") }

    @Test fun wanted() { open("/requests/"); waitFor("Buyers looking"); shot("09-wanted") }

    @Test fun signin() {
        open(); waitFor("homes"); compose.onAllNodesWithText("My homes").onFirst().performClick()
        waitFor("Sign in"); compose.onAllNodes(hasText("Sign in")).onFirst().performClick(); waitFor("No password"); shot("10-signin")
    }

    @Config(qualifiers = "ar-w411dp-h891dp-xxhdpi")
    @Test fun exploreArabic() { open(); waitFor("عقار"); shot("11-explore-ar") }

    @Config(qualifiers = "ar-w411dp-h891dp-xxhdpi")
    @Test fun listingArabic() {
        open(); waitFor("عقار")
        compose.onAllNodesWithText("demo", substring = true).onFirst().performClick()
        waitFor("كيف تم"); shot("12-listing-ar")
    }
}
