from rest_framework.permissions import BasePermission
from users.models import User

class IsAdminOrModerator(BasePermission):
    """
    Разрешает доступ только пользователям с ролью ADMIN или MODERATOR.
    """
    def has_permission(self, request, view):
        # Проверяем, что пользователь аутентифицирован и у него нужная роль
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role in [User.RoleChoices.ADMIN, User.RoleChoices.MODERATOR]
        )