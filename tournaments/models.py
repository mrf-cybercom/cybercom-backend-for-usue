from django.db import models
from dirtyfields import DirtyFieldsMixin
from django.utils.text import slugify
from django.conf import settings
from common.models import Game
from django.core.exceptions import ValidationError
from common.validators import FileValidator

image_validator = FileValidator(max_size=2*1024*1024, allowed_extensions=['.jpg', '.jpeg', '.png'])

class Match(models.Model):
    class StatusChoices(models.TextChoices):
        SCHEDULED = 'SCHEDULED', 'Запланирован'
        LIVE = 'LIVE', 'В прямом эфире'
        COMPLETED = 'COMPLETED', 'Завершён'

    tournament = models.ForeignKey('Tournament', on_delete=models.CASCADE, related_name='matches', verbose_name='Турнир')

    # Участники (могут быть либо команды, либо соло-игроки)
    participant_one_team = models.ForeignKey('Team', on_delete=models.SET_NULL, null=True, blank=True, related_name='matches_as_team_one', verbose_name='Команда 1')
    participant_two_team = models.ForeignKey('Team', on_delete=models.SET_NULL, null=True, blank=True, related_name='matches_as_team_two', verbose_name='Команда 2')
    participant_one_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='matches_as_player_one', verbose_name='Игрок 1')
    participant_two_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='matches_as_player_two', verbose_name='Игрок 2')

    # Результаты
    score_one = models.PositiveIntegerField(default=0, verbose_name='Счёт команды/игрока 1')
    score_two = models.PositiveIntegerField(default=0, verbose_name='Счёт команды/игрока 2')
    winner_team = models.ForeignKey('Team', on_delete=models.SET_NULL, null=True, blank=True, related_name='won_matches', verbose_name='Победившая команда')
    winner_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='won_matches', verbose_name='Победивший игрок')

    # Мета-информация
    status = models.CharField(max_length=10, choices=StatusChoices.choices, default=StatusChoices.SCHEDULED, verbose_name='Статус матча')
    scheduled_time = models.DateTimeField(null=True, blank=True, verbose_name='Запланированное время')
    round_number = models.PositiveIntegerField(verbose_name='Номер раунда')
    is_final = models.BooleanField(default=False, verbose_name='Финальный матч')

    class Meta:
        ordering = ['round_number', 'scheduled_time']
        verbose_name = 'Матч'
        verbose_name_plural = 'Матчи'

    def __str__(self):
        participant_one = self.participant_one_team or self.participant_one_user
        participant_two = self.participant_two_team or self.participant_two_user
        return f"Матч в {self.tournament.title}: {participant_one} vs {participant_two}"
    
    def clean(self):
        # Валидация для обеспечения целостности данных
        if self.tournament.format == Tournament.FormatChoices.TEAM:
            if not self.participant_one_team or not self.participant_two_team or self.participant_one_user or self.participant_two_user:
                raise ValidationError("Для командного формата должны быть указаны две команды.")
        if self.tournament.format == Tournament.FormatChoices.SOLO:
            if not self.participant_one_user or not self.participant_two_user or self.participant_one_team or self.participant_two_team:
                raise ValidationError("Для соло формата должны быть указаны два игрока.")
        if self.winner_team and self.winner_team not in [self.participant_one_team, self.participant_two_team]:
            raise ValidationError("Победившая команда должна быть одной из участвующих команд.")
        if self.winner_user and self.winner_user not in [self.participant_one_user, self.participant_two_user]:
            raise ValidationError("Победивший игрок должен быть одним из участвующих игроков.")


class Team(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='Название команды')
    tag = models.CharField(max_length=10, unique=True, verbose_name='Тэг команды')
    slug = models.SlugField(max_length=120, unique=True, blank=True, verbose_name='URL slug')
    captain = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="captained_teams", verbose_name='Капитан')
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through='TeamMembership', related_name='teams', verbose_name='Участники')
    logo = models.ImageField(upload_to='team_logos/', null=True, blank=True, verbose_name='Лого команды', validators=[image_validator])

    is_auto_created = models.BooleanField(
        default=False,
        verbose_name="Автоматически созданная команда",
        help_text="Отмечает, что команда была сформирована системой из свободных агентов."
    )

    class Meta:
        verbose_name = 'Команда'
        verbose_name_plural = 'Команды'

    def __str__(self):
        return f"{self.name} [{self.tag}]"
    
    def clean(self):
        if self.pk and self.members.count() > 0 and not self.captain:
            raise ValidationError("У команды должен быть капитан!")
        
    def save(self, *args, **kwargs):
         # Автоматически генерируем slug из названия команды, если он не задан
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
        if self.captain and not self.members.filter(pk=self.captain.pk).exists():
            TeamMembership.objects.create(team=self, user=self.captain, role=TeamMembership.RoleChoices.CAPTAIN)

class TeamMembership(models.Model):
    class RoleChoices(models.TextChoices):
        CAPTAIN = 'CAPTAIN', 'Капитан'
        PLAYER = 'PLAYER', 'Игрок'
        SUBSTITUTE = 'SUB', 'Замена'

    team = models.ForeignKey(Team, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=RoleChoices.choices, default=RoleChoices.PLAYER, verbose_name='Роль')
    joined_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата вступления')

    class Meta:
        unique_together = ('team', 'user')
        verbose_name = 'Участник команды'
        verbose_name_plural = 'Участники команд'

    def __str__(self):
        return f'{self.user.nickname} в {self.team.name}'
    
document_validator = FileValidator(max_size=5*1024*1024, allowed_extensions=['.pdf', '.doc', '.docx'])
    

class Tournament(DirtyFieldsMixin, models.Model):
    class FormatChoices(models.TextChoices):
        SOLO = 'SOLO', '1х1'
        TEAM = 'TEAM', 'Командный'

    class StatusChoices(models.TextChoices):
        REGISTRATION = 'REGISTRATION', 'Идёт регистрация'
        REGISTRATION_CLOSED = 'REGISTRATION_CLOSED', 'Регистрация закрыта'
        IN_PROGRESS = 'IN_PROGRESS', 'Начался'
        FINISHED = 'FINISHED', 'Окончен'

    title = models.CharField(max_length=200, verbose_name='Название турнира')
    game = models.ForeignKey(Game, on_delete=models.PROTECT, related_name='tournaments', verbose_name='Игра')
    slug = models.SlugField(max_length=220, unique=True, blank=True, verbose_name='URL slug')
    format = models.CharField(max_length=10, choices=FormatChoices.choices, default=FormatChoices.TEAM, verbose_name='Формат')

    registration_deadline = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Крайний срок регистрации",
        help_text="После этой даты статус автоматически изменится на 'Регистрация закрыта'."
    )

    start_date = models.DateTimeField(verbose_name='Дата и время начала')
    description = models.TextField(verbose_name='Описание')
    rules_file = models.FileField(upload_to='tournaments/rules/', blank=True, null=True, verbose_name='Ссылка на регламент', validators=[document_validator])
    
    status = models.CharField(max_length=20, choices=StatusChoices.choices, default=StatusChoices.REGISTRATION, verbose_name='Статус')

    participant_limit = models.PositiveIntegerField(default=16, verbose_name='Макс. участников')
    solo_participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='solo_tournaments', blank=True, verbose_name='Участники (соло)')
    team_participants = models.ManyToManyField(Team, related_name='team_tournaments', blank=True, verbose_name="Команды-участницы")

    prize_pool = models.CharField(max_length=100, blank=True, verbose_name="Призовой фонд")
    class Meta:
        ordering = ('-start_date',)
        verbose_name = 'Турнир'
        verbose_name_plural = 'Турниры'

    def __str__(self):
        return f'{self.title} ({self.game.name})'
    
    def save(self, *args, **kwargs):
        # Автоматически генерируем slug из названия турнира
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)


class TeamInvitation(models.Model):
    class StatusChoices(models.TextChoices):
        PENDING = 'PENDING', 'В ожидании'
        ACCEPTED = 'ACCEPTED', 'Принято'
        DECLINED = 'DECLINED', 'Отклонено'

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='invitations')
    inviter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_invitations')
    invitee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_invitations')
    
    status = models.CharField(max_length=10, choices=StatusChoices.choices, default=StatusChoices.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Один пользователь может получить только одно активное приглашение в одну команду
        unique_together = ('team', 'invitee')
        ordering = ['-created_at']
        verbose_name = "Приглашение в команду"
        verbose_name_plural = "Приглашения в команду"

    def __str__(self):
        return f"Приглашение для {self.invitee.nickname} в команду {self.team.name}"
    

class FreeAgentRegistration(models.Model):
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='free_agents')
    player = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='free_agent_registrations')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('tournament', 'player')
        verbose_name = "Регистрация свободного агента"
        verbose_name_plural = "Регистрации свободных агентов"