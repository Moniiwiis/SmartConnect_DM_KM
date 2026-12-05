from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission, SAFE_METHODS

from people.permissions import get_persona
from properties.models import Terrain


class ReaderDeviceAuthentication(BaseAuthentication):
    """Autentica lectores RFID simulados mediante headers X-Reader-Code y X-Reader-Token."""

    def authenticate(self, request):
        from .models import AccessReader

        reader_code = request.headers.get("X-Reader-Code", "").strip()
        reader_token = request.headers.get("X-Reader-Token", "").strip()

        if not reader_code or not reader_token:
            raise AuthenticationFailed(
                "Autenticación de lector requerida (headers X-Reader-Code y X-Reader-Token)."
            )

        lector = (
            AccessReader.objects.select_related("punto_acceso__terreno", "punto_acceso__vivienda")
            .filter(codigo=reader_code, activo=True)
            .first()
        )
        if lector is None or not lector.verificar_clave(reader_token):
            raise AuthenticationFailed("Credenciales de lector inválidas o lector deshabilitado.")

        request.lector = lector
        return (None, lector)

    def authenticate_header(self, request):
        return 'Reader realm="smartconnect"'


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


class CredentialPermission(BasePermission):
    """Staff o administrador de terreno gestiona credenciales; cada titular consulta las suyas."""

    message = "No tienes permiso para acceder o modificar esta credencial RFID."

    def has_permission(self, request, view):
        if request.method == "POST" and not request.user.is_staff:
            persona = get_persona(request.user)
            if persona is None or not persona.terrenos_administrados.exists():
                return False
        return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        persona = get_persona(request.user)
        if persona is None:
            return False

        administra_titular = obj.persona.participaciones_vivienda.filter(
            vivienda__terreno__administrador=persona,
        ).exists() or obj.persona.trabajos_terreno.filter(
            terreno__administrador=persona,
        ).exists()

        if request.method in SAFE_METHODS:
            return obj.persona_id == persona.id or administra_titular
        return administra_titular


class AccessAuthorizationPermission(BasePermission):
    """Solo staff o administrador del terreno gestiona autorizaciones; cada persona consulta las suyas."""

    message = "No tienes permiso para gestionar esta autorización de acceso."

    def has_permission(self, request, view):
        if request.method == "POST" and not request.user.is_staff:
            persona = get_persona(request.user)
            if persona is None:
                return False
            punto_id = request.data.get("punto_acceso")
            if punto_id is not None:
                from .models import AccessPoint

                punto = AccessPoint.objects.select_related("terreno").filter(id=punto_id).first()
                if punto is not None and punto.terreno.administrador_id != persona.id:
                    return False
        return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        persona = get_persona(request.user)
        if persona is None:
            return False
        if request.method in SAFE_METHODS:
            return obj.persona_id == persona.id or obj.punto_acceso.terreno.administrador_id == persona.id
        return obj.punto_acceso.terreno.administrador_id == persona.id


class InvitationPermission(BasePermission):
    """Controla creación, consulta, QR, revocación y ajuste exclusivo por administrador del terreno."""

    message = "No tienes permiso para operar sobre esta invitación."

    def has_permission(self, request, view):
        if request.method == "POST" and getattr(view, "action", None) == "create":
            if request.user.is_staff:
                return True
            return get_persona(request.user) is not None
        return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        persona = get_persona(request.user)
        if persona is None:
            return False

        es_admin_terreno = obj.punto_acceso.terreno.administrador_id == persona.id
        es_solicitante = obj.solicitante_id == persona.id

        if getattr(view, "action", None) == "duracion":
            return es_admin_terreno

        return es_admin_terreno or es_solicitante


class AccessAttemptPermission(BasePermission):
    """Exige persona vinculada para intentar acceso; impide alterar historial y limita consultas."""

    message = "No tienes permiso para consultar o alterar este registro de acceso."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        if request.method == "POST":
            return get_persona(request.user) is not None
        return bool(request.user and request.user.is_staff)

    def has_object_permission(self, request, view, obj):
        if request.method not in SAFE_METHODS:
            return bool(request.user and request.user.is_staff)
        if request.user.is_staff:
            return True
        persona = get_persona(request.user)
        if persona is None:
            return False
        return (
            obj.persona_id == persona.id
            or obj.solicitante_id == persona.id
            or obj.punto_acceso.terreno.administrador_id == persona.id
        )
