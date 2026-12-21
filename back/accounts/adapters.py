from allauth.account.adapter import DefaultAccountAdapter
from django.utils import timezone


class AccountAdapter(DefaultAccountAdapter):
    """회원가입 시 커스텀 필드(이름·닉네임·선호 지역·동의 시각)를 저장한다.

    dj-rest-auth 의 RegisterSerializer.save() 가 user.save() 전에 호출하므로
    NOT NULL 필드는 여기서 채워야 한다. (M2M 인 선호 태그는 serializer.custom_signup 에서 저장)
    """

    def save_user(self, request, user, form, commit=True):
        user = super().save_user(request, user, form, commit=False)
        data = form.cleaned_data
        user.name = data.get('name', '')
        user.nickname = data.get('nickname', '')
        user.preferred_regions = data.get('preferred_regions', [])
        now = timezone.now()
        if data.get('terms_agreed'):
            user.terms_agreed_at = now
        if data.get('privacy_agreed'):
            user.privacy_agreed_at = now
        if commit:
            user.save()
        return user
