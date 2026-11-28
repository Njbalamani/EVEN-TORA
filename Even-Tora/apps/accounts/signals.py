from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import AttendeeProfile, CustomUser, OrganizerProfile


@receiver(post_save, sender=CustomUser)
def ensure_profile(sender, instance, created, **kwargs):
    if created:
        if instance.role == CustomUser.Role.ORGANIZER:
            OrganizerProfile.objects.get_or_create(
                user=instance, defaults={"organization_name": instance.get_full_name() or instance.email.split("@")[0]}
            )
        else:
            AttendeeProfile.objects.get_or_create(user=instance)
