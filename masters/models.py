from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

class PerfilMaestro(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        APROBADO = "aprobado", "Aprobado"
        RECHAZADO = "rechazado", "Rechazado"
        SUSPENDIDO = "suspendido", "Suspendido"
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil_maestro")
    especialidad = models.CharField(max_length=120)
    descripcion = models.TextField(blank=True)
    tarifa_base = models.DecimalField(max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    foto_carnet = models.ImageField(upload_to="private/carnets/", null=True, blank=True)
    motivo_curaduria = models.TextField(blank=True)
    estado_curaduria = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    def requiere_sec(self):
        texto = (self.especialidad or "").lower()
        return any(pal in texto for pal in ("gas", "electric", "eléctric"))

    def tiene_sec_vigente(self):
        return self.licencias.filter(
            tipo=Licencia.Tipo.SEC,
            vigente=True,
            vence_el__gte=timezone.localdate(),
        ).exists()

    @property
    def esta_habilitado(self):
        base_ok = (
            self.activo
            and self.estado_curaduria == self.Estado.APROBADO
            and self.licencias.filter(vigente=True, vence_el__gte=timezone.localdate()).exists()
        )
        if not base_ok:
            return False
        if self.requiere_sec():
            return self.tiene_sec_vigente()
        return True

class Licencia(models.Model):
    class Tipo(models.TextChoices):
        SEC = "sec", "Licencia SEC"
        OTRA = "otra", "Otra acreditación"
    maestro = models.ForeignKey(PerfilMaestro, on_delete=models.CASCADE, related_name="licencias")
    tipo = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.SEC)
    numero = models.CharField(max_length=80)
    vence_el = models.DateField()
    archivo = models.FileField(upload_to="private/licencias/", blank=True)
    vigente = models.BooleanField(default=True)
    verificada_en = models.DateTimeField(null=True, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["maestro", "tipo", "numero"], name="uq_licencia_maestro_tipo_numero")]
    @property
    def esta_vigente(self):
        return self.vigente and self.vence_el >= timezone.localdate()
    def __str__(self):
        return f"{self.get_tipo_display()} {self.numero}"
