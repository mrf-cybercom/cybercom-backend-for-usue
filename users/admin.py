from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, PlayerSkill
from .forms import UserChangeForm, UserCreationForm

class PlayerSkillInline(TabularInline):
    model = PlayerSkill
    extra = 1 # По умолчанию показывать одно пустое поле для добавления нового навыка
    
    # Поля, которые будут отображаться в строке
    fields = ('game', 'skill_level_text', 'skill_level_numeric')
    
    # Используем поиск по названию игры, чтобы было удобно выбирать
    autocomplete_fields = ('game',)

@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    """
    Кастомизированная админка для нашей модели User.
    """
    form = UserChangeForm  # Форма для редактирования пользователя
    add_form = UserCreationForm  # Форма для создания нового пользователя

    # Поля, которые будут отображаться в списке пользователей
    list_display = ('email', 'nickname', 'fullName', 'is_staff', 'is_active')
    # Поля, по которым можно будет искать
    search_fields = ('email', 'nickname')
    # Поля, по которым можно будет фильтровать
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'groups')
    list_filter_submit = True

    inlines =[
        PlayerSkillInline,
    ]

    # Указываем, какие поля будут использоваться в форме редактирования
    # Мы убираем 'username' и используем наши кастомные поля
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Персональные данные', {'fields': ('nickname', 'fullName', 'avatar', 'steam_profile', 'telegram_username')}),
        ('Права', {'fields': ('is_active', 'is_staff', 'is_superuser', 'role', 'groups', 'user_permissions')}),
        ('Важные даты', {'fields': ('last_login', 'date_joined')}),
    )
    # Поля, которые отображаются при создании пользователя
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'nickname', 'password', 'password2'), # Для формы создания добавим поле подтверждения пароля
        }),
    )
    ordering = ('email',)

    # Поля, которые доступны только для чтения на странице редактирования
    readonly_fields = ("last_login", "date_joined")

    def get_form(self, request, obj=None, **kwargs):
        """
        Использует add_form для создания и form для редактирования.
        """
        defaults = {}
        if obj is None:
            defaults["form"] = self.add_form
        defaults.update(kwargs)
        return super().get_form(request, obj, **defaults)
    
    def get_fieldsets(self, request, obj=None):
        """
        Использует add_fieldsets для создания и fieldsets для редактирования.
        """
        if not obj:
            return self.add_fieldsets
        return super().get_fieldsets(request, obj)