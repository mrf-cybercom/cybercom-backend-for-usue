from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import RegisterView, UserProfileView, ChangePasswordView, PublicUserProfileView, PlayerSkillViewSet

router = DefaultRouter()
router.register(r'skills', PlayerSkillViewSet, basename='skill')

urlpatterns = [
    # Путь для регистрации нового пользователя
    path('register/', RegisterView.as_view(), name='user-register'),
    # Путь для просмотра и обновления своего профиля
    path('me/', UserProfileView.as_view(), name='user-profile'),
    path('me/change-password/', ChangePasswordView.as_view(), name='user-change-password'),
    path('<int:pk>/', PublicUserProfileView.as_view(), name='user-public-profile'),
    path('', include(router.urls)),
]