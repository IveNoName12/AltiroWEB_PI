from django.urls import path
from . import views

app_name = "requests"

urlpatterns = [
    path("solicitudes/", views.mis_solicitudes_view, name="mis_solicitudes"),
    path("nueva/", views.crear_solicitud_view, name="crear_solicitud"),
    path("<int:solicitud_id>/", views.detalle_solicitud_cliente_view, name="detalle_solicitud"),
    path("<int:solicitud_id>/editar/", views.editar_solicitud_view, name="editar_solicitud"),
    path("<int:solicitud_id>/eliminar/", views.eliminar_solicitud_view, name="eliminar_solicitud"),
    path("<int:solicitud_id>/cotizar/", views.cotizar_solicitud_view, name="cotizar_solicitud"),
    path("pendientes-maestro/", views.solicitudes_pendientes_maestro_view, name="pendientes_maestro"),
    path("cotizaciones/<int:cotizacion_id>/aceptar/", views.aceptar_cotizacion_view, name="aceptar_cotizacion"),
]