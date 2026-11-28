from django.contrib.auth import authenticate, login, logout
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.events.models import EventCategory
from apps.events.serializers import EventCategorySerializer
from .models import CustomUser
from .serializers import AttendeeProfileSerializer, OrganizerProfileSerializer, RegisterSerializer, UserSerializer


class RegisterAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        login(request, user)
        return Response({"user": UserSerializer(user).data, "message": "Account created."}, status=status.HTTP_201_CREATED)


class LoginAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email", "").strip().lower()
        password = request.data.get("password", "")
        user = authenticate(request, email=email, password=password)
        if not user:
            raise ValidationError({"detail": "Invalid email or password."})
        login(request, user)
        return Response({"user": UserSerializer(user).data, "message": "Signed in."})


class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({"message": "Signed out."})


class MeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = {"user": UserSerializer(request.user).data}
        if hasattr(request.user, "attendee_profile"):
            data["profile"] = AttendeeProfileSerializer(request.user.attendee_profile).data
        if hasattr(request.user, "organizer_profile"):
            data["profile"] = OrganizerProfileSerializer(request.user.organizer_profile).data
        return Response(data)

    def patch(self, request):
        user = request.user
        user_data = {key: value for key, value in request.data.items() if key in {"first_name", "last_name", "phone", "avatar"}}
        if user_data:
            user_serializer = UserSerializer(user, data=user_data, partial=True)
            user_serializer.is_valid(raise_exception=True)
            user_serializer.save()

        attendee_fields = {"bio", "date_of_birth", "marketing_opt_in", "preferred_location"}
        if any(key in request.data for key in attendee_fields) or "interests" in request.data:
            if not hasattr(user, "attendee_profile"):
                raise PermissionDenied("Attendee profile is unavailable for this account.")
            profile = user.attendee_profile
            profile_data = {key: value for key, value in request.data.items() if key in attendee_fields}
            if profile_data:
                serializer = AttendeeProfileSerializer(profile, data=profile_data, partial=True)
                serializer.is_valid(raise_exception=True)
                serializer.save()
            if "interests" in request.data:
                ids = request.data.get("interests") or []
                profile.interests.set(EventCategory.objects.filter(id__in=ids))

        profile_fields = {"organization_name", "description", "contact_email", "website", "logo"}
        if any(key in request.data for key in profile_fields):
            if not hasattr(user, "organizer_profile"):
                raise PermissionDenied("Organizer profile is unavailable for this account.")
            serializer = OrganizerProfileSerializer(
                user.organizer_profile,
                data={key: value for key, value in request.data.items() if key in profile_fields},
                partial=True,
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()

        return self.get(request)


@api_view(["GET"])
@permission_classes([AllowAny])
def interest_categories(request):
    return Response(EventCategorySerializer(EventCategory.objects.all(), many=True).data)
