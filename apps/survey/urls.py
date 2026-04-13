from django.urls import path
from rest_framework.routers import DefaultRouter
from apps.survey.views import ChoiceViewSet, QuestionViewSet, SurveyViewSet

app_name = "surveys"

router = DefaultRouter()
router.register("", SurveyViewSet, basename="survey")

question_list = QuestionViewSet.as_view({"get": "list", "post": "create"})
question_detail = QuestionViewSet.as_view({"patch": "partial_update", "delete": "destroy"})
choice_list = ChoiceViewSet.as_view({"get": "list", "post": "create"})
choice_detail = ChoiceViewSet.as_view({"patch": "partial_update", "delete": "destroy"})

urlpatterns = router.urls + [
    path("<uuid:survey_id>/questions/", question_list, name="question-list"),
    path("<uuid:survey_id>/questions/<uuid:pk>/", question_detail, name="question-detail"),
    path("<uuid:survey_id>/questions/<uuid:question_id>/choices/", choice_list, name="choice-list"),
    path("<uuid:survey_id>/questions/<uuid:question_id>/choices/<uuid:pk>/", choice_detail, name="choice-detail"),
]
