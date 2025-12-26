from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import News
from .tasks import send_news_webhook

@receiver(post_save, sender=News)
def news_saved_handler(sender, instance, created, **kwargs):
    """
    Вызывается после сохранения объекта News.
    """
    if created and instance.status == News.StatusChoices.PUBLISHED:
        send_news_webhook.delay(instance.id)
        return
    
    # Если новость была обновлена
    if not created:
        # Проверяем, изменилось ли поле статуса
        dirty_fields = instance.get_dirty_fields()
        # Вебхук отправляем только если статус изменился на "Опубликовано"
        if 'status' in dirty_fields and instance.status == News.StatusChoices.PUBLISHED:
            send_news_webhook.delay(instance.id)
            