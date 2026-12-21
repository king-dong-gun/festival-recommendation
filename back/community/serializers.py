from rest_framework import serializers

from festivals.models import Festival

from .models import Comment, Post, PostImage

MAX_IMAGES = 5
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5MB
MAX_CONTENT = 5000
MAX_COMMENT = 1000
DELETED_COMMENT = '삭제된 댓글입니다.'


class AuthorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nickname = serializers.CharField()
    profile_image = serializers.ImageField()


class FestivalCardSerializer(serializers.ModelSerializer):
    """후기에 붙는 축제 카드 (DB 의 축제 사진·기간)."""

    class Meta:
        model = Festival
        fields = ('id', 'title', 'region', 'address', 'start_date', 'end_date', 'image_url')


class PostImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostImage
        fields = ('id', 'image')


class PostListSerializer(serializers.ModelSerializer):
    """목록용: 본문 일부, 대표 사진, 좋아요·댓글 수 (수는 view 의 annotate 값)."""

    author = AuthorSerializer(read_only=True)
    festival = FestivalCardSerializer(read_only=True)
    excerpt = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()
    image_count = serializers.SerializerMethodField()
    like_count = serializers.IntegerField(read_only=True)
    comment_count = serializers.IntegerField(read_only=True)
    is_liked = serializers.BooleanField(read_only=True)

    class Meta:
        model = Post
        fields = (
            'id', 'category', 'title', 'excerpt', 'author', 'festival', 'thumbnail', 'image_count',
            'like_count', 'comment_count', 'is_liked', 'created_at',
        )

    def get_excerpt(self, post):
        text = ' '.join(post.content.split())
        return text if len(text) <= 100 else text[:100] + '…'

    def get_thumbnail(self, post):
        images = post.images.all()  # prefetch 된 목록 사용
        if not images:
            return None
        return PostImageSerializer(images[0], context=self.context).data['image']

    def get_image_count(self, post):
        return len(post.images.all())


class PostDetailSerializer(PostListSerializer):
    images = PostImageSerializer(many=True, read_only=True)
    is_mine = serializers.SerializerMethodField()

    class Meta(PostListSerializer.Meta):
        fields = (
            'id', 'category', 'title', 'content', 'author', 'festival', 'images',
            'like_count', 'comment_count', 'is_liked', 'is_mine', 'created_at', 'updated_at',
        )

    def get_is_mine(self, post):
        user = self.context['request'].user
        return user.is_authenticated and post.author_id == user.id


class PostWriteSerializer(serializers.ModelSerializer):
    """작성(POST)·수정(PATCH). 사진은 multipart 의 images 로 여러 장, 지울 사진은 delete_image_ids."""

    festival = serializers.PrimaryKeyRelatedField(
        queryset=Festival.objects.all(), required=False, allow_null=True)
    images = serializers.ListField(
        child=serializers.ImageField(), required=False, write_only=True, max_length=MAX_IMAGES)
    delete_image_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False, write_only=True)

    class Meta:
        model = Post
        fields = ('category', 'festival', 'title', 'content', 'images', 'delete_image_ids')

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('제목을 입력해 주세요.')
        return value

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError('내용을 입력해 주세요.')
        if len(value) > MAX_CONTENT:
            raise serializers.ValidationError(f'내용은 {MAX_CONTENT}자까지 쓸 수 있습니다.')
        return value

    def validate_images(self, images):
        for image in images:
            if image.size > MAX_IMAGE_SIZE:
                raise serializers.ValidationError(f'사진은 한 장에 {MAX_IMAGE_SIZE // (1024 * 1024)}MB까지 올릴 수 있습니다.')
        return images

    def validate(self, attrs):
        post = self.instance
        category = attrs.get('category', post.category if post else None)
        festival = attrs['festival'] if 'festival' in attrs else (post.festival if post else None)
        if category == Post.REVIEW and festival is None:
            raise serializers.ValidationError({'festival': '축제 후기는 축제를 선택해 주세요.'})
        if category == Post.FREE and festival is not None:
            raise serializers.ValidationError({'festival': '자유글에는 축제를 연결할 수 없습니다.'})

        # 사진 수: (기존 - 지울 것) + 새로 올릴 것 ≤ 5
        existing = set(post.images.values_list('id', flat=True)) if post else set()
        delete_ids = set(attrs.get('delete_image_ids', []))
        unknown = delete_ids - existing
        if unknown:
            raise serializers.ValidationError({'delete_image_ids': '이 글의 사진이 아닙니다.'})
        if len(existing - delete_ids) + len(attrs.get('images', [])) > MAX_IMAGES:
            raise serializers.ValidationError({'images': f'사진은 한 글에 최대 {MAX_IMAGES}장까지 올릴 수 있습니다.'})
        return attrs

    def create(self, validated_data):
        images = validated_data.pop('images', [])
        validated_data.pop('delete_image_ids', None)
        post = Post.objects.create(**validated_data)
        for i, image in enumerate(images, start=1):
            PostImage.objects.create(post=post, image=image, order=i)
        return post

    def update(self, post, validated_data):
        images = validated_data.pop('images', [])
        delete_ids = validated_data.pop('delete_image_ids', [])
        for image in post.images.filter(id__in=delete_ids):
            image.image.delete(save=False)  # 파일도 지움
            image.delete()
        post = super().update(post, validated_data)
        last = post.images.order_by('-order').values_list('order', flat=True).first() or 0
        for i, image in enumerate(images, start=last + 1):
            PostImage.objects.create(post=post, image=image, order=i)
        return post


class ReplySerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    content = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = ('id', 'parent', 'author', 'content', 'is_deleted', 'is_mine', 'created_at', 'updated_at')

    def get_author(self, comment):
        if comment.is_deleted:
            return None
        return AuthorSerializer(comment.author, context=self.context).data

    def get_content(self, comment):
        return DELETED_COMMENT if comment.is_deleted else comment.content

    def get_is_mine(self, comment):
        user = self.context['request'].user
        return not comment.is_deleted and user.is_authenticated and comment.author_id == user.id


class CommentSerializer(ReplySerializer):
    """댓글 + 그 아래 대댓글 목록."""

    replies = ReplySerializer(many=True, read_only=True)

    class Meta(ReplySerializer.Meta):
        fields = ReplySerializer.Meta.fields + ('replies',)


class CommentWriteSerializer(serializers.ModelSerializer):
    """댓글 작성(parent 를 주면 대댓글)·수정. 대댓글에 답하면 같은 댓글 아래로 붙인다."""

    parent = serializers.PrimaryKeyRelatedField(
        queryset=Comment.objects.all(), required=False, allow_null=True)

    class Meta:
        model = Comment
        fields = ('content', 'parent')

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError('댓글 내용을 입력해 주세요.')
        if len(value) > MAX_COMMENT:
            raise serializers.ValidationError(f'댓글은 {MAX_COMMENT}자까지 쓸 수 있습니다.')
        return value

    def validate_parent(self, parent):
        if parent is None:
            return None
        if self.instance is not None:
            raise serializers.ValidationError('댓글 위치는 바꿀 수 없습니다.')
        if parent.post_id != self.context['post'].id:
            raise serializers.ValidationError('이 글의 댓글이 아닙니다.')
        if parent.parent_id:
            parent = parent.parent  # 대댓글은 한 단계까지
        if parent.is_deleted:
            raise serializers.ValidationError('삭제된 댓글에는 답글을 달 수 없습니다.')
        return parent
