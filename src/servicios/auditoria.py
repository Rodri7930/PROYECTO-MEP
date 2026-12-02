"""Servicios de auditoría sobre la tabla existente auditoria_eventos."""

import json
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.infraestructura.modelos_operacion import AuditoriaEvento
from src.infraestructura.modelos_reservas import Cliente, Reserva
from src.servicios import persistencia_web as persistencia

ZONA_LIMA = ZoneInfo("America/Lima")

CLAVES_SENSIBLES = {
    "password",
    "password1",
    "password2",
    "contrasena",
    "clave",
    "token",
    "secret",
    "csrf",
    "csrfmiddlewaretoken",
    "sessionid",
}

MODULOS_ETIQUETAS = {
    "clientes": "Clientes",
    "proveedores": "Proveedores",
    "paquetes_turisticos": "Paquetes",
    "paquete_servicios": "Tarifas de paquete",
    "reservas": "Reservas",
    "itinerarios": "Itinerarios",
    "tipos_cambio": "Tipos de cambio",
    "usuarios": "Usuarios",
}

ACCIONES_ETIQUETAS = {
    "crear": "Crear",
    "editar": "Modificar",
    "estado": "Cambiar estado",
    "guardar": "Guardar",
    "agregar": "Agregar servicio",
    "quitar": "Quitar servicio",
    "aprobar": "Aprobar cuenta",
    "desactivar": "Desactivar cuenta",
    "asignar_rol": "Asignar rol",
    "restablecer_acceso": "Restablecer acceso",
}


def _sanitizar_detalle(detalle: dict | str | None) -> str | None:
    if detalle is None:
        return None
    if isinstance(detalle, str):
        texto = detalle.strip()
        return texto[:1000] if texto else None
    if isinstance(detalle, dict):
        limpio = {
            str(k): v
            for k, v in detalle.items()
            if str(k).lower() not in CLAVES_SENSIBLES and v is not None
        }
        if not limpio:
            return None
        return json.dumps(limpio, ensure_ascii=False)[:1000]
    return None


def registrar_evento_auditoria(
    sesion: Session,
    entidad: str,
    entidad_id,
    accion: str,
    actor: str,
    detalle: dict | str | None = None,
) -> None:
    """Agrega un evento en auditoria_eventos dentro de la transacción activa."""
    sesion.add(
        AuditoriaEvento(
            entidad=str(entidad)[:80],
            entidad_id=str(entidad_id)[:80],
            accion=str(accion)[:30],
            usuario_actor=str(actor or "sistema")[:150],
            detalle=_sanitizar_detalle(detalle),
        )
    )


def registrar_evento_independiente(
    entidad: str,
    entidad_id,
    accion: str,
    actor: str,
    detalle: dict | str | None = None,
) -> None:
    """Persiste un evento en auditoria_eventos en su propia transacción."""
    with Session(persistencia.ENGINE) as sesion, sesion.begin():
        registrar_evento_auditoria(
            sesion, entidad, entidad_id, accion, actor, detalle=detalle
        )


def _fecha_hora_local(valor: datetime | None) -> tuple[str, str]:
    if valor is None:
        return "", ""
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=UTC)
    local = valor.astimezone(ZONA_LIMA)
    return local.strftime("%Y-%m-%d"), local.strftime("%H:%M:%S")


def _parsear_detalle(texto: str | None) -> dict:
    if not texto:
        return {}
    try:
        dato = json.loads(texto)
    except ValueError:
        return {"resumen": texto}
    if not isinstance(dato, dict):
        return {"resumen": str(dato)}
    return {
        str(k): v
        for k, v in dato.items()
        if str(k).lower() not in CLAVES_SENSIBLES
    }


def _mapa_usuarios_django(actores: set[str]) -> dict[str, dict]:
    """Asocia usuario_actor (texto) con Django Auth sin llaves foráneas entre DBs."""
    if not actores:
        return {}
    from django.contrib.auth import get_user_model

    from src.servicios.gestion_usuarios import (
        ETIQUETAS_ROLES,
        obtener_rol_usuario_incluso_inactivo,
    )

    modelo_usuario = get_user_model()
    usuarios = (
        modelo_usuario.objects.filter(username__in=list(actores))
        .prefetch_related("groups")
    )
    mapa = {}
    for u in usuarios:
        rol = obtener_rol_usuario_incluso_inactivo(u)
        nombre = f"{u.first_name} {u.last_name}".strip() or u.username
        mapa[u.username] = {
            "nombre": nombre,
            "rol": rol,
            "rol_etiqueta": ETIQUETAS_ROLES.get(rol, "Usuario"),
        }
    return mapa


def obtener_resumen_lider() -> dict:
    """Calcula indicadores reales de usuarios autorizados y actividad operativa."""
    from django.contrib.auth import get_user_model

    modelo_usuario = get_user_model()
    usuarios_autorizados = modelo_usuario.objects.filter(is_active=True).count()
    with Session(persistencia.ENGINE) as sesion:
        clientes_total = sesion.scalar(select(func.count(Cliente.id_cliente))) or 0
        reservas_total = sesion.scalar(select(func.count(Reserva.id_reserva))) or 0
        actividades_total = (
            sesion.scalar(select(func.count(AuditoriaEvento.id_evento))) or 0
        )
    return {
        "usuarios_autorizados": int(usuarios_autorizados),
        "clientes_registrados": int(clientes_total),
        "reservas_registradas": int(reservas_total),
        "actividades_recientes": int(actividades_total),
    }


def consultar_auditoria(
    *,
    usuario: str = "",
    fecha: str = "",
    modulo: str = "",
    accion: str = "",
    limite: int = 200,
) -> dict:
    """Lista eventos de auditoria_eventos con filtros y sin exponer secretos."""
    filtro_usuario = (usuario or "").strip().lower()
    filtro_fecha = (fecha or "").strip()
    if filtro_fecha:
        try:
            date.fromisoformat(filtro_fecha)
        except ValueError as exc:
            raise ValueError(
                "La fecha de filtro debe tener formato AAAA-MM-DD."
            ) from exc
    filtro_modulo = (modulo or "").strip().lower()
    filtro_accion = (accion or "").strip().lower()

    with Session(persistencia.ENGINE) as sesion:
        filas = sesion.scalars(
            select(AuditoriaEvento).order_by(AuditoriaEvento.id_evento.desc())
        ).all()

    actores = {fila.usuario_actor for fila in filas if fila.usuario_actor}
    mapa_usuarios = _mapa_usuarios_django(actores)

    eventos = []
    usuarios_disponibles = set()
    modulos_disponibles = set()
    acciones_disponibles = set()

    for fila in filas:
        fecha_str, hora_str = _fecha_hora_local(fila.fecha_evento)
        info_usuario = mapa_usuarios.get(fila.usuario_actor)
        detalle = _parsear_detalle(fila.detalle)
        rol_etiqueta = (
            info_usuario["rol_etiqueta"]
            if info_usuario
            else detalle.get("rol_actor", "Sistema")
        )
        modulo_codigo = (fila.entidad or "").lower()
        accion_codigo = (fila.accion or "").lower()

        usuarios_disponibles.add(fila.usuario_actor)
        modulos_disponibles.add(modulo_codigo)
        acciones_disponibles.add(accion_codigo)

        if filtro_usuario and filtro_usuario not in fila.usuario_actor.lower():
            continue
        if filtro_fecha and fecha_str != filtro_fecha:
            continue
        if filtro_modulo and modulo_codigo != filtro_modulo:
            continue
        if filtro_accion and accion_codigo != filtro_accion:
            continue

        eventos.append(
            {
                "id_evento": fila.id_evento,
                "usuario": fila.usuario_actor,
                "nombre_usuario": (
                    info_usuario["nombre"] if info_usuario else fila.usuario_actor
                ),
                "rol": rol_etiqueta,
                "accion": accion_codigo,
                "accion_etiqueta": ACCIONES_ETIQUETAS.get(
                    accion_codigo, fila.accion
                ),
                "modulo": modulo_codigo,
                "modulo_etiqueta": MODULOS_ETIQUETAS.get(
                    modulo_codigo, fila.entidad
                ),
                "registro_id": fila.entidad_id,
                "fecha": fecha_str,
                "hora": hora_str,
                "detalle": detalle,
            }
        )
        if len(eventos) >= limite:
            break

    return {
        "actividades": eventos,
        "filtros_disponibles": {
            "usuarios": sorted(usuarios_disponibles),
            "modulos": [
                {"valor": m, "etiqueta": MODULOS_ETIQUETAS.get(m, m)}
                for m in sorted(modulos_disponibles)
            ],
            "acciones": [
                {"valor": a, "etiqueta": ACCIONES_ETIQUETAS.get(a, a)}
                for a in sorted(acciones_disponibles)
            ],
        },
    }
