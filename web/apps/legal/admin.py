from django.contrib import admin

from .models import LegalRequest, Review, Solicitor


@admin.register(Solicitor)
class SolicitorAdmin(admin.ModelAdmin):
    list_display = ("name", "firm", "city", "phone", "email", "approved", "is_demo")
    list_editable = ("approved",)
    list_filter = ("approved", "region", "is_demo")
    search_fields = ("name", "firm", "city", "email")


@admin.register(LegalRequest)
class LegalRequestAdmin(admin.ModelAdmin):
    list_display = ("created", "user", "solicitor", "service", "status")
    list_filter = ("status", "service")


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("solicitor", "user", "rating", "title", "verified", "approved", "created")
    list_editable = ("approved",)
