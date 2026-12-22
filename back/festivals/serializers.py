from rest_framework import serializers

from .models import Festival, Tag


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ('id', 'name')


def bookmark_context(request):
    """serializer context: 로그인한 회원이 찜한 축제 id 집합 (카드마다 하트 표시용)."""
    ids = set()
    if request.user.is_authenticated:
        ids = set(request.user.bookmarks.values_list('festival_id', flat=True))
    return {'request': request, 'bookmarked_ids': ids}


def is_bookmarked(serializer, festival):
    return festival.id in serializer.context.get('bookmarked_ids', ())


class FestivalListSerializer(serializers.ModelSerializer):
    """목록·캘린더용 경량 응답."""

    tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field='name')
    is_bookmarked = serializers.SerializerMethodField()

    class Meta:
        model = Festival
        fields = ('id', 'title', 'region', 'start_date', 'end_date', 'image_url', 'tags', 'fee_type',
                  'is_bookmarked')

    def get_is_bookmarked(self, festival):
        return is_bookmarked(self, festival)


class FestivalDetailSerializer(serializers.ModelSerializer):
    """상세 화면용 (소개·주소·지도 좌표·운영 시간·요금·장소·프로그램·문의 전화 포함)."""

    tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field='name')
    is_bookmarked = serializers.SerializerMethodField()
    bookmark_count = serializers.SerializerMethodField()

    class Meta:
        model = Festival
        fields = (
            'id', 'content_id', 'title', 'region', 'address', 'start_date', 'end_date',
            'image_url', 'map_x', 'map_y', 'overview', 'play_time', 'fee', 'fee_type', 'event_place', 'program', 'tel',
            'tags', 'is_bookmarked', 'bookmark_count',
        )

    def get_is_bookmarked(self, festival):
        return is_bookmarked(self, festival)

    def get_bookmark_count(self, festival):
        return festival.bookmarks.count()


class RecommendedFestivalSerializer(FestivalListSerializer):
    """추천 결과: 목록 항목 + 점수·추천 이유·출처(upcoming / seasonal / popular).

    popular 의 score 는 찜 수.
    """

    score = serializers.IntegerField(read_only=True)
    reasons = serializers.ListField(child=serializers.CharField(), read_only=True)
    source = serializers.CharField(read_only=True)

    class Meta(FestivalListSerializer.Meta):
        fields = FestivalListSerializer.Meta.fields + ('score', 'reasons', 'source')


class FestivalMapSerializer(serializers.ModelSerializer):
    """지도 마커용 경량 응답. lat = map_y(위도), lng = map_x(경도), status = 오늘 기준 진행 상태."""

    lat = serializers.FloatField(source='map_y')
    lng = serializers.FloatField(source='map_x')
    status = serializers.SerializerMethodField()

    class Meta:
        model = Festival
        fields = ('id', 'title', 'region', 'start_date', 'end_date', 'lat', 'lng', 'status')

    def get_status(self, festival):
        today = self.context['today']
        if festival.end_date < today:
            return 'ended'
        if festival.start_date > today:
            return 'upcoming'
        return 'ongoing'
