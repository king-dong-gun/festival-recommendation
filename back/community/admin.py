from django.contrib import admin

from .models import Comment, Post, PostImage


class PostImageInline(admin.TabularInline):
    model = PostImage
    extra = 0


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('id', 'category', 'title', 'author', 'festival', 'created_at')
    list_filter = ('category',)
    search_fields = ('title', 'content')
    raw_id_fields = ('festival',)
    inlines = [PostImageInline]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('id', 'post', 'author', 'parent', 'is_deleted', 'created_at')
    list_filter = ('is_deleted',)
