from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import Usuario
from catalog.models import Comuna, Servicio
from masters.models import Licencia, PerfilMaestro
from scheduling.models import BloqueDisponibilidad

class Command(BaseCommand):
    help = "Carga datos sintéticos idempotentes para AlTiro."

    def demo_user(self, User, username, email, first_name, role, password):
        user, _ = User.objects.get_or_create(username=username)
        user.email, user.first_name, user.is_active = email, first_name, True
        user.set_password(password)
        user.save(update_fields=["email", "first_name", "is_active", "password"])
        profile, _ = Usuario.objects.get_or_create(user=user)
        if profile.rol != role:
            profile.rol = role
            profile.save(update_fields=["rol"])
        return user

    def handle(self, *args, **options):
        User = get_user_model()
        comunas = ["Concepción", "Talcahuano", "San Pedro de la Paz", "Chiguayante", "Hualpén"]
        comuna_objs = [Comuna.objects.get_or_create(nombre=n)[0] for n in comunas]
        servicio, _ = Servicio.objects.get_or_create(nombre="Electricidad domiciliaria", defaults={"descripcion": "Instalaciones y reparaciones eléctricas", "tarifa_referencial": 45000})
        servicio.comunas.add(*comuna_objs)

        maestro_user = self.demo_user(User, "maestro.demo", "maestro@altiro.local", "Juan", Usuario.Rol.MAESTRO, "AlTiro-demo-123!")
        maestro, _ = PerfilMaestro.objects.get_or_create(usuario=maestro_user, defaults={"especialidad": "Electricista SEC", "descripcion": "Maestro de prueba", "tarifa_base": 45000, "estado_curaduria": PerfilMaestro.Estado.APROBADO})
        Licencia.objects.get_or_create(maestro=maestro, tipo=Licencia.Tipo.SEC, numero="SEC-DEMO-001", defaults={"vence_el": timezone.localdate() + timedelta(days=365)})
        inicio = timezone.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
        BloqueDisponibilidad.objects.get_or_create(maestro=maestro, inicio=inicio, fin=inicio + timedelta(hours=2))

        self.demo_user(User, "cliente.demo", "cliente@altiro.local", "Camila", Usuario.Rol.CLIENTE, "AlTiro-cliente-123!")
        moderator = self.demo_user(User, "moderador.demo", "moderador@altiro.local", "Moderador", Usuario.Rol.CURADOR, "AlTiro-moderador-123!")
        moderator.is_staff = True
        moderator.save(update_fields=["is_staff"])
        self.stdout.write(self.style.SUCCESS("Datos seed creados/actualizados correctamente."))
