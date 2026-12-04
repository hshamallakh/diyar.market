package market.diyar.app

import android.app.Activity
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.os.Build
import android.util.Base64
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.os.BundleCompat
import com.google.android.gms.auth.api.phone.SmsRetriever
import com.google.android.gms.common.api.CommonStatusCodes
import com.google.android.gms.common.api.Status
import java.security.MessageDigest

/**
 * Reads the sign-in code from the SMS the site sends, without the READ_SMS permission:
 *  - SMS Retriever: no tap at all, when the SMS contains this app's 11-character hash (Site admin → Android app);
 *  - SMS User Consent: Android asks "Allow Diyar.market to read this message?" for the one code message.
 * Listening stops after the first code, or after five minutes (Google's limit).
 */
class SmsCodeListener(private val activity: ComponentActivity, private val onCode: (String) -> Unit) {

    private var receiver: BroadcastReceiver? = null
    private var delivered = false

    private val consent = activity.registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        if (r.resultCode == Activity.RESULT_OK) {
            r.data?.getStringExtra(SmsRetriever.EXTRA_SMS_MESSAGE)?.let { deliver(it) }
        }
    }

    fun start() {
        delivered = false
        if (receiver != null) return
        val client = SmsRetriever.getClient(activity)
        client.startSmsRetriever()
        client.startSmsUserConsent(null)
        val r = object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) {
                if (intent.action != SmsRetriever.SMS_RETRIEVED_ACTION) return
                val extras = intent.extras ?: return
                val status = BundleCompat.getParcelable(extras, SmsRetriever.EXTRA_STATUS, Status::class.java) ?: return
                when (status.statusCode) {
                    CommonStatusCodes.SUCCESS -> {
                        val ask = BundleCompat.getParcelable(extras, SmsRetriever.EXTRA_CONSENT_INTENT, Intent::class.java)
                        if (ask != null) {
                            if (!delivered && isFromPlayServices(ask)) {
                                runCatching { consent.launch(ask) }
                            }
                        } else {
                            extras.getString(SmsRetriever.EXTRA_SMS_MESSAGE)?.let { deliver(it) }
                        }
                    }
                    CommonStatusCodes.TIMEOUT -> stop()
                }
            }
        }
        ContextCompat.registerReceiver(activity, r, IntentFilter(SmsRetriever.SMS_RETRIEVED_ACTION),
            SmsRetriever.SEND_PERMISSION, null, ContextCompat.RECEIVER_EXPORTED)
        receiver = r
    }

    fun stop() {
        receiver?.let { runCatching { activity.unregisterReceiver(it) } }
        receiver = null
    }

    private fun deliver(message: String) {
        if (delivered) return
        extractCode(message)?.let { delivered = true; stop(); onCode(it) }
    }

    /** Only open the consent screen if it really belongs to Google Play services and grants nothing (no intent redirection). */
    private fun isFromPlayServices(i: Intent): Boolean {
        val target = i.resolveActivity(activity.packageManager) ?: return false
        val grants = Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION or
            Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION or Intent.FLAG_GRANT_PREFIX_URI_PERMISSION
        return target.packageName == "com.google.android.gms" && (i.flags and grants) == 0
    }

    companion object {
        private val LAST_LINE = Regex("""#([A-Za-z0-9-]{4,12})\s*$""")
        private val ANY = Regex("""\b([A-Z0-9]{4}-[A-Z0-9]{4}|\d{4,8})\b""")

        /** "@pm.wf1.com #123456" on the last line (the site's format); otherwise the first code-looking word. */
        fun extractCode(sms: String): String? {
            val last = sms.trim().lines().lastOrNull().orEmpty()
            LAST_LINE.find(last)?.let { return it.groupValues[1] }
            return ANY.find(sms)?.groupValues?.get(1)
        }

        /** The 11-character hash Google's SMS Retriever looks for; depends on the package name and the signing key. */
        @Suppress("DEPRECATION")
        fun appHash(ctx: Context): String = runCatching {
            val pm = ctx.packageManager
            val sig = if (Build.VERSION.SDK_INT >= 28) {
                pm.getPackageInfo(ctx.packageName, PackageManager.GET_SIGNING_CERTIFICATES).signingInfo!!.apkContentsSigners[0]
            } else {
                pm.getPackageInfo(ctx.packageName, PackageManager.GET_SIGNATURES).signatures!![0]
            }
            val md = MessageDigest.getInstance("SHA-256")
            md.update("${ctx.packageName} ${sig.toCharsString()}".toByteArray(Charsets.UTF_8))
            Base64.encodeToString(md.digest().copyOfRange(0, 9), Base64.NO_PADDING or Base64.NO_WRAP).substring(0, 11)
        }.getOrDefault("—")
    }
}
