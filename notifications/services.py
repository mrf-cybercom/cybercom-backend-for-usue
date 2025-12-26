from .models import Notification
from django.contrib.contenttypes.models import ContentType

def create_notification(recipient, message, notification_type, content_object):
    """
    Сервисная функция для создания уведомлений.
    """
    Notification.objects.create(
        recipient=recipient,
        message=message,
        type=notification_type,
        content_object=content_object,
    )