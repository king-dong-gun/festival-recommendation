from django.contrib import admin

from .models import Bookmark, Festival, Tag


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'region', 'start_date', 'end_date')
    list_filter = ('region', 'tags')
    search_fields = ('title', 'address')
    filter_horizontal = ('tags',)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'festival', 'created_at')
    raw_id_fields = ('user', 'festival')
