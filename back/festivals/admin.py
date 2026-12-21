from django.contrib import admin

from .models import Festival, Tag


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'region', 'start_date', 'end_date')
    list_filter = ('region', 'tags')
    search_fields = ('title', 'address')
    filter_horizontal = ('tags',)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
