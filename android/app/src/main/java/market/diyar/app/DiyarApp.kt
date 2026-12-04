package market.diyar.app

import android.app.Application
import coil3.ImageLoader
import coil3.PlatformContext
import coil3.SingletonImageLoader
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import coil3.request.crossfade
import market.diyar.app.data.Api
import market.diyar.app.data.Prefs
import market.diyar.app.data.Session
import market.diyar.app.work.PollWorker

class DiyarApp : Application(), SingletonImageLoader.Factory {
    lateinit var session: Session
    lateinit var api: Api
    lateinit var prefs: Prefs

    override fun onCreate() {
        super.onCreate()
        instance = this
        session = Session(this)
        prefs = Prefs(this)
        api = Api(this, session)
        org.osmdroid.config.Configuration.getInstance().userAgentValue = "DiyarApp/${BuildConfig.VERSION_NAME}"
        runCatching { PollWorker.schedule(this) }
    }

    // Pictures (including the owner's private photos) load through the same client, so they carry the sign-in token.
    override fun newImageLoader(context: PlatformContext): ImageLoader = ImageLoader.Builder(context)
        .components { add(OkHttpNetworkFetcherFactory(callFactory = { api.http })) }
        .crossfade(true)
        .build()

    companion object { lateinit var instance: DiyarApp }
}
