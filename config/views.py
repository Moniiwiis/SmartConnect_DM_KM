from django.conf import settings
from django.http import JsonResponse
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class ProjectInfoView(APIView):
    """Endpoint público informativo del proyecto (sin paginación)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(
            {
                "autor": settings.SMARTCONNECT_AUTHORS,
                "asignatura": "Programación Back End",
                "proyecto": "SmartConnect",
                "descripcion": (
                    "API RESTful para administración de terrenos, viviendas, "
                    "control de accesos por UID, móvil y QR, e historial trazable."
                ),
                "version": "1.0",
            }
        )


def json_404_handler(request, exception=None):
    """Manejador global 404 en formato JSON incluso con DEBUG=False."""
    return JsonResponse(
        {"detail": "La ruta o recurso solicitado no existe."},
        status=404,
    )


def json_500_handler(request):
    """Manejador global 500 en formato JSON para producción."""
    return JsonResponse(
        {"detail": "Error interno del servidor."},
        status=500,
    )
