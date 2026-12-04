from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as Base

from .models import User


@admin.register(User)
class UserAdmin(Base):
    ordering = ("email",)
    list_display = ("email", "full_name", "country", "is_staff", "date_joined")
    search_fields = ("email", "full_name", "phone")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("full_name", "phone", "whatsapp", "country", "city", "address", "contact_email")}),
        ("Preferences", {"fields": ("language", "currency", "theme", "email_2fa", "reminders_enabled", "reminder_days")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),)
