from django.db import models


class AccessPoint(models.Model):
    """Punto de acceso físico (puerta, portón o barrera) de un terreno o vivienda."""

    TIPO_PUERTA = "puerta"
    TIPO_PORTON = "porton"
    TIPO_BARRERA = "barrera"
    TIPO_CHOICES = [
        (TIPO_PUERTA, "Puerta"),
        (TIPO_PORTON, "Portón"),
        (TIPO_BARRERA, "Barrera"),
    ]

    terreno = models.ForeignKey(
        "properties.Terrain",
        on_delete=models.CASCADE,
        related_name="puntos_acceso",
    )
    vivienda = models.ForeignKey(
        "properties.Dwelling",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="puntos_acceso",
    )
    codigo = models.CharField(max_length=30, unique=True)
    nombre = models.CharField(max_length=120)
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    es_compartido = models.BooleanField(default=True)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        alcance = "Compartido" if self.es_compartido else f"Vivienda {self.vivienda_id}"
        return f"{self.nombre} ({self.codigo} · {alcance})"
