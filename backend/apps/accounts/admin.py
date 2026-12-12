from django.contrib import admin

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin[User]):
    list_display = ("phone", "display_name", "is_staff", "created_at")
    search_fields = ("phone", "display_name")
