from rest_framework import serializers

from festivals.serializers import FestivalListSerializer
from festivals.models import Festival

MAX_MESSAGE = 200


class LocationSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)


class AssistantRequestSerializer(serializers.Serializer):
    message = serializers.CharField(
        max_length=MAX_MESSAGE,
        error_messages={
            'required': '질문을 입력해 주세요.',
            'blank': '질문을 입력해 주세요.',
            'max_length': f'질문은 {MAX_MESSAGE}자까지 입력할 수 있어요.',
        },
    )
    filters = serializers.JSONField(required=False, allow_null=True)  # 직전 답의 filters 그대로
    location = LocationSerializer(required=False, allow_null=True)  # 브라우저 위치 (가까운 순), 저장하지 않음
    # need_location 답을 받고 위치를 붙여 다시 물을 때: LLM 을 다시 부르지 않고 filters 를 조건으로 그대로 쓴다
    reuse = serializers.BooleanField(default=False)

    def validate_filters(self, value):
        if value is not None and not isinstance(value, dict):
            raise serializers.ValidationError('filters 는 객체여야 합니다.')
        return value


class AssistantFestivalSerializer(FestivalListSerializer):
    """도우미 결과 카드: 목록 항목 + 주소·운영 시간·지도 좌표(길찾기)·추천 이유."""

    reasons = serializers.ListField(child=serializers.CharField(), read_only=True)
    summary = serializers.CharField(read_only=True)  # 한 줄 설명
    reason = serializers.CharField(read_only=True)   # 추천 이유 한 문장

    class Meta(FestivalListSerializer.Meta):
        model = Festival
        fields = FestivalListSerializer.Meta.fields + (
            'address', 'play_time', 'map_x', 'map_y', 'reasons', 'summary', 'reason')
