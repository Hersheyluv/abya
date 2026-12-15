from django.http import JsonResponse


def health_check(request):
    """Simple liveness probe used by deployment and local dev checks."""
    return JsonResponse({"status": "ok", "service": "abya-backend"})
