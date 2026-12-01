from django.db.models import Q
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet

from people.permissions import get_persona
from .models import AccessPoint
from .permissions import AccessPointPermission
from .serializers import AccessPointSerializer


class AccessPointViewSet(ModelViewSet):
    """Expone el CRUD protegido de puntos de acceso (puertas, portones, barreras)."""

    serializer_class = AccessPointSerializer
    permission_classes = [IsAuthenticated, AccessPointPermission]

    def get_queryset(self):
        queryset = AccessPoint.objects.select_related("terreno", "vivienda").order_by("id")
        terreno_id = self.request.query_params.get("terreno")
        vivienda_id = self.request.query_params.get("vivienda")
        if terreno_id:
            queryset = queryset.filter(terreno_id=terreno_id)
        if vivienda_id:
            queryset = queryset.filter(vivienda_id=vivienda_id)

        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(terreno__administrador=persona)
                | (
                    Q(
                        terreno__viviendas__participaciones__persona=persona,
                        terreno__viviendas__participaciones__activo=True,
                    )
                    & (
                        Q(es_compartido=True)
                        | Q(
                            vivienda__participaciones__persona=persona,
                            vivienda__participaciones__activo=True,
                        )
                    )
                )
            ).distinct()
        return queryset

    def perform_create(self, serializer):
        if not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            terreno = serializer.validated_data["terreno"]
            if persona is None or terreno.administrador_id != persona.id:
                raise PermissionDenied(
                    "Solo el administrador del terreno puede crear puntos de acceso."
                )
        serializer.save()

    def perform_update(self, serializer):
        if not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            terreno = serializer.validated_data.get("terreno", serializer.instance.terreno)
            if persona is None or terreno.administrador_id != persona.id:
                raise PermissionDenied(
                    "No tienes permiso para mover el punto de acceso a ese terreno."
                )
        serializer.save()
