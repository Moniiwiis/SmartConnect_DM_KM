from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from access.views import (
    AccessAttemptViewSet,
    AccessAuthorizationViewSet,
    AccessPointViewSet,
    CredentialViewSet,
    InvitationViewSet,
    MobileAccessAttemptView,
    PublicInvitationRedeemView,
    UidAccessAttemptView,
)
from config.views import ProjectInfoView
from people.views import PersonViewSet
from properties.views import (
    DwellingMembershipViewSet,
    DwellingViewSet,
    TerrainViewSet,
    TerrainWorkerViewSet,
)

router = DefaultRouter()
router.register("personas", PersonViewSet, basename="person")
router.register("terrenos", TerrainViewSet, basename="terrain")
router.register("viviendas", DwellingViewSet, basename="dwelling")
router.register("puntos-acceso", AccessPointViewSet, basename="access-point")
router.register("participaciones", DwellingMembershipViewSet, basename="membership")
router.register("trabajadores", TerrainWorkerViewSet, basename="terrain-worker")
router.register("credenciales", CredentialViewSet, basename="credential")
router.register("autorizaciones", AccessAuthorizationViewSet, basename="access-authorization")
router.register("invitaciones", InvitationViewSet, basename="invitation")
router.register("intentos-acceso", AccessAttemptViewSet, basename="access-attempt")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/info/", ProjectInfoView.as_view(), name="project_info"),
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/accesos/uid/", UidAccessAttemptView.as_view(), name="access_uid"),
    path("api/accesos/movil/", MobileAccessAttemptView.as_view(), name="access_mobile"),
    path("api/accesos/invitacion/", PublicInvitationRedeemView.as_view(), name="access_invitation"),
    path("api/", include(router.urls)),
]

handler404 = "config.views.json_404_handler"
handler500 = "config.views.json_500_handler"
