from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from masters.models import PerfilMaestro


@login_required
def join(request):
  perfil_existente = PerfilMaestro.objects.filter(usuario=request.user).first()

  if request.method == "POST":
    nombre = request.POST.get("nombre", "").strip()
    apellido = request.POST.get("apellido", "").strip()
    telefono = request.POST.get("telefono", "").strip()
    correo = request.POST.get("correo", "").strip()
    especialidad = request.POST.get("especialidad", "").strip()
    direccion = request.POST.get("direccion", "").strip()

    if not all([nombre, apellido, telefono, correo, especialidad, direccion]):
      messages.error(
          request,
          "Completa todos los datos solicitados para postular.",
      )
      return render(
          request,
          "join/join.html",
          {"perfil": perfil_existente},
      )

    descripcion_postulacion = (
        f"Postulante: {nombre} {apellido} | Teléfono: {telefono} | "
        f"Correo: {correo} | Dirección: {direccion}"
    )

    if perfil_existente:
      perfil_existente.especialidad = especialidad
      perfil_existente.descripcion = descripcion_postulacion
      perfil_existente.estado_curaduria = PerfilMaestro.Estado.PENDIENTE
      perfil_existente.activo = False
      perfil_existente.save()
    else:
      PerfilMaestro.objects.create(
          usuario=request.user,
          especialidad=especialidad,
          descripcion=descripcion_postulacion,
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
      {"perfil": perfil_existente},
  )