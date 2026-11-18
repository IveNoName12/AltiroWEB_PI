from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone
from accounts.models import Usuario
from catalog.models import Comuna, Servicio
from commissions.models import Comision
from masters.models import Licencia, PerfilMaestro
from scheduling.models import BloqueDisponibilidad
from .models import Cotizacion, Solicitud, Orden
from .services import aceptar_cotizacion

class FlujoSolicitudTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.cliente = User.objects.create_user(username="cliente", password="x")
        Usuario.objects.create(user=self.cliente, rol=Usuario.Rol.CLIENTE)
        self.maestro_user = User.objects.create_user(username="maestro", password="x", first_name="Ana")
        Usuario.objects.create(user=self.maestro_user, rol=Usuario.Rol.MAESTRO)
        self.maestro = PerfilMaestro.objects.create(usuario=self.maestro_user, especialidad="Electricista", tarifa_base=Decimal("45000"), estado_curaduria=PerfilMaestro.Estado.APROBADO)
        Licencia.objects.create(maestro=self.maestro, numero="SEC-1", vence_el=timezone.localdate()+timedelta(days=30))
        self.comuna = Comuna.objects.create(nombre="Concepción")
        self.servicio = Servicio.objects.create(nombre="Electricidad", tarifa_referencial=Decimal("45000"))
        self.servicio.comunas.add(self.comuna)
        self.bloque = BloqueDisponibilidad.objects.create(maestro=self.maestro, inicio=timezone.now()+timedelta(days=1), fin=timezone.now()+timedelta(days=1, hours=2))
        self.solicitud = Solicitud.objects.create(cliente=self.cliente, servicio=self.servicio, comuna=self.comuna, descripcion="Falla", direccion="Centro 1", estado=Solicitud.Estado.COTIZADA)
        self.cotizacion = Cotizacion.objects.create(solicitud=self.solicitud, maestro=self.maestro, bloque=self.bloque, monto=Decimal("50000"), vence_en=timezone.now()+timedelta(hours=1))

    def test_aceptacion_crea_orden_comision_y_reserva(self):
        orden = aceptar_cotizacion(cotizacion_id=self.cotizacion.pk, cliente=self.cliente)
        self.assertEqual(Orden.objects.count(), 1)
        self.assertTrue(orden.bloque.reservado)
        self.assertEqual(Comision.objects.get(orden=orden).monto_comision, Decimal("6000"))

    def test_impide_acceso_idor(self):
        otro = get_user_model().objects.create_user(username="otro", password="x")
        with self.assertRaises(PermissionDenied):
            aceptar_cotizacion(cotizacion_id=self.cotizacion.pk, cliente=otro)

    def test_rechaza_cotizacion_expirada(self):
        self.cotizacion.vence_en = timezone.now()-timedelta(minutes=1)
        self.cotizacion.save(update_fields=["vence_en"])
        with self.assertRaises(ValidationError):
            aceptar_cotizacion(cotizacion_id=self.cotizacion.pk, cliente=self.cliente)

    def test_no_permite_doble_reserva(self):
        aceptar_cotizacion(cotizacion_id=self.cotizacion.pk, cliente=self.cliente)
        with self.assertRaises(ValidationError):
            aceptar_cotizacion(cotizacion_id=self.cotizacion.pk, cliente=self.cliente)
