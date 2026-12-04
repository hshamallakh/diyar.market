package market.diyar.app.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable data class KV(val k: String = "", val v: String = "", val n: Int = 0, val cities: List<String> = emptyList())

@Serializable data class SiteInfo(val name: String = "Diyar.market", val support_email: String = "", val compare_max: Int = 4)

@Serializable data class Me(
    val id: Int = 0, val email: String = "", val name: String = "", val display_name: String = "", val phone: String = "",
    val phone_verified: Boolean = false, val language: String = "en", val is_staff: Boolean = false, val email_verified: Boolean = false,
    val properties: Int = 0, val shared: Int = 0, val unread: Int = 0, val overdue: Int = 0, val soon: Int = 0,
    val seller_verified: Boolean = false, val site: SiteInfo = SiteInfo(),
)

@Serializable data class StartRes(val channels: List<String> = emptyList(), val phone: String = "", val new_account: Boolean = false,
                                  val wait: Int = 60, val length: Int = 6)

@Serializable data class VerifyRes(val token: String? = null, val me: Me? = null, val need_totp: Boolean = false)

@Serializable data class Meta(
    val regions: List<KV> = emptyList(), val all_regions: List<KV> = emptyList(), val kinds: List<KV> = emptyList(),
    val sorts: List<KV> = emptyList(), val finishings: List<KV> = emptyList(), val furnishings: List<KV> = emptyList(),
    val wanted_kinds: List<KV> = emptyList(), val wanted_types: List<KV> = emptyList(),
)

@Serializable data class Card(
    val id: String = "", val ref: String = "", val title: String = "", val development: String = "", val city: String = "",
    val region: String = "", val region_label: String = "", val price: Double = 0.0, val price_foreign: Double = 0.0,
    val sym: String = "$", val base: String = "USD", val before_foreign: Double = 0.0, val discount_pct: Double = 0.0,
    val remaining: Double = 0.0, val beds: Int = 0, val baths: Int = 0, val size: Double = 0.0, val types: String = "",
    val featured: Boolean = false, val saved: Boolean = false, val ready: Boolean = false, val delivery: String = "",
    val photo: String = "", val illustrative: Boolean = false, val negotiable: Boolean = false,
    val lat: Double? = null, val lon: Double? = null,
)

@Serializable data class Page(val items: List<Card> = emptyList(), val page: Int = 1, val total: Int = 0, val more: Boolean = false)

@Serializable data class Photo(val id: Int = 0, val url: String = "", val caption: String = "", val illustrative: Boolean = false, val credit: String = "")

@Serializable data class UnitInfo(
    val id: Int = 0, val label: String = "", val type: String = "", val beds: Int? = null, val baths: Int? = null, val size: Double? = null,
    val floor: String = "", val flat: String = "", val building: String = "", val plot: String = "", val garden: Boolean = false,
    val garden_area: Double? = null, val pool: Boolean = false, val villa_kind: String = "", val land_area: Double? = null,
)

@Serializable data class Value(val paid: Double = 0.0, val adjusted: Double = 0.0, val gain_pct: Double = 0.0, val over: Double = 0.0,
                               val discount: Double = 0.0, val price: Double = 0.0, val remaining: Double = 0.0, val total: Double = 0.0,
                               val now_rate: Double = 0.0, val approx: Boolean = false)

@Serializable data class Plan(val installment: Double? = null, val frequency: String? = null, val years_left: Double? = null, val last_due: String? = null)

@Serializable data class Seller(val name: String = "", val type: String = "", val verified: Boolean = true, val phone: String = "", val whatsapp: String = "")

@Serializable data class Listing(
    val id: String = "", val ref: String = "", val title: String = "", val development: String = "", val city: String = "",
    val region_label: String = "", val price: Double = 0.0, val price_foreign: Double = 0.0, val sym: String = "$",
    val before_foreign: Double = 0.0, val discount_pct: Double = 0.0, val remaining: Double = 0.0, val beds: Int = 0, val baths: Int = 0,
    val size: Double = 0.0, val types: String = "", val featured: Boolean = false, val saved: Boolean = false, val ready: Boolean = false,
    val delivery: String = "", val negotiable: Boolean = false, val lat: Double? = null, val lon: Double? = null,
    val photos: List<Photo> = emptyList(), val description: String = "", val notes: String = "", val address: String = "",
    val facts: List<KV> = emptyList(), val facilities: List<String> = emptyList(), val utilities: List<String> = emptyList(),
    val amenities: List<String> = emptyList(), val units: List<UnitInfo> = emptyList(), val mortgaged: Boolean = false,
    val disputes: Boolean = false, val legal_notes: String = "", val value: Value = Value(), val plan: Plan = Plan(),
    val seller: Seller = Seller(), val views: Int = 0, val own: Boolean = false, val thread: Int? = null, val share_url: String = "",
    val booklet_url: String = "", val similar: List<Card> = emptyList(),
)

@Serializable data class CompareRes(val items: List<CompareItem> = emptyList(), val labels: Map<String, String> = emptyMap())
@Serializable data class CompareItem(val id: String = "", val title: String = "", val photo: String = "", val rows: Map<String, String> = emptyMap())

@Serializable data class MapRes(val points: List<Card> = emptyList())

@Serializable data class Pay(
    val id: Int = 0, val type: String = "", val label: String = "", val due_date: String? = null, val due: Double = 0.0,
    val paid: Double? = null, val paid_date: String? = null, val remaining: Double = 0.0, val status: String = "", val days: Int? = null,
    val method: String = "", val reference: String = "", val notes: String = "", val receipts: Int = 0,
    val property: String = "", val property_id: Int = 0,
)

@Serializable data class MyCard(
    val id: Int = 0, val name: String = "", val development: String = "", val city: String = "", val types: String = "",
    val beds: Int = 0, val size: Double = 0.0, val total: Double = 0.0, val paid: Double = 0.0, val out: Double = 0.0, val pct: Int = 0,
    @SerialName("next") val nextPay: Pay? = null, val overdue: Int = 0, val photo: String = "", val ready: Boolean = false,
    val listed: Boolean = false, val listing_status: String = "", val share: Int? = null, val owner: String = "",
)

@Serializable data class Kpis(val total: Double = 0.0, val paid: Double = 0.0, val out: Double = 0.0, val pct: Int = 0, val next12: Double = 0.0,
                              val next12_month: Double = 0.0, val tax_annual: Double = 0.0, @SerialName("next") val nextPay: Pay? = null)

@Serializable data class Dashboard(val kpis: Kpis? = null, val overdue: List<Pay> = emptyList(), val soon: List<Pay> = emptyList(),
                                   val overdue_total: Double = 0.0, val soon_total: Double = 0.0, val properties: List<MyCard> = emptyList(),
                                   val shared: List<MyCard> = emptyList())

@Serializable data class FileInfo(val id: Int = 0, val name: String = "", val type: String = "", val photo: Boolean = false,
                                  val cover: Boolean = false, val public: Boolean = false, val caption: String = "", val size: String = "",
                                  val ext: String = "", val created: String = "", val url: String = "", val illustrative: Boolean = false)

@Serializable data class ContactInfo(val name: String = "", val job: String = "", val company: String = "", val phones: List<String> = emptyList(),
                                     val whatsapp: String = "", val email: String = "", val main: Boolean = false)

@Serializable data class ReminderInfo(val title: String = "", val date: String? = null, val repeat: String = "", val amount: Double? = null, val on: Boolean = true)

@Serializable data class ListingState(val listed: Boolean = false, val status: String = "", val views: Int = 0, val public_id: String = "")

@Serializable data class TaxShort(val annual: Double = 0.0, val due: Boolean = false)

@Serializable data class MyProperty(
    val id: Int = 0, val name: String = "", val development: String = "", val city: String = "", val types: String = "",
    val total: Double = 0.0, val paid: Double = 0.0, val out: Double = 0.0, val pct: Int = 0, @SerialName("next") val nextPay: Pay? = null,
    val overdue: Int = 0, val photo: String = "", val address: String = "", val developer: String = "", val contract_value: Double? = null,
    val construction: String = "", val delivery: String? = null, val finishing: String = "", val notes: String = "",
    val units: List<UnitInfo> = emptyList(), val payments: List<Pay> = emptyList(), val photos: List<FileInfo> = emptyList(),
    val documents: List<FileInfo> = emptyList(), val contacts: List<ContactInfo> = emptyList(), val reminders: List<ReminderInfo> = emptyList(),
    val tax: TaxShort = TaxShort(), val listing: ListingState = ListingState(), val methods: List<KV> = emptyList(),
    val doc_types: List<KV> = emptyList(), val web: Map<String, String> = emptyMap(), val owner: String = "",
)

@Serializable data class Schedule(val payments: List<Pay> = emptyList())

@Serializable data class ThreadRow(val id: Int = 0, val ref: String = "", val title: String = "", val role: String = "", val other: String = "",
                                   val unread: Int = 0, val last_at: String = "", val last: String = "", val agreed: Boolean = false,
                                   val listing: String = "", val photo: String = "")

@Serializable data class Threads(val threads: List<ThreadRow> = emptyList())

@Serializable data class Msg(val id: Int = 0, val kind: String = "text", val kind_label: String = "", val mine: Boolean = false,
                             val sender: String = "", val body: String = "", val price: Double? = null, val currency: String = "",
                             val deposit: Double? = null, val valid_until: String? = null, val status: String = "",
                             val ref_offer: Int? = null, val created: String = "")

@Serializable data class ThreadFull(val id: Int = 0, val ref: String = "", val role: String = "", val title: String = "", val other: String = "",
                                    val listing: String = "", val messages: List<Msg> = emptyList(), val open_offer: Msg? = null,
                                    val can_accept: Boolean = false, val agreed: Boolean = false, val web: Map<String, String> = emptyMap())

@Serializable data class PollMsg(val id: Int = 0, val thread: Int = 0, val sender: String = "", val kind: String = "", val body: String = "", val title: String = "")
@Serializable data class PollDue(val id: Int = 0, val property: String = "", val due_date: String? = null, val remaining: Double = 0.0, val days: Int? = null)
@Serializable data class Poll(val latest: Int = 0, val unread: Int = 0, val messages: List<PollMsg> = emptyList(), val overdue: Int = 0,
                              val soon: List<PollDue> = emptyList())

@Serializable data class TaxResult(val market_value: Double = 0.0, val capital: Double = 0.0, val rental: Double = 0.0, val deduction: Double = 0.0,
                                   val net: Double = 0.0, val threshold: Double = 0.0, val taxable: Double = 0.0, val gross: Double = 0.0,
                                   val discount: Double = 0.0, val annual: Double = 0.0, val half: Double = 0.0, val cycle: Double = 0.0,
                                   val deduction_pct: Int = 30)
@Serializable data class TaxMine(val id: Int = 0, val name: String = "", val annual: Double = 0.0, val due: Boolean = false)
@Serializable data class TaxRes(val result: TaxResult = TaxResult(), val mine: List<TaxMine> = emptyList(), val note: String = "")

@Serializable data class DevRow(val slug: String = "", val name: String = "", val projects: Int = 0, val website: String = "")
@Serializable data class Guides(val developers: List<DevRow> = emptyList(), val regions: List<KV> = emptyList())
@Serializable data class Project(val name: String = "", val region: String = "", val area: String = "", val kind: String = "", val url: String = "")
@Serializable data class DevFull(val slug: String = "", val name: String = "", val about: String = "", val website: String = "", val hotline: String = "",
                                 val email: String = "", val contact_note: String = "", val checked: String? = null, val projects: List<Project> = emptyList())

@Serializable data class Review(val rating: Int = 0, val title: String = "", val text: String = "", val verified: Boolean = false,
                                val created: String = "", val name: String = "")
@Serializable data class Solicitor(val id: Int = 0, val name: String = "", val firm: String = "", val region: String = "", val city: String = "",
                                   val languages: String = "", val services: List<String> = emptyList(), val rating: Double = 0.0, val reviews: Int = 0,
                                   val demo: Boolean = false, val address: String = "", val phone: String = "", val whatsapp: String = "",
                                   val website: String = "", val about: String = "", val fees: String = "", val bar_number: String = "",
                                   val review_list: List<Review> = emptyList(), val web: Map<String, String> = emptyMap())
@Serializable data class Solicitors(val solicitors: List<Solicitor> = emptyList())

@Serializable data class Want(val id: Int = 0, val ref: String = "", val kind: String = "", val kind_label: String = "", val type: String = "",
                              val region: String = "", val area: String = "", val budget: Double? = null, val bedrooms: Int? = null,
                              val ready_only: Boolean = false, val notes: String = "", val created: String = "", val status: String = "",
                              val status_label: String = "", val name: String = "", val phone: String = "", val email: String = "")
@Serializable data class Wants(val items: List<Want> = emptyList())

@Serializable data class Agent(val id: Int = 0, val name: String = "", val type: String = "", val city: String = "", val areas: String = "",
                               val listings: Int = 0, val phone: String = "")
@Serializable data class Agents(val people: List<Agent> = emptyList())
