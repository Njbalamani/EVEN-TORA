from decimal import Decimal
import time

import stripe
from django.conf import settings
from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import Payment, Refund


class StripeGateway:
    @staticmethod
    def _configure():
        if not settings.STRIPE_SECRET_KEY:
            raise ValueError("STRIPE_SECRET_KEY is not configured. Use a Stripe test key.")
        if settings.STRIPE_SECRET_KEY.startswith("sk_live_"):
            raise ValueError("Live Stripe keys are disabled. Configure a sandbox/test key.")
        stripe.api_key = settings.STRIPE_SECRET_KEY

    @staticmethod
    def create_checkout_session(payment):
        StripeGateway._configure()
        booking = payment.booking
        expires_at = int(booking.expires_at.timestamp()) if booking.expires_at else int(time.time()) + 1800
        session = stripe.checkout.Session.create(
            mode="payment",
            customer_email=booking.user.email,
            line_items=[
                {
                    "price_data": {
                        "currency": payment.currency,
                        "product_data": {
                            "name": f"Eventora - {booking.event.title}",
                            "description": f"Booking {booking.reference}",
                        },
                        "unit_amount": int(payment.amount * 100),
                    },
                    "quantity": 1,
                }
            ],
            metadata={"booking_id": str(booking.id), "booking_reference": booking.reference},
            payment_intent_data={"metadata": {"booking_id": str(booking.id), "booking_reference": booking.reference}},
            success_url=f"{settings.SITE_URL}/payment/success/?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{settings.SITE_URL}/booking/{booking.reference}/?canceled=1",
            expires_at=expires_at,
        )
        return session

    @staticmethod
    def retrieve_session(session_id):
        StripeGateway._configure()
        return stripe.checkout.Session.retrieve(session_id)

    @staticmethod
    def construct_webhook_event(payload, signature_header):
        if not settings.STRIPE_WEBHOOK_SECRET:
            raise ValueError("STRIPE_WEBHOOK_SECRET is not configured.")
        StripeGateway._configure()
        return stripe.Webhook.construct_event(payload, signature_header, settings.STRIPE_WEBHOOK_SECRET)

    @staticmethod
    def create_refund(payment, reason=""):
        StripeGateway._configure()
        existing = Refund.objects.filter(payment=payment, status=Refund.Status.PENDING).first()
        if existing:
            return existing
        payment_intent = payment.provider_payment_id
        if not payment_intent and payment.provider_order_id:
            session = stripe.checkout.Session.retrieve(payment.provider_order_id)
            payment_intent = session.get("payment_intent")
            if payment_intent:
                payment.provider_payment_id = payment_intent
                payment.save(update_fields=["provider_payment_id", "updated_at"])
        if not payment_intent:
            raise ValueError("No provider payment intent is available for this payment.")
        provider_refund = stripe.Refund.create(
            payment_intent=payment_intent,
            reason="requested_by_customer",
            metadata={"booking_reference": payment.booking.reference},
            idempotency_key=f"eventora-refund-{payment.booking.reference}",
        )
        return Refund.objects.create(
            payment=payment,
            booking=payment.booking,
            provider_refund_id=provider_refund.id,
            amount=Decimal(provider_refund.amount) / Decimal("100") if hasattr(provider_refund, "amount") else payment.amount,
            reason=reason,
            status=Refund.Status.PENDING,
            raw_payload=dict(provider_refund),
        )

    @staticmethod
    @transaction.atomic
    def handle_event(event):
        event_type = event.get("type")
        data = event.get("data", {}).get("object", {})

        if event_type == "checkout.session.completed":
            metadata = data.get("metadata") or {}
            booking_id = metadata.get("booking_id")
            if data.get("payment_status") != "paid" or not booking_id:
                return
            booking = Payment.objects.select_for_update().filter(booking_id=booking_id).select_related("booking").first()
            if not booking:
                return
            from apps.bookings.services import confirm_booking

            booking.raw_payload = dict(data)
            booking.provider_order_id = data.get("id", booking.provider_order_id)
            booking.provider_payment_id = data.get("payment_intent", booking.provider_payment_id) or ""
            booking.save(update_fields=["raw_payload", "provider_order_id", "provider_payment_id", "updated_at"])
            confirm_booking(booking.booking, payment_data=dict(data))

        elif event_type == "checkout.session.expired":
            metadata = data.get("metadata") or {}
            booking_id = metadata.get("booking_id")
            if not booking_id:
                return
            from apps.bookings.services import cancel_booking

            payment = Payment.objects.select_for_update().filter(booking_id=booking_id).select_related("booking").first()
            if not payment or payment.booking.status != "pending_payment":
                return
            payment.status = Payment.Status.CANCELED
            payment.raw_payload = dict(data)
            payment.save(update_fields=["status", "raw_payload", "updated_at"])
            cancel_booking(payment.booking, reason="Stripe checkout session expired.", request=None)

        elif event_type == "payment_intent.payment_failed":
            metadata = data.get("metadata") or {}
            booking_id = metadata.get("booking_id")
            payment = Payment.objects.filter(booking_id=booking_id).first() if booking_id else None
            if not payment:
                payment = Payment.objects.filter(provider_payment_id=data.get("id")).first()
            if not payment:
                return
            payment.status = Payment.Status.FAILED
            payment.failure_message = (data.get("last_payment_error") or {}).get("message", "Payment failed.")
            payment.provider_payment_id = data.get("id", payment.provider_payment_id)
            payment.raw_payload = dict(data)
            payment.save(update_fields=["status", "failure_message", "provider_payment_id", "raw_payload", "updated_at"])

        elif event_type == "charge.refunded":
            payment_intent = data.get("payment_intent")
            payment = Payment.objects.select_for_update().filter(provider_payment_id=payment_intent).first()
            if not payment:
                return
            from apps.bookings.services import cancel_booking
            from apps.tickets.services import void_tickets

            for refund_data in (data.get("refunds") or {}).get("data", []):
                refund, _ = Refund.objects.get_or_create(
                    provider_refund_id=refund_data.get("id"),
                    defaults={
                        "payment": payment,
                        "booking": payment.booking,
                        "amount": Decimal(refund_data.get("amount", 0)) / Decimal("100"),
                        "status": Refund.Status.COMPLETED,
                        "raw_payload": refund_data,
                    },
                )
                refund.status = Refund.Status.COMPLETED
                refund.raw_payload = refund_data
                refund.save(update_fields=["status", "raw_payload", "updated_at"])
            payment.status = Payment.Status.REFUNDED
            payment.save(update_fields=["status", "updated_at"])
            if payment.booking.status not in {"cancelled", "refunded", "expired"}:
                cancel_booking(
                    payment.booking,
                    reason="Refund completed by payment provider.",
                    release_inventory=True,
                    status="refunded",
                )
            void_tickets(payment.booking)


@transaction.atomic
def verify_checkout_session(session_id, *, user=None):
    session = StripeGateway.retrieve_session(session_id)
    metadata = session.get("metadata") or {}
    booking_id = metadata.get("booking_id")
    if not booking_id or session.get("payment_status") != "paid":
        raise ValidationError({"payment": "Payment has not been completed."})
    payment = Payment.objects.select_for_update().select_related("booking", "booking__event").get(booking_id=booking_id)
    if user and payment.booking.user_id != user.id:
        raise ValidationError({"payment": "This checkout session does not belong to you."})

    from apps.bookings.services import confirm_booking

    payment.provider_order_id = session.get("id", payment.provider_order_id)
    payment.provider_payment_id = session.get("payment_intent", payment.provider_payment_id) or ""
    payment.raw_payload = dict(session)
    payment.save(update_fields=["provider_order_id", "provider_payment_id", "raw_payload", "updated_at"])
    confirm_booking(payment.booking, payment_data=dict(session))
    return payment.booking
