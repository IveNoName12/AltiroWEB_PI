from decimal import Decimal, InvalidOperation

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
from .models import Cotizacion, Orden, Solicitud
from .services import (
    aceptar_cotizacion,
    cambiar_estado_orden,
    crear_solicitud,
    registrar_evaluacion_orden,
    serializar_solicitud_para_maestro,
)

from .services import aceptar_cotizacion, crear_cotizacion, crear_solicitud, serializar_solicitud_para_maestro

from .services import (
    aceptar_cotizacion,
    crear_cotizacion,
    crear_solicitud,
    editar_solicitud,
    eliminar_solicitud,
    serializar_solicitud_para_maestro,
)

from django.db.models import Q
from datetime import datetime
from django.utils import timezone


@login_required
def disponibilidad_maestro_view(request):
    perfil = getattr(request.user, "perfil_maestro", None)
    if not perfil:
        raise PermissionDenied("Solo los maestros pueden gestionar disponibilidad.")

    if request.method == "POST":
        inicio_str = request.POST.get("inicio", "").strip()
        fin_str = request.POST.get("fin", "").strip()
        try:
            inicio_naive = datetime.fromisoformat(inicio_str)
            fin_naive = datetime.fromisoformat(fin_str)
            tz = timezone.get_current_timezone()
            inicio_dt = timezone.make_aware(inicio_naive, tz) if timezone.is_naive(inicio_naive) else inicio_naive
            fin_dt = timezone.make_aware(fin_naive, tz) if timezone.is_naive(fin_naive) else fin_naive

            if fin_dt <= inicio_dt:
                raise ValidationError("La hora de fin debe ser posterior a la de inicio.")
            if inicio_dt <= timezone.now():
                raise ValidationError("El bloque debe iniciar en el futuro.")

            bloque = BloqueDisponibilidad(maestro=perfil, inicio=inicio_dt, fin=fin_dt)
            bloque.full_clean()
            bloque.save()
        except ValueError:
            messages.error(request, "Ingresa fechas y horas válidas.")
        except ValidationError as exc:
            msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
            messages.error(request, msg)
        else:
            messages.success(request, "Bloque horario agregado a tu agenda.")
            return redirect("requests:disponibilidad_maestro")

    bloques = BloqueDisponibilidad.objects.filter(maestro=perfil).order_by("inicio")
    return render(
        request,
        "requests/disponibilidad_maestro.html",
        {"bloques": bloques, "perfil": perfil},
    )


@login_required
@require_POST
def eliminar_bloque_maestro_view(request, bloque_id):
    perfil = getattr(request.user, "perfil_maestro", None)
    if not perfil:
        raise PermissionDenied("Solo los maestros pueden eliminar bloques.")

    bloque = get_object_or_404(BloqueDisponibilidad, pk=bloque_id, maestro=perfil)
    if bloque.reservado:
        messages.error(request, "No puedes eliminar un bloque que ya está reservado por una orden.")
    elif bloque.cotizaciones.exists() or bloque.solicitudes.exists():
        messages.error(request, "No puedes eliminar un bloque asociado a solicitudes o cotizaciones.")
    else:
        bloque.delete()
        messages.success(request, "Bloque horario eliminado.")
    return redirect("requests:disponibilidad_maestro")


@login_required
def cotizaciones_maestro_view(request):
    perfil = getattr(request.user, "perfil_maestro", None)
    if not perfil:
        raise PermissionDenied("Solo los maestros pueden acceder a cotizaciones.")

    cotizaciones_enviadas = (
        Cotizacion.objects.filter(maestro=perfil)
        .select_related("solicitud", "solicitud__servicio", "solicitud__comuna", "bloque")
        .order_by("-creada_en")
    )
    ids_ya_cotizadas = cotizaciones_enviadas.values_list("solicitud_id", flat=True)

    solicitudes_disponibles_qs = (
        Solicitud.objects.filter(estado__in=[Solicitud.Estado.ABIERTA, Solicitud.Estado.COTIZADA])
        .exclude(pk__in=ids_ya_cotizadas)
        .select_related("servicio", "comuna", "cliente")
        .order_by("-creada_en")
    )
    solicitudes_disponibles = [serializar_solicitud_para_maestro(s) for s in solicitudes_disponibles_qs]

    return render(
        request,
        "requests/cotizaciones_maestro.html",
        {
            "perfil": perfil,
            "cotizaciones_enviadas": cotizaciones_enviadas,
            "solicitudes_disponibles": solicitudes_disponibles,
        },
    )


@login_required
def mis_solicitudes_view(request):
    solicitudes = (
        Solicitud.objects.filter(cliente=request.user)
        .select_related("servicio", "comuna", "bloque")
        .prefetch_related("cotizaciones")
        .order_by("-creada_en")
    )
    return render(
        request,
        "requests/mis_solicitudes.html",
        {"solicitudes": solicitudes},
    )


@login_required
def editar_solicitud_view(request, solicitud_id):
    solicitud = get_object_or_404(
        Solicitud.objects.select_related("servicio", "comuna", "bloque"),
        pk=solicitud_id,
        cliente=request.user,
    )
    if solicitud.estado not in {Solicitud.Estado.ABIERTA, Solicitud.Estado.COTIZADA} or hasattr(solicitud, "orden"):
        messages.error(request, "Esta solicitud ya no se puede editar.")
        return redirect("requests:mis_solicitudes")

    servicios = Servicio.objects.filter(activo=True).order_by("nombre")
    comunas = Comuna.objects.filter(activa=True).order_by("nombre")
    bloques = BloqueDisponibilidad.objects.filter(
        reservado=False,
        fin__gte=timezone.now(),
    ).select_related("maestro", "maestro__usuario").order_by("inicio")

    form_data = {
        "servicio_id": request.POST.get("servicio", str(solicitud.servicio_id)).strip(),
        "comuna_id": request.POST.get("comuna", str(solicitud.comuna_id)).strip(),
        "bloque_id": request.POST.get("bloque", str(solicitud.bloque_id or "")).strip(),
        "direccion": request.POST.get("direccion", solicitud.direccion).strip(),
        "descripcion": request.POST.get("descripcion", solicitud.descripcion).strip(),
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
            editar_solicitud(
                solicitud_id=solicitud.pk,
                cliente=request.user,
                servicio=servicio,
                comuna=comuna,
                descripcion=form_data["descripcion"],
                direccion=form_data["direccion"],
                bloque=bloque,
            )
        except (PermissionDenied, ValidationError) as exc:
            msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
            messages.error(request, msg)
        else:
            messages.success(request, f"Solicitud #{solicitud.pk} actualizada correctamente.")
            return redirect("requests:mis_solicitudes")

    return render(
        request,
        "requests/editar_solicitud.html",
        {
            "solicitud": solicitud,
            "servicios": servicios,
            "comunas": comunas,
            "bloques": bloques,
            "form_data": form_data,
        },
    )


@login_required
@require_POST
def eliminar_solicitud_view(request, solicitud_id):
    try:
        resultado = eliminar_solicitud(solicitud_id=solicitud_id, cliente=request.user)
    except (PermissionDenied, ValidationError) as exc:
        msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
        messages.error(request, msg)
    else:
        if resultado == "cancelar_solicitud":
            messages.info(request, f"Solicitud #{solicitud_id} cancelada (tenía cotizaciones asociadas).")
        else:
            messages.success(request, f"Solicitud #{solicitud_id} eliminada correctamente.")
    return redirect("requests:mis_solicitudes")


@login_required
def detalle_solicitud_cliente_view(request, solicitud_id):
    solicitud = get_object_or_404(
        Solicitud.objects.select_related("servicio", "comuna", "bloque", "cliente"),
        pk=solicitud_id,
        cliente=request.user,
    )
    cotizaciones = (
        solicitud.cotizaciones.select_related("maestro", "maestro__usuario", "bloque")
        .order_by("monto", "-creada_en")
    )
    orden = getattr(solicitud, "orden", None)

    if request.method == "POST":
        cotizacion_id = request.POST.get("cotizacion_id")
        try:
            orden_creada = aceptar_cotizacion(
                cotizacion_id=cotizacion_id,
                cliente=request.user,
            )
        except PermissionDenied as exc:
            messages.error(request, str(exc))
        except ValidationError as exc:
            msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
            messages.error(request, msg)
        else:
            messages.success(
                request,
                f"Cotización aceptada. Se generó la orden #{orden_creada.pk}.",
            )
            return redirect("requests:detalle_solicitud", solicitud_id=solicitud.pk)

    return render(
        request,
        "requests/detalle_solicitud.html",
        {
            "solicitud": solicitud,
            "cotizaciones": cotizaciones,
            "orden": orden,
            "ahora": timezone.now(),
        },
    )


@login_required
def cotizar_solicitud_view(request, solicitud_id):
    perfil = getattr(request.user, "perfil_maestro", None)
    if not perfil:
        raise PermissionDenied("Solo los maestros pueden enviar cotizaciones.")

    solicitud = get_object_or_404(
        Solicitud.objects.select_related("servicio", "comuna", "bloque"),
        pk=solicitud_id,
    )
    bloques_libres = BloqueDisponibilidad.objects.filter(
        maestro=perfil,
        reservado=False,
        fin__gt=timezone.now(),
    ).order_by("inicio")

    if request.method == "POST":
        monto_raw = request.POST.get("monto", "").strip()
        bloque_id = request.POST.get("bloque", "").strip()
        horas_raw = request.POST.get("horas_vigencia", "48").strip() or "48"

        try:
            monto = Decimal(monto_raw)
            horas_vigencia = int(horas_raw)
            cotizacion = crear_cotizacion(
                solicitud_id=solicitud.pk,
                maestro=perfil,
                bloque_id=bloque_id,
                monto=monto,
                horas_vigencia=horas_vigencia,
            )
        except (InvalidOperation, ValueError):
            messages.error(request, "Ingresa un monto y vigencia válidos.")
        except ValidationError as exc:
            msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
            messages.error(request, msg)
        else:
            messages.success(
                request,
                f"Cotización #{cotizacion.pk} enviada por ${cotizacion.monto}.",
            )
            return redirect("dashboard")

    return render(
        request,
        "requests/cotizar_solicitud.html",
        {
            "solicitud": serializar_solicitud_para_maestro(solicitud),
            "bloques_libres": bloques_libres,
            "perfil": perfil,
        },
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

@login_required
def mis_ordenes_view(request):
    ordenes = (
        Orden.objects.filter(Q(cliente=request.user) | Q(maestro__usuario=request.user))
        .select_related("solicitud", "solicitud__servicio", "solicitud__comuna", "cliente", "maestro", "maestro__usuario", "bloque")
        .order_by("-creada_en")
    )
    es_maestro = hasattr(request.user, "perfil_maestro")
    return render(
        request,
        "requests/mis_ordenes.html",
        {"ordenes": ordenes, "es_maestro": es_maestro},
    )


@login_required
def detalle_orden_view(request, orden_id):
    orden = get_object_or_404(
        Orden.objects.select_related(
            "solicitud",
            "solicitud__servicio",
            "solicitud__comuna",
            "cliente",
            "maestro",
            "maestro__usuario",
            "bloque",
        ),
        Q(cliente=request.user) | Q(maestro__usuario=request.user),
        pk=orden_id,
    )
    es_maestro = orden.maestro.usuario_id == request.user.id
    evaluaciones = orden.evaluaciones.select_related("evaluador", "evaluado").order_by("creado_en")
    ya_evaluo = evaluaciones.filter(evaluador=request.user).exists()

    if request.method == "POST":
        accion = request.POST.get("accion", "").strip()

        if accion == "cambiar_estado":
            nuevo_estado = request.POST.get("nuevo_estado", "").strip()
            try:
                cambiar_estado_orden(
                    orden_id=orden.pk,
                    usuario=request.user,
                    nuevo_estado=nuevo_estado,
                )
            except (PermissionDenied, ValidationError) as exc:
                msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
                messages.error(request, msg)
            else:
                messages.success(request, "Estado de la orden actualizado correctamente.")
            return redirect("requests:detalle_orden", orden_id=orden.pk)

        if accion == "evaluar":
            puntaje = request.POST.get("puntaje")
            comentario = request.POST.get("comentario", "")
            es_reclamo = request.POST.get("es_reclamo") == "on"
            try:
                registrar_evaluacion_orden(
                    orden_id=orden.pk,
                    evaluador=request.user,
                    puntaje=puntaje,
                    comentario=comentario,
                    es_reclamo=es_reclamo,
                )
            except (PermissionDenied, ValidationError) as exc:
                msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
                messages.error(request, msg)
            else:
                messages.success(request, "Evaluación registrada correctamente.")
            return redirect("requests:detalle_orden", orden_id=orden.pk)

    return render(
        request,
        "requests/detalle_orden.html",
        {
            "orden": orden,
            "es_maestro": es_maestro,
            "evaluaciones": evaluaciones,
            "ya_evaluo": ya_evaluo,
        },
    )