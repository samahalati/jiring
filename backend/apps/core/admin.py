from django.contrib import admin

from .models import OutboxMessage


@admin.register(OutboxMessage)
class OutboxMessageAdmin(admin.ModelAdmin[OutboxMessage]):
    list_display = ("event_type", "created_at", "processed_at", "attempts")
    list_filter = ("event_type",)
