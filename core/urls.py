from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import TokenRefreshView
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django_rest_passwordreset.views import ResetPasswordConfirm
from . import admin_urls
from users.views import CustomTokenObtainPairView, CustomResetPasswordRequestToken


urlpatterns = [
    path('admin/', admin.site.urls),

    # === Эндпоинты для аутентификации ===
    path('api/token/', CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/password-reset/', CustomResetPasswordRequestToken.as_view(), name='password_reset'),
    path('api/password-reset/confirm/', ResetPasswordConfirm.as_view(), name='password_reset_confirm'),

    # === АДМИНИСТРАТИВНОЕ API ===
    path('api/admin/', include(admin_urls)),

        # === ГЛАВНЫЙ API-эндпоинт ===
    path('api/', include('core.api_urls')),
]

# Эта строка автоматически добавляет URL-паттерны для статических файлов
# Она нужна для runserver, whitenoise ее перехватит.
urlpatterns += staticfiles_urlpatterns()

if settings.DEBUG:
    urlpatterns += [path("__debug__/", include("debug_toolbar.urls"))]
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)