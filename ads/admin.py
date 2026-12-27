from django.contrib import admin
from .models import Category

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("icon", "name", "name_ru", "name_en", "parent", "position", "slug")
    list_display_links = ("name",)
    list_editable = ("position",)
    list_filter = ("parent",)
    prepopulated_fields = {"slug": ("name",)}

# Register your models here.
from .models import Ad, Photo

class PhotoInline(admin.TabularInline):
    model = Photo

@admin.register(Ad)
class AdAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "price", "currency", "created")
    inlines = [PhotoInline]

from .models import Report

@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("ad", "user", "created")