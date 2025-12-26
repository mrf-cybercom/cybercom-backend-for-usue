import sys
from django.dispatch import receiver
from django.template.loader import render_to_string
from django.core.mail import send_mail
from django.conf import settings
from django_rest_passwordreset.signals import reset_password_token_created
from .tasks import send_reset_email_task

@receiver(reset_password_token_created)
def password_reset_token_created(sender, instance, reset_password_token, *args, **kwargs):
    """
    Отправляет письмо с токеном для сброса пароля.
    """
    print("--- SIGNAL STARTED ---", file=sys.stderr)

    try:
        site_url = getattr(settings, 'SITE_URL', 'http://localhost:3000')
        reset_password_url = f"{site_url}/reset-password.html?token={reset_password_token.key}"
        print(f"URL generated: {reset_password_url}", file=sys.stderr)

        email_plaintext_message = f"""
        Здравствуйте!

        Вы (или кто-то от вашего имени) запросили сброс пароля для аккаунта на CYBERCOM.

        Для смены пароля перейдите по ссылке:
        {reset_password_url}

        Если вы не запрашивали сброс пароля, просто проигнорируйте это письмо.
        """
    
        print("Attempting to send email...", file=sys.stderr)

        send_reset_email_task.delay(
            "Сброс пароля",
            email_plaintext_message,
            [reset_password_token.user.email]
        )
        print("--- EMAIL SENT SUCCESSFULLY ---", file=sys.stderr)

    except Exception as e:
        print(f"!!! ERROR IN SIGNAL: {e}", file=sys.stderr)
        # Не подавляем ошибку, чтобы Django упал с 500, а не 502 (если повезет)
        raise e