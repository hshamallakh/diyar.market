package market.diyar.app.ui.screens

import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.Intent
import android.net.Uri
import android.os.Environment
import android.webkit.CookieManager
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Scaffold
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import market.diyar.app.BuildConfig
import market.diyar.app.R
import market.diyar.app.ui.BackBar
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.api
import market.diyar.app.ui.app
import market.diyar.app.ui.openUrl

/** A page of the website, inside the app and already signed in — for the few things the app doesn't do natively yet. */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun WebScreen(path: String) {
    val ctx = LocalContext.current
    val nav = LocalNav.current
    var title by remember { mutableStateOf("") }
    var progress by remember { mutableIntStateOf(0) }
    var pending by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }
    val host = BuildConfig.BASE_HOST
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        val d = r.data
        val uris = if (r.resultCode != android.app.Activity.RESULT_OK || d == null) null else {
            val clip = d.clipData
            if (clip != null && clip.itemCount > 0) Array(clip.itemCount) { clip.getItemAt(it).uri } else d.data?.let { arrayOf(it) }
        }
        pending?.onReceiveValue(uris); pending = null
    }
    val web = remember {
        WebView(ctx).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            settings.userAgentString = settings.userAgentString + " DiyarApp/" + BuildConfig.VERSION_NAME
            CookieManager.getInstance().setAcceptCookie(true)
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                    val u = request.url
                    if (u.scheme == "https" && u.host == host) {
                        // Pages the app has natively open natively.
                        val p = u.path.orEmpty()
                        Regex("^/listings/([0-9a-f-]{36})/$").find(p)?.let { nav.navigate("listing/${it.groupValues[1]}"); return true }
                        return false
                    }
                    when (u.scheme) {
                        "http", "https" -> openUrl(ctx, u.toString())
                        "tel", "mailto", "sms", "whatsapp", "geo" -> runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, u)) }
                    }
                    return true
                }
                override fun onPageFinished(view: WebView, url: String) { title = view.title.orEmpty(); CookieManager.getInstance().flush() }
            }
            webChromeClient = object : WebChromeClient() {
                override fun onProgressChanged(view: WebView, newProgress: Int) { progress = newProgress }
                override fun onShowFileChooser(view: WebView, cb: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                    pending?.onReceiveValue(null); pending = cb
                    val i = params.createIntent()
                    if (params.mode == FileChooserParams.MODE_OPEN_MULTIPLE) i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                    return runCatching { pick.launch(i); true }.getOrElse { pending = null; false }
                }
            }
            setDownloadListener { url, ua, disposition, mime, _ ->
                val name = URLUtil.guessFileName(url, disposition, mime)
                runCatching {
                    val req = DownloadManager.Request(Uri.parse(url)).setMimeType(mime)
                        .addRequestHeader("Cookie", CookieManager.getInstance().getCookie(url) ?: "").addRequestHeader("User-Agent", ua)
                        .setTitle(name).setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                        .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name)
                    ctx.getSystemService(DownloadManager::class.java).enqueue(req)
                    Toast.makeText(ctx, ctx.getString(R.string.downloading, name), Toast.LENGTH_SHORT).show()
                }
            }
        }
    }
    LaunchedEffect(path) {
        val url = if (app.session.token != null) runCatching {
            api.post("auth/web-link/", mapOf("path" to path)).jsonObject["url"]!!.jsonPrimitive.content
        }.getOrDefault(BuildConfig.BASE_URL + path) else BuildConfig.BASE_URL + path
        web.loadUrl(url)
    }
    BackHandler { if (web.canGoBack()) web.goBack() else nav.popBackStack() }
    Scaffold(topBar = { BackBar(title) }) { inner ->
        Box(Modifier.fillMaxSize().padding(inner)) {
            AndroidView({ web }, Modifier.fillMaxSize())
            if (progress in 1..99) LinearProgressIndicator({ progress / 100f }, Modifier.fillMaxWidth())
        }
    }
}
