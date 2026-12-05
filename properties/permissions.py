from rest_framework.permissions import BasePermission, SAFE_METHODS

from people.permissions import get_persona
from .models import Dwelling, DwellingMembership, Terrain


class TerrainPermission(BasePermission):
    """Solo staff crea terrenos; cada administrador gestiona sus terrenos asignados."""

    message = "No tienes permiso para operar sobre este terreno."

    def has_permission(self, request, view):
        if request.method == "POST":
            return bool(request.user and request.user.is_staff)
        return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        persona = get_persona(request.user)
        if persona is None:
            return False
        if request.method in SAFE_METHODS:
            return (
                obj.administrador_id == persona.id
                or obj.viviendas.filter(
                    participaciones__persona=persona,
                    participaciones__activo=True,
                ).exists()
            )
        return obj.administrador_id == persona.id


class DwellingPermission(BasePermission):
    """El administrador del terreno gestiona sus viviendas; residentes solo consultan las suyas."""

    message = "No tienes permiso para acceder o modificar esta vivienda."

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
        if request.method in SAFE_METHODS:
            return (
                obj.terreno.administrador_id == persona.id
                or obj.participaciones.filter(persona=persona, activo=True).exists()
            )
        return obj.terreno.administrador_id == persona.id


class DwellingMembershipPermission(BasePermission):
    """Solo un propietario administrador activo de la vivienda (o staff) puede asignar/modificar participaciones."""

    message = "Solo un propietario administrador activo de esta vivienda tiene autoridad para esta operación."

    def has_permission(self, request, view):
        if request.method == "POST" and not request.user.is_staff:
            persona = get_persona(request.user)
            if persona is None:
                return False
            vivienda_id = request.data.get("vivienda")
            if vivienda_id is not None:
                vivienda = Dwelling.objects.filter(id=vivienda_id).first()
                if vivienda is not None:
                    return DwellingMembership.objects.filter(
                        vivienda=vivienda,
                        persona=persona,
                        rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
                        activo=True,
                    ).exists()
        return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        persona = get_persona(request.user)
        if persona is None:
            return False
        es_prop_admin = DwellingMembership.objects.filter(
            vivienda=obj.vivienda,
            persona=persona,
            rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
            activo=True,
        ).exists()
        if request.method in SAFE_METHODS:
            return (
                obj.persona_id == persona.id
                or obj.vivienda.terreno.administrador_id == persona.id
                or es_prop_admin
            )
        return es_prop_admin


class TerrainWorkerPermission(BasePermission):
    """Solo el administrador del terreno (o staff) gestiona trabajadores; el trabajador consulta lo suyo."""

    message = "No tienes permiso para acceder o modificar este trabajador de terreno."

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
        if request.method in SAFE_METHODS:
            return obj.persona_id == persona.id or obj.terreno.administrador_id == persona.id
        return obj.terreno.administrador_id == persona.id
