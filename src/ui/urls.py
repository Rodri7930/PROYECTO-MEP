"""Rutas web de Magic Experiences Perú y API de operaciones persistentes."""

from django.contrib.auth import authenticate, login, logout
from django.http import HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import path

from src.ui import api_operaciones
from src.ui.api_persistencia import api_clientes, api_paquetes
from src.ui.forms import PaqueteForm, PersonalizarPaqueteForm


def entrada(request):
    return redirect("/inicio/" if request.user.is_authenticated else "/login/")


def inicio(request):
    return render(request, "ui/inicio.html")


def reservas(request):
    return render(request, "ui/reservas.html")


def itinerarios(request):
    return render(request, "ui/itinerarios.html")


def nuevo_paquete(request):
    return render(request, "ui/nuevo_paquete.html", {
        "form": PaqueteForm(request.POST if request.method == "POST" else None)
    })


def personalizar_paquete(request):
    return render(request, "ui/personalizar_paquete.html", {
        "form": PersonalizarPaqueteForm(
            request.POST if request.method == "POST" else None
        )
    })


def nuevo_itinerario(request):
    return render(request, "ui/nuevo_itinerario.html")


def resumen_paquete(request):
    return render(request, "ui/resumen_paquete.html")


def comparar_proveedores(request):
    return render(request, "ui/comparar_proveedores.html")


def clientes_view(request):
    return render(request, "ui/clientes.html")


def reportes_view(request):
    return render(request, "ui/reportes.html")


def proveedores_view(request):
    return render(request, "ui/proveedores.html")


def gestionar_reservas_view(request):
    return render(request, "ui/gestionar_reservas.html")


def login_view(request):
    if request.method == "POST":
        usuario = (request.POST.get("usuario") or "").strip()
        clave = request.POST.get("contrasena") or ""
        autenticado = authenticate(request, username=usuario, password=clave)
        if autenticado is None and "@" in usuario:
            from django.contrib.auth import get_user_model

            modelo_usuario = get_user_model()
            coincidencias = modelo_usuario.objects.filter(email__iexact=usuario)
            if coincidencias.count() == 1:
                cuenta = coincidencias.first()
                autenticado = authenticate(
                    request, username=cuenta.get_username(), password=clave
                )
        if autenticado is not None and autenticado.is_active:
            login(request, autenticado)
            return redirect("/inicio/")
        return render(request, "ui/login.html", {
            "error_login": "Usuario o contraseña incorrectos."
        }, status=401)
    if request.user.is_authenticated:
        return redirect("/inicio/")
    return render(request, "ui/login.html")


def salir_view(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    logout(request)
    return redirect("/login/")


urlpatterns = [
    path("api/clientes/", api_clientes, name="api_clientes"),
    path("api/paquetes/", api_paquetes, name="api_paquetes"),
    path("api/proveedores/", api_operaciones.proveedores, name="api_proveedores"),
    path("api/proveedores/catalogo/", api_operaciones.catalogo, name="api_catalogo"),
    path("api/tipos-cambio/", api_operaciones.tipo_cambio, name="api_tipo_cambio"),
    path("api/selecciones/", api_operaciones.selecciones, name="api_selecciones"),
    path("api/clientes/todos/", api_operaciones.clientes, name="api_clientes_todos"),
    path("api/itinerarios/", api_operaciones.itinerarios, name="api_itinerarios"),
    path("api/reservas/", api_operaciones.reservas, name="api_reservas"),
    path("api/reportes/", api_operaciones.reportes, name="api_reportes"),
    path("", entrada, name="entrada"),
    path("inicio/", inicio, name="inicio"),
    path("reservas/", reservas, name="reservas"),
    path("reservas/gestionar/", gestionar_reservas_view, name="gestionar_reservas"),
    path("reservas/nuevo/", nuevo_paquete, name="nuevo_paquete"),
    path("reservas/personalizar/", personalizar_paquete, name="personalizar_paquete"),
    path("itinerarios/", itinerarios, name="itinerarios"),
    path("itinerarios/nuevo/", nuevo_itinerario, name="nuevo_itinerario"),
    path("reservas/resumen/", resumen_paquete, name="resumen_paquete"),
    path("reservas/comparar/", comparar_proveedores, name="comparar_proveedores"),
    path("proveedores/", proveedores_view, name="proveedores"),
    path("clientes/", clientes_view, name="clientes"),
    path("reportes/", reportes_view, name="reportes"),
    path("login/", login_view, name="login"),
    path("salir/", salir_view, name="salir"),
]
