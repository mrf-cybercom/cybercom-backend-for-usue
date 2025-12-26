from rest_framework.permissions import BasePermission, SAFE_METHODS

class IsCaptainOrReadOnly(BasePermission):
    """
    Разрешает редактирование объекта только его капитану.
    Для остальных - только чтение.
    """
    def has_object_permission(self, request, view, obj):
        # Разрешаем GET, HEAD, OPTIONS запросы всем
        if request.method in SAFE_METHODS:
            return True
        
        return obj.captain == request.user