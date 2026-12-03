from django import forms
from django.core.validators import RegexValidator

solo_letras_validator = RegexValidator(
    regex=r"^[A-Za-zÁÉÍÓÚáéíóúÄËÏÖÜäëïöüÑñ\s'-]+$",
    message="Solo se permiten letras y espacios (no números ni símbolos).",
)

correo_dominio_validator = RegexValidator(
    regex=r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$",
    message="Ingresa un correo electrónico válido (ej. usuario@dominio.cl).",
)


class LoginForm(forms.Form):
  email = forms.CharField(label="Correo o usuario", max_length=150)
  password = forms.CharField(label="password", widget=forms.PasswordInput)


class RegisterForm(forms.Form):
  email = forms.EmailField(
      label="Correo electrónico",
      max_length=100,
      validators=[correo_dominio_validator],
  )
  name = forms.CharField(
      label="Nombre",
      max_length=100,
      validators=[solo_letras_validator],
  )
  lastname = forms.CharField(
      label="Apellido",
      max_length=100,
      validators=[solo_letras_validator],
  )
  password = forms.CharField(
      label="Contraseña",
      min_length=8,
      widget=forms.PasswordInput(),
      error_messages={
          "min_length": "La contraseña debe tener al menos 8 caracteres.",
      },
  )
  confirm_password = forms.CharField(
      label="Confirmar Contraseña",
      widget=forms.PasswordInput(),
  )

  def clean(self):
    cleaned_data = super().clean()
    password = cleaned_data.get("password")
    confirm_password = cleaned_data.get("confirm_password")

    if password and confirm_password and password != confirm_password:
      raise forms.ValidationError("Las contraseñas no coinciden.")
    return cleaned_data