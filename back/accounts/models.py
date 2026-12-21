from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """회원. username·password·date_joined 는 AbstractUser 제공."""

    email = models.EmailField(max_length=254)
    name = models.CharField(max_length=20)
    nickname = models.CharField(max_length=20, unique=True)  # 커뮤니티 작성자 표시
    # 추천 기준 (각각 최대 3개, 검증은 serializer 에서)
    preferred_regions = models.JSONField(default=list, blank=True)  # 예: ["서울", "강원"]
    preferred_tags = models.ManyToManyField('festivals.Tag', related_name='users', blank=True)
    profile_image = models.ImageField(upload_to='profiles/', null=True, blank=True)
    # 필수 동의 시각 (회원가입 API 에서 반드시 채움 / createsuperuser 는 비워 둘 수 있도록 null 허용)
    terms_agreed_at = models.DateTimeField(null=True, blank=True)
    privacy_agreed_at = models.DateTimeField(null=True, blank=True)

    REQUIRED_FIELDS = ['email', 'name', 'nickname']

    def __str__(self):
        return self.nickname or self.username
