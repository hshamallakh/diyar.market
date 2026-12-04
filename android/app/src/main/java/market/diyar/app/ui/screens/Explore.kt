package market.diyar.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bathtub
import androidx.compose.material.icons.filled.Bed
import androidx.compose.material.icons.automirrored.filled.CompareArrows
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.FavoriteBorder
import androidx.compose.material.icons.filled.HomeWork
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.SquareFoot
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MenuAnchorType
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import kotlinx.coroutines.launch
import kotlinx.serialization.Serializable
import market.diyar.app.R
import market.diyar.app.data.Card
import market.diyar.app.data.KV
import market.diyar.app.data.Meta
import market.diyar.app.data.Page
import market.diyar.app.ui.Bad
import market.diyar.app.ui.Brand
import market.diyar.app.ui.Empty
import market.diyar.app.ui.ErrorBox
import market.diyar.app.ui.Gold
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.LocalSnack
import market.diyar.app.ui.Pill
import market.diyar.app.ui.api
import market.diyar.app.ui.app
import market.diyar.app.ui.egp
import market.diyar.app.ui.foreign
import market.diyar.app.ui.num

@Serializable
data class Filters(
    val q: String = "", val region: String = "", val city: String = "", val type: String = "", val pmin: String = "", val pmax: String = "",
    val beds: String = "", val smin: String = "", val sort: String = "new", val deals: Boolean = false, val ready: Boolean = false,
    val building: Boolean = false, val saved: Boolean = false, val clean: Boolean = false, val finishing: String = "", val furnishing: String = "",
    val seller: String = "",
) {
    fun query(page: Int) = mapOf("q" to q, "region" to region, "city" to city, "type" to type, "pmin" to pmin, "pmax" to pmax, "beds" to beds,
        "smin" to smin, "sort" to sort, "deals" to if (deals) "1" else null, "handover" to if (ready) "ready" else if (building) "building" else null,
        "saved" to if (saved) "1" else null, "clean" to if (clean) "1" else null, "finishing" to finishing, "furnishing" to furnishing,
        "seller" to seller, "page" to page.toString())

    val count: Int get() = listOf(region, city, type, pmin, pmax, beds, smin, finishing, furnishing, seller).count { it.isNotBlank() } +
        listOf(deals, ready, building, clean).count { it }
}

/** Remembered across screens so the search stays as the visitor left it. */
object ExploreState { var filters = mutableStateOf(Filters()); var meta: Meta? = null }

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ExploreScreen(savedOnly: Boolean = false) {
    val nav = LocalNav.current
    val snack = LocalSnack.current
    val scope = rememberCoroutineScope()
    val savedState = remember { mutableStateOf(Filters(saved = true)) }
    var filters by if (savedOnly) savedState else ExploreState.filters
    var meta by remember { mutableStateOf(ExploreState.meta) }
    val items = remember(filters) { mutableStateListOf<Card>() }
    var page by remember(filters) { mutableStateOf(0) }
    var more by remember(filters) { mutableStateOf(true) }
    var total by remember(filters) { mutableStateOf(0) }
    var loading by remember(filters) { mutableStateOf(false) }
    var error by remember(filters) { mutableStateOf<Throwable?>(null) }
    var refreshing by remember { mutableStateOf(false) }
    var showFilters by remember { mutableStateOf(false) }
    var search by rememberSaveable { mutableStateOf(filters.q) }
    val compare by app.prefs.compare.collectAsState()
    val signedIn by app.session.signedIn.collectAsState()
    val list = rememberLazyListState()

    suspend fun loadMore(reset: Boolean = false) {
        if (loading) return
        loading = true
        try {
            val next = if (reset) 1 else page + 1
            val p: Page = api.getAs("listings/", filters.query(next))
            if (reset) items.clear()
            items.addAll(p.items); page = p.page; more = p.more; total = p.total; error = null
        } catch (e: Exception) { error = e }
        loading = false
    }

    LaunchedEffect(Unit) { if (meta == null) runCatching { api.getAs<Meta>("meta/") }.getOrNull()?.let { meta = it; ExploreState.meta = it } }
    LaunchedEffect(filters) { loadMore(reset = true) }
    LaunchedEffect(list, filters) {
        snapshotFlow { list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0 }.collect { last ->
            if (more && !loading && error == null && last >= items.size - 3 && items.isNotEmpty()) loadMore()
        }
    }

    fun toggleSave(c: Card) {
        if (!signedIn) { nav.navigate("signin"); return }
        scope.launch {
            runCatching { api.post("listings/${c.id}/save/") }.onSuccess {
                val i = items.indexOfFirst { it.id == c.id }
                if (i >= 0) items[i] = items[i].copy(saved = !c.saved)
            }.onFailure { snack.showSnackbar(it.message ?: "") }
        }
    }

    val compareFull = stringResource(R.string.compare_full)
    Scaffold(
        floatingActionButton = {
            if (compare.isNotEmpty()) ExtendedFloatingActionButton(
                onClick = { nav.navigate("compare") }, icon = { Icon(Icons.AutoMirrored.Filled.CompareArrows, null) },
                text = { Text(stringResource(R.string.compare_n, compare.size)) })
        },
    ) { inner ->
        Column(Modifier.fillMaxSize().padding(inner)) {
            if (!savedOnly) {
                Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 8.dp, top = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    androidx.compose.runtime.CompositionLocalProvider(androidx.compose.ui.platform.LocalLayoutDirection provides androidx.compose.ui.unit.LayoutDirection.Ltr) {
                        Row {          // the brand name always reads left to right
                            Text("Diyar", style = MaterialTheme.typography.titleLarge)
                            Text(".market", style = MaterialTheme.typography.titleLarge, color = Brand)
                        }
                    }
                }
            }
            Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = search, onValueChange = { search = it }, modifier = Modifier.weight(1f), singleLine = true,
                    placeholder = { Text(stringResource(R.string.search_hint)) }, leadingIcon = { Icon(Icons.Default.Search, null) },
                    shape = RoundedCornerShape(28.dp), keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                    keyboardActions = KeyboardActions(onSearch = { filters = filters.copy(q = search.trim()) }),
                )
                Spacer(Modifier.width(4.dp))
                BadgedBox(badge = { if (filters.count > 0) Badge { Text("${filters.count}") } }) {
                    IconButton(onClick = { showFilters = true }) { Icon(Icons.Default.Tune, stringResource(R.string.filters)) }
                }
            }
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                item { FilterChip(filters.deals, { filters = filters.copy(deals = !filters.deals) }, { Text(stringResource(R.string.chip_deals)) }) }
                item { FilterChip(filters.ready, { filters = filters.copy(ready = !filters.ready, building = false) }, { Text(stringResource(R.string.chip_ready)) }) }
                item { FilterChip(filters.clean, { filters = filters.copy(clean = !filters.clean) }, { Text(stringResource(R.string.chip_clean)) }) }
                items(meta?.regions.orEmpty()) { r ->
                    FilterChip(filters.region == r.k, { filters = filters.copy(region = if (filters.region == r.k) "" else r.k, city = "") },
                               { Text(r.v.substringBefore(" (")) })
                }
            }
            Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(if (loading && items.isEmpty()) "" else stringResource(R.string.n_homes, total), Modifier.weight(1f),
                     style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                SortMenu(meta?.sorts.orEmpty(), filters.sort) { filters = filters.copy(sort = it) }
            }
            PullToRefreshBox(isRefreshing = refreshing, onRefresh = { scope.launch { refreshing = true; loadMore(reset = true); refreshing = false } },
                             modifier = Modifier.fillMaxSize()) {
                when {
                    items.isEmpty() && error != null -> ErrorBox(error, { scope.launch { loadMore(reset = true) } })
                    items.isEmpty() && loading -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
                    items.isEmpty() -> LazyColumn { item {
                        Empty(Icons.Default.HomeWork, stringResource(if (savedOnly) R.string.no_saved else R.string.no_results),
                              stringResource(if (savedOnly) R.string.no_saved_body else R.string.no_results_body)) {
                            if (!savedOnly && filters.count > 0) TextButton({ filters = Filters(sort = filters.sort) }) { Text(stringResource(R.string.clear_filters)) }
                        }
                    } }
                    else -> LazyColumn(state = list, contentPadding = PaddingValues(16.dp, 8.dp, 16.dp, 96.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                        items(items, key = { it.id }) { c ->
                            ListingCard(c, inCompare = c.id in compare, onOpen = { nav.navigate("listing/${c.id}") }, onSave = { toggleSave(c) },
                                        onCompare = { if (!app.prefs.toggleCompare(c.id, 4)) scope.launch { snack.showSnackbar(compareFull) } })
                        }
                        if (loading) item { Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() } }
                    }
                }
            }
        }
    }
    if (showFilters) FilterSheet(meta, filters, onDismiss = { showFilters = false }) { filters = it.copy(q = search.trim()); showFilters = false }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SortMenu(sorts: List<KV>, value: String, onPick: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        TextButton(onClick = { open = true }) { Text(sorts.firstOrNull { it.k == value }?.v ?: stringResource(R.string.sort)) }
        androidx.compose.material3.DropdownMenu(open, { open = false }) {
            sorts.forEach { s -> DropdownMenuItem(text = { Text(s.v) }, onClick = { onPick(s.k); open = false }) }
        }
    }
}

@Composable
fun ListingCard(c: Card, inCompare: Boolean = false, compact: Boolean = false, onOpen: () -> Unit, onSave: (() -> Unit)? = null,
                onCompare: (() -> Unit)? = null) {
    Card(Modifier.fillMaxWidth().clickable(onClick = onOpen), shape = RoundedCornerShape(18.dp),
         colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface), border = CardDefaults.outlinedCardBorder()) {
        Box(Modifier.fillMaxWidth().aspectRatio(if (compact) 1.6f else 1.45f).background(MaterialTheme.colorScheme.surfaceVariant)) {
            if (c.photo.isNotBlank()) AsyncImage(c.photo, c.title, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
            else Icon(Icons.Default.HomeWork, null, Modifier.size(64.dp).align(Alignment.Center), tint = MaterialTheme.colorScheme.outline)
            Row(Modifier.padding(10.dp).align(Alignment.TopStart), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                if (c.featured) Pill(stringResource(R.string.featured), Gold, Color.Black)
                if (c.discount_pct > 0) Pill("\u2066−${num(c.discount_pct)}%\u2069", Bad, Color.White)
                if (c.ready) Pill(stringResource(R.string.ready), Color(0xFF1E8E4E), Color.White)
            }
            if (onSave != null) Box(Modifier.padding(8.dp).align(Alignment.TopEnd).size(40.dp).clip(CircleShape).background(Color(0x66000000))
                .clickable(onClick = onSave), contentAlignment = Alignment.Center) {
                Icon(if (c.saved) Icons.Default.Favorite else Icons.Default.FavoriteBorder, stringResource(R.string.save),
                     tint = if (c.saved) Color(0xFFFF5A5F) else Color.White)
            }
            if (c.illustrative) Text(stringResource(R.string.illustrative), Modifier.align(Alignment.BottomStart).padding(8.dp)
                .background(Color(0x88000000), RoundedCornerShape(6.dp)).padding(horizontal = 6.dp, vertical = 2.dp),
                style = MaterialTheme.typography.labelMedium, color = Color.White)
        }
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.Bottom) {
                Text(foreign(c.sym, c.price_foreign), style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.primary)
                if (c.discount_pct > 0) {
                    Spacer(Modifier.width(8.dp))
                    Text(foreign(c.sym, c.before_foreign), style = MaterialTheme.typography.bodySmall, textDecoration = TextDecoration.LineThrough,
                         color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.weight(1f))
                Text(egp(c.price), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Spacer(Modifier.height(4.dp))
            Text(c.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
            val place = listOf(c.development, c.city).filter { it.isNotBlank() }.distinct().joinToString(" · ")
            if (place.isNotBlank()) Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Default.LocationOn, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(place, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            Spacer(Modifier.height(8.dp))
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                if (c.beds > 0) Fact(Icons.Default.Bed, stringResource(R.string.n_beds, c.beds))
                if (c.baths > 0) Fact(Icons.Default.Bathtub, stringResource(R.string.n_baths, c.baths))
                if (c.size > 0) Fact(Icons.Default.SquareFoot, stringResource(R.string.n_m2, num(c.size)))
                Spacer(Modifier.weight(1f))
                if (onCompare != null) IconButton(onClick = onCompare, Modifier.size(36.dp)) {
                    Icon(Icons.AutoMirrored.Filled.CompareArrows, stringResource(R.string.compare),
                         tint = if (inCompare) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            if (!c.ready && c.delivery.isNotBlank()) Text(stringResource(R.string.delivery_x, c.delivery), style = MaterialTheme.typography.bodySmall,
                                                         color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
fun Fact(icon: androidx.compose.ui.graphics.vector.ImageVector, text: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.width(4.dp))
        Text(text, style = MaterialTheme.typography.bodyMedium)
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun FilterSheet(meta: Meta?, start: Filters, onDismiss: () -> Unit, onApply: (Filters) -> Unit) {
    var f by remember { mutableStateOf(start) }
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)) {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).navigationBarsPadding()) {
            Text(stringResource(R.string.filters), style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(12.dp))
            Picker(stringResource(R.string.region), listOf(KV("", stringResource(R.string.all_egypt))) + meta?.regions.orEmpty(), f.region) {
                f = f.copy(region = it, city = "")
            }
            val cities = meta?.regions?.firstOrNull { it.k == f.region }?.cities.orEmpty()
            if (cities.isNotEmpty()) Picker(stringResource(R.string.city), listOf(KV("", stringResource(R.string.any))) + cities.map { KV(it, it) }, f.city) {
                f = f.copy(city = it)
            }
            Picker(stringResource(R.string.type), listOf(KV("", stringResource(R.string.any))) + meta?.kinds.orEmpty(), f.type) { f = f.copy(type = it) }
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                NumField(stringResource(R.string.min_price), f.pmin, Modifier.weight(1f)) { f = f.copy(pmin = it) }
                NumField(stringResource(R.string.max_price), f.pmax, Modifier.weight(1f)) { f = f.copy(pmax = it) }
            }
            Text(stringResource(R.string.prices_in_egp), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(12.dp))
            Text(stringResource(R.string.min_beds), style = MaterialTheme.typography.titleSmall)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf("", "1", "2", "3", "4", "5").forEach { b ->
                    FilterChip(f.beds == b, { f = f.copy(beds = b) }, { Text(if (b.isEmpty()) stringResource(R.string.any) else "$b+") })
                }
            }
            Spacer(Modifier.height(8.dp))
            NumField(stringResource(R.string.min_size), f.smin, Modifier.fillMaxWidth()) { f = f.copy(smin = it) }
            Spacer(Modifier.height(8.dp))
            Picker(stringResource(R.string.finishing), listOf(KV("", stringResource(R.string.any))) + meta?.finishings.orEmpty(), f.finishing) { f = f.copy(finishing = it) }
            Picker(stringResource(R.string.furniture), listOf(KV("", stringResource(R.string.any))) + meta?.furnishings.orEmpty(), f.furnishing) { f = f.copy(furnishing = it) }
            Check(stringResource(R.string.chip_deals), f.deals) { f = f.copy(deals = it) }
            Check(stringResource(R.string.ready_now), f.ready) { f = f.copy(ready = it, building = if (it) false else f.building) }
            Check(stringResource(R.string.off_plan), f.building) { f = f.copy(building = it, ready = if (it) false else f.ready) }
            Check(stringResource(R.string.no_mortgage), f.clean) { f = f.copy(clean = it) }
            Spacer(Modifier.height(12.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                androidx.compose.material3.OutlinedButton({ f = Filters(sort = f.sort, saved = f.saved) }, Modifier.weight(1f)) { Text(stringResource(R.string.clear)) }
                androidx.compose.material3.Button({ onApply(f) }, Modifier.weight(1f)) { Text(stringResource(R.string.show_homes)) }
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
fun Check(label: String, value: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().clickable { onChange(!value) }.padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
        Checkbox(value, onChange)
        Text(label, style = MaterialTheme.typography.bodyLarge)
    }
}

@Composable
fun NumField(label: String, value: String, modifier: Modifier = Modifier, onChange: (String) -> Unit) {
    OutlinedTextField(value, { v -> onChange(v.filter { it.isDigit() }) }, modifier, label = { Text(label) }, singleLine = true,
                      keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number))
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun Picker(label: String, options: List<KV>, value: String, modifier: Modifier = Modifier.fillMaxWidth().padding(bottom = 10.dp), onPick: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    ExposedDropdownMenuBox(open, { open = it }, modifier) {
        OutlinedTextField(options.firstOrNull { it.k == value }?.v ?: value, {}, readOnly = true, label = { Text(label) },
                          trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(open) },
                          modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable))
        ExposedDropdownMenu(open, { open = false }) {
            options.forEach { o -> DropdownMenuItem(text = { Text(o.v) }, onClick = { onPick(o.k); open = false }) }
        }
    }
}

val FontBold = FontWeight.Bold
