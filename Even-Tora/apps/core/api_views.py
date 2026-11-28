from django.conf import settings
from django.db import connection
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    checks = {}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "unavailable"
    checks["celery"] = "configured" if settings.CELERY_BROKER_URL else "unavailable"
    healthy = checks["database"] == "ok" and checks["celery"] == "configured"
    return Response(
        {
            "status": "ok" if healthy else "degraded",
            "service": "Eventora",
            "checked_at": timezone.now(),
            "checks": checks,
        },
        status=200 if healthy else 503,
    )


class NotificationAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = request.user.notifications.all()
        data = [
            {
                "id": item.id,
                "title": item.title,
                "message": item.message,
                "notification_type": item.notification_type,
                "is_read": item.is_read,
                "created_at": item.created_at,
            }
            for item in notifications
        ]
        return Response({"results": data, "unread_count": notifications.filter(is_read=False).count()})

    def post(self, request):
        ids = request.data.get("ids") or []
        queryset = request.user.notifications.filter(is_read=False)
        if request.data.get("all"):
            pass
        elif ids:
            queryset = queryset.filter(id__in=ids)
        else:
            queryset = queryset.none()
        updated = queryset.update(is_read=True, read_at=timezone.now())
        return Response({"updated": updated, "unread_count": request.user.notifications.filter(is_read=False).count()})


def api_docs(request):
    html = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Eventora API documentation</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
  <style>
    body { margin: 0; background: #080d19; color: #e8edf5; font-family: Inter, system-ui, sans-serif; }
    .docs-header { max-width: 1200px; margin: 0 auto; padding: 28px 24px 8px; }
    .docs-header h1 { margin: 0 0 6px; color: #d4af37; font-size: 28px; }
    .docs-header p { margin: 0; color: #8e9bb0; }
    .docs-header a { color: #d4af37; }
    .swagger-ui { background: transparent; }
    .swagger-ui .topbar { display: none; }
  </style>
</head>
<body>
  <header class="docs-header">
    <h1>Eventora API</h1>
    <p>Interactive reference for events, bookings, payments, tickets and organizer tools. <a href="/api/schema/">OpenAPI JSON</a></p>
  </header>
  <div id="swagger-ui"></div>
  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({
      url: "/api/schema/",
      dom_id: "#swagger-ui",
      deepLinking: true,
      presets: [SwaggerUIBundle.presets.apis],
      layout: "BaseLayout"
    });
  </script>
</body>
</html>"""
    return HttpResponse(html, content_type="text/html; charset=utf-8")
