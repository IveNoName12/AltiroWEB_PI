"""
URL configuration for altiroWeb project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf.urls import include
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.contrib.sites import requests
from django.urls import path
from django.views.defaults import page_not_found

from core import views
from logIn import views as login_views
from lookMasters import views as masters_views
from about import views as about_views
from join import views as join_views
from requests import views as requests_views
from requests import urls as requests_urls
from accounts import views as accounts_views


urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('dashboard/', accounts_views.dashboard, name='dashboard'),
    path('dashboard/buscar-maestros/', accounts_views.dashboard_buscarMaestros, name='dashboard_buscar_maestros'),
    path('dashboard/curaduria/', accounts_views.admin_curaduria, name='admin_curaduria'),
    path(
        "moderacion/maestros/<int:maestro_id>/<str:accion>/",
        accounts_views.cambiar_estado_maestro,
        name="cambiar_estado_maestro",
    ),

    path("curaduria/", accounts_views.admin_curaduria, name="admin_curaduria"),
    path(
        "curaduria/postulante/<int:maestro_id>/",
        accounts_views.detalle_postulante,
        name="detalle_postulante",
    ),
    path(
        "curaduria/postulante/<int:maestro_id>/carnet/",
        accounts_views.ver_carnet_maestro,
        name="ver_carnet_maestro",
    ),
    path(
        "curaduria/postulante/<int:maestro_id>/<str:accion>/",
        accounts_views.cambiar_estado_maestro,
        name="cambiar_estado_maestro",
    ),

    path('register/', login_views.register, name='register'),
    path('login/', login_views.login_view, name='login'),
    path('logout/', login_views.logout_view, name='logout'),


    path('buscarMaestros/', masters_views.masters, name='masters'),
    path('about/', about_views.about, name='about'),
    path('ofrecerServicios/', join_views.join, name='join'),
    path('cotizaciones/<int:cotizacion_id>/aceptar/', requests_views.aceptar_cotizacion_view, name='accept_quote'),
    
    path('solicitudes/',include('requests.urls', namespace='requests')),

    path("mi-perfil/", accounts_views.mi_perfil_view, name="mi_perfil"),

    path("test-404/", page_not_found, {"exception": Exception("Vista previa 404")}),
]

handler404 = "core.views.error_404_view"