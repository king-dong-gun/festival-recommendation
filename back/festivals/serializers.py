from rest_framework import serializers

from .models import Festival, Tag


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ('id', 'name')


class FestivalListSerializer(serializers.ModelSerializer):
    """목록·캘린더용 경량 응답."""

    tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field='name')

    class Meta:
        model = Festival
        fields = ('id', 'title', 'region', 'start_date', 'end_date', 'image_url', 'tags')


class FestivalDetailSerializer(serializers.ModelSerializer):
    """상세 화면용 (소개·주소·지도 좌표 포함)."""

    tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field='name')

    class Meta:
        model = Festival
        fields = (
            'id', 'content_id', 'title', 'region', 'address', 'start_date', 'end_date',
            'image_url', 'map_x', 'map_y', 'overview', 'tags',
        )


class RecommendedFestivalSerializer(FestivalListSerializer):
    """추천 결과: 목록 항목 + 점수·추천 이유·출처(upcoming / seasonal)."""

    score = serializers.IntegerField(read_only=True)
    reasons = serializers.ListField(child=serializers.CharField(), read_only=True)
    source = serializers.CharField(read_only=True)

    class Meta(FestivalListSerializer.Meta):
        fields = FestivalListSerializer.Meta.fields + ('score', 'reasons', 'source')
