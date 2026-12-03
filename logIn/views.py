from django.shortcuts import redirect, render
from django.contrib.auth import authenticate, login as auth_login
from django.contrib.auth.forms import UserCreationForm
from django.http import HttpResponse
from django.contrib.auth import get_user_model

from logIn.forms import LoginForm, RegisterForm
from accounts.models import Usuario

User = get_user_model()

# Cambiamos el nombre de la vista para que no colisione con la función login de Django
def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            identifier = form.cleaned_data['email'].strip()
            password = form.cleaned_data['password']

            # Acepta tanto el correo como el nombre de usuario, sin distinguir
            # mayúsculas/minúsculas en el correo.
            user_obj = User.objects.filter(email__iexact=identifier).first()
            if user_obj is None:
                user_obj = User.objects.filter(username__iexact=identifier).first()
            user = authenticate(request, username=user_obj.username, password=password) if user_obj else None

            if user is not None:
                if user.is_active:
                    auth_login(request, user)
                    return redirect('dashboard')
                form.add_error(None, "La cuenta está desactivada.")
            else:
                form.add_error(None, "Correo o contraseña incorrectos.")
    else:
        form = LoginForm()
    return render(request, 'logIn/logIn.html', {'form': form})

def register(request):
  if request.method == "POST":
    form = RegisterForm(request.POST)
    if form.is_valid():
      email = form.cleaned_data["email"]

      if User.objects.filter(username=email).exists() or User.objects.filter(
          email=email
      ).exists():
        form.add_error("email", "Ya existe una cuenta con este correo.")
      else:
        user = User(
            username=email,
            email=email,
            first_name=form.cleaned_data["name"],
            last_name=form.cleaned_data["lastname"],
        )
        user.set_password(form.cleaned_data["password"])
        user.save()
        Usuario.objects.get_or_create(
            user=user, defaults={"rol": Usuario.Rol.CLIENTE}
        )
        return redirect("/login/")
    else:
      print("Errores en el registro:", form.errors)
  else:
    form = RegisterForm()

  return render(request, "logIn/register.html", {"form": form})


def logout_view(request):
    from django.contrib.auth import logout
    logout(request)
    return redirect('/')  # Redirige a la página de inicio después del logout