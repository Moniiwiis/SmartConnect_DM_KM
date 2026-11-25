from django.db.models import ProtectedError, Q
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from people.permissions import get_persona
from .models import Dwelling, DwellingMembership, Terrain
from .permissions import (
    DwellingMembershipPermission,
    DwellingPermission,
    TerrainPermission,
)
from .serializers import (
    DwellingMembershipSerializer,
    DwellingSerializer,
    TerrainSerializer,
)


class TerrainViewSet(ModelViewSet):
    """Expone el CRUD protegido para los terrenos o conjuntos residenciales."""

    serializer_class = TerrainSerializer
    permission_classes = [IsAuthenticated, TerrainPermission]

    def get_queryset(self):
        queryset = Terrain.objects.select_related("administrador").order_by("id")
        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(administrador=persona)
                | Q(
                    viviendas__participaciones__persona=persona,
                    viviendas__participaciones__activo=True,
                )
            ).distinct()
        return queryset

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            self.perform_destroy(instance)
        except ProtectedError:
            return Response(
                {
                    "detail": (
                        "No se puede eliminar el terreno porque existen registros "
                        "protegidos asociados."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class DwellingViewSet(ModelViewSet):
    """Expone el CRUD protegido para las viviendas con filtrado por terreno y alcance."""

    serializer_class = DwellingSerializer
    permission_classes = [IsAuthenticated, DwellingPermission]

    def get_queryset(self):
        queryset = (
            Dwelling.objects.select_related("terreno")
            .prefetch_related("participaciones__persona")
            .order_by("id")
        )
        terreno_id = self.request.query_params.get("terreno")
        if terreno_id:
            queryset = queryset.filter(terreno_id=terreno_id)

        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(terreno__administrador=persona)
                | Q(participaciones__persona=persona, participaciones__activo=True)
            ).distinct()
        return queryset

    def perform_create(self, serializer):
        if not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            terreno = serializer.validated_data["terreno"]
            if persona is None or terreno.administrador_id != persona.id:
                raise PermissionDenied("Solo el administrador del terreno puede crear viviendas.")
        serializer.save()

    def perform_update(self, serializer):
        if not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            terreno = serializer.validated_data.get("terreno", serializer.instance.terreno)
            if persona is None or terreno.administrador_id != persona.id:
                raise PermissionDenied("No tienes permiso para mover la vivienda a ese terreno.")
        serializer.save()


class DwellingMembershipViewSet(ModelViewSet):
    """Operación de negocio: asigna personas a viviendas validando autoridad y duplicados."""

    serializer_class = DwellingMembershipSerializer
    permission_classes = [IsAuthenticated, DwellingMembershipPermission]

    def get_queryset(self):
        queryset = DwellingMembership.objects.select_related(
            "persona",
            "vivienda__terreno",
            "incorporado_por",
        ).order_by("id")
        persona_id = self.request.query_params.get("persona")
        vivienda_id = self.request.query_params.get("vivienda")
        rol = self.request.query_params.get("rol")
        if persona_id:
            queryset = queryset.filter(persona_id=persona_id)
        if vivienda_id:
            queryset = queryset.filter(vivienda_id=vivienda_id)
        if rol:
            queryset = queryset.filter(rol=rol)

        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(persona=persona)
                | Q(vivienda__terreno__administrador=persona)
                | Q(
                    vivienda__participaciones__persona=persona,
                    vivienda__participaciones__rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
                    vivienda__participaciones__activo=True,
                )
            ).distinct()
        return queryset

    def perform_create(self, serializer):
        if self.request.user.is_staff:
            serializer.save()
            return

        persona = get_persona(self.request.user)
        vivienda = serializer.validated_data["vivienda"]
        es_prop_admin = (
            persona is not None
            and DwellingMembership.objects.filter(
                vivienda=vivienda,
                persona=persona,
                rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
                activo=True,
            ).exists()
        )
        if not es_prop_admin:
            raise PermissionDenied(
                "Solo un propietario administrador activo de esta vivienda puede asignar personas."
            )

        incorporado_por = serializer.validated_data.get("incorporado_por")
        if incorporado_por is not None and incorporado_por.id != persona.id:
            raise PermissionDenied(
                "No puedes registrar una asignación a nombre de otro propietario administrador."
            )

        serializer.save(incorporado_por=persona)
