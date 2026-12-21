from django.db import models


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

    class Meta:
        ordering = ['start_date']

    def __str__(self):
        return f'{self.title} ({self.start_date} ~ {self.end_date})'
