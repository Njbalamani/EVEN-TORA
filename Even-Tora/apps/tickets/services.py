from io import BytesIO

import qrcode
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import IntegrityError, transaction
from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.models import log_action
from .models import CheckInRecord, QRCodeTicket


def _qr_image(payload):
    qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#0b1020", back_color="#f6f2e8").convert("RGB")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _ticket_pdf(ticket, qr_bytes):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFillColorRGB(0.04, 0.06, 0.12)
    pdf.rect(0, height - 190, width, 190, fill=1, stroke=0)
    pdf.setFillColorRGB(0.83, 0.69, 0.22)
    pdf.setFont("Helvetica-Bold", 34)
    pdf.drawString(48, height - 80, "EVENTORA")
    pdf.setFillColorRGB(1, 1, 1)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(48, height - 125, ticket.booking.event.title[:52])
    pdf.setFont("Helvetica", 11)
    pdf.drawString(48, height - 150, f"{ticket.booking.event.start_datetime:%d %b %Y, %H:%M}")
    pdf.drawString(48, height - 170, ticket.booking.event.venue.name[:60])

    pdf.setFillColorRGB(0.04, 0.06, 0.12)
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(48, height - 235, "TICKET DETAILS")
    pdf.setFont("Helvetica", 11)
    lines = [
        f"Reference: {ticket.booking.reference}",
        f"Ticket type: {ticket.ticket_type.name}",
        f"Ticket: {ticket}",
        f"Attendee: {ticket.attendee.display_name}",
        f"Seat: {ticket.seat if ticket.seat else 'General admission'}",
        f"Issued: {ticket.issued_at:%d %b %Y, %H:%M}" if ticket.issued_at else "",
    ]
    y = height - 260
    for line in lines:
        pdf.drawString(48, y, line)
        y -= 22

    image = ImageReader(BytesIO(qr_bytes))
    pdf.drawImage(image, width - 260, height - 390, width=210, height=210, preserveAspectRatio=True)
    pdf.setFont("Helvetica", 9)
    pdf.drawCentredString(width - 155, height - 410, "Scan at the venue entrance")
    pdf.setStrokeColorRGB(0.83, 0.69, 0.22)
    pdf.line(48, 85, width - 48, 85)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(48, 62, "Non-transferable when scanned. Present a valid photo ID on request.")
    pdf.drawRightString(width - 48, 62, settings.SITE_URL)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def issue_tickets(booking):
    tickets = []
    for item in booking.items.select_related("ticket_type").prefetch_related("seats"):
        seats = list(item.seats.all())
        if not seats:
            seats = [None] * item.quantity
        for sequence in range(1, item.quantity + 1):
            ticket, created = QRCodeTicket.objects.get_or_create(
                booking_item=item,
                sequence=sequence,
                defaults={
                    "booking": booking,
                    "ticket_type": item.ticket_type,
                    "seat": seats[sequence - 1] if sequence <= len(seats) else None,
                    "attendee": booking.user,
                },
            )
            if created:
                ticket.sign()
                qr_bytes = _qr_image(ticket.payload)
                ticket.qr_image.save(f"{ticket.token}.png", ContentFile(qr_bytes), save=False)
                ticket.pdf_file.save(f"{ticket.token}.pdf", ContentFile(_ticket_pdf(ticket, qr_bytes)), save=False)
                ticket.issued_at = timezone.now()
                ticket.save()
            tickets.append(ticket)
    return tickets


def parse_qr_payload(payload):
    parts = (payload or "").strip().split("|")
    if len(parts) != 4 or parts[0] != "EVENTORA" or not parts[1].isdigit():
        return None, None, None
    return int(parts[1]), parts[2], parts[3]


@transaction.atomic
def verify_ticket_payload(payload, *, scanner=None, request=None):
    ticket_id, token, _ = parse_qr_payload(payload)
    ticket = QRCodeTicket.objects.select_for_update().filter(id=ticket_id, token=token).first()
    if not ticket or not ticket.is_payload_valid(payload):
        log_action(
            action="ticket.verification_failed",
            entity_type="QRCodeTicket",
            entity_id=str(ticket_id or "unknown"),
            actor=scanner,
            request=request,
        )
        return None, CheckInRecord.Result.INVALID, "Invalid ticket signature."

    event = ticket.booking.event
    if scanner and not (scanner.is_superuser or scanner.role == scanner.Role.ADMIN or event.organizer.user_id == scanner.id):
        raise PermissionDenied("Only the event organizer or an administrator can verify tickets.")

    if ticket.booking.status != "confirmed" or ticket.status == QRCodeTicket.Status.VOID:
        return ticket, CheckInRecord.Result.INVALID, "Ticket is not valid for entry."

    if ticket.status == QRCodeTicket.Status.CHECKED_IN or CheckInRecord.objects.filter(ticket=ticket).exists():
        return ticket, CheckInRecord.Result.DUPLICATE, "This ticket has already been checked in."

    try:
        with transaction.atomic():
            record = CheckInRecord.objects.create(
                ticket=ticket,
                event=event,
                scanned_by=scanner,
                result=CheckInRecord.Result.SUCCESS,
                note="QR verified successfully",
            )
    except IntegrityError:
        return ticket, CheckInRecord.Result.DUPLICATE, "This ticket has already been checked in."

    ticket.mark_checked_in()
    log_action(
        action="ticket.checked_in",
        entity_type="QRCodeTicket",
        entity_id=str(ticket.id),
        actor=scanner,
        metadata={"event": event.title, "booking": ticket.booking.reference},
        request=request,
    )
    return ticket, record.result, "Check-in successful."


@transaction.atomic
def void_tickets(booking):
    updated = QRCodeTicket.objects.filter(booking=booking, status=QRCodeTicket.Status.VALID).update(
        status=QRCodeTicket.Status.VOID
    )
    return updated
