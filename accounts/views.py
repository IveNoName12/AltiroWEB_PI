import mimetypes
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.storage import default_storage
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import Usuario
from audit.models import EventoAuditoria
from catalog.models import Servicio
from masters.models import PerfilMaestro
from requests.models import Cotizacion, Orden, Solicitud


signer = TimestampSigner()


@login_required
def mi_perfil_view(request):
    user = request.user
    perfil_altiro = getattr(user, "perfil_altiro", None)
    perfil_maestro = getattr(user, "perfil_maestro", None)

    if request.method == "POST":
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        email = request.POST.get("email", "").strip()
        telefono = request.POST.get("telefono", "").strip()
        comuna = request.POST.get("comuna", "").strip()
        descripcion = request.POST.get("descripcion", "").strip()
        tarifa_raw = request.POST.get("tarifa_base", "").strip()
        foto_archivo = request.FILES.get("foto_perfil")

        try:
            if not first_name or not last_name:
                raise ValidationError("Debes ingresar tu nombre y apellido.")
            if not email:
                raise ValidationError("El correo electrónico no puede quedar vacío.")

            tarifa_val = None
            if perfil_maestro and tarifa_raw != "":
                tarifa_val = Decimal(tarifa_raw)
                if tarifa_val < 0:
                    raise ValidationError("La tarifa base debe ser mayor o igual a 0.")

            if foto_archivo:
                ext = foto_archivo.name.rsplit(".", 1)[-1].lower() if "." in foto_archivo.name else ""
                if ext not in {"jpg", "jpeg", "png", "webp"}:
                    raise ValidationError("La foto de perfil debe ser JPG, PNG o WEBP.")
                if foto_archivo.size > 5 * 1024 * 1024:
                    raise ValidationError("La foto de perfil no puede superar los 5 MB.")

            with transaction.atomic():
                user.first_name = first_name
                user.last_name = last_name
                user.email = email
                user.save(update_fields=["first_name", "last_name", "email"])

                if perfil_altiro:
                    perfil_altiro.telefono = telefono
                    perfil_altiro.comuna = comuna
                    perfil_altiro.save(update_fields=["telefono", "comuna"])

                if perfil_maestro:
                    perfil_maestro.descripcion = descripcion
                    campos_maestro = ["descripcion"]
                    if tarifa_val is not None:
                        perfil_maestro.tarifa_base = tarifa_val
                        campos_maestro.append("tarifa_base")
                    perfil_maestro.save(update_fields=campos_maestro)

            if foto_archivo:
                ruta_guardada = default_storage.save(
                    f"avatars/user_{user.pk}_{foto_archivo.name}",
                    foto_archivo,
                )
                request.session["avatar_url"] = default_storage.url(ruta_guardada)

        except (InvalidOperation, ValueError):
            messages.error(request, "Ingresa una tarifa base numérica válida.")
        except ValidationError as exc:
            msg = exc.messages[0] if getattr(exc, "messages", None) else str(exc)
            messages.error(request, msg)
        else:
            messages.success(request, "Tu perfil se actualizó correctamente.")
            return redirect("mi_perfil")

    return render(
        request,
        "accounts/mi_perfil.html",
        {
            "usuario_obj": user,
            "perfil_altiro": perfil_altiro,
            "perfil_maestro": perfil_maestro,
            "avatar_url": request.session.get("avatar_url"),
        },
    )

def generar_token_documento(doc_tipo, doc_id):
    return signer.sign(f"{doc_tipo}:{doc_id}")


def _validar_token_documento(token, tipo_esperado, id_esperado, max_age=300):
    raw = signer.unsign(token, max_age=max_age)
    doc_tipo, doc_id_str = raw.split(":", 1)
    if doc_tipo != tipo_esperado or int(doc_id_str) != int(id_esperado):
        raise BadSignature("Token no corresponde al documento.")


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
        "postulacion_pendiente": postulacion_pendiente,
    }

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
    perfiles = PerfilMaestro.objects.select_related("usuario").prefetch_related("licencias")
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
    motivo = request.POST.get("motivo", "").strip()

    acciones_permitidas = {
        PerfilMaestro.Estado.PENDIENTE: {"aprobar", "rechazar", "eliminar"},
        PerfilMaestro.Estado.APROBADO: {"suspender"},
        PerfilMaestro.Estado.RECHAZADO: {"aprobar", "eliminar"},
        PerfilMaestro.Estado.SUSPENDIDO: {"reintegrar", "eliminar"},
    }

    acciones_con_motivo = {"rechazar", "eliminar"}

    if accion in acciones_con_motivo and not motivo:
        messages.error(
            request,
            "Debes indicar un motivo para rechazar o eliminar la postulación.",
        )
        return redirect("detalle_postulante", maestro_id=perfil.pk)

    if accion not in acciones_permitidas.get(estado_actual, set()):
        messages.error(
            request,
            "Esa acción no está permitida para el estado actual del postulante.",
        )
        return redirect("detalle_postulante", maestro_id=perfil.pk)

    if accion in {"aprobar", "reintegrar"} and perfil.requiere_sec() and not perfil.tiene_sec_vigente():
        messages.error(
            request,
            "No se puede aprobar: el oficio de gas o electricidad requiere licencia SEC vigente.",
        )
        return redirect("detalle_postulante", maestro_id=perfil.pk)

    if accion in {"aprobar", "reintegrar"}:
        perfil.estado_curaduria = PerfilMaestro.Estado.APROBADO
        perfil.activo = True
        perfil.motivo_curaduria = motivo
        perfil.save(update_fields=["estado_curaduria", "activo", "motivo_curaduria"])
        EventoAuditoria.objects.create(
            actor=request.user,
            accion=accion,
            entidad="PerfilMaestro",
            entidad_id=perfil.pk,
            datos={"motivo": motivo, "estado": perfil.estado_curaduria},
        )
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
        perfil.motivo_curaduria = motivo
        perfil.save(update_fields=["estado_curaduria", "activo", "motivo_curaduria"])
        EventoAuditoria.objects.create(
            actor=request.user,
            accion="rechazar",
            entidad="PerfilMaestro",
            entidad_id=perfil.pk,
            datos={"motivo": motivo, "estado": perfil.estado_curaduria},
        )
        messages.info(request, "Postulación rechazada.")
        destino_url = f"{reverse('admin_curaduria')}?estado={PerfilMaestro.Estado.RECHAZADO}"

    elif accion == "suspender":
        perfil.estado_curaduria = PerfilMaestro.Estado.SUSPENDIDO
        perfil.activo = False
        perfil.motivo_curaduria = motivo
        perfil.save(update_fields=["estado_curaduria", "activo", "motivo_curaduria"])
        EventoAuditoria.objects.create(
            actor=request.user,
            accion="suspender",
            entidad="PerfilMaestro",
            entidad_id=perfil.pk,
            datos={"motivo": motivo, "estado": perfil.estado_curaduria},
        )
        messages.warning(request, "Maestro suspendido.")
        destino_url = f"{reverse('admin_curaduria')}?estado={PerfilMaestro.Estado.SUSPENDIDO}"

    elif accion == "eliminar":
        EventoAuditoria.objects.create(
            actor=request.user,
            accion="eliminar",
            entidad="PerfilMaestro",
            entidad_id=perfil.pk,
            datos={"motivo": motivo or "Eliminación de postulación"},
        )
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
        PerfilMaestro.objects.select_related("usuario").prefetch_related("licencias"),
        pk=maestro_id,
    )
    estado_filtro = request.GET.get("estado", PerfilMaestro.Estado.PENDIENTE)
    token_carnet = generar_token_documento("carnet", perfil.pk) if perfil.foto_carnet else ""
    context = {
        "rol": _rol(request),
        "usuario": request.user,
        "perfil": perfil,
        "estado_filtro": estado_filtro,
        "token_carnet": token_carnet,
    }
    return render(request, "accounts/detalle_postulante.html", context)


@login_required
def ver_carnet_maestro(request, maestro_id):
    _requiere_moderador(request)
    perfil = get_object_or_404(PerfilMaestro, pk=maestro_id)

    if not perfil.foto_carnet:
        raise Http404("El postulante no tiene foto de carné registrada.")

    token = request.GET.get("token", "")
    try:
        _validar_token_documento(token, "carnet", perfil.pk, max_age=300)
    except (BadSignature, SignatureExpired, ValueError):
        return HttpResponseForbidden("Enlace de documento inválido o expirado.")

    content_type, _ = mimetypes.guess_type(perfil.foto_carnet.name)
    return FileResponse(
        perfil.foto_carnet.open("rb"),
        content_type=content_type or "application/octet-stream",
    )