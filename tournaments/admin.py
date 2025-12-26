from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Tournament, Team, TeamMembership, Match

# Inline-редактор для участников прямо на странице команды
class TeamMembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 1  # По умолчанию показывать одно пустое поле для добавления участника
    autocomplete_fields = ['user'] # Удобный поиск пользователя

@admin.register(Team)
class TeamAdmin(ModelAdmin):
    list_display = ('name', 'tag', 'captain')
    search_fields = ('name', 'tag')
    # Поиск по связанной модели User (по полям email и nickname)
    autocomplete_fields = ['captain']
    prepopulated_fields = {'slug': ('name',)}
    inlines = [TeamMembershipInline]

@admin.register(Tournament)
class TournamentAdmin(ModelAdmin):
    list_display = ('title', 'game', 'format', 'registration_deadline', 'start_date', 'status')
    list_filter = ('status', 'game', 'format')
    search_fields = ('title',)
    prepopulated_fields = {'slug': ('title',)}
    # Поля с поиском для ManyToMany полей
    autocomplete_fields = ['solo_participants', 'team_participants']

@admin.register(Match)
class MatchAdmin(ModelAdmin):
    list_display = ('__str__', 'tournament', 'status', 'round_number', 'scheduled_time')
    list_filter = ('tournament', 'status')
    # Указываем, какие поля будут в форме редактирования и в каком порядке
    fields = (
        'tournament', 'round_number', 'is_final', 'status', 'scheduled_time',
        ('participant_one_team', 'participant_one_user'),
        ('participant_two_team', 'participant_two_user'),
        ('score_one', 'score_two'),
        ('winner_team', 'winner_user'),
    )
    autocomplete_fields = [
        'tournament', 'participant_one_team', 'participant_two_team',
        'participant_one_user', 'participant_two_user', 'winner_team', 'winner_user'
    ]
    