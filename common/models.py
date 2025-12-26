from django.db import models
from django.utils import timezone

# Модель игры с полями имя, иконка и URL-slug
class Game(models.Model):
    class SkillType(models.TextChoices):
        TEXT = 'TEXT', 'Текст (Ранги)'
        INTEGER = 'INTEGER', 'Число (MMR, PTS)'

    skill_type = models.CharField(
        max_length=10,
        choices=SkillType.choices,
        default=SkillType.TEXT,
        verbose_name="Тип измерения навыка"
    )
    skill_label = models.CharField(
        max_length=50,
        default="Ранг",
        verbose_name="Название навыка (Ранг, MMR, PTS)"
    )
    name = models.CharField(max_length=100, unique=True, verbose_name="Игра")
    icon = models.ImageField(upload_to='game_icons/', null=True, blank=True, verbose_name='Иконка игры')
    slug = models.SlugField(max_length=100, unique=True, help_text='Ссылочное имя')

    class Meta:
        ordering = ('name',)
        verbose_name = 'Игра'
        verbose_name_plural = 'Игры'

    def __str__(self):
        return self.name

    
class LegalDocument(models.Model):
    class DocumentType(models.TextChoices):
        TERMS_OF_SERVICE = 'TOS', 'Пользовательское соглашение (Terms of Service)'
        PRIVACY_POLICY = 'PRIVACY', 'Политика конфиденциальности'
        PD_CONSENT = 'PD_CONSENT', 'Согласие на обработку персональных данных'
        PD_DISTRIBUTION_CONSENT = 'PD_DIST_CONSENT', 'Согласие на распространение персональных данных'

    slug = models.SlugField(
        max_length=50,
        primary_key=True, # Используем слаг как первичный ключ для удобства
        choices=DocumentType.choices,
        verbose_name="Тип документа (слаг)"
    )
    title = models.CharField(max_length=200, verbose_name='Заголовок документа')
    content = content = models.TextField(verbose_name="Содержание документа (HTML поддерживается)")
    last_updated = models.DateTimeField(default=timezone.now, verbose_name="Последнее обновление")
    is_active = models.BooleanField(default=True, verbose_name="Активен")

    class Meta:
        verbose_name = 'Юридический документ'
        verbose_name_plural = "Юридические документы"

    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        # Автоматически обновляем дату при каждом сохранении
        self.last_updated = timezone.now()
        super().save(*args, **kwargs)