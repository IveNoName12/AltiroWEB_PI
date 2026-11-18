from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from .models import Cotizacion
from .services import aceptar_cotizacion

@login_required
def aceptar_cotizacion_view(request, cotizacion_id):
    if request.method != "POST":
        return JsonResponse({"detail": "Método no permitido."}, status=405)
    cotizacion = get_object_or_404(Cotizacion, pk=cotizacion_id)
    try:
        orden = aceptar_cotizacion(cotizacion_id=cotizacion.pk, cliente=request.user)
    except (ValidationError, PermissionError) as exc:
        return JsonResponse({"detail": str(exc)}, status=400)
    return JsonResponse({"orden_id": orden.pk, "estado": orden.estado}, status=201)
