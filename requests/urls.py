from django.urls import path
from . import views

app_name = "requests"

urlpatterns = [
    path("nueva/", views.crear_solicitud_view, name="crear_solicitud"),
    path("pendientes-maestro/", views.solicitudes_pendientes_maestro_view, name="pendientes_maestro"),
    path("cotizaciones/<int:cotizacion_id>/aceptar/", views.aceptar_cotizacion_view, name="aceptar_cotizacion"),
]