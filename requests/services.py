from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.models import EventoAuditoria
from commissions.models import Comision
from .models import Cotizacion, Orden, Solicitud


def aceptar_cotizacion(*, cotizacion_id, cliente):
    """Acepta una cotización una sola vez y reserva su bloque sin doble reserva."""
    with transaction.atomic():
        cotizacion = (Cotizacion.objects.select_for_update()
                      .select_related("solicitud", "bloque__maestro")
                      .get(pk=cotizacion_id))
        solicitud = Solicitud.objects.select_for_update().get(pk=cotizacion.solicitud_id)
        bloque = cotizacion.bloque.__class__.objects.select_for_update().get(pk=cotizacion.bloque_id)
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
                solicitud=solicitud, cotizacion=cotizacion, cliente=cliente,
                maestro=cotizacion.maestro, bloque=bloque, monto=cotizacion.monto,
            )
        except IntegrityError as exc:
            raise ValidationError("La solicitud ya tiene una orden aceptada.") from exc
        bloque.reservado = True
        bloque.save(update_fields=["reservado"])
        cotizacion.estado = Cotizacion.Estado.ACEPTADA
        cotizacion.save(update_fields=["estado"])
        Cotizacion.objects.filter(solicitud=solicitud).exclude(pk=cotizacion.pk).update(estado=Cotizacion.Estado.RECHAZADA)
        solicitud.estado = Solicitud.Estado.ACEPTADA
        solicitud.save(update_fields=["estado"])
        base = Decimal(orden.monto)
        tasa = Decimal("0.1200")
        iva = Decimal("0.1900")
        comision = (base * tasa).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        monto_iva = (comision * iva).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        Comision.objects.create(orden=orden, tasa=tasa, iva=iva, monto_base=base, monto_comision=comision, monto_iva=monto_iva)
        EventoAuditoria.objects.create(actor=cliente, accion="aceptar_cotizacion", entidad="Orden", entidad_id=orden.pk, datos={"cotizacion_id": cotizacion.pk, "bloque_id": bloque.pk})
        return orden

def serializar_solicitud_para_maestro(solicitud):
    datos = {
        "id": solicitud.pk,
        "servicio": str(solicitud.servicio),
        "comuna": str(solicitud.comuna),
        "bloque_id": solicitud.bloque_id,
        "descripcion": solicitud.descripcion,
        "precio_publicado": solicitud.precio_publicado,
        "estado": solicitud.estado,
        "creada_en": solicitud.creada_en,
    }
    # Solo exponer datos del cliente/dirección si ya no está pendiente
    if solicitud.estado not in {Solicitud.Estado.ABIERTA, Solicitud.Estado.COTIZADA}:
        datos["cliente_nombre"] = solicitud.cliente.get_full_name() or solicitud.cliente.username
        datos["direccion"] = solicitud.direccion
    return datos