from django.db import models


class Terrain(models.Model):
    """Terreno o conjunto residencial administrado en SmartConnect."""

    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=120)
    direccion = models.CharField(max_length=200)
    administrador = models.ForeignKey(
        "people.Person",
        on_delete=models.PROTECT,
        related_name="terrenos_administrados",
    )
    duracion_invitacion_minutos = models.PositiveIntegerField(default=30)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.nombre} ({self.codigo})"


class Dwelling(models.Model):
    """Casa o departamento perteneciente a un terreno."""

    TIPO_CASA = "casa"
    TIPO_DEPARTAMENTO = "departamento"
    TIPO_CHOICES = [
        (TIPO_CASA, "Casa"),
        (TIPO_DEPARTAMENTO, "Departamento"),
    ]

    terreno = models.ForeignKey(
        Terrain,
        on_delete=models.CASCADE,
        related_name="viviendas",
    )
    codigo_unidad = models.CharField(max_length=30)
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    direccion_interna = models.CharField(max_length=150, blank=True)
    activa = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    personas = models.ManyToManyField(
        "people.Person",
        through="DwellingMembership",
        through_fields=("vivienda", "persona"),
        related_name="viviendas",
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["terreno", "codigo_unidad"],
                name="unique_unidad_por_terreno",
            )
        ]

    def __str__(self) -> str:
        return f"{self.codigo_unidad} - {self.terreno.nombre}"


class DwellingMembership(models.Model):
    """Tabla intermedia que resuelve la relación N:M entre Person y Dwelling con su rol."""

    ROL_PROPIETARIO_ADMIN = "propietario_administrador"
    ROL_PROPIETARIO = "propietario"
    ROL_ARRENDATARIO = "arrendatario"
    ROL_CONVIVIENTE = "conviviente"
    ROL_CHOICES = [
        (ROL_PROPIETARIO_ADMIN, "Propietario administrador"),
        (ROL_PROPIETARIO, "Propietario"),
        (ROL_ARRENDATARIO, "Arrendatario"),
        (ROL_CONVIVIENTE, "Conviviente"),
    ]

    persona = models.ForeignKey(
        "people.Person",
        on_delete=models.CASCADE,
        related_name="participaciones_vivienda",
    )
    vivienda = models.ForeignKey(
        Dwelling,
        on_delete=models.CASCADE,
        related_name="participaciones",
    )
    rol = models.CharField(max_length=30, choices=ROL_CHOICES)
    incorporado_por = models.ForeignKey(
        "people.Person",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="participaciones_incorporadas",
    )
    fecha_inicio = models.DateField()
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["persona", "vivienda"],
                name="unique_persona_por_vivienda",
            )
        ]

    def __str__(self) -> str:
        return f"{self.persona.nombre_completo} -> {self.vivienda} ({self.rol})"


class TerrainWorker(models.Model):
    """Vínculo laboral entre una persona y un terreno sin necesidad de vivienda asociada."""

    persona = models.ForeignKey(
        "people.Person",
        on_delete=models.CASCADE,
        related_name="trabajos_terreno",
    )
    terreno = models.ForeignKey(
        Terrain,
        on_delete=models.CASCADE,
        related_name="trabajadores",
    )
    cargo = models.CharField(max_length=80)
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField(null=True, blank=True)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["persona", "terreno"],
                name="unique_trabajador_por_terreno",
            )
        ]

    def __str__(self) -> str:
        return f"{self.persona.nombre_completo} - {self.cargo} ({self.terreno.codigo})"
