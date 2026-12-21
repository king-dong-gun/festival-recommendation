from django.conf import settings
from django.db import models


class Post(models.Model):
    """커뮤니티 게시글. 축제 후기(review)는 축제를 연결하고, 자유글(free)은 연결하지 않는다."""

    REVIEW = 'review'
    FREE = 'free'
    CATEGORIES = [(REVIEW, '축제 후기'), (FREE, '자유')]

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='posts')
    category = models.CharField(max_length=10, choices=CATEGORIES)
    # 축제 데이터가 다시 수집되며 지워져도 글은 남도록 SET_NULL
    festival = models.ForeignKey(
        'festivals.Festival', on_delete=models.SET_NULL, null=True, blank=True, related_name='posts')
    title = models.CharField(max_length=100)
    content = models.TextField()
    like_users = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='liked_posts', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return self.title


class PostImage(models.Model):
    """게시글 첨부 사진 (한 글에 최대 5장, 검증은 serializer 에서)."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='posts/%Y/%m/')
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']


class Comment(models.Model):
    """댓글. parent 가 있으면 대댓글이며, 대댓글은 한 단계까지만 둔다."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    # 탈퇴한 회원의 댓글 중 남의 대댓글이 달린 것은 "삭제된 댓글"로 남기므로 NULL 허용
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='comments')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='replies')
    content = models.TextField()
    # 대댓글이 달린 댓글을 지우면 "삭제된 댓글입니다"로 남긴다
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return self.content[:30]
