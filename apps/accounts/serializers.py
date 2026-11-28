from django.db import transaction
from rest_framework import serializers

from apps.events.models import EventCategory
from .models import AttendeeProfile, CustomUser, OrganizerProfile


class UserSerializer(serializers.ModelSerializer):
    role_label = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = CustomUser
        fields = [
            "id", "username", "email", "first_name", "last_name", "role", "role_label",
            "phone", "avatar", "display_name", "email_verified",
        ]
        read_only_fields = ["id", "role", "email_verified", "display_name"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    password2 = serializers.CharField(write_only=True, min_length=8)
    organization_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    interests = serializers.PrimaryKeyRelatedField(
        many=True, queryset=EventCategory.objects.all(), required=False, write_only=True
    )
    preferred_location = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = CustomUser
        fields = [
            "email", "username", "password", "password2", "first_name", "last_name",
            "phone", "role", "organization_name", "interests", "preferred_location",
        ]

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password2"):
            raise serializers.ValidationError({"password": "Passwords do not match."})
        if attrs.get("role") == CustomUser.Role.ADMIN:
            raise serializers.ValidationError({"role": "Administrator accounts cannot be self-registered."})
        if attrs.get("role") == CustomUser.Role.ORGANIZER and not attrs.get("organization_name"):
            raise serializers.ValidationError({"organization_name": "Organization name is required for organizers."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        interests = validated_data.pop("interests", [])
        organization_name = validated_data.pop("organization_name", "")
        preferred_location = validated_data.pop("preferred_location", "")
        password = validated_data.pop("password")
        user = CustomUser(**validated_data)
        user.set_password(password)
        user.save()
        if user.role == CustomUser.Role.ORGANIZER:
            profile, created = OrganizerProfile.objects.get_or_create(
                user=user, defaults={"organization_name": organization_name or user.email.split("@")[0]}
            )
            if not created and organization_name:
                profile.organization_name = organization_name
                profile.save(update_fields=["organization_name", "updated_at"])
        else:
            profile, _ = AttendeeProfile.objects.get_or_create(user=user)
            if preferred_location:
                profile.preferred_location = preferred_location
                profile.save(update_fields=["preferred_location", "updated_at"])
            profile.interests.set(interests)
        return user


class AttendeeProfileSerializer(serializers.ModelSerializer):
    interests = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    interest_names = serializers.SlugRelatedField(
        source="interests", many=True, read_only=True, slug_field="name"
    )

    class Meta:
        model = AttendeeProfile
        fields = ["preferred_location", "bio", "date_of_birth", "marketing_opt_in", "interests", "interest_names"]


class OrganizerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganizerProfile
        fields = ["organization_name", "description", "contact_email", "website", "logo", "is_verified"]
        read_only_fields = ["is_verified"]
