from django.urls import path
from apps.guest.views import GuestSurveyViewSet

app_name = "guest"

retrieve_survey = GuestSurveyViewSet.as_view({"get": "retrieve"})
submit_response = GuestSurveyViewSet.as_view({"post": "submit"})

urlpatterns = [
    path("surveys/<uuid:guest_token>/", retrieve_survey, name="survey-detail"),
    path("surveys/<uuid:guest_token>/submit/", submit_response, name="survey-submit"),
]
