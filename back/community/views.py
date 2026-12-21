from django.db.models import BooleanField, Count, Exists, OuterRef, Prefetch, Q, Value
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ModelViewSet

from .models import Comment, Post
from .permissions import IsAuthorOrReadOnly
from .serializers import (
    CommentSerializer, CommentWriteSerializer, PostDetailSerializer, PostListSerializer,
    PostWriteSerializer, ReplySerializer,
)

ORDERINGS = {
    '-created_at': ('-created_at', '-id'),
    '-like_count': ('-like_count', '-created_at', '-id'),
    '-comment_count': ('-comment_count', '-created_at', '-id'),
}


def post_queryset(user):
    """목록·상세 공통: 작성자·축제·사진을 미리 읽고, 좋아요 수·댓글 수·내 좋아요 여부를 붙인다."""
    queryset = Post.objects.select_related('author', 'festival').prefetch_related('images').annotate(
        like_count=Count('like_users', distinct=True),
        comment_count=Count('comments', filter=Q(comments__is_deleted=False), distinct=True),
    )
    if user.is_authenticated:
        liked = Post.like_users.through.objects.filter(post_id=OuterRef('pk'), user_id=user.id)
        return queryset.annotate(is_liked=Exists(liked))
    return queryset.annotate(is_liked=Value(False, output_field=BooleanField()))


class PostPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 50


class PostViewSet(ModelViewSet):
    """커뮤니티 게시글 (축제 후기·자유글)

    GET    /api/posts/?category=review|free&festival=<id>&author=me&search=&ordering=-created_at|-like_count|-comment_count
    POST   /api/posts/                 작성 (multipart: category, festival, title, content, images[])
    GET    /api/posts/{id}/            상세
    PATCH  /api/posts/{id}/            수정 (작성자, 사진 추가 images[] / 삭제 delete_image_ids[])
    DELETE /api/posts/{id}/            삭제 (작성자)
    POST   /api/posts/{id}/like/       좋아요 토글
    GET    /api/posts/{id}/comments/   댓글 + 대댓글
    POST   /api/posts/{id}/comments/   댓글 작성 (parent 를 주면 대댓글)
    """

    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    pagination_class = PostPagination
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        queryset = post_queryset(self.request.user)
        if self.action != 'list':
            return queryset
        params = self.request.query_params

        category = params.get('category')
        if category:
            if category not in (Post.REVIEW, Post.FREE):
                raise ValidationError({'category': 'review, free 중 하나를 입력해 주세요.'})
            queryset = queryset.filter(category=category)

        festival = params.get('festival')
        if festival:
            if not festival.isdigit():
                raise ValidationError({'festival': '축제 id(숫자)를 입력해 주세요.'})
            queryset = queryset.filter(festival_id=int(festival))

        if params.get('author') == 'me':
            if not self.request.user.is_authenticated:
                raise NotAuthenticated()
            queryset = queryset.filter(author=self.request.user)

        search = params.get('search', '').strip()
        if search:
            queryset = queryset.filter(Q(title__icontains=search) | Q(content__icontains=search))

        ordering = params.get('ordering', '-created_at')
        if ordering not in ORDERINGS:
            raise ValidationError({'ordering': f"{', '.join(ORDERINGS)} 중 하나를 입력해 주세요."})
        return queryset.order_by(*ORDERINGS[ordering])

    def get_serializer_class(self):
        if self.action == 'list':
            return PostListSerializer
        if self.action in ('create', 'partial_update'):
            return PostWriteSerializer
        return PostDetailSerializer

    def detail_response(self, post_id, status_code=status.HTTP_200_OK):
        post = post_queryset(self.request.user).get(pk=post_id)
        return Response(PostDetailSerializer(post, context=self.get_serializer_context()).data, status=status_code)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = serializer.save(author=request.user)
        return self.detail_response(post.id, status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        post = self.get_object()
        serializer = self.get_serializer(post, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return self.detail_response(post.id)

    def perform_destroy(self, post):
        for image in post.images.all():
            image.image.delete(save=False)  # 사진 파일도 지움
        post.delete()

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def like(self, request, pk=None):
        post = get_object_or_404(Post, pk=pk)
        if post.like_users.filter(pk=request.user.pk).exists():
            post.like_users.remove(request.user)
            liked = False
        else:
            post.like_users.add(request.user)
            liked = True
        return Response({'liked': liked, 'like_count': post.like_users.count()})

    @action(detail=True, methods=['get', 'post'], permission_classes=[IsAuthenticatedOrReadOnly])
    def comments(self, request, pk=None):
        post = get_object_or_404(Post, pk=pk)
        context = {**self.get_serializer_context(), 'post': post}
        if request.method == 'POST':
            serializer = CommentWriteSerializer(data=request.data, context=context)
            serializer.is_valid(raise_exception=True)
            comment = serializer.save(post=post, author=request.user)
            return Response(ReplySerializer(comment, context=context).data, status=status.HTTP_201_CREATED)

        replies = Prefetch('replies', queryset=Comment.objects.select_related('author'))
        comments = post.comments.filter(parent__isnull=True).select_related('author').prefetch_related(replies)
        return Response(CommentSerializer(comments, many=True, context=context).data)


class CommentViewSet(mixins.UpdateModelMixin, mixins.DestroyModelMixin, GenericViewSet):
    """PATCH /api/comments/{id}/ 수정 · DELETE /api/comments/{id}/ 삭제 (작성자만)

    대댓글이 달린 댓글은 "삭제된 댓글입니다"로 남기고, 대댓글이 모두 지워지면 함께 지운다.
    """

    queryset = Comment.objects.filter(is_deleted=False).select_related('author')
    serializer_class = CommentWriteSerializer
    permission_classes = [IsAuthenticated, IsAuthorOrReadOnly]
    http_method_names = ['patch', 'delete', 'options']

    def partial_update(self, request, *args, **kwargs):
        comment = self.get_object()
        serializer = self.get_serializer(comment, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(ReplySerializer(comment, context=self.get_serializer_context()).data)

    def perform_destroy(self, comment):
        if comment.parent_id is None and comment.replies.exists():
            comment.is_deleted = True
            comment.content = ''
            comment.save(update_fields=['is_deleted', 'content', 'updated_at'])
            return
        parent = comment.parent
        comment.delete()
        if parent and parent.is_deleted and not parent.replies.exists():
            parent.delete()
