package market.diyar.app.ui.screens

import android.content.Intent
import android.os.Build
import android.provider.Settings
import androidx.appcompat.app.AppCompatDelegate
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ExitToApp
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Calculate
import androidx.compose.material.icons.filled.Campaign
import androidx.compose.material.icons.automirrored.filled.CompareArrows
import androidx.compose.material.icons.filled.DeleteForever
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.Gavel
import androidx.compose.material.icons.filled.Groups
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Language
import androidx.compose.material.icons.filled.MailOutline
import androidx.compose.material.icons.automirrored.filled.MenuBook
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Policy
import androidx.compose.material.icons.filled.Public
import androidx.compose.material.icons.filled.Security
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.core.os.LocaleListCompat
import kotlinx.coroutines.launch
import market.diyar.app.BuildConfig
import market.diyar.app.R
import market.diyar.app.SmsCodeListener
import market.diyar.app.data.Me
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.api
import market.diyar.app.ui.app
import market.diyar.app.ui.email
import market.diyar.app.ui.openUrl
import market.diyar.app.ui.rememberCtx
import market.diyar.app.ui.rememberLoad
import market.diyar.app.ui.start
import market.diyar.app.ui.web

@Composable
fun MoreScreen() {
    val nav = LocalNav.current
    val ctx = rememberCtx()
    val scope = rememberCoroutineScope()
    val signedIn by app.session.signedIn.collectAsState()
    val me = rememberLoad(signedIn) { if (signedIn) runCatching { api.getAs<Me>("me/") }.getOrNull() else null }
    var lang by remember { mutableStateOf(false) }
    var edit by remember { mutableStateOf(false) }
    var about by remember { mutableStateOf(false) }
    var signOut by remember { mutableStateOf(false) }
    Scaffold { inner ->
        LazyColumn(Modifier.padding(inner), contentPadding = PaddingValues(vertical = 12.dp)) {
            item {
                Row(Modifier.fillMaxWidth().clickable { if (signedIn) edit = true else nav.navigate("signin") }.padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Default.AccountCircle, null, Modifier.size(56.dp), tint = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        val m = me.data
                        Text(if (signedIn) (m?.display_name ?: "…") else stringResource(R.string.sign_in), style = MaterialTheme.typography.titleMedium)
                        Text(if (signedIn) (m?.email ?: "") else stringResource(R.string.sign_in_why), style = MaterialTheme.typography.bodySmall,
                             color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Icon(if (signedIn) Icons.Default.Edit else Icons.AutoMirrored.Filled.KeyboardArrowRight, null)
                }
                HorizontalDivider()
            }
            item { Head(stringResource(R.string.buying)) }
            item { Item(Icons.Default.Favorite, stringResource(R.string.saved_homes)) { if (signedIn) nav.navigate("saved") else nav.navigate("signin") } }
            item { Item(Icons.AutoMirrored.Filled.CompareArrows, stringResource(R.string.compare_homes)) { nav.navigate("compare") } }
            item { Item(Icons.Default.Campaign, stringResource(R.string.buyers_looking)) { nav.navigate("wanted") } }
            item { Item(Icons.Default.Groups, stringResource(R.string.agents)) { nav.navigate("agents") } }
            item { Head(stringResource(R.string.tools)) }
            item { Item(Icons.Default.Calculate, stringResource(R.string.tax_calculator)) { nav.navigate("tax") } }
            item { Item(Icons.AutoMirrored.Filled.MenuBook, stringResource(R.string.guides)) { nav.navigate("guides") } }
            item { Item(Icons.Default.Gavel, stringResource(R.string.solicitors)) { nav.navigate("solicitors") } }
            item { Head(stringResource(R.string.account)) }
            if (signedIn) {
                item { Item(Icons.Default.Settings, stringResource(R.string.account_settings)) { nav.web("/me/") } }
                item { Item(Icons.Default.Security, stringResource(R.string.security)) { nav.web("/me/security/") } }
                item { Item(Icons.Default.DeleteForever, stringResource(R.string.my_data_delete)) { nav.web("/me/data/") } }
            }
            item { Item(Icons.Default.Language, stringResource(R.string.language)) { lang = true } }
            item {
                Item(Icons.Default.Notifications, stringResource(R.string.notifications)) {
                    if (Build.VERSION.SDK_INT >= 26) start(ctx, Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, ctx.packageName))
                }
            }
            item { Head(stringResource(R.string.help)) }
            item { Item(Icons.Default.MailOutline, stringResource(R.string.contact_us)) {
                val to = me.data?.site?.support_email.orEmpty()
                if (to.isNotBlank()) email(ctx, to, "Diyar.market app") else nav.web("/feedback/")
            } }
            item { Item(Icons.Default.Policy, stringResource(R.string.privacy_policy)) { openUrl(ctx, BuildConfig.BASE_URL + "/privacy/") } }
            item { Item(Icons.Default.Public, stringResource(R.string.open_website)) { openUrl(ctx, BuildConfig.BASE_URL + "/") } }
            item { Item(Icons.Default.Info, stringResource(R.string.about_app)) { about = true } }
            if (signedIn) item { Item(Icons.AutoMirrored.Filled.ExitToApp, stringResource(R.string.sign_out)) { signOut = true } }
        }
    }
    if (lang) {
        val cur = AppCompatDelegate.getApplicationLocales().toLanguageTags()
        AlertDialog({ lang = false }, title = { Text(stringResource(R.string.language)) }, text = {
            Column {
                listOf("" to stringResource(R.string.lang_system), "en" to "English", "ar" to "العربية").forEach { (tag, label) ->
                    Row(Modifier.fillMaxWidth().clickable {
                        lang = false
                        AppCompatDelegate.setApplicationLocales(if (tag.isEmpty()) LocaleListCompat.getEmptyLocaleList() else LocaleListCompat.forLanguageTags(tag))
                        if (signedIn && tag.isNotEmpty()) scope.launch { runCatching { api.post("me/", mapOf("language" to tag)) } }
                    }, verticalAlignment = Alignment.CenterVertically) {
                        RadioButton(cur == tag, null); Spacer(Modifier.width(8.dp)); Text(label)
                    }
                }
            }
        }, confirmButton = { TextButton({ lang = false }) { Text(stringResource(R.string.close)) } })
    }
    if (edit) me.data?.let { m ->
        var name by remember { mutableStateOf(m.name) }
        var phone by remember { mutableStateOf(m.phone) }
        var err by remember { mutableStateOf("") }
        AlertDialog({ edit = false }, title = { Text(stringResource(R.string.my_details)) }, text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(name, { name = it }, label = { Text(stringResource(R.string.your_name)) }, singleLine = true)
                OutlinedTextField(phone, { phone = it }, label = { Text(stringResource(R.string.mobile)) }, singleLine = true)
                if (m.phone.isNotBlank() && !m.phone_verified) TextButton({ edit = false; nav.web("/me/sms-verify/") }) { Text(stringResource(R.string.verify_phone)) }
                Text(stringResource(R.string.phone_why), style = MaterialTheme.typography.bodySmall)
                if (err.isNotBlank()) Text(err, color = MaterialTheme.colorScheme.error)
            }
        }, confirmButton = {
            TextButton({ scope.launch { runCatching { api.post("me/", mapOf("name" to name, "phone" to phone)) }.onSuccess { edit = false; me.reload() }.onFailure { err = it.message ?: "" } } }) {
                Text(stringResource(R.string.save))
            }
        }, dismissButton = { TextButton({ edit = false }) { Text(stringResource(R.string.cancel)) } })
    }
    if (about) AlertDialog({ about = false }, title = { Text(stringResource(R.string.about_app)) }, text = {
        Text(stringResource(R.string.about_body, BuildConfig.VERSION_NAME, BuildConfig.BASE_URL, SmsCodeListener.appHash(ctx)))
    }, confirmButton = { TextButton({ about = false }) { Text(stringResource(R.string.close)) } })
    if (signOut) AlertDialog({ signOut = false }, title = { Text(stringResource(R.string.sign_out)) }, text = { Text(stringResource(R.string.sign_out_q)) },
        confirmButton = { TextButton({
            signOut = false
            scope.launch { runCatching { api.post("auth/logout/") }; app.session.clear(); android.webkit.CookieManager.getInstance().removeAllCookies(null) }
        }) { Text(stringResource(R.string.sign_out)) } },
        dismissButton = { TextButton({ signOut = false }) { Text(stringResource(R.string.cancel)) } })
}

@Composable
private fun Head(t: String) = Text(t, Modifier.padding(16.dp, 18.dp, 16.dp, 6.dp), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)

@Composable
private fun Item(icon: ImageVector, label: String, onClick: () -> Unit) {
    Row(Modifier.fillMaxWidth().clickable(onClick = onClick).padding(horizontal = 16.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.width(16.dp))
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = MaterialTheme.colorScheme.outline)
    }
}
