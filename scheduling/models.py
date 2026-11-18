from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

class BloqueDisponibilidad(models.Model):
    maestro = models.ForeignKey("masters.PerfilMaestro", on_delete=models.CASCADE, related_name="bloques")
    inicio = models.DateTimeField()
    fin = models.DateTimeField()
    reservado = models.BooleanField(default=False)
    class Meta:
        ordering = ["inicio"]
        constraints = [models.CheckConstraint(condition=models.Q(fin__gt=models.F("inicio")), name="ck_bloque_fin_mayor_inicio"), models.UniqueConstraint(fields=["maestro", "inicio", "fin"], name="uq_bloque_maestro_horario")]
    def clean(self):
        if self.fin <= self.inicio: raise ValidationError("El fin debe ser posterior al inicio.")
    def __str__(self): return f"{self.maestro} · {self.inicio:%d-%m-%Y %H:%M}"
