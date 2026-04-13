from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from apps.account.models import Organization, SurveyTokenMap, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("email",)
    list_display = ("email", "full_name", "organization", "is_active", "is_staff", "date_joined")
    list_filter = ("is_active", "is_staff", "organization")
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Personal info"), {"fields": ("first_name", "last_name")}),
        (_("Organization"), {"fields": ("organization",)}),
        (_("Permissions"), {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        (_("Important dates"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "organization", "password1", "password2")}),
    )
    filter_horizontal = ("groups", "user_permissions")


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "schema_name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug", "schema_name")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("id", "schema_name", "created_at", "updated_at")


@admin.register(SurveyTokenMap)
class SurveyTokenMapAdmin(admin.ModelAdmin):
    list_display = ("public_token", "organization")
    search_fields = ("public_token",)
    autocomplete_fields = ("organization",)
    readonly_fields = ("public_token", "organization")
