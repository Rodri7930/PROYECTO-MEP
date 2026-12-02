"""Variables de plantilla para roles y accesos autorizados en la barra lateral."""

from src.servicios.gestion_usuarios import (
    ETIQUETAS_ROLES,
    obtener_rol_usuario,
    usuario_es_autenticado_real,
    usuario_puede,
)


def contexto_roles(request) -> dict:
    usuario = getattr(request, "user", None)
    autenticado = usuario_es_autenticado_real(usuario)
    rol = obtener_rol_usuario(usuario) if autenticado else ""
    return {
        "mep_rol": rol,
        "mep_rol_etiqueta": ETIQUETAS_ROLES.get(rol, "Área de reservas"),
        "puede_ver_panel_lider": autenticado
        and usuario_puede(usuario, "ver_panel_lider"),
        "puede_gestionar_usuarios": autenticado
        and usuario_puede(usuario, "gestionar_usuarios"),
    }
