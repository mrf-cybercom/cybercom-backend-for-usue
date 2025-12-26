from rest_framework import serializers
from .models import Tournament, Team, TeamMembership, Game, Match, TeamInvitation
from common.serializers import GameSerializer
from users.serializers import PublicUserProfileSerializer


# --- Сериализаторы для Команд ---

class TeamMemberSerializer(serializers.ModelSerializer):
    """Сериализатор для отображения участников команды."""
    user = PublicUserProfileSerializer(read_only=True)

    class Meta:
        model = TeamMembership
        fields = ['user', 'joined_at']

class TeamDetailSerializer(serializers.ModelSerializer):
    """Полная информация о команде, включая состав."""
    captain = PublicUserProfileSerializer(read_only=True)
    # Используем вложенный TeamMemberSerializer
    members = TeamMemberSerializer(source='teammembership_set', many=True, read_only=True)

    captain_action_prompt = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = ['id', 'name', 'tag', 'logo', 'captain', 'members','is_auto_created', 'captain_action_prompt']

    def get_captain_action_prompt(self, obj):
        """
        Генерирует подсказку для капитана сборной команды.
        `obj` - это экземпляр модели Team.
        """
        request = self.context.get('request')
        if not request:
            return None
        
        # Проверяем 3 условия:
        # 1. Запрос делает аутентифицированный пользователь.
        # 2. Этот пользователь - капитан текущей команды.
        # 3. is_auto_created=True (признак авто-созданной команды).
        if request.user.is_authenticated and request.user == obj.captain and obj.is_auto_created:
            member_usernames = [member.telegram_username for member in obj.members.all() if member.telegram_username]

            # Формируем текст подсказки
            prompt_text = "Вы капитан сборной команды! Чтобы организовать общение, создайте групповой чат в Telegram и добавьте туда участников: "
            prompt_text += ", ".join(member_usernames)
            return prompt_text
        
        # Во всех остальных случаях поле будет null
        return None

class TeamCreateSerializer(serializers.ModelSerializer):
    """Сериализатор для создания/редактирования команды."""
    class Meta:
        model = Team
        fields = ['name', 'tag', 'logo']

    def create(self, validated_data):
        # При создании команды, капитаном автоматически становится текущий пользователь
        user = self.context['request'].user
        team = Team.objects.create(captain=user, **validated_data)
        return team
    
class TeamInvitationCreateSerializer(serializers.Serializer):
    """Сериализатор для создания приглашения по никнейму."""
    nickname = serializers.CharField()

    def validate_nickname(self, value):
        from users.models import User
        if not User.objects.filter(nickname=value).exists():
            raise serializers.ValidationError("Пользователь с таким никнеймом не найден.")
        return value
    

# --- Сериализаторы для Турниров ---

class TournamentListSerializer(serializers.ModelSerializer):
    """Краткая информация о турнире для списков."""
    game = GameSerializer(read_only=True)

    class Meta:
        model = Tournament
        fields = ['id', 'title', 'game', 'start_date', 'status', 'format', 'prize_pool', 'participant_limit']

class TournamentDetailSerializer(serializers.ModelSerializer):
    """Полная информация о турнире."""
    game = GameSerializer(read_only=True)
    solo_participants = PublicUserProfileSerializer(many=True, read_only=True)
    # Для команд используем упрощенный сериализатор, чтобы не перегружать ответ
    team_participants = TeamDetailSerializer(many=True, read_only=True) 

    class Meta:
        model = Tournament
        # Включаем все поля, включая участников
        fields = [
            'id', 'title', 'game', 'start_date', 'description', 'rules_file',
            'format', 'status', 'prize_pool', 'participant_limit',
            'solo_participants', 'team_participants'
        ]

    
class TeamMemberActionSerializer(serializers.Serializer):
    """Сериализатор для действий с участниками команды (приглашение/удаление)."""
    user_id = serializers.IntegerField()

    def validate_user_id(self, value):
        from users.models import User
        try:
            User.objects.get(pk=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("Пользователь с таким ID не найден.")
        return value
    

class NestedTeamSerializer(serializers.ModelSerializer):
    """Краткая информация о команде для вложенного отображения."""
    class Meta:
        model = Team
        fields = ['name', 'tag', 'slug', 'logo']


class NestedTournamentSerializer(serializers.ModelSerializer):
    """Краткая информация о турнире для вложенного отображения."""
    game = GameSerializer(read_only=True)

    class Meta:
        model = Tournament
        fields = ['title', 'slug', 'game', 'start_date', 'status']


class AdminTournamentSerializer(serializers.ModelSerializer):
    """
    Сериализатор для полного управления турнирами в админке.
    """
    game = GameSerializer(read_only=True)
    game_id = serializers.PrimaryKeyRelatedField(queryset=Game.objects.all(), source='game', write_only=True)

    class Meta:
        model = Tournament
        fields = '__all__'

class MatchSerializer(serializers.ModelSerializer):
    """Сериализатор для матчей турнира."""
    # Вкладываем сериализаторы для участников, чтобы отдать полную информацию
    participant_one_team = NestedTeamSerializer(read_only=True)
    participant_two_team = NestedTeamSerializer(read_only=True)
    participant_one_user = PublicUserProfileSerializer(read_only=True)
    participant_two_user = PublicUserProfileSerializer(read_only=True)
    winner_team = NestedTeamSerializer(read_only=True)
    winner_user = PublicUserProfileSerializer(read_only=True)

    class Meta:
        model = Match
        fields = '__all__'

class TeamInvitationSerializer(serializers.ModelSerializer):
    """Для отображения списка приглашений."""
    team = NestedTeamSerializer(read_only=True)
    inviter = PublicUserProfileSerializer(read_only=True)

    class Meta:
        model = TeamInvitation
        fields = ['id', 'team', 'inviter', 'status', 'created_at']