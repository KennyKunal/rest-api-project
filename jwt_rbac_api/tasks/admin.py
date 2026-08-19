from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "assigned_to", "created_by", "created_at")
    list_filter = ("status",)
    search_fields = ("title", "assigned_to__username", "created_by__username")
