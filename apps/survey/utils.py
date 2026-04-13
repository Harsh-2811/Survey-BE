from django.db.models import QuerySet
from rest_framework.exceptions import ValidationError


def require_draft(survey) -> None:
    """Raise ValidationError (→ HTTP 400) if the survey is not in draft state."""
    from apps.survey.models import Survey
    if survey.status != Survey.Status.DRAFT:
        raise ValidationError(
            f"This action is only allowed on draft surveys "
            f"(current status: '{survey.status}')."
        )


def next_order(queryset: QuerySet) -> int:
    """Return the next available order value for an ordered queryset."""
    last = queryset.order_by("-order").first()
    return (last.order + 1) if last else 0
