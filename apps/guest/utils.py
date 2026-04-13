from rest_framework.request import Request


def get_client_ip(request: Request) -> str | None:
    """Extract client IP from the request, respecting X-Forwarded-For."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
    return ip or None
