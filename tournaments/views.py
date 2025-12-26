from rest_framework import viewsets, permissions, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Tournament, Team, TeamMembership, TeamInvitation, FreeAgentRegistration
from .serializers import (
    TournamentListSerializer, TournamentDetailSerializer,
    TeamDetailSerializer, TeamCreateSerializer, TeamMemberActionSerializer,
    AdminTournamentSerializer, MatchSerializer, TeamInvitationCreateSerializer, TeamInvitationSerializer
)
from django.db import transaction
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django_filters.rest_framework import DjangoFilterBackend
from .permissions import IsCaptainOrReadOnly
from core.permissions import IsAdminOrModerator
from users.models import User

class TournamentViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet для просмотра турниров.
    ReadOnlyModelViewSet предоставляет только 'list' и 'retrieve' actions.
    """
    queryset = Tournament.objects.all().select_related('game')
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    # Поля, по которым можно будет точно фильтровать ( ?status=COMPLETED )
    filterset_fields = ['status', 'format', 'game__slug']
    # Поля, по которым будет работать полнотекстовый поиск ( ?search=Major )
    search_fields = ['title', 'description']

    lookup_field = 'slug'
    
    @method_decorator(cache_page(60 * 2))
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
    
    def get_serializer_class(self):
        # Для списка используем краткий сериализатор, для деталей - полный
        if self.action == 'list':
            return TournamentListSerializer
        return TournamentDetailSerializer
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def register(self, request, pk=None):
        """
        Кастомный action для регистрации на турнир.
        """
        tournament = self.get_object()
        user = request.user

        # Проверяем, не завершен ли турнир и открыта ли регистрация
        if tournament.status != Tournament.StatusChoices.REGISTRATION:
            return Response({"error": "Регистрация на турнир закрыта."}, status=status.HTTP_400_BAD_REQUEST)
        
        # Логика для соло-турниров
        if tournament.format == Tournament.FormatChoices.SOLO:
            tournament.solo_participants.add(user)
            return Response({'status': 'Вы успешно зарегистрированы на турнир.'})
        
        # Логика для командных турниров
        elif tournament.format == Tournament.FormatChoices.TEAM:
            team_id = request.data.get('team_id')
            if not team_id:
                return Response({'error': 'Необходимо указать ID команды (team_id).'}, status=status.HTTP_404_NOT_FOUND)
            
            try:
                team = Team.objects.get(id=team_id)
            except Team.DoesNotExist:
                return Response({"error": "Команда не найдена."}, status=status.HTTP_404_NOT_FOUND)
            
            # Проверяем, что запрос делает капитан команды
            if team.captain != user:
                return Response({"error": "Только капитан может зарегистрировать команду."}, status=status.HTTP_403_FORBIDDEN)
            
            tournament.team_participants.add(team)
            return Response({"status": f"Команда '{team.name}' успешно зарегистрирована."})
            
        return Response({"error": "Неизвестный формат турнира."}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def unregister(self, request, pk=None):
        tournament = self.get_object()
        user = request.user

        # Нельзя отменить регистрацию, если турнир уже идет или завершен
        if tournament.status not in [Tournament.StatusChoices.REGISTRATION, Tournament.StatusChoices.FINISHED]:
            return Response({"error": "Нельзя отменить регистрацию на начавшийся или завершенный турнир."}, status=status.HTTP_400_BAD_REQUEST)
        
        if tournament.format == Tournament.FormatChoices.SOLO:
            tournament.solo_participants.remove(user)
            return Response({"status": "Вы успешно отменили регистрацию."})
        
        elif tournament.format == Tournament.FormatChoices.TEAM:
            # Логика похожа на регистрацию, но с remove()
            team_id = request.data.get('team_id')
            # ... (проверки, что team_id передан, команда существует и принадлежит капитану)
            team = Team.objects.filter(id=team_id, captain=user).first()
            if not team:
                return Response({"error": "Команда не найдена или вы не являетесь ее капитаном."}, status=status.HTTP_400_BAD_REQUEST)

            tournament.team_participants.remove(team)
            return Response({"status": f"Регистрация команды '{team.name}' отменена."})

        return Response({"error": "Неизвестная ошибка."}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['get'])
    def matches(self, request, slug=None):
        """
        Возвращает список матчей, связанных с турниром.
        """
        tournament = self.get_object()
        queryset = tournament.matches.all()
        serializer = MatchSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def register_as_free_agent(self, request, slug=None):
        tournament = self.get_object()
        user = request.user

        if tournament.format != Tournament.FormatChoices.TEAM:
            return Response({"error": "Регистрация свободных агентов доступна только для командных турниров."}, status=400)
        
        # Проверяем, что пользователь еще не зарегистрирован
        if tournament.team_participants.filter(members=user).exists() or tournament.free_agents.filter(player=user).exists():
            return Response({"error": "Вы уже зарегистрированы на этот турнир."}, status=400)

        # Проверяем, указал ли пользователь навык для этой игры
        if not user.skills.filter(game=tournament.game).exists():
            return Response({"error": f"Пожалуйста, укажите ваш уровень игры для {tournament.game.name} в профиле перед регистрацией."}, status=400)
        
        if not user.telegram_username:
            return Response({"error": "Для регистрации в качестве свободного агента необходимо указать ваш Telegram username в профиле."}, status=400)

        FreeAgentRegistration.objects.create(tournament=tournament, player=user)
        return Response({"status": "Вы успешно зарегистрированы как свободный агент."})


class TeamViewSet(viewsets.ModelViewSet):
    """
    ViewSet для управления командами.
    """
    def get_queryset(self):
        # Базовый запрос с оптимизацией
        queryset = Team.objects.all().prefetch_related('members', 'captain')

        # Проверяем, есть ли в URL параметр ?my=true
        # Пример запроса: GET /api/teams/?my=true
        is_my_teams = self.request.query_params.get('my', None)

        if is_my_teams is not None and self.request.user.is_authenticated:
            # Фильтруем команды, где текущий пользователь есть среди участников
            queryset = queryset.filter(members=self.request.user)

        return queryset
    
    lookup_field = 'slug'

    # Разрешаем редактирование только капитану
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsCaptainOrReadOnly]

    def get_serializer_class(self):
         # Для создания/обновления используем один сериализатор, для просмотра - другой
        if self.action in ['create', 'update', 'partial_update']:
            return TeamCreateSerializer
        return TeamDetailSerializer
    
    def perform_create(self, serializer):
        # При создании команды автоматически назначаем текущего пользователя капитаном
        serializer.save(captain=self.request.user)

    @action(detail=True, methods=['post'], permission_classes=[IsCaptainOrReadOnly])
    def invite(self, request, slug=None):
        team = self.get_object()
        serializer = TeamInvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        nickname = serializer.validated_data['nickname']
        invitee = User.objects.get(nickname=nickname)

        # Проверки
        if invitee == request.user:
            return Response({"error": "Вы не можете пригласить самого себя."}, status=status.HTTP_400_BAD_REQUEST)
        if team.members.filter(pk=invitee.pk).exists():
            return Response({"error": "Этот пользователь уже состоит в команде."}, status=status.HTTP_400_BAD_REQUEST)
        if TeamInvitation.objects.filter(team=team, invitee=invitee, status=TeamInvitation.StatusChoices.PENDING).exists():
            return Response({"error": "Приглашение этому пользователю уже отправлено."}, status=status.HTTP_400_BAD_REQUEST)
        
        # Создаем приглашение
        TeamInvitation.objects.create(team=team, inviter=request.user, invitee=invitee)
        
        return Response({"status": f"Приглашение отправлено пользователю {nickname}."}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def remove_member(self, request, pk=None):
        # Удаление из команды
        team = self.get_object()
        serializer = TeamMemberActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_to_remove = User.objects.get(pk=serializer.validated_data['user_id'])
        current_user = request.user

        # Проверяем, состоит ли пользователь, которого удаляют, вообще в команде
        membership = TeamMembership.objects.filter(team=team, user=user_to_remove).first()
        if not membership:
            return Response({'error': 'Этот пользователь не состоит в команде.'}, status=status.HTTP_400_BAD_REQUEST)
        

        # --- Логика прав доступа ---
        # 1. Капитан может удалить любого, кроме себя
        is_captain = (team.captain == current_user)
         # 2. Пользователь может удалить только себя (выйти из команды)
        is_self_kick = (current_user == user_to_remove)

        if not (is_captain or is_self_kick):
            return Response(
                {"error": "У вас нет прав для выполнения этого действия."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Капитан не может кикнуть сам себя, он должен передать капитанство
        if is_captain and is_self_kick:
            return Response(
                {"error": "Капитан не может покинуть команду. Сначала передайте капитанство другому игроку или, удаления команды, используйте эндпоинт 'disband'."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # --- Выполняем удаление ---
        membership.delete()

        action_text = "удален из команды" if is_captain else "покинул команду"
        return Response(
            {"status": f"Пользователь {user_to_remove.nickname} {action_text}."},
            status=status.HTTP_200_OK
        )
    
    @action(detail=True, methods=['post'], permission_classes=[IsCaptainOrReadOnly])
    def disband(self, request, pk=None):
        """
        Расформировывает команду. Доступно только капитану.
        """
        team = self.get_object()

        # Дополнительная проверка на всякий случай, хотя permission уже это делает
        if team.captain != request.user:
            return Response(
                {"error": "Только капитан может расформировать команду."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Проверка, не участвует ли команда в активном турнире
        if team.team_tournaments.filter(status='IN_PROGRESS').exists():
            return Response(
                {"error": "Нельзя расформировать команду, которая участвует в активном турнире."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        team_name = team.name
        team.delete()

        return Response(
            {"status": f"Команда '{team_name}' успешно расформирована."},
            status=status.HTTP_200_OK
        )
    
    @action(detail=True, methods=['post'], permission_classes=[IsCaptainOrReadOnly])
    def transfer_captaincy(self, request, pk=None):
        """
        Передает права капитана другому участнику команды.
        """
        team = self.get_object()
        serializer = TeamMemberActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_captain_user = User.objects.get(pk=serializer.validated_data['user_id'])
        old_captain_user = request.user

        # 1. Проверяем, что новый капитан вообще состоит в этой команде
        try:
            new_cap_membership = TeamMembership.objects.get(team=team, user=new_captain_user)
        except TeamMembership.DoesNotExist:
             return Response(
                {"error": "Новый капитан должен быть участником команды."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 2. Используем транзакцию, чтобы все изменения применились одновременно
        # Это важно: мы меняем и поле в модели Team, и роли в TeamMembership
        with transaction.atomic():
            # Обновляем роль старого капитана на обычного игрока
            old_cap_membership = TeamMembership.objects.get(team=team, user=old_captain_user)
            old_cap_membership.role = TeamMembership.RoleChoices.PLAYER
            old_cap_membership.save()

            # Обновляем роль нового капитана
            new_cap_membership.role = TeamMembership.RoleChoices.CAPTAIN
            new_cap_membership.save()

            # Обновляем самого капитана в модели Team
            team.captain = new_captain_user
            team.save()

        return Response(
            {"status": f"Капитанство успешно передано пользователю {new_captain_user.nickname}."},
            status=status.HTTP_200_OK
        )
    

class AdminTournamentViewSet(viewsets.ModelViewSet):
    """
    API для управления турнирами для администраторов.
    Предоставляет полный CRUD.
    """
    queryset = Tournament.objects.all().select_related('game')
    serializer_class = AdminTournamentSerializer
    permission_classes = [IsAdminOrModerator]
    lookup_field = 'slug'

    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['status', 'format', 'game__slug']
    search_fields = ['title', 'description']

    @action(detail=True, methods=['post'])
    def form_free_agent_teams(self, request, slug=None):
        tournament = self.get_object()
        form_teams_from_free_agents.delay(tournament.id)
        return Response({"status": "Задача формирования команд из свободных агентов запущена."})

class InvitationViewSet(viewsets.GenericViewSet):
    """
    API для управления приглашениями, полученными пользователем.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TeamInvitationSerializer

    def get_queryset(self):
        # Пользователь видит только свои активные приглашения
        return self.request.user.recieved_invitations.filter(status=TeamInvitation.StatusChoices.PENDING)
    
    def list(self, request, *args, **kwargs):
        """Возвращает список полученных приглашений."""
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        invitation = self.get_object()

        with transaction.atomic():
            # Добавляем пользователя в команду
            TeamMembership.objects.create(team=invitation.team, user=invitation.invitee)
            # Меняем статус приглашения
            invitation.status = TeamInvitation.StatusChoices.ACCEPTED
            invitation.save()

        return Response({"status": f"Вы приняли приглашение в команду '{invitation.team.name}'."})
    
    @action(detail=True, methods=['post'])
    def decline(self, request, pk=None):
        invitation = self.get_object()
        invitation.status = TeamInvitation.StatusChoices.DECLINED
        invitation.save()
        return Response({"status": "Вы отклонили приглашение."})