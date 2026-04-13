from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from apps.guest.models import Answer, SurveyResponse


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    fields = ("question", "text_value", "rating_value")
    readonly_fields = ("question", "text_value", "rating_value")
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None) -> bool:
        return False


@admin.register(SurveyResponse)
class SurveyResponseAdmin(admin.ModelAdmin):
    list_display = ("id", "survey", "status", "respondent_session", "ip_address", "submitted_at", "processed_at", "retry_count")
    list_filter = ("status", "survey__organization")
    search_fields = ("survey__title", "respondent_session", "ip_address")
    readonly_fields = ("id", "survey", "respondent_session", "raw_payload", "ip_address", "submitted_at", "processed_at", "retry_count", "created_at", "updated_at")
    inlines = (AnswerInline,)
    date_hierarchy = "submitted_at"
    fieldsets = (
        (None, {"fields": ("id", "survey", "respondent_session", "status", "failure_reason", "retry_count")}),
        (_("Payload"), {"fields": ("raw_payload",), "classes": ("collapse",)}),
        (_("HTTP Metadata"), {"fields": ("ip_address",), "classes": ("collapse",)}),
        (_("Timestamps"), {"fields": ("submitted_at", "processed_at", "created_at", "updated_at"), "classes": ("collapse",)}),
    )

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ("id", "response", "question", "text_value", "rating_value")
    search_fields = ("response__id", "question__text")
    readonly_fields = ("id", "response", "question", "text_value", "rating_value", "created_at", "updated_at")
    filter_horizontal = ("selected_choices",)

    def has_add_permission(self, request) -> bool:
        return False
