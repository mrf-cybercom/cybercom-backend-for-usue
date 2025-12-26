from django.db import models
from django.contrib.auth.models import AbstractUser
from .managers import UserManager
from common.models import Game
from django.conf import settings
from django.core.exceptions import ValidationError


class User(AbstractUser):
    """Модель пользователя"""
    
    class RoleChoices(models.TextChoices):
        USER = 'USER', 'Пользователь'
        MODERATOR = 'MOD', 'Модератор'
        ADMIN = 'ADMIN', 'Администратор'

    username = None
    email = models.EmailField('Email', unique=True)

    nickname = models.CharField(max_length=50, unique=True)
    fullName = models.CharField("ФИО" ,max_length=200)
    studyGroup = models.CharField(max_length=50, verbose_name="Учебная группа")
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    steam_profile = models.URLField(max_length=200, blank=True)
    telegram_username = models.CharField(
        max_length=33,
        blank=True,
        verbose_name="Telegram Username",
        help_text="Ваш @профиль в Telegram. Необходим для участия в турнирах в составе сборных команд."
    )
    role = models.CharField(max_length=5, choices=RoleChoices.choices, default=RoleChoices.USER)

    USERNAME_FIELD = 'nickname'
    REQUIRED_FIELDS = ['email', 'fullName', 'studyGroup']

    objects = UserManager()

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return self.nickname
    

class PlayerSkill(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='skills')
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name='player_skills')

    skill_level_text = models.CharField(max_length=100, blank=True, verbose_name="Уровень игры (текст)")
    skill_level_numeric = models.IntegerField(null=True, blank=True, verbose_name="Уровень игры (число)")

    class Meta:
        unique_together = ('user', 'game') # Один пользователь - один ранг на игру
        verbose_name = "Навык игрока"
        verbose_name_plural = "Навыки игроков"

    def __str__(self):
        value = self.skill_level_text or self.skill_level_numeric
        return f"{self.user.nickname} - {self.game.name}: {value}"
    
    def clean(self):
        # Валидация: убеждаемся, что заполнено только одно, правильное поле
        if self.game.skill_type == Game.SkillType.TEXT and self.skill_level_numeric is not None:
            raise ValidationError("Для этой игры нужно указать текстовый ранг, а не число.")
        if self.game.skill_type == Game.SkillType.INTEGER and self.skill_level_text:
            raise ValidationError("Для этой игры нужно указать число (MMR), а не текстовый ранг.")