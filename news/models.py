from django.db import models
from django.conf import settings
from django.utils.text import slugify
from dirtyfields import DirtyFieldsMixin

class NewsCategory(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name='Название категории')
    slug = models.SlugField(max_length=100, unique=True, blank=True, verbose_name='URL Slug')

    class Meta:
        ordering = ['name']
        verbose_name = 'Категория новостей'
        verbose_name_plural = 'Категории новостей'

    def __str__(self):
        return self.name
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

class News(DirtyFieldsMixin, models.Model):
    class StatusChoices(models.TextChoices):
        DRAFT = 'draft', 'Черновик'
        PUBLISHED = 'published', 'Опубликовано'
        ARCHIVED = 'archived', 'Архивировано'

    title = models.CharField(max_length=255, verbose_name='Заголовок')
    slug = models.SlugField(max_length=255, unique=True, blank=True, verbose_name='URL Slug')
    content = models.TextField(verbose_name='Содержание')
    summary = models.TextField(
        max_length=500,
        blank=True,
        verbose_name='Краткое содержание новости',
        help_text='Краткое содержание новости для анонсов, например, в Discord. Если не заполнено, будет использовано начало основного текста.'
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        related_name='news_articles',
        verbose_name='Автор'
    )

    status = models.CharField(max_length=10, choices=StatusChoices.choices, default=StatusChoices.DRAFT, verbose_name='Статус')
    category = models.ForeignKey(
        NewsCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='news',
        verbose_name='Категория'
    )
    is_featured = models.BooleanField(default=False, verbose_name='Рекомендованная новость', help_text='Закреплённые новости отображаются в верхней части списка.')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    published_at = models.DateTimeField(null=True, blank=True, verbose_name='Дата публикации')

    preview_image = models.ImageField(upload_to='news/previews/', null=True, blank=True, verbose_name='Изображение для превью')

    class Meta:
        ordering = ['-published_at']
        verbose_name = 'Новость'
        verbose_name_plural = 'Новости'

    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        if self.status == self.StatusChoices.PUBLISHED and not self.published_at:
            from django.utils import timezone
            self.published_at = timezone.now()
        super().save(*args, **kwargs)