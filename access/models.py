from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone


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


class AccessReader(models.Model):
    """Lector simulado vinculado a un punto de acceso y autenticado con credencial propia."""

    codigo = models.CharField(max_length=40, unique=True)
    punto_acceso = models.OneToOneField(
        AccessPoint,
        on_delete=models.CASCADE,
        related_name="lector",
    )
    nombre = models.CharField(max_length=120)
    clave_hash = models.CharField(max_length=255)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def establecer_clave(self, raw_secret: str) -> None:
        self.clave_hash = make_password(raw_secret)

    def verificar_clave(self, raw_secret: str) -> bool:
        return bool(raw_secret) and check_password(raw_secret, self.clave_hash)

    def __str__(self) -> str:
        return f"{self.codigo} -> {self.punto_acceso.codigo}"


class Credential(models.Model):
    """Credencial RFID (tarjeta o llavero) identificada por UID único y vinculada a su titular."""

    TIPO_TARJETA = "tarjeta_rfid"
    TIPO_LLAVERO = "llavero_rfid"
    TIPO_CHOICES = [
        (TIPO_TARJETA, "Tarjeta RFID"),
        (TIPO_LLAVERO, "Llavero RFID"),
    ]

    ESTADO_ACTIVA = "activa"
    ESTADO_BLOQUEADA = "bloqueada"
    ESTADO_INACTIVA = "inactiva"
    ESTADO_REVOCADA = "revocada"
    ESTADO_CHOICES = [
        (ESTADO_ACTIVA, "Activa"),
        (ESTADO_BLOQUEADA, "Bloqueada"),
        (ESTADO_INACTIVA, "Inactiva"),
        (ESTADO_REVOCADA, "Revocada"),
    ]

    persona = models.ForeignKey(
        "people.Person",
        on_delete=models.CASCADE,
        related_name="credenciales",
    )
    uid = models.CharField(max_length=50, unique=True)
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES, default=TIPO_TARJETA)
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default=ESTADO_ACTIVA)
    emitida_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.uid} ({self.persona.nombre_completo} · {self.estado})"


class AccessAuthorization(models.Model):
    """Regla de autorización vigente que habilita o restringe a una persona en un punto de acceso."""

    ORIGEN_VIVIENDA = "vivienda"
    ORIGEN_TRABAJO = "trabajo"
    ORIGEN_ADMIN = "administracion"
    ORIGEN_CHOICES = [
        (ORIGEN_VIVIENDA, "Residencia en vivienda"),
        (ORIGEN_TRABAJO, "Trabajador del terreno"),
        (ORIGEN_ADMIN, "Administración"),
    ]

    persona = models.ForeignKey(
        "people.Person",
        on_delete=models.CASCADE,
        related_name="autorizaciones_acceso",
    )
    punto_acceso = models.ForeignKey(
        AccessPoint,
        on_delete=models.CASCADE,
        related_name="autorizaciones",
    )
    origen = models.CharField(max_length=20, choices=ORIGEN_CHOICES)
    permitido = models.BooleanField(default=True)
    vigente_desde = models.DateTimeField(default=timezone.now)
    vigente_hasta = models.DateTimeField(null=True, blank=True)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["persona", "punto_acceso"],
                name="unique_autorizacion_persona_acceso",
            )
        ]

    def __str__(self) -> str:
        estado = "Permitido" if self.permitido else "Denegado"
        return f"{self.persona.nombre_completo} -> {self.punto_acceso.codigo} ({estado})"


class Invitation(models.Model):
    """Invitación temporal con código QR aleatorio de uso único para un punto de acceso."""

    ESTADO_VIGENTE = "vigente"
    ESTADO_UTILIZADA = "utilizada"
    ESTADO_REVOCADA = "revocada"
    ESTADO_VENCIDA = "vencida"
    ESTADO_CHOICES = [
        (ESTADO_VIGENTE, "Vigente"),
        (ESTADO_UTILIZADA, "Utilizada"),
        (ESTADO_REVOCADA, "Revocada"),
        (ESTADO_VENCIDA, "Vencida"),
    ]

    solicitante = models.ForeignKey(
        "people.Person",
        on_delete=models.CASCADE,
        related_name="invitaciones_emitidas",
    )
    punto_acceso = models.ForeignKey(
        AccessPoint,
        on_delete=models.CASCADE,
        related_name="invitaciones",
    )
    nombre_invitado = models.CharField(max_length=120)
    codigo_qr = models.CharField(max_length=64, unique=True)
    duracion_minutos = models.PositiveIntegerField()
    emitida_en = models.DateTimeField(default=timezone.now)
    vence_en = models.DateTimeField()
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default=ESTADO_VIGENTE)
    utilizada_en = models.DateTimeField(null=True, blank=True)
    revocada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-emitida_en", "-id"]

    def __str__(self) -> str:
        return f"Invitación #{self.id} para {self.nombre_invitado} ({self.estado})"


class InvitationDurationAudit(models.Model):
    """Auditoría de cambios de duración predeterminada del terreno o de invitaciones vigentes."""

    TIPO_TERRENO = "terreno_predeterminado"
    TIPO_INVITACION = "invitacion_vigente"
    TIPO_CHOICES = [
        (TIPO_TERRENO, "Duración predeterminada de terreno"),
        (TIPO_INVITACION, "Duración de invitación vigente"),
    ]

    tipo = models.CharField(max_length=30, choices=TIPO_CHOICES)
    terreno = models.ForeignKey(
        "properties.Terrain",
        on_delete=models.CASCADE,
        related_name="auditorias_duracion",
    )
    invitacion = models.ForeignKey(
        Invitation,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="auditorias_duracion",
    )
    modificado_por = models.ForeignKey(
        "people.Person",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cambios_duracion",
    )
    modificado_por_username = models.CharField(max_length=150, blank=True)
    valor_anterior = models.PositiveIntegerField()
    valor_nuevo = models.PositiveIntegerField()
    modificado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-modificado_en", "-id"]


class AccessAttempt(models.Model):
    """Registro histórico e inmutable de cada intento de apertura o acceso (UID, móvil o QR)."""

    RESULTADO_PERMITIDO = "permitido"
    RESULTADO_DENEGADO = "denegado"
    RESULTADO_CHOICES = [
        (RESULTADO_PERMITIDO, "Permitido"),
        (RESULTADO_DENEGADO, "Denegado"),
    ]

    MEDIO_UID = "uid"
    MEDIO_MOVIL = "movil"
    MEDIO_QR = "qr"
    MEDIO_CHOICES = [
        (MEDIO_UID, "Credencial UID"),
        (MEDIO_MOVIL, "Móvil"),
        (MEDIO_QR, "Invitación QR"),
    ]

    punto_acceso = models.ForeignKey(
        AccessPoint,
        on_delete=models.PROTECT,
        related_name="intentos",
    )
    persona = models.ForeignKey(
        "people.Person",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="intentos_acceso",
    )
    credencial = models.ForeignKey(
        Credential,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="intentos",
    )
    invitacion = models.ForeignKey(
        Invitation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="intentos",
    )
    solicitante = models.ForeignKey(
        "people.Person",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="intentos_invitados",
    )
    invitado_nombre = models.CharField(max_length=120, blank=True)
    medio = models.CharField(max_length=20, choices=MEDIO_CHOICES, default=MEDIO_MOVIL)
    resultado = models.CharField(max_length=20, choices=RESULTADO_CHOICES)
    motivo = models.CharField(max_length=200)
    apertura_simulada = models.BooleanField(default=False)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self) -> str:
        actor = self.persona.nombre_completo if self.persona else (self.invitado_nombre or "Sin identificar")
        return f"[{self.medio}/{self.resultado}] {actor} -> {self.punto_acceso.codigo} ({self.fecha:%Y-%m-%d %H:%M})"
