from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes, throttle_classes

from django.utils.html import format_html
from django.urls import reverse
from django.views.decorators.cache import cache_page
from django.utils.decorators import method_decorator
from django.db import connection
from django.core.cache import cache # Используем Redis через Django Cache
from django.conf import settings

import requests

from users.models import User
from tournaments.models import Tournament
from news.models import News

from tournaments.serializers import TournamentListSerializer
from news.serializers import NewsListSerializer as NewsHomepageSerializer



class HomepageView(APIView):
    """
    Агрегированный эндпоинт для главной страницы.
    Показывает 3 турнира и 4 последних новости, а также статистику сайта.
    """
    permission_classes = [permissions.AllowAny]

    @method_decorator(cache_page(60*5))
    def get(self, request, *args, **kwargs):
        # Получаем 4 последние опубликованные новости
        latest_news = News.objects.filter(
            status = News.StatusChoices.PUBLISHED).order_by('-published_at').select_related('author', 'category')[:4]
        
        # Собираем статистику
        site_stats = {
            "tournaments_conducted": Tournament.objects.filter(
                status=Tournament.StatusChoices.FINISHED).count(),
            "active_users": User.objects.filter(is_active=True).count(),
        }

        # Сначала получаем 3 ближайших турнира с открытой регистрацией
        active_tournaments_qs = Tournament.objects.filter(
            status=Tournament.StatusChoices.REGISTRATION
        ).order_by('registration_deadline').select_related('game')[:3]

        active_tournaments_count = active_tournaments_qs.count()
        tournaments_to_display = active_tournaments_qs

        # Если активных турниров меньше 3, добираем из ближайших прошедших
        if active_tournaments_count < 3:
            needed = 3 - active_tournaments_count

            # Находим ID активных турниров, чтобы не показать их снова
            active_ids = active_tournaments_qs.values_list('id', flat=True)

            # Ищем нужное количество завершенных турниров, исключая уже выбранные
            recent_tournaments_qs = Tournament.objects.filter(
                status=Tournament.StatusChoices.FINISHED
            ).exclude(id__in=active_ids).order_by('-start_date').select_related('game')[:needed]

            # Объединяем кверисеты
            tournaments_to_display = list(active_tournaments_qs) + list(recent_tournaments_qs)

        # Сериализуем итоговый список турниров
        tournaments_serializer = TournamentListSerializer(tournaments_to_display, many=True, context={"request": request})

        # Сериализуем данные
        news_serializer = NewsHomepageSerializer(
            latest_news, many=True, context={"request": request}
        )

        # Собираем финальный ответ
        data = {
            "showcase_tournaments": tournaments_serializer.data,
            "latest_news": news_serializer.data,
            "site_stats": site_stats,
        }

        return Response(data)

def dashboard_callback(request, context):
    """
    Эта функция вызывается Unfold для добавления переменных в контекст дашборда.
    """
    # Собираем всю необходимую статистику
    stats = {
        "total_users": User.objects.count(),
        "active_tournaments": Tournament.objects.filter(
            status=Tournament.StatusChoices.REGISTRATION
        ).count(),
        "completed_tournaments": Tournament.objects.filter(
            status=Tournament.StatusChoices.FINISHED
        ).count(),
        # Можно добавить еще, например, последние регистрации
        "latest_users": User.objects.order_by("-date_joined")[:5],
    }

    latest_users_queryset = User.objects.order_by("-date_joined")[:10]

    latest_users_table = {
        "headers": ["Никнейм", "Email", "Дата регистрации"],
        "rows": []
    }

    for user in latest_users_queryset:
        # Генерируем URL для страницы редактирования пользователя
        user.url = reverse("admin:users_user_change", args=[user.id])

        # Создаем HTML-ссылку. format_html защищает от XSS-атак.
        nickname_link = format_html('<a href="{}" class="hover:text-primary-500">{}</a>', user.url, user.nickname)

        # Добавляем строку в список
        latest_users_table["rows"].append([
            nickname_link,
            user.email,
            user.date_joined.strftime("%d.%m.%Y %H:%M") # Форматируем дату
        ])

    # Обновляем контекст, который будет передан в шаблон
    context.update({
        "stats": stats,
        "latest_users": latest_users_table,
    })

    return context


@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([]) # Отключаем ограничения частоты
def health_check(request):
    health_status = {
        "status": "ok",
        "database": "unknown",
        "cache": "unknown"
    }
    status_code = 200

    # 1. Проверка Базы Данных
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1") # Самый быстрый запрос
            row = cursor.fetchone()
            if row and row[0] == 1:
                health_status["database"] = "ok"
            else:
                health_status["database"] = "error"
                status_code = 503
    except Exception as e:
        health_status["database"] = f"error: {str(e)}"
        status_code = 503

    # 2. Проверка Кэша (Redis)
    try:
        # Пытаемся записать и прочитать значение
        cache.set('health_check_key', 'test_value', 5)
        if cache.get('health_check_key') == 'test_value':
            health_status["cache"] = "ok"
        else:
            health_status["cache"] = "error"
            # Можно не ронять статус из-за кэша, зависит от критичности
            # status_code = 503 
    except Exception as e:
        health_status["cache"] = f"error: {str(e)}"
        # status_code = 503

    # 3. Общий статус
    if status_code != 200:
        health_status["status"] = "error"

    return Response(health_status, status=status_code)


class TelegramWebhookView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        secret_key = request.query_params.get('key')

        if secret_key != settings.TELEGRAM_BOT_TOKEN:
            return Response({"status": "forbidden"}, status=403)

        # 1. Получаем данные
        data = request.data
        message = data.get('message', {})
        chat_id = message.get('chat', {}).get('id')
        text = message.get('text', '')

        # 2. Проверка безопасности (чтобы ботом не пользовались чужие)
        # Сравниваем chat_id с нашим админским
        if str(chat_id) != settings.TELEGRAM_ADMIN_CHAT_ID:
             return Response({"status": "ignored"})
        
        # 3. Обработка команды /status
        if text == '/status':
            # Вызываем нашу функцию проверки здоровья (прямо здесь, синхронно)
            # Можно переиспользовать логику health_check, но проще вызвать функцию
            health_data = self._get_health_data()
            
            response_text = (
                f"🖥 <b>Системный статус</b>\n\n"
                f"Django: ✅ OK\n"
                f"DB: {self._format_status(health_data['database'])}\n"
                f"Cache: {self._format_status(health_data['cache'])}\n"
            )
            self._send_telegram(chat_id, response_text)

        return Response({"status": "ok"})
    
    def _format_status(self, status):
        return "✅ OK" if status == "ok" else f"❌ {status}"

    def _get_health_data(self):
        status_data = {"database": "unknown", "cache": "unknown"}
        
        # Проверка БД
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                status_data["database"] = "ok"
        except Exception as e:
            status_data["database"] = f"Error: {str(e)}"

        # Проверка Redis
        try:
            cache.set('tg_health_test', 'ok', 5)
            if cache.get('tg_health_test') == 'ok':
                status_data["cache"] = "ok"
            else:
                status_data["cache"] = "Error: Read failed"
        except Exception as e:
            status_data["cache"] = f"Error: {str(e)}"
            
        return status_data

    def _send_telegram(self, chat_id, text):
        token = settings.TELEGRAM_BOT_TOKEN
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML"
        }
        try:
            response = requests.post(url, json=payload, timeout=5)
            response.raise_for_status()
            print("✅ Message sent successfully!")
        except Exception as e:
            print(f"❌ Error sending to Telegram: {e}")
            print(response.text if 'response' in locals() else "No response")