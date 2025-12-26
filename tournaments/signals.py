from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Tournament, Match, TeamInvitation
from .tasks import send_tournament_webhook
from notifications.services import create_notification
from notifications.models import Notification

@receiver(post_save, sender=Tournament)
def tournament_saved_handler(sender, instance, created, **kwargs):
    """
    Вызывается после сохранения объекта Tournament.
    Определяет, что изменилось, и передает в фоновую задачу.
    """
    if created:
        event_type = 'created'
        changed_fields = None
    else:
        dirty_fields = instance.get_dirty_fields()
        if not dirty_fields:
            return  # Нет изменений, не нужно ничего делать
        
        event_type = 'updated'
        changed_fields = list(dirty_fields.keys())

    send_tournament_webhook.delay(instance.id, event_type, changed_fields)

@receiver(post_save, sender=Match)
def match_saved_handler(sender, instance, created, **kwargs):
    """
    Вызывается после сохранения матча.
    Если это был финальный матч и определен победитель,
    завершает турнир.
    """
    # Нас интересует только завершенный финальный матч с победителем
    if instance.is_final and instance.status == Match.StatusChoices.COMPLETED:
        if instance.winner_team or instance.winner_user:
            tournament = instance.tournament
            # Проверяем, чтобы не запускать лишние сохранения
            if tournament.status != Tournament.StatusChoices.COMPLETED:
                tournament.status = Tournament.StatusChoices.COMPLETED
                tournament.save() # .save() здесь вызовет сигнал для вебхука

@receiver(post_save, sender=TeamInvitation)
def team_invitation_created_handler(sender, instance, created, **kwargs):
    """
    Отправляет уведомление пользователю при создании приглашения в команду.
    """
    if created:
        create_notification(
            recipient=instance.invitee,
            message=f"Вас приглашают в команду '{instance.team.name}'",
            notification_type=Notification.NotificationType.TEAM_INVITE,
            content_object=instance
        )