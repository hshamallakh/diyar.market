package market.diyar.app

import kotlinx.coroutines.flow.MutableSharedFlow

/** Hands sign-in codes read from SMS (by [SmsCodeListener], owned by the activity) to the sign-in screen. */
object SmsBus {
    val codes = MutableSharedFlow<String>(extraBufferCapacity = 1)
    var listener: SmsCodeListener? = null
    fun start() = listener?.start()
    fun stop() = listener?.stop()
}
