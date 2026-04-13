from django.db import IntegrityError
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.account.models import SurveyTokenMap
from apps.common.paginations import StandardPagination
from apps.survey.models import Choice, Question, Survey
from apps.survey.serializers import ChoiceSerializer, QuestionSerializer, SurveyDetailSerializer, SurveySerializer
from apps.survey.utils import next_order, require_draft


class SurveyViewSet(viewsets.ModelViewSet):
    """
    Tenant-scoped survey CRUD. The middleware already sets the DB
    ``search_path`` to the caller's tenant schema, so every queryset
    automatically returns only that tenant's data.
    """

    permission_classes = [IsAuthenticated]
    pagination_class = StandardPagination
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Survey.objects.none()
        qs = (
            Survey.objects
            .annotate(question_count=Count("questions"))
            .order_by("-created_at")
        )
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    def get_serializer_class(self):
        if self.action == "retrieve":
            return SurveyDetailSerializer
        return SurveySerializer

    def perform_create(self, serializer):
        survey = serializer.save(created_by=self.request.user)
        SurveyTokenMap.objects.create(
            public_token=survey.public_token,
            organization=self.request.user.organization,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = get_object_or_404(
            Survey.objects.prefetch_related("questions__choices"),
            id=kwargs["pk"],
        )
        return Response(SurveyDetailSerializer(instance).data)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        require_draft(instance)
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        require_draft(instance)
        SurveyTokenMap.objects.filter(public_token=instance.public_token).delete()
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=None, responses={200: SurveySerializer}, summary="Publish (draft → active)")
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        survey = self.get_object()
        try:
            survey.publish()
        except ValueError as exc:
            raise ValidationError(str(exc))
        return Response({
            "status": survey.status,
            "published_at": survey.published_at,
            "share_url": f"/api/guest/surveys/{survey.public_token}/",
        })

    @extend_schema(request=None, responses={200: SurveySerializer}, summary="Close (active → closed)")
    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        survey = self.get_object()
        try:
            survey.close()
        except ValueError as exc:
            raise ValidationError(str(exc))
        return Response({"status": survey.status, "closed_at": survey.closed_at})

    @extend_schema(summary="Aggregated analytics per question", responses={200: dict})
    @action(detail=True, methods=["get"])
    def analytics(self, request, pk=None):
        from apps.guest.models import Answer, SurveyResponse

        survey = self.get_object()
        total_responses = SurveyResponse.objects.filter(
            survey=survey, status=SurveyResponse.Status.PROCESSED,
        ).count()

        questions_data = []
        for question in survey.questions.prefetch_related("choices").order_by("order"):
            base_qs = Answer.objects.filter(question=question, response__status=SurveyResponse.Status.PROCESSED)
            total_answers = base_qs.count()
            q_data: dict = {
                "id": str(question.id),
                "text": question.text,
                "question_type": question.question_type,
                "total_answers": total_answers,
            }
            if question.question_type == Question.QuestionType.RATING:
                agg = base_qs.aggregate(avg=Avg("rating_value"))
                q_data["average"] = round(agg["avg"], 2) if agg["avg"] is not None else None
                min_r, max_r = question.get_rating_bounds()
                q_data["distribution"] = {str(v): base_qs.filter(rating_value=v).count() for v in range(min_r, max_r + 1)}
            elif question.question_type in (Question.QuestionType.SINGLE_CHOICE, Question.QuestionType.MULTIPLE_CHOICE):
                dist = []
                for choice in question.choices.all():
                    count = choice.answers.filter(response__status=SurveyResponse.Status.PROCESSED).count()
                    dist.append({
                        "choice_id": str(choice.id),
                        "text": choice.text,
                        "count": count,
                        "percentage": round(count / total_answers * 100, 1) if total_answers else 0.0,
                    })
                q_data["distribution"] = dist
            questions_data.append(q_data)

        return Response({
            "survey_id": str(survey.id),
            "title": survey.title,
            "total_responses": total_responses,
            "questions": questions_data,
        })


class QuestionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = QuestionSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def _get_survey(self) -> Survey:
        return get_object_or_404(Survey, id=self.kwargs["survey_id"])

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Question.objects.none()
        return self._get_survey().questions.prefetch_related("choices").order_by("order")

    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        return Response({"detail": "Not allowed."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def perform_create(self, serializer):
        survey = self._get_survey()
        require_draft(survey)
        order = serializer.validated_data.get("order")
        if order is None:
            order = next_order(survey.questions)
        try:
            serializer.save(survey=survey, order=order)
        except IntegrityError:
            raise ValidationError({"order": "A question with this order already exists in this survey."})

    def perform_update(self, serializer):
        require_draft(self._get_survey())
        try:
            serializer.save()
        except IntegrityError:
            raise ValidationError({"order": "A question with this order already exists in this survey."})

    def perform_destroy(self, instance):
        require_draft(self._get_survey())
        from apps.guest.models import Answer
        if Answer.objects.filter(question=instance).exists():
            raise ValidationError("Cannot delete a question that already has submitted answers.")
        instance.delete()


class ChoiceViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = ChoiceSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def _get_question(self) -> Question:
        survey = get_object_or_404(Survey, id=self.kwargs["survey_id"])
        question = get_object_or_404(Question, id=self.kwargs["question_id"], survey=survey)
        question.survey = survey
        return question

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Choice.objects.none()
        return self._get_question().choices.order_by("order")

    def retrieve(self, request, *args, **kwargs):
        return Response({"detail": "Not allowed."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def perform_create(self, serializer):
        question = self._get_question()
        require_draft(question.survey)
        if question.question_type not in (Question.QuestionType.SINGLE_CHOICE, Question.QuestionType.MULTIPLE_CHOICE):
            raise ValidationError("Choices can only be added to single_choice or multiple_choice questions.")
        order = serializer.validated_data.get("order")
        if order is None:
            order = next_order(question.choices)
        try:
            serializer.save(question=question, order=order)
        except IntegrityError:
            raise ValidationError({"order": "A choice with this order already exists for this question."})

    def perform_update(self, serializer):
        require_draft(self._get_question().survey)
        serializer.save()

    def perform_destroy(self, instance):
        require_draft(self._get_question().survey)
        instance.delete()
