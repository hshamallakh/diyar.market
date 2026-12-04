package market.diyar.app.ui.screens

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.OpenInNew
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AddAPhoto
import androidx.compose.material.icons.filled.Call
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.automirrored.filled.EventNote
import androidx.compose.material.icons.filled.HomeWork
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.filled.UploadFile
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.PrimaryScrollableTabRow
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import kotlinx.coroutines.launch
import market.diyar.app.R
import market.diyar.app.data.Dashboard
import market.diyar.app.data.FileInfo
import market.diyar.app.data.KV
import market.diyar.app.data.MyCard
import market.diyar.app.data.MyProperty
import market.diyar.app.data.Pay
import market.diyar.app.data.Photo
import market.diyar.app.data.Schedule
import market.diyar.app.ui.BackBar
import market.diyar.app.ui.Bad
import market.diyar.app.ui.Empty
import market.diyar.app.ui.Good
import market.diyar.app.ui.InfoRow
import market.diyar.app.ui.LoadBox
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.LocalSnack
import market.diyar.app.ui.Pill
import market.diyar.app.ui.PrimaryButton
import market.diyar.app.ui.SecondaryButton
import market.diyar.app.ui.Section
import market.diyar.app.ui.StatusPill
import market.diyar.app.ui.Warn
import market.diyar.app.ui.api
import market.diyar.app.ui.day
import market.diyar.app.ui.dial
import market.diyar.app.ui.egp
import market.diyar.app.ui.email
import market.diyar.app.ui.num
import market.diyar.app.ui.openFile
import market.diyar.app.ui.rememberCtx
import market.diyar.app.ui.rememberLoad
import market.diyar.app.ui.web
import market.diyar.app.ui.whatsapp

@Composable
fun MineScreen() {
    val nav = LocalNav.current
    val st = rememberLoad { api.getAs<Dashboard>("dashboard/") }
    var refreshing by remember { mutableStateOf(false) }
    Scaffold(floatingActionButton = {
        ExtendedFloatingActionButton(onClick = { nav.web("/app/new/") }, icon = { Icon(Icons.Default.Add, null) }, text = { Text(stringResource(R.string.add_property)) })
    }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { d ->
            PullToRefreshBox(refreshing && st.loading, { refreshing = true; st.reload() }, Modifier.fillMaxSize().padding(inner)) {
                LazyColumn(contentPadding = PaddingValues(16.dp, 12.dp, 16.dp, 96.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    item { Text(stringResource(R.string.my_properties), style = MaterialTheme.typography.headlineSmall) }
                    d.kpis?.let { k -> item {
                        Section("") {
                            Row {
                                Column(Modifier.weight(1f)) {
                                    Text(stringResource(R.string.paid_so_far), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text(egp(k.paid), style = MaterialTheme.typography.titleMedium, color = Good)
                                }
                                Column(Modifier.weight(1f)) {
                                    Text(stringResource(R.string.still_to_pay), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text(egp(k.out), style = MaterialTheme.typography.titleMedium)
                                }
                            }
                            Spacer(Modifier.height(10.dp))
                            LinearProgressIndicator({ k.pct / 100f }, Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)))
                            Text(stringResource(R.string.pct_paid, k.pct), Modifier.padding(top = 4.dp), style = MaterialTheme.typography.bodySmall)
                            Spacer(Modifier.height(8.dp))
                            InfoRow(stringResource(R.string.next_12_months), egp(k.next12) + "  (" + stringResource(R.string.per_month, egp(k.next12_month)) + ")")
                            if (k.tax_annual > 0) InfoRow(stringResource(R.string.property_tax_year), egp(k.tax_annual))
                            Spacer(Modifier.height(8.dp))
                            SecondaryButton(stringResource(R.string.all_payments), Icons.AutoMirrored.Filled.EventNote, Modifier.fillMaxWidth()) { nav.navigate("schedule") }
                        }
                    } }
                    if (d.overdue.isNotEmpty()) item {
                        Alert(Bad, stringResource(R.string.n_overdue, d.overdue.size, egp(d.overdue_total)), d.overdue) { nav.navigate("property/${it.property_id}") }
                    }
                    if (d.soon.isNotEmpty()) item {
                        Alert(Warn, stringResource(R.string.n_soon, d.soon.size, egp(d.soon_total)), d.soon) { nav.navigate("property/${it.property_id}") }
                    }
                    if (d.properties.isEmpty()) item {
                        Empty(Icons.Default.HomeWork, stringResource(R.string.no_properties), stringResource(R.string.no_properties_body))
                    }
                    items(d.properties, key = { "p${it.id}" }) { c -> PropertyCard(c) { nav.navigate("property/${c.id}") } }
                    if (d.shared.isNotEmpty()) {
                        item { Text(stringResource(R.string.shared_with_me), style = MaterialTheme.typography.titleMedium) }
                        items(d.shared, key = { "s${it.share}" }) { c -> PropertyCard(c) { nav.navigate("shared/${c.share}") } }
                    }
                }
            }
            if (!st.loading) refreshing = false
        }
    }
}

@Composable
private fun Alert(color: Color, title: String, rows: List<Pay>, onClick: (Pay) -> Unit) {
    Card(colors = CardDefaults.cardColors(containerColor = color.copy(alpha = .1f))) {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Default.Warning, null, tint = color)
                Spacer(Modifier.width(8.dp))
                Text(title, style = MaterialTheme.typography.titleSmall, color = color)
            }
            rows.take(4).forEach { p ->
                Row(Modifier.fillMaxWidth().clickable { onClick(p) }.padding(vertical = 6.dp)) {
                    Column(Modifier.weight(1f)) {
                        Text(p.property, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text("${p.type} · ${day(p.due_date)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Spacer(Modifier.width(12.dp))
                    Text(egp(p.remaining), style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
                }
            }
        }
    }
}

@Composable
fun PropertyCard(c: MyCard, onClick: () -> Unit) {
    Card(Modifier.fillMaxWidth().clickable(onClick = onClick), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
         border = CardDefaults.outlinedCardBorder()) {
        Row(Modifier.padding(12.dp)) {
            Box(Modifier.size(88.dp).clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.surfaceVariant), contentAlignment = Alignment.Center) {
                if (c.photo.isNotBlank()) AsyncImage(c.photo, null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
                else Icon(Icons.Default.HomeWork, null, tint = MaterialTheme.colorScheme.outline)
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(c.name, style = MaterialTheme.typography.titleSmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
                Text(listOf(c.types, c.city, c.owner).filter { it.isNotBlank() }.joinToString(" · "), style = MaterialTheme.typography.bodySmall,
                     color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Spacer(Modifier.height(6.dp))
                LinearProgressIndicator({ c.pct / 100f }, Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)))
                Text(stringResource(R.string.pct_paid_of, c.pct, egp(c.total)), style = MaterialTheme.typography.bodySmall)
                c.nextPay?.let { n ->
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(top = 4.dp)) {
                        StatusPill(n.status)
                        Spacer(Modifier.width(6.dp))
                        Text("${egp(n.remaining)} · ${day(n.due_date)}", style = MaterialTheme.typography.bodySmall)
                    }
                }
                if (c.listed) Text(stringResource(R.string.listed_for_sale), style = MaterialTheme.typography.labelMedium, color = Good)
            }
        }
    }
}

@Composable
fun ScheduleScreen() {
    val nav = LocalNav.current
    val st = rememberLoad { api.getAs<Schedule>("schedule/") }
    var paying by remember { mutableStateOf<Pay?>(null) }
    Scaffold(topBar = { BackBar(stringResource(R.string.all_payments)) }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { s ->
            LazyColumn(Modifier.padding(inner), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (s.payments.isEmpty()) item { Empty(Icons.AutoMirrored.Filled.EventNote, stringResource(R.string.no_payments)) }
                items(s.payments, key = { it.id }) { p -> PayRow(p, showProperty = true, onOpen = { nav.navigate("property/${p.property_id}") }) { paying = p } }
            }
        }
    }
    paying?.let { p -> PaidDialog(p, emptyList(), { paying = null }) { paying = null; st.reload() } }
}

@Composable
fun PayRow(p: Pay, showProperty: Boolean = false, onOpen: (() -> Unit)? = null, onPaid: (() -> Unit)?) {
    Card(Modifier.fillMaxWidth().then(if (onOpen != null) Modifier.clickable(onClick = onOpen) else Modifier),
         colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface), border = CardDefaults.outlinedCardBorder()) {
        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                if (showProperty) Text(p.property, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary,
                                       maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(listOf(p.type, p.label).filter { it.isNotBlank() }.joinToString(" · "), style = MaterialTheme.typography.titleSmall,
                     maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(if (p.status == "paid") stringResource(R.string.paid_on, day(p.paid_date)) else stringResource(R.string.due_on, day(p.due_date)),
                     style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(top = 4.dp)) {
                    StatusPill(p.status)
                    if (p.receipts > 0) { Spacer(Modifier.width(6.dp)); Pill(stringResource(R.string.n_receipts, p.receipts)) }
                }
            }
            Column(horizontalAlignment = Alignment.End) {
                Text(egp(if (p.status == "paid") p.paid ?: p.due else p.remaining), style = MaterialTheme.typography.titleSmall)
                if (p.status == "partial") Text(stringResource(R.string.of_x, egp(p.due)), style = MaterialTheme.typography.bodySmall)
                if (onPaid != null && p.status != "paid") TextButton(onPaid) { Text(stringResource(R.string.mark_paid)) }
            }
        }
    }
}

@Composable
fun PaidDialog(p: Pay, methods: List<KV>, onDismiss: () -> Unit, onDone: () -> Unit) {
    val scope = rememberCoroutineScope()
    var amount by remember { mutableStateOf(num(p.remaining + (p.paid ?: 0.0)).replace(",", "")) }
    var date by remember { mutableStateOf(java.time.LocalDate.now().toString()) }
    var method by remember { mutableStateOf(p.method) }
    var ref by remember { mutableStateOf(p.reference) }
    var err by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    AlertDialog(onDismiss, title = { Text(stringResource(R.string.mark_paid)) }, text = {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("${p.type} · ${stringResource(R.string.due_on, day(p.due_date))}")
            OutlinedTextField(amount, { v -> amount = v.filter { it.isDigit() || it == '.' } }, label = { Text(stringResource(R.string.amount_paid_egp)) }, singleLine = true,
                              keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = androidx.compose.ui.text.input.KeyboardType.Decimal))
            OutlinedTextField(date, { date = it }, label = { Text(stringResource(R.string.date_paid)) }, singleLine = true, placeholder = { Text("2026-11-28") })
            if (methods.isNotEmpty()) Picker(stringResource(R.string.payment_method), methods, method, Modifier.fillMaxWidth()) { method = it }
            OutlinedTextField(ref, { ref = it }, label = { Text(stringResource(R.string.reference)) }, singleLine = true)
            if (err.isNotBlank()) Text(err, color = MaterialTheme.colorScheme.error)
        }
    }, confirmButton = {
        TextButton({
            busy = true
            scope.launch {
                runCatching { api.post("payments/${p.id}/paid/", mapOf("amount" to amount, "date" to date, "method" to method, "reference" to ref)) }
                    .onSuccess { onDone() }.onFailure { err = it.message ?: "" }
                busy = false
            }
        }, enabled = !busy) { Text(stringResource(R.string.save)) }
    }, dismissButton = { TextButton(onDismiss) { Text(stringResource(R.string.cancel)) } })
}

@Composable
fun PropertyScreen(id: Int, sharedId: Int? = null) {
    val nav = LocalNav.current
    val ctx = rememberCtx()
    val snack = LocalSnack.current
    val scope = rememberCoroutineScope()
    val st = rememberLoad(id, sharedId) { api.getAs<MyProperty>(if (sharedId != null) "shared/$sharedId/" else "properties/$id/") }
    var tab by rememberSaveable { mutableStateOf(0) }
    var paying by remember { mutableStateOf<Pay?>(null) }
    var gallery by remember { mutableStateOf<Int?>(null) }
    var uploading by remember { mutableStateOf(false) }
    var docType by remember { mutableStateOf("Other") }
    var askType by remember { mutableStateOf(false) }
    val owner = sharedId == null
    val addedMsg = stringResource(R.string.uploaded)
    val failMsg = stringResource(R.string.cant_open)

    fun upload(uris: List<android.net.Uri>, photos: Boolean) {
        if (uris.isEmpty()) return
        uploading = true
        scope.launch {
            runCatching { api.upload("properties/$id/${if (photos) "photos" else "documents"}/", uris, if (photos) emptyMap() else mapOf("doc_type" to docType)) }
                .onSuccess { snack.showSnackbar(addedMsg); st.reload() }.onFailure { snack.showSnackbar(it.message ?: "") }
            uploading = false
        }
    }
    val pickPhotos = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(20)) { upload(it, true) }
    val pickDocs = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { upload(it, false) }

    Scaffold(topBar = {
        BackBar(st.data?.name ?: "") {
            if (owner) androidx.compose.material3.IconButton({ nav.web("/app/p/$id/") }) { Icon(Icons.Default.Edit, stringResource(R.string.edit_on_site)) }
        }
    }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { p ->
            Column(Modifier.fillMaxSize().padding(inner)) {
                PrimaryScrollableTabRow(tab, edgePadding = 8.dp) {
                    listOf(R.string.tab_overview, R.string.tab_payments, R.string.tab_photos, R.string.tab_documents, R.string.tab_contacts).forEachIndexed { i, t ->
                        Tab(tab == i, { tab = i }, text = { Text(stringResource(t)) })
                    }
                }
                if (uploading) androidx.compose.material3.LinearProgressIndicator(Modifier.fillMaxWidth())
                when (tab) {
                    0 -> LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        item {
                            if (p.photo.isNotBlank()) AsyncImage(p.photo, null, Modifier.fillMaxWidth().aspectRatio(1.7f).clip(RoundedCornerShape(16.dp)),
                                                                 contentScale = ContentScale.Crop)
                        }
                        item {
                            Section(stringResource(R.string.money)) {
                                LinearProgressIndicator({ p.pct / 100f }, Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)))
                                Spacer(Modifier.height(6.dp))
                                InfoRow(stringResource(R.string.total), egp(p.total))
                                InfoRow(stringResource(R.string.paid_so_far), egp(p.paid), color = Good)
                                InfoRow(stringResource(R.string.still_to_pay), egp(p.out), strong = true)
                                p.nextPay?.let { InfoRow(stringResource(R.string.next_payment), "${egp(it.remaining)} · ${day(it.due_date)}") }
                                if (p.tax.annual > 0) InfoRow(stringResource(R.string.property_tax_year), egp(p.tax.annual) + if (!p.tax.due) " *" else "")
                            }
                        }
                        item {
                            Section(stringResource(R.string.details)) {
                                if (p.developer.isNotBlank()) InfoRow(stringResource(R.string.developer), p.developer)
                                if (p.address.isNotBlank()) InfoRow(stringResource(R.string.address), p.address)
                                if (p.construction.isNotBlank()) InfoRow(stringResource(R.string.construction), p.construction)
                                p.delivery?.let { InfoRow(stringResource(R.string.delivery), day(it)) }
                                if (p.finishing.isNotBlank()) InfoRow(stringResource(R.string.finishing), p.finishing)
                                p.contract_value?.let { InfoRow(stringResource(R.string.contract_value), egp(it)) }
                                p.units.forEach { u ->
                                    InfoRow(u.label.ifBlank { u.type }, listOfNotNull(u.type.takeIf { it.isNotBlank() && it != u.label },
                                        u.beds?.let { stringResource(R.string.n_beds, it) }, u.size?.let { stringResource(R.string.n_m2, num(it)) },
                                        u.floor.takeIf { it.isNotBlank() }?.let { stringResource(R.string.floor_x, it) }).joinToString(" · "))
                                }
                            }
                        }
                        if (owner) item {
                            Section(stringResource(R.string.selling)) {
                                Text(when {
                                    p.listing.status == "approved" && p.listing.listed -> stringResource(R.string.listing_live, p.listing.views)
                                    p.listing.status == "pending" -> stringResource(R.string.listing_pending)
                                    else -> stringResource(R.string.listing_none)
                                })
                                Spacer(Modifier.height(8.dp))
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    if (p.listing.public_id.isNotBlank()) SecondaryButton(stringResource(R.string.view_listing)) { nav.navigate("listing/${p.listing.public_id}") }
                                    SecondaryButton(stringResource(R.string.listing_settings), Icons.AutoMirrored.Filled.OpenInNew) { nav.web("/app/p/$id/listing/") }
                                }
                                Spacer(Modifier.height(8.dp))
                                SecondaryButton(stringResource(R.string.booklet), Icons.Default.Description) { nav.web("/app/p/$id/brochure/") }
                            }
                        }
                        if (p.reminders.isNotEmpty()) item {
                            Section(stringResource(R.string.reminders)) {
                                p.reminders.forEach { r -> InfoRow(r.title, "${day(r.date)} · ${r.repeat}") }
                            }
                        }
                        if (p.notes.isNotBlank()) item { Section(stringResource(R.string.notes)) { Text(p.notes) } }
                    }
                    1 -> LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (owner) item {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                SecondaryButton(stringResource(R.string.add_payment), Icons.Default.Add) { nav.web("/app/payment/new/?prop=$id&next=/app/p/$id/plan/") }
                                SecondaryButton(stringResource(R.string.edit_plan), Icons.Default.Edit) { nav.web("/app/p/$id/plan/") }
                            }
                        }
                        if (p.payments.isEmpty()) item { Empty(Icons.AutoMirrored.Filled.EventNote, stringResource(R.string.no_payments)) }
                        items(p.payments, key = { it.id }) { x -> PayRow(x, onPaid = if (owner) ({ paying = x }) else null) }
                    }
                    2 -> Column {
                        if (owner) Row(Modifier.padding(16.dp, 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            PrimaryButton(stringResource(R.string.add_photos), Icons.Default.AddAPhoto) {
                                pickPhotos.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                            }
                        }
                        if (p.photos.isEmpty()) Empty(Icons.Default.AddAPhoto, stringResource(R.string.no_photos))
                        LazyVerticalGrid(GridCells.Adaptive(110.dp), contentPadding = PaddingValues(12.dp),
                                         horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            items(p.photos, key = { it.id }) { f ->
                                Box(Modifier.aspectRatio(1f).clip(RoundedCornerShape(10.dp)).clickable { gallery = p.photos.indexOf(f) }) {
                                    AsyncImage(f.url, f.caption, Modifier.fillMaxSize().background(MaterialTheme.colorScheme.surfaceVariant), contentScale = ContentScale.Crop)
                                    if (f.cover) Icon(Icons.Default.Star, stringResource(R.string.main_photo), Modifier.align(Alignment.TopEnd).padding(4.dp), tint = market.diyar.app.ui.Gold)
                                    if (f.public) Icon(Icons.Default.CheckCircle, stringResource(R.string.shown_on_listing), Modifier.align(Alignment.BottomEnd).padding(4.dp), tint = Good)
                                }
                            }
                        }
                    }
                    3 -> LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (owner) item {
                            PrimaryButton(stringResource(R.string.add_documents), Icons.Default.UploadFile) { askType = true }
                        }
                        if (p.documents.isEmpty()) item { Empty(Icons.Default.Description, stringResource(R.string.no_documents)) }
                        p.documents.groupBy { it.type }.forEach { (type, docs) ->
                            item { Text(type, style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(top = 8.dp)) }
                            items(docs, key = { it.id }) { f -> DocRow(f) { scope.launch { if (!openFile(ctx, f.url, f.name)) snack.showSnackbar(failMsg) } } }
                        }
                    }
                    else -> LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        if (p.contacts.isEmpty()) item { Empty(Icons.Default.Call, stringResource(R.string.no_contacts)) }
                        items(p.contacts) { c ->
                            Section("") {
                                Text(c.name, style = MaterialTheme.typography.titleSmall)
                                Text(listOf(c.job, c.company).filter { it.isNotBlank() }.joinToString(" · "), style = MaterialTheme.typography.bodySmall,
                                     color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Row(Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    c.phones.firstOrNull()?.let { ph -> SecondaryButton(stringResource(R.string.call), Icons.Default.Call) { dial(ctx, ph) } }
                                    if (c.whatsapp.isNotBlank()) SecondaryButton("WhatsApp") { whatsapp(ctx, c.whatsapp) }
                                    if (c.email.isNotBlank()) SecondaryButton(stringResource(R.string.email), Icons.Default.Email) { email(ctx, c.email) }
                                }
                            }
                        }
                    }
                }
            }
            paying?.let { x -> PaidDialog(x, p.methods, { paying = null }) { paying = null; st.reload() } }
            gallery?.let { i -> FullGallery(p.photos.map { Photo(it.id, it.url, it.caption, it.illustrative) }, i) { gallery = null } }
            if (askType) AlertDialog({ askType = false }, title = { Text(stringResource(R.string.document_type)) }, text = {
                Picker(stringResource(R.string.document_type), p.doc_types, docType, Modifier.fillMaxWidth()) { docType = it }
            }, confirmButton = { TextButton({ askType = false; pickDocs.launch(arrayOf("application/pdf", "image/*", "application/msword",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/vnd.ms-excel",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")) }) { Text(stringResource(R.string.choose_files)) } },
                dismissButton = { TextButton({ askType = false }) { Text(stringResource(R.string.cancel)) } })
        }
    }
}

@Composable
fun DocRow(f: FileInfo, onOpen: () -> Unit) {
    Row(Modifier.fillMaxWidth().clickable(onClick = onOpen).padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(44.dp).background(MaterialTheme.colorScheme.primaryContainer, RoundedCornerShape(10.dp)), contentAlignment = Alignment.Center) {
            Text(f.ext.uppercase().take(4), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onPrimaryContainer)
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(f.name, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text("${f.size} · ${day(f.created)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
    HorizontalDivider()
}
