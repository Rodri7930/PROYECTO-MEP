"""Vistas y APIs protegidas por rol para el Panel del Líder y gestión de usuarios."""

import json
import logging

from django.contrib.auth import get_user_model
from django.http import HttpResponse, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import redirect, render

from src.servicios.auditoria import (
    consultar_auditoria,
    obtener_resumen_lider,
    registrar_evento_independiente,
)
from src.servicios.gestion_usuarios import (
    ETIQUETAS_ROLES,
    ROLES_VALIDOS,
    ErrorUsuario,
    actualizar_estado_usuario,
    asignar_rol_a_usuario,
    listar_usuarios_admin,
    restablecer_contrasena_usuario,
    usuario_es_autenticado_real,
    usuario_puede,
)

LOGGER = logging.getLogger(__name__)


def _cuerpo_json(request) -> dict:
    if len(request.body) > 32_768:
        raise ErrorUsuario("Solicitud demasiado grande.")
    try:
        datos = json.loads(request.body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ErrorUsuario("JSON inválido.") from exc
    if not isinstance(datos, dict):
        raise ErrorUsuario("Se espera un objeto JSON.")
    return datos


def _requiere_permiso_vista(request, operacion: str):
    if not request.user.is_authenticated:
        return redirect("/login/")
    if not (
        usuario_es_autenticado_real(request.user)
        and usuario_puede(request.user, operacion)
    ):
        return HttpResponse(
            "Acceso denegado: no cuentas con permisos para esta sección.",
            status=403,
            content_type="text/plain; charset=utf-8",
        )
    return None


def _requiere_permiso_api(request, operacion: str):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicie sesión para continuar."}, status=401)
    if not (
        usuario_es_autenticado_real(request.user)
        and usuario_puede(request.user, operacion)
    ):
        return JsonResponse(
            {"error": "No tienes permisos para acceder a este recurso."},
            status=403,
        )
    return None


def panel_lider_view(request):
    bloqueo = _requiere_permiso_vista(request, "ver_panel_lider")
    if bloqueo is not None:
        return bloqueo
    return render(request, "ui/panel_lider.html")


def usuarios_view(request):
    bloqueo = _requiere_permiso_vista(request, "gestionar_usuarios")
    if bloqueo is not None:
        return bloqueo
    return render(request, "ui/usuarios.html")


def api_panel_lider(request):
    bloqueo = _requiere_permiso_api(request, "ver_panel_lider")
    if bloqueo is not None:
        return bloqueo
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    try:
        resumen = obtener_resumen_lider()
        auditoria = consultar_auditoria(
            usuario=request.GET.get("usuario", ""),
            fecha=request.GET.get("fecha", ""),
            modulo=request.GET.get("modulo", ""),
            accion=request.GET.get("accion", ""),
        )
        return JsonResponse({"resumen": resumen, "auditoria": auditoria})
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception:
        LOGGER.exception("Error consultando el Panel del Líder")
        return JsonResponse(
            {"error": "No se pudo consultar el historial de actividades."},
            status=500,
        )


def api_usuarios(request):
    bloqueo = _requiere_permiso_api(request, "gestionar_usuarios")
    if bloqueo is not None:
        return bloqueo
    if request.method == "GET":
        try:
            return JsonResponse(
                {
                    "usuarios": listar_usuarios_admin(),
                    "roles": [
                        {"valor": r, "etiqueta": ETIQUETAS_ROLES[r]}
                        for r in ROLES_VALIDOS
                    ],
                }
            )
        except Exception:
            LOGGER.exception("Error listando usuarios")
            return JsonResponse(
                {"error": "No se pudo consultar los usuarios."}, status=500
            )
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])

    try:
        datos = _cuerpo_json(request)
        accion = str(datos.get("accion") or "").strip().lower()
        usuario_id = datos.get("usuario_id")
        actor = request.user.get_username()
        modelo_usuario = get_user_model()
        objetivo_previo = modelo_usuario.objects.filter(pk=usuario_id).first()
        objetivo_nombre = (
            objetivo_previo.username if objetivo_previo else str(usuario_id)
        )

        if accion == "estado":
            activo = bool(datos.get("activo"))
            resultado = actualizar_estado_usuario(usuario_id, activo, request.user)
            registrar_evento_independiente(
                "usuarios",
                resultado["id"],
                "aprobar" if activo else "desactivar",
                actor,
                detalle={
                    "usuario_objetivo": objetivo_nombre,
                    "activo": resultado["activo"],
                },
            )
            return JsonResponse(resultado)

        if accion == "rol":
            rol = str(datos.get("rol") or "").strip().lower()
            resultado = asignar_rol_a_usuario(usuario_id, rol, request.user)
            registrar_evento_independiente(
                "usuarios",
                resultado["id"],
                "asignar_rol",
                actor,
                detalle={
                    "usuario_objetivo": objetivo_nombre,
                    "rol_nuevo": resultado["rol"],
                },
            )
            return JsonResponse(resultado)

        if accion == "restablecer_clave":
            nueva = datos.get("nueva_contrasena") or ""
            confirmar = datos.get("confirmar_contrasena") or ""
            resultado = restablecer_contrasena_usuario(usuario_id, nueva, confirmar)
            registrar_evento_independiente(
                "usuarios",
                resultado["id"],
                "restablecer_acceso",
                actor,
                detalle={"usuario_objetivo": objetivo_nombre},
            )
            return JsonResponse(resultado)

        raise ErrorUsuario("Acción administrativa no reconocida.")
    except ErrorUsuario as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception:
        LOGGER.exception("Error administrando usuarios")
        return JsonResponse(
            {"error": "No se pudo actualizar la cuenta de usuario."}, status=500
        )
