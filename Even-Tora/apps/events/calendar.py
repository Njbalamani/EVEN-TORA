from datetime import timezone as dt_timezone

from django.conf import settings
from django.utils import timezone


def escape_ics(value):
    return (
        str(value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def ics_time(value):
    return value.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def build_event_ics(event, attendee=None, extra_description=None):
    site_url = getattr(settings, "SITE_URL", "http://127.0.0.1:8000").rstrip("/")
    description_parts = [event.description]
    if attendee:
        description_parts.append(f"Ticket holder: {attendee.display_name}")
    if extra_description:
        description_parts.append(extra_description)
    description = "\n".join(description_parts)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Eventora//Event Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:event-{event.id}@eventora",
        f"DTSTAMP:{ics_time(timezone.now())}",
        f"DTSTART:{ics_time(event.start_datetime)}",
        f"DTEND:{ics_time(event.end_datetime)}",
        f"SUMMARY:{escape_ics(event.title)}",
        f"DESCRIPTION:{escape_ics(description)}",
        f"LOCATION:{escape_ics(event.venue.address or event.venue.name)}",
        f"URL:{site_url}/events/{event.slug}/",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"


def build_ticket_ics(ticket):
    content = build_event_ics(
        ticket.booking.event,
        attendee=ticket.attendee,
        extra_description=f"Booking: {ticket.booking.reference}\nTicket token: {ticket.token}",
    )
    return content.replace(
        f"UID:event-{ticket.booking.event.id}@eventora",
        f"UID:ticket-{ticket.id}@eventora",
    ).replace(
        f"SUMMARY:{escape_ics(ticket.booking.event.title)}",
        f"SUMMARY:{escape_ics(ticket.booking.event.title)} - Your Eventora ticket",
    )
