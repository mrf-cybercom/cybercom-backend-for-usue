from django.contrib import admin
from django.db import models
from unfold.admin import ModelAdmin
from unfold.contrib.forms.widgets import WysiwygWidget
from .models import Game, LegalDocument

# Регистрируем игру в админке, чтобы иметь возможность редактировать
@admin.register(Game)
class GameAdmin(ModelAdmin):
    list_display = ('name', 'icon', 'slug')
    search_fields = ('name',)
    # Эта опция автоматически заполняет поле slug на основе поля name при создании
    prepopulated_fields = {'slug': ('name',)}

@admin.register(LegalDocument)
class LegalDocumentAdmin(ModelAdmin):
    list_display = ('title', 'slug', 'last_updated', 'is_active')
    # Делаем slug и title неизменяемыми после создания
    readonly_fields = ('last_updated',)

    formfield_overrides = {
        models.TextField: {
            "widget": WysiwygWidget,
        }
    }

    def get_readonly_fields(self, request, obj=None):
        # Если объект уже создан, запрещаем менять слаг
        if obj:
            return ('slug',) + self.readonly_fields
        return self.readonly_fields