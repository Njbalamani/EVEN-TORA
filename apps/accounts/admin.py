from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import AttendeeProfile, CustomUser, OrganizerProfile


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Eventora", {"fields": ("role", "phone", "avatar", "email_verified")}),)
    list_display = ("email", "username", "display_name", "role", "is_staff", "is_active")
    list_filter = ("role", "is_staff", "is_active", "email_verified")
    search_fields = ("email", "username", "first_name", "last_name", "phone")
    ordering = ("email",)


@admin.register(AttendeeProfile)
class AttendeeProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "preferred_location", "marketing_opt_in", "updated_at")
    list_filter = ("marketing_opt_in",)
    search_fields = ("user__email", "user__username", "preferred_location")
    filter_horizontal = ("interests",)


@admin.register(OrganizerProfile)
class OrganizerProfileAdmin(admin.ModelAdmin):
    list_display = ("organization_name", "user", "is_verified", "contact_email", "updated_at")
    list_filter = ("is_verified",)
    search_fields = ("organization_name", "user__email", "contact_email", "website")
