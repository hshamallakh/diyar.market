package market.diyar.app.ui

import android.content.Context
import android.content.Intent
import android.webkit.MimeTypeMap
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.Request
import java.io.File

/** Downloads one of the member's own files (with their sign-in) and opens it in a viewer app. */
suspend fun openFile(ctx: Context, url: String, name: String): Boolean {
    val dir = File(ctx.cacheDir, "files").apply { mkdirs() }
    val safe = name.replace(Regex("[^\\w.\\- ]"), "_").take(120).ifBlank { "file" }
    val f = File(dir, safe)
    val ok = withContext(Dispatchers.IO) {
        runCatching {
            api.http.newCall(Request.Builder().url(url).build()).execute().use { r ->
                if (!r.isSuccessful) return@runCatching false
                f.outputStream().use { out -> r.body!!.byteStream().copyTo(out) }
                true
            }
        }.getOrDefault(false)
    }
    if (!ok) return false
    val uri = FileProvider.getUriForFile(ctx, ctx.packageName + ".files", f)
    val type = MimeTypeMap.getSingleton().getMimeTypeFromExtension(f.extension.lowercase()) ?: "application/octet-stream"
    val i = Intent(Intent.ACTION_VIEW).setDataAndType(uri, type).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    return runCatching { ctx.startActivity(Intent.createChooser(i, name).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); true }.getOrDefault(false)
}
