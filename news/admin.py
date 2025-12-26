from django.contrib import admin
from unfold.admin import ModelAdmin
from django.db import models
from .models import News, NewsCategory
from unfold.contrib.forms.widgets import WysiwygWidget

@admin.register(NewsCategory)
class NewsCategoryAdmin(ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)

@admin.register(News)
class NewsAdmin(ModelAdmin):
    list_display = ('title', 'is_featured', 'category', 'author', 'status', 'published_at', 'created_at')
    prepopulated_fields = {'slug': ('title',)}
    search_fields = ('title', 'content')
    list_filter = ('is_featured','status', 'category','author')
    fields = ('title', 'slug', 'is_featured', 'category', 'content', 'author', 'status', 'published_at', 'preview_image')

    formfield_overrides = {
        models.TextField: {
            "widget": WysiwygWidget,
        }
    }

    def save_model(self, request, obj, form, change):
        if not obj.author_id:
            obj.author = request.user
        super().save_model(request, obj, form, change)