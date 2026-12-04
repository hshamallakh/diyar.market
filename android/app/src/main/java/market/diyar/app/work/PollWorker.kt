package market.diyar.app.work

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import market.diyar.app.BuildConfig
import market.diyar.app.DiyarApp
import market.diyar.app.MainActivity
import market.diyar.app.R
import market.diyar.app.data.Poll
import java.time.LocalDate
import java.util.concurrent.TimeUnit

/** Every 15 minutes or so (Android decides): new messages and payments falling due, shown as notifications. */
class PollWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    override suspend fun doWork(): Result {
        val app = applicationContext as DiyarApp
        if (app.session.token == null) return Result.success()
        val prefs = app.prefs
        val since = prefs.lastMessage
        val p = runCatching { app.api.getAs<Poll>("poll/", mapOf("since" to if (since < 0) "0" else since.toString())) }.getOrElse { return Result.retry() }
        if (since >= 0) p.messages.takeLast(3).forEach { m ->
            notify(m.id, applicationContext.getString(R.string.notif_message_title, m.sender), m.body.ifBlank { m.kind } + "\n" + m.title,
                   "/messages/${m.thread}/", CH_MESSAGES)
        }
        prefs.lastMessage = p.latest
        val today = LocalDate.now().toString()
        if (prefs.lastDueNotified != today && (p.soon.isNotEmpty() || p.overdue > 0)) {
            prefs.lastDueNotified = today
            val first = p.soon.firstOrNull()
            val text = if (p.overdue > 0) applicationContext.getString(R.string.notif_overdue, p.overdue.toString())
                       else applicationContext.getString(R.string.notif_soon, first?.property ?: "", (first?.days ?: 0).toString())
            if (p.overdue > 0 || (first?.days ?: 99) in listOf(0, 1, 3, 7, 14)) notify(9_000_001, applicationContext.getString(R.string.notif_payments_title), text, "/app/", CH_PAYMENTS)
        }
        return Result.success()
    }

    private fun notify(id: Int, title: String, text: String, path: String, channel: String) {
        val ctx = applicationContext
        if (Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        channels(ctx)
        val open = Intent(ctx, MainActivity::class.java).setData(Uri.parse(BuildConfig.BASE_URL + path)).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
        val pi = PendingIntent.getActivity(ctx, id, open, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = NotificationCompat.Builder(ctx, channel).setSmallIcon(R.drawable.ic_notification).setContentTitle(title).setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text)).setContentIntent(pi).setAutoCancel(true)
            .setColor(0xFF2A78D6.toInt()).build()
        runCatching { NotificationManagerCompat.from(ctx).notify(id, n) }
    }

    companion object {
        const val CH_MESSAGES = "messages"
        const val CH_PAYMENTS = "payments"

        fun channels(ctx: Context) {
            if (Build.VERSION.SDK_INT < 26) return
            val nm = ctx.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel(CH_MESSAGES, ctx.getString(R.string.ch_messages), NotificationManager.IMPORTANCE_HIGH))
            nm.createNotificationChannel(NotificationChannel(CH_PAYMENTS, ctx.getString(R.string.ch_payments), NotificationManager.IMPORTANCE_DEFAULT))
        }

        fun schedule(ctx: Context) {
            val req = PeriodicWorkRequestBuilder<PollWorker>(15, TimeUnit.MINUTES)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).build()
            WorkManager.getInstance(ctx).enqueueUniquePeriodicWork("poll", ExistingPeriodicWorkPolicy.KEEP, req)
        }
    }
}
