from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def build_receipt_pdf(payment):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFillColorRGB(0.04, 0.06, 0.12)
    pdf.rect(0, height - 130, width, 130, fill=1, stroke=0)
    pdf.setFillColorRGB(0.83, 0.69, 0.22)
    pdf.setFont("Helvetica-Bold", 28)
    pdf.drawString(48, height - 65, "EVENTORA RECEIPT")
    pdf.setFillColorRGB(0.04, 0.06, 0.12)
    pdf.setFont("Helvetica", 12)
    rows = [
        ("Booking", payment.booking.reference),
        ("Event", payment.booking.event.title),
        ("Attendee", payment.booking.user.display_name),
        ("Status", payment.status.title()),
        ("Amount", f"{payment.amount} {payment.currency.upper()}"),
        ("Provider", payment.provider),
        ("Payment ID", payment.provider_payment_id or "Pending"),
        ("Date", payment.created_at.strftime("%d %b %Y, %H:%M")),
    ]
    y = height - 180
    for label, value in rows:
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(48, y, f"{label}:")
        pdf.setFont("Helvetica", 11)
        pdf.drawString(150, y, str(value)[:75])
        y -= 28
    pdf.showPage()
    pdf.save()
    buffer.seek(0)
    return buffer
