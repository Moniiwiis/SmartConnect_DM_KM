from django.db.models import ProtectedError, Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from .models import Person
from .permissions import PersonPermission, get_persona
from .serializers import PersonSerializer


class PersonViewSet(ModelViewSet):
    """Expone el CRUD protegido de Personas con filtrado por alcance, paginación y ordenamiento."""

    serializer_class = PersonSerializer
    permission_classes = [IsAuthenticated, PersonPermission]
    ordering_fields = ("id", "rut", "nombre_completo", "creado_en")
    ordering = ("id",)

    def get_queryset(self):
        queryset = (
            Person.objects.select_related("user")
            .prefetch_related(
                "participaciones_vivienda__vivienda__terreno",
                "terrenos_administrados",
            )
            .order_by("id")
        )
        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(id=persona.id)
                | Q(participaciones_vivienda__vivienda__terreno__administrador=persona)
                | Q(
                    participaciones_vivienda__vivienda__participaciones__persona=persona,
                    participaciones_vivienda__vivienda__participaciones__rol="propietario_administrador",
                    participaciones_vivienda__vivienda__participaciones__activo=True,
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
                        "No se puede eliminar la persona porque administra uno o más "
                        "terrenos registrados."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
