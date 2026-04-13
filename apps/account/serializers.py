import uuid
from django.db import transaction
from django.utils.text import slugify
from rest_framework import serializers
from apps.account.models import Organization, User
from apps.common.tenant import create_tenant_schema, schema_name_for_slug


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ["id", "name", "slug", "schema_name"]


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    first_name = serializers.CharField(max_length=150, default="", allow_blank=True)
    last_name = serializers.CharField(max_length=150, default="", allow_blank=True)
    org_name = serializers.CharField(max_length=255)

    def validate_email(self, value: str) -> str:
        value = value.lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def _unique_slug(self, name: str) -> str:
        base = slugify(name) or f"org-{uuid.uuid4().hex[:8]}"
        slug, n = base, 1
        while Organization.objects.filter(slug=slug).exists():
            slug = f"{base}-{n}"
            n += 1
        return slug

    @transaction.atomic
    def create(self, validated_data: dict) -> User:
        org_name = validated_data.pop("org_name")
        password = validated_data.pop("password")

        slug = self._unique_slug(org_name)
        schema = schema_name_for_slug(slug)

        org = Organization.objects.create(
            name=org_name, slug=slug, schema_name=schema,
        )
        create_tenant_schema(schema)

        return User.objects.create_user(
            password=password, organization=org, **validated_data,
        )


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class UserSerializer(serializers.ModelSerializer):
    organization = OrganizationSerializer(read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "first_name", "last_name", "organization"]
