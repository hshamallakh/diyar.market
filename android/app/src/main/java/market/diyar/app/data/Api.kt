package market.diyar.app.data

import android.content.Context
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import market.diyar.app.BuildConfig
import okhttp3.Cache
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okio.BufferedSink
import okio.source
import kotlinx.serialization.serializer
import java.io.File
import java.io.IOException
import java.util.Locale
import java.util.concurrent.TimeUnit

class ApiException(val status: Int, override val message: String, val body: JsonObject? = null) : Exception(message)

/** Talks to the website's /api/v1/. Adds the sign-in token and the app language to every request to our own site. */
class Api(private val ctx: Context, private val session: Session) {

    val json = Json { ignoreUnknownKeys = true; isLenient = true; coerceInputValues = true; explicitNulls = false }
    private val host = BuildConfig.BASE_HOST

    private val auth = Interceptor { chain ->
        val r = chain.request()
        if (r.url.host != host) return@Interceptor chain.proceed(r)
        val b = r.newBuilder()
            .header("Accept-Language", Locale.getDefault().language)
            .header("User-Agent", "DiyarApp/${BuildConfig.VERSION_NAME} (Android ${Build.VERSION.RELEASE}; ${Build.MODEL})")
        session.token?.let { b.header("Authorization", "Bearer $it") }
        val res = chain.proceed(b.build())
        if (res.code == 401 && session.token != null && r.url.encodedPath.startsWith("/api/")) session.expired()
        res
    }

    val http: OkHttpClient = OkHttpClient.Builder()
        .addInterceptor(auth)
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .writeTimeout(120, TimeUnit.SECONDS)
        .cache(Cache(File(ctx.cacheDir, "http"), 50L * 1024 * 1024))
        .build()

    fun url(path: String, query: Map<String, String?> = emptyMap()): String {
        val b = (BuildConfig.BASE_URL + "/api/v1/" + path.trimStart('/')).toHttpUrl().newBuilder()
        query.forEach { (k, v) -> if (!v.isNullOrBlank()) b.addQueryParameter(k, v) }
        return b.build().toString()
    }

    suspend fun raw(req: Request): JsonElement = withContext(Dispatchers.IO) {
        val res = try { http.newCall(req).execute() } catch (e: IOException) { throw ApiException(0, "offline") }
        res.use {
            val text = it.body?.string().orEmpty()
            val el = runCatching { json.parseToJsonElement(text) }.getOrNull()
            if (!it.isSuccessful) {
                val obj = el as? JsonObject
                val msg = obj?.get("error")?.jsonPrimitive?.contentOrNull ?: "HTTP ${it.code}"
                throw ApiException(it.code, msg, obj)
            }
            el ?: throw ApiException(it.code, "Bad response")
        }
    }

    suspend fun get(path: String, query: Map<String, String?> = emptyMap()): JsonElement =
        raw(Request.Builder().url(url(path, query)).header("Cache-Control", "no-cache").get().build())

    suspend fun post(path: String, body: Map<String, Any?> = emptyMap()): JsonElement {
        val obj = JsonObject(body.mapValues { (_, v) ->
            when (v) {
                null -> kotlinx.serialization.json.JsonNull
                is Boolean -> JsonPrimitive(v)
                is Number -> JsonPrimitive(v)
                is JsonElement -> v
                else -> JsonPrimitive(v.toString())
            }
        })
        return raw(Request.Builder().url(url(path)).post(obj.toString().toRequestBody(JSON)).build())
    }

    suspend fun upload(path: String, uris: List<Uri>, fields: Map<String, String> = emptyMap()): JsonElement {
        val mb = MultipartBody.Builder().setType(MultipartBody.FORM)
        fields.forEach { (k, v) -> mb.addFormDataPart(k, v) }
        uris.forEach { u ->
            val name = displayName(u)
            val type = (ctx.contentResolver.getType(u) ?: "application/octet-stream").toMediaType()
            mb.addFormDataPart("files", name, object : RequestBody() {
                override fun contentType() = type
                override fun writeTo(sink: BufferedSink) {
                    ctx.contentResolver.openInputStream(u)?.use { sink.writeAll(it.source()) }
                }
            })
        }
        return raw(Request.Builder().url(url(path)).post(mb.build()).build())
    }

    private fun displayName(u: Uri): String {
        ctx.contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) c.getString(0)?.let { return it }
        }
        return "file-${System.currentTimeMillis()}"
    }

    inline fun <reified T> decode(el: JsonElement): T = json.decodeFromJsonElement(serializer<T>(), el)

    suspend inline fun <reified T> getAs(path: String, query: Map<String, String?> = emptyMap()): T = decode(get(path, query))
    suspend inline fun <reified T> postAs(path: String, body: Map<String, Any?> = emptyMap()): T = decode(post(path, body))

    companion object {
        val JSON = "application/json; charset=utf-8".toMediaType()
        fun errorOf(e: Throwable): String = (e as? ApiException)?.message ?: e.message ?: "Error"
        fun JsonElement.str(key: String): String? = (this as? JsonObject)?.get(key)?.jsonPrimitive?.contentOrNull
        fun JsonElement.obj(key: String): JsonObject? = (this as? JsonObject)?.get(key)?.let { runCatching { it.jsonObject }.getOrNull() }
    }
}
