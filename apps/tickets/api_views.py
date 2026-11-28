from django.db.models import Q
from django.http import FileResponse, HttpResponse
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.events.calendar import build_ticket_ics
from .models import CheckInRecord, QRCodeTicket
from .serializers import CheckInRecordSerializer, QRCodeTicketSerializer, VerifyTicketSerializer
from .services import verify_ticket_payload


class TicketViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = QRCodeTicketSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = QRCodeTicket.objects.select_related(
            "booking", "booking__event", "booking__event__venue", "ticket_type", "seat"
        )
        if user.is_superuser:
            return queryset
        return queryset.filter(Q(attendee=user) | Q(booking__event__organizer__user=user)).distinct()

    def _file_response(self, ticket, field):
        file_field = getattr(ticket, field)
        if not file_field:
            return Response({"detail": "File is not available."}, status=status.HTTP_404_NOT_FOUND)
        return FileResponse(file_field.open("rb"), content_type="application/pdf" if field == "pdf_file" else "image/png")

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        return self._file_response(self.get_object(), "pdf_file")

    @action(detail=True, methods=["get"])
    def image(self, request, pk=None):
        return self._file_response(self.get_object(), "qr_image")

    @action(detail=True, methods=["get"])
    def calendar(self, request, pk=None):
        ticket = self.get_object()
        response = HttpResponse(build_ticket_ics(ticket), content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="ticket-{ticket.token}.ics"'
        return response

    @action(detail=False, methods=["post"])
    def verify(self, request):
        user = request.user
        if not (user.is_superuser or user.is_authenticated and (user.is_organizer or user.is_staff)):
            raise PermissionDenied("Only organizers and administrators can verify tickets.")
        serializer = VerifyTicketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket, result, message = verify_ticket_payload(
            serializer.validated_data["payload"], scanner=user, request=request
        )
        data = {
            "result": result,
            "message": message,
            "event": ticket.booking.event.title if ticket else None,
            "seat": str(ticket.seat) if ticket and ticket.seat else "General admission",
            "attendee": ticket.attendee.display_name if ticket else None,
        }
        return Response(data, status=status.HTTP_200_OK if result == "success" else status.HTTP_409_CONFLICT)


class CheckInViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = CheckInRecordSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return CheckInRecord.objects.select_related("ticket", "event", "scanned_by")
        return CheckInRecord.objects.filter(event__organizer__user=user).select_related("ticket", "event", "scanned_by")

    def list(self, request, *args, **kwargs):
        records = self.get_queryset()
        return Response(self.get_serializer(records, many=True).data)
