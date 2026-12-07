from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_POST

from .models import Cotizacion, Solicitud
from .services import aceptar_cotizacion, serializar_solicitud_para_maestro


@login_required
@require_POST
def aceptar_cotizacion_view(request, cotizacion_id):
    cotizacion = get_object_or_404(Cotizacion, pk=cotizacion_id)
    try:
        orden = aceptar_cotizacion(cotizacion_id=cotizacion.pk, cliente=request.user)
    except PermissionDenied as exc:
        return JsonResponse({"detail": str(exc)}, status=403)
    except ValidationError as exc:
        return JsonResponse(
            {"detail": exc.messages[0] if getattr(exc, "messages", None) else str(exc)},
            status=400,
        )
    return JsonResponse({"orden_id": orden.pk, "estado": orden.estado}, status=201)


@login_required
@require_GET
def solicitudes_pendientes_maestro_view(request):
    if not hasattr(request.user, "perfil_maestro"):
        return JsonResponse({"detail": "Solo disponible para maestros."}, status=403)

    solicitudes = (
        Solicitud.objects.filter(estado__in=[Solicitud.Estado.ABIERTA, Solicitud.Estado.COTIZADA])
        .select_related("servicio", "comuna", "cliente")
    )
    data = [serializar_solicitud_para_maestro(s) for s in solicitudes]
    return JsonResponse({"solicitudes": data}, status=200)