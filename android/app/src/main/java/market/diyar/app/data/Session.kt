package market.diyar.app.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * The sign-in token, kept encrypted with a key that never leaves this phone's Android Keystore.
 * Signed in once, the member stays signed in until they sign out (or the site ends the session).
 */
class Session(ctx: Context) {
    private val prefs = ctx.getSharedPreferences("session", Context.MODE_PRIVATE)
    private val _signedIn = MutableStateFlow(false)
    val signedIn: StateFlow<Boolean> = _signedIn
    @Volatile var token: String? = null
        private set

    init {
        token = runCatching { prefs.getString("t", null)?.let { decrypt(it) } }.getOrNull()
        _signedIn.value = token != null
    }

    fun save(t: String) {
        token = t
        // If the phone's keystore is unavailable the key is kept in memory only (signed in until the app closes).
        runCatching { prefs.edit().putString("t", encrypt(t)).apply() }
        _signedIn.value = true
    }

    fun clear() {
        token = null
        prefs.edit().remove("t").apply()
        _signedIn.value = false
    }

    /** The site no longer accepts the token (signed out elsewhere, password changed, account suspended). */
    fun expired() = clear()

    private fun key(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getEntry(ALIAS, null) as? KeyStore.SecretKeyEntry)?.let { return it.secretKey }
        val g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        g.init(KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).build())
        return g.generateKey()
    }

    private fun encrypt(s: String): String {
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.ENCRYPT_MODE, key())
        val out = c.iv + c.doFinal(s.toByteArray(Charsets.UTF_8))
        return Base64.encodeToString(out, Base64.NO_WRAP)
    }

    private fun decrypt(s: String): String {
        val all = Base64.decode(s, Base64.NO_WRAP)
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, all, 0, 12))
        return String(c.doFinal(all, 12, all.size - 12), Charsets.UTF_8)
    }

    companion object { private const val ALIAS = "diyar_session" }
}

/** Small things the app remembers on this phone: the homes being compared and the last message seen. */
class Prefs(ctx: Context) {
    private val p = ctx.getSharedPreferences("prefs", Context.MODE_PRIVATE)
    private val _compare = MutableStateFlow(p.getString("compare", "")!!.split(",").filter { it.isNotBlank() })
    val compare: StateFlow<List<String>> = _compare

    fun toggleCompare(id: String, max: Int): Boolean {
        val l = _compare.value.toMutableList()
        if (id in l) l.remove(id) else { if (l.size >= max) return false; l.add(id) }
        _compare.value = l
        p.edit().putString("compare", l.joinToString(",")).apply()
        return true
    }

    fun clearCompare() { _compare.value = emptyList(); p.edit().remove("compare").apply() }

    var lastMessage: Int
        get() = p.getInt("last_msg", -1)
        set(v) = p.edit().putInt("last_msg", v).apply()

    var lastDueNotified: String
        get() = p.getString("last_due", "")!!
        set(v) = p.edit().putString("last_due", v).apply()

    var askedNotifications: Boolean
        get() = p.getBoolean("asked_notif", false)
        set(v) = p.edit().putBoolean("asked_notif", v).apply()
}
