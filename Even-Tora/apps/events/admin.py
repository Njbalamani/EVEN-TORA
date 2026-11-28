from django.contrib import admin

from .models import Event, EventCategory, Review, Seat, SeatReservation, TicketType, Venue


@admin.register(EventCategory)
class EventCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "icon")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "description")


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "country", "capacity")
    list_filter = ("city", "country")
    search_fields = ("name", "address", "city", "country")


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "venue", "organizer", "status", "start_datetime", "featured")
    list_filter = ("status", "category", "featured", "is_seating_enabled")
    search_fields = ("title", "slug", "description", "tags", "organizer__organization_name")
    prepopulated_fields = {"slug": ("title",)}
    date_hierarchy = "start_datetime"
    autocomplete_fields = ("category", "venue")


@admin.register(TicketType)
class TicketTypeAdmin(admin.ModelAdmin):
    list_display = ("event", "name", "price", "quantity", "sold", "available", "is_active")
    list_filter = ("event", "is_active", "is_seated")
    search_fields = ("name", "event__title")


@admin.register(Seat)
class SeatAdmin(admin.ModelAdmin):
    list_display = ("event", "section", "row", "number", "status", "ticket_type")
    list_filter = ("event", "section", "status")
    search_fields = ("event__title", "section", "row", "number")


@admin.register(SeatReservation)
class SeatReservationAdmin(admin.ModelAdmin):
    list_display = ("seat", "user", "booking", "status", "expires_at")
    list_filter = ("status",)
    search_fields = ("seat__event__title", "user__email", "booking__reference")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("event", "user", "rating", "is_approved", "created_at")
    list_filter = ("is_approved", "rating")
    search_fields = ("comment", "event__title", "user__email")
    actions = ("approve_reviews", "hide_reviews")

    @admin.action(description="Approve selected reviews")
    def approve_reviews(self, request, queryset):
        queryset.update(is_approved=True)

    @admin.action(description="Hide selected reviews")
    def hide_reviews(self, request, queryset):
        queryset.update(is_approved=False)
