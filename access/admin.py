from django.contrib import admin

from .models import AccessPoint


@admin.register(AccessPoint)
class AccessPointAdmin(admin.ModelAdmin):
    list_display = ("id", "codigo", "nombre", "tipo", "terreno", "vivienda", "es_compartido", "activo")
    search_fields = ("codigo", "nombre", "terreno__nombre")
    list_filter = ("tipo", "es_compartido", "activo", "terreno")
