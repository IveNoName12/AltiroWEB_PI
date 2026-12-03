import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.http import FileResponse, Http404

from accounts.models import Usuario
from audit.models import EventoAuditoria
from catalog.models import Servicio
from masters.models import PerfilMaestro
from requests.models import Cotizacion, Orden, Solicitud


def _rol(request):
  try:
    rol = request.user.perfil_altiro.rol
  except Exception as exc:
    raise PermissionDenied("La cuenta no tiene un rol configurado.") from exc

  # Si el usuario no es moderador y tiene un perfil de maestro aprobado y activo,
  # pasa a tener el rol MAESTRO para ver su portal correspondiente.
  if rol not in (
      getattr(Usuario.Rol, "MODERADOR", None),
      getattr(Usuario.Rol, "ADMIN", None),
  ):
    tiene_maestro_aprobado = PerfilMaestro.objects.filter(
        usuario=request.user,
        estado_curaduria=PerfilMaestro.Estado.APROBADO,
        activo=True,
    ).exists()
    if tiene_maestro_aprobado:
      return Usuario.Rol.MAESTRO

  return rol


def _requiere_moderador(request):
  rol = _rol(request)
  if rol in (Usuario.Rol.CLIENTE, Usuario.Rol.MAESTRO):
    raise PermissionDenied("No tienes permisos para acceder a este panel.")
  return rol


def _redireccion_misma_pagina(request, fallback="admin_curaduria"):
  return redirect(request.META.get("HTTP_REFERER") or fallback)


@login_required
def dashboard(request):
  rol = _rol(request)

  postulacion_pendiente = PerfilMaestro.objects.filter(
      usuario=request.user,
      estado_curaduria=PerfilMaestro.Estado.PENDIENTE,
  ).exists()

  context = {
    "rol": rol,
    "usuario": request.user,
    "postulacion_pendiente": postulacion_pendiente}

  if rol == Usuario.Rol.CLIENTE:
    context.update(
      {
        "solicitudes": Solicitud.objects.filter(cliente=request.user)
        .order_by("-creada_en")[:5],
        "ordenes": Orden.objects.filter(cliente=request.user)
        .order_by("-creada_en")[:5],
        "cotizaciones": Cotizacion.objects.filter(
          solicitud__cliente=request.user,
          estado=Cotizacion.Estado.PENDIENTE,
        ).count(),
      }
    )
    template = "accounts/dashboard_cliente.html"
  elif rol == Usuario.Rol.MAESTRO:
    perfil = getattr(request.user, "perfil_maestro", None)
    context.update(
      {
        "perfil": perfil,
        "cotizaciones": (
          Cotizacion.objects.filter(maestro=perfil).order_by("-creada_en")[:5]
          if perfil
          else []
        ),
        "ordenes": (
          Orden.objects.filter(maestro=perfil).order_by("-creada_en")[:5]
          if perfil
          else []
        ),
        "bloques": perfil.bloques.filter(reservado=False).count() if perfil else 0,
      }
    )
    template = "accounts/dashboard_maestro.html"
  else:
    context.update(
      {
        "pendientes": PerfilMaestro.objects.filter(
          estado_curaduria=PerfilMaestro.Estado.PENDIENTE
        ).count(),
        "maestros": PerfilMaestro.objects.count(),
        "servicios": Servicio.objects.filter(activo=True).count(),
        "eventos": EventoAuditoria.objects.count(),
      }
    )
    template = "accounts/dashboard_moderador.html"

  return render(request, template, context)


@login_required
def dashboard_buscarMaestros(request):
  rol = _rol(request)
  maestros = PerfilMaestro.objects.filter(
    activo=True,
    estado_curaduria=PerfilMaestro.Estado.APROBADO,
  )
  
  context = {
    "rol": rol,
    "usuario": request.user,
    "maestros": maestros,
    
  }
  return render(request, "accounts/dashboard_buscarMastery.html", context)


@login_required
def admin_curaduria(request):
  rol = _requiere_moderador(request)
  estado_filtro = request.GET.get("estado", PerfilMaestro.Estado.PENDIENTE)
  perfiles = PerfilMaestro.objects.select_related("usuario").prefetch_related(
    "licencias"
  )
  pendientes = PerfilMaestro.objects.filter(
    estado_curaduria__iexact="pendiente"
    )
  aprobados = PerfilMaestro.objects.filter(estado_curaduria__iexact="aprobado")
  rechazados = PerfilMaestro.objects.filter(
    estado_curaduria__iexact="rechazado"
    )
  suspendidos = PerfilMaestro.objects.filter(
    estado_curaduria__iexact="suspendido"
)

  if estado_filtro in PerfilMaestro.Estado.values:
    perfiles = perfiles.filter(estado_curaduria=estado_filtro)

  context = {
    "rol": rol,
    "usuario": request.user,
    "perfiles": perfiles.order_by("-creado_en"),
    "estado_filtro": estado_filtro,
    "pendientes": pendientes,
    "aprobados": aprobados,
    "rechazados": rechazados,
    "suspendidos": suspendidos,
  }
  return render(request, "accounts/moder_curaduria.html", context)




@login_required
@require_POST
def cambiar_estado_maestro(request, maestro_id, accion):
  _requiere_moderador(request)
  perfil = get_object_or_404(PerfilMaestro, pk=maestro_id)

  accion = accion.lower()
  estado_actual = perfil.estado_curaduria

  acciones_permitidas = {
      PerfilMaestro.Estado.PENDIENTE: {"aprobar", "rechazar", "eliminar"},
      PerfilMaestro.Estado.APROBADO: {"suspender"},
      PerfilMaestro.Estado.RECHAZADO: {"aprobar", "eliminar"},
      PerfilMaestro.Estado.SUSPENDIDO: {"reintegrar", "eliminar"},
  }

  if accion not in acciones_permitidas.get(estado_actual, set()):
    messages.error(
        request,
        "Esa acción no está permitida para el estado actual del postulante.",
    )
    return redirect("detalle_postulante", maestro_id=perfil.pk)

  if accion in {"aprobar", "reintegrar"}:
    perfil.estado_curaduria = PerfilMaestro.Estado.APROBADO
    perfil.activo = True
    perfil.save(update_fields=["estado_curaduria", "activo"])
    msg = (
        "Maestro reintegrado y habilitado."
        if accion == "reintegrar"
        else "Maestro aprobado."
    )
    messages.success(request, msg)
    destino_url = f"{reverse('admin_curaduria')}?estado={PerfilMaestro.Estado.APROBADO}"

  elif accion == "rechazar":
    perfil.estado_curaduria = PerfilMaestro.Estado.RECHAZADO
    perfil.activo = False
    perfil.save(update_fields=["estado_curaduria", "activo"])
    messages.info(request, "Postulación rechazada.")
    destino_url = f"{reverse('admin_curaduria')}?estado={PerfilMaestro.Estado.RECHAZADO}"

  elif accion == "suspender":
    perfil.estado_curaduria = PerfilMaestro.Estado.SUSPENDIDO
    perfil.activo = False
    perfil.save(update_fields=["estado_curaduria", "activo"])
    messages.warning(request, "Maestro suspendido.")
    destino_url = f"{reverse('admin_curaduria')}?estado={PerfilMaestro.Estado.SUSPENDIDO}"

  elif accion == "eliminar":
    perfil.delete()
    messages.success(
        request, "Postulación eliminada definitivamente de la base de datos."
    )
    destino_url = reverse("admin_curaduria")

  return redirect(destino_url)


@login_required
def detalle_postulante(request, maestro_id):
  _requiere_moderador(request)
  perfil = get_object_or_404(
      PerfilMaestro.objects.select_related("usuario").prefetch_related(
          "licencias"
      ),
      pk=maestro_id,
  )
  estado_filtro = request.GET.get("estado", PerfilMaestro.Estado)
  context = {
      "rol": _rol(request),
      "usuario": request.user,
      "perfil": perfil,
      "estado_filtro": estado_filtro,
  }
  return render(request, "accounts/detalle_postulante.html", context)

@login_required
def ver_carnet_maestro(request, maestro_id):
  _requiere_moderador(request)
  perfil = get_object_or_404(PerfilMaestro, pk=maestro_id)

  if not perfil.foto_carnet:
    raise Http404("El postulante no tiene foto de carné registrada.")

  content_type, _ = mimetypes.guess_type(perfil.foto_carnet.name)
  return FileResponse(
      perfil.foto_carnet.open("rb"),
      content_type=content_type or "application/octet-stream",
  )