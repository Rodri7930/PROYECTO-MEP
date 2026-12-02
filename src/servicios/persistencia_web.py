"""Persistencia web de paquetes y personalizaciones para el prototipo MEP.

No sustituye los repositorios de tarifas existentes. Usa el mismo archivo SQLite
que scripts.inicializar_bd_mep y sus clases SQLAlchemy existentes.
"""

import json
import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session, selectinload

from src.infraestructura.modelos_operacion import AuditoriaEvento
from src.infraestructura.modelos_reservas import (
    Cliente,
    PaqueteTuristico,
    PersonalizacionPaquete,
)

RAIZ = Path(__file__).resolve().parents[2]
ARCHIVO = RAIZ / "data" / "mep_reservas.sqlite3"
URL = os.environ.get("MEP_DATABASE_URL", f"sqlite+pysqlite:///{ARCHIVO.as_posix()}")
ENGINE = create_engine(URL, pool_pre_ping=True)


@event.listens_for(ENGINE, "connect")
def activar_claves_foraneas(conexion, _registro):
    if ENGINE.dialect.name == "sqlite":
        cursor = conexion.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


class ErrorDatos(ValueError):
    """Los datos enviados desde el formulario no cumplen las reglas."""


class NoEncontrado(LookupError):
    """El paquete indicado no existe en la base."""


def _texto(objeto, clave, limite, obligatorio=True):
    valor = objeto.get(clave)
    if valor is None:
        valor = ""
    if not isinstance(valor, str):
        raise ErrorDatos(f"{clave}: debe ser texto.")
    valor = valor.strip()
    if obligatorio and not valor:
        raise ErrorDatos(f"{clave}: es obligatorio.")
    if len(valor) > limite:
        raise ErrorDatos(f"{clave}: supera los {limite} caracteres.")
    return valor


def _entero(objeto, clave):
    valor = objeto.get(clave)
    if isinstance(valor, bool) or isinstance(valor, (dict, list)):
        raise ErrorDatos(f"{clave}: valor inválido.")
    if not re.fullmatch(r"[0-9]+", str(valor or "")):
        raise ErrorDatos(f"{clave}: introduce un número entero.")
    numero = int(valor)
    if numero < 1 or numero > 100000:
        raise ErrorDatos(f"{clave}: debe ser un entero positivo razonable.")
    return numero


def _costo(objeto):
    valor = objeto.get("costo_objetivo")
    if valor is None or valor == "":
        return None
    if isinstance(valor, (dict, list, bool)):
        raise ErrorDatos("costo_objetivo: valor inválido.")
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError) as exc:
        raise ErrorDatos("costo_objetivo: importe inválido.") from exc
    if not numero.is_finite() or numero < 0 or numero > Decimal("9999999999.99"):
        raise ErrorDatos("costo_objetivo: importe fuera de rango.")
    if numero.as_tuple().exponent < -2:
        raise ErrorDatos("costo_objetivo: máximo dos decimales.")
    return numero


def _id_db(valor):
    if not isinstance(valor, str):
        return None
    coincidencia = re.fullmatch(r"db-([1-9][0-9]*)", valor)
    return int(coincidencia.group(1)) if coincidencia else None


def _campos_paquete(datos, tipo):
    if not isinstance(datos, dict):
        raise ErrorDatos("Faltan los datos del paquete.")
    nombre = _texto(datos, "nombre", 100)
    destino = _texto(datos, "destino", 100)
    duracion = _entero(datos, "duracion")
    pasajeros = _entero(datos, "pasajeros")
    costo = _costo(datos)
    return {
        "nombre": nombre,
        "destino": destino,
        "duracion_dias": duracion,
        "cantidad_pasajeros": pasajeros,
        "costo_objetivo": costo,
        "moneda": "USD",
        "tipo": tipo,
        "estado": "en_revision" if tipo == "personalizado" else "en_preparacion",
    }


def _obtener_or_crear_estado_paquete(sesion, datos, tipo):
    campos = _campos_paquete(datos, tipo)
    id_original = datos.get("id")
    id_en_bd = _id_db(id_original)
    if (
        isinstance(id_original, str)
        and id_original.startswith("db-")
        and id_en_bd is None
    ):
        raise ErrorDatos("Identificador db-* inválido.")
    if id_en_bd is not None:
        paquete = sesion.get(PaqueteTuristico, id_en_bd)
        if paquete is None:
            raise NoEncontrado(f"El paquete db-{id_en_bd} no existe.")
        if paquete.tipo != tipo:
            raise ErrorDatos("El tipo del paquete existente no coincide.")
        for nombre, valor in campos.items():
            setattr(paquete, nombre, valor)
        es_nuevo = False
    else:
        # Los ID 'demo-*' solo existen en sessionStorage y aún no están en DB.
        paquete = PaqueteTuristico(**campos)
        sesion.add(paquete)
        es_nuevo = True
    sesion.flush()
    return paquete, es_nuevo


def _obtener_o_guardar_paquete(sesion, datos, tipo):
    paquete, _ = _obtener_or_crear_estado_paquete(sesion, datos, tipo)
    return paquete


def _obtener_cliente(sesion, nombre, contacto, actor="sistema"):
    # No existe documento en el formulario: no es posible verificar identidad.
    # Evita repetidos solo para la misma combinación nombre + WhatsApp.
    cliente = sesion.scalars(
        select(Cliente).where(
            func.lower(Cliente.nombre) == nombre.lower(),
            Cliente.whatsapp == contacto,
        )
    ).first()
    if cliente is None:
        cliente = Cliente(nombre=nombre, whatsapp=contacto)
        sesion.add(cliente)
        sesion.flush()
        sesion.add(
            AuditoriaEvento(
                entidad="clientes",
                entidad_id=str(cliente.id_cliente),
                accion="crear",
                usuario_actor=str(actor or "sistema")[:150],
                detalle=json.dumps(
                    {"cliente": cliente.nombre[:100]}, ensure_ascii=False
                ),
            )
        )
    return cliente


def guardar_paquete(datos, actor="sistema"):
    """Crear/editar paquete original o personalizado en una sola transacción.

    Devuelve IDs db-* que el JavaScript usará para conservar enlaces.
    """
    if not isinstance(datos, dict):
        raise ErrorDatos("Se espera un objeto JSON.")
    paquete_datos = datos.get("paquete")
    if not isinstance(paquete_datos, dict):
        raise ErrorDatos("Faltan los datos del paquete.")
    personalizado = paquete_datos.get("tipo") == "Personalizado"

    # Validar todos los campos de entrada antes de escribir en SQLite.
    _campos_paquete(paquete_datos, "personalizado" if personalizado else "nuevo")
    if personalizado:
        nombre_cliente = _texto(paquete_datos, "cliente_referencia", 150)
        contacto = _texto(paquete_datos, "contacto_cliente", 30)
        cambio = _texto(paquete_datos, "cambio_solicitado", 10000)
        digitos = re.sub(r"\D", "", contacto)
        if not re.fullmatch(r"\+?[\d\s()\-]{9,20}", contacto) or len(digitos) < 9:
            raise ErrorDatos("contacto_cliente: WhatsApp no válido.")

    with Session(ENGINE) as sesion, sesion.begin():
        origen = None
        if personalizado:
            origen_datos = datos.get("origen")
            if not isinstance(origen_datos, dict):
                raise ErrorDatos("Debes seleccionar un paquete original.")
            # Un origen ya persistido no se debe sobrescribir con una copia
            # desactualizada almacenada en sessionStorage.
            origen_id = _id_db(origen_datos.get("id"))
            if origen_id is not None:
                origen = sesion.get(PaqueteTuristico, origen_id)
                if origen is None:
                    raise NoEncontrado("El paquete original no existe.")
                if origen.tipo != "nuevo":
                    raise ErrorDatos("El origen no puede ser personalizado.")
            else:
                origen, origen_creado = _obtener_or_crear_estado_paquete(
                    sesion, origen_datos, "nuevo"
                )
                if origen_creado:
                    sesion.add(
                        AuditoriaEvento(
                            entidad="paquetes_turisticos",
                            entidad_id=f"db-{origen.id_paquete}",
                            accion="crear",
                            usuario_actor=str(actor or "sistema")[:150],
                            detalle=json.dumps(
                                {
                                    "nombre": origen.nombre[:100],
                                    "destino": origen.destino[:100],
                                    "tipo": origen.tipo,
                                },
                                ensure_ascii=False,
                            ),
                        )
                    )

        paquete, paquete_creado = _obtener_or_crear_estado_paquete(
            sesion, paquete_datos, "personalizado" if personalizado else "nuevo"
        )
        sesion.add(
            AuditoriaEvento(
                entidad="paquetes_turisticos",
                entidad_id=f"db-{paquete.id_paquete}",
                accion="crear" if paquete_creado else "editar",
                usuario_actor=str(actor or "sistema")[:150],
                detalle=json.dumps(
                    {
                        "nombre": paquete.nombre[:100],
                        "destino": paquete.destino[:100],
                        "tipo": paquete.tipo,
                    },
                    ensure_ascii=False,
                ),
            )
        )
        if personalizado:
            cliente = _obtener_cliente(sesion, nombre_cliente, contacto, actor=actor)
            relacion = sesion.scalars(
                select(PersonalizacionPaquete)
                .where(
                    PersonalizacionPaquete.paquete_resultante_id == paquete.id_paquete
                )
                .order_by(PersonalizacionPaquete.id_personalizacion.desc())
            ).first()
            if relacion is None:
                relacion = PersonalizacionPaquete(
                    paquete_resultante_id=paquete.id_paquete,
                    cliente_id=cliente.id_cliente,
                    paquete_origen_id=origen.id_paquete,
                    whatsapp_contacto=contacto,
                    cambio_solicitado=cambio,
                )
                sesion.add(relacion)
            else:
                relacion.cliente_id = cliente.id_cliente
                relacion.paquete_origen_id = origen.id_paquete
                relacion.whatsapp_contacto = contacto
                relacion.cambio_solicitado = cambio
        sesion.flush()
        return {
            "id": f"db-{paquete.id_paquete}",
            "origen_id": f"db-{origen.id_paquete}" if origen is not None else None,
        }


def listar_paquetes():
    with Session(ENGINE) as sesion:
        paquetes = sesion.scalars(
            select(PaqueteTuristico).order_by(PaqueteTuristico.id_paquete)
        ).all()
        relaciones = sesion.scalars(
            select(PersonalizacionPaquete)
            .options(selectinload(PersonalizacionPaquete.cliente))
            .order_by(PersonalizacionPaquete.id_personalizacion)
        ).all()
        personalizaciones = {r.paquete_resultante_id: r for r in relaciones}
        resultado = []
        for p in paquetes:
            r = personalizaciones.get(p.id_paquete)
            # Selecciones persistentes para resumen, comparacion y reportes.
            from src.servicios.operaciones_web import listado_selecciones
            nuevo = {
                "id": f"db-{p.id_paquete}",
                "nombre": p.nombre,
                "destino": p.destino,
                "duracion": p.duracion_dias,
                "pasajeros": p.cantidad_pasajeros,
                "costo_objetivo": (
                    float(p.costo_objetivo) if p.costo_objetivo is not None else None
                ),
                "tipo": "Personalizado" if p.tipo == "personalizado" else "Nuevo",
                "estado": (
                    "En revisión" if p.tipo == "personalizado" else "En preparación"
                ),
                "proveedores": listado_selecciones(sesion, p.id_paquete),
            }
            if r is not None:
                nuevo.update(
                    {
                        "cliente_referencia": r.cliente.nombre,
                        "contacto_cliente": r.whatsapp_contacto,
                        "cambio_solicitado": r.cambio_solicitado,
                        "paquete_original_id": f"db-{r.paquete_origen_id}",
                    }
                )
            resultado.append(nuevo)
        return resultado


def listar_clientes():
    with Session(ENGINE) as sesion:
        relaciones = sesion.scalars(
            select(PersonalizacionPaquete)
            .options(
                selectinload(PersonalizacionPaquete.cliente),
                selectinload(PersonalizacionPaquete.paquete_resultante),
            )
            .order_by(PersonalizacionPaquete.id_personalizacion)
        ).all()
        return [
            {
                "nombre": r.cliente.nombre,
                "contacto": r.whatsapp_contacto,
                "paquete": r.paquete_resultante.nombre,
                "idPaquete": f"db-{r.paquete_resultante_id}",
            }
            for r in relaciones
            if r.paquete_resultante is not None
        ]
