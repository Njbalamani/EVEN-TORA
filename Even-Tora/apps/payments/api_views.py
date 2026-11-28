from django.db.models import Q
from django.http import HttpResponse
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.serializers import BookingSerializer
from .models import Payment, Refund
from .pdf import build_receipt_pdf
from .serializers import PaymentSerializer, RefundSerializer
from .services import StripeGateway, verify_checkout_session


class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Payment.objects.select_related("booking", "booking__event")
        if user.is_superuser:
            return queryset
        if user.is_organizer:
            return queryset.filter(Q(booking__user=user) | Q(booking__event__organizer__user=user)).distinct()
        return queryset.filter(booking__user=user)

    @action(detail=True, methods=["get"])
    def receipt(self, request, pk=None):
        payment = self.get_object()
        buffer = build_receipt_pdf(payment)
        response = HttpResponse(buffer, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="receipt-{payment.booking.reference}.pdf"'
        return response


class RefundViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = RefundSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Refund.objects.select_related("booking", "payment")
        if user.is_superuser:
            return queryset
        return queryset.filter(Q(booking__user=user) | Q(booking__event__organizer__user=user)).distinct()


@api_view(["POST"])
@permission_classes([AllowAny])
def stripe_webhook(request):
    payload = request.body
    signature = request.META.get("HTTP_STRIPE_SIGNATURE", "")
    try:
        event = StripeGateway.construct_webhook_event(payload, signature)
        StripeGateway.handle_event(event)
    except Exception as exc:
        return Response({"received": False, "error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({"received": True})


class VerifyCheckoutSessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        session_id = request.data.get("session_id")
        if not session_id:
            raise ValidationError({"session_id": "This field is required."})
        try:
            booking = verify_checkout_session(session_id, user=request.user)
        except Payment.DoesNotExist as exc:
            raise ValidationError({"session_id": "Unknown checkout session."}) from exc
        return Response(BookingSerializer(booking, context={"request": request}).data)
