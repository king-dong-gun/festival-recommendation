from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('id', 'username', 'nickname', 'email', 'preferred_regions', 'date_joined')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('서비스 정보', {'fields': (
            'name', 'nickname', 'preferred_regions', 'preferred_tags', 'profile_image',
            'terms_agreed_at', 'privacy_agreed_at',
        )}),
    )
    filter_horizontal = BaseUserAdmin.filter_horizontal + ('preferred_tags',)
