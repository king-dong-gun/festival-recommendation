import re

from dj_rest_auth.registration.serializers import RegisterSerializer
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.settings import api_settings

from festivals.models import REGIONS, Tag

from .models import User

MAX_PREFERENCES = 3
MAX_PROFILE_IMAGE_SIZE = 5 * 1024 * 1024  # 5MB

USERNAME_PATTERN = re.compile(r'^[A-Za-z0-9_]{4,20}$')
USERNAME_RULE = '아이디는 영문·숫자·밑줄(_) 4~20자로 입력해 주세요.'
NO_MATCH = '입력한 정보와 일치하는 회원이 없어요.'


def clean_username_format(value):
    if not USERNAME_PATTERN.match(value):
        raise serializers.ValidationError(USERNAME_RULE)
    return value


def clean_nickname(value):
    value = value.strip()
    if not value:
        raise serializers.ValidationError('닉네임을 입력해 주세요.')
    return value


def mask_username(username):
    """아이디 일부를 *로 가린다. 예: festival_lover → fest****_lover"""
    head = min(4, max(1, len(username) // 3))
    hidden = max(2, len(username) // 3)
    return username[:head] + '*' * hidden + username[head + hidden:]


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

    def validate_username(self, username):
        return super().validate_username(clean_username_format(username))

    def validate_email(self, email):
        email = super().validate_email(email)
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError('이미 가입된 이메일입니다.')
        return email

    def validate_nickname(self, nickname):
        nickname = clean_nickname(nickname)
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
        # 저장 단계의 비밀번호 검사(회원 정보와 함께 다시 검사)는 non_field_errors 로 나온다.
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

    nickname = serializers.CharField(max_length=20)
    preferred_tags = tag_field(required=False)
    # 마이페이지·헤더 표시용 개수
    bookmark_count = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'username', 'name', 'nickname', 'email',
            'preferred_regions', 'preferred_tags', 'profile_image', 'date_joined',
            'bookmark_count', 'review_count',
        )
        read_only_fields = ('id', 'username', 'date_joined')

    def get_bookmark_count(self, user):
        return user.bookmarks.count()

    def get_review_count(self, user):
        return user.posts.filter(category='review').count()

    def validate_nickname(self, nickname):
        nickname = clean_nickname(nickname)
        if User.objects.filter(nickname=nickname).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError('이미 사용 중인 닉네임입니다.')
        return nickname

    def validate_email(self, email):
        others = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError('이미 가입된 이메일입니다.')
        return email

    def validate_profile_image(self, image):
        if image and image.size > MAX_PROFILE_IMAGE_SIZE:
            raise serializers.ValidationError('프로필 사진은 5MB 이하만 올릴 수 있어요.')
        return image

    def update(self, user, validated_data):
        old_image = user.profile_image.name if user.profile_image else ''
        user = super().update(user, validated_data)
        # 사진을 바꾸거나 지우면 이전 파일도 지운다 (profile_image: null 로 삭제)
        if old_image and old_image != (user.profile_image.name if user.profile_image else ''):
            user.profile_image.storage.delete(old_image)
        return user

    def validate_preferred_regions(self, value):
        return clean_preferred_regions(value)

    def validate_preferred_tags(self, value):
        return clean_preferred_tags(value)


class AvailabilitySerializer(serializers.Serializer):
    """GET /api/accounts/check/?username= | ?nickname= | ?email=  (셋 중 하나만)"""

    FIELDS = ('username', 'nickname', 'email')
    # 이름과 받침에 맞는 어미 (아이디예요 / 닉네임이에요 / 이메일이에요)
    LABELS = {'username': ('아이디', '예요'), 'nickname': ('닉네임', '이에요'), 'email': ('이메일', '이에요')}

    username = serializers.CharField(required=False)
    nickname = serializers.CharField(required=False, max_length=20)
    email = serializers.EmailField(required=False)

    def validate_username(self, value):
        return clean_username_format(value)

    def validate_nickname(self, value):
        return clean_nickname(value)

    def validate(self, attrs):
        given = [f for f in self.FIELDS if f in attrs]
        if len(given) != 1:
            raise serializers.ValidationError('username, nickname, email 중 하나만 보내 주세요.')
        field = given[0]
        attrs['field'] = field
        attrs['value'] = attrs[field]
        return attrs

    def result(self):
        field, value = self.validated_data['field'], self.validated_data['value']
        lookup = 'nickname' if field == 'nickname' else f'{field}__iexact'
        users = User.objects.filter(**{lookup: value})
        me = self.context['request'].user
        if me.is_authenticated:  # 마이페이지에서 지금 내 값은 사용 가능으로 본다
            users = users.exclude(pk=me.pk)
        available = not users.exists()
        label, ending = self.LABELS[field]
        message = f'사용할 수 있는 {label}{ending}.' if available else f'이미 사용 중인 {label}{ending}.'
        return {'field': field, 'available': available, 'message': message}


class PasswordCheckSerializer(serializers.Serializer):
    """POST /api/accounts/check/password/  {password} → 비밀번호 규칙에 맞는지

    회원가입 2단계에서 다음 단계로 넘어가기 전에 미리 검사한다. (가입 때와 같은 규칙)
    """

    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)

    def result(self):
        try:
            validate_password(self.validated_data['password'])
        except DjangoValidationError as exc:
            return {'valid': False, 'messages': list(exc.messages)}
        return {'valid': True, 'messages': []}


class FindUsernameSerializer(serializers.Serializer):
    """POST /api/accounts/find/username/  이름·이메일 → 가린 아이디"""

    name = serializers.CharField(max_length=20)
    email = serializers.EmailField()

    def validate(self, attrs):
        user = (User.objects.filter(name=attrs['name'].strip(), email__iexact=attrs['email'])
                .order_by('date_joined').first())
        if user is None:
            raise serializers.ValidationError(NO_MATCH)
        attrs['user'] = user
        return attrs

    def result(self):
        user = self.validated_data['user']
        return {
            'username': mask_username(user.username),
            'date_joined': user.date_joined.date(),
        }


class FindPasswordSerializer(serializers.Serializer):
    """POST /api/accounts/find/password/  이름·아이디·이메일 확인 → 재설정용 uid·token"""

    name = serializers.CharField(max_length=20)
    username = serializers.CharField()
    email = serializers.EmailField()

    def validate(self, attrs):
        user = User.objects.filter(
            name=attrs['name'].strip(),
            username__iexact=attrs['username'].strip(),
            email__iexact=attrs['email'],
        ).first()
        if user is None or not user.is_active:
            raise serializers.ValidationError(NO_MATCH)
        attrs['user'] = user
        return attrs

    def result(self):
        user = self.validated_data['user']
        return {
            'uid': urlsafe_base64_encode(force_bytes(user.pk)),
            'token': default_token_generator.make_token(user),
        }


class ResetPasswordSerializer(serializers.Serializer):
    """POST /api/accounts/find/password/reset/  uid·token + 새 비밀번호

    token 은 비밀번호가 바뀌면 바로 무효가 되고, PASSWORD_RESET_TIMEOUT 이 지나도 무효.
    """

    uid = serializers.CharField()
    token = serializers.CharField()
    new_password1 = serializers.CharField(max_length=128, write_only=True)
    new_password2 = serializers.CharField(max_length=128, write_only=True)

    EXPIRED = '본인 확인 시간이 지났어요. 처음부터 다시 진행해 주세요.'

    def validate(self, attrs):
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(attrs['uid'])))
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            user = None
        if user is None or not default_token_generator.check_token(user, attrs['token']):
            raise serializers.ValidationError({'token': self.EXPIRED})

        self.form = SetPasswordForm(user=user, data=attrs)
        if not self.form.is_valid():
            raise serializers.ValidationError(self.form.errors)
        return attrs

    def save(self):
        user = self.form.save()
        Token.objects.filter(user=user).delete()  # 다른 기기의 로그인도 끊는다
        return user


class WithdrawSerializer(serializers.Serializer):
    """DELETE /api/accounts/me/  현재 비밀번호 확인 후 탈퇴"""

    password = serializers.CharField(write_only=True)

    def validate_password(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError('비밀번호가 맞지 않아요.')
        return value
