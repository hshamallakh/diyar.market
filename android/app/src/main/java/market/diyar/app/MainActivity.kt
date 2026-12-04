package market.diyar.app

import android.Manifest
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Chat
import androidx.compose.material.icons.filled.HomeWork
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import market.diyar.app.data.Me
import market.diyar.app.ui.DiyarTheme
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.LocalSnack
import market.diyar.app.ui.api
import market.diyar.app.ui.app
import market.diyar.app.ui.screens.AgentsScreen
import market.diyar.app.ui.screens.CompareScreen
import market.diyar.app.ui.screens.ExploreScreen
import market.diyar.app.ui.screens.GuideScreen
import market.diyar.app.ui.screens.GuidesScreen
import market.diyar.app.ui.screens.ListingScreen
import market.diyar.app.ui.screens.MapScreen
import market.diyar.app.ui.screens.MessagesScreen
import market.diyar.app.ui.screens.MineScreen
import market.diyar.app.ui.screens.MoreScreen
import market.diyar.app.ui.screens.PropertyScreen
import market.diyar.app.ui.screens.ScheduleScreen
import market.diyar.app.ui.screens.SignInPrompt
import market.diyar.app.ui.screens.SignInScreen
import market.diyar.app.ui.screens.SolicitorScreen
import market.diyar.app.ui.screens.SolicitorsScreen
import market.diyar.app.ui.screens.TaxScreen
import market.diyar.app.ui.screens.ThreadScreen
import market.diyar.app.ui.screens.WantedNewScreen
import market.diyar.app.ui.screens.WantedScreen
import market.diyar.app.ui.screens.WebScreen

class MainActivity : AppCompatActivity() {
    private var pendingLink by mutableStateOf<Uri?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        SmsBus.listener = SmsCodeListener(this) { SmsBus.codes.tryEmit(it) }
        if (savedInstanceState == null) pendingLink = intent?.data
        setContent { DiyarTheme { Root(pendingLink) { pendingLink = null } } }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        pendingLink = intent.data
    }

    override fun onDestroy() {
        SmsBus.stop()
        if (SmsBus.listener != null && isFinishing) SmsBus.listener = null
        super.onDestroy()
    }
}

private data class Tab(val route: String, val icon: androidx.compose.ui.graphics.vector.ImageVector, val label: Int)

private val TABS = listOf(
    Tab("explore", Icons.Default.Search, R.string.tab_explore), Tab("map", Icons.Default.Map, R.string.tab_map),
    Tab("mine", Icons.Default.HomeWork, R.string.tab_mine), Tab("messages", Icons.AutoMirrored.Filled.Chat, R.string.tab_messages),
    Tab("more", Icons.Default.Menu, R.string.tab_more),
)

/** Opens a link to the site at the matching screen of the app. */
fun route(nav: NavHostController, u: Uri) {
    if (u.host != BuildConfig.BASE_HOST) return
    val p = u.path.orEmpty()
    Regex("^/listings/([0-9a-f-]{36})/?$").find(p)?.let { return nav.navigate("listing/${it.groupValues[1]}") }
    Regex("^/messages/(\\d+)/?$").find(p)?.let { return nav.navigate("thread/${it.groupValues[1]}") }
    Regex("^/app/p/(\\d+)/?$").find(p)?.let { return nav.navigate("property/${it.groupValues[1]}") }
    when (p) {
        "", "/", "/listings/" -> nav.navigate("explore")
        "/listings/map/" -> nav.navigate("map")
        "/messages/" -> nav.navigate("messages")
        "/app/" -> nav.navigate("mine")
        "/requests/" -> nav.navigate("wanted")
        "/guide/" -> nav.navigate("guides")
        "/solicitors/" -> nav.navigate("solicitors")
        "/app/tax/" -> nav.navigate("tax")
        else -> nav.navigate("web?path=" + Uri.encode(p + (u.encodedQuery?.let { "?$it" } ?: "")))
    }
}

@Composable
private fun Root(link: Uri?, linkHandled: () -> Unit) {
    val nav = rememberNavController()
    val snack = remember { SnackbarHostState() }
    val signedIn by app.session.signedIn.collectAsState()
    var unread by remember { mutableIntStateOf(0) }
    val entry by nav.currentBackStackEntryAsState()
    val current = entry?.destination?.route
    val askNotif = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { }

    LaunchedEffect(signedIn) {
        if (signedIn && Build.VERSION.SDK_INT >= 33 && !app.prefs.askedNotifications) {
            app.prefs.askedNotifications = true
            askNotif.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
        while (signedIn) {
            runCatching { unread = api.getAs<Me>("me/").unread }
            delay(60_000)
        }
        unread = 0
    }
    LaunchedEffect(link) {
        if (link != null) {
            // wait until the navigation graph is in place, then open the linked screen
            androidx.compose.runtime.snapshotFlow { entry }.first { it != null }
            runCatching { route(nav, link) }.onFailure { android.util.Log.w("Diyar", "link", it) }
            linkHandled()
        }
    }

    CompositionLocalProvider(LocalNav provides nav, LocalSnack provides snack) {
        Scaffold(
            snackbarHost = { SnackbarHost(snack) },
            bottomBar = {
                if (current in TABS.map { it.route }) NavigationBar {
                    TABS.forEach { t ->
                        NavigationBarItem(
                            selected = current == t.route,
                            onClick = {
                                nav.navigate(t.route) {
                                    popUpTo(nav.graph.findStartDestination().id) { saveState = true }
                                    launchSingleTop = true; restoreState = true
                                }
                            },
                            icon = {
                                if (t.route == "messages" && unread > 0) BadgedBox(badge = { Badge { Text("$unread") } }) { Icon(t.icon, null) }
                                else Icon(t.icon, null)
                            },
                            label = { Text(stringResource(t.label)) },
                        )
                    }
                }
            },
        ) { inner ->
            NavHost(nav, "explore", Modifier.fillMaxSize().padding(bottom = inner.calculateBottomPadding())) {
                composable("explore") { ExploreScreen() }
                composable("saved") { androidx.compose.material3.Scaffold(topBar = { market.diyar.app.ui.BackBar(stringResource(R.string.saved_homes)) }) { p ->
                    androidx.compose.foundation.layout.Box(Modifier.padding(p)) { ExploreScreen(savedOnly = true) } } }
                composable("map") { MapScreen() }
                composable("mine") {
                    if (signedIn) MineScreen() else SignInPrompt(stringResource(R.string.mine_signin_title), stringResource(R.string.mine_signin_body))
                }
                composable("messages") {
                    if (signedIn) MessagesScreen() else SignInPrompt(stringResource(R.string.msg_signin_title), stringResource(R.string.msg_signin_body))
                }
                composable("more") { MoreScreen() }
                composable("signin") { SignInScreen() }
                composable("listing/{id}") { ListingScreen(it.arguments?.getString("id").orEmpty()) }
                composable("compare") { CompareScreen() }
                composable("schedule") { ScheduleScreen() }
                composable("property/{id}") { PropertyScreen(it.arguments?.getString("id")?.toIntOrNull() ?: 0) }
                composable("shared/{id}") { PropertyScreen(0, it.arguments?.getString("id")?.toIntOrNull() ?: 0) }
                composable("thread/{id}") { ThreadScreen(it.arguments?.getString("id")?.toIntOrNull() ?: 0) }
                composable("tax") { TaxScreen() }
                composable("guides") { GuidesScreen() }
                composable("guide/{slug}") { GuideScreen(it.arguments?.getString("slug").orEmpty()) }
                composable("solicitors") { SolicitorsScreen() }
                composable("solicitor/{id}") { SolicitorScreen(it.arguments?.getString("id")?.toIntOrNull() ?: 0) }
                composable("wanted") { WantedScreen() }
                composable("wanted/new") { WantedNewScreen() }
                composable("agents") { AgentsScreen() }
                composable("web?path={path}") { WebScreen(it.arguments?.getString("path") ?: "/") }
            }
        }
    }
}
