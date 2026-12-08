from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from catalog.models import Comuna, Servicio
from scheduling.models import BloqueDisponibilidad
from .models import Cotizacion, Solicitud
from .services import (
    aceptar_cotizacion,
    crear_solicitud,
    serializar_solicitud_para_maestro,
)


@login_required
@require_POST
def aceptar_cotizacion_view(request, cotizacion_id):
    cotizacion = get_object_or_404(Cotizacion, pk=cotizacion_id)
    try:
        orden = aceptar_cotizacion(cotizacion_id=cotizacion.pk, cliente=request.user)
    except PermissionDenied as exc:
        return JsonResponse({"detail": str(exc)}, status=403)
    except ValidationError as exc:
        msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
        return JsonResponse({"detail": msg}, status=400)
    return JsonResponse({"orden_id": orden.pk, "estado": orden.estado}, status=201)


@login_required
def crear_solicitud_view(request):
    servicios = Servicio.objects.filter(activo=True).order_by("nombre")
    comunas = Comuna.objects.filter(activa=True).order_by("nombre")
    bloques = BloqueDisponibilidad.objects.filter(
        reservado=False,
        fin__gte=timezone.now(),
    ).select_related("maestro", "maestro__usuario").order_by("inicio")

    form_data = {
        "servicio_id": request.POST.get("servicio", "").strip(),
        "comuna_id": request.POST.get("comuna", "").strip(),
        "bloque_id": request.POST.get("bloque", "").strip(),
        "direccion": request.POST.get("direccion", "").strip(),
        "descripcion": request.POST.get("descripcion", "").strip(),
    }

    if request.method == "POST":
        servicio = get_object_or_404(Servicio, pk=form_data["servicio_id"], activo=True)
        comuna = get_object_or_404(Comuna, pk=form_data["comuna_id"], activa=True)
        bloque = (
            get_object_or_404(BloqueDisponibilidad, pk=form_data["bloque_id"])
            if form_data["bloque_id"]
            else None
        )

        try:
            solicitud = crear_solicitud(
                cliente=request.user,
                servicio=servicio,
                comuna=comuna,
                descripcion=form_data["descripcion"],
                direccion=form_data["direccion"],
                bloque=bloque,
            )
        except ValidationError as exc:
            msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
            messages.error(request, msg)
        else:
            messages.success(
                request,
                f"Solicitud #{solicitud.pk} creada con estado {solicitud.get_estado_display()}.",
            )
            return redirect(reverse("dashboard"))

    context = {
        "servicios": servicios,
        "comunas": comunas,
        "bloques": bloques,
        "form_data": form_data,
    }
    return render(request, "requests/crear_solicitud.html", context)


@login_required
@require_GET
def solicitudes_pendientes_maestro_view(request):
    if not hasattr(request.user, "perfil_maestro"):
        return JsonResponse({"detail": "Solo disponible para maestros."}, status=403)

    solicitudes = Solicitud.objects.filter(
        estado__in=[Solicitud.Estado.ABIERTA, Solicitud.Estado.COTIZADA]
    ).select_related("servicio", "comuna", "cliente")
    data = [serializar_solicitud_para_maestro(s) for s in solicitudes]
    return JsonResponse({"solicitudes": data}, status=200)