from django.contrib import admin
from .models import Stage


@admin.register(Stage)
class StageAdmin(admin.ModelAdmin):
    list_display = ('name', 'title', 'admin', 'members_count', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'title', 'description', 'admin__username')
    readonly_fields = ('created_at', 'updated_at', 'members_count')
    raw_id_fields = ('admin',)
    list_editable = ('is_active',)
    ordering = ['-created_at']
