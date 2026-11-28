from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.html import escape

from apps.events.models import Event, EventCategory


def home(request):
    events = (
        Event.objects.filter(status=Event.Status.PUBLISHED)
        .select_related("category", "venue", "organizer")
        .prefetch_related("ticket_types")
        .order_by("start_datetime")
    )
    return render(
        request,
        "home.html",
        {
            "events": events,
            "categories": EventCategory.objects.all(),
            "featured": events.filter(featured=True)[:3],
        },
    )


def robots_txt(request):
    base_url = settings.SITE_URL.rstrip("/")
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /api/",
        "Disallow: /dashboard/",
        "Disallow: /profile/",
        "Disallow: /checkout/",
        "Disallow: /booking/",
        "Disallow: /payment/",
        "Disallow: /scan/",
        f"Sitemap: {base_url}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    base_url = settings.SITE_URL.rstrip("/")
    entries = [
        ("/", None, "1.0"),
        ("/login/", None, "0.5"),
        ("/register/", None, "0.6"),
    ]
    events = Event.objects.filter(status=Event.Status.PUBLISHED).only("slug", "updated_at")
    for event in events:
        entries.append((reverse("event_detail", kwargs={"slug": event.slug}), event.updated_at, "0.8"))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, modified, priority in entries:
        lines.extend(
            [
                "  <url>",
                f"    <loc>{escape(base_url + path)}</loc>",
            ]
        )
        if modified:
            lines.append(f"    <lastmod>{modified.strftime('%Y-%m-%d')}</lastmod>")
        lines.extend([f"    <priority>{priority}</priority>", "  </url>"])
    lines.append("</urlset>")
    return HttpResponse("\n".join(lines), content_type="application/xml; charset=utf-8")


def handler404(request, exception):
    return render(
        request,
        "error.html",
        {"code": 404, "message": "This page or event could not be found."},
        status=404,
    )


def handler500(request):
    return render(
        request,
        "error.html",
        {"code": 500, "message": "Something went wrong. Please try again."},
        status=500,
    )
