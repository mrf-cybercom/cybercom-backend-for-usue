from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import TournamentViewSet, TeamViewSet, InvitationViewSet

# DRF Routers автоматически создают URL-ы для ViewSet'ов (list, retrieve, create, update, destroy)
router = DefaultRouter()
router.register(r'tournaments', TournamentViewSet, basename='tournament')
router.register(r'teams', TeamViewSet, basename='team')
router.register(r'invitations', InvitationViewSet, basename='invitation')

urlpatterns = [
    # Включаем все URL-ы, сгенерированные роутером
    path('', include(router.urls)),
]