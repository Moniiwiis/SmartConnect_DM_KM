from datetime import date

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from people.models import Person
from .models import Dwelling, DwellingMembership, Terrain

User = get_user_model()


class DwellingMembershipSecurityTests(APITestCase):
    """Verifica los CRUD de terrenos/viviendas, permisos por alcance y operación de asignación."""

    def setUp(self):
        self.staff_user = User.objects.create_user(
            username="staff_user",
            password="Password123!",
            is_staff=True,
        )
        self.user_camila = User.objects.create_user(
            username="camila_admin",
            password="Password123!",
        )
        self.user_diego = User.objects.create_user(
            username="diego_prop",
            password="Password123!",
        )
        self.user_valentina = User.objects.create_user(
            username="valentina_arr",
            password="Password123!",
        )

        self.camila = Person.objects.create(
            user=self.user_camila,
            rut="18.234.567-8",
            nombre_completo="Camila Rojas",
            correo="camila@smartconnect.cl",
        )
        self.diego = Person.objects.create(
            user=self.user_diego,
            rut="17.654.321-K",
            nombre_completo="Diego Morales",
            correo="diego@smartconnect.cl",
        )
        self.valentina = Person.objects.create(
            user=self.user_valentina,
            rut="19.876.543-1",
            nombre_completo="Valentina Soto",
            correo="valentina@smartconnect.cl",
        )
        self.tomas = Person.objects.create(
            rut="20.111.222-3",
            nombre_completo="Tomás Herrera",
            correo="tomas@smartconnect.cl",
        )

        self.terreno_1 = Terrain.objects.create(
            codigo="TER-001",
            nombre="Condominio Los Robles",
            direccion="Av. Los Robles 1250",
            administrador=self.camila,
        )
        self.terreno_2 = Terrain.objects.create(
            codigo="TER-002",
            nombre="Edificio Parque Norte",
            direccion="Av. Pedro Fontova 4520",
            administrador=self.valentina,
        )
        self.casa_12 = Dwelling.objects.create(
            terreno=self.terreno_1,
            codigo_unidad="Casa 12",
            tipo=Dwelling.TIPO_CASA,
            direccion_interna="Pasaje B",
        )
        self.depto_402 = Dwelling.objects.create(
            terreno=self.terreno_2,
            codigo_unidad="Depto 402",
            tipo=Dwelling.TIPO_DEPARTAMENTO,
            direccion_interna="Torre A",
        )

        # Diego es propietario_administrador en Casa 12 y arrendatario en Depto 402
        DwellingMembership.objects.create(
            persona=self.diego,
            vivienda=self.casa_12,
            rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
            fecha_inicio=date(2025, 3, 1),
        )
        DwellingMembership.objects.create(
            persona=self.valentina,
            vivienda=self.depto_402,
            rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
            fecha_inicio=date(2024, 11, 10),
        )
        DwellingMembership.objects.create(
            persona=self.diego,
            vivienda=self.depto_402,
            rol=DwellingMembership.ROL_ARRENDATARIO,
            incorporado_por=self.valentina,
            fecha_inicio=date(2026, 2, 1),
        )

    def _autenticar(self, username: str):
        resp = self.client.post(
            "/api/token/",
            {"username": username, "password": "Password123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")

    def test_terrenos_y_viviendas_sin_token_retorna_401(self):
        self.assertEqual(self.client.get("/api/terrenos/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get("/api/viviendas/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.get("/api/participaciones/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_admin_terreno_gestiona_su_terreno_y_recibe_403_en_terreno_ajeno(self):
        self._autenticar("camila_admin")

        # Camila administra TER-001 -> puede crear vivienda en TER-001
        resp_create = self.client.post(
            "/api/viviendas/",
            {
                "terreno": self.terreno_1.id,
                "codigo_unidad": "Casa 18",
                "tipo": "casa",
                "direccion_interna": "Pasaje C",
                "activa": True,
            },
            format="json",
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        vivienda_id = resp_create.data["id"]

        # Camila NO administra TER-002 -> recibe 403 al intentar crear o consultar Depto 402
        resp_forbidden_create = self.client.post(
            "/api/viviendas/",
            {
                "terreno": self.terreno_2.id,
                "codigo_unidad": "Depto 999",
                "tipo": "departamento",
            },
            format="json",
        )
        self.assertEqual(resp_forbidden_create.status_code, status.HTTP_403_FORBIDDEN)

        resp_forbidden_detail = self.client.get(f"/api/viviendas/{self.depto_402.id}/")
        self.assertEqual(resp_forbidden_detail.status_code, status.HTTP_403_FORBIDDEN)

        # Camila puede eliminar la vivienda creada en su propio terreno
        self.assertEqual(
            self.client.delete(f"/api/viviendas/{vivienda_id}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_operacion_negocio_asignar_persona_a_vivienda(self):
        # Caso válido: Diego es propietario_administrador de Casa 12 -> asigna a Tomás (201)
        self._autenticar("diego_prop")
        total_inicial = DwellingMembership.objects.count()

        resp_valido = self.client.post(
            "/api/participaciones/",
            {
                "persona": self.tomas.id,
                "vivienda": self.casa_12.id,
                "rol": "conviviente",
                "fecha_inicio": "2026-03-10",
                "activo": True,
            },
            format="json",
        )
        self.assertEqual(resp_valido.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_valido.data["incorporado_por"], self.diego.id)
        self.assertEqual(DwellingMembership.objects.count(), total_inicial + 1)

        # Caso rechazado por duplicidad: volver a asignar a Tomás en Casa 12 -> 400 y BD intacta
        resp_duplicado = self.client.post(
            "/api/participaciones/",
            {
                "persona": self.tomas.id,
                "vivienda": self.casa_12.id,
                "rol": "arrendatario",
                "fecha_inicio": "2026-03-11",
            },
            format="json",
        )
        self.assertEqual(resp_duplicado.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(DwellingMembership.objects.count(), total_inicial + 1)

        # Caso rechazado por autoridad: Diego solo es arrendatario en Depto 402 -> 403 y BD intacta
        resp_sin_autoridad = self.client.post(
            "/api/participaciones/",
            {
                "persona": self.tomas.id,
                "vivienda": self.depto_402.id,
                "rol": "conviviente",
                "fecha_inicio": "2026-03-12",
            },
            format="json",
        )
        self.assertEqual(resp_sin_autoridad.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(DwellingMembership.objects.count(), total_inicial + 1)

        # Caso rechazado por alcance distinto: Camila administra TER-001, no Casa 12 -> 403
        self._autenticar("camila_admin")
        resp_admin_terreno = self.client.post(
            "/api/participaciones/",
            {
                "persona": self.valentina.id,
                "vivienda": self.casa_12.id,
                "rol": "arrendatario",
                "fecha_inicio": "2026-03-12",
            },
            format="json",
        )
        self.assertEqual(resp_admin_terreno.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(DwellingMembership.objects.count(), total_inicial + 1)
