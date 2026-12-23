import io
import os
import shutil
import tempfile
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from community.models import Comment, Post, PostImage
from festivals.models import Tag

from .models import User
from .serializers import mask_username

SIGNUP_URL = '/api/accounts/signup/'
LOGIN_URL = '/api/accounts/login/'
LOGOUT_URL = '/api/accounts/logout/'
ME_URL = '/api/accounts/me/'
CHECK_URL = '/api/accounts/check/'
CHECK_PASSWORD_URL = '/api/accounts/check/password/'
PASSWORD_CHANGE_URL = '/api/accounts/password/change/'
FIND_USERNAME_URL = '/api/accounts/find/username/'
FIND_PASSWORD_URL = '/api/accounts/find/password/'
RESET_PASSWORD_URL = '/api/accounts/find/password/reset/'
TEMP_MEDIA = tempfile.mkdtemp()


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

    def test_signup_password_rules(self):
        # 8자 미만 · 문자로만 · 숫자로만 → 비밀번호 필드 오류
        for password in ('fest!26', 'festivalonly', '20261222'):
            res = self.signup(password1=password, password2=password)
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, password)
            self.assertIn('password1', res.data)
        self.assertFalse(User.objects.exists())

        # 아이디와 비슷해도 규칙만 맞으면 가입된다
        res = self.signup(username='festival2026', password1='festival2026!', password2='festival2026!')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)

    def test_check_password(self):
        cases = {
            'festival!2026': True,
            'festa2026': True,     # 문자 + 숫자
            'festival!': True,     # 문자 + 특수문자
            'fest!26': False,      # 8자 미만
            'festivalonly': False, # 문자로만
            '축제어때정말좋아요': False,  # 한글도 문자로 본다
            '20261222': False,     # 숫자로만
        }
        for password, valid in cases.items():
            res = self.client.post(CHECK_PASSWORD_URL, {'password': password}, format='json')
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertEqual(res.data['valid'], valid, password)
            self.assertEqual(bool(res.data['messages']), not valid)

        res = self.client.post(CHECK_PASSWORD_URL, {'password': 'fest'}, format='json')
        self.assertEqual(res.data['messages'], [
            '비밀번호는 8자 이상으로 입력해 주세요.',
            '문자로만 된 비밀번호는 쓸 수 없어요. 숫자나 특수문자를 섞어 주세요.',
        ])

        res = self.client.post(CHECK_PASSWORD_URL, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        res = self.client.get(CHECK_PASSWORD_URL, {'password': 'festival!2026'})
        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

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

    def test_signup_username_format(self):
        for bad in ['abc', 'a' * 21, '축제러버01', 'festa.01']:
            res = self.signup(username=bad)
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, bad)
            self.assertIn('username', res.data)
        self.assertEqual(self.signup(username='festa_01').status_code, status.HTTP_201_CREATED)

    def test_me_update_duplicate_nickname(self):
        User.objects.create_user(username='other01', password='pw!2026festa', email='o@example.com',
                                 name='다른사람', nickname='별빛산책')
        self.login()
        res = self.client.patch(ME_URL, {'nickname': '별빛산책'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data['nickname'], ['이미 사용 중인 닉네임입니다.'])
        # 지금 내 닉네임 그대로 저장하는 것은 가능
        res = self.client.patch(ME_URL, {'nickname': '축제러버'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)


def image_file(name='me.jpg'):
    buf = io.BytesIO()
    Image.new('RGB', (10, 10), 'skyblue').save(buf, 'JPEG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/jpeg')


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class AccountManageAPITest(APITestCase):
    """비밀번호 변경·찾기, 아이디 찾기, 중복 확인, 프로필 사진, 회원 탈퇴"""

    PASSWORD = 'festival!2026'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='festival_lover', password=cls.PASSWORD, email='festa@example.com',
            name='김축제', nickname='축제러버')
        cls.other = User.objects.create_user(
            username='other01', password=cls.PASSWORD, email='other@example.com',
            name='다른사람', nickname='별빛산책')

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()  # 찾기 요청 횟수 제한 초기화

    def login(self, user=None):
        token, _ = Token.objects.get_or_create(user=user or self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        return token

    # ---------------------------------------------------------- 비밀번호 변경
    def test_password_change(self):
        token = self.login()
        res = self.client.post(PASSWORD_CHANGE_URL, {
            'old_password': 'wrong!2026', 'new_password1': 'newpass!2027', 'new_password2': 'newpass!2027',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('old_password', res.data)

        res = self.client.post(PASSWORD_CHANGE_URL, {
            'old_password': self.PASSWORD, 'new_password1': 'newpass!2027', 'new_password2': 'newpass!2027',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('newpass!2027'))
        self.assertTrue(Token.objects.filter(key=token.key).exists())  # 로그인은 유지

    def test_password_change_mismatch_and_login_required(self):
        res = self.client.post(PASSWORD_CHANGE_URL, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        self.login()
        res = self.client.post(PASSWORD_CHANGE_URL, {
            'old_password': self.PASSWORD, 'new_password1': 'newpass!2027', 'new_password2': 'other!2027',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('new_password2', res.data)

    # --------------------------------------------------------------- 중복 확인
    def check(self, **params):
        return self.client.get(CHECK_URL, params)

    def test_check_availability(self):
        res = self.check(username='FESTIVAL_LOVER')  # 대소문자 구분 없이 중복
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['available'])

        self.assertTrue(self.check(username='new_user').data['available'])
        self.assertFalse(self.check(nickname='축제러버').data['available'])
        self.assertTrue(self.check(nickname='새닉네임').data['available'])
        self.assertFalse(self.check(email='FESTA@example.com').data['available'])
        self.assertTrue(self.check(email='new@example.com').data['available'])

    def test_check_message(self):
        self.assertEqual(self.check(username='FESTIVAL_LOVER').data['message'], '이미 사용 중인 아이디예요.')
        self.assertEqual(self.check(username='new_user').data['message'], '사용할 수 있는 아이디예요.')
        self.assertEqual(self.check(nickname='축제러버').data['message'], '이미 사용 중인 닉네임이에요.')
        self.assertEqual(self.check(email='new@example.com').data['message'], '사용할 수 있는 이메일이에요.')

    def test_check_excludes_me_when_logged_in(self):
        self.login()
        self.assertTrue(self.check(nickname='축제러버').data['available'])
        self.assertTrue(self.check(email='festa@example.com').data['available'])
        self.assertFalse(self.check(nickname='별빛산책').data['available'])

    def test_check_validation(self):
        self.assertEqual(self.check().status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.check(username='abcd', nickname='닉').status_code, status.HTTP_400_BAD_REQUEST)
        res = self.check(username='ab')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', res.data)
        self.assertEqual(self.check(email='not-email').status_code, status.HTTP_400_BAD_REQUEST)

    # --------------------------------------------------------------- 아이디 찾기
    def test_find_username(self):
        res = self.client.post(FIND_USERNAME_URL, {'name': '김축제', 'email': 'FESTA@example.com'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data['username'], 'fest****_lover')
        self.assertIn('date_joined', res.data)

        res = self.client.post(FIND_USERNAME_URL, {'name': '김축제', 'email': 'other@example.com'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data['non_field_errors'], ['입력한 정보와 일치하는 회원이 없어요.'])

    def test_mask_username(self):
        self.assertEqual(mask_username('festival_lover'), 'fest****_lover')
        self.assertEqual(mask_username('abcd'), 'a**d')
        self.assertEqual(mask_username('festa01'), 'fe**a01')

    # ------------------------------------------------------------ 비밀번호 찾기
    def find_password(self, **overrides):
        data = {'name': '김축제', 'username': 'festival_lover', 'email': 'festa@example.com'}
        data.update(overrides)
        return self.client.post(FIND_PASSWORD_URL, data, format='json')

    def reset(self, uid, token, pw1='newpass!2027', pw2=None):
        return self.client.post(RESET_PASSWORD_URL, {
            'uid': uid, 'token': token, 'new_password1': pw1, 'new_password2': pw2 or pw1,
        }, format='json')

    def test_find_and_reset_password(self):
        old_token = Token.objects.create(user=self.user)
        res = self.find_password()
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        uid, token = res.data['uid'], res.data['token']

        res = self.reset(uid, token)
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('newpass!2027'))
        self.assertFalse(Token.objects.filter(key=old_token.key).exists())  # 기존 로그인 끊김

        # 같은 token 은 다시 쓸 수 없다
        res = self.reset(uid, token, 'another!2028')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('token', res.data)

    def test_find_password_no_match(self):
        res = self.find_password(name='다른사람')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        res = self.find_password(email='other@example.com')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reset_password_validation(self):
        res = self.reset('MQ', 'bad-token')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('token', res.data)

        data = self.find_password().data
        res = self.reset(data['uid'], data['token'], 'newpass!2027', 'different!2027')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('new_password2', res.data)

        res = self.reset(data['uid'], data['token'], '12345678')  # 숫자로만 된 비밀번호
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.PASSWORD))

    def test_find_is_throttled(self):
        for _ in range(10):
            self.client.post(FIND_USERNAME_URL, {'name': 'x', 'email': 'x@example.com'}, format='json')
        res = self.client.post(FIND_USERNAME_URL, {'name': '김축제', 'email': 'festa@example.com'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    # ------------------------------------------------------------ 프로필 사진
    def test_profile_image_replace_and_remove(self):
        self.login()
        res = self.client.patch(ME_URL, {'profile_image': image_file('a.jpg')}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.user.refresh_from_db()
        first = self.user.profile_image.path
        self.assertTrue(os.path.exists(first))

        self.client.patch(ME_URL, {'profile_image': image_file('b.jpg')}, format='multipart')
        self.user.refresh_from_db()
        self.assertFalse(os.path.exists(first))  # 이전 사진 파일 삭제
        second = self.user.profile_image.path

        res = self.client.patch(ME_URL, {'profile_image': None}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertIsNone(res.data['profile_image'])
        self.assertFalse(os.path.exists(second))

    def test_profile_image_size_limit(self):
        self.login()
        with mock.patch('accounts.serializers.MAX_PROFILE_IMAGE_SIZE', 10):  # 10바이트 제한으로 확인
            res = self.client.patch(ME_URL, {'profile_image': image_file()}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('profile_image', res.data)

    # --------------------------------------------------------------- 회원 탈퇴
    def test_withdraw_requires_password(self):
        self.login()
        res = self.client.delete(ME_URL, {'password': 'wrong'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', res.data)
        res = self.client.delete(ME_URL, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_withdraw_cleans_up_content(self):
        my_post = Post.objects.create(author=self.user, category=Post.FREE, title='내 글', content='내용')
        PostImage.objects.create(post=my_post, image=image_file('p.jpg'))
        image_path = my_post.images.get().image.path
        other_post = Post.objects.create(author=self.other, category=Post.FREE, title='남의 글', content='내용')
        other_post.like_users.add(self.user)

        # 내 댓글 + 남의 대댓글 → "삭제된 댓글"로 남음
        kept = Comment.objects.create(post=other_post, author=self.user, content='내 댓글')
        others_reply = Comment.objects.create(post=other_post, author=self.other, parent=kept, content='답글')
        # 내 대댓글만 달린 내 댓글 → 통째로 삭제
        alone = Comment.objects.create(post=other_post, author=self.user, content='혼자 쓴 댓글')
        Comment.objects.create(post=other_post, author=self.user, parent=alone, content='내 답글')
        # 이미 "삭제된 댓글" 아래 내 대댓글만 남은 경우 → 부모까지 정리
        ghost = Comment.objects.create(post=other_post, author=self.other, content='', is_deleted=True)
        Comment.objects.create(post=other_post, author=self.user, parent=ghost, content='내 답글')

        self.login()
        res = self.client.delete(ME_URL, {'password': self.PASSWORD}, format='json')
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(Post.objects.filter(pk=my_post.pk).exists())
        self.assertFalse(os.path.exists(image_path))
        self.assertEqual(other_post.like_users.count(), 0)

        kept.refresh_from_db()
        self.assertTrue(kept.is_deleted)
        self.assertEqual(kept.content, '')
        self.assertIsNone(kept.author)
        self.assertTrue(Comment.objects.filter(pk=others_reply.pk).exists())
        self.assertFalse(Comment.objects.filter(pk=alone.pk).exists())
        self.assertFalse(Comment.objects.filter(pk=ghost.pk).exists())
        self.assertEqual(Comment.objects.filter(post=other_post).count(), 2)

        # 남은 글의 댓글 목록에서 "삭제된 댓글"로 보인다
        self.client.credentials()
        res = self.client.get(f'/api/posts/{other_post.pk}/comments/')
        self.assertEqual(res.data[0]['content'], '삭제된 댓글입니다.')
        self.assertIsNone(res.data[0]['author'])
        self.assertEqual(len(res.data[0]['replies']), 1)
