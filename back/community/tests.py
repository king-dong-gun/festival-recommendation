import io
import shutil
import tempfile
from datetime import date
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from festivals.models import Festival

from .models import Comment, Post, PostImage

POSTS_URL = '/api/posts/'
TEMP_MEDIA = tempfile.mkdtemp()


def post_url(pk, extra=''):
    return f'{POSTS_URL}{pk}/{extra}'


def comment_url(pk):
    return f'/api/comments/{pk}/'


def image_file(name='photo.jpg'):
    buf = io.BytesIO()
    Image.new('RGB', (10, 10), 'orange').save(buf, 'JPEG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/jpeg')


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class CommunityAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.festival = Festival.objects.create(
            content_id='1', title='서울빛초롱축제', region='서울', address='서울특별시 중구',
            start_date=date(2026, 12, 11), end_date=date(2027, 1, 31), image_url='https://example.com/a.jpg')
        cls.writer = User.objects.create_user(
            username='writer', password='pw!2026festa', email='w@example.com', name='작성자', nickname='축제러버')
        cls.other = User.objects.create_user(
            username='other', password='pw!2026festa', email='o@example.com', name='다른사람', nickname='별빛산책')

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def login(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def logout(self):
        self.client.credentials()

    def make_post(self, author=None, category=Post.REVIEW, title='후기', content='좋았어요', festival='default'):
        if festival == 'default':
            festival = self.festival if category == Post.REVIEW else None
        return Post.objects.create(
            author=author or self.writer, category=category, festival=festival, title=title, content=content)

    # ---------------------------------------------------------------- 작성
    def test_create_review_with_images(self):
        self.login(self.writer)
        res = self.client.post(POSTS_URL, {
            'category': 'review', 'festival': self.festival.id, 'title': ' 청계천 최고 ', 'content': '추천해요',
            'images': [image_file('a.jpg'), image_file('b.jpg')],
        }, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data['title'], '청계천 최고')
        self.assertEqual(res.data['author']['nickname'], '축제러버')
        self.assertEqual(res.data['festival']['title'], '서울빛초롱축제')
        self.assertEqual(res.data['festival']['image_url'], 'https://example.com/a.jpg')  # DB 축제 사진 카드
        self.assertEqual(len(res.data['images']), 2)
        self.assertTrue(res.data['is_mine'])
        self.assertEqual((res.data['like_count'], res.data['comment_count']), (0, 0))

    def test_create_free_post(self):
        self.login(self.writer)
        res = self.client.post(POSTS_URL, {'category': 'free', 'title': '같이 가실 분', 'content': '주말에요'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertIsNone(res.data['festival'])

    def test_create_requires_login(self):
        res = self.client.post(POSTS_URL, {'category': 'free', 'title': 't', 'content': 'c'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_review_needs_festival_and_free_rejects_festival(self):
        self.login(self.writer)
        res = self.client.post(POSTS_URL, {'category': 'review', 'title': 't', 'content': 'c'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('festival', res.data)
        res = self.client.post(POSTS_URL, {
            'category': 'free', 'festival': self.festival.id, 'title': 't', 'content': 'c'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('festival', res.data)

    def test_blank_title_or_content_rejected(self):
        self.login(self.writer)
        res = self.client.post(POSTS_URL, {'category': 'free', 'title': '  ', 'content': '  '}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('title', res.data)
        self.assertIn('content', res.data)

    def test_max_five_images(self):
        self.login(self.writer)
        res = self.client.post(POSTS_URL, {
            'category': 'free', 'title': 't', 'content': 'c', 'images': [image_file(f'{i}.jpg') for i in range(6)],
        }, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('images', res.data)
        self.assertFalse(Post.objects.exists())

    def test_image_size_limit(self):
        self.login(self.writer)
        with mock.patch('community.serializers.MAX_IMAGE_SIZE', 10):
            res = self.client.post(POSTS_URL, {
                'category': 'free', 'title': 't', 'content': 'c', 'images': [image_file()]}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('images', res.data)

    # ---------------------------------------------------------------- 목록
    def test_list_filters(self):
        review = self.make_post(title='빛초롱 후기')
        free = self.make_post(author=self.other, category=Post.FREE, title='자유 수다', content='빛초롱 같이 가요')

        res = self.client.get(POSTS_URL)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['count'], 2)
        self.assertEqual([p['id'] for p in res.data['results']], [free.id, review.id])  # 최신순

        res = self.client.get(POSTS_URL, {'category': 'review'})
        self.assertEqual([p['id'] for p in res.data['results']], [review.id])
        res = self.client.get(POSTS_URL, {'festival': self.festival.id})
        self.assertEqual([p['id'] for p in res.data['results']], [review.id])
        res = self.client.get(POSTS_URL, {'search': '빛초롱'})  # 제목·내용
        self.assertEqual(res.data['count'], 2)

        self.login(self.other)
        res = self.client.get(POSTS_URL, {'author': 'me'})
        self.assertEqual([p['id'] for p in res.data['results']], [free.id])

    def test_list_bad_params(self):
        self.assertEqual(self.client.get(POSTS_URL, {'category': 'x'}).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(POSTS_URL, {'ordering': 'title'}).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(POSTS_URL, {'author': 'me'}).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_item_fields_and_like_ordering(self):
        old = self.make_post(title='예전 글', content='가' * 150)
        self.make_post(title='새 글')
        old.like_users.add(self.other)
        PostImage.objects.create(post=old, image=image_file(), order=1)

        self.login(self.other)
        res = self.client.get(POSTS_URL, {'ordering': '-like_count'})
        first = res.data['results'][0]
        self.assertEqual(first['id'], old.id)
        self.assertEqual(first['like_count'], 1)
        self.assertTrue(first['is_liked'])
        self.assertEqual(first['image_count'], 1)
        self.assertIsNotNone(first['thumbnail'])
        self.assertEqual(len(first['excerpt']), 101)  # 100자 + …

    # ---------------------------------------------------------------- 수정·삭제
    def test_only_author_can_edit_or_delete(self):
        post = self.make_post()
        self.login(self.other)
        self.assertEqual(self.client.patch(post_url(post.id), {'title': 'x'}, format='json').status_code,
                         status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(post_url(post.id)).status_code, status.HTTP_403_FORBIDDEN)

        self.login(self.writer)
        res = self.client.patch(post_url(post.id), {'title': '고친 제목'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data['title'], '고친 제목')
        self.assertEqual(self.client.delete(post_url(post.id)).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Post.objects.filter(pk=post.id).exists())

    def test_update_images_add_and_delete(self):
        post = self.make_post()
        keep = PostImage.objects.create(post=post, image=image_file('keep.jpg'), order=1)
        drop = PostImage.objects.create(post=post, image=image_file('drop.jpg'), order=2)
        self.login(self.writer)
        res = self.client.patch(post_url(post.id), {
            'delete_image_ids': [drop.id], 'images': [image_file('new.jpg')]}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(len(res.data['images']), 2)
        self.assertEqual(res.data['images'][0]['id'], keep.id)  # 기존 사진이 앞, 새 사진이 뒤
        self.assertFalse(PostImage.objects.filter(pk=drop.id).exists())

    def test_update_image_limit_counts_existing(self):
        post = self.make_post()
        for i in range(4):
            PostImage.objects.create(post=post, image=image_file(), order=i)
        self.login(self.writer)
        res = self.client.patch(post_url(post.id), {'images': [image_file(), image_file()]}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(post.images.count(), 4)

    def test_update_category_to_free_needs_festival_cleared(self):
        post = self.make_post()
        self.login(self.writer)
        res = self.client.patch(post_url(post.id), {'category': 'free'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        res = self.client.patch(post_url(post.id), {'category': 'free', 'festival': None}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertIsNone(res.data['festival'])

    # ---------------------------------------------------------------- 좋아요
    def test_like_toggle(self):
        post = self.make_post()
        self.assertEqual(self.client.post(post_url(post.id, 'like/')).status_code, status.HTTP_401_UNAUTHORIZED)
        self.login(self.other)
        res = self.client.post(post_url(post.id, 'like/'))
        self.assertEqual(res.data, {'liked': True, 'like_count': 1})
        self.assertTrue(self.client.get(post_url(post.id)).data['is_liked'])
        res = self.client.post(post_url(post.id, 'like/'))
        self.assertEqual(res.data, {'liked': False, 'like_count': 0})

    # ---------------------------------------------------------------- 댓글
    def test_comment_and_replies(self):
        post = self.make_post()
        self.login(self.other)
        res = self.client.post(post_url(post.id, 'comments/'), {'content': '주차는요?'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        parent_id = res.data['id']

        self.login(self.writer)
        res = self.client.post(post_url(post.id, 'comments/'), {'content': '근처 공영주차장', 'parent': parent_id}, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        reply_id = res.data['id']
        # 대댓글에 답하면 같은 댓글 아래로 붙음 (한 단계까지)
        res = self.client.post(post_url(post.id, 'comments/'), {'content': '감사해요', 'parent': reply_id}, format='json')
        self.assertEqual(res.data['parent'], parent_id)

        res = self.client.get(post_url(post.id, 'comments/'))
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]['author']['nickname'], '별빛산책')
        self.assertEqual([r['content'] for r in res.data[0]['replies']], ['근처 공영주차장', '감사해요'])
        self.assertEqual(self.client.get(post_url(post.id)).data['comment_count'], 3)

    def test_comment_requires_login_and_same_post_parent(self):
        post = self.make_post()
        other_post = self.make_post(category=Post.FREE)
        stranger = Comment.objects.create(post=other_post, author=self.other, content='다른 글 댓글')
        res = self.client.post(post_url(post.id, 'comments/'), {'content': 'hi'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        self.login(self.writer)
        res = self.client.post(post_url(post.id, 'comments/'), {'content': 'hi', 'parent': stranger.id}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        res = self.client.post(post_url(post.id, 'comments/'), {'content': '   '}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_edit_comment_only_author(self):
        post = self.make_post()
        comment = Comment.objects.create(post=post, author=self.other, content='원래 댓글')
        self.login(self.writer)
        self.assertEqual(self.client.patch(comment_url(comment.id), {'content': 'x'}, format='json').status_code,
                         status.HTTP_403_FORBIDDEN)
        self.login(self.other)
        res = self.client.patch(comment_url(comment.id), {'content': '고친 댓글'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data['content'], '고친 댓글')

    def test_delete_comment_with_replies_keeps_placeholder(self):
        post = self.make_post()
        parent = Comment.objects.create(post=post, author=self.other, content='부모')
        reply = Comment.objects.create(post=post, author=self.writer, content='답글', parent=parent)

        self.login(self.other)
        self.assertEqual(self.client.delete(comment_url(parent.id)).status_code, status.HTTP_204_NO_CONTENT)
        res = self.client.get(post_url(post.id, 'comments/'))
        self.assertTrue(res.data[0]['is_deleted'])
        self.assertEqual(res.data[0]['content'], '삭제된 댓글입니다.')
        self.assertIsNone(res.data[0]['author'])
        self.assertEqual(len(res.data[0]['replies']), 1)
        self.assertEqual(self.client.get(post_url(post.id)).data['comment_count'], 1)
        # 삭제된 댓글에는 답글·수정 불가
        res = self.client.post(post_url(post.id, 'comments/'), {'content': 'x', 'parent': parent.id}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.patch(comment_url(parent.id), {'content': 'x'}, format='json').status_code,
                         status.HTTP_404_NOT_FOUND)

        # 마지막 대댓글이 지워지면 자리 표시 댓글도 함께 지움
        self.login(self.writer)
        self.assertEqual(self.client.delete(comment_url(reply.id)).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Comment.objects.filter(post=post).exists())

    def test_delete_comment_without_replies(self):
        post = self.make_post()
        comment = Comment.objects.create(post=post, author=self.other, content='혼자 댓글')
        self.login(self.other)
        self.client.delete(comment_url(comment.id))
        self.assertFalse(Comment.objects.filter(pk=comment.id).exists())
