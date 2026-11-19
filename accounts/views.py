from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from accounts.models import Usuario
from audit.models import EventoAuditoria
from catalog.models import Servicio
from masters.models import PerfilMaestro
from requests.models import Cotizacion, Orden, Solicitud
from masters.models import PerfilMaestro, Licencia


def _rol(request):
    try:
        return request.user.perfil_altiro.rol
    except Usuario.DoesNotExist as exc:
        raise PermissionDenied("La cuenta no tiene un rol configurado.") from exc

@login_required
def dashboard(request):
    rol = _rol(request)
    context = {"rol": rol, "usuario": request.user}
    if rol == Usuario.Rol.CLIENTE:
        context.update({
            "solicitudes": Solicitud.objects.filter(cliente=request.user).order_by("-creada_en")[:5],
            "ordenes": Orden.objects.filter(cliente=request.user).order_by("-creada_en")[:5],
            "cotizaciones": Cotizacion.objects.filter(solicitud__cliente=request.user, estado=Cotizacion.Estado.PENDIENTE).count(),
        })
        template = "accounts/dashboard_cliente.html"
    elif rol == Usuario.Rol.MAESTRO:
        perfil = getattr(request.user, "perfil_maestro", None)
        context.update({
            "perfil": perfil,
            "cotizaciones": Cotizacion.objects.filter(maestro=perfil).order_by("-creada_en")[:5] if perfil else [],
            "ordenes": Orden.objects.filter(maestro=perfil).order_by("-creada_en")[:5] if perfil else [],
            "bloques": perfil.bloques.filter(reservado=False).count() if perfil else 0,
        })
        template = "accounts/dashboard_maestro.html"
    else:
        context.update({
            "pendientes": PerfilMaestro.objects.filter(estado_curaduria=PerfilMaestro.Estado.PENDIENTE).count(),
            "maestros": PerfilMaestro.objects.count(),
            "servicios": Servicio.objects.filter(activo=True).count(),
            "eventos": EventoAuditoria.objects.count(),
        })
        template = "accounts/dashboard_moderador.html"
    return render(request, template, context)

@login_required
def dashboard_buscarMaestros(request):
  rol = _rol(request)

  # Filtramos los maestros que quieres mostrar en el portal
  maestros = PerfilMaestro.objects.filter(
      activo=True, estado_curaduria=PerfilMaestro.Estado.APROBADO
  )

  context = {
      "rol": rol,
      "usuario": request.user,
      "maestros": maestros,  # <- Agregamos los maestros al contexto del portal
  }
  template = "accounts/dashboard_buscarMastery.html"
  return render(request, template, context)