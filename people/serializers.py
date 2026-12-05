from rest_framework import serializers

from .models import Person


class PersonSerializer(serializers.ModelSerializer):
    """Serializa los datos de Person junto a su usuario vinculado, viviendas y terrenos administrados."""

    username = serializers.CharField(source="user.username", read_only=True, default=None)
    viviendas_asociadas = serializers.SerializerMethodField()
    terrenos_administrados = serializers.SerializerMethodField()

    class Meta:
        model = Person
        fields = (
            "id",
            "user",
            "username",
            "rut",
            "nombre_completo",
            "correo",
            "telefono",
            "activo",
            "creado_en",
            "terrenos_administrados",
            "viviendas_asociadas",
        )
        read_only_fields = (
            "id",
            "username",
            "creado_en",
            "terrenos_administrados",
            "viviendas_asociadas",
        )

    def validate_nombre_completo(self, value: str) -> str:
        limpio = value.strip()
        if len(limpio) < 3:
            raise serializers.ValidationError(
                "El nombre completo debe tener al menos 3 caracteres."
            )
        return limpio

    def get_viviendas_asociadas(self, obj: Person) -> list[dict]:
        return [
            {
                "participacion_id": participacion.id,
                "vivienda_id": participacion.vivienda_id,
                "codigo_unidad": participacion.vivienda.codigo_unidad,
                "tipo": participacion.vivienda.tipo,
                "terreno_id": participacion.vivienda.terreno_id,
                "terreno": participacion.vivienda.terreno.nombre,
                "rol": participacion.rol,
                "activo": participacion.activo,
            }
            for participacion in obj.participaciones_vivienda.all()
        ]

    def get_terrenos_administrados(self, obj: Person) -> list[dict]:
        return [
            {
                "id": terreno.id,
                "codigo": terreno.codigo,
                "nombre": terreno.nombre,
            }
            for terreno in obj.terrenos_administrados.all()
        ]
