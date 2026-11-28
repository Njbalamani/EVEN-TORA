from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.text import slugify
from django.utils import timezone

from apps.core.models import TimeStampedModel


class EventCategory(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    icon = models.CharField(max_length=60, blank=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Venue(TimeStampedModel):
    name = models.CharField(max_length=180)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, db_index=True)
    country = models.CharField(max_length=100, default="United States")
    capacity = models.PositiveIntegerField(default=0)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    def __str__(self):
        return f"{self.name}, {self.city}"


class Event(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        UNPUBLISHED = "unpublished", "Unpublished"
        CANCELLED = "cancelled", "Cancelled"

    organizer = models.ForeignKey("accounts.OrganizerProfile", on_delete=models.CASCADE, related_name="events")
    category = models.ForeignKey(EventCategory, on_delete=models.PROTECT, related_name="events")
    venue = models.ForeignKey(Venue, on_delete=models.PROTECT, related_name="events")
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    description = models.TextField()
    banner = models.ImageField(upload_to="event-banners/", null=True, blank=True)
    start_datetime = models.DateTimeField(db_index=True)
    end_datetime = models.DateTimeField()
    sales_start = models.DateTimeField(null=True, blank=True)
    sales_end = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    tags = models.CharField(max_length=300, blank=True, help_text="Comma separated tags")
    featured = models.BooleanField(default=False, db_index=True)
    is_seating_enabled = models.BooleanField(default=False)
    accent_color = models.CharField(max_length=7, default="#d4af37")

    class Meta:
        ordering = ["start_datetime"]
        indexes = [
            models.Index(fields=["status", "start_datetime"]),
            models.Index(fields=["category", "status"]),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
            original = self.slug
            counter = 1
            while Event.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{original}-{counter}"
                counter += 1
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("event_detail", kwargs={"slug": self.slug})

    @property
    def is_sales_open(self):
        now = timezone.now()
        if self.status != self.Status.PUBLISHED:
            return False
        if self.sales_start and now < self.sales_start:
            return False
        if self.sales_end and now > self.sales_end:
            return False
        return now < self.end_datetime

    @property
    def tag_list(self):
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]

    @property
    def tickets_sold(self):
        return self.ticket_types.aggregate(total=models.Sum("sold"))["total"] or 0

    @property
    def capacity(self):
        return self.ticket_types.aggregate(total=models.Sum("quantity"))["total"] or 0

    @property
    def revenue(self):
        from apps.bookings.models import BookingItem

        result = BookingItem.objects.filter(booking__event=self, booking__status="confirmed").aggregate(
            total=models.Sum("line_total")
        )
        return result["total"] or 0


class TicketType(TimeStampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="ticket_types")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    sold = models.PositiveIntegerField(default=0)
    max_per_order = models.PositiveIntegerField(default=6)
    is_seated = models.BooleanField(default=False)
    sales_start = models.DateTimeField(null=True, blank=True)
    sales_end = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["price"]
        constraints = [models.UniqueConstraint(fields=["event", "name"], name="unique_ticket_type_per_event")]

    def __str__(self):
        return f"{self.event.title} - {self.name}"

    @property
    def available(self):
        return max(self.quantity - self.sold, 0)

    @property
    def is_on_sale(self):
        now = timezone.now()
        if not self.is_active:
            return False
        if self.sales_start and now < self.sales_start:
            return False
        if self.sales_end and now > self.sales_end:
            return False
        return self.available > 0


class Seat(TimeStampedModel):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        RESERVED = "reserved", "Reserved"
        SOLD = "sold", "Sold"
        BLOCKED = "blocked", "Blocked"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="seats")
    ticket_type = models.ForeignKey(TicketType, on_delete=models.CASCADE, related_name="seats")
    section = models.CharField(max_length=60, default="Main")
    row = models.CharField(max_length=20)
    number = models.CharField(max_length=20)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE, db_index=True)

    class Meta:
        ordering = ["section", "row", "number"]
        constraints = [models.UniqueConstraint(fields=["event", "section", "row", "number"], name="unique_seat_location")]
        indexes = [models.Index(fields=["event", "status"])]

    def __str__(self):
        return f"{self.section}-{self.row}{self.number}"


class SeatReservation(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CONSUMED = "consumed", "Consumed"
        RELEASED = "released", "Released"
        EXPIRED = "expired", "Expired"

    seat = models.ForeignKey(Seat, on_delete=models.CASCADE, related_name="reservations")
    user = models.ForeignKey("accounts.CustomUser", null=True, blank=True, on_delete=models.SET_NULL, related_name="seat_reservations")
    booking = models.ForeignKey("bookings.Booking", null=True, blank=True, on_delete=models.CASCADE, related_name="seat_reservations")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["seat"],
                condition=Q(status="active"),
                name="one_active_reservation_per_seat",
            )
        ]


class Review(TimeStampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey("accounts.CustomUser", on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField(blank=True)
    is_approved = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["event", "user"], name="one_review_per_user_per_event")]

    def __str__(self):
        return f"{self.rating}* {self.event.title}"
