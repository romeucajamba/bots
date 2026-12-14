from django.db import connection
from django.http import JsonResponse


def health(request):
    """Liveness + database check. No auth, no sensitive data."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse({"status": "error", "database": "down"}, status=503)
    return JsonResponse({"status": "ok", "database": "up"})
