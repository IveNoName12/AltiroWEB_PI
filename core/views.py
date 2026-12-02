from django.shortcuts import render

# Create your views here.
def home(request):
    return render(request, 'core/home.html')

def error_404_view(request, exception):
  context = {
      "ruta_solicitada": request.path,
  }
  return render(request, "core/404.html", context=context, status=404)