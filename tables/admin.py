from django.contrib import admin

from .models import Table, TableSession


@admin.register(Table)
class TableAdmin(admin.ModelAdmin):
    list_display = ("label", "is_active")
    list_editable = ("is_active",)
    actions = ["regenerate_tokens"]

    @admin.action(description="Regenerate QR token (old printed QR stops working)")
    def regenerate_tokens(self, request, queryset):
        for table in queryset:
            table.regenerate_token()


@admin.register(TableSession)
class TableSessionAdmin(admin.ModelAdmin):
    list_display = ("table", "status", "opened_at", "closed_at")
    list_filter = ("status", "table")
    actions = ["close_sessions"]

    @admin.action(description="Close selected sessions")
    def close_sessions(self, request, queryset):
        for session in queryset.exclude(status="closed"):
            session.close()