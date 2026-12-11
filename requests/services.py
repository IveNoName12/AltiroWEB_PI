from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.models import EventoAuditoria
from commissions.models import Comision
from .models import Cotizacion, Orden, Solicitud
from datetime import timedelta
from scheduling.models import BloqueDisponibilidad
from .models import Cotizacion, Orden, ReclamoEvaluacion, Solicitud


def cambiar_estado_orden(*, orden_id, usuario, nuevo_estado):
    """Gestiona la transición de estado de la Orden (reservada -> en_proceso -> completada / cancelada)."""
    transiciones_permitidas = {
        Orden.Estado.RESERVADA: {Orden.Estado.EN_PROCESO, Orden.Estado.CANCELADA},
        Orden.Estado.EN_PROCESO: {Orden.Estado.COMPLETADA, Orden.Estado.CANCELADA},
        Orden.Estado.COMPLETADA: set(),
        Orden.Estado.CANCELADA: set(),
    }

    with transaction.atomic():
        orden = (
            Orden.objects.select_for_update()
            .select_related("solicitud", "cotizacion", "bloque", "maestro", "maestro__usuario", "cliente")
            .get(pk=orden_id)
        )
        es_cliente = orden.cliente_id == usuario.id
        es_maestro = orden.maestro.usuario_id == usuario.id

        if not (es_cliente or es_maestro):
            raise PermissionDenied("No tienes permisos sobre esta orden.")

        if nuevo_estado not in transiciones_permitidas.get(orden.estado, set()):
            raise ValidationError("Transición de estado no permitida para esta orden.")

        if nuevo_estado in {Orden.Estado.EN_PROCESO, Orden.Estado.COMPLETADA} and not es_maestro:
            raise PermissionDenied("Solo el maestro asignado puede iniciar o finalizar el trabajo.")

        orden.estado = nuevo_estado
        orden.save(update_fields=["estado"])

        if nuevo_estado == Orden.Estado.COMPLETADA:
            orden.solicitud.estado = Solicitud.Estado.CERRADA
            orden.solicitud.save(update_fields=["estado"])

        elif nuevo_estado == Orden.Estado.CANCELADA:
            orden.bloque.reservado = False
            orden.bloque.save(update_fields=["reservado"])
            orden.solicitud.estado = Solicitud.Estado.CANCELADA
            orden.solicitud.save(update_fields=["estado"])

        EventoAuditoria.objects.create(
            actor=usuario,
            accion=f"orden_{nuevo_estado}",
            entidad="Orden",
            entidad_id=orden.pk,
            datos={"nuevo_estado": nuevo_estado},
        )
        return orden


def registrar_evaluacion_orden(*, orden_id, evaluador, puntaje, comentario="", es_reclamo=False):
    """Permite que cliente o maestro evalúe una orden completada una única vez."""
    comentario = (comentario or "").strip()
    try:
        puntaje_int = int(puntaje)
    except (TypeError, ValueError):
        raise ValidationError("El puntaje debe ser un número entero entre 1 y 5.")

    if not (1 <= puntaje_int <= 5):
        raise ValidationError("El puntaje debe estar entre 1 y 5.")

    with transaction.atomic():
        orden = (
            Orden.objects.select_for_update()
            .select_related("cliente", "maestro", "maestro__usuario")
            .get(pk=orden_id)
        )
        if orden.estado != Orden.Estado.COMPLETADA:
            raise ValidationError("Solo se pueden evaluar órdenes completadas.")

        if evaluador.id == orden.cliente_id:
            evaluado = orden.maestro.usuario
        elif evaluador.id == orden.maestro.usuario_id:
            evaluado = orden.cliente
        else:
            raise PermissionDenied("No participaste en esta orden.")

        if ReclamoEvaluacion.objects.filter(orden=orden, evaluador=evaluador).exists():
            raise ValidationError("Ya registraste una evaluación para esta orden.")

        evaluacion = ReclamoEvaluacion.objects.create(
            orden=orden,
            evaluador=evaluador,
            evaluado=evaluado,
            puntaje=puntaje_int,
            comentario=comentario,
            es_reclamo=bool(es_reclamo),
        )

        EventoAuditoria.objects.create(
            actor=evaluador,
            accion="evaluar_orden",
            entidad="ReclamoEvaluacion",
            entidad_id=evaluacion.pk,
            datos={
                "orden_id": orden.pk,
                "puntaje": puntaje_int,
                "es_reclamo": bool(es_reclamo),
            },
        )
        return evaluacion

def crear_cotizacion(*, solicitud_id, maestro, bloque_id, monto, horas_vigencia=48):
    """Crea una cotización del maestro sobre una solicitud abierta o cotizada."""
    if not getattr(maestro, "esta_habilitado", False):
        raise ValidationError("Tu perfil de maestro no está habilitado para cotizar.")
    if monto is None or Decimal(monto) < 0:
        raise ValidationError("El monto de la cotización debe ser mayor o igual a 0.")

    with transaction.atomic():
        solicitud = Solicitud.objects.select_for_update().get(pk=solicitud_id)
        if solicitud.estado not in {Solicitud.Estado.ABIERTA, Solicitud.Estado.COTIZADA}:
            raise ValidationError("La solicitud ya no admite nuevas cotizaciones.")

        if Cotizacion.objects.filter(solicitud=solicitud, maestro=maestro).exists():
            raise ValidationError("Ya enviaste una cotización para esta solicitud.")

        bloque = (
            BloqueDisponibilidad.objects.select_for_update()
            .filter(pk=bloque_id, maestro=maestro)
            .first()
        )
        if not bloque:
            raise ValidationError("Debes seleccionar un bloque horario válido de tu agenda.")
        if bloque.reservado:
            raise ValidationError("El bloque horario seleccionado ya está reservado.")

        ahora = timezone.now()
        cotizacion = Cotizacion.objects.create(
            solicitud=solicitud,
            maestro=maestro,
            bloque=bloque,
            monto=Decimal(monto),
            vence_en=ahora + timedelta(hours=int(horas_vigencia)),
            estado=Cotizacion.Estado.PENDIENTE,
        )

        if solicitud.estado == Solicitud.Estado.ABIERTA:
            solicitud.estado = Solicitud.Estado.COTIZADA
            solicitud.save(update_fields=["estado"])

        EventoAuditoria.objects.create(
            actor=maestro.usuario,
            accion="crear_cotizacion",
            entidad="Cotizacion",
            entidad_id=cotizacion.pk,
            datos={
                "solicitud_id": solicitud.pk,
                "bloque_id": bloque.pk,
                "monto": str(cotizacion.monto),
            },
        )
        return cotizacion


def aceptar_cotizacion(*, cotizacion_id, cliente):
    """Acepta una cotización una sola vez y reserva su bloque sin doble reserva."""
    with transaction.atomic():
        cotizacion = (
            Cotizacion.objects.select_for_update()
            .select_related("solicitud", "bloque__maestro")
            .get(pk=cotizacion_id)
        )
        solicitud = Solicitud.objects.select_for_update().get(pk=cotizacion.solicitud_id)
        bloque = (
            cotizacion.bloque.__class__.objects.select_for_update()
            .get(pk=cotizacion.bloque_id)
        )
        if solicitud.cliente_id != cliente.id:
            raise PermissionDenied("No tienes acceso a esta solicitud.")
        if not cotizacion.esta_vigente():
            raise ValidationError("La cotización no está vigente.")
        if solicitud.estado != Solicitud.Estado.COTIZADA:
            raise ValidationError("La solicitud ya no acepta cotizaciones.")
        if bloque.reservado:
            raise ValidationError("El bloque horario ya fue reservado.")
        if not cotizacion.maestro.esta_habilitado:
            raise ValidationError("El maestro no está habilitado para operar.")

        try:
            orden = Orden.objects.create(
                solicitud=solicitud,
                cotizacion=cotizacion,
                cliente=cliente,
                maestro=cotizacion.maestro,
                bloque=bloque,
                monto=cotizacion.monto,
            )
        except IntegrityError as exc:
            raise ValidationError("La solicitud ya tiene una orden aceptada.") from exc

        bloque.reservado = True
        bloque.save(update_fields=["reservado"])

        cotizacion.estado = Cotizacion.Estado.ACEPTADA
        cotizacion.save(update_fields=["estado"])

        Cotizacion.objects.filter(solicitud=solicitud).exclude(pk=cotizacion.pk).update(
            estado=Cotizacion.Estado.RECHAZADA
        )

        solicitud.estado = Solicitud.Estado.ACEPTADA
        solicitud.save(update_fields=["estado"])

        base = Decimal(orden.monto)
        tasa = Decimal("0.1200")
        iva = Decimal("0.1900")
        comision = (base * tasa).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        monto_iva = (comision * iva).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

        Comision.objects.create(
            orden=orden,
            tasa=tasa,
            iva=iva,
            monto_base=base,
            monto_comision=comision,
            monto_iva=monto_iva,
        )

        EventoAuditoria.objects.create(
            actor=cliente,
            accion="aceptar_cotizacion",
            entidad="Orden",
            entidad_id=orden.pk,
            datos={"cotizacion_id": cotizacion.pk, "bloque_id": bloque.pk},
        )
        return orden


def crear_solicitud(*, cliente, servicio, comuna, descripcion, direccion, bloque=None):
    """Crea una solicitud con precio publicado en servidor y registra auditoría."""
    descripcion = (descripcion or "").strip()
    direccion = (direccion or "").strip()

    if not descripcion:
        raise ValidationError("Debes ingresar una descripción del servicio requerido.")
    if not direccion:
        raise ValidationError("Debes ingresar la dirección donde se realizará el trabajo.")
    if not getattr(servicio, "activo", True):
        raise ValidationError("El servicio seleccionado no está disponible.")
    if not getattr(comuna, "activa", True):
        raise ValidationError("La comuna seleccionada no está disponible.")

    with transaction.atomic():
        bloque_bloqueado = None
        if bloque is not None:
            bloque_bloqueado = (
                bloque.__class__.objects.select_for_update().get(pk=bloque.pk)
            )
            if bloque_bloqueado.reservado:
                raise ValidationError("El bloque horario seleccionado ya no está disponible.")

        solicitud = Solicitud.objects.create(
            cliente=cliente,
            servicio=servicio,
            comuna=comuna,
            descripcion=descripcion,
            direccion=direccion,
            estado=Solicitud.Estado.ABIERTA,
        )

        campos_a_actualizar = []
        if hasattr(solicitud, "precio_publicado"):
            solicitud.precio_publicado = servicio.tarifa_referencial
            campos_a_actualizar.append("precio_publicado")
        if hasattr(solicitud, "bloque_id") and bloque_bloqueado is not None:
            solicitud.bloque = bloque_bloqueado
            campos_a_actualizar.append("bloque")
        if campos_a_actualizar:
            solicitud.save(update_fields=campos_a_actualizar)

        EventoAuditoria.objects.create(
            actor=cliente,
            accion="crear_solicitud",
            entidad="Solicitud",
            entidad_id=solicitud.pk,
            datos={
                "servicio_id": servicio.pk,
                "comuna_id": comuna.pk,
                "bloque_id": bloque_bloqueado.pk if bloque_bloqueado else None,
                "precio_publicado": str(servicio.tarifa_referencial),
            },
        )
        return solicitud


def serializar_solicitud_para_maestro(solicitud):
    """Expone solo datos no sensibles mientras la solicitud esté pendiente."""
    datos = {
        "id": solicitud.pk,
        "servicio": str(solicitud.servicio),
        "comuna": str(solicitud.comuna),
        "bloque_id": getattr(solicitud, "bloque_id", None),
        "descripcion": solicitud.descripcion,
        "precio_publicado": getattr(
            solicitud, "precio_publicado", getattr(solicitud.servicio, "tarifa_referencial", None)
        ),
        "estado": solicitud.estado,
        "creada_en": solicitud.creada_en,
    }
    if solicitud.estado not in {Solicitud.Estado.ABIERTA, Solicitud.Estado.COTIZADA}:
        datos["cliente_nombre"] = (
            solicitud.cliente.get_full_name() or solicitud.cliente.username
        )
        datos["direccion"] = solicitud.direccion
    return datos

def editar_solicitud(*, solicitud_id, cliente, servicio, comuna, descripcion, direccion, bloque=None):
    """Permite editar una solicitud mientras esté abierta o cotizada (sin orden aceptada)."""
    descripcion = (descripcion or "").strip()
    direccion = (direccion or "").strip()

    if not descripcion:
        raise ValidationError("Debes ingresar una descripción del servicio requerido.")
    if not direccion:
        raise ValidationError("Debes ingresar la dirección donde se realizará el trabajo.")
    if not getattr(servicio, "activo", True):
        raise ValidationError("El servicio seleccionado no está disponible.")
    if not getattr(comuna, "activa", True):
        raise ValidationError("La comuna seleccionada no está disponible.")

    with transaction.atomic():
        solicitud = Solicitud.objects.select_for_update().get(pk=solicitud_id)
        if solicitud.cliente_id != cliente.id:
            raise PermissionDenied("No tienes acceso a esta solicitud.")
        if solicitud.estado not in {Solicitud.Estado.ABIERTA, Solicitud.Estado.COTIZADA} or hasattr(solicitud, "orden"):
            raise ValidationError("Solo puedes editar solicitudes que aún no tienen una orden aceptada.")

        bloque_bloqueado = None
        if bloque is not None:
            bloque_bloqueado = bloque.__class__.objects.select_for_update().get(pk=bloque.pk)
            if bloque_bloqueado.reservado and solicitud.bloque_id != bloque_bloqueado.pk:
                raise ValidationError("El bloque horario seleccionado ya no está disponible.")

        solicitud.servicio = servicio
        solicitud.comuna = comuna
        solicitud.descripcion = descripcion
        solicitud.direccion = direccion
        solicitud.bloque = bloque_bloqueado
        solicitud.precio_publicado = servicio.tarifa_referencial
        solicitud.save(
            update_fields=[
                "servicio",
                "comuna",
                "descripcion",
                "direccion",
                "bloque",
                "precio_publicado",
            ]
        )

        EventoAuditoria.objects.create(
            actor=cliente,
            accion="editar_solicitud",
            entidad="Solicitud",
            entidad_id=solicitud.pk,
            datos={
                "servicio_id": servicio.pk,
                "comuna_id": comuna.pk,
                "bloque_id": bloque_bloqueado.pk if bloque_bloqueado else None,
            },
        )
        return solicitud


def eliminar_solicitud(*, solicitud_id, cliente):
    """Elimina (o cancela si ya tiene cotizaciones) una solicitud sin orden aceptada."""
    with transaction.atomic():
        solicitud = Solicitud.objects.select_for_update().get(pk=solicitud_id)
        if solicitud.cliente_id != cliente.id:
            raise PermissionDenied("No tienes acceso a esta solicitud.")
        if hasattr(solicitud, "orden") or solicitud.estado == Solicitud.Estado.ACEPTADA:
            raise ValidationError("No puedes eliminar una solicitud que ya tiene una orden aceptada.")

        tiene_cotizaciones = solicitud.cotizaciones.exists()
        solicitud_pk = solicitud.pk

        if tiene_cotizaciones:
            solicitud.cotizaciones.filter(estado=Cotizacion.Estado.PENDIENTE).update(
                estado=Cotizacion.Estado.RECHAZADA
            )
            solicitud.estado = Solicitud.Estado.CANCELADA
            solicitud.save(update_fields=["estado"])
            accion_auditoria = "cancelar_solicitud"
        else:
            solicitud.delete()
            accion_auditoria = "eliminar_solicitud"

        EventoAuditoria.objects.create(
            actor=cliente,
            accion=accion_auditoria,
            entidad="Solicitud",
            entidad_id=solicitud_pk,
            datos={"tenia_cotizaciones": tiene_cotizaciones},
        )
        return accion_auditoria