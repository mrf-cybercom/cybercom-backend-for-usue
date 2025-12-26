from django.utils import timezone
from datetime import timedelta
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from django_rest_passwordreset.views import ResetPasswordRequestToken
from django_rest_passwordreset.models import ResetPasswordToken
from rest_framework import generics, permissions, filters, viewsets
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Prefetch
from rest_framework_simplejwt.views import TokenObtainPairView
from .serializers import UserRegisterSerializer, UserProfileSerializer, ChangePasswordSerializer, PublicUserProfileSerializer, CustomTokenObtainPairSerializer
from .models import User, PlayerSkill
from tournaments.models import Tournament, Team
from core.permissions import IsAdminOrModerator
from .serializers import AdminUserSerializer, PlayerSkillSerializer


# View для регистрации (создания) нового пользователя
class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    # Разрешаем доступ всем (даже неавторизованным пользователям)
    permission_classes = (permissions.AllowAny,)
    serializer_class = UserRegisterSerializer

# View для просмотра и обновления профиля
# generics.RetrieveUpdateAPIView - это готовый класс для получения и обновления одной записи
class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    # Разрешаем доступ только авторизованным пользователям
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        # Нам нужно получить объект User из базы, но с предзагруженными данными.
        user_pk = self.request.user.pk
        # Создаем сложные Prefetch-объекты для оптимизации
        tournaments_prefetch = Prefetch('solo_tournaments', queryset=Tournament.objects.select_related('game'))
        teams_prefetch = Prefetch('teams', queryset=Team.objects.select_related('captain'))
        skills_prefetch = Prefetch('skills', queryset=PlayerSkill.objects.select_related('game'))

        queryset = User.objects.prefetch_related(
            tournaments_prefetch,
            teams_prefetch,
            skills_prefetch,
            'teams__team_tournaments__game' # Глубокая предзагрузка
        )

        return queryset.get(pk=user_pk)
    
class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer
    
class ChangePasswordView(generics.UpdateAPIView):
    """
    Эндпоинт для смены пароля.
    """
    serializer_class = ChangePasswordSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        # Переопределяем метод update, чтобы вернуть кастомный ответ
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Пароль успешно изменен."}, status=status.HTTP_200_OK)
    

class PublicUserProfileView(generics.RetrieveAPIView):
    # Публичный эндпоинт для просмотра профиля пользователя по его ID.
    queryset = User.objects.all()
    # Разрешаем доступ всем, даже гостям
    permission_classes = (permissions.AllowAny,)
    serializer_class = PublicUserProfileSerializer
    # Указываем, что искать пользователя нужно по 'pk' (primary key, т.е. id)
    lookup_field = 'pk'


class PlayerSkillViewSet(viewsets.ModelViewSet):
    serializer_class = PlayerSkillSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Пользователь видит и редактирует только свои навыки
        return self.request.user.skills.all()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AdminUserViewset(viewsets.ModelViewSet):
    """
    API для управления пользователями для администраторов.
    Предоставляет полный CRUD.
    """
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminOrModerator]

    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['role', 'is_active']
    search_fields = ['email', 'nickname']


class CustomResetPasswordRequestToken(ResetPasswordRequestToken):
    """
    Кастомный контроллер сброса пароля с защитой от флуда.
    """
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'password_reset'

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']

        if not User.objects.filter(email=email).exists():
            return Response(
                {'status': 'OK'}, # Стандартный ответ библиотеки
                status=status.HTTP_200_OK
            )

        cooldown_period = timedelta(minutes=2)
        time_threshold = timezone.now() - cooldown_period

        recent_tokens = ResetPasswordToken.objects.filter(
            user__email=email,
            created_at__gte=time_threshold
        )

        if recent_tokens.exists():
            return Response(
                {"detail": "Письмо уже отправлено. Пожалуйста, подождите пару минут перед повторным запросом."},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )

        return super().post(request, *args, **kwargs)