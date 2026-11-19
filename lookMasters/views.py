from django.shortcuts import render
from masters.models import PerfilMaestro, Licencia

# Create your views here.
def masters(request):  # <- 'request' va primero
  # Aquí aplicamos el filtro
  maestros = PerfilMaestro.objects.filter(
      activo=True, estado_curaduria=PerfilMaestro.Estado.APROBADO
  )

  return render(request, 'masters/maestros.html', {'maestros': maestros})