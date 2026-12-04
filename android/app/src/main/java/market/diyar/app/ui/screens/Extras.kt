package market.diyar.app.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.OpenInNew
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Call
import androidx.compose.material.icons.filled.Campaign
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.Gavel
import androidx.compose.material.icons.filled.Groups
import androidx.compose.material.icons.filled.Language
import androidx.compose.material.icons.automirrored.filled.MenuBook
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import market.diyar.app.R
import market.diyar.app.data.Agents
import market.diyar.app.data.DevFull
import market.diyar.app.data.Guides
import market.diyar.app.data.KV
import market.diyar.app.data.Me
import market.diyar.app.data.Meta
import market.diyar.app.data.Solicitor
import market.diyar.app.data.Solicitors
import market.diyar.app.data.TaxRes
import market.diyar.app.data.Want
import market.diyar.app.data.Wants
import market.diyar.app.ui.BackBar
import market.diyar.app.ui.Empty
import market.diyar.app.ui.Gold
import market.diyar.app.ui.InfoRow
import market.diyar.app.ui.LoadBox
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.LocalSnack
import market.diyar.app.ui.Pill
import market.diyar.app.ui.SecondaryButton
import market.diyar.app.ui.Section
import market.diyar.app.ui.api
import market.diyar.app.ui.app
import market.diyar.app.ui.day
import market.diyar.app.ui.dial
import market.diyar.app.ui.egp
import market.diyar.app.ui.email
import market.diyar.app.ui.num
import market.diyar.app.ui.openUrl
import market.diyar.app.ui.rememberCtx
import market.diyar.app.ui.rememberLoad
import market.diyar.app.ui.web
import market.diyar.app.ui.whatsapp

@Composable
fun TaxScreen() {
    var mv by rememberSaveable { mutableStateOf("2000000") }
    var res by rememberSaveable { mutableStateOf(true) }
    var primary by rememberSaveable { mutableStateOf(false) }
    var onTime by rememberSaveable { mutableStateOf(true) }
    val st = rememberLoad(mv, res, primary, onTime) {
        api.getAs<TaxRes>("tax/", mapOf("mv" to mv.ifBlank { "0" }, "use" to if (res) "res" else "non", "primary" to if (primary) "1" else "0",
                                         "ontime" to if (onTime) "1" else "0"))
    }
    Scaffold(topBar = { BackBar(stringResource(R.string.tax_calculator)) }) { inner ->
        Column(Modifier.fillMaxSize().padding(inner).verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            NumField(stringResource(R.string.market_value), mv, Modifier.fillMaxWidth()) { mv = it }
            SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                SegmentedButton(res, { res = true }, SegmentedButtonDefaults.itemShape(0, 2)) { Text(stringResource(R.string.residential)) }
                SegmentedButton(!res, { res = false }, SegmentedButtonDefaults.itemShape(1, 2)) { Text(stringResource(R.string.non_residential)) }
            }
            if (res) Check(stringResource(R.string.primary_home), primary) { primary = it }
            Check(stringResource(R.string.pay_on_time), onTime) { onTime = it }
            st.data?.let { t ->
                val r = t.result
                Section(stringResource(R.string.tax_result)) {
                    Text(egp(r.annual), style = MaterialTheme.typography.headlineSmall, color = MaterialTheme.colorScheme.primary)
                    Text(stringResource(R.string.per_year_half, egp(r.half)), style = MaterialTheme.typography.bodySmall)
                    Spacer(Modifier.height(8.dp))
                    InfoRow(stringResource(R.string.tax_capital), egp(r.capital))
                    InfoRow(stringResource(R.string.tax_rental), egp(r.rental))
                    InfoRow(stringResource(R.string.tax_deduction, r.deduction_pct), "−" + egp(r.deduction))
                    if (r.threshold > 0) InfoRow(stringResource(R.string.tax_exempt), "−" + egp(r.threshold))
                    InfoRow(stringResource(R.string.tax_taxable), egp(r.taxable))
                    InfoRow(stringResource(R.string.tax_10pct), egp(r.gross))
                    if (r.discount > 0) InfoRow(stringResource(R.string.tax_discount), "−" + egp(r.discount))
                    InfoRow(stringResource(R.string.tax_cycle), egp(r.cycle))
                }
                if (t.mine.isNotEmpty()) Section(stringResource(R.string.my_properties)) {
                    t.mine.forEach { InfoRow(it.name, egp(it.annual) + if (!it.due) " *" else "") }
                    Text(stringResource(R.string.tax_not_due_note), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Text(t.note, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
fun GuidesScreen() {
    val nav = LocalNav.current
    var region by rememberSaveable { mutableStateOf("") }
    val st = rememberLoad(region) { api.getAs<Guides>("guides/", mapOf("region" to region)) }
    Scaffold(topBar = { BackBar(stringResource(R.string.guides)) }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { g ->
            LazyColumn(Modifier.padding(inner), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                item { Text(stringResource(R.string.guides_intro), color = MaterialTheme.colorScheme.onSurfaceVariant) }
                item {
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        item { FilterChip(region == "", { region = "" }, { Text(stringResource(R.string.all_egypt)) }) }
                        items(g.regions) { r -> FilterChip(region == r.k, { region = r.k }, { Text("${r.v.substringBefore(" (")} (${r.n})") }) }
                    }
                }
                items(g.developers, key = { it.slug }) { d ->
                    Card(Modifier.fillMaxWidth().clickable { nav.navigate("guide/${d.slug}") }, border = CardDefaults.outlinedCardBorder(),
                         colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
                        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.AutoMirrored.Filled.MenuBook, null, tint = MaterialTheme.colorScheme.primary)
                            Spacer(Modifier.width(12.dp))
                            Column(Modifier.weight(1f)) {
                                Text(d.name, style = MaterialTheme.typography.titleSmall)
                                Text(stringResource(R.string.n_projects, d.projects), style = MaterialTheme.typography.bodySmall,
                                     color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun GuideScreen(slug: String) {
    val ctx = rememberCtx()
    val st = rememberLoad(slug) { api.getAs<DevFull>("guides/$slug/") }
    Scaffold(topBar = { BackBar(st.data?.name ?: "") }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { d ->
            LazyColumn(Modifier.padding(inner), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (d.about.isNotBlank()) item { Text(d.about, style = MaterialTheme.typography.bodyLarge) }
                item {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (d.hotline.isNotBlank()) SecondaryButton(d.hotline, Icons.Default.Call) { dial(ctx, d.hotline) }
                        if (d.website.isNotBlank()) SecondaryButton(stringResource(R.string.website), Icons.Default.Language) { openUrl(ctx, d.website) }
                    }
                }
                if (d.email.isNotBlank()) item { SecondaryButton(d.email, Icons.Default.Email) { email(ctx, d.email) } }
                if (d.contact_note.isNotBlank()) item { Text(d.contact_note, style = MaterialTheme.typography.bodySmall) }
                item { Text(stringResource(R.string.projects), style = MaterialTheme.typography.titleMedium) }
                items(d.projects) { p ->
                    Column(Modifier.fillMaxWidth().then(if (p.url.isNotBlank()) Modifier.clickable { openUrl(ctx, p.url) } else Modifier).padding(vertical = 8.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(p.name, Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                            if (p.url.isNotBlank()) Icon(Icons.AutoMirrored.Filled.OpenInNew, null, Modifier.size(16.dp))
                        }
                        Text(listOf(p.area, p.region.substringBefore(" ("), p.kind).filter { it.isNotBlank() }.joinToString(" · "),
                             style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    HorizontalDivider()
                }
                d.checked?.let { item { Text(stringResource(R.string.checked_on, day(it)), style = MaterialTheme.typography.bodySmall) } }
            }
        }
    }
}

@Composable
fun SolicitorsScreen() {
    val nav = LocalNav.current
    val st = rememberLoad { api.getAs<Solicitors>("solicitors/") }
    Scaffold(topBar = { BackBar(stringResource(R.string.solicitors)) }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { s ->
            LazyColumn(Modifier.padding(inner), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                item { Text(stringResource(R.string.solicitors_intro), color = MaterialTheme.colorScheme.onSurfaceVariant) }
                if (s.solicitors.isEmpty()) item { Empty(Icons.Default.Gavel, stringResource(R.string.no_solicitors)) }
                items(s.solicitors, key = { it.id }) { x -> SolicitorCard(x) { nav.navigate("solicitor/${x.id}") } }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SolicitorCard(s: Solicitor, onClick: () -> Unit) {
    Card(Modifier.fillMaxWidth().clickable(onClick = onClick), border = CardDefaults.outlinedCardBorder(),
         colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(s.name, Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                if (s.reviews > 0) { Icon(Icons.Default.Star, null, Modifier.size(16.dp), tint = Gold); Text(" ${s.rating} (${s.reviews})") }
            }
            if (s.firm.isNotBlank()) Text(s.firm, style = MaterialTheme.typography.bodySmall)
            Text(listOf(s.city, s.region.substringBefore(" ("), s.languages).filter { it.isNotBlank() }.joinToString(" · "),
                 style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(6.dp))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                s.services.forEach { Pill(it) }
                if (s.demo) Pill(stringResource(R.string.demo))
            }
        }
    }
}

@Composable
fun SolicitorScreen(id: Int) {
    val nav = LocalNav.current
    val ctx = rememberCtx()
    val st = rememberLoad(id) { api.getAs<Solicitor>("solicitors/$id/") }
    Scaffold(topBar = { BackBar(st.data?.name ?: "") }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { s ->
            LazyColumn(Modifier.padding(inner), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                item { SolicitorCard(s) {} }
                item {
                    Button({ if (app.session.token == null) nav.navigate("signin") else nav.web(s.web["request"] ?: "/solicitors/$id/request/") },
                           Modifier.fillMaxWidth()) { Text(stringResource(R.string.ask_solicitor)) }
                }
                item {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (s.phone.isNotBlank()) SecondaryButton(stringResource(R.string.call), Icons.Default.Call) { dial(ctx, s.phone) }
                        if (s.whatsapp.isNotBlank()) SecondaryButton("WhatsApp") { whatsapp(ctx, s.whatsapp) }
                        if (s.website.isNotBlank()) SecondaryButton(stringResource(R.string.website)) { openUrl(ctx, s.website) }
                    }
                }
                if (s.about.isNotBlank()) item { Section(stringResource(R.string.about)) { Text(s.about) } }
                item {
                    Section(stringResource(R.string.details)) {
                        if (s.address.isNotBlank()) InfoRow(stringResource(R.string.address), s.address)
                        if (s.fees.isNotBlank()) InfoRow(stringResource(R.string.fees), s.fees)
                        if (s.bar_number.isNotBlank()) InfoRow(stringResource(R.string.bar_number), s.bar_number)
                    }
                }
                if (s.review_list.isNotEmpty()) item { Text(stringResource(R.string.reviews), style = MaterialTheme.typography.titleMedium) }
                items(s.review_list) { r ->
                    Column(Modifier.padding(vertical = 6.dp)) {
                        Text("★".repeat(r.rating) + "  " + r.title, style = MaterialTheme.typography.titleSmall)
                        Text(r.text)
                        Text("${r.name} · ${day(r.created)}" + if (r.verified) " · " + stringResource(R.string.verified_review) else "",
                             style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    HorizontalDivider()
                }
            }
        }
    }
}

@Composable
fun WantedScreen() {
    val nav = LocalNav.current
    var mine by rememberSaveable { mutableStateOf(false) }
    val st = rememberLoad(mine) { api.getAs<Wants>(if (mine) "wanted/mine/" else "wanted/") }
    val signedIn = app.session.token != null
    Scaffold(topBar = { BackBar(stringResource(R.string.buyers_looking)) }, floatingActionButton = {
        ExtendedFloatingActionButton(onClick = { nav.navigate("wanted/new") }, icon = { Icon(Icons.Default.Add, null) }, text = { Text(stringResource(R.string.post_request)) })
    }) { inner ->
        Column(Modifier.padding(inner)) {
            if (signedIn) SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth().padding(16.dp, 8.dp)) {
                SegmentedButton(!mine, { mine = false }, SegmentedButtonDefaults.itemShape(0, 2)) { Text(stringResource(R.string.board)) }
                SegmentedButton(mine, { mine = true }, SegmentedButtonDefaults.itemShape(1, 2)) { Text(stringResource(R.string.my_requests)) }
            }
            LoadBox(st) { w ->
                LazyColumn(contentPadding = PaddingValues(16.dp, 8.dp, 16.dp, 96.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    if (!mine) item { Text(stringResource(R.string.wanted_intro), color = MaterialTheme.colorScheme.onSurfaceVariant) }
                    if (w.items.isEmpty()) item { Empty(Icons.Default.Campaign, stringResource(R.string.no_requests)) }
                    items(w.items, key = { it.id }) { x -> WantCard(x, mine) { st.reload() } }
                }
            }
        }
    }
}

@Composable
private fun WantCard(w: Want, mine: Boolean, changed: () -> Unit) {
    val scope = rememberCoroutineScope()
    Card(Modifier.fillMaxWidth(), border = CardDefaults.outlinedCardBorder(), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(listOf(w.type.ifBlank { w.kind_label }, w.area, w.region.substringBefore(" (")).filter { it.isNotBlank() }.joinToString(" · "),
                     Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                Pill(w.ref)
            }
            val bits = listOfNotNull(w.budget?.let { stringResource(R.string.budget_x, egp(it)) }, w.bedrooms?.let { stringResource(R.string.beds_plus, it) },
                                     if (w.ready_only) stringResource(R.string.ready_only) else null)
            if (bits.isNotEmpty()) Text(bits.joinToString(" · "), style = MaterialTheme.typography.bodyMedium)
            if (w.notes.isNotBlank()) Text(w.notes, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(day(w.created) + if (mine) " · " + w.status_label else "", style = MaterialTheme.typography.bodySmall)
            if (mine) Row {
                listOf("open" to R.string.reopen, "done" to R.string.mark_found, "closed" to R.string.close_request).filter { it.first != w.status }.forEach { (s, l) ->
                    TextButton({ scope.launch { runCatching { api.post("wanted/mine/", mapOf("id" to w.id, "status" to s)) }; changed() } }) { Text(stringResource(l)) }
                }
            }
        }
    }
}

@Composable
fun WantedNewScreen() {
    val nav = LocalNav.current
    val snack = LocalSnack.current
    val scope = rememberCoroutineScope()
    val meta = rememberLoad { market.diyar.app.ui.screens.ExploreState.meta ?: api.getAs<Meta>("meta/") }.data
    val me = rememberLoad { if (app.session.token != null) runCatching { api.getAs<Me>("me/") }.getOrNull() else null }.data
    var kind by rememberSaveable { mutableStateOf("buy") }
    var type by rememberSaveable { mutableStateOf("") }
    var region by rememberSaveable { mutableStateOf("") }
    var area by rememberSaveable { mutableStateOf("") }
    var budget by rememberSaveable { mutableStateOf("") }
    var beds by rememberSaveable { mutableStateOf("") }
    var ready by rememberSaveable { mutableStateOf(false) }
    var notes by rememberSaveable { mutableStateOf("") }
    var name by remember(me) { mutableStateOf(me?.name ?: "") }
    var phone by remember(me) { mutableStateOf(me?.phone ?: "") }
    var mail by remember(me) { mutableStateOf(me?.email ?: "") }
    var consent by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    Scaffold(topBar = { BackBar(stringResource(R.string.post_request)) }) { inner ->
        Column(Modifier.fillMaxSize().padding(inner).verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Picker(stringResource(R.string.what_need), meta?.wanted_kinds.orEmpty(), kind) { kind = it }
            if (kind == "buy") {
                Picker(stringResource(R.string.type), meta?.wanted_types.orEmpty(), type) { type = it }
                Picker(stringResource(R.string.region), listOf(KV("", stringResource(R.string.any))) + meta?.all_regions.orEmpty(), region) { region = it }
                OutlinedTextField(area, { area = it }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.area_compound)) }, singleLine = true)
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    NumField(stringResource(R.string.budget_egp), budget, Modifier.weight(1f)) { budget = it }
                    NumField(stringResource(R.string.min_beds), beds, Modifier.weight(1f)) { beds = it }
                }
                Check(stringResource(R.string.ready_only), ready) { ready = it }
            }
            OutlinedTextField(notes, { notes = it }, Modifier.fillMaxWidth().height(110.dp), label = { Text(stringResource(R.string.anything_else)) })
            OutlinedTextField(name, { name = it }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.your_name)) }, singleLine = true)
            OutlinedTextField(phone, { phone = it }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.phone_whatsapp)) }, singleLine = true)
            OutlinedTextField(mail, { mail = it }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.email)) }, singleLine = true)
            Row(verticalAlignment = Alignment.Top) {
                Checkbox(consent, { consent = it })
                Text(stringResource(R.string.wanted_consent), Modifier.padding(top = 12.dp), style = MaterialTheme.typography.bodySmall)
            }
            if (err.isNotBlank()) Text(err, color = MaterialTheme.colorScheme.error)
            Button({
                busy = true
                scope.launch {
                    runCatching {
                        api.post("wanted/", mapOf("kind" to kind, "type" to type, "region" to region, "area" to area, "budget" to budget, "bedrooms" to beds,
                            "ready_only" to ready, "notes" to notes, "name" to name, "phone" to phone, "email" to mail, "consent" to consent))
                    }.onSuccess {
                        snack.showSnackbar((it as kotlinx.serialization.json.JsonObject)["message"].toString().trim('"'))
                        nav.popBackStack()
                    }.onFailure { e ->
                        val f = (e as? market.diyar.app.data.ApiException)?.body?.get("fields")?.toString().orEmpty()
                        err = (e.message ?: "") + if (f.isNotBlank()) "\n" + f.replace(Regex("[\\[\\]{}\"]"), " ") else ""
                    }
                    busy = false
                }
            }, Modifier.fillMaxWidth().height(52.dp), enabled = !busy && consent && name.isNotBlank() && mail.contains("@")) { Text(stringResource(R.string.send)) }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
fun AgentsScreen() {
    val nav = LocalNav.current
    val ctx = rememberCtx()
    val st = rememberLoad { api.getAs<Agents>("agents/") }
    Scaffold(topBar = { BackBar(stringResource(R.string.agents)) }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { a ->
            LazyColumn(Modifier.padding(inner), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                if (a.people.isEmpty()) item { Empty(Icons.Default.Groups, stringResource(R.string.no_agents)) }
                items(a.people, key = { it.id }) { p ->
                    Card(Modifier.fillMaxWidth(), border = CardDefaults.outlinedCardBorder(), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
                        Column(Modifier.padding(16.dp)) {
                            Text(p.name, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Text(listOf(p.city, p.areas).filter { it.isNotBlank() }.joinToString(" · "), style = MaterialTheme.typography.bodySmall)
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 8.dp)) {
                                if (p.listings > 0) SecondaryButton(stringResource(R.string.n_listings, p.listings)) {
                                    ExploreState.filters.value = Filters(seller = p.id.toString()); nav.navigate("explore")
                                }
                                if (p.phone.isNotBlank()) SecondaryButton(stringResource(R.string.call), Icons.Default.Call) { dial(ctx, p.phone) }
                            }
                        }
                    }
                }
            }
        }
    }
}
