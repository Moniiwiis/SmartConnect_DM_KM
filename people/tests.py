from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Person

User = get_user_model()


class PersonJwtAndCrudTests(APITestCase):
    """Verifica JWT, permisos y CRUD del maestro Personas."""

    def setUp(self):
        self.staff_user = User.objects.create_user(
            username="staff_test",
            password="Password123!",
            is_staff=True,
        )
        self.user_1 = User.objects.create_user(
            username="persona_1",
            password="Password123!",
        )
        self.user_2 = User.objects.create_user(
            username="persona_2",
            password="Password123!",
        )
        self.persona_1 = Person.objects.create(
            user=self.user_1,
            rut="18.234.567-8",
            nombre_completo="Camila Rojas",
            correo="camila.rojas@smartconnect.cl",
            telefono="+56911112222",
        )
        self.persona_2 = Person.objects.create(
            user=self.user_2,
            rut="17.654.321-K",
            nombre_completo="Diego Morales",
            correo="diego.morales@smartconnect.cl",
        )

    def _autenticar(self, username: str, password: str = "Password123!") -> dict:
        resp = self.client.post(
            "/api/token/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
        return resp.data

    def test_requiere_token_jwt_y_permite_refresh(self):
        resp_unauth = self.client.get("/api/personas/")
        self.assertEqual(resp_unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        tokens = self._autenticar("persona_1")
        resp_ok = self.client.get("/api/personas/")
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_ok.data["results"]), 1)
        self.assertEqual(resp_ok.data["results"][0]["rut"], "18.234.567-8")

        resp_refresh = self.client.post(
            "/api/token/refresh/",
            {"refresh": tokens["refresh"]},
            format="json",
        )
        self.assertEqual(resp_refresh.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp_refresh.data)

    def test_usuario_comun_no_puede_ver_ni_eliminar_otra_persona(self):
        self._autenticar("persona_1")
        resp_forbidden = self.client.get(f"/api/personas/{self.persona_2.id}/")
        self.assertEqual(resp_forbidden.status_code, status.HTTP_403_FORBIDDEN)

        resp_create_forbidden = self.client.post(
            "/api/personas/",
            {
                "rut": "21.000.000-1",
                "nombre_completo": "No Autorizado",
                "correo": "no@smartconnect.cl",
            },
            format="json",
        )
        self.assertEqual(resp_create_forbidden.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_puede_ejecutar_crud_completo_persona(self):
        self._autenticar("staff_test")

        resp_create = self.client.post(
            "/api/personas/",
            {
                "rut": "19.111.222-3",
                "nombre_completo": "Matías Fuentes",
                "correo": "matias.fuentes@smartconnect.cl",
                "telefono": "+56933334444",
                "activo": True,
            },
            format="json",
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        persona_id = resp_create.data["id"]

        resp_put = self.client.put(
            f"/api/personas/{persona_id}/",
            {
                "rut": "19.111.222-3",
                "nombre_completo": "Matías Fuentes Pino",
                "correo": "matias.fuentes@smartconnect.cl",
                "telefono": "+56955556666",
                "activo": True,
            },
            format="json",
        )
        self.assertEqual(resp_put.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_put.data["nombre_completo"], "Matías Fuentes Pino")

        resp_patch = self.client.patch(
            f"/api/personas/{persona_id}/",
            {"telefono": "+56977778888"},
            format="json",
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_patch.data["telefono"], "+56977778888")

        resp_delete = self.client.delete(f"/api/personas/{persona_id}/")
        self.assertEqual(resp_delete.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            self.client.get(f"/api/personas/{persona_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
