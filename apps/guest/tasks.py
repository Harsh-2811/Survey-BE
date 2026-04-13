import logging
from datetime import datetime, timezone
from celery import shared_task
from django.db import transaction

from apps.common.tenant import reset_schema, set_tenant_schema

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30, acks_late=True, name="responses.process_survey_response")
def process_survey_response(self, response_id: str, schema_name: str) -> dict:
    from apps.guest.models import SurveyResponse

    set_tenant_schema(schema_name)
    try:
        with transaction.atomic():
            response = (
                SurveyResponse.objects.select_for_update(nowait=True)
                .select_related("survey")
                .get(id=response_id, status=SurveyResponse.Status.PENDING)
            )
            response.status = SurveyResponse.Status.PROCESSING
            response.save(update_fields=["status", "updated_at"])

        create_answers(response)

        with transaction.atomic():
            response.status = SurveyResponse.Status.PROCESSED
            response.processed_at = datetime.now(tz=timezone.utc)
            response.save(update_fields=["status", "processed_at", "updated_at"])

        logger.info("Processed SurveyResponse %s in schema %s.", response_id, schema_name)
        return {"status": "processed", "response_id": response_id}

    except SurveyResponse.DoesNotExist:
        logger.warning("SurveyResponse %s not found or already processed.", response_id)
        return {"status": "skipped", "response_id": response_id}

    except Exception as exc:
        logger.exception("Failed to process SurveyResponse %s: %s", response_id, exc)
        try:
            cur = SurveyResponse.objects.values_list("retry_count", flat=True).get(id=response_id)
            SurveyResponse.objects.filter(id=response_id).update(
                status=SurveyResponse.Status.PENDING,
                failure_reason=str(exc),
                retry_count=cur + 1,
            )
        except SurveyResponse.DoesNotExist:
            pass
        raise self.retry(exc=exc, countdown=2 ** self.request.retries * 30)
    finally:
        reset_schema()


def create_answers(response) -> None:
    from apps.guest.models import Answer
    from apps.survey.models import Choice, Question

    payload_answers = (response.raw_payload or {}).get("answers", [])
    question_ids = [item["question_id"] for item in payload_answers]
    questions = {
        str(q.id): q
        for q in Question.objects.filter(id__in=question_ids, survey=response.survey).prefetch_related("choices")
    }

    answers_to_create = []
    choice_links: list[tuple] = []

    for item in payload_answers:
        question = questions.get(str(item["question_id"]))
        if not question:
            continue

        answer = Answer(response=response, question=question)
        value = item.get("value")

        if question.question_type == Question.QuestionType.TEXT:
            answer.text_value = str(value) if value is not None else ""
        elif question.question_type == Question.QuestionType.RATING:
            answer.rating_value = int(value) if value is not None else None
        elif question.question_type in (Question.QuestionType.SINGLE_CHOICE, Question.QuestionType.MULTIPLE_CHOICE):
            choice_ids = value if isinstance(value, list) else [value]
            choice_links.append((answer, [str(c) for c in choice_ids if c]))

        answers_to_create.append(answer)

    created_answers = Answer.objects.bulk_create(answers_to_create, ignore_conflicts=False)

    for answer_obj, cids in choice_links:
        saved = next((a for a in created_answers if str(a.question_id) == str(answer_obj.question_id)), None)
        if saved and cids:
            saved.selected_choices.set(Choice.objects.filter(id__in=cids, question=answer_obj.question))
