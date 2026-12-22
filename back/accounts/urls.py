from dj_rest_auth.registration.views import RegisterView
from dj_rest_auth.views import LoginView, LogoutView, PasswordChangeView
from django.urls import path

from .views import (
    AvailabilityView, FindPasswordView, FindUsernameView, MeView, PasswordCheckView, ResetPasswordView,
)

app_name = 'accounts'

urlpatterns = [
    path('signup/', RegisterView.as_view(), name='signup'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('me/', MeView.as_view(), name='me'),
    path('check/', AvailabilityView.as_view(), name='check'),
    path('check/password/', PasswordCheckView.as_view(), name='check-password'),  # 비밀번호 규칙 미리 검사
    # 비밀번호 변경 (로그인 상태, 현재 비밀번호 확인)
    path('password/change/', PasswordChangeView.as_view(), name='password-change'),
    # 아이디·비밀번호 찾기 (비로그인)
    path('find/username/', FindUsernameView.as_view(), name='find-username'),
    path('find/password/', FindPasswordView.as_view(), name='find-password'),
    path('find/password/reset/', ResetPasswordView.as_view(), name='reset-password'),
]
