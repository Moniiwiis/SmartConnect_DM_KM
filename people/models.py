from django.conf import settings
from django.db import models


class Person(models.Model):
    """Persona participante del sistema SmartConnect vinculable opcionalmente a una cuenta Django."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="persona",
    )
    rut = models.CharField(max_length=20, unique=True)
    nombre_completo = models.CharField(max_length=120)
    correo = models.EmailField(unique=True)
    telefono = models.CharField(max_length=20, blank=True)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.nombre_completo} ({self.rut})"
