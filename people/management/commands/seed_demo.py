from datetime import date, datetime, timedelta
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from access.models import (
    AccessAttempt,
    AccessAuthorization,
    AccessPoint,
    AccessReader,
    Credential,
)
from people.models import Person
from properties.models import Dwelling, DwellingMembership, Terrain, TerrainWorker

User = get_user_model()


class Command(BaseCommand):
    help = (
        "Puebla de forma idempotente ~100 registros por tabla maestra, credenciales RFID, "
        "lectores simulados, cuentas de prueba e historial inicial."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        ahora = timezone.now()
        vigencia_base = timezone.make_aware(datetime(2026, 1, 1, 0, 0, 0))
        demo_password = os.environ.get("SMARTCONNECT_DEMO_PASSWORD", "SmartConnect2026!")
        reader_secret = os.environ.get("SMARTCONNECT_READER_SECRET", "lector-demo-solo-desarrollo")

        # 1. Cuentas de prueba base
        cuentas_spec = [
            {
                "username": "superadmin",
                "email": "admin@smartconnect.cl",
                "is_staff": True,
                "is_superuser": True,
                "person": None,
            },
            {
                "username": "camila_admin",
                "email": "camila.rojas@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person": ("18.234.567-8", "Camila Rojas", "+56911112222"),
            },
            {
                "username": "diego_prop",
                "email": "diego.morales@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person": ("17.654.321-K", "Diego Morales", "+56922223333"),
            },
            {
                "username": "valentina_arr",
                "email": "valentina.soto@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person": ("19.876.543-1", "Valentina Soto", "+56933334444"),
            },
            {
                "username": "tomas_conv",
                "email": "tomas.herrera@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person": ("20.111.222-3", "Tomás Herrera", "+56944445555"),
            },
            {
                "username": "trabajador_demo",
                "email": "roberto.diaz@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person": ("15.444.333-2", "Roberto Díaz", "+56966661111"),
            },
            {
                "username": "usuario_sin_permiso",
                "email": "lucia.mendez@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person": ("21.555.666-7", "Lucía Méndez", "+56977772222"),
            },
        ]

        personas_clave = {}
        for spec in cuentas_spec:
            user, _ = User.objects.get_or_create(
                username=spec["username"],
                defaults={"email": spec["email"]},
            )
            user.email = spec["email"]
            user.is_staff = spec["is_staff"]
            user.is_superuser = spec["is_superuser"]
            user.set_password(demo_password)
            user.save()

            if spec["person"]:
                rut, nombre, telefono = spec["person"]
                persona, _ = Person.objects.get_or_create(
                    rut=rut,
                    defaults={
                        "nombre_completo": nombre,
                        "correo": spec["email"],
                        "telefono": telefono,
                        "activo": True,
                    },
                )
                if persona.user_id != user.id:
                    persona.user = user
                    persona.save(update_fields=["user"])
                personas_clave[spec["username"]] = persona

        sofia, _ = Person.objects.get_or_create(
            rut="16.999.888-5",
            defaults={
                "nombre_completo": "Sofía Vega",
                "correo": "sofia.vega@smartconnect.cl",
                "telefono": "+56955556666",
                "activo": True,
            },
        )
        personas_clave["sofia"] = sofia

        camila = personas_clave["camila_admin"]
        diego = personas_clave["diego_prop"]
        valentina = personas_clave["valentina_arr"]
        tomas = personas_clave["tomas_conv"]
        roberto = personas_clave["trabajador_demo"]
        lucia = personas_clave["usuario_sin_permiso"]

        # Completar 100 registros en Person (7 base + Sofía = 8 -> +92 = 100, o 93 para >=100)
        personas_demo = []
        for idx in range(1, 94):
            p, _ = Person.objects.get_or_create(
                rut=f"90.{idx:03d}.000-0",
                defaults={
                    "nombre_completo": f"Persona Demo {idx:03d}",
                    "correo": f"persona.demo.{idx:03d}@smartconnect.cl",
                    "telefono": f"+5698000{idx:04d}",
                    "activo": True,
                },
            )
            personas_demo.append(p)

        # 2. Terrenos (2 base + 98 demo = 100 registros)
        terreno_1, _ = Terrain.objects.get_or_create(
            codigo="TER-001",
            defaults={
                "nombre": "Condominio Los Robles",
                "direccion": "Av. Los Robles 1250, Santiago",
                "administrador": camila,
                "duracion_invitacion_minutos": 30,
                "activo": True,
            },
        )
        terreno_2, _ = Terrain.objects.get_or_create(
            codigo="TER-002",
            defaults={
                "nombre": "Edificio Parque Norte",
                "direccion": "Av. Pedro Fontova 4520, Huechuraba",
                "administrador": camila,
                "duracion_invitacion_minutos": 30,
                "activo": True,
            },
        )
        terrenos_demo = [terreno_1, terreno_2]
        for idx in range(1, 99):
            admin_terreno = camila if idx <= 10 else personas_demo[(idx - 1) % len(personas_demo)]
            ter, _ = Terrain.objects.get_or_create(
                codigo=f"TER-DEMO-{idx:03d}",
                defaults={
                    "nombre": f"Terreno Demo {idx:03d}",
                    "direccion": f"Av. Demo {100 + idx}, Santiago",
                    "administrador": admin_terreno,
                    "duracion_invitacion_minutos": 30,
                    "activo": True,
                },
            )
            terrenos_demo.append(ter)

        # 3. Viviendas (4 base + 96 demo = 100 registros)
        casa_12, _ = Dwelling.objects.get_or_create(
            terreno=terreno_1,
            codigo_unidad="Casa 12",
            defaults={
                "tipo": Dwelling.TIPO_CASA,
                "direccion_interna": "Pasaje Interior B, Casa 12",
                "activa": True,
            },
        )
        casa_14, _ = Dwelling.objects.get_or_create(
            terreno=terreno_1,
            codigo_unidad="Casa 14",
            defaults={
                "tipo": Dwelling.TIPO_CASA,
                "direccion_interna": "Pasaje Interior B, Casa 14",
                "activa": True,
            },
        )
        depto_402, _ = Dwelling.objects.get_or_create(
            terreno=terreno_2,
            codigo_unidad="Depto 402",
            defaults={
                "tipo": Dwelling.TIPO_DEPARTAMENTO,
                "direccion_interna": "Torre A, Piso 4",
                "activa": True,
            },
        )
        depto_101, _ = Dwelling.objects.get_or_create(
            terreno=terreno_2,
            codigo_unidad="Depto 101",
            defaults={
                "tipo": Dwelling.TIPO_DEPARTAMENTO,
                "direccion_interna": "Torre A, Piso 1",
                "activa": True,
            },
        )
        viviendas_demo = [casa_12, casa_14, depto_402, depto_101]
        for idx in range(1, 97):
            ter = terrenos_demo[idx % len(terrenos_demo)]
            viv, _ = Dwelling.objects.get_or_create(
                terreno=ter,
                codigo_unidad=f"Unidad Demo {idx:03d}",
                defaults={
                    "tipo": Dwelling.TIPO_CASA if idx % 2 == 0 else Dwelling.TIPO_DEPARTAMENTO,
                    "direccion_interna": f"Sector Demo {idx:03d}",
                    "activa": True,
                },
            )
            viviendas_demo.append(viv)

        # 4. Participaciones en vivienda + Trabajadores sin vivienda
        membresias_base = [
            (diego, casa_12, DwellingMembership.ROL_PROPIETARIO_ADMIN, None, date(2025, 3, 1)),
            (sofia, casa_12, DwellingMembership.ROL_PROPIETARIO, diego, date(2025, 3, 1)),
            (valentina, casa_12, DwellingMembership.ROL_ARRENDATARIO, diego, date(2026, 1, 15)),
            (tomas, casa_12, DwellingMembership.ROL_CONVIVIENTE, diego, date(2026, 1, 15)),
            (valentina, depto_402, DwellingMembership.ROL_PROPIETARIO_ADMIN, None, date(2024, 11, 10)),
            (diego, depto_402, DwellingMembership.ROL_ARRENDATARIO, valentina, date(2026, 2, 1)),
            (camila, depto_101, DwellingMembership.ROL_PROPIETARIO_ADMIN, None, date(2025, 6, 20)),
        ]
        for persona, vivienda, rol, incorp, fecha_inicio in membresias_base:
            DwellingMembership.objects.get_or_create(
                persona=persona,
                vivienda=vivienda,
                defaults={
                    "rol": rol,
                    "incorporado_por": incorp,
                    "fecha_inicio": fecha_inicio,
                    "activo": True,
                },
            )

        for idx, viv in enumerate(viviendas_demo[4:], start=1):
            persona_demo = personas_demo[(idx - 1) % len(personas_demo)]
            DwellingMembership.objects.get_or_create(
                persona=persona_demo,
                vivienda=viv,
                defaults={
                    "rol": DwellingMembership.ROL_PROPIETARIO_ADMIN,
                    "incorporado_por": None,
                    "fecha_inicio": date(2026, 1, 1),
                    "activo": True,
                },
            )

        TerrainWorker.objects.get_or_create(
            persona=roberto,
            terreno=terreno_1,
            defaults={
                "cargo": "Conserje",
                "fecha_inicio": date(2025, 8, 1),
                "fecha_fin": None,
                "activo": True,
            },
        )

        # 5. Puntos de acceso (5 base + 95 demo = 100 registros) + Lectores simulados
        pa_porton_1, _ = AccessPoint.objects.get_or_create(
            codigo="PA-TER1-PORTON",
            defaults={
                "terreno": terreno_1,
                "vivienda": None,
                "nombre": "Portón Principal Los Robles",
                "tipo": AccessPoint.TIPO_PORTON,
                "es_compartido": True,
                "activo": True,
            },
        )
        pa_casa_12, _ = AccessPoint.objects.get_or_create(
            codigo="PA-TER1-C12",
            defaults={
                "terreno": terreno_1,
                "vivienda": casa_12,
                "nombre": "Puerta Principal Casa 12",
                "tipo": AccessPoint.TIPO_PUERTA,
                "es_compartido": False,
                "activo": True,
            },
        )
        pa_barrera_2, _ = AccessPoint.objects.get_or_create(
            codigo="PA-TER2-BARRERA",
            defaults={
                "terreno": terreno_2,
                "vivienda": None,
                "nombre": "Barrera Estacionamiento Parque Norte",
                "tipo": AccessPoint.TIPO_BARRERA,
                "es_compartido": True,
                "activo": True,
            },
        )
        pa_depto_402, _ = AccessPoint.objects.get_or_create(
            codigo="PA-TER2-D402",
            defaults={
                "terreno": terreno_2,
                "vivienda": depto_402,
                "nombre": "Puerta Depto 402",
                "tipo": AccessPoint.TIPO_PUERTA,
                "es_compartido": False,
                "activo": True,
            },
        )
        pa_casa_14, _ = AccessPoint.objects.get_or_create(
            codigo="PA-TER1-C14",
            defaults={
                "terreno": terreno_1,
                "vivienda": casa_14,
                "nombre": "Puerta Principal Casa 14",
                "tipo": AccessPoint.TIPO_PUERTA,
                "es_compartido": False,
                "activo": True,
            },
        )
        for idx in range(1, 96):
            viv = viviendas_demo[idx % len(viviendas_demo)]
            es_comp = idx % 3 == 0
            AccessPoint.objects.get_or_create(
                codigo=f"PA-DEMO-{idx:03d}",
                defaults={
                    "terreno": viv.terreno,
                    "vivienda": None if es_comp else viv,
                    "nombre": f"Acceso Demo {idx:03d}",
                    "tipo": AccessPoint.TIPO_BARRERA if es_comp else AccessPoint.TIPO_PUERTA,
                    "es_compartido": es_comp,
                    "activo": True,
                },
            )

        lectores_base = [
            ("READER-TER1-PORTON", pa_porton_1, "Lector Portón Los Robles"),
            ("READER-TER1-C12", pa_casa_12, "Lector Puerta Casa 12"),
            ("READER-TER1-C14", pa_casa_14, "Lector Puerta Casa 14"),
            ("READER-TER2-BARRERA", pa_barrera_2, "Lector Barrera Parque Norte"),
        ]
        for r_code, r_point, r_name in lectores_base:
            lector, created = AccessReader.objects.get_or_create(
                codigo=r_code,
                defaults={
                    "punto_acceso": r_point,
                    "nombre": r_name,
                    "clave_hash": "pendiente",
                    "activo": True,
                },
            )
            if created or lector.clave_hash == "pendiente":
                lector.establecer_clave(reader_secret)
                lector.save(update_fields=["clave_hash"])

        # 6. Credenciales RFID (3 clave + 97 demo = 100 registros)
        credenciales_base = [
            (diego, "UID-DIEGO-001", Credential.TIPO_TARJETA, Credential.ESTADO_ACTIVA),
            (roberto, "UID-TRAB-001", Credential.TIPO_LLAVERO, Credential.ESTADO_ACTIVA),
            (valentina, "UID-BLOQ-001", Credential.TIPO_TARJETA, Credential.ESTADO_BLOQUEADA),
        ]
        for c_persona, c_uid, c_tipo, c_estado in credenciales_base:
            Credential.objects.get_or_create(
                uid=c_uid,
                defaults={
                    "persona": c_persona,
                    "tipo": c_tipo,
                    "estado": c_estado,
                },
            )
        for idx in range(1, 98):
            Credential.objects.get_or_create(
                uid=f"UID-DEMO-{idx:03d}",
                defaults={
                    "persona": personas_demo[(idx - 1) % len(personas_demo)],
                    "tipo": Credential.TIPO_TARJETA if idx % 2 == 0 else Credential.TIPO_LLAVERO,
                    "estado": Credential.ESTADO_ACTIVA,
                },
            )

        # 7. Autorizaciones de acceso para escenarios clave
        autorizaciones_base = [
            (diego, pa_porton_1, AccessAuthorization.ORIGEN_VIVIENDA, True),
            (diego, pa_casa_12, AccessAuthorization.ORIGEN_VIVIENDA, True),
            (diego, pa_casa_14, AccessAuthorization.ORIGEN_VIVIENDA, False),
            (valentina, pa_porton_1, AccessAuthorization.ORIGEN_VIVIENDA, True),
            (valentina, pa_barrera_2, AccessAuthorization.ORIGEN_VIVIENDA, True),
            (valentina, pa_depto_402, AccessAuthorization.ORIGEN_VIVIENDA, True),
            (tomas, pa_porton_1, AccessAuthorization.ORIGEN_VIVIENDA, True),
            (tomas, pa_casa_12, AccessAuthorization.ORIGEN_VIVIENDA, True),
            (roberto, pa_porton_1, AccessAuthorization.ORIGEN_TRABAJO, True),
            (camila, pa_porton_1, AccessAuthorization.ORIGEN_ADMIN, True),
            (camila, pa_barrera_2, AccessAuthorization.ORIGEN_ADMIN, True),
        ]
        for persona, punto, origen, permitido in autorizaciones_base:
            AccessAuthorization.objects.get_or_create(
                persona=persona,
                punto_acceso=punto,
                defaults={
                    "origen": origen,
                    "permitido": permitido,
                    "vigente_desde": vigencia_base,
                    "vigente_hasta": None,
                    "activo": True,
                },
            )

        # 8. Historial inicial (>= 24 intentos en TER-001/TER-002 para demostrar >= 2 páginas)
        fecha_base = timezone.make_aware(datetime(2026, 11, 20, 8, 0, 0))
        escenarios_intentos = [
            (diego, pa_porton_1, AccessAttempt.MEDIO_MOVIL, AccessAttempt.RESULTADO_PERMITIDO, "Autorización vigente por residencia en vivienda.", True),
            (diego, pa_casa_12, AccessAttempt.MEDIO_UID, AccessAttempt.RESULTADO_PERMITIDO, "Autorización vigente por residencia en vivienda.", True),
            (diego, pa_casa_14, AccessAttempt.MEDIO_MOVIL, AccessAttempt.RESULTADO_DENEGADO, "El acceso está explícitamente restringido para esta persona.", False),
            (roberto, pa_porton_1, AccessAttempt.MEDIO_UID, AccessAttempt.RESULTADO_PERMITIDO, "Autorización vigente como trabajador del terreno.", True),
            (roberto, pa_casa_12, AccessAttempt.MEDIO_MOVIL, AccessAttempt.RESULTADO_DENEGADO, "La persona no cuenta con una autorización activa para este punto de acceso.", False),
            (lucia, pa_porton_1, AccessAttempt.MEDIO_MOVIL, AccessAttempt.RESULTADO_DENEGADO, "La persona no cuenta con una autorización activa para este punto de acceso.", False),
            (valentina, pa_barrera_2, AccessAttempt.MEDIO_UID, AccessAttempt.RESULTADO_DENEGADO, "Credencial en estado 'bloqueada'.", False),
            (tomas, pa_casa_12, AccessAttempt.MEDIO_MOVIL, AccessAttempt.RESULTADO_PERMITIDO, "Autorización vigente por residencia en vivienda.", True),
        ]
        for i in range(24):
            persona, punto, medio, resultado, motivo, sim = escenarios_intentos[i % len(escenarios_intentos)]
            fecha_intento = fecha_base + timedelta(hours=i * 6)
            if fecha_intento > ahora:
                fecha_intento = ahora - timedelta(minutes=(25 - i) * 15)
            AccessAttempt.objects.get_or_create(
                persona=persona,
                punto_acceso=punto,
                fecha=fecha_intento,
                defaults={
                    "medio": medio,
                    "resultado": resultado,
                    "motivo": motivo,
                    "apertura_simulada": sim,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Semilla cargada de forma idempotente: "
                f"Personas={Person.objects.count()}, "
                f"Terrenos={Terrain.objects.count()}, "
                f"Viviendas={Dwelling.objects.count()}, "
                f"PuntosAcceso={AccessPoint.objects.count()}, "
                f"Credenciales={Credential.objects.count()}, "
                f"Intentos={AccessAttempt.objects.count()}."
            )
        )
