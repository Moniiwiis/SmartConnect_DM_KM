from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from people.models import Person

User = get_user_model()


class Command(BaseCommand):
    help = "Crea cuentas de prueba con contraseña segura y las vincula con sus personas del dominio."

    def handle(self, *args, **options):
        cuentas = [
            {
                "username": "superadmin",
                "email": "admin@smartconnect.cl",
                "is_staff": True,
                "is_superuser": True,
                "person_rut": None,
            },
            {
                "username": "camila_admin",
                "email": "camila.rojas@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person_rut": "18.234.567-8",
            },
            {
                "username": "diego_prop",
                "email": "diego.morales@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person_rut": "17.654.321-K",
            },
            {
                "username": "valentina_arr",
                "email": "valentina.soto@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person_rut": "19.876.543-1",
            },
            {
                "username": "tomas_conv",
                "email": "tomas.herrera@smartconnect.cl",
                "is_staff": False,
                "is_superuser": False,
                "person_rut": "20.111.222-3",
            },
        ]

        for cuenta in cuentas:
            user, _ = User.objects.get_or_create(
                username=cuenta["username"],
                defaults={"email": cuenta["email"]},
            )
            user.email = cuenta["email"]
            user.is_staff = cuenta["is_staff"]
            user.is_superuser = cuenta["is_superuser"]
            user.set_password("SmartConnect2026!")
            user.save()

            if cuenta["person_rut"]:
                persona = Person.objects.filter(rut=cuenta["person_rut"]).first()
                if persona:
                    persona.user = user
                    persona.save(update_fields=["user"])

        self.stdout.write(
            self.style.SUCCESS(
                "Cuentas de prueba creadas y vinculadas correctamente (clave: SmartConnect2026!)."
            )
        )
