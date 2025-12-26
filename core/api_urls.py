from django.urls import path, include
from django.conf import settings
from .views import HomepageView, TelegramWebhookView, health_check
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from common.views import LegalDocumentViewSet

router = DefaultRouter()
router.register(r'legal', LegalDocumentViewSet, basename='legal-document')

urlpatterns = [
    # === Эндпоинт главной страницы ===
    path('homepage/', HomepageView.as_view(), name='homepage'),

    # === Включение URL-ов из других приложений ===
    path('users/', include('users.urls')),
    path('', include('tournaments.urls')),
    path('', include('news.urls')),
    path('', include('notifications.urls')),
    path('', include(router.urls)),

    path('health', health_check, name='health-check'),
    path(f'webhooks/telegram/', TelegramWebhookView.as_view(), name='telegram-webhook'),

     # === URL-ы для документации API ===
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('schema/swagger-ui/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]
