"""API Django autenticada para proveedores, itinerarios, reservas y reportes.

El ORM de negocio sigue siendo SQLAlchemy. Todas las escrituras usan CSRF.
"""

import json
import logging

from django.http import HttpResponseNotAllowed, JsonResponse

from src.servicios import operaciones_web as servicio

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


def _respuesta(request, lectura, escritura=None):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicie sesión para continuar."}, status=401)
    if request.method not in ({"GET", "POST"} if escritura else {"GET"}):
        return HttpResponseNotAllowed(["GET", "POST"] if escritura else ["GET"])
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
    )


def selecciones(request):
    return _respuesta(
        request,
        lambda r: {"costos": servicio.calcular_costo(r.GET.get("paquete_id"))},
        servicio.seleccionar_proveedor,
    )


def clientes(request):
    return _respuesta(
        request,
        lambda r: {"clientes": servicio.listar_clientes_totales()},
        servicio.guardar_cliente,
    )


def itinerarios(request):
    return _respuesta(
        request,
        lambda r: {"itinerarios": servicio.listar_itinerarios()},
        servicio.guardar_itinerario,
    )


def reservas(request):
    def escritura(datos, actor):
        if datos.get("accion") == "estado":
            return servicio.estado_reserva(datos, actor)
        return servicio.registrar_reserva(datos, actor)

    return _respuesta(
        request, lambda r: {"reservas": servicio.listar_reservas()}, escritura
    )


def reportes(request):
    return _respuesta(request, lambda r: {"indicadores": servicio.datos_reportes()})


def catalogo(request):
    return _respuesta(
        request,
        lambda r: {"catalogo": servicio.catalogo_proveedores()},
    )


def tipo_cambio(request):
    return _respuesta(
        request,
        lambda r: {"tasas": servicio.listar_tipos_cambio()},
        servicio.guardar_tipo_cambio,
    )
