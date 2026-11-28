from django.contrib import admin

from .models import Payment, Refund


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("booking", "provider", "provider_payment_id", "status", "amount", "currency")
    list_filter = ("provider", "status", "currency")
    search_fields = ("booking__reference", "provider_order_id", "provider_payment_id")
    readonly_fields = ("raw_payload", "created_at", "updated_at")


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ("booking", "payment", "provider_refund_id", "amount", "status", "processed_by")
    list_filter = ("status",)
    search_fields = ("booking__reference", "provider_refund_id")
    readonly_fields = ("raw_payload", "created_at", "updated_at")
