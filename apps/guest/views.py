from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from apps.account.models import SurveyTokenMap
from apps.survey.models import Survey
from apps.guest.models import SurveyResponse
from apps.guest.serializers import GuestSurveySerializer, SubmitResponseSerializer
from apps.guest.tasks import process_survey_response
from apps.guest.utils import get_client_ip


class GuestSubmitThrottle(AnonRateThrottle):
    scope = "Guest_submit"


class GuestSurveyViewSet(viewsets.ModelViewSet):
    """
    Guest endpoints for respondents (no auth).
    The ``TenantMiddleware`` resolves the tenant schema from the
    ``SurveyTokenMap`` before the view executes, so ORM queries
    automatically hit the correct tenant schema.
    """

    queryset = Survey.objects.prefetch_related("questions__choices")
    serializer_class = GuestSurveySerializer
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]
    lookup_field = "public_token"
    lookup_url_kwarg = "guest_token"
    http_method_names = ["get", "post", "head", "options"]

    @extend_schema(responses={200: GuestSurveySerializer}, summary="Retrieve active survey (no auth)")
    def retrieve(self, request, *args, **kwargs):
        survey = self.get_object()
        if not survey.is_accepting_responses:
            return Response(
                {"detail": "This survey is not currently accepting responses."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(self.get_serializer(survey).data)

    @extend_schema(
        request=SubmitResponseSerializer,
        responses={202: {"type": "object", "properties": {"detail": {"type": "string"}, "response_id": {"type": "string"}}}},
        summary="Submit answers — returns 202 immediately, Celery processes async",
    )
    @action(detail=True, methods=["post"], serializer_class=SubmitResponseSerializer, url_path="submit", throttle_classes=[GuestSubmitThrottle])
    def submit(self, request, **kwargs):
        survey = self.get_object()

        if not survey.is_accepting_responses:
            return Response(
                {"detail": "This survey is not currently accepting responses."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = SubmitResponseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        respondent_session = data["respondent_session"]
        answers_input = data["answers"]

        if not survey.allow_multiple_submissions:
            if SurveyResponse.objects.filter(survey=survey, respondent_session=respondent_session).exists():
                return Response(
                    {"detail": "You have already submitted a response to this survey."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        survey_questions = {str(q.id): q for q in survey.questions.all()}
        answered_ids = {str(a["question_id"]) for a in answers_input}

        invalid_ids = answered_ids - set(survey_questions.keys())
        if invalid_ids:
            return Response(
                {"answers": [f"Unknown question_id(s): {list(invalid_ids)}"]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        missing_required = [qid for qid, q in survey_questions.items() if q.is_required and qid not in answered_ids]
        if missing_required:
            return Response(
                {"answers": [f"Required questions not answered: {missing_required}"]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        response_obj = SurveyResponse.objects.create(
            survey=survey,
            respondent_session=respondent_session,
            raw_payload=request.data,
            ip_address=get_client_ip(request),
            status=SurveyResponse.Status.PENDING,
        )

        token_map = SurveyTokenMap.objects.select_related("organization").get(
            public_token=survey.public_token,
        )
        process_survey_response.delay(
            str(response_obj.id),
            token_map.organization.schema_name,
        )

        return Response(
            {"detail": "Response received.", "response_id": str(response_obj.id)},
            status=status.HTTP_202_ACCEPTED,
        )
