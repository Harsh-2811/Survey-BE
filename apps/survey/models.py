import uuid
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from apps.account.models import Organization, User
from apps.common.models import BaseModel


class Survey(BaseModel):
    """
    Status lifecycle: draft → active → closed.
    Belongs to exactly one Organization (tenant boundary).
    """

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        ACTIVE = "active", _("Active")
        CLOSED = "closed", _("Closed")

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="surveys", db_index=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="surveys_created")
    title = models.CharField(max_length=500)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    public_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    allow_multiple_submissions = models.BooleanField(default=True)
    published_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Survey")
        verbose_name_plural = _("Surveys")
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} [{self.status}]"

    def publish(self) -> None:
        if self.status != self.Status.DRAFT:
            raise ValueError(f"Cannot publish a survey with status '{self.status}'.")
        if not self.questions.exists():
            raise ValueError("A survey must have at least one question before publishing.")
        self.status = self.Status.ACTIVE
        self.published_at = timezone.now()
        self.save(update_fields=["status", "published_at", "updated_at"])

    def close(self) -> None:
        if self.status != self.Status.ACTIVE:
            raise ValueError(f"Cannot close a survey with status '{self.status}'.")
        self.status = self.Status.CLOSED
        self.closed_at = timezone.now()
        self.save(update_fields=["status", "closed_at", "updated_at"])

    @property
    def is_accepting_responses(self) -> bool:
        return self.status == self.Status.ACTIVE


class Question(BaseModel):
    class QuestionType(models.TextChoices):
        TEXT = "text", _("Text")
        SINGLE_CHOICE = "single_choice", _("Single Choice")
        MULTIPLE_CHOICE = "multiple_choice", _("Multiple Choice")
        RATING = "rating", _("Rating")

    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name="questions", db_index=True)
    text = models.TextField()
    question_type = models.CharField(max_length=30, choices=QuestionType.choices, db_index=True)
    order = models.PositiveIntegerField(default=0, db_index=True)
    is_required = models.BooleanField(default=False)
    config = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["order", "created_at"]
        verbose_name = _("Question")
        verbose_name_plural = _("Questions")
        constraints = [
            models.UniqueConstraint(fields=["survey", "order"], name="unique_question_order_per_survey"),
        ]
        indexes = [
            models.Index(fields=["survey", "order"]),
        ]

    def __str__(self) -> str:
        return f"[{self.get_question_type_display()}] {self.text[:80]}"

    @property
    def is_choice_type(self) -> bool:
        return self.question_type in (self.QuestionType.SINGLE_CHOICE, self.QuestionType.MULTIPLE_CHOICE)

    def get_rating_bounds(self) -> tuple[int, int]:
        return (self.config.get("min_rating", 1), self.config.get("max_rating", 5))


class Choice(BaseModel):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="choices", db_index=True)
    text = models.CharField(max_length=500)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]
        verbose_name = _("Choice")
        verbose_name_plural = _("Choices")
        constraints = [
            models.UniqueConstraint(fields=["question", "order"], name="unique_choice_order_per_question"),
        ]

    def __str__(self) -> str:
        return self.text
