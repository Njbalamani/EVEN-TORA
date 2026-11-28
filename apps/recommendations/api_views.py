from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .serializers import RecommendationSerializer
from .services import recommendations_for


@api_view(["GET"])
@permission_classes([AllowAny])
def recommendations(request):
    user = request.user
    if not user.is_authenticated:
        return Response({"results": [], "message": "Sign in for personalized recommendations."})
    results = recommendations_for(user, limit=int(request.query_params.get("limit", 8)))
    return Response({"results": RecommendationSerializer(results, many=True, context={"request": request}).data})
