from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from .models import Dwelling, DwellingMembership, Terrain, TerrainWorker


class TerrainSerializer(serializers.ModelSerializer):
    """Serializa un Terreno residencial junto al nombre de su administrador y duración QR."""

    administrador_nombre = serializers.CharField(
        source="administrador.nombre_completo",
        read_only=True,
    )

    class Meta:
        model = Terrain
        fields = (
            "id",
            "codigo",
            "nombre",
            "direccion",
            "administrador",
            "administrador_nombre",
            "duracion_invitacion_minutos",
            "activo",
            "creado_en",
        )
        read_only_fields = ("id", "creado_en", "administrador_nombre")

    def validate_nombre(self, value: str) -> str:
        limpio = value.strip()
        if len(limpio) < 3:
            raise serializers.ValidationError(
                "El nombre del terreno debe tener al menos 3 caracteres."
            )
        return limpio

    def validate_duracion_invitacion_minutos(self, value: int) -> int:
        if value < 1 or value > 1440:
            raise serializers.ValidationError(
                "La duración de invitación debe estar entre 1 y 1440 minutos."
            )
        return value


class TerrainDurationUpdateSerializer(serializers.Serializer):
    """Valida el ajuste de duración predeterminada de invitaciones de un terreno."""

    duracion_invitacion_minutos = serializers.IntegerField(min_value=1, max_value=1440)


class MembershipSummarySerializer(serializers.ModelSerializer):
    """Resumen de los participantes vinculados a una vivienda."""

    persona_nombre = serializers.CharField(source="persona.nombre_completo", read_only=True)
    persona_rut = serializers.CharField(source="persona.rut", read_only=True)

    class Meta:
        model = DwellingMembership
        fields = ("id", "persona", "persona_nombre", "persona_rut", "rol", "fecha_inicio", "activo")


class DwellingSerializer(serializers.ModelSerializer):
    """Serializa una Vivienda (casa o departamento) y sus participaciones asociadas."""

    terreno_nombre = serializers.CharField(source="terreno.nombre", read_only=True)
    participaciones = MembershipSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Dwelling
        fields = (
            "id",
            "terreno",
            "terreno_nombre",
            "codigo_unidad",
            "tipo",
            "direccion_interna",
            "activa",
            "creado_en",
            "participaciones",
        )
        read_only_fields = ("id", "creado_en", "terreno_nombre", "participaciones")
        validators = [
            UniqueTogetherValidator(
                queryset=Dwelling.objects.all(),
                fields=("terreno", "codigo_unidad"),
                message="Ya existe una vivienda con ese código de unidad en este terreno.",
            )
        ]


class DwellingMembershipSerializer(serializers.ModelSerializer):
    """Serializa y valida el vínculo Person–Dwelling con su rol de participación."""

    persona_nombre = serializers.CharField(source="persona.nombre_completo", read_only=True)
    vivienda_codigo = serializers.CharField(source="vivienda.codigo_unidad", read_only=True)
    terreno_nombre = serializers.CharField(source="vivienda.terreno.nombre", read_only=True)
    incorporado_por_nombre = serializers.CharField(
        source="incorporado_por.nombre_completo",
        read_only=True,
        default=None,
    )

    class Meta:
        model = DwellingMembership
        fields = (
            "id",
            "persona",
            "persona_nombre",
            "vivienda",
            "vivienda_codigo",
            "terreno_nombre",
            "rol",
            "incorporado_por",
            "incorporado_por_nombre",
            "fecha_inicio",
            "activo",
            "creado_en",
        )
        read_only_fields = (
            "id",
            "creado_en",
            "persona_nombre",
            "vivienda_codigo",
            "terreno_nombre",
            "incorporado_por_nombre",
        )
        validators = [
            UniqueTogetherValidator(
                queryset=DwellingMembership.objects.all(),
                fields=("persona", "vivienda"),
                message="Esta persona ya tiene una participación registrada en esta vivienda.",
            )
        ]

    def validate(self, attrs: dict) -> dict:
        vivienda = attrs.get("vivienda") or getattr(self.instance, "vivienda", None)
        incorporado_por = attrs.get(
            "incorporado_por",
            getattr(self.instance, "incorporado_por", None),
        )

        if incorporado_por is not None and vivienda is not None:
            es_propietario_admin = DwellingMembership.objects.filter(
                vivienda=vivienda,
                persona=incorporado_por,
                rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
                activo=True,
            ).exists()
            if not es_propietario_admin:
                raise serializers.ValidationError(
                    {
                        "incorporado_por": (
                            "Solo un propietario administrador activo de esta vivienda "
                            "puede incorporar o asignar a otras personas."
                        )
                    }
                )
        return attrs


class TerrainWorkerSerializer(serializers.ModelSerializer):
    """Serializa el vínculo laboral entre una persona y un terreno sin vivienda asociada."""

    persona_nombre = serializers.CharField(source="persona.nombre_completo", read_only=True)
    terreno_nombre = serializers.CharField(source="terreno.nombre", read_only=True)

    class Meta:
        model = TerrainWorker
        fields = (
            "id",
            "persona",
            "persona_nombre",
            "terreno",
            "terreno_nombre",
            "cargo",
            "fecha_inicio",
            "fecha_fin",
            "activo",
            "creado_en",
        )
        read_only_fields = ("id", "creado_en", "persona_nombre", "terreno_nombre")
        validators = [
            UniqueTogetherValidator(
                queryset=TerrainWorker.objects.all(),
                fields=("persona", "terreno"),
                message="Esta persona ya está registrada como trabajadora de este terreno.",
            )
        ]

    def validate_cargo(self, value: str) -> str:
        limpio = value.strip()
        if len(limpio) < 3:
            raise serializers.ValidationError("El cargo debe tener al menos 3 caracteres.")
        return limpio
