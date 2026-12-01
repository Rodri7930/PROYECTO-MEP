"""Pruebas del modelo ampliado con la fixture db_session existente del proyecto."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.infraestructura.modelos import Base, Proveedor, Servicio, Tarifa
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
    Pasajero,
    PersonalizacionPaquete,
    Reserva,
    SolicitudReserva,
)


def proveedor_ejemplo():
    proveedor = Proveedor(
        id_proveedor="PROV-TEST-01",
        nombre="Hotel Prueba Cusco",
        tipo_servicio="Alojamiento",
    )
    servicio = Servicio(nombre="Habitación doble", categoria="Alojamiento")
    tarifa = Tarifa(
        precio_referencial=Decimal("120.00"),
        moneda="USD",
        temporada="regular",
        personas_min=1,
    )
    servicio.tarifas.append(tarifa)
    proveedor.servicios.append(servicio)
    return proveedor, servicio, tarifa


def cliente_ejemplo():
    return Cliente(nombre="Cliente de prueba", whatsapp="999999999")


def paquete_ejemplo():
    return PaqueteTuristico(
        nombre="Cusco Cultural",
        destino="cusco",
        duracion_dias=4,
        cantidad_pasajeros=2,
        costo_objetivo=Decimal("500.00"),
    )


def test_existen_16_tablas_y_se_reutiliza_orm_previo():
    nombres = set(Base.metadata.tables)
    esperadas = {
        "proveedores", "servicios", "tarifas", "clientes", "pasajeros",
        "solicitudes_reserva", "cotizaciones", "detalle_cotizacion",
        "reservas", "detalle_reserva", "paquetes_turisticos",
        "paquete_servicios", "itinerarios", "actividades_itinerario",
        "historial_estados", "personalizaciones_paquete",
    }
    assert esperadas.issubset(nombres)
    assert len(esperadas) == 16


def test_registro_paquete_y_personalizacion(db_session):
    cliente = cliente_ejemplo()
    paquete = paquete_ejemplo()
    db_session.add_all([cliente, paquete])
    db_session.flush()
    personalizacion = PersonalizacionPaquete(
        cliente_id=cliente.id_cliente,
        paquete_origen_id=paquete.id_paquete,
        cambio_solicitado="Agregar visita al Valle Sagrado",
        whatsapp_contacto=cliente.whatsapp,
    )
    db_session.add(personalizacion)
    db_session.commit()
    registro = db_session.scalar(select(PersonalizacionPaquete))
    assert registro.cliente.nombre == "Cliente de prueba"
    assert registro.paquete_origen.nombre == "Cusco Cultural"


def test_itinerario_por_dias_y_actividades(db_session):
    paquete = paquete_ejemplo()
    itinerario = Itinerario(nombre="Itinerario de Cusco", paquete=paquete)
    for dia in range(1, 4):
        itinerario.actividades.append(
            ActividadItinerario(dia=dia, orden=1, descripcion=f"Actividad día {dia}")
        )
    db_session.add(itinerario)
    db_session.commit()
    guardado = db_session.scalar(select(Itinerario))
    assert len(guardado.actividades) == 3
    assert {a.dia for a in guardado.actividades} == {1, 2, 3}


def test_solicitud_pasajeros_cotizacion_y_reserva(db_session):
    proveedor, servicio, tarifa = proveedor_ejemplo()
    cliente = cliente_ejemplo()
    paquete = paquete_ejemplo()
    db_session.add_all([proveedor, cliente, paquete])
    db_session.flush()
    paquete.servicios.append(
        PaqueteServicio(servicio_id=servicio.id_servicio, tarifa_id=tarifa.id_tarifa)
    )
    solicitud = SolicitudReserva(
        cliente=cliente,
        paquete_id=paquete.id_paquete,
        destino="machu_picchu",
        fecha_inicio=date(2026, 12, 15),
        fecha_fin=date(2026, 12, 18),
        numero_pasajeros=2,
    )
    solicitud.pasajeros.extend(
        [Pasajero(nombre_completo="Pasajero A"), Pasajero(nombre_completo="Pasajero B")]
    )
    cotizacion = Cotizacion(
        numero="COT-00001", monto_total=Decimal("240.00"), solicitud=solicitud
    )
    cotizacion.detalles.append(
        DetalleCotizacion(
            servicio_id=servicio.id_servicio,
            tarifa_id=tarifa.id_tarifa,
            descripcion="Habitación doble",
            cantidad=2,
            precio_unitario=Decimal("120.00"),
            subtotal=Decimal("240.00"),
        )
    )
    db_session.add(cotizacion)
    db_session.flush()
    reserva = Reserva(
        codigo_reserva="RES-00001",
        solicitud_id=solicitud.id_solicitud,
        cotizacion_id=cotizacion.id_cotizacion,
    )
    reserva.detalles.append(
        DetalleReserva(
            servicio_id=servicio.id_servicio,
            tarifa_id=tarifa.id_tarifa,
            cantidad=2,
            precio_acordado=Decimal("120.00"),
        )
    )
    reserva.historial.append(
        HistorialEstado(estado_nuevo="pendiente", responsable="asesor_prueba")
    )
    db_session.add(reserva)
    db_session.commit()
    guardada = db_session.scalar(select(Reserva))
    assert guardada.cotizacion_id == cotizacion.id_cotizacion
    assert len(solicitud.pasajeros) == 2
    assert len(guardada.detalles) == 1
    assert guardada.historial[0].estado_nuevo == "pendiente"


def test_no_se_permite_paquete_con_pasajeros_cero(db_session):
    paquete = paquete_ejemplo()
    paquete.cantidad_pasajeros = 0
    db_session.add(paquete)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_no_se_permite_reserva_con_codigo_duplicado(db_session):
    cliente = cliente_ejemplo()
    solicitud = SolicitudReserva(cliente=cliente, destino="cusco", numero_pasajeros=2)
    db_session.add(solicitud)
    db_session.flush()
    db_session.add_all(
        [
            Reserva(codigo_reserva="RES-DUP", solicitud_id=solicitud.id_solicitud),
            Reserva(codigo_reserva="RES-DUP", solicitud_id=solicitud.id_solicitud),
        ]
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_persistencia_en_archivo_tras_reabrir(tmp_path):
    """Los registros permanecen al cerrar y reabrir el archivo de SQLite."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    archivo = tmp_path / "persistencia_mep.sqlite3"
    motor = create_engine(f"sqlite+pysqlite:///{archivo}")
    Base.metadata.create_all(motor)
    with Session(motor) as sesion:
        sesion.add(paquete_ejemplo())
        sesion.commit()
    motor.dispose()

    motor_nuevo = create_engine(f"sqlite+pysqlite:///{archivo}")
    with Session(motor_nuevo) as sesion:
        guardado = sesion.scalar(select(PaqueteTuristico))
        assert guardado.nombre == "Cusco Cultural"
    motor_nuevo.dispose()
