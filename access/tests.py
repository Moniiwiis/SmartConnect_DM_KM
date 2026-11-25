from datetime import date

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from people.models import Person
from properties.models import Dwelling, DwellingMembership, Terrain
from .models import AccessPoint

User = get_user_model()


class AccessPointCrudAndPermissionsTests(APITestCase):
    """Verifica el cuarto CRUD maestro (Puntos de acceso) con JWT y alcance por terreno/vivienda."""

    def setUp(self):
        self.user_admin = User.objects.create_user(
            username="admin_ter1",
            password="Password123!",
        )
        self.user_residente = User.objects.create_user(
            username="residente_c12",
            password="Password123!",
        )
        self.user_externo = User.objects.create_user(
            username="externo",
            password="Password123!",
        )

        self.admin_p = Person.objects.create(
            user=self.user_admin,
            rut="18.000.001-1",
            nombre_completo="Admin Terreno 1",
            correo="admin1@smartconnect.cl",
        )
        self.residente_p = Person.objects.create(
            user=self.user_residente,
            rut="18.000.002-2",
            nombre_completo="Residente Casa 12",
            correo="res12@smartconnect.cl",
        )
        self.externo_p = Person.objects.create(
            user=self.user_externo,
            rut="18.000.003-3",
            nombre_completo="Externo",
            correo="ext@smartconnect.cl",
        )

        self.terreno_1 = Terrain.objects.create(
            codigo="TER-001",
            nombre="Condominio Los Robles",
            direccion="Av. Los Robles 1250",
            administrador=self.admin_p,
        )
        self.casa_12 = Dwelling.objects.create(
            terreno=self.terreno_1,
            codigo_unidad="Casa 12",
            tipo=Dwelling.TIPO_CASA,
        )
        self.casa_14 = Dwelling.objects.create(
            terreno=self.terreno_1,
            codigo_unidad="Casa 14",
            tipo=Dwelling.TIPO_CASA,
        )
        DwellingMembership.objects.create(
            persona=self.residente_p,
            vivienda=self.casa_12,
            rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
            fecha_inicio=date(2025, 1, 1),
        )

        self.porton_compartido = AccessPoint.objects.create(
            terreno=self.terreno_1,
            vivienda=None,
            codigo="PA-01",
            nombre="Portón Principal",
            tipo=AccessPoint.TIPO_PORTON,
            es_compartido=True,
        )
        self.puerta_c14 = AccessPoint.objects.create(
            terreno=self.terreno_1,
            vivienda=self.casa_14,
            codigo="PA-C14",
            nombre="Puerta Casa 14",
            tipo=AccessPoint.TIPO_PUERTA,
            es_compartido=False,
        )

    def _autenticar(self, username: str):
        resp = self.client.post(
            "/api/token/",
            {"username": username, "password": "Password123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")

    def test_requiere_jwt_en_puntos_acceso(self):
        self.assertEqual(
            self.client.get("/api/puntos-acceso/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_crud_completo_admin_terreno_y_validaciones(self):
        self._autenticar("admin_ter1")

        # Crear puerta exclusiva para Casa 12
        resp_create = self.client.post(
            "/api/puntos-acceso/",
            {
                "terreno": self.terreno_1.id,
                "vivienda": self.casa_12.id,
                "codigo": "PA-C12",
                "nombre": "Puerta Casa 12",
                "tipo": "puerta",
                "es_compartido": False,
                "activo": True,
            },
            format="json",
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        pa_id = resp_create.data["id"]

        # Actualizar nombre con PATCH
        resp_patch = self.client.patch(
            f"/api/puntos-acceso/{pa_id}/",
            {"nombre": "Puerta Principal Casa 12"},
            format="json",
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_patch.data["nombre"], "Puerta Principal Casa 12")

        # Validación incoherente: vivienda asignada pero es_compartido=True -> 400
        resp_bad = self.client.post(
            "/api/puntos-acceso/",
            {
                "terreno": self.terreno_1.id,
                "vivienda": self.casa_12.id,
                "codigo": "PA-BAD",
                "nombre": "Invalido",
                "tipo": "puerta",
                "es_compartido": True,
            },
            format="json",
        )
        self.assertEqual(resp_bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Eliminar
        self.assertEqual(
            self.client.delete(f"/api/puntos-acceso/{pa_id}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertEqual(
            self.client.get(f"/api/puntos-acceso/{pa_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_residente_ve_compartido_pero_no_puerta_ajena_ni_puede_crear(self):
        self._autenticar("residente_c12")

        resp_list = self.client.get("/api/puntos-acceso/")
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        codigos = [item["codigo"] for item in resp_list.data]
        self.assertIn("PA-01", codigos)
        self.assertNotIn("PA-C14", codigos)

        # Acceso a puerta de otra vivienda -> 403
        self.assertEqual(
            self.client.get(f"/api/puntos-acceso/{self.puerta_c14.id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Residente intenta crear punto de acceso -> 403
        resp_create = self.client.post(
            "/api/puntos-acceso/",
            {
                "terreno": self.terreno_1.id,
                "vivienda": None,
                "codigo": "PA-NO",
                "nombre": "No Permitido",
                "tipo": "barrera",
                "es_compartido": True,
            },
            format="json",
        )
        self.assertEqual(resp_create.status_code, status.HTTP_403_FORBIDDEN)
