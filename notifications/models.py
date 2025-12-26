from django.db import models
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType

class Notification(models.Model):
    class NotificationType(models.TextChoices):
        TEAM_INVITE = 'TEAM_INVITE', 'Приглашение в команду'
        TOURNAMENT_REMINDER = 'TOURNAMENT_REMINDER', 'Напоминание о турнире'
        MATCH_START = 'MATCH_START', 'Начало матча'
        ADMIN_NOTIFICATION = 'ADMIN_NOTIFICATION', 'Администраторское уведомление'

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications", verbose_name="Получатель")
    type = models.CharField(max_length=20, choices=NotificationType.choices, verbose_name="Тип уведомления")
    
    # Поля для хранения связанного объекта (например, команды, турнира, матча)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')

    message = models.CharField(max_length=255, verbose_name="Сообщение")
    is_read = models.BooleanField(default=False, verbose_name="Прочитано")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'

    def __str__(self):
        return f'Уведомления для {self.recipient.nickname}: {self.message}'
    