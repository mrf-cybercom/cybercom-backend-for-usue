from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import User, PlayerSkill
from common.serializers import GameSerializer
from tournaments.models import Game
import re

class UserRegisterSerializer(serializers.ModelSerializer):
    repeatPassword = serializers.CharField(style={'input_type': 'password'}, write_only=True)

    acceptToS = serializers.BooleanField(write_only=True, required=True)

    class Meta:
        model = User
        fields = [
            'email',
            'nickname', 
            'password', 
            'repeatPassword', 
            'fullName',
            'studyGroup',
            'acceptToS'
        ]
        extra_kwargs = {
            'password': {'write_only': True},
            'fullName': {'required': True},
            'studyGroup': {'required': True},
        }

    def validate_acceptToS(self, value):
        """
        Проверяем, что пользователь поставил галочку.
        """
        if not value:
            raise serializers.ValidationError("Вы должны принять условия использования для регистрации.")
        return value
    
    def validate_full_name(self, value):
        """
        Проверяет, что ФИО содержит только кириллицу и состоит минимум из 2 слов.
        """
        cleaned_value = " ".join(value.split())
        if not re.match(r'^[А-Яа-яЁё\s-]+$', cleaned_value):
            raise serializers.ValidationError("ФИО должно содержать только кириллические буквы, пробелы и дефисы.")
        
        words = cleaned_value.split(' ')
        if len(words) < 2:
            raise serializers.ValidationError("ФИО должно состоять минимум из двух слов.")
        
        for word in words:
            if len(word) < 2:
                raise serializers.ValidationError("Каждое слово в ФИО должно быть не короче двух букв.")
            
        return cleaned_value
    
    def validate(self, data):
        if data['password'] != data['repeatPassword']:
            raise serializers.ValidationError({"password": "Пароли не совпадают."})
        return data
    
    def create(self, validated_data):
        validated_data.pop('acceptToS')
        validated_data.pop('repeatPassword', None)

        user = User.objects.create_user(**validated_data)
        return user
    

class PlayerSkillSerializer(serializers.ModelSerializer):
    game = GameSerializer(read_only=True)
    game_id = serializers.PrimaryKeyRelatedField(
        queryset=Game.objects.all(), source='game', write_only=True
    )

    skill_value = serializers.SerializerMethodField()

    class Meta:
        model = PlayerSkill
        fields = ['id', 'game', 'game_id', 'skill_level_text', 'skill_level_numeric', 'skill_value']
        # Скрываем отдельные поля, они будут управляться через skill_value
        extra_kwargs = {
            'skill_level_text': {'write_only': True},
            'skill_level_numeric': {'write_only': True},
        }

    def get_skill_value(self, obj):
        # Отдаем значение из правильного поля
        if obj.game.skill_type == Game.SkillType.TEXT:
            return obj.skill_level_text
        return obj.skill_level_numeric
    
    def validate(self, data):
        # Проверяем, что пользователь прислал правильный тип данных
        game = data.get('game')
        text_val = data.get('skill_level_text')
        num_val = data.get('skill_level_numeric')

        if game.skill_type == Game.SkillType.TEXT and not text_val:
            raise serializers.ValidationError({"skill_level_text": "Для этой игры необходимо указать ранг."})
        if game.skill_type == Game.SkillType.INTEGER and num_val is None:
            raise serializers.ValidationError({"skill_level_numeric": "Для этой игры необходимо указать MMR."})
        
        return data
    

class UserProfileSerializer(serializers.ModelSerializer):
    skills = PlayerSkillSerializer(many=True, read_only=True)
    teams = serializers.SerializerMethodField()
    solo_tournaments = serializers.SerializerMethodField()
    team_tournaments = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'nickname', 'first_name', 'last_name', 'avatar', 'steam_profile', 'telegram_username', 'skills', 'teams', 'solo_tournaments', 'team_tournaments']
        read_only_fields = ['email',]
        
    def get_teams(self, obj):
        # Локальный импорт
        from tournaments.serializers import NestedTeamSerializer
        teams = obj.teams.all()
        return NestedTeamSerializer(teams, many=True, context=self.context).data

    def get_solo_tournaments(self, obj):
        # Локальный импорт
        from tournaments.serializers import NestedTournamentSerializer
        tournaments = obj.solo_tournaments.all()
        return NestedTournamentSerializer(tournaments, many=True, context=self.context).data

    def get_team_tournaments(self, obj):
        # Локальный импорт
        from tournaments.serializers import NestedTournamentSerializer
        from tournaments.models import Tournament

        user_teams = obj.teams.all()
        tournaments = Tournament.objects.filter(
            team_participants__in=user_teams
        ).distinct()
        
        return NestedTournamentSerializer(tournaments, many=True, context=self.context).data


class ChangePasswordSerializer(serializers.Serializer):
    """
    Сериализатор для смены пароля.
    """
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True)
    new_repeatPassword = serializers.CharField(required=True, write_only=True)

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Старый пароль неверный.")
        return value

    def validate(self, data):
        if data['new_password'] != data['new_repeatPassword']:
            raise serializers.ValidationError({"new_password": "Новые пароли не совпадают."})
        # Можно добавить валидацию сложности нового пароля здесь
        return data

    def save(self, **kwargs):
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        user.save()
        return user
    
class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    # simple-jwt использует поле 'username_field' для поиска пользователя
    username_field = 'nickname'
    
class PublicUserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        # ВАЖНО: отдаем только публичные данные. Никакого email!
        fields = ['id', 'nickname', 'avatar', 'steam_profile', 'telegram_username']


class AdminUserSerializer(serializers.ModelSerializer):
    """
    Сериализатор для администраторов. Показывает все поля,
    включая приватные, и позволяет изменять роль.
    """
    class Meta:
        model = User
        fields = [
            'id', 'email', 'nickname', 'first_name', 'last_name', 'avatar',
            'steam_profile', 'role', 'is_active', 'date_joined'
        ]
        # Дата регистрации должна быть только для чтения
        read_only_fields = ['date_joined']