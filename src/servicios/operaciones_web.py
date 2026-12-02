"""Operaciones persistentes de Magic Experiences Peru sobre las 25 tablas existentes.

Precios referenciales: nunca representan disponibilidad confirmada del proveedor.
No crea ni modifica esquemas SQLAlchemy. Todas las escrituras son transaccionales.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from src.infraestructura.modelos import Proveedor, Servicio, Tarifa
from src.infraestructura.modelos_operacion import (
    AsignacionReserva,
    TipoCambio,
)
from src.infraestructura.modelos_reservas import (
    ActividadItinerario,
    Cliente,
    Cotizacion,
    DetalleCotizacion,
    DetalleReserva,
    HistorialEstado,
    Itinerario,
    PaqueteServicio,
    PaqueteTuristico,
    PersonalizacionPaquete,
    Reserva,
    SolicitudReserva,
)
from src.servicios import persistencia_web as persistencia
from src.servicios.auditoria import registrar_evento_auditoria

ErrorDatos = persistencia.ErrorDatos
NoEncontrado = persistencia.NoEncontrado

CATEGORIAS = {
    "hospedaje": "hospedaje",
    "alojamiento": "hospedaje",
    "hotel": "hospedaje",
    "alimentación": "alimentación",
    "alimentacion": "alimentación",
    "restaurante": "alimentación",
    "transporte": "transporte",
    "guiado": "guiado",
    "guía": "guiado",
    "guia": "guiado",
    "tren y entradas": "tren y entradas",
    "tren": "tren y entradas",
    "entradas": "tren y entradas",
}


def _categoria(texto):
    valor = str(texto or "").strip().lower()
    return CATEGORIAS.get(valor, valor)


def _str(datos, campo, limite=150, obligatorio=True):
    if not isinstance(datos, dict):
        raise ErrorDatos("Se requiere un objeto JSON.")
    dato = datos.get(campo, "")
    if dato is None:
        dato = ""
    if not isinstance(dato, str):
        raise ErrorDatos(f"{campo} debe ser texto.")
    dato = dato.strip()
    if obligatorio and not dato:
        raise ErrorDatos(f"{campo} es obligatorio.")
    if len(dato) > limite:
        raise ErrorDatos(f"{campo} es demasiado largo.")
    return dato


def _int(valor, minimo=1, maximo=999999):
    if isinstance(valor, bool) or not re.fullmatch(r"\d+", str(valor or "")):
        raise ErrorDatos("Se requiere un número entero positivo.")
    numero = int(valor)
    if not minimo <= numero <= maximo:
        raise ErrorDatos("Número fuera de rango.")
    return numero


def _money(valor):
    if isinstance(valor, (bool, list, dict)):
        raise ErrorDatos("Importe inválido.")
    try:
        numero = Decimal(str(valor))
    except (ValueError, InvalidOperation, TypeError) as exc:
        raise ErrorDatos("Importe inválido.") from exc
    if not numero.is_finite() or numero < 0 or numero > Decimal("9999999999.99"):
        raise ErrorDatos("Importe fuera de rango.")
    if numero.as_tuple().exponent < -2:
        raise ErrorDatos("Importe: máximo dos decimales.")
    return numero


def _fecha(valor, obligatorio=True):
    if not valor and not obligatorio:
        return None
    try:
        return date.fromisoformat(valor)
    except (ValueError, TypeError) as exc:
        raise ErrorDatos("Fecha inválida: use AAAA-MM-DD.") from exc


def _paquete(sesion, paquete_id):
    ident = persistencia._id_db(paquete_id)
    if ident is None:
        raise ErrorDatos("Seleccione un paquete guardado en SQLite.")
    paquete = sesion.get(PaqueteTuristico, ident)
    if paquete is None:
        raise NoEncontrado("Paquete no encontrado.")
    return paquete


def _actor(actor):
    return str(actor or "sistema")[:150]


def _auditar(sesion, entidad, pk, accion, actor, detalle=None):
    registrar_evento_auditoria(
        sesion,
        entidad=entidad,
        entidad_id=pk,
        accion=accion,
        actor=actor,
        detalle=detalle,
    )


def _precio_usd(sesion, tarifa):
    """Convertir tarifas de PEN solo si existe tipo de cambio registrado."""
    # El descuento negociado forma parte del cálculo referencial PBI-04.
    precio = (tarifa.precio_referencial * (
        Decimal("1") - tarifa.descuento_pct / Decimal("100")
    )).quantize(Decimal("0.01"))
    if tarifa.moneda.upper() == "USD":
        return precio
    tasa = sesion.scalars(
        select(TipoCambio)
        .where(
            TipoCambio.moneda_origen == tarifa.moneda.upper(),
            TipoCambio.moneda_destino == "USD",
            TipoCambio.fecha <= date.today(),
        )
        .order_by(TipoCambio.fecha.desc())
    ).first()
    if tasa is None:
        return None
    return (precio * tasa.tasa).quantize(Decimal("0.01"))


def lista_proveedores(
    servicio="", temporada="", tarifa_maxima="", pasajeros=None
):
    limite = None
    if tarifa_maxima not in ("", None):
        limite = _money(tarifa_maxima)
    cantidad_pasajeros = _int(pasajeros) if pasajeros else None
    with Session(persistencia.ENGINE) as sesion:
        proveedores = sesion.scalars(
            select(Proveedor)
            .options(selectinload(Proveedor.servicios).selectinload(Servicio.tarifas))
            .where(Proveedor.activo.is_(True))
            .order_by(Proveedor.nombre)
        ).all()
        ofertas = []
        for proveedor in proveedores:
            for item in proveedor.servicios:
                if not item.activo:
                    continue
                if servicio and _categoria(item.categoria) != _categoria(servicio):
                    continue
                for tarifa in item.tarifas:
                    if cantidad_pasajeros and (
                        tarifa.personas_min > cantidad_pasajeros
                        or (
                            tarifa.personas_max is not None
                            and tarifa.personas_max < cantidad_pasajeros
                        )
                    ):
                        continue
                    if temporada and tarifa.temporada.lower() != temporada.lower():
                        continue
                    if tarifa.vigencia_inicio and tarifa.vigencia_inicio > date.today():
                        continue
                    if tarifa.vigencia_fin and tarifa.vigencia_fin < date.today():
                        continue
                    precio = _precio_usd(sesion, tarifa)
                    if precio is None or (limite is not None and precio > limite):
                        continue
                    ofertas.append(
                        {
                            "id": f"tarifa-{tarifa.id_tarifa}",
                            "proveedor_id": proveedor.id_proveedor,
                            "servicio_id": item.id_servicio,
                            "tarifa_id": tarifa.id_tarifa,
                            "nombre": proveedor.nombre,
                            "servicio": item.categoria,
                            "detalle": item.nombre,
                            "tarifa": float(precio),
                            "moneda": "USD",
                            "moneda_original": tarifa.moneda,
                            "unidad": "tarifa referencial",
                            "temporada": tarifa.temporada,
                            "personas_min": tarifa.personas_min,
                            "personas_max": tarifa.personas_max,
                        }
                    )
        return sorted(ofertas, key=lambda x: (x["tarifa"], x["nombre"]))


def catalogo_proveedores():
    """Mostrar las tarifas registradas, incluidas las que aún no tienen FX."""
    with Session(persistencia.ENGINE) as sesion:
        registros = sesion.execute(
            select(Proveedor, Servicio, Tarifa)
            .join(Servicio, Proveedor.id_proveedor == Servicio.proveedor_id)
            .join(Tarifa, Servicio.id_servicio == Tarifa.servicio_id)
            .order_by(Proveedor.nombre)
        ).all()
        return [{
            "proveedor": p.nombre,
            "servicio": s.nombre,
            "categoria": s.categoria,
            "temporada": t.temporada,
            "precio": float(t.precio_referencial),
            "moneda": t.moneda,
        } for p, s, t in registros]


def listar_tipos_cambio():
    with Session(persistencia.ENGINE) as sesion:
        filas = sesion.scalars(
            select(TipoCambio).order_by(TipoCambio.fecha.desc())
        ).all()
        return [{
            "id": fila.id_tipo_cambio,
            "fecha": fila.fecha.isoformat(),
            "moneda_origen": fila.moneda_origen,
            "moneda_destino": fila.moneda_destino,
            "tasa": float(fila.tasa),
            "fuente": fila.fuente or "",
        } for fila in filas]


def guardar_tipo_cambio(datos, actor="sistema"):
    origen = _str(datos, "moneda_origen", 3).upper()
    destino = _str(datos, "moneda_destino", 3).upper()
    if origen == destino or (origen, destino) != ("PEN", "USD"):
        raise ErrorDatos("Actualmente se admite la conversión PEN a USD.")
    valor = datos.get("tasa")
    try:
        tasa = Decimal(str(valor))
    except (ValueError, TypeError, InvalidOperation) as exc:
        raise ErrorDatos("Tasa inválida.") from exc
    if not tasa.is_finite() or tasa <= 0 or tasa >= 1000:
        raise ErrorDatos("Tasa de conversión fuera de rango.")
    if tasa.as_tuple().exponent < -6:
        raise ErrorDatos("Tasa: máximo seis decimales.")
    fecha = _fecha(datos.get("fecha"))
    fuente = _str(datos, "fuente", 150)
    with Session(persistencia.ENGINE) as sesion, sesion.begin():
        registro = sesion.scalars(select(TipoCambio).where(
            TipoCambio.moneda_origen == origen,
            TipoCambio.moneda_destino == destino,
            TipoCambio.fecha == fecha,
        )).first()
        if registro is None:
            registro = TipoCambio(
                moneda_origen=origen, moneda_destino=destino, fecha=fecha,
            )
            sesion.add(registro)
        registro.tasa = tasa
        registro.fuente = fuente or None
        sesion.flush()
        _auditar(
            sesion,
            "tipos_cambio",
            registro.id_tipo_cambio,
            "guardar",
            actor,
            detalle={"par": f"{origen}/{destino}", "tasa": str(tasa)},
        )
        return {"id": registro.id_tipo_cambio}


def alta_proveedor(datos, actor="sistema"):
    """Alta de proveedor y primera tarifa, sin tarifas ficticias."""
    nombre = _str(datos, "nombre", 120)
    categoria = _str(datos, "categoria", 60)
    nombre_servicio = _str(datos, "nombre_servicio", 120)
    temporada = _str(datos, "temporada", 30)
    moneda = _str(datos, "moneda", 3).upper()
    if moneda not in {"USD", "PEN"}:
        raise ErrorDatos("La moneda debe ser USD o PEN.")
    importe = _money(datos.get("precio"))
    telefono = _str(datos, "telefono", 30, obligatorio=False)
    ruc = _str(datos, "ruc", 11, obligatorio=False)
    if ruc and not re.fullmatch(r"\d{11}", ruc):
        raise ErrorDatos("El RUC debe tener 11 dígitos.")
    with Session(persistencia.ENGINE) as sesion, sesion.begin():
        proveedor = Proveedor(
            id_proveedor="PROV" + uuid4().hex[:12].upper(),
            nombre=nombre,
            tipo_servicio=categoria,
            telefono=telefono or None,
            ruc=ruc or None,
        )
        servicio = Servicio(nombre=nombre_servicio, categoria=categoria)
        servicio.tarifas.append(
            Tarifa(
                precio_referencial=importe,
                moneda=moneda,
                temporada=temporada,
                personas_min=1,
                descuento_pct=Decimal("0"),
            )
        )
        proveedor.servicios.append(servicio)
        sesion.add(proveedor)
        sesion.flush()
        _auditar(
            sesion,
            "proveedores",
            proveedor.id_proveedor,
            "crear",
            actor,
            detalle={"proveedor": proveedor.nombre, "categoria": categoria},
        )
        return {"id": proveedor.id_proveedor, "nombre": proveedor.nombre}


def seleccionar_proveedor(datos, actor="sistema"):
    paquete_id = datos.get("paquete_id")
    accion = _str(datos, "accion", 12)
    if accion not in {"agregar", "quitar"}:
        raise ErrorDatos("Acción inválida.")
    tarifa_id = _int(datos.get("tarifa_id"))
    cantidad = _int(datos.get("cantidad", 1), 1, 10000)
    with Session(persistencia.ENGINE) as sesion, sesion.begin():
        paquete = _paquete(sesion, paquete_id)
        tarifa = sesion.get(Tarifa, tarifa_id)
        if tarifa is None:
            raise NoEncontrado("Tarifa no encontrada.")
        if (
            paquete.cantidad_pasajeros < tarifa.personas_min
            or (
                tarifa.personas_max is not None
                and paquete.cantidad_pasajeros > tarifa.personas_max
            )
        ):
            raise ErrorDatos("Tarifa no aplicable a este número de pasajeros.")
        existente = sesion.scalars(
            select(PaqueteServicio).where(
                PaqueteServicio.paquete_id == paquete.id_paquete,
                PaqueteServicio.tarifa_id == tarifa_id)
        ).first()
        if accion == "agregar" and existente is None:
            precio = _precio_usd(sesion, tarifa)
            if precio is None:
                raise ErrorDatos("Falta tipo de cambio para convertir la tarifa a USD.")
            sesion.add(
                PaqueteServicio(
                    paquete_id=paquete.id_paquete,
                    servicio_id=tarifa.servicio_id,
                    tarifa_id=tarifa_id,
                    cantidad=cantidad,
                    precio_estimado=precio,
                )
            )
        elif accion == "agregar" and existente is not None:
            existente.cantidad = cantidad
        elif accion == "quitar" and existente is not None:
            sesion.delete(existente)
        _auditar(
            sesion,
            "paquete_servicios",
            paquete.id_paquete,
            accion,
            actor,
            detalle={"tarifa_id": tarifa_id, "cantidad": cantidad},
        )
        return {"ok": True}


def listado_selecciones(sesion, paquete_id):
    filas = sesion.scalars(
        select(PaqueteServicio)
        .where(PaqueteServicio.paquete_id == paquete_id)
        .order_by(PaqueteServicio.id_paquete_servicio)
    ).all()
    respuesta = []
    for fila in filas:
        servicio = sesion.get(Servicio, fila.servicio_id)
        proveedor = sesion.get(Proveedor, servicio.proveedor_id)
        respuesta.append(
            {
                "id": (
                    f"tarifa-{fila.tarifa_id}"
                    if fila.tarifa_id
                    else f"seleccion-{fila.id_paquete_servicio}"
                ),
                "nombre": proveedor.nombre,
                "servicio": servicio.categoria,
                "detalle": servicio.nombre,
                "tarifa": float(fila.precio_estimado or 0),
                "tarifa_id": fila.tarifa_id,
                "servicio_id": fila.servicio_id,
                "cantidad": fila.cantidad,
                "unidad": "tarifa referencial",
            }
        )
    return respuesta


def calcular_costo(paquete_id):
    with Session(persistencia.ENGINE) as sesion:
        paquete = _paquete(sesion, paquete_id)
        seleccion = listado_selecciones(sesion, paquete.id_paquete)
        total = sum(
            (Decimal(str(p["tarifa"])) * p["cantidad"] for p in seleccion),
            Decimal(0),
        )
        objetivo = paquete.costo_objetivo
        return {
            "moneda": "USD",
            "costo_estimado": float(total),
            "costo_objetivo": float(objetivo) if objetivo is not None else None,
            "diferencia": float(objetivo - total) if objetivo is not None else None,
            "servicios": seleccion,
            "advertencia": (
                "Precios referenciales sujetos a confirmación del proveedor."
            ),
        }


def listar_clientes_totales():
    with Session(persistencia.ENGINE) as sesion:
        clientes = sesion.scalars(
            select(Cliente).order_by(Cliente.id_cliente.desc())
        ).all()
        vinculos = sesion.scalars(
            select(PersonalizacionPaquete).order_by(
                PersonalizacionPaquete.id_personalizacion
            )
        ).all()
        ultimos = {}
        for v in vinculos:
            ultimos[v.cliente_id] = v
        lista = []
        for cliente in clientes:
            relacion = ultimos.get(cliente.id_cliente)
            paq = (sesion.get(PaqueteTuristico, relacion.paquete_resultante_id)
                   if relacion and relacion.paquete_resultante_id else None)
            lista.append({
                "id_cliente": cliente.id_cliente,
                "nombre": cliente.nombre,
                "contacto": cliente.whatsapp or "Sin contacto",
                "email": cliente.email or "",
                "paquete": paq.nombre if paq else "Sin paquete",
                "idPaquete": f"db-{paq.id_paquete}" if paq else "",
            })
        return lista


def guardar_cliente(datos, actor="sistema"):
    nombre = _str(datos, "nombre", 150)
    whatsapp = _str(datos, "whatsapp", 30, obligatorio=False)
    email = _str(datos, "email", 150, obligatorio=False)
    if whatsapp and not (9 <= len(re.sub(r"\D", "", whatsapp)) <= 15):
        raise ErrorDatos("WhatsApp debe tener entre 9 y 15 dígitos.")
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ErrorDatos("Correo no válido.")
    id_cliente = datos.get("id_cliente")
    with Session(persistencia.ENGINE) as sesion, sesion.begin():
        if id_cliente:
            cliente = sesion.get(Cliente, _int(id_cliente))
            if cliente is None:
                raise NoEncontrado("Cliente inexistente.")
            accion = "editar"
        else:
            cliente = Cliente()
            sesion.add(cliente)
            accion = "crear"
        cliente.nombre = nombre
        cliente.whatsapp = whatsapp or None
        cliente.email = email or None
        sesion.flush()
        _auditar(
            sesion,
            "clientes",
            cliente.id_cliente,
            accion,
            actor,
            detalle={"cliente": cliente.nombre},
        )
        return {"id_cliente": cliente.id_cliente}


def listar_itinerarios():
    with Session(persistencia.ENGINE) as sesion:
        registros = sesion.scalars(
            select(Itinerario)
            .options(
                selectinload(Itinerario.actividades),
                selectinload(Itinerario.paquete),
            )
            .order_by(Itinerario.id_itinerario.desc())
        ).all()
        return [{
            "id": x.id_itinerario,
            "paquete_id": f"db-{x.paquete_id}",
            "nombre": x.nombre,
            "destino": x.paquete.destino,
            "duracion": x.paquete.duracion_dias,
            "estado": x.estado,
            "actividades": [
                {"dia": a.dia, "orden": a.orden, "descripcion": a.descripcion}
                for a in sorted(x.actividades, key=lambda a: (a.dia, a.orden))
            ],
        } for x in registros]


def guardar_itinerario(datos, actor="sistema"):
    paquete_id = datos.get("paquete_id")
    actividades = datos.get("actividades")
    if not isinstance(actividades, list) or not actividades:
        raise ErrorDatos("Debe incluir actividades por día.")
    nombre = _str(datos, "nombre", 120, obligatorio=False)
    with Session(persistencia.ENGINE) as sesion, sesion.begin():
        paquete = _paquete(sesion, paquete_id)
        if len(actividades) != paquete.duracion_dias:
            raise ErrorDatos("Debe registrar una actividad por cada día del paquete.")
        if any(
            not isinstance(a, str) or not a.strip() or len(a) > 3000
            for a in actividades
        ):
            raise ErrorDatos("Cada día debe tener una descripción válida.")
        itin_id = datos.get("id")
        if itin_id:
            itinerario = sesion.get(Itinerario, _int(itin_id))
            if not itinerario or itinerario.paquete_id != paquete.id_paquete:
                raise NoEncontrado("Itinerario inexistente.")
            for actividad in list(itinerario.actividades):
                sesion.delete(actividad)
            sesion.flush()
            accion = "editar"
        else:
            itinerario = Itinerario(paquete_id=paquete.id_paquete)
            sesion.add(itinerario)
            accion = "crear"
        itinerario.nombre = nombre or f"Itinerario - {paquete.nombre}"
        itinerario.estado = "guardado"
        sesion.flush()
        for dia, descripcion in enumerate(actividades, 1):
            sesion.add(ActividadItinerario(
                itinerario_id=itinerario.id_itinerario,
                dia=dia, orden=1, descripcion=descripcion.strip()
            ))
        _auditar(
            sesion,
            "itinerarios",
            itinerario.id_itinerario,
            accion,
            actor,
            detalle={"nombre": itinerario.nombre, "dias": len(actividades)},
        )
        return {"id": itinerario.id_itinerario}


ESTADOS = {"pendiente", "confirmada", "cancelada"}


def listar_reservas():
    with Session(persistencia.ENGINE) as sesion:
        reservas = sesion.scalars(
            select(Reserva).order_by(Reserva.id_reserva.desc())
        ).all()
        resultado = []
        for reserva in reservas:
            sol = sesion.get(SolicitudReserva, reserva.solicitud_id)
            cliente = sesion.get(Cliente, sol.cliente_id)
            cot = (
                sesion.get(Cotizacion, reserva.cotizacion_id)
                if reserva.cotizacion_id
                else None
            )
            resultado.append({
                "id": reserva.id_reserva,
                "codigo": reserva.codigo_reserva,
                "cliente": cliente.nombre,
                "destino": sol.destino,
                "fecha_inicio": (
                    sol.fecha_inicio.isoformat() if sol.fecha_inicio else ""
                ),
                "pasajeros": sol.numero_pasajeros,
                "estado": reserva.estado,
                "monto_total": float(cot.monto_total) if cot else 0,
            })
        return resultado


def registrar_reserva(datos, actor="sistema"):
    cliente_id = _int(datos.get("cliente_id"))
    paquete_id = datos.get("paquete_id")
    fecha_inicio = _fecha(datos.get("fecha_inicio"))
    if fecha_inicio < date.today():
        raise ErrorDatos("La fecha de viaje no puede estar en el pasado.")
    with Session(persistencia.ENGINE) as sesion, sesion.begin():
        paquete = _paquete(sesion, paquete_id)
        cliente = sesion.get(Cliente, cliente_id)
        if cliente is None:
            raise NoEncontrado("Cliente inexistente.")
        seleccion = sesion.scalars(select(PaqueteServicio).where(
            PaqueteServicio.paquete_id == paquete.id_paquete
        )).all()
        if not seleccion:
            raise ErrorDatos(
                "Seleccione al menos un proveedor para cotizar la reserva."
            )
        monto = sum((p.precio_estimado * p.cantidad for p in seleccion), Decimal(0))
        solicitud = SolicitudReserva(
            cliente_id=cliente.id_cliente,
            paquete_id=paquete.id_paquete,
            destino=paquete.destino,
            fecha_inicio=fecha_inicio,
            numero_pasajeros=paquete.cantidad_pasajeros,
            presupuesto=paquete.costo_objetivo,
            moneda="USD",
            estado="en_cotizacion",
        )
        sesion.add(solicitud)
        sesion.flush()
        cotizacion = Cotizacion(
            solicitud_id=solicitud.id_solicitud,
            numero="COT-" + uuid4().hex[:12].upper(),
            estado="emitida",
            moneda="USD",
            monto_total=monto,
        )
        sesion.add(cotizacion)
        sesion.flush()
        for p in seleccion:
            servicio = sesion.get(Servicio, p.servicio_id)
            cotizacion.detalles.append(DetalleCotizacion(
                servicio_id=p.servicio_id,
                tarifa_id=p.tarifa_id,
                descripcion=servicio.nombre,
                cantidad=p.cantidad,
                precio_unitario=p.precio_estimado,
                subtotal=p.precio_estimado * p.cantidad,
            ))
        reserva = Reserva(
            codigo_reserva="RES-" + uuid4().hex[:12].upper(),
            solicitud_id=solicitud.id_solicitud,
            cotizacion_id=cotizacion.id_cotizacion,
            estado="pendiente",
        )
        sesion.add(reserva)
        sesion.flush()
        reserva.historial.append(HistorialEstado(
            estado_anterior=None,
            estado_nuevo="pendiente",
            responsable=_actor(actor),
        ))
        sesion.add(AsignacionReserva(
            reserva_id=reserva.id_reserva, usuario_responsable=_actor(actor)
        ))
        for p in seleccion:
            reserva.detalles.append(DetalleReserva(
                servicio_id=p.servicio_id,
                tarifa_id=p.tarifa_id,
                cantidad=p.cantidad,
                precio_acordado=p.precio_estimado,
            ))
        _auditar(
            sesion,
            "reservas",
            reserva.id_reserva,
            "crear",
            actor,
            detalle={"codigo": reserva.codigo_reserva, "destino": paquete.destino},
        )
        return {"id": reserva.id_reserva, "codigo": reserva.codigo_reserva}


def estado_reserva(datos, actor="sistema"):
    estado = _str(datos, "estado", 30).lower()
    if estado not in ESTADOS:
        raise ErrorDatos("Estado de reserva inválido.")
    reserva_id = _int(datos.get("reserva_id"))
    with Session(persistencia.ENGINE) as sesion, sesion.begin():
        reserva = sesion.get(Reserva, reserva_id)
        if reserva is None:
            raise NoEncontrado("Reserva inexistente.")
        anterior = reserva.estado
        if anterior == "cancelada" and estado != "cancelada":
            raise ErrorDatos("Una reserva cancelada no puede reactivarse.")
        if anterior != estado:
            reserva.estado = estado
            reserva.historial.append(HistorialEstado(
                estado_anterior=anterior,
                estado_nuevo=estado,
                responsable=_actor(actor),
            ))
            _auditar(
                sesion,
                "reservas",
                reserva.id_reserva,
                "estado",
                actor,
                detalle={
                    "codigo": reserva.codigo_reserva,
                    "estado_anterior": anterior,
                    "estado_nuevo": estado,
                },
            )
        return {"id": reserva.id_reserva, "estado": estado}


def datos_reportes():
    with Session(persistencia.ENGINE) as sesion:
        return {
            "paquetes": len(sesion.scalars(select(PaqueteTuristico)).all()),
            "clientes": len(sesion.scalars(select(Cliente)).all()),
            "reservas": len(sesion.scalars(select(Reserva)).all()),
            "confirmadas": len(
                sesion.scalars(
                    select(Reserva).where(Reserva.estado == "confirmada")
                ).all()
            ),
            "itinerarios": len(sesion.scalars(select(Itinerario)).all()),
        }
