from django.contrib import admin

from .models import Booking, BookingItem


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("reference", "user", "event", "status", "total", "created_at")
    list_filter = ("status", "event")
    search_fields = ("reference", "user__email", "event__title")
    readonly_fields = ("reference", "total", "created_at", "updated_at")
    date_hierarchy = "created_at"


@admin.register(BookingItem)
class BookingItemAdmin(admin.ModelAdmin):
    list_display = ("booking", "ticket_type", "quantity", "unit_price", "line_total")
    list_filter = ("ticket_type",)
    search_fields = ("booking__reference", "ticket_type__name")
