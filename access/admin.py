from django.contrib import admin

from .models import (
    AccessAttempt,
    AccessAuthorization,
    AccessPoint,
    AccessReader,
    Credential,
    Invitation,
    InvitationDurationAudit,
)


@admin.register(AccessPoint)
class AccessPointAdmin(admin.ModelAdmin):
    list_display = ("id", "codigo", "nombre", "tipo", "terreno", "vivienda", "es_compartido", "activo")
    search_fields = ("codigo", "nombre", "terreno__nombre")
    list_filter = ("tipo", "es_compartido", "activo", "terreno")


@admin.register(AccessReader)
class AccessReaderAdmin(admin.ModelAdmin):
    list_display = ("id", "codigo", "nombre", "punto_acceso", "activo")
    search_fields = ("codigo", "nombre", "punto_acceso__codigo")
    list_filter = ("activo",)


@admin.register(Credential)
class CredentialAdmin(admin.ModelAdmin):
    list_display = ("id", "uid", "persona", "tipo", "estado", "emitida_en")
    search_fields = ("uid", "persona__nombre_completo", "persona__rut")
    list_filter = ("tipo", "estado")


@admin.register(AccessAuthorization)
class AccessAuthorizationAdmin(admin.ModelAdmin):
    list_display = ("id", "persona", "punto_acceso", "origen", "permitido", "activo")
    search_fields = ("persona__nombre_completo", "punto_acceso__codigo")
    list_filter = ("origen", "permitido", "activo")


@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre_invitado", "solicitante", "punto_acceso", "duracion_minutos", "estado", "vence_en")
    search_fields = ("nombre_invitado", "solicitante__nombre_completo", "punto_acceso__codigo")
    list_filter = ("estado",)
    readonly_fields = ("codigo_qr", "emitida_en")


@admin.register(InvitationDurationAudit)
class InvitationDurationAuditAdmin(admin.ModelAdmin):
    list_display = ("id", "tipo", "terreno", "invitacion", "modificado_por", "valor_anterior", "valor_nuevo", "modificado_en")
    list_filter = ("tipo",)


@admin.register(AccessAttempt)
class AccessAttemptAdmin(admin.ModelAdmin):
    list_display = ("id", "fecha", "medio", "persona", "invitado_nombre", "punto_acceso", "resultado", "motivo", "apertura_simulada")
    search_fields = ("persona__nombre_completo", "invitado_nombre", "punto_acceso__codigo", "motivo")
    list_filter = ("medio", "resultado", "apertura_simulada")
    readonly_fields = ("fecha",)
