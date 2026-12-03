from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from accounts.views import _rol
from masters.models import PerfilMaestro
from .forms import PostulacionMaestroForm


@login_required
def join(request):
    perfil_existente = PerfilMaestro.objects.filter(usuario=request.user).first()
    postulacion_pendiente = bool(
      perfil_existente
      and perfil_existente.estado_curaduria == PerfilMaestro.Estado.PENDIENTE
  )

    if request.method == "POST":
        form = PostulacionMaestroForm(request.POST, request.FILES)

        if not form.is_valid():
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)

            return render(
                request,
                "join/join.html",
                {
                    "perfil": perfil_existente,
                    "form": form,
                    "form_data": request.POST,
                    "postulacion_pendiente": postulacion_pendiente,
                },
            )

        data = form.cleaned_data
        descripcion_postulacion = (
            f"Postulante: {data['nombre']} {data['apellido']} | "
            f"Teléfono: {data['telefono']} | "
            f"Correo: {data['correo']} | "
            f"Dirección: {data['direccion']}"
        )

        if perfil_existente:
            perfil_existente.especialidad = data["especialidad"]
            perfil_existente.descripcion = descripcion_postulacion
            perfil_existente.foto_carnet = data["foto_carne"]
            perfil_existente.estado_curaduria = PerfilMaestro.Estado.PENDIENTE
            perfil_existente.activo = False
            perfil_existente.save()
        else:
            PerfilMaestro.objects.create(
                usuario=request.user,
                especialidad=data["especialidad"],
                descripcion=descripcion_postulacion,
                foto_carnet=data["foto_carne"],
                tarifa_base=0,
                estado_curaduria=PerfilMaestro.Estado.PENDIENTE,
                activo=False,
            )

        messages.success(
            request,
            "Tu postulación fue enviada y quedó en estado pendiente de revisión.",
        )
        return redirect("/ofrecerServicios")

    return render(
        request,
        "join/join.html",
        {
            "perfil": perfil_existente,
            "form": PostulacionMaestroForm(),
            "postulacion_pendiente": postulacion_pendiente,
        },
    )
    