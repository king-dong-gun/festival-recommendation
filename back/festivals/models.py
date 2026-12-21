from django.conf import settings
from django.db import models

# 시·도 이름 (축제 region, 회원 선호 지역에서 공통으로 사용)
REGIONS = [
    '서울', '부산', '대구', '인천', '광주', '대전', '울산', '세종',
    '경기', '강원', '충북', '충남', '전북', '전남', '경북', '경남', '제주',
]


class Tag(models.Model):
    """축제 테마 태그 (#야경, #먹거리 ...). 목록은 festivals/tagging.py 참고."""

    name = models.CharField(max_length=20, unique=True)

    class Meta:
        ordering = ['pk']

    def __str__(self):
        return self.name


class Festival(models.Model):
    """TourAPI(한국관광공사)에서 수집한 축제 정보."""

    content_id = models.CharField(max_length=20, unique=True)  # TourAPI 고유 ID, 갱신 기준
    title = models.CharField(max_length=100)
    region = models.CharField(max_length=20)  # 시·도 이름 (예: 서울, 경기) / 회원 선호 지역과 비교
    address = models.CharField(max_length=200, null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    image_url = models.CharField(max_length=500, null=True, blank=True)
    map_x = models.FloatField(null=True, blank=True)  # 경도
    map_y = models.FloatField(null=True, blank=True)  # 위도
    overview = models.TextField(null=True, blank=True)
    tags = models.ManyToManyField(Tag, related_name='festivals', blank=True)

    class Meta:
        ordering = ['start_date']

    def __str__(self):
        return f'{self.title} ({self.start_date} ~ {self.end_date})'


class Bookmark(models.Model):
    """찜. 찜한 시각을 저장해 마이페이지에서 최근 찜한 순으로 보여 준다."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookmarks')
    festival = models.ForeignKey(Festival, on_delete=models.CASCADE, related_name='bookmarks')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        constraints = [
            models.UniqueConstraint(fields=['user', 'festival'], name='unique_bookmark'),
        ]

    def __str__(self):
        return f'{self.user} → {self.festival.title}'
