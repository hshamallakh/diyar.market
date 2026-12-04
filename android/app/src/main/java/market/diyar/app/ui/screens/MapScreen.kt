package market.diyar.app.ui.screens

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.BitmapDrawable
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import market.diyar.app.R
import market.diyar.app.data.Card
import market.diyar.app.data.MapRes
import market.diyar.app.ui.LoadBox
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.api
import market.diyar.app.ui.foreign
import market.diyar.app.ui.rememberLoad
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.BoundingBox
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.CustomZoomButtonsController
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.Marker

/** OpenStreetMap with a price tag on each home. */
@Composable
fun OsmMap(points: List<Card>, modifier: Modifier = Modifier, interactive: Boolean = true, zoom: Double = 6.0,
           onPick: (Card) -> Unit = {}) {
    val ctx = LocalContext.current
    val density = LocalDensity.current.density
    val primary = MaterialTheme.colorScheme.primary
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val map = remember {
        MapView(ctx).apply {
            setTileSource(TileSourceFactory.MAPNIK)
            setMultiTouchControls(interactive)
            zoomController.setVisibility(if (interactive) CustomZoomButtonsController.Visibility.SHOW_AND_FADEOUT else CustomZoomButtonsController.Visibility.NEVER)
            if (!interactive) setOnTouchListener { _, _ -> true }
            controller.setZoom(zoom)
            controller.setCenter(GeoPoint(27.5, 30.8))
            minZoomLevel = 4.0
        }
    }
    DisposableEffect(lifecycle) {
        val obs = LifecycleEventObserver { _, e ->
            if (e == Lifecycle.Event.ON_RESUME) map.onResume()
            if (e == Lifecycle.Event.ON_PAUSE) map.onPause()
        }
        lifecycle.addObserver(obs)
        onDispose { lifecycle.removeObserver(obs); map.onDetach() }
    }
    AndroidView({ map }, modifier) { m ->
        m.overlays.clear()
        val pts = points.filter { it.lat != null && it.lon != null }
        pts.forEach { c ->
            Marker(m).apply {
                position = GeoPoint(c.lat!!, c.lon!!)
                icon = BitmapDrawable(ctx.resources, priceTag(foreign(c.sym, c.price_foreign), density, primary.toArgb()))
                setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM)
                setOnMarkerClickListener { _, _ -> onPick(c); true }
                m.overlays.add(this)
            }
        }
        if (pts.size == 1) {
            m.controller.setZoom(zoom); m.controller.setCenter(GeoPoint(pts[0].lat!!, pts[0].lon!!))
        } else if (pts.size > 1 && interactive) {
            val box = BoundingBox.fromGeoPointsSafe(pts.map { GeoPoint(it.lat!!, it.lon!!) })
            m.post { runCatching { m.zoomToBoundingBox(box.increaseByScale(1.3f), false, 60) } }
        }
        m.invalidate()
    }
}

private fun priceTag(text: String, d: Float, color: Int): Bitmap {
    val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 13 * d; typeface = Typeface.DEFAULT_BOLD; this.color = android.graphics.Color.WHITE }
    val w = p.measureText(text) + 20 * d
    val h = 28 * d
    val bmp = Bitmap.createBitmap(w.toInt(), (h + 7 * d).toInt(), Bitmap.Config.ARGB_8888)
    val c = Canvas(bmp)
    val bg = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color }
    c.drawRoundRect(RectF(0f, 0f, w, h), 14 * d, 14 * d, bg)
    val path = android.graphics.Path().apply { moveTo(w / 2 - 6 * d, h - 1); lineTo(w / 2, h + 7 * d); lineTo(w / 2 + 6 * d, h - 1); close() }
    c.drawPath(path, bg)
    c.drawText(text, 10 * d, h / 2 + 5 * d, p)
    return bmp
}

@Composable
fun MapScreen() {
    val nav = LocalNav.current
    val st = rememberLoad { api.getAs<MapRes>("map/") }
    var picked by remember { mutableStateOf<Card?>(null) }
    Scaffold { inner ->
        LoadBox(st, Modifier.padding(inner)) { res ->
            Box(Modifier.fillMaxSize().padding(inner)) {
                OsmMap(res.points, Modifier.fillMaxSize()) { picked = it }
                Text(stringResource(R.string.map_n, res.points.size), Modifier.align(Alignment.TopCenter).padding(12.dp)
                    .then(Modifier), style = MaterialTheme.typography.labelLarge)
                AnimatedVisibility(picked != null, Modifier.align(Alignment.BottomCenter)) {
                    picked?.let { c ->
                        Column(Modifier.fillMaxWidth().padding(16.dp)) {
                            ListingCard(c, compact = true, onOpen = { nav.navigate("listing/${c.id}") })
                        }
                    }
                }
                Text("© OpenStreetMap", Modifier.align(Alignment.BottomEnd).padding(4.dp), style = MaterialTheme.typography.labelMedium)
            }
        }
    }
}
