from django.contrib import admin
from .models import Category, MenuItem, OptionGroup, Option


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "display_order", "is_active")
    list_editable = ("display_order", "is_active")


class OptionGroupInline(admin.StackedInline):
    model = OptionGroup
    extra = 0
    show_change_link = True


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "base_price", "is_active", "is_available")
    list_editable = ("is_active", "is_available")
    list_filter = ("category", "is_active", "is_available")
    search_fields = ("name",)
    inlines = [OptionGroupInline]


class OptionInline(admin.TabularInline):
    model = Option
    extra = 1


@admin.register(OptionGroup)
class OptionGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "item", "is_required", "max_choices")
    inlines = [OptionInline]