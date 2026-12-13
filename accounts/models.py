from django.conf import settings
from django.db import models

class Usuario(models.Model):
    class Rol(models.TextChoices):
        CLIENTE = "cliente", "Cliente"
        MAESTRO = "maestro", "Maestro"
        CURADOR = "curador", "Curador"
        ADMINISTRADOR = "administrador", "Administrador"
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil_altiro")
    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.CLIENTE)
    telefono = models.CharField(max_length=20, blank=True)
    comuna = models.CharField(max_length=100, blank=True)
    activo = models.BooleanField(default=True)
    foto_perfil = models.ImageField(upload_to="private/avatars/", blank=True, null=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["user__last_name", "user__first_name"]
    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_rol_display()})"
