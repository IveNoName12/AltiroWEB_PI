from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

class Comision(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE="pendiente","Pendiente"; CONCILIADA="conciliada","Conciliada"; ANULADA="anulada","Anulada"
    orden = models.OneToOneField("requests.Orden", on_delete=models.PROTECT, related_name="comision")
    tasa = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.1200"), validators=[MinValueValidator(0)])
    iva = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.1900"), validators=[MinValueValidator(0)])
    monto_base = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    monto_comision = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    monto_iva = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    conciliada_en = models.DateTimeField(null=True, blank=True)
