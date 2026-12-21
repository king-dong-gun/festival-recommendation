from rest_framework import status
from rest_framework.test import APITestCase

from festivals.models import Tag

from .models import User

SIGNUP_URL = '/api/accounts/signup/'
LOGIN_URL = '/api/accounts/login/'
LOGOUT_URL = '/api/accounts/logout/'
ME_URL = '/api/accounts/me/'


class AccountsAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        for name in ['야경', '먹거리', '꽃·자연', '전통·역사']:
            Tag.objects.create(name=name)

    def signup_payload(self, **overrides):
        data = {
            'username': 'festa01',
            'password1': 'festival!2026',
            'password2': 'festival!2026',
            'email': 'festa01@example.com',
            'name': '홍길동',
            'nickname': '축제러버',
            'preferred_regions': ['서울', '강원'],
            'preferred_tags': ['야경', '먹거리'],
            'terms_agreed': True,
            'privacy_agreed': True,
        }
        data.update(overrides)
        return data

    def signup(self, **overrides):
        return self.client.post(SIGNUP_URL, self.signup_payload(**overrides), format='json')

    # ---------------------------------------------------------------- 회원가입
    def test_signup_success(self):
        res = self.signup()
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertIn('key', res.data)  # 가입 즉시 토큰 발급

        user = User.objects.get(username='festa01')
        self.assertEqual(user.nickname, '축제러버')
        self.assertEqual(user.name, '홍길동')
        self.assertEqual(user.preferred_regions, ['서울', '강원'])
        self.assertEqual(sorted(t.name for t in user.preferred_tags.all()), ['먹거리', '야경'])
        self.assertIsNotNone(user.terms_agreed_at)
        self.assertIsNotNone(user.privacy_agreed_at)
        self.assertTrue(user.check_password('festival!2026'))

    def test_signup_preferences_optional(self):
        payload = self.signup_payload()
        del payload['preferred_regions'], payload['preferred_tags']
        res = self.client.post(SIGNUP_URL, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        user = User.objects.get(username='festa01')
        self.assertEqual(user.preferred_regions, [])
        self.assertEqual(user.preferred_tags.count(), 0)

    def test_signup_requires_agreements(self):
        res = self.signup(terms_agreed=False)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('terms_agreed', res.data)

        res = self.signup(privacy_agreed=False)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('privacy_agreed', res.data)
        self.assertFalse(User.objects.exists())

    def test_signup_max_three_preferences(self):
        res = self.signup(preferred_regions=['서울', '부산', '대구', '인천'])
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('preferred_regions', res.data)

        res = self.signup(preferred_tags=['야경', '먹거리', '꽃·자연', '전통·역사'])
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('preferred_tags', res.data)

    def test_signup_rejects_unknown_region_and_tag(self):
        res = self.signup(preferred_regions=['서울', '화성'])
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('preferred_regions', res.data)

        res = self.signup(preferred_tags=['없는태그'])
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('preferred_tags', res.data)

    def test_signup_duplicate_nickname_and_email(self):
        self.assertEqual(self.signup().status_code, status.HTTP_201_CREATED)

        res = self.signup(username='festa02', email='other@example.com')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('nickname', res.data)

        res = self.signup(username='festa02', nickname='다른닉네임')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', res.data)

    def test_signup_password_similar_to_username(self):
        res = self.signup(username='festival2026', password1='festival2026!', password2='festival2026!')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password1', res.data)  # non_field_errors 가 아니라 비밀번호 필드 오류
        self.assertFalse(User.objects.exists())

    def test_signup_password_mismatch(self):
        res = self.signup(password2='different!2026')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    # ----------------------------------------------------------- 로그인/로그아웃
    def test_login_and_logout(self):
        self.signup()
        res = self.client.post(LOGIN_URL, {'username': 'festa01', 'password': 'festival!2026'},
                               format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        token = res.data['key']

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        self.assertEqual(self.client.get(ME_URL).status_code, status.HTTP_200_OK)

        res = self.client.post(LOGOUT_URL)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        # 로그아웃 후 같은 토큰은 사용 불가
        self.assertEqual(self.client.get(ME_URL).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_wrong_password(self):
        self.signup()
        res = self.client.post(LOGIN_URL, {'username': 'festa01', 'password': 'wrong'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    # --------------------------------------------------------------- 마이페이지
    def login(self):
        token = self.signup().data['key']
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')

    def test_me_requires_login(self):
        self.assertEqual(self.client.get(ME_URL).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_get(self):
        self.login()
        res = self.client.get(ME_URL)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['nickname'], '축제러버')
        self.assertEqual(res.data['preferred_regions'], ['서울', '강원'])
        self.assertEqual(sorted(res.data['preferred_tags']), ['먹거리', '야경'])
        self.assertNotIn('password', res.data)

    def test_me_update_preferences(self):
        self.login()
        res = self.client.patch(ME_URL, {
            'nickname': '새닉네임',
            'preferred_regions': ['제주'],
            'preferred_tags': ['꽃·자연'],
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        user = User.objects.get(username='festa01')
        self.assertEqual(user.nickname, '새닉네임')
        self.assertEqual(user.preferred_regions, ['제주'])
        self.assertEqual([t.name for t in user.preferred_tags.all()], ['꽃·자연'])

    def test_me_update_validates_preferences(self):
        self.login()
        res = self.client.patch(ME_URL, {'preferred_regions': ['서울', '부산', '대구', '인천']},
                                format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_me_username_read_only(self):
        self.login()
        self.client.patch(ME_URL, {'username': 'hacker'}, format='json')
        self.assertTrue(User.objects.filter(username='festa01').exists())
