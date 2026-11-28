from apps.events.serializers import EventListSerializer
from rest_framework import serializers


class RecommendationSerializer(serializers.Serializer):
    event = EventListSerializer(read_only=True)
    score = serializers.IntegerField(read_only=True)
    reasons = serializers.ListField(child=serializers.CharField(), read_only=True)
