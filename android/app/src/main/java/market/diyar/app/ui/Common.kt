package market.diyar.app.ui

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.browser.customtabs.CustomTabsIntent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.navigation.NavController
import market.diyar.app.DiyarApp
import market.diyar.app.R
import market.diyar.app.data.Api
import market.diyar.app.data.ApiException
import java.text.NumberFormat
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

val app: DiyarApp get() = DiyarApp.instance
val api: Api get() = DiyarApp.instance.api

val LocalSnack = compositionLocalOf { SnackbarHostState() }
val LocalNav = compositionLocalOf<NavController> { error("no nav") }

// ---------------------------------------------------------------- loading data

class Loaded<T>(val data: T?, val error: Throwable?, val loading: Boolean, val reload: () -> Unit)

/** Runs `block` when the keys change (and on reload()), keeping the last good data while it reloads. */
@Composable
fun <T> rememberLoad(vararg keys: Any?, block: suspend () -> T): Loaded<T> {
    var data by remember(*keys) { mutableStateOf<T?>(null) }
    var error by remember(*keys) { mutableStateOf<Throwable?>(null) }
    var loading by remember(*keys) { mutableStateOf(true) }
    var version by remember(*keys) { mutableIntStateOf(0) }
    LaunchedEffect(*keys, version) {
        loading = true
        try { data = block(); error = null } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            error = e
        }
        loading = false
    }
    return Loaded(data, error, loading) { version++ }
}

@Composable
fun <T> LoadBox(state: Loaded<T>, modifier: Modifier = Modifier, content: @Composable (T) -> Unit) {
    val d = state.data
    when {
        d != null -> content(d)
        state.error != null -> ErrorBox(state.error, state.reload, modifier)
        else -> Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
    }
}

@Composable
fun errorText(e: Throwable?): String = when {
    e is ApiException && e.status == 0 -> stringResource(R.string.err_offline)
    e is ApiException && e.status == 404 -> stringResource(R.string.err_not_found)
    e is ApiException && e.status == 401 -> stringResource(R.string.err_signed_out)
    e is ApiException && e.status >= 500 -> stringResource(R.string.err_server)
    else -> e?.message ?: stringResource(R.string.err_server)
}

@Composable
fun ErrorBox(e: Throwable?, retry: () -> Unit, modifier: Modifier = Modifier) {
    Column(modifier.fillMaxSize().padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        Icon(Icons.Default.CloudOff, null, Modifier.size(56.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.height(12.dp))
        Text(errorText(e), style = MaterialTheme.typography.bodyLarge, textAlign = TextAlign.Center)
        Spacer(Modifier.height(16.dp))
        Button(onClick = retry) { Text(stringResource(R.string.retry)) }
    }
}

@Composable
fun Empty(icon: ImageVector, title: String, body: String = "", action: (@Composable () -> Unit)? = null) {
    Column(Modifier.fillMaxWidth().padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Box(Modifier.size(88.dp).background(MaterialTheme.colorScheme.primaryContainer, RoundedCornerShape(44.dp)), contentAlignment = Alignment.Center) {
            Icon(icon, null, Modifier.size(44.dp), tint = MaterialTheme.colorScheme.primary)
        }
        Spacer(Modifier.height(16.dp))
        Text(title, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
        if (body.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(body, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
        }
        if (action != null) { Spacer(Modifier.height(16.dp)); action() }
    }
}

// ---------------------------------------------------------------- layout bits

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BackBar(title: String, actions: @Composable () -> Unit = {}) {
    val nav = LocalNav.current
    TopAppBar(
        title = { Text(title, maxLines = 1, overflow = TextOverflow.Ellipsis) },
        navigationIcon = { IconButton(onClick = { nav.popBackStack() }) { Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.back)) } },
        actions = { actions() },
    )
}

@Composable
fun Section(title: String, modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Card(modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
         border = CardDefaults.outlinedCardBorder()) {
        Column(Modifier.padding(16.dp)) {
            if (title.isNotBlank()) {
                Text(title, style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(10.dp))
            }
            content()
        }
    }
}

@Composable
fun InfoRow(label: String, value: String, strong: Boolean = false, color: Color = Color.Unspecified) {
    Row(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.Top) {
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.size(12.dp))
        Text(value, Modifier.weight(1.2f), style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.End,
             fontWeight = if (strong) FontWeight.Bold else FontWeight.Medium, color = color)
    }
    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
}

@Composable
fun Pill(text: String, bg: Color = MaterialTheme.colorScheme.secondaryContainer, fg: Color = MaterialTheme.colorScheme.onSecondaryContainer,
         modifier: Modifier = Modifier) {
    Text(text, modifier.background(bg, RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 4.dp),
         style = MaterialTheme.typography.labelMedium, color = fg, maxLines = 1)
}

@Composable
fun StatusPill(status: String) {
    val (label, bg, fg) = when (status) {
        "paid" -> Triple(stringResource(R.string.st_paid), Good.copy(alpha = .15f), Good)
        "partial" -> Triple(stringResource(R.string.st_partial), Warn.copy(alpha = .15f), Warn)
        "overdue" -> Triple(stringResource(R.string.st_overdue), Bad.copy(alpha = .15f), Bad)
        "soon" -> Triple(stringResource(R.string.st_soon), Warn.copy(alpha = .15f), Warn)
        "tbc" -> Triple(stringResource(R.string.st_tbc), MaterialTheme.colorScheme.secondaryContainer, MaterialTheme.colorScheme.onSecondaryContainer)
        else -> Triple(stringResource(R.string.st_upcoming), MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.onPrimaryContainer)
    }
    Pill(label, bg, fg)
}

val Pad = PaddingValues(16.dp)

// ---------------------------------------------------------------- formatting

private val nf: NumberFormat get() = NumberFormat.getNumberInstance(Locale.US).apply { maximumFractionDigits = 0 }

fun num(v: Double?): String = if (v == null) "—" else nf.format(v)

@Composable
fun egp(v: Double?): String = if (v == null) "—" else stringResource(R.string.egp_fmt, nf.format(v))

fun foreign(sym: String, v: Double): String = sym + nf.format(v)

fun day(iso: String?): String {
    if (iso.isNullOrBlank()) return "—"
    return runCatching {
        val d = if (iso.length > 10) OffsetDateTime.parse(iso).toLocalDate() else LocalDate.parse(iso)
        d.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(Locale.getDefault()))
    }.getOrDefault(iso)
}

fun time(iso: String?): String {
    if (iso.isNullOrBlank()) return ""
    return runCatching {
        val t = OffsetDateTime.parse(iso).atZoneSameInstant(java.time.ZoneId.systemDefault())
        val today = LocalDate.now()
        if (t.toLocalDate() == today) t.format(DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT).withLocale(Locale.getDefault()))
        else t.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(Locale.getDefault()))
    }.getOrDefault("")
}

// ---------------------------------------------------------------- leaving the app

fun openUrl(ctx: Context, url: String) {
    try { CustomTabsIntent.Builder().setShowTitle(true).build().launchUrl(ctx, Uri.parse(url)) }
    catch (e: Exception) { start(ctx, Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
}

fun dial(ctx: Context, phone: String) = start(ctx, Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + phone.filter { it.isDigit() || it == '+' })))

fun whatsapp(ctx: Context, phone: String) = start(ctx, Intent(Intent.ACTION_VIEW, Uri.parse("https://wa.me/" + phone.filter { it.isDigit() })))

fun email(ctx: Context, to: String, subject: String = "") =
    start(ctx, Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:$to" + if (subject.isNotBlank()) "?subject=" + Uri.encode(subject) else "")))

fun share(ctx: Context, text: String) = start(ctx, Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), null))

fun start(ctx: Context, i: Intent) {
    try { ctx.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) } catch (e: ActivityNotFoundException) { }
}

@Composable
fun rememberCtx(): Context = LocalContext.current

/** Opens a website page inside the app, already signed in (for the few screens the app doesn't have natively). */
fun NavController.web(path: String) = navigate("web?path=" + Uri.encode(path))

@Composable
fun SecondaryButton(text: String, icon: ImageVector? = null, modifier: Modifier = Modifier, onClick: () -> Unit) {
    OutlinedButton(onClick = onClick, modifier = modifier) {
        if (icon != null) { Icon(icon, null, Modifier.size(18.dp)); Spacer(Modifier.size(8.dp)) }
        Text(text, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
fun PrimaryButton(text: String, icon: ImageVector? = null, modifier: Modifier = Modifier, enabled: Boolean = true, onClick: () -> Unit) {
    Button(onClick = onClick, modifier = modifier, enabled = enabled) {
        if (icon != null) { Icon(icon, null, Modifier.size(18.dp)); Spacer(Modifier.size(8.dp)) }
        Text(text, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}
