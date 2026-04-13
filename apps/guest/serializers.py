import uuid
from rest_framework import serializers
from apps.survey.models import Choice, Question, Survey


class GuestChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Choice
        fields = ["id", "text", "order"]


class GuestQuestionSerializer(serializers.ModelSerializer):
    choices = GuestChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ["id", "text", "question_type", "order", "is_required", "config", "choices"]


class GuestSurveySerializer(serializers.ModelSerializer):
    questions = GuestQuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Survey
        fields = ["title", "description", "allow_multiple_submissions", "questions"]


class AnswerInputSerializer(serializers.Serializer):
    question_id = serializers.UUIDField()
    value = serializers.JSONField(allow_null=True)


class SubmitResponseSerializer(serializers.Serializer):
    respondent_session = serializers.UUIDField(required=False, default=uuid.uuid4)
    answers = AnswerInputSerializer(many=True)

    def validate_answers(self, value: list) -> list:
        if not value:
            raise serializers.ValidationError("At least one answer is required.")
        ids = [str(a["question_id"]) for a in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Each question can only appear once per submission.")
        return value
