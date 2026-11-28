from io import BytesIO
from datetime import timedelta

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageDraw

from apps.accounts.models import AttendeeProfile, CustomUser, OrganizerProfile
from apps.events.models import Event, EventCategory, Seat, TicketType, Venue


CATEGORIES = [
    {"name": "Music", "icon": "♪", "description": "Live music, concerts and festivals", "color": "#d4af37"},
    {"name": "Technology", "icon": "◇", "description": "Conferences, product launches and hackathons", "color": "#6aa9ff"},
    {"name": "Theatre", "icon": "◆", "description": "Stage productions and performances", "color": "#c58cff"},
    {"name": "Business", "icon": "▣", "description": "Summits, workshops and networking", "color": "#4fd1a5"},
    {"name": "Art", "icon": "✦", "description": "Exhibitions, galleries and creative evenings", "color": "#f0926b"},
    {"name": "Sports", "icon": "◎", "description": "Match nights and sporting experiences", "color": "#8fd3f4"},
]

EVENTS = [
    {
        "title": "Midnight Jazz & Gold",
        "category": "Music",
        "venue": 0,
        "days": 9,
        "duration": 3,
        "price": 48,
        "tags": "jazz,live music,evening,premium",
        "featured": True,
        "seated": True,
        "description": "An intimate jazz evening with a full brass ensemble, vocal guest artists and a candlelit golden stage.",
    },
    {
        "title": "Future Stack Summit",
        "category": "Technology",
        "venue": 1,
        "days": 16,
        "duration": 8,
        "price": 120,
        "tags": "technology,ai,cloud,networking",
        "featured": True,
        "seated": False,
        "description": "A practical summit on AI infrastructure, product engineering and the next generation of cloud platforms.",
    },
    {
        "title": "The Glass Theatre: Opening Night",
        "category": "Theatre",
        "venue": 2,
        "days": 23,
        "duration": 3,
        "price": 65,
        "tags": "theatre,opening night,arts",
        "featured": True,
        "seated": True,
        "description": "The premiere of an original stage production blending classical theatre with immersive projection.",
    },
    {
        "title": "Founders & Capital Roundtable",
        "category": "Business",
        "venue": 3,
        "days": 30,
        "duration": 5,
        "price": 90,
        "tags": "startup,venture,investors,networking",
        "featured": False,
        "seated": False,
        "description": "A closed-door roundtable connecting founders with early-stage investors and operators.",
    },
    {
        "title": "Modern Light Exhibition",
        "category": "Art",
        "venue": 2,
        "days": 37,
        "duration": 4,
        "price": 35,
        "tags": "art,exhibition,installations",
        "featured": False,
        "seated": False,
        "description": "A curated exhibition of light-based installations from emerging contemporary artists.",
    },
    {
        "title": "Champions Night: Basketball",
        "category": "Sports",
        "venue": 3,
        "days": 44,
        "duration": 3,
        "price": 55,
        "tags": "basketball,sports,live",
        "featured": False,
        "seated": True,
        "description": "A high-energy season opener with fan zones, halftime performances and premium seating.",
    },
]


class Command(BaseCommand):
    help = "Seed Eventora with categories, venues, demo accounts, events and ticket types."

    def handle(self, *args, **options):
        categories = {}
        for item in CATEGORIES:
            category, _ = EventCategory.objects.get_or_create(
                name=item["name"],
                defaults={"slug": slugify(item["name"]), "icon": item["icon"], "description": item["description"]},
            )
            categories[item["name"]] = category

        venue_data = [
            ("The Grand Hall", "18 Aurora Avenue", "New York", 500),
            ("Skyline Conference Center", "900 Meridian Street", "San Francisco", 800),
            ("Riverside Theatre", "42 River Road", "Chicago", 350),
            ("Innovation Arena", "7 Champion Way", "Austin", 1200),
        ]
        venues = []
        for name, address, city, capacity in venue_data:
            venue, _ = Venue.objects.get_or_create(
                name=name, defaults={"address": address, "city": city, "capacity": capacity, "country": "United States"}
            )
            venues.append(venue)

        organizer_user, created = CustomUser.objects.get_or_create(
            email="organizer@eventora.test",
            defaults={"username": "eventora_organizer", "role": CustomUser.Role.ORGANIZER, "first_name": "Avery", "last_name": "Stone"},
        )
        if created:
            organizer_user.set_password("Eventora123!")
            organizer_user.save()
        organizer, _ = OrganizerProfile.objects.get_or_create(
            user=organizer_user, defaults={"organization_name": "Eventora Curated", "description": "Premium event programming."}
        )

        attendee_user, created = CustomUser.objects.get_or_create(
            email="attendee@eventora.test",
            defaults={"username": "eventora_attendee", "role": CustomUser.Role.ATTENDEE, "first_name": "Jordan", "last_name": "Reed"},
        )
        if created:
            attendee_user.set_password("Eventora123!")
            attendee_user.save()
        attendee, _ = AttendeeProfile.objects.get_or_create(user=attendee_user, defaults={"preferred_location": "New York"})
        attendee.interests.set([categories["Music"], categories["Technology"], categories["Art"]])

        admin_user, created = CustomUser.objects.get_or_create(
            email="admin@eventora.test",
            defaults={"username": "eventora_admin", "role": CustomUser.Role.ADMIN, "first_name": "Eventora", "last_name": "Admin"},
        )
        if created:
            admin_user.set_password("Admin123!")
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.save()

        now = timezone.now()
        for index, item in enumerate(EVENTS):
            start = now + timedelta(days=item["days"])
            event, created = Event.objects.get_or_create(
                title=item["title"],
                defaults={
                    "organizer": organizer,
                    "category": categories[item["category"]],
                    "venue": venues[item["venue"]],
                    "description": item["description"],
                    "start_datetime": start,
                    "end_datetime": start + timedelta(hours=item["duration"]),
                    "sales_start": now - timedelta(days=2),
                    "sales_end": start - timedelta(hours=2),
                    "status": Event.Status.PUBLISHED,
                    "tags": item["tags"],
                    "featured": item["featured"],
                    "is_seating_enabled": item["seated"],
                    "accent_color": CATEGORIES[index % len(CATEGORIES)]["color"],
                },
            )
            if created and not event.banner:
                event.banner.save(f"{event.slug}.png", ContentFile(self._banner(item["title"], categories[item["category"]].name)), save=True)
            if created:
                general, _ = TicketType.objects.get_or_create(
                    event=event,
                    name="General Admission",
                    defaults={
                        "description": "Standard event admission",
                        "price": item["price"],
                        "quantity": 200,
                        "max_per_order": 6,
                        "is_seated": item["seated"],
                    },
                )
                TicketType.objects.get_or_create(
                    event=event,
                    name="VIP Experience",
                    defaults={
                        "description": "Priority entry and premium area access",
                        "price": item["price"] * 2,
                        "quantity": 40,
                        "max_per_order": 4,
                        "is_seated": item["seated"],
                    },
                )
                if item["seated"]:
                    self._create_seats(event, general)

        self.stdout.write(self.style.SUCCESS("Seed complete."))
        self.stdout.write("Attendee: attendee@eventora.test / Eventora123!")
        self.stdout.write("Organizer: organizer@eventora.test / Eventora123!")
        self.stdout.write("Admin: admin@eventora.test / Admin123!")

    def _create_seats(self, event, ticket_type):
        for row, count in (("A", 12), ("B", 12), ("C", 12)):
            Seat.objects.bulk_create(
                [
                    Seat(event=event, ticket_type=ticket_type, section="Main", row=row, number=str(number))
                    for number in range(1, count + 1)
                ],
                ignore_conflicts=True,
            )

    def _banner(self, title, category):
        image = Image.new("RGB", (1400, 620), (8, 12, 24))
        draw = ImageDraw.Draw(image)
        for y in range(620):
            shade = int(20 + y / 620 * 14)
            draw.line((0, y, 1400, y), fill=(shade // 2, shade, shade * 2))
        for radius in range(230, 20, -10):
            draw.ellipse((1120 - radius, 310 - radius, 1120 + radius, 310 + radius), outline=(212, 175, 55), width=2)
        draw.text((80, 190), category.upper(), fill=(212, 175, 55))
        words = title.split()
        lines = [" ".join(words[: max(1, len(words) // 2)]), " ".join(words[max(1, len(words) // 2) :])]
        draw.text((80, 250), lines[0], fill=(245, 247, 251))
        draw.text((80, 310), lines[1], fill=(245, 247, 251))
        draw.line((80, 400, 520, 400), fill=(212, 175, 55), width=3)
        draw.text((80, 430), "EVENTORA", fill=(201, 210, 223))
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()
