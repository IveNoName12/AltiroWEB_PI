from django.contrib import admin
from .models import Solicitud, Cotizacion, Orden, ReclamoEvaluacion
admin.site.register(Solicitud)
admin.site.register(Cotizacion)
admin.site.register(Orden)
admin.site.register(ReclamoEvaluacion)
