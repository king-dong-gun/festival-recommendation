from dj_rest_auth.registration.serializers import RegisterSerializer
from rest_framework import serializers
from rest_framework.settings import api_settings

from festivals.models import REGIONS, Tag

from .models import User

MAX_PREFERENCES = 3


def clean_preferred_regions(value):
    if not isinstance(value, list):
        raise serializers.ValidationError('지역 목록(배열) 형태로 보내 주세요.')
    regions = list(dict.fromkeys(value))  # 중복 제거, 순서 유지
    invalid = [str(r) for r in regions if r not in REGIONS]
    if invalid:
        raise serializers.ValidationError(f"알 수 없는 지역입니다: {', '.join(invalid)}")
    if len(regions) > MAX_PREFERENCES:
        raise serializers.ValidationError(f'선호 지역은 최대 {MAX_PREFERENCES}개까지 선택할 수 있습니다.')
    return regions


def clean_preferred_tags(value):
    tags = list(dict.fromkeys(value))
    if len(tags) > MAX_PREFERENCES:
        raise serializers.ValidationError(f'선호 테마는 최대 {MAX_PREFERENCES}개까지 선택할 수 있습니다.')
    return tags


def tag_field(**kwargs):
    # 태그는 이름으로 주고받는다. 예: ["야경", "먹거리"]
    return serializers.SlugRelatedField(
        many=True, slug_field='name', queryset=Tag.objects.all(), **kwargs)


class SignupSerializer(RegisterSerializer):
    """POST /api/accounts/signup/

    username, password1, password2, email, name, nickname,
    preferred_regions(선택), preferred_tags(선택), terms_agreed, privacy_agreed
    """

    name = serializers.CharField(max_length=20)
    nickname = serializers.CharField(max_length=20)
    preferred_regions = serializers.ListField(
        child=serializers.CharField(), required=False, default=list)
    preferred_tags = tag_field(required=False)
    terms_agreed = serializers.BooleanField(write_only=True)
    privacy_agreed = serializers.BooleanField(write_only=True)

    def validate_email(self, email):
        email = super().validate_email(email)
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError('이미 가입된 이메일입니다.')
        return email

    def validate_nickname(self, nickname):
        if User.objects.filter(nickname=nickname).exists():
            raise serializers.ValidationError('이미 사용 중인 닉네임입니다.')
        return nickname

    def validate_preferred_regions(self, value):
        return clean_preferred_regions(value)

    def validate_preferred_tags(self, value):
        return clean_preferred_tags(value)

    def validate_terms_agreed(self, value):
        if not value:
            raise serializers.ValidationError('이용약관에 동의해야 가입할 수 있습니다.')
        return value

    def validate_privacy_agreed(self, value):
        if not value:
            raise serializers.ValidationError('개인정보 수집·이용에 동의해야 가입할 수 있습니다.')
        return value

    def get_cleaned_data(self):
        data = super().get_cleaned_data()
        for field in ('name', 'nickname', 'preferred_regions', 'terms_agreed', 'privacy_agreed'):
            data[field] = self.validated_data.get(field)
        return data

    def custom_signup(self, request, user):
        user.preferred_tags.set(self.validated_data.get('preferred_tags', []))

    def save(self, request):
        # 아이디·이메일 유사도 검사는 저장 단계에서 돌아 non_field_errors 로 나온다.
        # 프론트가 비밀번호 입력란 아래에 표시할 수 있도록 password1 오류로 옮긴다.
        try:
            return super().save(request)
        except serializers.ValidationError as exc:
            detail = exc.detail
            if isinstance(detail, dict) and set(detail) == {api_settings.NON_FIELD_ERRORS_KEY}:
                raise serializers.ValidationError(
                    {'password1': detail[api_settings.NON_FIELD_ERRORS_KEY]})
            raise


class MeSerializer(serializers.ModelSerializer):
    """GET·PUT·PATCH /api/accounts/me/ (로그인 응답의 user 정보에도 사용)"""

    preferred_tags = tag_field(required=False)

    class Meta:
        model = User
        fields = (
            'id', 'username', 'name', 'nickname', 'email',
            'preferred_regions', 'preferred_tags', 'profile_image', 'date_joined',
        )
        read_only_fields = ('id', 'username', 'date_joined')

    def validate_email(self, email):
        others = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError('이미 가입된 이메일입니다.')
        return email

    def validate_preferred_regions(self, value):
        return clean_preferred_regions(value)

    def validate_preferred_tags(self, value):
        return clean_preferred_tags(value)
