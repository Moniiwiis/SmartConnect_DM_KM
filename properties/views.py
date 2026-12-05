from django.db.models import ProtectedError, Q
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from access.models import InvitationDurationAudit
from people.permissions import get_persona
from .models import Dwelling, DwellingMembership, Terrain, TerrainWorker
from .permissions import (
    DwellingMembershipPermission,
    DwellingPermission,
    TerrainPermission,
    TerrainWorkerPermission,
)
from .serializers import (
    DwellingMembershipSerializer,
    DwellingSerializer,
    TerrainDurationUpdateSerializer,
    TerrainSerializer,
    TerrainWorkerSerializer,
)


class TerrainViewSet(ModelViewSet):
    """Expone el CRUD protegido para terrenos y el ajuste de duración predeterminada de invitaciones."""

    serializer_class = TerrainSerializer
    permission_classes = [IsAuthenticated, TerrainPermission]
    ordering_fields = ("id", "codigo", "nombre", "creado_en")
    ordering = ("id",)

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

    def perform_update(self, serializer):
        valor_anterior = serializer.instance.duracion_invitacion_minutos
        terreno = serializer.save()
        if terreno.duracion_invitacion_minutos != valor_anterior:
            InvitationDurationAudit.objects.create(
                tipo=InvitationDurationAudit.TIPO_TERRENO,
                terreno=terreno,
                modificado_por=get_persona(self.request.user),
                modificado_por_username=self.request.user.username,
                valor_anterior=valor_anterior,
                valor_nuevo=terreno.duracion_invitacion_minutos,
            )

    @action(detail=True, methods=["patch"], url_path="duracion-invitacion")
    def duracion_invitacion(self, request, pk=None):
        """Permite al administrador del terreno ajustar la duración predeterminada de nuevas invitaciones."""
        terreno = self.get_object()
        serializer = TerrainDurationUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        valor_anterior = terreno.duracion_invitacion_minutos
        valor_nuevo = serializer.validated_data["duracion_invitacion_minutos"]
        terreno.duracion_invitacion_minutos = valor_nuevo
        terreno.save(update_fields=["duracion_invitacion_minutos"])

        auditoria = InvitationDurationAudit.objects.create(
            tipo=InvitationDurationAudit.TIPO_TERRENO,
            terreno=terreno,
            modificado_por=get_persona(request.user),
            modificado_por_username=request.user.username,
            valor_anterior=valor_anterior,
            valor_nuevo=valor_nuevo,
        )
        return Response(
            {
                "terreno": terreno.id,
                "codigo": terreno.codigo,
                "duracion_anterior": valor_anterior,
                "duracion_invitacion_minutos": valor_nuevo,
                "auditoria_id": auditoria.id,
            },
            status=status.HTTP_200_OK,
        )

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
    """Expone el CRUD protegido para las viviendas con filtrado por terreno, alcance y ordenamiento."""

    serializer_class = DwellingSerializer
    permission_classes = [IsAuthenticated, DwellingPermission]
    ordering_fields = ("id", "codigo_unidad", "tipo", "creado_en")
    ordering = ("id",)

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
    ordering_fields = ("id", "rol", "fecha_inicio", "creado_en")
    ordering = ("id",)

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


class TerrainWorkerViewSet(ModelViewSet):
    """Expone el CRUD de trabajadores vinculados a terrenos sin vivienda asociada."""

    serializer_class = TerrainWorkerSerializer
    permission_classes = [IsAuthenticated, TerrainWorkerPermission]
    ordering_fields = ("id", "cargo", "fecha_inicio", "creado_en")
    ordering = ("id",)

    def get_queryset(self):
        queryset = TerrainWorker.objects.select_related("persona", "terreno").order_by("id")
        terreno_id = self.request.query_params.get("terreno")
        if terreno_id:
            queryset = queryset.filter(terreno_id=terreno_id)

        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(persona=persona) | Q(terreno__administrador=persona)
            ).distinct()
        return queryset

    def perform_create(self, serializer):
        if not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            terreno = serializer.validated_data["terreno"]
            if persona is None or terreno.administrador_id != persona.id:
                raise PermissionDenied(
                    "Solo el administrador del terreno puede registrar trabajadores."
                )
        serializer.save()
