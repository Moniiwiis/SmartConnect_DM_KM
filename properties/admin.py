from django.contrib import admin

from .models import Dwelling, DwellingMembership, Terrain


@admin.register(Terrain)
class TerrainAdmin(admin.ModelAdmin):
    list_display = ("id", "codigo", "nombre", "administrador", "activo")
    search_fields = ("codigo", "nombre")
    list_filter = ("activo",)


@admin.register(Dwelling)
class DwellingAdmin(admin.ModelAdmin):
    list_display = ("id", "codigo_unidad", "tipo", "terreno", "activa")
    search_fields = ("codigo_unidad", "terreno__nombre")
    list_filter = ("tipo", "activa", "terreno")


@admin.register(DwellingMembership)
class DwellingMembershipAdmin(admin.ModelAdmin):
    list_display = ("id", "persona", "vivienda", "rol", "incorporado_por", "activo")
    search_fields = ("persona__nombre_completo", "vivienda__codigo_unidad")
    list_filter = ("rol", "activo")
