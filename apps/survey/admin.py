from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from apps.survey.models import Choice, Question, Survey


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 2
    fields = ("text", "order")
    ordering = ("order",)


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 0
    fields = ("text", "question_type", "order", "is_required", "config")
    ordering = ("order",)
    show_change_link = True


@admin.register(Survey)
class SurveyAdmin(admin.ModelAdmin):
    list_display = ("id","title", "organization", "status", "created_by", "published_at", "closed_at", "created_at")
    list_filter = ("status", "organization")
    search_fields = ("title", "organization__name", "created_by__email")
    autocomplete_fields = ("organization", "created_by")
    readonly_fields = ("id", "public_token", "created_at", "updated_at")
    inlines = (QuestionInline,)
    fieldsets = (
        (None, {"fields": ("id", "organization", "created_by", "title", "description", "status")}),
        (_("Public Link"), {"fields": ("public_token",), "classes": ("collapse",)}),
        (_("Settings"), {"fields": ("allow_multiple_submissions",), "classes": ("collapse",)}),
        (_("Lifecycle"), {"fields": ("published_at", "closed_at"), "classes": ("collapse",)}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "text_preview", "survey", "question_type", "order", "is_required")
    list_filter = ("question_type", "is_required")
    search_fields = ("text", "survey__title")
    autocomplete_fields = ("survey",)
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = (ChoiceInline,)
    ordering = ("survey", "order")

    @admin.display(description="Question")
    def text_preview(self, obj: Question) -> str:
        return obj.text[:80]


@admin.register(Choice)
class ChoiceAdmin(admin.ModelAdmin):
    list_display = ("id", "text", "question", "order")
    search_fields = ("text", "question__text")
    autocomplete_fields = ("question",)
    readonly_fields = ("id", "created_at", "updated_at")
    ordering = ("question", "order")
