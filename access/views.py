from datetime import date, timedelta
from io import BytesIO
import secrets

from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
import qrcode
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed, NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from people.permissions import get_persona
from properties.models import DwellingMembership, TerrainWorker
from .models import (
    AccessAttempt,
    AccessAuthorization,
    AccessPoint,
    AccessReader,
    Credential,
    Invitation,
    InvitationDurationAudit,
)
from .permissions import (
    AccessAttemptPermission,
    AccessAuthorizationPermission,
    AccessPointPermission,
    CredentialPermission,
    InvitationPermission,
    ReaderDeviceAuthentication,
)
from .serializers import (
    AccessAttemptCreateSerializer,
    AccessAttemptSerializer,
    AccessAuthorizationSerializer,
    AccessPointSerializer,
    CredentialSerializer,
    InvitationCreateSerializer,
    InvitationDurationAuditSerializer,
    InvitationDurationUpdateSerializer,
    InvitationRedeemSerializer,
    InvitationSerializer,
    UidAccessAttemptSerializer,
)


class PublicInvitationThrottle(AnonRateThrottle):
    """Limita solicitudes repetidas al endpoint público de canje/consulta QR."""

    scope = "invitacion_publica"


def evaluar_intento_acceso(persona, punto_acceso: AccessPoint) -> tuple[str, str, bool]:
    """Evalúa si una persona tiene autorización activa para usar un punto de acceso."""
    if not punto_acceso.activo or not punto_acceso.terreno.activo:
        return (
            AccessAttempt.RESULTADO_DENEGADO,
            "El punto de acceso o el terreno se encuentra deshabilitado.",
            False,
        )

    ahora = timezone.now()
    hoy = ahora.date()
    autorizacion = AccessAuthorization.objects.filter(
        persona=persona,
        punto_acceso=punto_acceso,
        activo=True,
    ).first()

    if autorizacion is None:
        return (
            AccessAttempt.RESULTADO_DENEGADO,
            "La persona no cuenta con una autorización activa para este punto de acceso.",
            False,
        )

    if not autorizacion.permitido:
        return (
            AccessAttempt.RESULTADO_DENEGADO,
            "El acceso está explícitamente restringido para esta persona.",
            False,
        )

    if autorizacion.vigente_desde > ahora or (
        autorizacion.vigente_hasta is not None and autorizacion.vigente_hasta < ahora
    ):
        return (
            AccessAttempt.RESULTADO_DENEGADO,
            "La autorización se encuentra fuera de su rango de vigencia.",
            False,
        )

    if autorizacion.origen == AccessAuthorization.ORIGEN_TRABAJO:
        es_trabajador_vigente = (
            TerrainWorker.objects.filter(
                persona=persona,
                terreno=punto_acceso.terreno,
                activo=True,
                fecha_inicio__lte=hoy,
            )
            .filter(Q(fecha_fin__isnull=True) | Q(fecha_fin__gte=hoy))
            .exists()
        )
        if not es_trabajador_vigente:
            return (
                AccessAttempt.RESULTADO_DENEGADO,
                "El vínculo laboral en el terreno no se encuentra vigente.",
                False,
            )
        return (
            AccessAttempt.RESULTADO_PERMITIDO,
            "Autorización vigente como trabajador del terreno.",
            True,
        )

    if autorizacion.origen == AccessAuthorization.ORIGEN_VIVIENDA:
        if punto_acceso.vivienda_id is not None:
            reside_vigente = DwellingMembership.objects.filter(
                persona=persona,
                vivienda_id=punto_acceso.vivienda_id,
                activo=True,
            ).exists()
        else:
            reside_vigente = DwellingMembership.objects.filter(
                persona=persona,
                vivienda__terreno=punto_acceso.terreno,
                activo=True,
            ).exists()
        if not reside_vigente:
            return (
                AccessAttempt.RESULTADO_DENEGADO,
                "La participación en vivienda asociada al terreno no está activa.",
                False,
            )
        return (
            AccessAttempt.RESULTADO_PERMITIDO,
            "Autorización vigente por residencia en vivienda.",
            True,
        )

    if punto_acceso.terreno.administrador_id != persona.id:
        return (
            AccessAttempt.RESULTADO_DENEGADO,
            "La persona ya no administra este terreno.",
            False,
        )
    return (
        AccessAttempt.RESULTADO_PERMITIDO,
        "Autorización vigente como administrador del terreno.",
        True,
    )


def registrar_intento_movil(request) -> AccessAttempt:
    """Flujo compartido para solicitudes móviles autenticadas con JWT."""
    persona = get_persona(request.user)
    if persona is None:
        raise PermissionDenied(
            "La cuenta autenticada debe estar vinculada a una persona del dominio."
        )

    entrada = AccessAttemptCreateSerializer(data=request.data)
    entrada.is_valid(raise_exception=True)
    acceso_id = entrada.validated_data["acceso"]

    punto_acceso = (
        AccessPoint.objects.select_related("terreno", "vivienda")
        .filter(id=acceso_id)
        .first()
    )
    if punto_acceso is None:
        raise NotFound("El punto de acceso solicitado no existe.")

    resultado, motivo, apertura_simulada = evaluar_intento_acceso(persona, punto_acceso)
    return AccessAttempt.objects.create(
        punto_acceso=punto_acceso,
        persona=persona,
        medio=AccessAttempt.MEDIO_MOVIL,
        resultado=resultado,
        motivo=motivo,
        apertura_simulada=apertura_simulada,
    )


def _puede_invitar_en_acceso(persona, punto_acceso: AccessPoint) -> bool:
    """Verifica si un propietario administrador o administrador de terreno puede invitar a ese acceso."""
    if punto_acceso.terreno.administrador_id == persona.id:
        return True

    if punto_acceso.vivienda_id is not None:
        es_prop_admin = DwellingMembership.objects.filter(
            persona=persona,
            vivienda_id=punto_acceso.vivienda_id,
            rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
            activo=True,
        ).exists()
    else:
        es_prop_admin = DwellingMembership.objects.filter(
            persona=persona,
            vivienda__terreno=punto_acceso.terreno,
            rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
            activo=True,
        ).exists()

    if not es_prop_admin:
        return False

    resultado, _, _ = evaluar_intento_acceso(persona, punto_acceso)
    return resultado == AccessAttempt.RESULTADO_PERMITIDO


def _parse_iso_date(raw_value: str, param_name: str) -> date:
    try:
        return date.fromisoformat(raw_value)
    except ValueError as exc:
        raise ValidationError(
            {param_name: "Formato de fecha inválido. Usa YYYY-MM-DD."}
        ) from exc


class AccessPointViewSet(ModelViewSet):
    """Expone el CRUD protegido de puntos de acceso (puertas, portones, barreras)."""

    serializer_class = AccessPointSerializer
    permission_classes = [IsAuthenticated, AccessPointPermission]
    ordering_fields = ("id", "codigo", "nombre", "tipo", "creado_en")
    ordering = ("id",)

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


class CredentialViewSet(ModelViewSet):
    """Expone el CRUD protegido de credenciales RFID."""

    serializer_class = CredentialSerializer
    permission_classes = [IsAuthenticated, CredentialPermission]
    ordering_fields = ("id", "uid", "estado", "emitida_en")
    ordering = ("id",)

    def get_queryset(self):
        queryset = Credential.objects.select_related("persona").order_by("id")
        persona_id = self.request.query_params.get("persona")
        estado = self.request.query_params.get("estado")
        if persona_id:
            queryset = queryset.filter(persona_id=persona_id)
        if estado:
            queryset = queryset.filter(estado=estado)

        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(persona=persona)
                | Q(persona__participaciones_vivienda__vivienda__terreno__administrador=persona)
                | Q(persona__trabajos_terreno__terreno__administrador=persona)
            ).distinct()
        return queryset

    def perform_create(self, serializer):
        if not self.request.user.is_staff:
            persona_admin = get_persona(self.request.user)
            titular = serializer.validated_data["persona"]
            administra_titular = persona_admin is not None and (
                titular.participaciones_vivienda.filter(
                    vivienda__terreno__administrador=persona_admin,
                ).exists()
                or titular.trabajos_terreno.filter(
                    terreno__administrador=persona_admin,
                ).exists()
            )
            if not administra_titular:
                raise PermissionDenied(
                    "Solo el administrador de un terreno del titular puede emitir su credencial."
                )
        serializer.save()


class AccessAuthorizationViewSet(ModelViewSet):
    """Gestiona autorizaciones de acceso por persona y punto de acceso."""

    serializer_class = AccessAuthorizationSerializer
    permission_classes = [IsAuthenticated, AccessAuthorizationPermission]
    ordering_fields = ("id", "origen", "permitido", "vigente_desde")
    ordering = ("id",)

    def get_queryset(self):
        queryset = AccessAuthorization.objects.select_related(
            "persona",
            "punto_acceso__terreno",
        ).order_by("id")
        persona_id = self.request.query_params.get("persona")
        acceso_id = self.request.query_params.get("acceso")
        if persona_id:
            queryset = queryset.filter(persona_id=persona_id)
        if acceso_id:
            queryset = queryset.filter(punto_acceso_id=acceso_id)

        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(persona=persona) | Q(punto_acceso__terreno__administrador=persona)
            ).distinct()
        return queryset

    def perform_create(self, serializer):
        if not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            punto = serializer.validated_data["punto_acceso"]
            if persona is None or punto.terreno.administrador_id != persona.id:
                raise PermissionDenied(
                    "Solo el administrador del terreno puede crear autorizaciones en este acceso."
                )
        serializer.save()


class MobileAccessAttemptView(APIView):
    """POST /api/accesos/movil/: registra intento móvil autenticado por JWT."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        intento = registrar_intento_movil(request)
        return Response(AccessAttemptSerializer(intento).data, status=status.HTTP_201_CREATED)


class UidAccessAttemptView(APIView):
    """POST /api/accesos/uid/: autentica al lector simulado y evalúa la credencial UID."""

    authentication_classes = [ReaderDeviceAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        lector = request.lector
        entrada = UidAccessAttemptSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        uid = entrada.validated_data["uid"]
        acceso_solicitado = entrada.validated_data.get("acceso")

        if acceso_solicitado is not None and acceso_solicitado != lector.punto_acceso_id:
            raise PermissionDenied(
                "El lector autenticado no corresponde al punto de acceso indicado."
            )

        punto_acceso = lector.punto_acceso
        credencial = Credential.objects.select_related("persona").filter(uid=uid).first()

        if credencial is None:
            intento = AccessAttempt.objects.create(
                punto_acceso=punto_acceso,
                persona=None,
                credencial=None,
                medio=AccessAttempt.MEDIO_UID,
                resultado=AccessAttempt.RESULTADO_DENEGADO,
                motivo="Credencial UID desconocida.",
                apertura_simulada=False,
            )
            return Response(AccessAttemptSerializer(intento).data, status=status.HTTP_201_CREATED)

        if credencial.estado != Credential.ESTADO_ACTIVA:
            intento = AccessAttempt.objects.create(
                punto_acceso=punto_acceso,
                persona=credencial.persona,
                credencial=credencial,
                medio=AccessAttempt.MEDIO_UID,
                resultado=AccessAttempt.RESULTADO_DENEGADO,
                motivo=f"Credencial en estado '{credencial.estado}'.",
                apertura_simulada=False,
            )
            return Response(AccessAttemptSerializer(intento).data, status=status.HTTP_201_CREATED)

        resultado, motivo, apertura_simulada = evaluar_intento_acceso(
            credencial.persona,
            punto_acceso,
        )
        intento = AccessAttempt.objects.create(
            punto_acceso=punto_acceso,
            persona=credencial.persona,
            credencial=credencial,
            medio=AccessAttempt.MEDIO_UID,
            resultado=resultado,
            motivo=motivo,
            apertura_simulada=apertura_simulada,
        )
        return Response(AccessAttemptSerializer(intento).data, status=status.HTTP_201_CREATED)


class InvitationViewSet(ModelViewSet):
    """Gestiona invitaciones temporales con QR, ajuste de duración por admin y revocación."""

    serializer_class = InvitationSerializer
    permission_classes = [IsAuthenticated, InvitationPermission]
    http_method_names = ["get", "post", "patch", "head", "options"]
    ordering_fields = ("id", "emitida_en", "vence_en", "estado")
    ordering = ("-emitida_en", "-id")

    def get_queryset(self):
        queryset = Invitation.objects.select_related(
            "solicitante",
            "punto_acceso__terreno",
        ).order_by("-emitida_en", "-id")
        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            return queryset.filter(
                Q(solicitante=persona) | Q(punto_acceso__terreno__administrador=persona)
            ).distinct()
        return queryset

    def create(self, request, *args, **kwargs):
        persona = get_persona(request.user)
        if persona is None and not request.user.is_staff:
            raise PermissionDenied(
                "La cuenta autenticada debe estar vinculada a una persona del dominio."
            )

        entrada = InvitationCreateSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)

        punto_acceso = (
            AccessPoint.objects.select_related("terreno", "vivienda")
            .filter(id=entrada.validated_data["acceso"])
            .first()
        )
        if punto_acceso is None:
            raise NotFound("El punto de acceso solicitado no existe.")

        if not punto_acceso.activo or not punto_acceso.terreno.activo:
            raise ValidationError(
                {"acceso": "El punto de acceso o terreno no está habilitado para invitaciones."}
            )

        if not request.user.is_staff and not _puede_invitar_en_acceso(persona, punto_acceso):
            raise PermissionDenied(
                "Solo un propietario administrador autorizado para este acceso o el administrador del terreno puede invitar."
            )

        solicitante = persona if persona is not None else punto_acceso.terreno.administrador
        ahora = timezone.now()
        duracion = punto_acceso.terreno.duracion_invitacion_minutos

        invitacion = Invitation.objects.create(
            solicitante=solicitante,
            punto_acceso=punto_acceso,
            nombre_invitado=entrada.validated_data["nombre_invitado"],
            codigo_qr=secrets.token_urlsafe(24),
            duracion_minutos=duracion,
            emitida_en=ahora,
            vence_en=ahora + timedelta(minutes=duracion),
            estado=Invitation.ESTADO_VIGENTE,
        )
        salida = InvitationSerializer(invitacion, context={"request": request})
        return Response(salida.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="qr")
    def qr(self, request, pk=None):
        """Entrega la imagen PNG del código QR de la invitación solo a solicitante o admin."""
        invitacion = self.get_object()
        img = qrcode.make(invitacion.codigo_qr)
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        return HttpResponse(buffer.getvalue(), content_type="image/png")

    @action(detail=True, methods=["patch"], url_path="duracion")
    def duracion(self, request, pk=None):
        """Permite al administrador del terreno ajustar la duración de una invitación vigente."""
        invitacion = self.get_object()
        ahora = timezone.now()

        if invitacion.estado != Invitation.ESTADO_VIGENTE or invitacion.vence_en <= ahora:
            if invitacion.estado == Invitation.ESTADO_VIGENTE and invitacion.vence_en <= ahora:
                invitacion.estado = Invitation.ESTADO_VENCIDA
                invitacion.save(update_fields=["estado"])
            raise ValidationError(
                {"detail": "Solo se puede ajustar la duración de una invitación vigente no vencida."}
            )

        serializer = InvitationDurationUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        valor_anterior = invitacion.duracion_minutos
        valor_nuevo = serializer.validated_data["duracion_minutos"]
        invitacion.duracion_minutos = valor_nuevo
        invitacion.vence_en = invitacion.emitida_en + timedelta(minutes=valor_nuevo)
        invitacion.save(update_fields=["duracion_minutos", "vence_en"])

        auditoria = InvitationDurationAudit.objects.create(
            tipo=InvitationDurationAudit.TIPO_INVITACION,
            terreno=invitacion.punto_acceso.terreno,
            invitacion=invitacion,
            modificado_por=get_persona(request.user),
            modificado_por_username=request.user.username,
            valor_anterior=valor_anterior,
            valor_nuevo=valor_nuevo,
        )
        return Response(
            {
                "invitacion": InvitationSerializer(invitacion, context={"request": request}).data,
                "auditoria": InvitationDurationAuditSerializer(auditoria).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="revocar")
    def revocar(self, request, pk=None):
        """Revoca una invitación vigente sin reactivar invitaciones usadas, revocadas o vencidas."""
        invitacion = self.get_object()
        ahora = timezone.now()

        if invitacion.estado != Invitation.ESTADO_VIGENTE or invitacion.vence_en <= ahora:
            if invitacion.estado == Invitation.ESTADO_VIGENTE and invitacion.vence_en <= ahora:
                invitacion.estado = Invitation.ESTADO_VENCIDA
                invitacion.save(update_fields=["estado"])
            raise ValidationError(
                {"detail": "No se puede revocar una invitación utilizada, revocada o vencida."}
            )

        invitacion.estado = Invitation.ESTADO_REVOCADA
        invitacion.revocada_en = ahora
        invitacion.save(update_fields=["estado", "revocada_en"])
        return Response(
            InvitationSerializer(invitacion, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class PublicInvitationRedeemView(APIView):
    """Canje público sin JWT de invitaciones QR (uso único atómico) y pre-consulta sin consumo."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicInvitationThrottle]

    def get(self, request):
        codigo_qr = request.query_params.get("codigo_qr", "").strip()
        if not codigo_qr:
            raise ValidationError({"codigo_qr": "Debes indicar codigo_qr."})

        invitacion = Invitation.objects.filter(codigo_qr=codigo_qr).first()
        if invitacion is None:
            return Response({"valida": False, "estado": "desconocida"}, status=status.HTTP_200_OK)

        ahora = timezone.now()
        estado_actual = invitacion.estado
        if estado_actual == Invitation.ESTADO_VIGENTE and invitacion.vence_en <= ahora:
            estado_actual = Invitation.ESTADO_VENCIDA

        return Response(
            {
                "valida": estado_actual == Invitation.ESTADO_VIGENTE,
                "estado": estado_actual,
                "vence_en": invitacion.vence_en,
                "acceso": invitacion.punto_acceso_id,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        entrada = InvitationRedeemSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        codigo_qr = entrada.validated_data["codigo_qr"]
        acceso_id = entrada.validated_data["acceso"]

        punto_acceso = (
            AccessPoint.objects.select_related("terreno")
            .filter(id=acceso_id)
            .first()
        )
        if punto_acceso is None:
            raise NotFound("El punto de acceso solicitado no existe.")

        ahora = timezone.now()
        with transaction.atomic():
            invitacion = (
                Invitation.objects.select_for_update()
                .select_related("solicitante", "punto_acceso__terreno")
                .filter(codigo_qr=codigo_qr)
                .first()
            )

            if invitacion is None:
                intento = AccessAttempt.objects.create(
                    punto_acceso=punto_acceso,
                    persona=None,
                    medio=AccessAttempt.MEDIO_QR,
                    resultado=AccessAttempt.RESULTADO_DENEGADO,
                    motivo="Código de invitación desconocido.",
                    apertura_simulada=False,
                )
                return Response(
                    {
                        "intento_id": intento.id,
                        "resultado": intento.resultado,
                        "motivo": intento.motivo,
                    },
                    status=status.HTTP_201_CREATED,
                )

            motivo_rechazo = None
            if not punto_acceso.activo or not punto_acceso.terreno.activo:
                motivo_rechazo = "El punto de acceso o el terreno se encuentra deshabilitado."
            elif invitacion.punto_acceso_id != punto_acceso.id:
                motivo_rechazo = "La invitación no corresponde a este punto de acceso."
            elif invitacion.estado == Invitation.ESTADO_REVOCADA:
                motivo_rechazo = "La invitación fue revocada."
            elif invitacion.estado == Invitation.ESTADO_UTILIZADA:
                motivo_rechazo = "La invitación ya fue utilizada."
            elif invitacion.estado == Invitation.ESTADO_VENCIDA or invitacion.vence_en <= ahora:
                if invitacion.estado == Invitation.ESTADO_VIGENTE:
                    invitacion.estado = Invitation.ESTADO_VENCIDA
                    invitacion.save(update_fields=["estado"])
                motivo_rechazo = "La invitación se encuentra vencida."

            if motivo_rechazo is not None:
                intento = AccessAttempt.objects.create(
                    punto_acceso=punto_acceso,
                    persona=None,
                    invitacion=invitacion,
                    solicitante=invitacion.solicitante,
                    invitado_nombre=invitacion.nombre_invitado,
                    medio=AccessAttempt.MEDIO_QR,
                    resultado=AccessAttempt.RESULTADO_DENEGADO,
                    motivo=motivo_rechazo,
                    apertura_simulada=False,
                )
                return Response(
                    {
                        "intento_id": intento.id,
                        "resultado": intento.resultado,
                        "motivo": intento.motivo,
                    },
                    status=status.HTTP_201_CREATED,
                )

            actualizadas = Invitation.objects.filter(
                id=invitacion.id,
                estado=Invitation.ESTADO_VIGENTE,
                vence_en__gt=ahora,
            ).update(estado=Invitation.ESTADO_UTILIZADA, utilizada_en=ahora)

            if actualizadas != 1:
                intento = AccessAttempt.objects.create(
                    punto_acceso=punto_acceso,
                    persona=None,
                    invitacion=invitacion,
                    solicitante=invitacion.solicitante,
                    invitado_nombre=invitacion.nombre_invitado,
                    medio=AccessAttempt.MEDIO_QR,
                    resultado=AccessAttempt.RESULTADO_DENEGADO,
                    motivo="La invitación ya fue utilizada.",
                    apertura_simulada=False,
                )
                return Response(
                    {
                        "intento_id": intento.id,
                        "resultado": intento.resultado,
                        "motivo": intento.motivo,
                    },
                    status=status.HTTP_201_CREATED,
                )

            intento = AccessAttempt.objects.create(
                punto_acceso=punto_acceso,
                persona=None,
                invitacion=invitacion,
                solicitante=invitacion.solicitante,
                invitado_nombre=invitacion.nombre_invitado,
                medio=AccessAttempt.MEDIO_QR,
                resultado=AccessAttempt.RESULTADO_PERMITIDO,
                motivo="Invitación vigente",
                apertura_simulada=True,
            )
            return Response(
                {
                    "intento_id": intento.id,
                    "resultado": intento.resultado,
                    "motivo": intento.motivo,
                    "persona": {
                        "nombre": invitacion.nombre_invitado,
                        "tipo": "invitado",
                    },
                    "acceso": {
                        "id": punto_acceso.id,
                        "nombre": punto_acceso.nombre,
                    },
                    "invitacion_estado": Invitation.ESTADO_UTILIZADA,
                },
                status=status.HTTP_201_CREATED,
            )


class AccessAttemptViewSet(ModelViewSet):
    """Registra intentos de acceso móviles y expone historial paginado, ordenado y filtrable."""

    serializer_class = AccessAttemptSerializer
    permission_classes = [IsAuthenticated, AccessAttemptPermission]
    ordering_fields = ("id", "fecha", "resultado", "medio")
    ordering = ("-fecha", "-id")

    def get_queryset(self):
        queryset = AccessAttempt.objects.select_related(
            "persona",
            "solicitante",
            "credencial",
            "invitacion",
            "punto_acceso__terreno",
        )

        if self.action == "list" and not self.request.user.is_staff:
            persona = get_persona(self.request.user)
            if persona is None:
                return queryset.none()
            queryset = queryset.filter(
                Q(persona=persona)
                | Q(solicitante=persona)
                | Q(punto_acceso__terreno__administrador=persona)
            ).distinct()

        if self.action == "list":
            persona_id = self.request.query_params.get("persona")
            acceso_id = (
                self.request.query_params.get("acceso")
                or self.request.query_params.get("punto_acceso")
            )
            resultado = self.request.query_params.get("resultado")
            medio = self.request.query_params.get("medio")
            fecha_desde = self.request.query_params.get("fecha_desde")
            fecha_hasta = self.request.query_params.get("fecha_hasta")

            if persona_id:
                if not persona_id.isdigit():
                    raise ValidationError({"persona": "El identificador de persona debe ser numérico."})
                queryset = queryset.filter(persona_id=int(persona_id))
            if acceso_id:
                if not acceso_id.isdigit():
                    raise ValidationError({"acceso": "El identificador de acceso debe ser numérico."})
                queryset = queryset.filter(punto_acceso_id=int(acceso_id))
            if resultado:
                if resultado not in (
                    AccessAttempt.RESULTADO_PERMITIDO,
                    AccessAttempt.RESULTADO_DENEGADO,
                ):
                    raise ValidationError({"resultado": "Usa 'permitido' o 'denegado'."})
                queryset = queryset.filter(resultado=resultado)
            if medio:
                if medio not in (
                    AccessAttempt.MEDIO_UID,
                    AccessAttempt.MEDIO_MOVIL,
                    AccessAttempt.MEDIO_QR,
                ):
                    raise ValidationError({"medio": "Usa 'uid', 'movil' o 'qr'."})
                queryset = queryset.filter(medio=medio)
            if fecha_desde:
                queryset = queryset.filter(
                    fecha__date__gte=_parse_iso_date(fecha_desde, "fecha_desde")
                )
            if fecha_hasta:
                queryset = queryset.filter(
                    fecha__date__lte=_parse_iso_date(fecha_hasta, "fecha_hasta")
                )

        return queryset.order_by("-fecha", "-id")

    def create(self, request, *args, **kwargs):
        intento = registrar_intento_movil(request)
        return Response(self.get_serializer(intento).data, status=status.HTTP_201_CREATED)
