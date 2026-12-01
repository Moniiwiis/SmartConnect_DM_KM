from rest_framework.permissions import BasePermission, SAFE_METHODS

from people.permissions import get_persona
from properties.models import Terrain


class AccessPointPermission(BasePermission):
    """El administrador del terreno gestiona sus puntos de acceso; residentes consultan los permitidos."""

    message = "No tienes permiso para acceder o modificar este punto de acceso."

    def has_permission(self, request, view):
        if request.method == "POST" and not request.user.is_staff:
            persona = get_persona(request.user)
            if persona is None:
                return False
            terreno_id = request.data.get("terreno")
            if terreno_id is not None:
                terreno = Terrain.objects.filter(id=terreno_id).first()
                if terreno is not None and terreno.administrador_id != persona.id:
                    return False
        return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        persona = get_persona(request.user)
        if persona is None:
            return False

        if obj.terreno.administrador_id == persona.id:
            return True

        if request.method in SAFE_METHODS:
            participa_en_terreno = obj.terreno.viviendas.filter(
                participaciones__persona=persona,
                participaciones__activo=True,
            ).exists()
            if not participa_en_terreno:
                return False
            if obj.es_compartido:
                return True
            return (
                obj.vivienda is not None
                and obj.vivienda.participaciones.filter(persona=persona, activo=True).exists()
            )
        return False
