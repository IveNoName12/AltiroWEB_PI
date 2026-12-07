from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone

class Solicitud(models.Model):
    class Estado(models.TextChoices):
        ABIERTA="abierta","Abierta"; COTIZADA="cotizada","Cotizada"; ACEPTADA="aceptada","Aceptada"; CERRADA="cerrada","Cerrada"; CANCELADA="cancelada","Cancelada"
    cliente = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="solicitudes")
    servicio = models.ForeignKey("catalog.Servicio", on_delete=models.PROTECT, related_name="solicitudes")
    comuna = models.ForeignKey("catalog.Comuna", on_delete=models.PROTECT, related_name="solicitudes")
    descripcion = models.TextField()
    direccion = models.CharField(max_length=255)
    bloque = models.ForeignKey("scheduling.BloqueDisponibilidad", on_delete=models.PROTECT, null=True, blank=True, related_name="solicitudes")
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.ABIERTA)
    precio_publicado = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)], null=True, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

class Cotizacion(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE="pendiente","Pendiente"; ACEPTADA="aceptada","Aceptada"; RECHAZADA="rechazada","Rechazada"; EXPIRADA="expirada","Expirada"
    solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE, related_name="cotizaciones")
    maestro = models.ForeignKey("masters.PerfilMaestro", on_delete=models.PROTECT, related_name="cotizaciones")
    bloque = models.ForeignKey("scheduling.BloqueDisponibilidad", on_delete=models.PROTECT, related_name="cotizaciones")
    monto = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    vence_en = models.DateTimeField()
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    creada_en = models.DateTimeField(auto_now_add=True)
    def esta_vigente(self): return self.estado == self.Estado.PENDIENTE and self.vence_en > timezone.now()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["solicitud", "maestro"], name="uq_cotizacion_solicitud_maestro"), models.CheckConstraint(condition=models.Q(monto__gte=0), name="ck_cotizacion_monto_no_negativo")]

class Orden(models.Model):
    class Estado(models.TextChoices):
        RESERVADA="reservada","Reservada"; EN_PROCESO="en_proceso","En proceso"; COMPLETADA="completada","Completada"; CANCELADA="cancelada","Cancelada"
    solicitud = models.OneToOneField(Solicitud, on_delete=models.PROTECT, related_name="orden")
    cotizacion = models.OneToOneField(Cotizacion, on_delete=models.PROTECT, related_name="orden")
    cliente = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ordenes_cliente")
    maestro = models.ForeignKey("masters.PerfilMaestro", on_delete=models.PROTECT, related_name="ordenes")
    bloque = models.OneToOneField("scheduling.BloqueDisponibilidad", on_delete=models.PROTECT, related_name="orden")
    monto = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.RESERVADA)
    creada_en = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["solicitud"], name="uq_orden_solicitud_unica")]

class ReclamoEvaluacion(models.Model):
    orden = models.ForeignKey(Orden, on_delete=models.CASCADE, related_name="evaluaciones")
    evaluador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="evaluaciones_emitidas")
    puntaje = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comentario = models.TextField(blank=True)
    es_reclamo = models.BooleanField(default=False)
    evaluado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="evaluaciones_recibidas")
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
            constraints = [models.UniqueConstraint(fields=["orden", "evaluador"], name="uq_reclamo_evaluacion_orden_evaluador")]
