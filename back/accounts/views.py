from django.db import transaction
from rest_framework import status
from rest_framework.generics import RetrieveUpdateDestroyAPIView
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from community.services import remove_user_content

from .serializers import (
    AvailabilitySerializer, FindPasswordSerializer, FindUsernameSerializer, MeSerializer,
    PasswordCheckSerializer, ResetPasswordSerializer, WithdrawSerializer,
)


class MeView(RetrieveUpdateDestroyAPIView):
    """내 정보·선호 조회(GET) / 수정(PUT, PATCH) / 탈퇴(DELETE).

    프로필 이미지는 multipart 로 전송. 탈퇴는 body 에 현재 비밀번호 {"password"} 필요.
    """

    serializer_class = MeSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_object(self):
        return self.request.user

    def destroy(self, request, *args, **kwargs):
        serializer = WithdrawSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        with transaction.atomic():
            remove_user_content(user)  # 내 글·사진·댓글 정리
            if user.profile_image:
                user.profile_image.delete(save=False)
            user.delete()  # 토큰·좋아요·선호 태그도 함께 삭제
        return Response(status=status.HTTP_204_NO_CONTENT)


class AvailabilityView(APIView):
    """GET /api/accounts/check/?username= | ?nickname= | ?email=  중복 확인"""

    def get(self, request):
        serializer = AvailabilitySerializer(data=request.query_params, context={'request': request})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.result())


class PasswordCheckView(APIView):
    """POST /api/accounts/check/password/  {password} → {valid, messages}

    비밀번호가 주소(로그)에 남지 않도록 GET 이 아니라 POST 로 받는다.
    """

    def post(self, request):
        serializer = PasswordCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.result())


class FindView(APIView):
    """아이디·비밀번호 찾기 공통: 같은 IP 에서 너무 많이 시도하지 못하게 막는다."""

    serializer_class = None
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'account_find'

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.result())


class FindUsernameView(FindView):
    """POST /api/accounts/find/username/  {name, email} → {username(일부 가림), date_joined}"""

    serializer_class = FindUsernameSerializer


class FindPasswordView(FindView):
    """POST /api/accounts/find/password/  {name, username, email} → {uid, token}"""

    serializer_class = FindPasswordSerializer


class ResetPasswordView(FindView):
    """POST /api/accounts/find/password/reset/  {uid, token, new_password1, new_password2}"""

    serializer_class = ResetPasswordSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'detail': '비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요.'})
