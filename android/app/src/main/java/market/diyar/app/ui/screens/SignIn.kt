package market.diyar.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentType
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import market.diyar.app.BuildConfig
import market.diyar.app.R
import market.diyar.app.SmsBus
import market.diyar.app.data.ApiException
import market.diyar.app.data.StartRes
import market.diyar.app.data.VerifyRes
import market.diyar.app.ui.BackBar
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.api
import market.diyar.app.ui.app
import market.diyar.app.ui.errorText
import market.diyar.app.ui.openUrl
import market.diyar.app.ui.rememberCtx

@Composable
fun SignInScreen() {
    val nav = LocalNav.current
    val ctx = rememberCtx()
    val scope = rememberCoroutineScope()
    var step by rememberSaveable { mutableStateOf(0) }           // 0 email · 1 code · 2 authenticator
    var email by rememberSaveable { mutableStateOf("") }
    var code by rememberSaveable { mutableStateOf("") }
    var totp by rememberSaveable { mutableStateOf("") }
    var sent by remember { mutableStateOf<StartRes?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    var wait by remember { mutableIntStateOf(0) }
    val focus = remember { FocusRequester() }
    var errorObj by remember { mutableStateOf<Throwable?>(null) }

    fun send() {
        busy = true; error = ""; errorObj = null
        scope.launch {
            try {
                sent = api.postAs<StartRes>("auth/start/", mapOf("email" to email.trim()))
                step = 1; code = ""; wait = sent?.wait ?: 60
                SmsBus.start()
            } catch (e: Exception) { errorObj = e }
            busy = false
        }
    }

    fun verify() {
        busy = true; error = ""; errorObj = null
        scope.launch {
            try {
                val r = api.postAs<VerifyRes>("auth/verify/", mapOf("email" to email.trim(), "code" to code, "totp" to totp.ifBlank { null },
                    "device" to "${android.os.Build.MANUFACTURER} ${android.os.Build.MODEL}"))
                if (r.need_totp && r.token == null) { step = 2 } else if (r.token != null) {
                    SmsBus.stop()
                    app.session.save(r.token)
                    if (!nav.popBackStack()) nav.navigate("explore")
                }
            } catch (e: Exception) {
                errorObj = e
                if ((e as? ApiException)?.body?.get("expired") != null) { step = 0 }
            }
            busy = false
        }
    }

    LaunchedEffect(step) {
        if (step == 1) {
            runCatching { focus.requestFocus() }
            SmsBus.codes.collect { c -> if (step == 1 && !busy) { code = c; verify() } }
        }
    }
    LaunchedEffect(wait) { if (wait > 0) { delay(1000); wait-- } }
    val errText = if (errorObj != null) errorText(errorObj) else error

    Scaffold(topBar = { BackBar(stringResource(R.string.sign_in)) }) { inner ->
        Column(Modifier.fillMaxSize().padding(inner).imePadding().verticalScroll(rememberScrollState()).padding(24.dp),
               horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Icon(Icons.Default.Lock, null, Modifier.size(56.dp), tint = MaterialTheme.colorScheme.primary)
            when (step) {
                0 -> {
                    Text(stringResource(R.string.signin_title), style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
                    Text(stringResource(R.string.signin_body), textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    OutlinedTextField(email, { email = it.trim() }, Modifier.fillMaxWidth().semantics { contentType = ContentType.EmailAddress },
                        label = { Text(stringResource(R.string.email)) }, singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Go),
                        keyboardActions = KeyboardActions(onGo = { if (email.contains("@")) send() }))
                    Button(::send, Modifier.fillMaxWidth().height(52.dp), enabled = !busy && email.contains("@")) {
                        if (busy) CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.dp) else Text(stringResource(R.string.send_code))
                    }
                    TextButton({ openUrl(ctx, BuildConfig.BASE_URL + "/privacy/") }) { Text(stringResource(R.string.privacy_note), textAlign = TextAlign.Center) }
                }
                1 -> {
                    Text(stringResource(R.string.enter_code), style = MaterialTheme.typography.titleLarge)
                    val s = sent
                    Text(when {
                        s == null -> ""
                        "sms" in s.channels && "email" in s.channels -> stringResource(R.string.code_sent_both, s.phone, email)
                        "sms" in s.channels -> stringResource(R.string.code_sent_sms, s.phone)
                        else -> stringResource(R.string.code_sent_email, email)
                    }, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    if (s?.new_account == true) Text(stringResource(R.string.new_account_note), textAlign = TextAlign.Center,
                                                     style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)
                    OutlinedTextField(code, { v -> code = v.filter { it.isDigit() }.take(6); if (code.length == 6 && !busy) verify() },
                        Modifier.fillMaxWidth().focusRequester(focus).semantics { contentType = ContentType.SmsOtpCode },
                        textStyle = TextStyle(fontSize = 28.sp, letterSpacing = 8.sp, textAlign = TextAlign.Center), singleLine = true,
                        placeholder = { Text("••••••", Modifier.fillMaxWidth(), textAlign = TextAlign.Center, fontSize = 28.sp) },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword, imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = { if (code.length == 6) verify() }))
                    Text(stringResource(R.string.sms_auto), style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center,
                         color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Button(::verify, Modifier.fillMaxWidth().height(52.dp), enabled = !busy && code.length == 6) {
                        if (busy) CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.dp) else Text(stringResource(R.string.sign_in))
                    }
                    TextButton(::send, enabled = wait == 0 && !busy) {
                        Text(if (wait > 0) stringResource(R.string.resend_in, wait) else stringResource(R.string.resend))
                    }
                    TextButton({ step = 0; SmsBus.stop() }) { Text(stringResource(R.string.change_email)) }
                }
                else -> {
                    Text(stringResource(R.string.authenticator_title), style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
                    Text(stringResource(R.string.authenticator_body), textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    OutlinedTextField(totp, { v -> totp = v.filter { it.isDigit() }.take(6) }, Modifier.fillMaxWidth(),
                        textStyle = TextStyle(fontSize = 28.sp, letterSpacing = 8.sp, textAlign = TextAlign.Center), singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword))
                    Button(::verify, Modifier.fillMaxWidth().height(52.dp), enabled = !busy && totp.length == 6) { Text(stringResource(R.string.sign_in)) }
                }
            }
            if (errText.isNotBlank()) Text(errText, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center)
            Spacer(Modifier.height(24.dp))
        }
    }
}

/** Shown on tabs that need an account. */
@Composable
fun SignInPrompt(title: String, body: String) {
    val nav = LocalNav.current
    Column(Modifier.fillMaxSize().padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        Icon(Icons.Default.Lock, null, Modifier.size(56.dp), tint = MaterialTheme.colorScheme.primary)
        Spacer(Modifier.height(16.dp))
        Text(title, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
        Spacer(Modifier.height(8.dp))
        Text(body, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.height(20.dp))
        Button({ nav.navigate("signin") }, Modifier.fillMaxWidth().height(52.dp)) { Text(stringResource(R.string.sign_in)) }
    }
}
