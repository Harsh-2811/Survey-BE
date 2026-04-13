import logging
import re
from uuid import UUID

from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin

from apps.common.tenant import reset_schema, set_tenant_schema

logger = logging.getLogger(__name__)

GUEST_TOKEN_RE = re.compile(
    r"^/api/guest/surveys/(?P<token>[0-9a-f\-]{36})/"
)

SKIP_TENANT_PREFIXES = (
    "/api/accounts/",
    "/admin/",
    "/api/schema/",
    "/api/docs/",
)


class TenantMiddleware(MiddlewareMixin):
    """
    Sets the PostgreSQL ``search_path`` per-request so that tenant models
    resolve to the correct schema.

    * Authenticated (JWT) requests → schema from ``user.organization``
    * Guest survey endpoints → schema looked up via ``SurveyTokenMap``
    * Account / admin / docs endpoints → public schema (no switch)
    """

    def process_request(self, request):
        request._tenant_schema_set = False
        path = request.path

        if any(path.startswith(p) for p in SKIP_TENANT_PREFIXES):
            return None

        guest_match = GUEST_TOKEN_RE.match(path)
        if guest_match:
            return self._resolve_guest_tenant(request, guest_match.group("token"))

        return self._resolve_jwt_tenant(request)

    def process_response(self, request, response):
        if getattr(request, "_tenant_schema_set", False):
            try:
                reset_schema()
            except Exception:
                logger.exception("Failed to reset search_path after request")
        return response

    def _resolve_jwt_tenant(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header.startswith("Bearer "):
            return None

        token_str = auth_header.split(" ", 1)[1]
        try:
            from rest_framework_simplejwt.tokens import AccessToken

            validated = AccessToken(token_str)
            user_id = validated["user_id"]
        except Exception:
            return None

        from apps.account.models import User

        try:
            user = User.objects.select_related("organization").get(id=user_id)
        except User.DoesNotExist:
            return None

        org = user.organization
        if not org or not org.schema_name:
            return None

        set_tenant_schema(org.schema_name)
        request._tenant_schema_set = True
        return None

    def _resolve_guest_tenant(self, request, token_str):
        try:
            token_uuid = UUID(token_str)
        except ValueError:
            return JsonResponse({"detail": "Invalid survey token."}, status=400)

        from apps.account.models import SurveyTokenMap

        try:
            mapping = SurveyTokenMap.objects.select_related("organization").get(
                public_token=token_uuid
            )
        except SurveyTokenMap.DoesNotExist:
            return JsonResponse({"detail": "Survey not found."}, status=404)

        schema = mapping.organization.schema_name
        if not schema:
            return JsonResponse({"detail": "Tenant not configured."}, status=500)

        set_tenant_schema(schema)
        request._tenant_schema_set = True
        return None
