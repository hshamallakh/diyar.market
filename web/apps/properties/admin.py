from django.contrib import admin

from .models import BankAccount, Contact, Document, Payment, Property, Reminder, Unit


class UnitInline(admin.TabularInline):
    model = Unit
    extra = 0


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    fields = ("due_date", "payment_type", "label", "amount_due", "amount_paid", "paid_date")


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("name", "development", "owner", "construction", "is_listed", "updated")
    list_filter = ("is_listed", "construction", "purchase_type")
    search_fields = ("name", "development", "owner__email")
    inlines = [UnitInline, PaymentInline]


admin.site.register([Contact, Document, BankAccount])


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("property", "label", "payment_type", "due_date", "amount_due", "amount_paid", "paid_date")
    list_filter = ("payment_type",)
    search_fields = ("label", "property__name", "property__owner__email")
    date_hierarchy = "due_date"


@admin.register(Reminder)
class ReminderAdmin(admin.ModelAdmin):
    list_display = ("title", "property", "due_date", "repeat", "active")
