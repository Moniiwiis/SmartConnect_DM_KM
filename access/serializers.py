from rest_framework import serializers

from .models import AccessPoint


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
