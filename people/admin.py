from django.contrib import admin

from .models import Person


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("id", "rut", "nombre_completo", "correo", "user", "activo")
    search_fields = ("rut", "nombre_completo", "correo", "user__username")
    list_filter = ("activo",)
    autocomplete_fields = ("user",)
