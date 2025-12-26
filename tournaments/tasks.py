import requests
from celery import shared_task
from django.conf import settings
from django.utils import timezone
from django.db import transaction, models
from notifications.services import create_notification
from notifications.models import Notification
from .models import Tournament, FreeAgentRegistration, Team, TeamMembership, Game
from common.utils import generate_random_team_name, generate_random_team_tag

TEAM_SIZE = 7


def format_tournament_embed(tournament, changed_fields=None):
    """
    Формирует красивое вложение (embed) для сообщения в Discord.
    """
    if changed_fields is None:
        changed_fields = []

    status_map = {
        Tournament.StatusChoices.REGISTRATION: ("🟢 Регистрация открыта", 0x4CAF50),
        Tournament.StatusChoices.REGISTRATION_CLOSED: ("🟡 Регистрация закрыта", 0xFF9800),
        Tournament.StatusChoices.IN_PROGRESS: ("🔵 Начался турнир", 0x2196F3),
        Tournament.StatusChoices.FINISHED: ("🔴 Турнир завершён", 0xF44336),
    }
    status_text, color = status_map.get(tournament.status, ("⚪ Неизвестный статус", 0x9E9E9E))

    def format_value(value, field_name):
        return f'__**{value}**__' if field_name in changed_fields else str(value)
    
    # URL на фронтенде для детальной страницы турнира
    frontend_url = settings.FRONTEND_URL # Замените на ваш реальный URL
    tournament_url = f"{frontend_url}/tournaments/{tournament.slug}"

    embed = {
        "title": f"📢 Анонс турнира {tournament.title}",
        "url": tournament_url,
        "color": color,
        "fields": [
            {"name": "Дисциплина", "value": format_value(tournament.game.name, 'game'), "inline": True},
            {"name": "Формат", "value": format_value(tournament.get_format_display(), 'format'), "inline": True},
            {"name": "Статус", "value": format_value(status_text, 'status'), "inline": True},
            {"name": "Дата начала", "value": format_value(tournament.start_date.strftime("%d.%m.%Y в %H:%M"), 'start_date'), "inline": False},
            {"name": "Регистрация до", "value": format_value(tournament.registration_deadline.strftime("%d.%m.%Y в %H:%M") if tournament.registration_deadline else "Не указано", 'registration_deadline'), "inline": False},  
            {"name": "Призовой фонд", "value": format_value(tournament.prize_pool or "Не указан", 'prize_pool'), "inline": True},
            {"name": "Лимит участников", "value": format_value(str(tournament.participant_limit), 'participant_limit'), "inline": True},
        ],
        "footer": {"text": "Нажмите на заголовок, чтобы перейти на страницу турнира"}
    }
    return embed

@shared_task
def form_teams_from_free_agents(tournament_id):
    try:
        tournament = Tournament.objects.get(id=tournament_id)
    except Tournament.DoesNotExist:
        return "Турнир не найден."
    
    # Работаем только с командными турнирами
    if tournament.format != Tournament.FormatChoices.TEAM:
        return "Формирование команд доступно только для командных турниров."
    
    free_agents_qs = tournament.free_agents.select_related('player', 'player__skills__game')
    game = tournament.game

    # 1. Готовим единый список игроков со скиллом
    all_players = []
    for agent in free_agents_qs:
        skill = agent.player.skills.filter(game=game).first()
        if not skill:
            continue

        if game.skill_type == Game.SkillType.TEXT:
            # TODO: Реализовать маппинг рангов в числа (e.g., "Silver"=1, "Gold"=2)
            # Пока пропускаем текстовые ранги для балансировки
            continue

        if skill.skill_level_numeric is not None:
            all_players.append({
                "player": agent.player,
                "skill": skill.skill_level_numeric
            })

    # 2. Если игроков меньше, чем на одну команду, ничего не делаем
    if len(all_players) < TEAM_SIZE:
        print(f"Недостаточно свободных агентов для формирования команды на турнире {tournament.title}")
        return "Недостаточно игроков."
    
    # 3. Сортируем всех игроков по скиллу (от сильного к слабому)
    all_players.sort(key=lambda p: p['skill'], reverse=True)

    # 4. Определяем, сколько команд мы можем собрать
    num_teams = len(all_players) // TEAM_SIZE
    teams = [[] for _ in range(num_teams)]

    # 5. Реализуем алгоритм "Змейка"
    current_team = 0
    direction = 1 # 1 = вперед, -1 = назад

    for player_data in all_players[:num_teams * TEAM_SIZE]: # Берем только тех, кто попадет в команды
        teams[current_team].append(player_data['player'])
        
        # Движение "змейкой"
        if (current_team == num_teams - 1 and direction == 1) or (current_team == 0 and direction == -1):
            direction *= -1 # Меняем направление на краях
        else:
            current_team += direction

    # 6. Создаем команды в базе данных
    team_counter = tournament.team_participants.count() + 1

    with transaction.atomic():
        for team_players in teams:
            if not team_players: continue

            is_name_unique = False
            while not is_name_unique:
                # Генерируем название и тег
                new_name = generate_random_team_name()
                new_tag = generate_random_team_tag(new_name)
                
                # Проверяем, что такое название или тег еще не заняты
                if not Team.objects.filter(models.Q(name=new_name) | models.Q(tag=new_tag)).exists():
                    is_name_unique = True

            # Создаем команду
            new_team = Team.objects.create(
                name=new_name,
                tag=new_tag,
                captain=team_players[0], # Первый игрок становится капитаном
                is_auto_created = True
            )
            team_counter += 1

            # Добавляем участников
            TeamMembership.objects.bulk_create([
                TeamMembership(team=new_team, user=member) for member in team_players
            ])
            
            # Регистрируем команду на турнир
            tournament.team_participants.add(new_team)
            
            # Удаляем игроков из списка свободных агентов
            FreeAgentRegistration.objects.filter(tournament=tournament, player__in=team_players).delete()

            # Отправляем уведомления
            for member in team_players:
                create_notification(
                    recipient=member,
                    message=f"Вы были распределены в команду '{new_team.name}' для турнира '{tournament.title}'!",
                    notification_type=Notification.NotificationType.TEAM_INVITE,
                    content_object=new_team
                )
                
    return f"Сформировано {num_teams} команд для турнира {tournament.title}"

@shared_task
def send_tournament_webhook(tournament_id, event_type, changed_fields=None):
    """
    Фоновая задача для отправки уведомления о турнире в Discord.
    """
    try:
        tournament  = Tournament.objects.select_related('game').get(id=tournament_id)
    except Tournament.DoesNotExist:
        return
    
    webhook_url = settings.DISCORD_WEBHOOK_URL
    if not webhook_url:
        print("DISCORD_WEBHOOK_URL не настроен.")
        return
    
    if event_type == 'created':
        message_content = f'✅ Новый турнир **{tournament.title}** был создан!'
    elif event_type == 'updated':
        human_readable_fields = ", ".join(
            (field.replace('_', ' ').capitalize() for field in (changed_fields or []))
        )
        message_content = f'🔄 У турнира **{tournament.title}** была обновлена информация: **{human_readable_fields}**'
    elif event_type == 'reg_closed':
        message_content = f'🔒 Регистрация на турнир **{tournament.title}** закрыта!'
    else:
        message_content = f'ℹ️ Обновление по турниру **{tournament.title}**.'
        
    embed = format_tournament_embed(tournament, changed_fields)

    payload = {
        "content": message_content,
        "embeds": [embed],
        'username': "CYBERCOM",
    }

    try:
        response = requests.post(webhook_url, json=payload)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Ошибка при отправке вебхука в Discord: {e}")


@shared_task
def update_tournament_statuses():
    """
    Периодическая задача для обновления статусов турниров.
    Находит турниры, где регистрация должна быть закрыта, обновляет их,
    отправляет вебхуки и запускает формирование команд из свободных агентов.
    """
    now = timezone.now()
    # Находим турниры, которые:
    # 1. Все еще имеют статус "Регистрация открыта".
    # 2. Имеют установленный крайний срок регистрации.
    # 3. Этот крайний срок уже прошел.
    tournaments_to_close = Tournament.objects.filter(
        status=Tournament.StatusChoices.REGISTRATION,
        registration_deadline__isnull=False,
        registration_deadline__lt=now
    )

    # Получаем список ID этих турниров. Если их нет, выходим.
    tournament_ids = list(tournaments_to_close.values_list('id', flat=True))

    if not tournament_ids:
        print(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] Нет турниров для закрытия регистрации.")
        return "No tournaments to close."
    
    count = tournaments_to_close.update(status=Tournament.StatusChoices.REGISTRATION_CLOSED)

    for tournament_id in tournament_ids:
        send_tournament_webhook.delay(tournament_id, 'reg_closed', ['status'])

        form_teams_from_free_agents.delay(tournament_id)

    print(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] Закрыта регистрация для {count} турниров.")
    return f"Closed registration for {count} tournaments."