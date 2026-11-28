from django.contrib import admin

from .models import CheckInRecord, QRCodeTicket


@admin.register(QRCodeTicket)
class QRCodeTicketAdmin(admin.ModelAdmin):
    list_display = ("token", "booking", "ticket_type", "attendee", "status", "issued_at", "checked_in_at")
    list_filter = ("status", "ticket_type")
    search_fields = ("booking__reference", "attendee__email", "token")
    readonly_fields = ("token", "signature", "payload", "created_at", "updated_at")


@admin.register(CheckInRecord)
class CheckInRecordAdmin(admin.ModelAdmin):
    list_display = ("ticket", "event", "result", "scanned_by", "scanned_at")
    list_filter = ("result", "event")
    search_fields = ("ticket__token", "event__title", "scanned_by__email", "note")
    readonly_fields = ("scanned_at", "created_at", "updated_at")
