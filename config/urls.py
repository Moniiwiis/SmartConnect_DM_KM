from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from access.views import AccessPointViewSet
from people.views import PersonViewSet
from properties.views import (
    DwellingMembershipViewSet,
    DwellingViewSet,
    TerrainViewSet,
)

router = DefaultRouter()
router.register("personas", PersonViewSet, basename="person")
router.register("terrenos", TerrainViewSet, basename="terrain")
router.register("viviendas", DwellingViewSet, basename="dwelling")
router.register("puntos-acceso", AccessPointViewSet, basename="access-point")
router.register("participaciones", DwellingMembershipViewSet, basename="membership")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/", include(router.urls)),
]
