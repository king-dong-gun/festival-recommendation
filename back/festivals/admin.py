from django.contrib import admin

from .models import Festival


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'region', 'start_date', 'end_date')
    list_filter = ('region',)
    search_fields = ('title', 'address')
