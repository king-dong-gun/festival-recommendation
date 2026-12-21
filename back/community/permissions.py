from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAuthorOrReadOnly(BasePermission):
    """조회는 누구나, 수정·삭제는 작성자만."""

    message = '작성자만 수정하거나 삭제할 수 있습니다.'

    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or obj.author_id == request.user.id
