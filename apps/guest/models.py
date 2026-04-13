import uuid
from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.common.models import BaseModel


class SurveyResponse(BaseModel):
    """
    Async submission: view stores raw_payload + returns 202 immediately.
    Celery task then creates typed Answer rows.
    Concurrency: select_for_update() prevents two workers processing the same row.
    """

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        PROCESSING = "processing", _("Processing")
        PROCESSED = "processed", _("Processed")
        FAILED = "failed", _("Failed")

    survey = models.ForeignKey("survey.Survey", on_delete=models.CASCADE, related_name="responses", db_index=True)
    respondent_session = models.UUIDField(default=uuid.uuid4, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    raw_payload = models.JSONField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.TextField(blank=True)
    retry_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-submitted_at"]
        verbose_name = _("Survey Response")
        verbose_name_plural = _("Survey Responses")
        indexes = [
            models.Index(fields=["survey", "status"]),
            models.Index(fields=["survey", "-submitted_at"]),
            models.Index(fields=["respondent_session"]),
        ]

    def __str__(self) -> str:
        return f"Response {self.id} for Survey {self.survey_id} [{self.status}]"


class Answer(BaseModel):
    response = models.ForeignKey(SurveyResponse, on_delete=models.CASCADE, related_name="answers", db_index=True)
    question = models.ForeignKey("survey.Question", on_delete=models.PROTECT, related_name="answers", db_index=True)
    text_value = models.TextField(null=True, blank=True)
    rating_value = models.PositiveSmallIntegerField(null=True, blank=True)
    selected_choices = models.ManyToManyField("survey.Choice", blank=True, related_name="answers")

    class Meta:
        ordering = ["question__order"]
        verbose_name = _("Answer")
        verbose_name_plural = _("Answers")
        constraints = [
            models.UniqueConstraint(fields=["response", "question"], name="unique_answer_per_question_per_response"),
        ]
        indexes = [
            models.Index(fields=["question", "rating_value"]),
        ]

    def __str__(self) -> str:
        return f"Answer(response={self.response_id}, question={self.question_id})"
