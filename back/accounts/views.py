from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated

from .serializers import MeSerializer


class MeView(RetrieveUpdateAPIView):
    """내 정보·선호 조회(GET) / 수정(PUT, PATCH). 프로필 이미지는 multipart 로 전송."""

    serializer_class = MeSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_object(self):
        return self.request.user
