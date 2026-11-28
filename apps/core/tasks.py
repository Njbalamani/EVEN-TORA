import os

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from celery import shared_task


def send_email(subject, text, recipient, html=None, attachments=None):
    message = EmailMultiAlternatives(
        subject=subject,
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[recipient],
    )
    if html:
        message.attach_alternative(html, "text/html")
    for filename, content, mimetype in [item for item in attachments or [] if item]:
        message.attach(filename, content, mimetype)
    return message.send(fail_silently=True)


def receipt_attachment(payment_id, reference):
    if not payment_id:
        return None
    from apps.payments.models import Payment
    from apps.payments.pdf import build_receipt_pdf

    payment = Payment.objects.filter(id=payment_id).select_related("booking", "booking__event", "booking__user").first()
    if not payment:
        return None
    return (f"receipt-{reference or payment.booking.reference}.pdf", build_receipt_pdf(payment).read(), "application/pdf")


def ticket_attachments(ticket_ids):
    if not ticket_ids:
        return []
    from apps.tickets.models import QRCodeTicket

    attachments = []
    tickets = QRCodeTicket.objects.filter(id__in=ticket_ids).exclude(pdf_file="")
    for ticket in tickets:
        if not ticket.pdf_file or not os.path.exists(ticket.pdf_file.path):
            continue
        with open(ticket.pdf_file.path, "rb") as handle:
            attachments.append((f"ticket-{ticket.token}.pdf", handle.read(), "application/pdf"))
    return attachments


@shared_task(name="core.tasks.booking_email")
def booking_email(email, reference, event_title, total, currency, payment_id=None):
    return send_email(
        f"Booking confirmed - {reference}",
        f"Your booking for {event_title} is confirmed. Amount paid: {total} {currency.upper()}.",
        email,
        attachments=[receipt_attachment(payment_id, reference)],
    )


@shared_task(name="core.tasks.ticket_email")
def ticket_email(email, reference, ticket_count, site_url, ticket_ids=None):
    return send_email(
        f"Your Eventora tickets - {reference}",
        f"{ticket_count} ticket(s) are ready. View them at {site_url}/dashboard/",
        email,
        attachments=ticket_attachments(ticket_ids),
    )


@shared_task(name="core.tasks.payment_receipt_email")
def payment_receipt_email(email, reference, amount, currency, payment_id=None):
    return send_email(
        f"Payment receipt - {reference}",
        f"Payment of {amount} {currency.upper()} for booking {reference} was successful.",
        email,
        attachments=[receipt_attachment(payment_id, reference)],
    )


@shared_task(name="core.tasks.expire_reservations")
def expire_reservations():
    from apps.bookings.services import expire_stale_bookings

    return expire_stale_bookings()
