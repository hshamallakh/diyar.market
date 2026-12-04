from django.contrib import admin

from .models import Developer, Project


class ProjectInline(admin.TabularInline):
    model = Project
    extra = 1


@admin.register(Developer)
class DeveloperAdmin(admin.ModelAdmin):
    list_display = ("name", "hotline", "website", "active", "checked")
    list_editable = ("active",)
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ProjectInline]
