PERMISOS_POR_ROL: dict[str, list[str]] = {
    "administrador": [
        "crear_paquete",
        "modificar_tarifas",
        "consultar_reservas",
        "cotizar_servicios",
        "gestionar_clientes",
        "gestionar_proveedores",
        "gestionar_itinerarios",
        "gestionar_reservas",
        "ver_reportes",
        "eliminar_proveedor",
        "ver_panel_lider",
        "ver_auditoria",
        "gestionar_usuarios",
    ],
    "lider": [
        "crear_paquete",
        "modificar_tarifas",
        "consultar_reservas",
        "cotizar_servicios",
        "gestionar_clientes",
        "gestionar_proveedores",
        "gestionar_itinerarios",
        "gestionar_reservas",
        "ver_reportes",
        "ver_panel_lider",
        "ver_auditoria",
    ],
    "asesor": [
        "crear_paquete",
        "consultar_reservas",
        "cotizar_servicios",
        "gestionar_clientes",
        "gestionar_proveedores",
        "gestionar_itinerarios",
        "gestionar_reservas",
        "ver_reportes",
    ],
}


def verificar_autorizacion(usuario: dict, operacion: str) -> bool:
    """Determina si un usuario tiene autorización para realizar una operación dada."""
    rol = usuario.get("rol", "").lower().strip()
    operaciones_permitidas = PERMISOS_POR_ROL.get(rol, [])
    return operacion in operaciones_permitidas
