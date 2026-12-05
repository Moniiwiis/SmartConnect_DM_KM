from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from .models import (
    AccessAttempt,
    AccessAuthorization,
    AccessPoint,
    Credential,
    Invitation,
    InvitationDurationAudit,
)


class AccessPointSerializer(serializers.ModelSerializer):
    """Serializa y valida un punto de acceso físico (compartido o exclusivo de vivienda)."""

    terreno_nombre = serializers.CharField(source="terreno.nombre", read_only=True)
    vivienda_codigo = serializers.CharField(
        source="vivienda.codigo_unidad",
        read_only=True,
        default=None,
    )

    class Meta:
        model = AccessPoint
        fields = (
            "id",
            "terreno",
            "terreno_nombre",
            "vivienda",
            "vivienda_codigo",
            "codigo",
            "nombre",
            "tipo",
            "es_compartido",
            "activo",
            "creado_en",
        )
        read_only_fields = ("id", "creado_en", "terreno_nombre", "vivienda_codigo")

    def validate_nombre(self, value: str) -> str:
        limpio = value.strip()
        if len(limpio) < 3:
            raise serializers.ValidationError(
                "El nombre del punto de acceso debe tener al menos 3 caracteres."
            )
        return limpio

    def validate(self, attrs: dict) -> dict:
        terreno = attrs.get("terreno") or getattr(self.instance, "terreno", None)
        vivienda = attrs.get("vivienda", getattr(self.instance, "vivienda", None))
        es_compartido = attrs.get("es_compartido", getattr(self.instance, "es_compartido", True))

        if vivienda is not None:
            if terreno is not None and vivienda.terreno_id != terreno.id:
                raise serializers.ValidationError(
                    {"vivienda": "La vivienda seleccionada no pertenece al terreno indicado."}
                )
            if es_compartido:
                raise serializers.ValidationError(
                    {
                        "es_compartido": (
                            "Un punto de acceso asignado a una vivienda específica "
                            "debe tener es_compartido=false."
                        )
                    }
                )
        elif not es_compartido:
            raise serializers.ValidationError(
                {"vivienda": "Un punto de acceso no compartido debe asociarse a una vivienda."}
            )

        return attrs


class CredentialSerializer(serializers.ModelSerializer):
    """Serializa y valida credenciales RFID con UID único y estado permitido."""

    persona_nombre = serializers.CharField(source="persona.nombre_completo", read_only=True)

    class Meta:
        model = Credential
        fields = ("id", "persona", "persona_nombre", "uid", "tipo", "estado", "emitida_en")
        read_only_fields = ("id", "persona_nombre", "emitida_en")

    def validate_uid(self, value: str) -> str:
        limpio = value.strip()
        if len(limpio) < 3:
            raise serializers.ValidationError("El UID debe tener al menos 3 caracteres.")
        return limpio


class AccessAuthorizationSerializer(serializers.ModelSerializer):
    """Serializa las reglas de autorización vigentes por persona y punto de acceso."""

    persona_nombre = serializers.CharField(source="persona.nombre_completo", read_only=True)
    punto_acceso_codigo = serializers.CharField(source="punto_acceso.codigo", read_only=True)
    punto_acceso_nombre = serializers.CharField(source="punto_acceso.nombre", read_only=True)
    terreno_nombre = serializers.CharField(source="punto_acceso.terreno.nombre", read_only=True)

    class Meta:
        model = AccessAuthorization
        fields = (
            "id",
            "persona",
            "persona_nombre",
            "punto_acceso",
            "punto_acceso_codigo",
            "punto_acceso_nombre",
            "terreno_nombre",
            "origen",
            "permitido",
            "vigente_desde",
            "vigente_hasta",
            "activo",
            "creado_en",
        )
        read_only_fields = (
            "id",
            "creado_en",
            "persona_nombre",
            "punto_acceso_codigo",
            "punto_acceso_nombre",
            "terreno_nombre",
        )
        validators = [
            UniqueTogetherValidator(
                queryset=AccessAuthorization.objects.all(),
                fields=("persona", "punto_acceso"),
                message="Ya existe una autorización registrada para esta persona y punto de acceso.",
            )
        ]


class AccessAttemptCreateSerializer(serializers.Serializer):
    """Contrato de entrada móvil para solicitar acceso (solo recibe el id del acceso)."""

    acceso = serializers.IntegerField(min_value=1)


class UidAccessAttemptSerializer(serializers.Serializer):
    """Contrato de entrada del lector simulado para validar una credencial UID."""

    uid = serializers.CharField(min_length=3, max_length=50)
    acceso = serializers.IntegerField(min_value=1, required=False)

    def validate_uid(self, value: str) -> str:
        limpio = value.strip()
        if len(limpio) < 3:
            raise serializers.ValidationError("El UID debe tener al menos 3 caracteres.")
        return limpio


class InvitationCreateSerializer(serializers.Serializer):
    """Contrato de entrada para crear una invitación temporal (sin permitir imponer duración)."""

    nombre_invitado = serializers.CharField(max_length=120)
    acceso = serializers.IntegerField(min_value=1)

    def validate_nombre_invitado(self, value: str) -> str:
        limpio = value.strip()
        if len(limpio) < 3:
            raise serializers.ValidationError(
                "El nombre del invitado debe tener al menos 3 caracteres."
            )
        return limpio


class InvitationSerializer(serializers.ModelSerializer):
    """Serializa una invitación temporal incluyendo link_qr y codigo_qr para el solicitante."""

    acceso = serializers.IntegerField(source="punto_acceso_id", read_only=True)
    acceso_nombre = serializers.CharField(source="punto_acceso.nombre", read_only=True)
    solicitante_nombre = serializers.CharField(source="solicitante.nombre_completo", read_only=True)
    link_qr = serializers.SerializerMethodField()

    class Meta:
        model = Invitation
        fields = (
            "id",
            "nombre_invitado",
            "solicitante",
            "solicitante_nombre",
            "acceso",
            "acceso_nombre",
            "duracion_minutos",
            "emitida_en",
            "vence_en",
            "estado",
            "utilizada_en",
            "revocada_en",
            "link_qr",
            "codigo_qr",
        )
        read_only_fields = fields

    def get_link_qr(self, obj: Invitation) -> str:
        request = self.context.get("request")
        path = f"/api/invitaciones/{obj.id}/qr/"
        return request.build_absolute_uri(path) if request else path


class InvitationDurationUpdateSerializer(serializers.Serializer):
    """Valida el ajuste de duración de una invitación vigente."""

    duracion_minutos = serializers.IntegerField(min_value=1, max_value=1440)


class InvitationDurationAuditSerializer(serializers.ModelSerializer):
    """Expone el registro de auditoría de cambios de duración."""

    class Meta:
        model = InvitationDurationAudit
        fields = (
            "id",
            "tipo",
            "terreno",
            "invitacion",
            "modificado_por",
            "modificado_por_username",
            "valor_anterior",
            "valor_nuevo",
            "modificado_en",
        )
        read_only_fields = fields


class InvitationRedeemSerializer(serializers.Serializer):
    """Contrato público de canje QR sin JWT."""

    codigo_qr = serializers.CharField(min_length=4, max_length=64)
    acceso = serializers.IntegerField(min_value=1)

    def validate_codigo_qr(self, value: str) -> str:
        limpio = value.strip()
        if len(limpio) < 4:
            raise serializers.ValidationError("El código QR es inválido.")
        return limpio


class AccessAttemptSerializer(serializers.ModelSerializer):
    """Representa el registro histórico e inmutable de un intento de acceso (sin tokens ni QR)."""

    acceso = serializers.IntegerField(source="punto_acceso_id", read_only=True)
    acceso_codigo = serializers.CharField(source="punto_acceso.codigo", read_only=True)
    acceso_nombre = serializers.CharField(source="punto_acceso.nombre", read_only=True)
    terreno_id = serializers.IntegerField(source="punto_acceso.terreno_id", read_only=True)
    terreno_nombre = serializers.CharField(source="punto_acceso.terreno.nombre", read_only=True)
    persona_nombre = serializers.CharField(
        source="persona.nombre_completo",
        read_only=True,
        default=None,
    )
    solicitante_nombre = serializers.CharField(
        source="solicitante.nombre_completo",
        read_only=True,
        default=None,
    )

    class Meta:
        model = AccessAttempt
        fields = (
            "id",
            "acceso",
            "acceso_codigo",
            "acceso_nombre",
            "terreno_id",
            "terreno_nombre",
            "persona",
            "persona_nombre",
            "credencial",
            "invitacion",
            "solicitante",
            "solicitante_nombre",
            "invitado_nombre",
            "medio",
            "resultado",
            "motivo",
            "apertura_simulada",
            "fecha",
        )
        read_only_fields = fields
