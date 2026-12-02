import os
import re
from django import forms
from PIL import Image, UnidentifiedImageError

LETRAS_REGEX = re.compile(r"^[a-zA-ZáéíóúÁÉÍÓÚäëïöüÄËÏÖÜñÑ,\s]+$")
DIRECCION_REGEX = re.compile(r"^[a-zA-Z0-9áéíóúÁÉÍÓÚäëïöüÄËÏÖÜñÑ.,\s#-]+$")
MAX_FOTO_BYTES = 15 * 1024 * 1024  # 15 MB


class PostulacionMaestroForm(forms.Form):
    nombre = forms.CharField(max_length=100)
    apellido = forms.CharField(max_length=100)
    telefono = forms.CharField(max_length=25)
    correo = forms.EmailField(max_length=150)
    especialidad = forms.CharField(max_length=150)
    direccion = forms.CharField(max_length=200)
    foto_carne = forms.ImageField()

    def _validar_alfabetico(self, valor, etiqueta):
        limpio = " ".join((valor or "").strip().split())
        if not limpio:
            raise forms.ValidationError(f"{etiqueta} no puede estar vacío ni contener solo espacios.")
        if not LETRAS_REGEX.match(limpio):
            raise forms.ValidationError(f"{etiqueta} solo puede contener letras y espacios.")
        return limpio

    def clean_nombre(self):
        return self._validar_alfabetico(self.cleaned_data.get("nombre"), "El nombre")

    def clean_apellido(self):
        return self._validar_alfabetico(self.cleaned_data.get("apellido"), "El apellido")

    def clean_especialidad(self):
        return self._validar_alfabetico(self.cleaned_data.get("especialidad"), "La especialidad")

    def clean_direccion(self):
        limpio = " ".join((self.cleaned_data.get("direccion") or "").strip().split())
        if not limpio or not DIRECCION_REGEX.match(limpio):
            raise forms.ValidationError("Ingresa una dirección válida.")
        if not re.search(r"[a-zA-ZáéíóúÁÉÍÓÚñÑ]", limpio) or not re.search(r"\d", limpio):
            raise forms.ValidationError("La dirección debe incluir calle y numeración (ej. Av. Principal 123).")
        return limpio

    def clean_telefono(self):
        raw = (self.cleaned_data.get("telefono") or "").strip()
        limpio = re.sub(r"[\s-]", "", raw)
        if not limpio.isdigit():
            raise forms.ValidationError("El teléfono solo puede contener números y espacios.")
        if len(limpio) not in (8, 9):
            raise forms.ValidationError("Ingresa un teléfono válido de 8 o 9 dígitos.")
        return limpio

    def clean_correo(self):
        correo = (self.cleaned_data.get("correo") or "").strip().lower()
        if "@" not in correo:
            raise forms.ValidationError("Ingresa un correo electrónico válido.")
        dominio = correo.split("@")[-1]
        if "." not in dominio or dominio.startswith(".") or dominio.endswith("."):
            raise forms.ValidationError("El correo debe incluir un dominio válido (ej. usuario@dominio.cl).")
        return correo

    def clean_foto_carne(self):
        archivo = self.cleaned_data.get("foto_carne")
        if not archivo:
            raise forms.ValidationError("Debes subir una foto de carné.")
        if archivo.size == 0:
            raise forms.ValidationError("La foto de carné está vacía (0 bytes).")
        if archivo.size > MAX_FOTO_BYTES:
            raise forms.ValidationError("La foto de carné no puede superar los 15 MB.")

        ext = os.path.splitext(archivo.name)[1].lower()
        if ext not in {".jpg", ".jpeg", ".png"}:
            raise forms.ValidationError("Solo se permiten archivos .jpg, .jpeg o .png.")

        try:
            archivo.seek(0)
            with Image.open(archivo) as img:
                img.verify()
                formato = (img.format or "").upper()
            archivo.seek(0)
            if formato not in {"JPEG", "PNG"}:
                raise forms.ValidationError("El archivo debe ser una imagen JPG o PNG válida.")
        except (UnidentifiedImageError, OSError, SyntaxError):
            raise forms.ValidationError("El archivo está dañado o no es una imagen válida.")

        return archivo