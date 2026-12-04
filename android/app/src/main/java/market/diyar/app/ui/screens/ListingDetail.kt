package market.diyar.app.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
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
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Chat
import androidx.compose.material.icons.filled.Bathtub
import androidx.compose.material.icons.filled.Bed
import androidx.compose.material.icons.filled.Call
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.automirrored.filled.CompareArrows
import androidx.compose.material.icons.filled.Directions
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.FavoriteBorder
import androidx.compose.material.icons.filled.HomeWork
import androidx.compose.material.icons.filled.Mail
import androidx.compose.material.icons.filled.PictureAsPdf
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.SquareFoot
import androidx.compose.material.icons.filled.Verified
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import coil3.compose.AsyncImage
import kotlinx.coroutines.launch
import market.diyar.app.R
import market.diyar.app.data.Listing
import market.diyar.app.data.Me
import market.diyar.app.data.Photo
import market.diyar.app.ui.Bad
import market.diyar.app.ui.Good
import market.diyar.app.ui.InfoRow
import market.diyar.app.ui.LoadBox
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.LocalSnack
import market.diyar.app.ui.Pill
import market.diyar.app.ui.PrimaryButton
import market.diyar.app.ui.SecondaryButton
import market.diyar.app.ui.Section
import market.diyar.app.ui.Warn
import market.diyar.app.ui.api
import market.diyar.app.ui.app
import market.diyar.app.ui.day
import market.diyar.app.ui.dial
import market.diyar.app.ui.egp
import market.diyar.app.ui.foreign
import market.diyar.app.ui.num
import market.diyar.app.ui.openUrl
import market.diyar.app.ui.rememberCtx
import market.diyar.app.ui.rememberLoad
import market.diyar.app.ui.share
import market.diyar.app.ui.start
import market.diyar.app.ui.whatsapp

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ListingScreen(id: String) {
    val nav = LocalNav.current
    val ctx = rememberCtx()
    val snack = LocalSnack.current
    val scope = rememberCoroutineScope()
    val st = rememberLoad(id) { api.getAs<Listing>("listings/$id/") }
    val signedIn by app.session.signedIn.collectAsState()
    val compare by app.prefs.compare.collectAsState()
    var saved by remember(st.data) { mutableStateOf(st.data?.saved ?: false) }
    var gallery by remember { mutableStateOf<Int?>(null) }
    var enquiry by remember { mutableStateOf(false) }
    val compareFull = stringResource(R.string.compare_full)

    Scaffold { inner ->
        LoadBox(st, Modifier.padding(inner)) { p ->
            Box(Modifier.fillMaxSize()) {
                Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(bottom = 96.dp)) {
                    Gallery(p.photos) { gallery = it }
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            if (p.featured) Pill(stringResource(R.string.featured), market.diyar.app.ui.Gold, Color.Black)
                            if (p.discount_pct > 0) Pill(stringResource(R.string.reduced_x, num(p.discount_pct)), Bad, Color.White)
                            Pill(if (p.ready) stringResource(R.string.ready) else stringResource(R.string.delivery_x, p.delivery.ifBlank { "—" }))
                            if (p.negotiable) Pill(stringResource(R.string.negotiable))
                            Pill(p.ref)
                        }
                        Text(p.title, style = MaterialTheme.typography.headlineSmall)
                        Text(listOf(p.development, p.city, p.region_label.substringBefore(" (")).filter { it.isNotBlank() }.distinct().joinToString(" · "),
                             color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Row(verticalAlignment = Alignment.Bottom) {
                            Text(foreign(p.sym, p.price_foreign), style = MaterialTheme.typography.headlineSmall, color = MaterialTheme.colorScheme.primary)
                            if (p.discount_pct > 0) {
                                Spacer(Modifier.width(8.dp))
                                Text(foreign(p.sym, p.before_foreign), textDecoration = TextDecoration.LineThrough, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                        Text(stringResource(R.string.price_to_owner, egp(p.price)), style = MaterialTheme.typography.bodyMedium)
                        if (p.remaining > 0) Text(stringResource(R.string.plus_remaining, egp(p.remaining)), style = MaterialTheme.typography.bodySmall,
                                                  color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Row(horizontalArrangement = Arrangement.spacedBy(18.dp)) {
                            if (p.beds > 0) Fact(Icons.Default.Bed, stringResource(R.string.n_beds, p.beds))
                            if (p.baths > 0) Fact(Icons.Default.Bathtub, stringResource(R.string.n_baths, p.baths))
                            if (p.size > 0) Fact(Icons.Default.SquareFoot, stringResource(R.string.n_m2, num(p.size)))
                        }
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            AssistChip({
                                if (!signedIn) nav.navigate("signin") else scope.launch {
                                    runCatching { api.post("listings/${p.id}/save/") }.onSuccess { saved = !saved }
                                }
                            }, { Text(stringResource(if (saved) R.string.saved else R.string.save)) },
                                leadingIcon = { Icon(if (saved) Icons.Default.Favorite else Icons.Default.FavoriteBorder, null) })
                            AssistChip({ if (!app.prefs.toggleCompare(p.id, 4)) scope.launch { snack.showSnackbar(compareFull) } },
                                       { Text(stringResource(if (p.id in compare) R.string.in_compare else R.string.compare)) },
                                       leadingIcon = { Icon(Icons.AutoMirrored.Filled.CompareArrows, null) })
                            AssistChip({ share(ctx, "${p.title}\n${p.share_url}") }, { Text(stringResource(R.string.share)) },
                                       leadingIcon = { Icon(Icons.Default.Share, null) })
                            if (p.booklet_url.isNotBlank()) AssistChip({ openUrl(ctx, p.booklet_url) }, { Text(stringResource(R.string.booklet)) },
                                                                       leadingIcon = { Icon(Icons.Default.PictureAsPdf, null) })
                        }
                        if (p.description.isNotBlank()) Section(stringResource(R.string.about_home)) { Text(p.description, style = MaterialTheme.typography.bodyLarge) }
                        Section(stringResource(R.string.whats_it_worth)) {
                            Text(stringResource(R.string.worth_explain), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Spacer(Modifier.height(8.dp))
                            InfoRow(stringResource(R.string.owner_paid), egp(p.value.paid))
                            InfoRow(stringResource(R.string.worth_today), egp(p.value.adjusted) + if (p.value.gain_pct != 0.0) "  (+${num(p.value.gain_pct)}%)" else "")
                            if (p.value.over > 0) InfoRow(stringResource(R.string.over_amount), egp(p.value.over))
                            if (p.value.discount > 0) InfoRow(stringResource(R.string.discount), "−" + egp(p.value.discount), color = Bad)
                            InfoRow(stringResource(R.string.you_pay_owner), egp(p.value.price), strong = true)
                            InfoRow(stringResource(R.string.left_developer), egp(p.value.remaining))
                            InfoRow(stringResource(R.string.total_cost), egp(p.value.total), strong = true)
                        }
                        if (p.plan.installment != null) Section(stringResource(R.string.payment_plan)) {
                            InfoRow(stringResource(R.string.next_installment), egp(p.plan.installment))
                            p.plan.frequency?.let { InfoRow(stringResource(R.string.how_often), freq(it)) }
                            p.plan.years_left?.let { InfoRow(stringResource(R.string.years_left), num(it)) }
                            p.plan.last_due?.let { InfoRow(stringResource(R.string.last_payment), day(it)) }
                        }
                        if (p.facts.isNotEmpty()) Section(stringResource(R.string.details)) { p.facts.forEach { InfoRow(it.k, it.v) } }
                        if (p.units.size > 1 || p.units.any { it.villa_kind.isNotBlank() || it.pool || it.garden }) Section(stringResource(R.string.units)) {
                            p.units.forEach { u ->
                                Text(listOf(u.label, u.type, u.villa_kind).filter { it.isNotBlank() }.joinToString(" · "), style = MaterialTheme.typography.titleSmall)
                                Text(listOfNotNull(u.beds?.let { stringResource(R.string.n_beds, it) }, u.baths?.let { stringResource(R.string.n_baths, it) },
                                                   u.size?.let { stringResource(R.string.n_m2, num(it)) }, if (u.pool) stringResource(R.string.private_pool) else null,
                                                   if (u.garden) stringResource(R.string.garden) else null).joinToString(" · "),
                                     style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Spacer(Modifier.height(8.dp))
                            }
                        }
                        val feats = p.facilities + p.utilities + p.amenities
                        if (feats.isNotEmpty()) Section(stringResource(R.string.features)) {
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) { feats.forEach { Pill(it) } }
                        }
                        if (p.lat != null && p.lon != null) Section(stringResource(R.string.location)) {
                            if (p.address.isNotBlank()) Text(p.address, Modifier.padding(bottom = 8.dp))
                            OsmMap(listOf(market.diyar.app.data.Card(id = p.id, lat = p.lat, lon = p.lon, sym = p.sym, price_foreign = p.price_foreign)),
                                   Modifier.fillMaxWidth().height(200.dp).background(MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(12.dp)),
                                   interactive = false, zoom = 14.0)
                            Spacer(Modifier.height(8.dp))
                            SecondaryButton(stringResource(R.string.directions), Icons.Default.Directions) {
                                start(ctx, Intent(Intent.ACTION_VIEW, Uri.parse("geo:${p.lat},${p.lon}?q=${p.lat},${p.lon}(${Uri.encode(p.title)})")))
                            }
                        }
                        Section(stringResource(R.string.papers)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(if (p.mortgaged || p.disputes) Icons.Default.Warning else Icons.Default.Verified, null,
                                     tint = if (p.mortgaged || p.disputes) Warn else Good)
                                Spacer(Modifier.width(8.dp))
                                Text(when {
                                    p.mortgaged && p.disputes -> stringResource(R.string.has_mortgage_dispute)
                                    p.mortgaged -> stringResource(R.string.has_mortgage)
                                    p.disputes -> stringResource(R.string.has_dispute)
                                    else -> stringResource(R.string.no_mortgage_dispute)
                                })
                            }
                            if (p.legal_notes.isNotBlank()) Text(p.legal_notes, Modifier.padding(top = 8.dp))
                            Text(stringResource(R.string.as_declared), Modifier.padding(top = 8.dp), style = MaterialTheme.typography.bodySmall,
                                 color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Spacer(Modifier.height(8.dp))
                            SecondaryButton(stringResource(R.string.find_solicitor)) { nav.navigate("solicitors") }
                        }
                        if (p.notes.isNotBlank()) Section(stringResource(R.string.notes_buyers)) { Text(p.notes) }
                        Section(stringResource(R.string.seller)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(p.seller.name, style = MaterialTheme.typography.titleMedium)
                                Spacer(Modifier.width(6.dp))
                                Icon(Icons.Default.Verified, stringResource(R.string.seller_verified), tint = Good, modifier = Modifier.size(20.dp))
                            }
                            Text(stringResource(R.string.seller_verified), style = MaterialTheme.typography.bodySmall, color = Good)
                            if (p.seller.phone.isNotBlank()) Row(Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                SecondaryButton(stringResource(R.string.call), Icons.Default.Call) { dial(ctx, p.seller.phone) }
                                SecondaryButton("WhatsApp") { whatsapp(ctx, p.seller.whatsapp.ifBlank { p.seller.phone }) }
                            }
                        }
                        if (p.similar.isNotEmpty()) {
                            Text(stringResource(R.string.similar), style = MaterialTheme.typography.titleMedium)
                            LazyRow(horizontalArrangement = Arrangement.spacedBy(12.dp), contentPadding = PaddingValues(end = 16.dp)) {
                                items(p.similar) { c -> Box(Modifier.width(280.dp)) { ListingCard(c, compact = true, onOpen = { nav.navigate("listing/${c.id}") }) } }
                            }
                        }
                        Text(stringResource(R.string.disclaimer), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                Row(Modifier.statusBarsPadding().padding(8.dp)) {
                    RoundIcon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.back)) { nav.popBackStack() }
                    Spacer(Modifier.weight(1f))
                    RoundIcon(Icons.Default.Share, stringResource(R.string.share)) { share(ctx, "${p.title}\n${p.share_url}") }
                }
                Surface(Modifier.align(Alignment.BottomCenter).fillMaxWidth(), shadowElevation = 8.dp, tonalElevation = 2.dp) {
                    Row(Modifier.navigationBarsPadding().padding(12.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        if (p.own) {
                            Text(stringResource(R.string.your_listing), Modifier.weight(1f).padding(12.dp))
                        } else {
                            SecondaryButton(stringResource(R.string.email_owner), Icons.Default.Mail, Modifier.weight(1f)) { enquiry = true }
                            PrimaryButton(stringResource(R.string.message_owner), Icons.AutoMirrored.Filled.Chat, Modifier.weight(1f)) {
                                if (!signedIn) nav.navigate("signin") else scope.launch {
                                    runCatching { api.post("listings/${p.id}/message/") }.onSuccess {
                                        val t = (it as kotlinx.serialization.json.JsonObject)["thread"].toString()
                                        nav.navigate("thread/$t")
                                    }.onFailure { snack.showSnackbar(it.message ?: "") }
                                }
                            }
                        }
                    }
                }
            }
            gallery?.let { start -> FullGallery(p.photos, start) { gallery = null } }
            if (enquiry) EnquirySheet(p, onDone = { enquiry = false; scope.launch { snack.showSnackbar(it) } }) { enquiry = false }
        }
    }
}

@Composable
fun freq(f: String) = when (f) {
    "monthly" -> stringResource(R.string.monthly)
    "quarterly" -> stringResource(R.string.quarterly)
    "twice a year" -> stringResource(R.string.twice_year)
    else -> stringResource(R.string.yearly)
}

@Composable
fun RoundIcon(icon: androidx.compose.ui.graphics.vector.ImageVector, desc: String, onClick: () -> Unit) {
    Box(Modifier.size(44.dp).background(Color(0x88000000), CircleShape).clickable(onClick = onClick), contentAlignment = Alignment.Center) {
        Icon(icon, desc, tint = Color.White)
    }
}

@Composable
fun Gallery(photos: List<Photo>, onOpen: (Int) -> Unit) {
    if (photos.isEmpty()) {
        Box(Modifier.fillMaxWidth().aspectRatio(1.4f).background(MaterialTheme.colorScheme.surfaceVariant), contentAlignment = Alignment.Center) {
            Icon(Icons.Default.HomeWork, null, Modifier.size(72.dp), tint = MaterialTheme.colorScheme.outline)
        }
        return
    }
    val pager = rememberPagerState { photos.size }
    Box(Modifier.fillMaxWidth().aspectRatio(1.3f)) {
        HorizontalPager(pager, Modifier.fillMaxSize()) { i ->
            AsyncImage(photos[i].url, photos[i].caption, Modifier.fillMaxSize().clickable { onOpen(i) }, contentScale = ContentScale.Crop)
        }
        Text("\u2066${pager.currentPage + 1} / ${photos.size}\u2069", Modifier.align(Alignment.BottomEnd).padding(12.dp)
            .background(Color(0x99000000), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 4.dp),
             color = Color.White, style = MaterialTheme.typography.labelMedium)
        val cur = photos[pager.currentPage]
        if (cur.illustrative || cur.caption.isNotBlank()) Text(
            if (cur.illustrative) stringResource(R.string.illustrative) + if (cur.caption.isNotBlank()) " · ${cur.caption}" else "" else cur.caption,
            Modifier.align(Alignment.BottomStart).padding(12.dp).background(Color(0x99000000), RoundedCornerShape(8.dp)).padding(horizontal = 8.dp, vertical = 4.dp),
            color = Color.White, style = MaterialTheme.typography.labelMedium)
    }
}

@Composable
fun FullGallery(photos: List<Photo>, startAt: Int, onClose: () -> Unit) {
    Dialog(onClose, DialogProperties(usePlatformDefaultWidth = false)) {
        val pager = rememberPagerState(startAt) { photos.size }
        Box(Modifier.fillMaxSize().background(Color.Black)) {
            HorizontalPager(pager, Modifier.fillMaxSize()) { i ->
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    ZoomImage(photos[i].url, photos[i].caption)
                }
            }
            Row(Modifier.statusBarsPadding().padding(8.dp).fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                RoundIcon(Icons.Default.Close, stringResource(R.string.close), onClose)
                Spacer(Modifier.weight(1f))
                Text("\u2066${pager.currentPage + 1} / ${photos.size}\u2069", color = Color.White)
            }
            val cur = photos[pager.currentPage]
            val cap = listOf(cur.caption, if (cur.illustrative) stringResource(R.string.illustrative) else "", cur.credit).filter { it.isNotBlank() }.joinToString(" · ")
            if (cap.isNotBlank()) Text(cap, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(16.dp), color = Color.White)
        }
    }
}

@Composable
fun ZoomImage(url: String, desc: String) {
    var scale by remember { mutableStateOf(1f) }
    var offset by remember { mutableStateOf(androidx.compose.ui.geometry.Offset.Zero) }
    AsyncImage(url, desc, Modifier.fillMaxSize()
        .pointerInput(Unit) {
            detectTapGestures(onDoubleTap = { if (scale > 1f) { scale = 1f; offset = androidx.compose.ui.geometry.Offset.Zero } else scale = 2.5f })
        }
        .pointerInput(Unit) {
            awaitEachGesture {
                awaitFirstDown(requireUnconsumed = false)
                do {
                    val event = awaitPointerEvent()
                    if (event.changes.size > 1 || scale > 1f) {          // pinch, or pan a zoomed photo; otherwise let the pager swipe
                        scale = (scale * event.calculateZoom()).coerceIn(1f, 5f)
                        offset = if (scale == 1f) androidx.compose.ui.geometry.Offset.Zero else offset + event.calculatePan()
                        event.changes.forEach { if (it.positionChanged()) it.consume() }
                    }
                } while (event.changes.any { it.pressed })
            }
        }
        .graphicsLayer(scaleX = scale, scaleY = scale, translationX = offset.x, translationY = offset.y), contentScale = ContentScale.Fit)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EnquirySheet(p: Listing, onDone: (String) -> Unit, onDismiss: () -> Unit) {
    val scope = rememberCoroutineScope()
    val me = rememberLoad { if (app.session.token != null) runCatching { api.getAs<Me>("me/") }.getOrNull() else null }.data
    var name by remember(me) { mutableStateOf(me?.name ?: "") }
    var mail by remember(me) { mutableStateOf(me?.email ?: "") }
    var phone by remember(me) { mutableStateOf(me?.phone ?: "") }
    var msg by remember { mutableStateOf("") }
    var consent by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    ModalBottomSheet(onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)) {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).navigationBarsPadding(),
               verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(stringResource(R.string.email_owner), style = MaterialTheme.typography.titleLarge)
            Text(p.title, color = MaterialTheme.colorScheme.onSurfaceVariant)
            OutlinedTextField(name, { name = it }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.your_name)) }, singleLine = true)
            OutlinedTextField(mail, { mail = it }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.email)) }, singleLine = true)
            OutlinedTextField(phone, { phone = it }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.phone_optional)) }, singleLine = true)
            OutlinedTextField(msg, { msg = it }, Modifier.fillMaxWidth().height(130.dp), label = { Text(stringResource(R.string.message)) })
            Row(verticalAlignment = Alignment.Top) {
                Checkbox(consent, { consent = it })
                Text(stringResource(R.string.enquiry_consent), style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 12.dp))
            }
            if (err.isNotBlank()) Text(err, color = MaterialTheme.colorScheme.error)
            Button({
                busy = true
                scope.launch {
                    runCatching {
                        api.post("listings/${p.id}/enquiry/", mapOf("name" to name, "email" to mail, "phone" to phone, "message" to msg,
                            "consent" to consent, "readiness" to "", "country" to ""))
                    }.onSuccess { onDone((it as kotlinx.serialization.json.JsonObject)["message"]?.toString()?.trim('"') ?: "") }
                        .onFailure { e ->
                            val fields = (e as? market.diyar.app.data.ApiException)?.body?.get("fields")?.toString().orEmpty()
                            err = (e.message ?: "") + if (fields.isNotBlank()) "\n" + fields.replace(Regex("[\\[\\]{}\"]"), " ") else ""
                        }
                    busy = false
                }
            }, Modifier.fillMaxWidth(), enabled = !busy && consent && name.isNotBlank() && mail.isNotBlank() && msg.isNotBlank()) {
                Text(stringResource(R.string.send))
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}
