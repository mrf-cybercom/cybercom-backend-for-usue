from rest_framework.routers import DefaultRouter
from users.views import AdminUserViewset
from tournaments.views import AdminTournamentViewSet

router = DefaultRouter()
router.register(r'users', AdminUserViewset, basename='admin-user')
router.register(r'tournaments', AdminTournamentViewSet, basename='admin-tournament')

urlpatterns = router.urls