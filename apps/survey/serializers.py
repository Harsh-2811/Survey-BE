from rest_framework import serializers
from apps.survey.models import Choice, Question, Survey


class ChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Choice
        fields = ["id", "text", "order"]
        read_only_fields = ["id"]


class QuestionSerializer(serializers.ModelSerializer):
    choices = ChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ["id", "text", "question_type", "order", "is_required", "config", "choices", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs: dict) -> dict:
        qt = attrs.get("question_type") or (self.instance.question_type if self.instance else None)
        config = attrs.get("config") or (self.instance.config if self.instance else {})

        if qt == Question.QuestionType.RATING:
            min_r = config.get("min_rating", 1)
            max_r = config.get("max_rating", 5)
            if not (isinstance(min_r, int) and isinstance(max_r, int)):
                raise serializers.ValidationError({"config": "min_rating and max_rating must be integers."})
            if min_r >= max_r:
                raise serializers.ValidationError({"config": "min_rating must be less than max_rating."})
        return attrs

    def create(self, validated_data: dict) -> Question:
        if validated_data.get("question_type") == Question.QuestionType.RATING and not validated_data.get("config"):
            validated_data["config"] = {"min_rating": 1, "max_rating": 5}
        return super().create(validated_data)


class SurveySerializer(serializers.ModelSerializer):
    question_count = serializers.SerializerMethodField()

    class Meta:
        model = Survey
        fields = [
            "id", "title", "description", "status", "public_token",
            "allow_multiple_submissions", "published_at", "closed_at",
            "question_count", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "public_token",
            "published_at", "closed_at", "created_at", "updated_at",
        ]

    def get_question_count(self, obj: Survey) -> int:
        if hasattr(obj, "question_count"):
            return obj.question_count
        return obj.questions.count()


class SurveyDetailSerializer(serializers.ModelSerializer):
    questions = QuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Survey
        fields = [
            "id", "title", "description", "status", "public_token",
            "allow_multiple_submissions", "published_at", "closed_at",
            "questions", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "public_token",
            "published_at", "closed_at", "created_at", "updated_at",
        ]
