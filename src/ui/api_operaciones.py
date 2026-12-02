"""API Django autenticada para proveedores, itinerarios, reservas y reportes.

El ORM de negocio sigue siendo SQLAlchemy. Todas las escrituras usan CSRF.
"""

import json
import logging

from django.http import HttpResponseNotAllowed, JsonResponse

from src.servicios import operaciones_web as servicio
from src.servicios.gestion_usuarios import usuario_puede

LOGGER = logging.getLogger(__name__)


def _body(request):
    if len(request.body) > 65_536:
        raise servicio.ErrorDatos("Solicitud demasiado grande.")
    try:
        datos = json.loads(request.body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise servicio.ErrorDatos("JSON inválido.") from exc
    if not isinstance(datos, dict):
        raise servicio.ErrorDatos("Se espera un objeto JSON.")
    return datos


def _respuesta(
    request,
    lectura,
    escritura=None,
    permiso_lectura="consultar_reservas",
    permiso_escritura=None,
):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicie sesión para continuar."}, status=401)
    if request.method not in ({"GET", "POST"} if escritura else {"GET"}):
        return HttpResponseNotAllowed(["GET", "POST"] if escritura else ["GET"])
    permiso = (
        permiso_lectura
        if request.method == "GET"
        else (permiso_escritura or permiso_lectura)
    )
    if not usuario_puede(request.user, permiso):
        return JsonResponse(
            {"error": "No tienes permisos para realizar esta operación."},
            status=403,
        )
    try:
        if request.method == "GET":
            return JsonResponse(lectura(request))
        return JsonResponse(escritura(_body(request), request.user.get_username()))
    except servicio.NoEncontrado as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except servicio.ErrorDatos as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception:
        LOGGER.exception("Fallo en API de operaciones MEP")
        return JsonResponse({"error": "No se pudo completar la operación."}, status=500)


def proveedores(request):
    return _respuesta(
        request,
        lambda r: {"proveedores": servicio.lista_proveedores(
            r.GET.get("servicio", ""),
            r.GET.get("temporada", ""),
            r.GET.get("tarifa_maxima", ""),
            r.GET.get("pasajeros"),
        )},
        servicio.alta_proveedor,
        permiso_lectura="gestionar_proveedores",
        permiso_escritura="gestionar_proveedores",
    )


def selecciones(request):
    return _respuesta(
        request,
        lambda r: {"costos": servicio.calcular_costo(r.GET.get("paquete_id"))},
        servicio.seleccionar_proveedor,
        permiso_lectura="cotizar_servicios",
        permiso_escritura="cotizar_servicios",
    )


def clientes(request):
    return _respuesta(
        request,
        lambda r: {"clientes": servicio.listar_clientes_totales()},
        servicio.guardar_cliente,
        permiso_lectura="gestionar_clientes",
        permiso_escritura="gestionar_clientes",
    )


def itinerarios(request):
    return _respuesta(
        request,
        lambda r: {"itinerarios": servicio.listar_itinerarios()},
        servicio.guardar_itinerario,
        permiso_lectura="gestionar_itinerarios",
        permiso_escritura="gestionar_itinerarios",
    )


def reservas(request):
    def escritura(datos, actor):
        if datos.get("accion") == "estado":
            return servicio.estado_reserva(datos, actor)
        return servicio.registrar_reserva(datos, actor)

    return _respuesta(
        request,
        lambda r: {"reservas": servicio.listar_reservas()},
        escritura,
        permiso_lectura="consultar_reservas",
        permiso_escritura="gestionar_reservas",
    )


def reportes(request):
    return _respuesta(
        request,
        lambda r: {"indicadores": servicio.datos_reportes()},
        permiso_lectura="ver_reportes",
    )


def catalogo(request):
    return _respuesta(
        request,
        lambda r: {"catalogo": servicio.catalogo_proveedores()},
        permiso_lectura="gestionar_proveedores",
    )


def tipo_cambio(request):
    return _respuesta(
        request,
        lambda r: {"tasas": servicio.listar_tipos_cambio()},
        servicio.guardar_tipo_cambio,
        permiso_lectura="gestionar_proveedores",
        permiso_escritura="gestionar_proveedores",
    )
