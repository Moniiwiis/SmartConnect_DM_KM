from rest_framework.permissions import BasePermission, SAFE_METHODS


def get_persona(user):
    """Retorna la instancia de Person vinculada a un usuario autenticado, o None."""
    if not user or not user.is_authenticated:
        return None
    return getattr(user, "persona", None)


class PersonPermission(BasePermission):
    """Controla el acceso al maestro Personas según el alcance del usuario autenticado."""

    message = "No tienes permiso para acceder o modificar esta persona."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS or request.user.is_staff:
            return True
        if request.method == "POST":
            persona = get_persona(request.user)
            if persona is None:
                return False
            es_admin_terreno = persona.terrenos_administrados.exists()
            es_prop_admin = persona.participaciones_vivienda.filter(
                rol="propietario_administrador",
                activo=True,
            ).exists()
            return es_admin_terreno or es_prop_admin
        return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        persona = get_persona(request.user)
        if persona is None:
            return False
        if request.method == "DELETE":
            return False

        es_misma_persona = obj.id == persona.id
        administra_terreno_de_obj = obj.participaciones_vivienda.filter(
            vivienda__terreno__administrador=persona,
        ).exists()
        administra_vivienda_de_obj = obj.participaciones_vivienda.filter(
            vivienda__participaciones__persona=persona,
            vivienda__participaciones__rol="propietario_administrador",
            vivienda__participaciones__activo=True,
        ).exists()

        if request.method in SAFE_METHODS:
            return es_misma_persona or administra_terreno_de_obj or administra_vivienda_de_obj
        return es_misma_persona or administra_terreno_de_obj
