from datetime import date, datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from people.models import Person
from properties.models import Dwelling, DwellingMembership, Terrain, TerrainWorker
from .models import (
    AccessAttempt,
    AccessAuthorization,
    AccessPoint,
    AccessReader,
    Credential,
    Invitation,
    InvitationDurationAudit,
)

User = get_user_model()


class AccessPointCrudAndPermissionsTests(APITestCase):
    """Verifica el cuarto CRUD maestro (Puntos de acceso) con JWT y alcance por terreno/vivienda."""

    def setUp(self):
        self.user_admin = User.objects.create_user(username="admin_ter1", password="Password123!")
        self.user_residente = User.objects.create_user(username="residente_c12", password="Password123!")
        self.user_externo = User.objects.create_user(username="externo", password="Password123!")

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

        resp_patch = self.client.patch(
            f"/api/puntos-acceso/{pa_id}/",
            {"nombre": "Puerta Principal Casa 12"},
            format="json",
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_patch.data["nombre"], "Puerta Principal Casa 12")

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
        codigos = [item["codigo"] for item in resp_list.data["results"]]
        self.assertIn("PA-01", codigos)
        self.assertNotIn("PA-C14", codigos)

        self.assertEqual(
            self.client.get(f"/api/puntos-acceso/{self.puerta_c14.id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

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


class AccessAttemptsAndSeedTests(APITestCase):
    """Verifica /api/info/, semillas, UID, móvil, QR configurable, orden y handler404."""

    def setUp(self):
        self.user_admin = User.objects.create_user(username="camila_t", password="Password123!")
        self.user_res = User.objects.create_user(username="diego_t", password="Password123!")
        self.user_arr = User.objects.create_user(username="arr_t", password="Password123!")
        self.user_trab = User.objects.create_user(username="trab_t", password="Password123!")
        self.user_sin_persona = User.objects.create_user(username="sin_persona", password="Password123!")

        self.admin_p = Person.objects.create(
            user=self.user_admin,
            rut="11.111.111-1",
            nombre_completo="Camila Admin",
            correo="camila.t@smartconnect.cl",
        )
        self.res_p = Person.objects.create(
            user=self.user_res,
            rut="22.222.222-2",
            nombre_completo="Diego Residente",
            correo="diego.t@smartconnect.cl",
        )
        self.arr_p = Person.objects.create(
            user=self.user_arr,
            rut="44.444.444-4",
            nombre_completo="Ana Arrendataria",
            correo="ana.t@smartconnect.cl",
        )
        self.trab_p = Person.objects.create(
            user=self.user_trab,
            rut="33.333.333-3",
            nombre_completo="Roberto Trabajador",
            correo="roberto.t@smartconnect.cl",
        )

        self.terreno_1 = Terrain.objects.create(
            codigo="TER-T1",
            nombre="Terreno Prueba",
            direccion="Calle 1",
            administrador=self.admin_p,
        )
        self.casa_1 = Dwelling.objects.create(
            terreno=self.terreno_1,
            codigo_unidad="Casa 1",
            tipo=Dwelling.TIPO_CASA,
        )
        self.casa_2 = Dwelling.objects.create(
            terreno=self.terreno_1,
            codigo_unidad="Casa 2",
            tipo=Dwelling.TIPO_CASA,
        )
        DwellingMembership.objects.create(
            persona=self.res_p,
            vivienda=self.casa_1,
            rol=DwellingMembership.ROL_PROPIETARIO_ADMIN,
            fecha_inicio=date(2025, 1, 1),
        )
        DwellingMembership.objects.create(
            persona=self.arr_p,
            vivienda=self.casa_1,
            rol=DwellingMembership.ROL_ARRENDATARIO,
            incorporado_por=self.res_p,
            fecha_inicio=date(2025, 2, 1),
        )
        TerrainWorker.objects.create(
            persona=self.trab_p,
            terreno=self.terreno_1,
            cargo="Guardia",
            fecha_inicio=date(2025, 1, 1),
        )

        self.porton = AccessPoint.objects.create(
            terreno=self.terreno_1,
            vivienda=None,
            codigo="PA-T1-PORTON",
            nombre="Portón",
            tipo=AccessPoint.TIPO_PORTON,
            es_compartido=True,
        )
        self.puerta_2 = AccessPoint.objects.create(
            terreno=self.terreno_1,
            vivienda=self.casa_2,
            codigo="PA-T1-C2",
            nombre="Puerta Casa 2",
            tipo=AccessPoint.TIPO_PUERTA,
            es_compartido=False,
        )

        self.lector_porton = AccessReader.objects.create(
            codigo="READER-TEST-1",
            punto_acceso=self.porton,
            nombre="Lector Test Portón",
            clave_hash="temp",
        )
        self.lector_porton.establecer_clave("ReaderSecret123!")
        self.lector_porton.save()

        self.cred_diego = Credential.objects.create(
            persona=self.res_p,
            uid="UID-TEST-DIEGO",
            estado=Credential.ESTADO_ACTIVA,
        )
        self.cred_trab = Credential.objects.create(
            persona=self.trab_p,
            uid="UID-TEST-TRAB",
            estado=Credential.ESTADO_ACTIVA,
        )
        self.cred_bloqueada = Credential.objects.create(
            persona=self.arr_p,
            uid="UID-TEST-BLOQ",
            estado=Credential.ESTADO_BLOQUEADA,
        )

        vigencia = timezone.make_aware(datetime(2026, 1, 1, 0, 0, 0))
        AccessAuthorization.objects.create(
            persona=self.res_p,
            punto_acceso=self.porton,
            origen=AccessAuthorization.ORIGEN_VIVIENDA,
            permitido=True,
            vigente_desde=vigencia,
        )
        AccessAuthorization.objects.create(
            persona=self.trab_p,
            punto_acceso=self.porton,
            origen=AccessAuthorization.ORIGEN_TRABAJO,
            permitido=True,
            vigente_desde=vigencia,
        )

    def _autenticar(self, username: str):
        resp = self.client.post(
            "/api/token/",
            {"username": username, "password": "Password123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")

    @override_settings(DEBUG=False, ALLOWED_HOSTS=["*"])
    def test_info_publico_y_handler404_json_en_produccion(self):
        resp_info = self.client.get("/api/info/")
        self.assertEqual(resp_info.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_info.data["proyecto"], "SmartConnect")
        self.assertIn("autor", resp_info.data)
        self.assertNotIn("results", resp_info.data)

        resp_404_ruta = self.client.get("/api/ruta-inexistente/")
        self.assertEqual(resp_404_ruta.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(resp_404_ruta["Content-Type"], "application/json")

    def test_uid_seis_pruebas_y_seguridad_lector(self):
        # Sin credenciales de lector (incluso con JWT residente) -> 401
        self._autenticar("diego_t")
        resp_sin_lector = self.client.post(
            "/api/accesos/uid/",
            {"uid": "UID-TEST-DIEGO"},
            format="json",
        )
        self.assertEqual(resp_sin_lector.status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.credentials()

        # Lector autenticado + UID activo autorizado (residente y trabajador) -> 201 permitido
        headers_lector = {
            "HTTP_X_READER_CODE": "READER-TEST-1",
            "HTTP_X_READER_TOKEN": "ReaderSecret123!",
        }
        resp_uid_ok = self.client.post(
            "/api/accesos/uid/",
            {"uid": "UID-TEST-DIEGO"},
            format="json",
            **headers_lector,
        )
        self.assertEqual(resp_uid_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_uid_ok.data["resultado"], "permitido")
        self.assertEqual(resp_uid_ok.data["medio"], "uid")

        resp_uid_trab = self.client.post(
            "/api/accesos/uid/",
            {"uid": "UID-TEST-TRAB"},
            format="json",
            **headers_lector,
        )
        self.assertEqual(resp_uid_trab.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_uid_trab.data["resultado"], "permitido")

        # UID bloqueado -> 201 denegado
        resp_uid_bloq = self.client.post(
            "/api/accesos/uid/",
            {"uid": "UID-TEST-BLOQ"},
            format="json",
            **headers_lector,
        )
        self.assertEqual(resp_uid_bloq.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_uid_bloq.data["resultado"], "denegado")

        # UID desconocido -> 201 denegado sin persona identificada
        resp_uid_desc = self.client.post(
            "/api/accesos/uid/",
            {"uid": "UID-INEXISTENTE"},
            format="json",
            **headers_lector,
        )
        self.assertEqual(resp_uid_desc.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_uid_desc.data["resultado"], "denegado")
        self.assertIsNone(resp_uid_desc.data["persona"])

        # Lector no corresponde a otra puerta -> 403
        resp_otra_puerta = self.client.post(
            "/api/accesos/uid/",
            {"uid": "UID-TEST-DIEGO", "acceso": self.puerta_2.id},
            format="json",
            **headers_lector,
        )
        self.assertEqual(resp_otra_puerta.status_code, status.HTTP_403_FORBIDDEN)

    def test_movil_y_permisos_historial(self):
        self.assertEqual(
            self.client.post("/api/accesos/movil/", {"acceso": self.porton.id}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self._autenticar("sin_persona")
        self.assertEqual(
            self.client.post("/api/accesos/movil/", {"acceso": self.porton.id}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self._autenticar("diego_t")
        resp_res_ok = self.client.post(
            "/api/accesos/movil/",
            {"acceso": self.porton.id, "resultado": "denegado"},
            format="json",
        )
        self.assertEqual(resp_res_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_res_ok.data["resultado"], "permitido")
        self.assertEqual(resp_res_ok.data["medio"], "movil")

        resp_res_den = self.client.post(
            "/api/accesos/movil/",
            {"acceso": self.puerta_2.id},
            format="json",
        )
        self.assertEqual(resp_res_den.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_res_den.data["resultado"], "denegado")

        self.assertEqual(
            self.client.post("/api/accesos/movil/", {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post("/api/accesos/movil/", {"acceso": 99999}, format="json").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        intento_id = resp_res_ok.data["id"]
        self.assertEqual(
            self.client.patch(
                f"/api/intentos-acceso/{intento_id}/",
                {"resultado": "denegado"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"/api/intentos-acceso/{intento_id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_invitaciones_qr_duracion_revocacion_y_canje_unico(self):
        # Arrendatario y trabajador NO pueden invitar -> 403
        for usr in ("arr_t", "trab_t"):
            self._autenticar(usr)
            resp_no = self.client.post(
                "/api/invitaciones/",
                {"nombre_invitado": "Amigo Test", "acceso": self.porton.id},
                format="json",
            )
            self.assertEqual(resp_no.status_code, status.HTTP_403_FORBIDDEN)

        # Propietario administrador autorizado crea invitación con 30 min (no puede imponer duración)
        self._autenticar("diego_t")
        resp_inv = self.client.post(
            "/api/invitaciones/",
            {
                "nombre_invitado": "Camila Invitada",
                "acceso": self.porton.id,
                "duracion_minutos": 999,
            },
            format="json",
        )
        self.assertEqual(resp_inv.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_inv.data["duracion_minutos"], 30)
        inv_id = resp_inv.data["id"]
        codigo_qr = resp_inv.data["codigo_qr"]

        # Imagen PNG del QR accesible para el solicitante, pero 403 para otros residentes
        resp_qr_ok = self.client.get(f"/api/invitaciones/{inv_id}/qr/")
        self.assertEqual(resp_qr_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_qr_ok["Content-Type"], "image/png")

        self._autenticar("arr_t")
        self.assertEqual(
            self.client.get(f"/api/invitaciones/{inv_id}/qr/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Solo el administrador del terreno ajusta duración (el solicitante recibe 403)
        self._autenticar("diego_t")
        self.assertEqual(
            self.client.patch(
                f"/api/invitaciones/{inv_id}/duracion/",
                {"duracion_minutos": 45},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Admin cambia duración predeterminada del terreno (afecta futuras) y ajusta la vigente
        self._autenticar("camila_t")
        resp_ter_dur = self.client.patch(
            f"/api/terrenos/{self.terreno_1.id}/duracion-invitacion/",
            {"duracion_invitacion_minutos": 60},
            format="json",
        )
        self.assertEqual(resp_ter_dur.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_ter_dur.data["duracion_invitacion_minutos"], 60)

        resp_adj = self.client.patch(
            f"/api/invitaciones/{inv_id}/duracion/",
            {"duracion_minutos": 45},
            format="json",
        )
        self.assertEqual(resp_adj.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_adj.data["invitacion"]["duracion_minutos"], 45)
        self.assertEqual(InvitationDurationAudit.objects.count(), 2)

        # Duración inválida -> 400
        self.assertEqual(
            self.client.patch(
                f"/api/invitaciones/{inv_id}/duracion/",
                {"duracion_minutos": 0},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Consulta pública sin consumir ni revelar datos personales
        self.client.credentials()
        resp_check = self.client.get(f"/api/accesos/invitacion/?codigo_qr={codigo_qr}")
        self.assertEqual(resp_check.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_check.data["valida"])
        self.assertNotIn("nombre_invitado", resp_check.data)

        # Puerta incorrecta -> denegado sin datos personales y NO consume la invitación
        resp_wrong_door = self.client.post(
            "/api/accesos/invitacion/",
            {"codigo_qr": codigo_qr, "acceso": self.puerta_2.id},
            format="json",
        )
        self.assertEqual(resp_wrong_door.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_wrong_door.data["resultado"], "denegado")
        self.assertNotIn("persona", resp_wrong_door.data)
        self.assertEqual(Invitation.objects.get(id=inv_id).estado, Invitation.ESTADO_VIGENTE)

        # Canje válido sin JWT -> 201 permitido y estado utilizada
        resp_redeem_1 = self.client.post(
            "/api/accesos/invitacion/",
            {"codigo_qr": codigo_qr, "acceso": self.porton.id},
            format="json",
        )
        self.assertEqual(resp_redeem_1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_redeem_1.data["resultado"], "permitido")
        self.assertEqual(resp_redeem_1.data["invitacion_estado"], "utilizada")
        self.assertEqual(resp_redeem_1.data["persona"]["nombre"], "Camila Invitada")

        # Segundo canje del mismo código -> 201 denegado sin datos personales
        resp_redeem_2 = self.client.post(
            "/api/accesos/invitacion/",
            {"codigo_qr": codigo_qr, "acceso": self.porton.id},
            format="json",
        )
        self.assertEqual(resp_redeem_2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_redeem_2.data["resultado"], "denegado")
        self.assertNotIn("persona", resp_redeem_2.data)

        # No se puede ajustar duración ni revocar una invitación ya consumida
        self._autenticar("camila_t")
        self.assertEqual(
            self.client.patch(
                f"/api/invitaciones/{inv_id}/duracion/",
                {"duracion_minutos": 20},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(f"/api/invitaciones/{inv_id}/revocar/", {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Nueva invitación hereda duración 60; luego es revocada y rechazada en canje
        self._autenticar("diego_t")
        resp_inv_2 = self.client.post(
            "/api/invitaciones/",
            {"nombre_invitado": "Pedro Revocado", "acceso": self.porton.id},
            format="json",
        )
        self.assertEqual(resp_inv_2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_inv_2.data["duracion_minutos"], 60)
        inv2_id = resp_inv_2.data["id"]
        qr2 = resp_inv_2.data["codigo_qr"]

        self.assertEqual(
            self.client.post(f"/api/invitaciones/{inv2_id}/revocar/", {}, format="json").status_code,
            status.HTTP_200_OK,
        )
        self.client.credentials()
        resp_redeem_rev = self.client.post(
            "/api/accesos/invitacion/",
            {"codigo_qr": qr2, "acceso": self.porton.id},
            format="json",
        )
        self.assertEqual(resp_redeem_rev.data["resultado"], "denegado")

        # Código desconocido -> 201 denegado sin persona y no guarda codigo_qr en historial
        resp_unknown_qr = self.client.post(
            "/api/accesos/invitacion/",
            {"codigo_qr": "QR-DESCONOCIDO-XYZ", "acceso": self.porton.id},
            format="json",
        )
        self.assertEqual(resp_unknown_qr.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_unknown_qr.data["resultado"], "denegado")

        # Invitación vencida -> 201 denegado
        inv_exp = Invitation.objects.create(
            solicitante=self.res_p,
            punto_acceso=self.porton,
            nombre_invitado="Vencido Test",
            codigo_qr="QR-VENCIDO-12345",
            duracion_minutos=15,
            emitida_en=timezone.now() - timedelta(minutes=30),
            vence_en=timezone.now() - timedelta(minutes=15),
        )
        resp_exp = self.client.post(
            "/api/accesos/invitacion/",
            {"codigo_qr": inv_exp.codigo_qr, "acceso": self.porton.id},
            format="json",
        )
        self.assertEqual(resp_exp.data["resultado"], "denegado")

    def test_historial_admin_filtros_orden_dinamico_y_paginacion(self):
        base_dt = timezone.make_aware(datetime(2026, 11, 1, 10, 0, 0))
        for i in range(12):
            AccessAttempt.objects.create(
                punto_acceso=self.porton if i % 2 == 0 else self.puerta_2,
                persona=self.res_p if i % 2 == 0 else self.trab_p,
                medio=AccessAttempt.MEDIO_MOVIL if i % 2 == 0 else AccessAttempt.MEDIO_UID,
                resultado=AccessAttempt.RESULTADO_PERMITIDO if i < 8 else AccessAttempt.RESULTADO_DENEGADO,
                motivo="Prueba historial",
                fecha=base_dt + timedelta(days=i),
            )

        self._autenticar("camila_t")
        resp_p1 = self.client.get("/api/intentos-acceso/")
        self.assertEqual(resp_p1.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_p1.data["count"], 12)
        self.assertEqual(len(resp_p1.data["results"]), 10)

        resp_p2 = self.client.get("/api/intentos-acceso/?page=2")
        self.assertEqual(resp_p2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_p2.data["results"]), 2)

        # Cambio de orden descendente a ascendente (?ordering=fecha)
        resp_asc = self.client.get("/api/intentos-acceso/?ordering=fecha")
        self.assertLess(
            resp_asc.data["results"][0]["fecha"],
            resp_asc.data["results"][-1]["fecha"],
        )

        resp_filtros = self.client.get(
            f"/api/intentos-acceso/?persona={self.res_p.id}&acceso={self.porton.id}"
            "&resultado=permitido&medio=movil&fecha_desde=2026-11-03&fecha_hasta=2026-11-08"
        )
        self.assertEqual(resp_filtros.status_code, status.HTTP_200_OK)
        self.assertTrue(all(item["resultado"] == "permitido" for item in resp_filtros.data["results"]))

    def test_seed_demo_idempotente_y_100_registros(self):
        call_command("seed_demo")
        conteos_1 = (
            Person.objects.count(),
            Terrain.objects.count(),
            Dwelling.objects.count(),
            AccessPoint.objects.count(),
            Credential.objects.count(),
            AccessAttempt.objects.count(),
        )
        self.assertGreaterEqual(conteos_1[0], 100)
        self.assertGreaterEqual(conteos_1[1], 100)
        self.assertGreaterEqual(conteos_1[2], 100)
        self.assertGreaterEqual(conteos_1[3], 100)
        self.assertGreaterEqual(conteos_1[4], 100)
        self.assertGreaterEqual(conteos_1[5], 24)

        call_command("seed_demo")
        conteos_2 = (
            Person.objects.count(),
            Terrain.objects.count(),
            Dwelling.objects.count(),
            AccessPoint.objects.count(),
            Credential.objects.count(),
            AccessAttempt.objects.count(),
        )
        self.assertEqual(conteos_1, conteos_2)
