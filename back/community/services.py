from django.db.models import Exists, OuterRef

from .models import Comment, Post


def delete_post(post):
    """게시글과 첨부 사진 파일을 함께 지운다."""
    for image in post.images.all():
        image.image.delete(save=False)
    post.delete()


def delete_comment(comment):
    """대댓글이 달린 댓글은 "삭제된 댓글"로 남기고, 나머지는 지운다.

    대댓글을 지워서 "삭제된 댓글" 아래에 남은 대댓글이 없어지면 그 댓글도 지운다.
    """
    if comment.parent_id is None and comment.replies.exists():
        comment.is_deleted = True
        comment.content = ''
        comment.save(update_fields=['is_deleted', 'content', 'updated_at'])
        return
    parent = comment.parent
    comment.delete()
    if parent and parent.is_deleted and not parent.replies.exists():
        parent.delete()


def remove_user_content(user):
    """회원 탈퇴 전 정리: 내 게시글(사진 파일 포함)과 댓글을 지운다.

    다른 회원의 대댓글이 달린 내 댓글은 대화가 끊기지 않도록 "삭제된 댓글"로 남긴다.
    (탈퇴 후 그 댓글의 author 는 NULL 이 된다)
    """
    for post in Post.objects.filter(author=user).prefetch_related('images'):
        delete_post(post)

    others_reply = Comment.objects.filter(parent=OuterRef('pk')).exclude(author=user)
    mine = Comment.objects.filter(author=user).annotate(has_others_reply=Exists(others_reply))
    keep = mine.filter(parent__isnull=True, has_others_reply=True)

    # 내 대댓글이 빠지면 비어 버릴 수 있는 부모 댓글
    parent_ids = list(mine.filter(parent__isnull=False).values_list('parent_id', flat=True))

    keep_ids = list(keep.values_list('id', flat=True))
    Comment.objects.filter(id__in=keep_ids).update(is_deleted=True, content='')
    Comment.objects.filter(author=user).exclude(id__in=keep_ids).delete()

    # 대댓글이 하나도 남지 않은 "삭제된 댓글" 정리
    Comment.objects.filter(id__in=parent_ids, is_deleted=True, replies__isnull=True).delete()
