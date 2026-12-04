package market.diyar.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Chat
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Gavel
import androidx.compose.material.icons.filled.HomeWork
import androidx.compose.material.icons.filled.LocalOffer
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Badge
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import market.diyar.app.R
import market.diyar.app.data.Msg
import market.diyar.app.data.ThreadFull
import market.diyar.app.data.Threads
import market.diyar.app.ui.BackBar
import market.diyar.app.ui.Empty
import market.diyar.app.ui.Good
import market.diyar.app.ui.LoadBox
import market.diyar.app.ui.LocalNav
import market.diyar.app.ui.LocalSnack
import market.diyar.app.ui.Pill
import market.diyar.app.ui.api
import market.diyar.app.ui.day
import market.diyar.app.ui.num
import market.diyar.app.ui.rememberLoad
import market.diyar.app.ui.time
import market.diyar.app.ui.web

@Composable
fun MessagesScreen() {
    val nav = LocalNav.current
    val st = rememberLoad { api.getAs<Threads>("threads/") }
    LaunchedEffect(Unit) { while (true) { delay(20_000); st.reload() } }
    Scaffold { inner ->
        LoadBox(st, Modifier.padding(inner)) { t ->
            LazyColumn(Modifier.padding(inner), contentPadding = PaddingValues(vertical = 12.dp)) {
                item { Text(stringResource(R.string.messages), Modifier.padding(horizontal = 16.dp, vertical = 4.dp), style = MaterialTheme.typography.headlineSmall) }
                if (t.threads.isEmpty()) item {
                    Empty(Icons.AutoMirrored.Filled.Chat, stringResource(R.string.no_messages), stringResource(R.string.no_messages_body))
                }
                items(t.threads, key = { it.id }) { r ->
                    Row(Modifier.fillMaxWidth().clickable { nav.navigate("thread/${r.id}") }.padding(horizontal = 16.dp, vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(56.dp).clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.surfaceVariant), contentAlignment = Alignment.Center) {
                            if (r.photo.isNotBlank()) AsyncImage(r.photo, null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
                            else Icon(Icons.Default.HomeWork, null, tint = MaterialTheme.colorScheme.outline)
                        }
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(r.other, Modifier.weight(1f), style = MaterialTheme.typography.titleSmall,
                                     fontWeight = if (r.unread > 0) FontWeight.Bold else FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Text(time(r.last_at), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            Text(r.title, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(r.last, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis,
                                     color = if (r.unread > 0) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant)
                                if (r.unread > 0) Badge { Text("${r.unread}") }
                                if (r.agreed) Pill(stringResource(R.string.agreed), Good.copy(alpha = .15f), Good)
                            }
                        }
                    }
                    HorizontalDivider(Modifier.padding(start = 84.dp))
                }
            }
        }
    }
}

@Composable
fun ThreadScreen(id: Int) {
    val nav = LocalNav.current
    val snack = LocalSnack.current
    val scope = rememberCoroutineScope()
    var data by remember { mutableStateOf<ThreadFull?>(null) }
    val st = rememberLoad(id) { api.getAs<ThreadFull>("threads/$id/").also { data = it } }
    var text by remember { mutableStateOf("") }
    var sending by remember { mutableStateOf(false) }
    var offer by remember { mutableStateOf(false) }
    val list = rememberLazyListState()
    LaunchedEffect(id) { while (true) { delay(10_000); runCatching { data = api.getAs("threads/$id/") } } }
    LaunchedEffect(data?.messages?.size) { data?.messages?.size?.takeIf { it > 0 }?.let { list.animateScrollToItem(it - 1) } }

    fun act(body: Map<String, Any?>) {
        sending = true
        scope.launch {
            runCatching { data = api.decode(api.post("threads/$id/", body)) }
                .onSuccess { text = "" }.onFailure { snack.showSnackbar(it.message ?: "") }
            sending = false
        }
    }

    Scaffold(topBar = {
        BackBar(data?.other ?: "") {
            data?.let { t -> TextButton({ nav.navigate("listing/${t.listing}") }) { Text(stringResource(R.string.home)) } }
        }
    }, bottomBar = {
        Surface(tonalElevation = 3.dp) {
            Row(Modifier.fillMaxWidth().imePadding().padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton({ offer = true }) { Icon(Icons.Default.LocalOffer, stringResource(R.string.make_offer)) }
                OutlinedTextField(text, { text = it }, Modifier.weight(1f), placeholder = { Text(stringResource(R.string.write_message)) }, maxLines = 4,
                                  shape = RoundedCornerShape(24.dp))
                IconButton({ if (text.isNotBlank()) act(mapOf("action" to "text", "body" to text.trim())) }, enabled = !sending && text.isNotBlank()) {
                    Icon(Icons.AutoMirrored.Filled.Send, stringResource(R.string.send), tint = MaterialTheme.colorScheme.primary)
                }
            }
        }
    }) { inner ->
        LoadBox(st, Modifier.padding(inner)) { _ ->
            val t = data ?: return@LoadBox
            LazyColumn(Modifier.fillMaxSize().padding(inner), state = list, contentPadding = PaddingValues(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                item {
                    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                        Column(Modifier.padding(12.dp)) {
                            Text(t.title, style = MaterialTheme.typography.titleSmall)
                            Text(stringResource(R.string.record_note, t.ref), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            TextButton({ nav.web(t.web["record"] ?: "/messages/$id/record/") }) {
                                Icon(Icons.Default.Gavel, null, Modifier.size(16.dp)); Spacer(Modifier.width(6.dp)); Text(stringResource(R.string.printable_record))
                            }
                        }
                    }
                }
                items(t.messages, key = { it.id }) { m -> Bubble(m) }
                t.open_offer?.let { o ->
                    item {
                        Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)) {
                            Column(Modifier.padding(12.dp)) {
                                Text(stringResource(R.string.open_offer, "${o.currency} ${num(o.price)}"), style = MaterialTheme.typography.titleSmall)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    if (t.can_accept) {
                                        TextButton({ nav.web(t.web["thread"] ?: "/messages/$id/") }) { Text(stringResource(R.string.accept)) }
                                        TextButton({ act(mapOf("action" to "decline", "offer" to o.id)) }) { Text(stringResource(R.string.decline)) }
                                    } else if (o.mine) {
                                        TextButton({ act(mapOf("action" to "withdraw", "offer" to o.id)) }) { Text(stringResource(R.string.withdraw)) }
                                    }
                                }
                                if (t.can_accept) Text(stringResource(R.string.accept_note), style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }
            }
        }
    }
    if (offer) OfferDialog({ offer = false }) { body -> offer = false; act(body) }
}

@Composable
private fun Bubble(m: Msg) {
    val mine = m.mine
    Row(Modifier.fillMaxWidth(), horizontalArrangement = if (mine) Arrangement.End else Arrangement.Start) {
        Column(Modifier.widthIn(max = 300.dp)
            .background(if (mine) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
                        RoundedCornerShape(18.dp, 18.dp, if (mine) 4.dp else 18.dp, if (mine) 18.dp else 4.dp))
            .padding(horizontal = 14.dp, vertical = 10.dp)) {
            val fg = if (mine) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface
            if (m.kind != "text") Text(m.kind_label + if (m.price != null) " · ${m.currency} ${num(m.price)}" else "", color = fg,
                                       style = MaterialTheme.typography.titleSmall)
            if (m.deposit != null) Text(stringResource(R.string.deposit_x, "${m.currency} ${num(m.deposit)}"), color = fg, style = MaterialTheme.typography.bodySmall)
            if (m.valid_until != null) Text(stringResource(R.string.valid_until_x, day(m.valid_until)), color = fg, style = MaterialTheme.typography.bodySmall)
            if (m.body.isNotBlank()) Text(m.body, color = fg)
            Text(time(m.created), color = fg.copy(alpha = .7f), style = MaterialTheme.typography.labelMedium, modifier = Modifier.align(Alignment.End))
        }
    }
}

@Composable
private fun OfferDialog(onDismiss: () -> Unit, onSend: (Map<String, Any?>) -> Unit) {
    var price by remember { mutableStateOf("") }
    var deposit by remember { mutableStateOf("") }
    var currency by remember { mutableStateOf("EGP") }
    var until by remember { mutableStateOf("") }
    var note by remember { mutableStateOf("") }
    var confirm by remember { mutableStateOf(false) }
    AlertDialog(onDismiss, title = { Text(stringResource(R.string.make_offer)) }, text = {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Picker(stringResource(R.string.currency), listOf("EGP", "USD", "GBP", "EUR").map { market.diyar.app.data.KV(it, it) }, currency, Modifier.fillMaxWidth()) { currency = it }
            NumField(stringResource(R.string.price), price, Modifier.fillMaxWidth()) { price = it }
            NumField(stringResource(R.string.deposit_optional), deposit, Modifier.fillMaxWidth()) { deposit = it }
            OutlinedTextField(until, { until = it }, label = { Text(stringResource(R.string.valid_until)) }, placeholder = { Text("2026-12-31") }, singleLine = true)
            OutlinedTextField(note, { note = it }, label = { Text(stringResource(R.string.terms_note)) })
            Row(verticalAlignment = Alignment.CenterVertically) { Checkbox(confirm, { confirm = it }); Text(stringResource(R.string.offer_confirm), style = MaterialTheme.typography.bodySmall) }
        }
    }, confirmButton = {
        TextButton({ onSend(mapOf("action" to "offer", "price" to price, "deposit" to deposit.ifBlank { null }, "currency" to currency,
                                  "valid_until" to until.ifBlank { null }, "body" to note, "confirm" to confirm)) },
                   enabled = price.isNotBlank() && confirm) { Text(stringResource(R.string.send_offer)) }
    }, dismissButton = { TextButton(onDismiss) { Text(stringResource(R.string.cancel)) } })
}
