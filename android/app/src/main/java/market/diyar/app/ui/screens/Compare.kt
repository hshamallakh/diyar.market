package market.diyar.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.automirrored.filled.CompareArrows
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import market.diyar.app.R
import market.diyar.app.data.CompareRes
import market.diyar.app.ui.BackBar
import market.diyar.app.ui.Empty
import market.diyar.app.ui.LoadBox
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.api
import market.diyar.app.ui.app
import market.diyar.app.ui.rememberLoad

@Composable
fun CompareScreen() {
    val nav = LocalNav.current
    val ids by app.prefs.compare.collectAsState()
    Scaffold(topBar = {
        BackBar(stringResource(R.string.compare_homes)) {
            if (ids.isNotEmpty()) TextButton({ app.prefs.clearCompare() }) { Text(stringResource(R.string.clear)) }
        }
    }) { inner ->
        if (ids.isEmpty()) {
            Column(Modifier.padding(inner)) { Empty(Icons.AutoMirrored.Filled.CompareArrows, stringResource(R.string.compare_empty), stringResource(R.string.compare_empty_body)) }
            return@Scaffold
        }
        val st = rememberLoad(ids) { api.getAs<CompareRes>("listings/compare/", mapOf("ids" to ids.joinToString(","))) }
        LoadBox(st, Modifier.padding(inner)) { res ->
            val h = rememberScrollState()
            val colW = 170.dp
            val labelW = 120.dp
            Column(Modifier.fillMaxSize().padding(inner).verticalScroll(rememberScrollState())) {
                Row(Modifier.padding(start = labelW + 16.dp).horizontalScroll(h)) {
                    res.items.forEach { it2 ->
                        Column(Modifier.width(colW).padding(8.dp).clickable { nav.navigate("listing/${it2.id}") }) {
                            Box {
                                AsyncImage(it2.photo, null, Modifier.fillMaxWidth().height(100.dp).clip(RoundedCornerShape(10.dp))
                                    .background(MaterialTheme.colorScheme.surfaceVariant), contentScale = ContentScale.Crop)
                                IconButton({ app.prefs.toggleCompare(it2.id, 99) }, Modifier.size(32.dp)) {
                                    Icon(Icons.Default.Close, stringResource(R.string.remove), tint = androidx.compose.ui.graphics.Color.White)
                                }
                            }
                            Text(it2.title, style = MaterialTheme.typography.titleSmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
                res.labels.forEach { (key, label) ->
                    HorizontalDivider()
                    Row(Modifier.padding(start = 16.dp)) {
                        Text(label, Modifier.width(labelW).padding(vertical = 10.dp), style = MaterialTheme.typography.bodySmall,
                             color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Row(Modifier.horizontalScroll(h)) {
                            res.items.forEach { i -> Text(i.rows[key] ?: "—", Modifier.width(colW).padding(8.dp, 10.dp), style = MaterialTheme.typography.bodyMedium) }
                        }
                    }
                }
                Spacer(Modifier.height(32.dp))
            }
        }
    }
}
