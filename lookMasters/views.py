from django.shortcuts import render
from django.utils import timezone
from catalog.models import Comuna, Servicio
from masters.models import PerfilMaestro
from scheduling.models import BloqueDisponibilidad


def masters(request):
    oficio_query = request.GET.get("oficio", "").strip()
    comuna_id = request.GET.get("comuna", "").strip()
    fecha_str = request.GET.get("horario", "").strip()

    qs = (
        PerfilMaestro.objects.filter(
            activo=True,
            estado_curaduria=PerfilMaestro.Estado.APROBADO,
        )
        .select_related("usuario")
        .prefetch_related("licencias", "bloques")
    )

    if oficio_query:
        qs = qs.filter(especialidad__icontains=oficio_query)

    if fecha_str:
        qs = qs.filter(
            bloques__reservado=False,
            bloques__inicio__date=fecha_str,
            bloques__fin__gte=timezone.now(),
        )

    criterio_orden = "Ordenados por habilitación vigente y registro más reciente"
    maestros = list(qs.distinct().order_by("-id"))

    sugerencias_comuna = []
    sugerencias_horario = []
    if not maestros:
        sugerencias_comuna = list(Comuna.objects.filter(activa=True)[:3])
        sugerencias_horario = list(
            BloqueDisponibilidad.objects.filter(
                reservado=False,
                inicio__gte=timezone.now(),
            )
            .select_related("maestro", "maestro__usuario")[:3]
        )

    context = {
        "maestros": maestros,
        "criterio_orden": criterio_orden,
        "sugerencias_comuna": sugerencias_comuna,
        "sugerencias_horario": sugerencias_horario,
        "servicios": Servicio.objects.filter(activo=True),
        "comunas": Comuna.objects.filter(activa=True),
        "filtros": {
            "oficio": oficio_query,
            "comuna": comuna_id,
            "horario": fecha_str,
        },
    }
    return render(request, "masters/maestros.html", context)