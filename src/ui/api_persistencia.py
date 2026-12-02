"""API de transición Django -> SQLAlchemy para las pantallas de paquetes y clientes.

La protección CSRF de Django sigue activa. Todos los endpoints exigen
una sesión autenticada; las políticas por rol se incorporarán posteriormente.
"""

import json
import logging

from django.http import HttpResponseNotAllowed, JsonResponse

from src.servicios.gestion_usuarios import usuario_puede
from src.servicios.persistencia_web import (
    ErrorDatos,
    NoEncontrado,
    guardar_paquete,
    listar_clientes,
    listar_paquetes,
)

LOGGER = logging.getLogger(__name__)


def _sin_permiso(request):
    # El servidor debe autenticar tanto en desarrollo como en produccion.
    return not request.user.is_authenticated


def api_clientes(request):
    if _sin_permiso(request):
        return JsonResponse({"error": "Autenticación requerida."}, status=401)
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    if not usuario_puede(request.user, "gestionar_clientes"):
        return JsonResponse(
            {"error": "No tienes permisos para consultar clientes."}, status=403
        )
    try:
        return JsonResponse({"clientes": listar_clientes()})
    except Exception:
        LOGGER.exception("Error consultando clientes SQLAlchemy")
        return JsonResponse({"error": "No se pudo consultar clientes."}, status=500)


def api_paquetes(request):
    if _sin_permiso(request):
        return JsonResponse({"error": "Autenticación requerida."}, status=401)
    if request.method == "GET":
        if not usuario_puede(request.user, "consultar_reservas"):
            return JsonResponse(
                {"error": "No tienes permisos para consultar paquetes."}, status=403
            )
        try:
            return JsonResponse({"paquetes": listar_paquetes()})
        except Exception:
            LOGGER.exception("Error consultando paquetes SQLAlchemy")
            return JsonResponse({"error": "No se pudo consultar paquetes."}, status=500)
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])
    if not usuario_puede(request.user, "crear_paquete"):
        return JsonResponse(
            {"error": "No tienes permisos para guardar paquetes."}, status=403
        )
    if len(request.body) > 32_768:
        return JsonResponse({"error": "Solicitud demasiado grande."}, status=413)
    try:
        datos = json.loads(request.body)
    except (UnicodeDecodeError, ValueError):
        return JsonResponse({"error": "JSON inválido."}, status=400)
    try:
        return JsonResponse(
            guardar_paquete(datos, actor=request.user.get_username()),
            status=200,
        )
    except ErrorDatos as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except NoEncontrado as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except Exception:
        LOGGER.exception("Error guardando paquete SQLAlchemy")
        return JsonResponse({"error": "No se pudo guardar el paquete."}, status=500)
