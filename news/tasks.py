import requests
from celery import shared_task
from django.conf import settings
from .models import News

def format_news_embed(news):
    """
    Формирует красивое вложение (embed) для новости в Discord.
    """
    # Если summary не заполнено, берем первые 300 символов из content
    description = news.summary
    if not description:
        description = (news.content[:300] + '...') if len(news.content) > 300 else news.content

    # Добавляем призыв к действию в конец описания
    description += "\n\n[**Читать далее на сайте...**]"

    # URL на фронтенде для детальной страницы новости
    frontend_url = settings.FRONTEND_URL
    news_url = f"{frontend_url}/news/{news.slug}"

    embed = {
        "title": f"📰 {news.title}",
        "url": news_url,
        "description": description,
        "color": 0x7289DA,
        "author": {
            "name": news.author.nickname if news.author else "CYBERCOM",
        },
        "footer": {
            "text": f"Категория: {news.category.name if news.category else 'CYBERCOM News'}"
        },
        "timestamp": news.published_at.isoformat() if news.published_at else None
    }

    # Если есть превью изображение, добавляем его в embed
    if news.preview_image:
        embed["image"] = {"url": settings.SITE_URL + news.preview_image.url}

    return embed

@shared_task
def send_news_webhook(news_id):
    """
    Фоновая задача для отправки уведомления о новости в Discord.
    """
    try:
        news = News.objects.select_related('author', 'category').get(id=news_id)
    except News.DoesNotExist:
        return
    
    # Отправляем вебхук, только если новость опубликована
    if news.status != News.StatusChoices.PUBLISHED:
        print(f"Новость ID {news_id} не опубликована, вебхук не отправлен.")
        return
    
    webhook_url = settings.DISCORD_WEBHOOK_URL
    if not webhook_url:
        print("DISCORD_WEBHOOK_URL не настроен.")
        return

    embed = format_news_embed(news)

    payload = {
        "content": f"🆕 Новая новость: **{news.title}**",
        "embeds": [embed],
        "username": "CYBERCOM",
    }

    try:
        response = requests.post(webhook_url, json=payload)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Ошибка при отправке вебхука в Discord: {e}")