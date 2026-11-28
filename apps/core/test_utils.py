from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.accounts.models import CustomUser, OrganizerProfile
from apps.events.models import Event, EventCategory, Seat, TicketType, Venue


class FakeSession:
    def __init__(self, payment=None):
        self.id = "cs_test_eventora_" + (payment.booking.reference if payment else "session")
        self.url = "https://checkout.stripe.com/c/pay/cs_test_eventora"
        self.payment_status = "paid"
        self.metadata = {"booking_id": str(payment.booking.id)} if payment else {}


def make_organizer(email="organizer@test.local", password="Eventora123!"):
    user = CustomUser.objects.create_user(
        email=email, username=email.split("@")[0], password=password, role=CustomUser.Role.ORGANIZER
    )
    organizer, _ = OrganizerProfile.objects.get_or_create(
        user=user, defaults={"organization_name": "Test Organizer"}
    )
    return user, organizer


def make_attendee(email="attendee@test.local", password="Eventora123!"):
    return CustomUser.objects.create_user(
        email=email, username=email.split("@")[0], password=password, role=CustomUser.Role.ATTENDEE
    )


def make_event(*, organizer=None, title="Test Event", seated=False, capacity=10, price="50.00", days=7):
    if organizer is None:
        _, organizer = make_organizer()
    elif hasattr(organizer, "organizer_profile"):
        organizer = organizer.organizer_profile
    category, _ = EventCategory.objects.get_or_create(name="Test Category", defaults={"slug": "test-category"})
    venue, _ = Venue.objects.get_or_create(name="Test Venue", defaults={"city": "Test City"})
    now = timezone.now()
    start = now + timedelta(days=days)
    event = Event.objects.create(
        organizer=organizer,
        category=category,
        venue=venue,
        title=title,
        description="A test event.",
        start_datetime=start,
        end_datetime=start + timedelta(hours=3),
        sales_start=now - timedelta(days=1),
        sales_end=start - timedelta(hours=1),
        status=Event.Status.PUBLISHED,
        is_seating_enabled=seated,
    )
    ticket_type = TicketType.objects.create(
        event=event,
        name="General Admission",
        description="Admission",
        price=Decimal(price),
        quantity=capacity,
        max_per_order=6,
        is_seated=seated,
    )
    if seated:
        for number in range(1, capacity + 1):
            Seat.objects.create(
                event=event, ticket_type=ticket_type, section="Main", row="A", number=str(number)
            )
    return event, ticket_type
