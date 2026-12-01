"""Pruebas SQLAlchemy de las nueve tablas operativas adicionales."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.infraestructura.modelos import Base, Proveedor, Servicio
from src.infraestructura.modelos_operacion import (
    AsignacionReserva,
    AuditoriaEvento,
    ConsultaDisponibilidad,
    ContactoProveedor,
    Destino,
    DisponibilidadServicio,
    DocumentoReserva,
    RespuestaProveedor,
    TipoCambio,
)
from src.infraestructura.modelos_reservas import Cliente, Reserva, SolicitudReserva


def crear_proveedor(db_session, identificador="PROV-25-TEST"):
    proveedor = Proveedor(
        id_proveedor=identificador,
        nombre="Operador turístico de prueba",
        tipo_servicio="Tours",
    )
    db_session.add(proveedor)
    db_session.flush()
    return proveedor


def crear_servicio(db_session):
    proveedor = crear_proveedor(db_session)
    servicio = Servicio(
        nombre="Tour al Valle Sagrado", categoria="Tours", proveedor=proveedor
    )
    db_session.add(servicio)
    db_session.flush()
    return proveedor, servicio


def crear_solicitud(db_session):
    cliente = Cliente(nombre="Cliente para pruebas", whatsapp="999000111")
    solicitud = SolicitudReserva(cliente=cliente, destino="Cusco", numero_pasajeros=2)
    db_session.add(solicitud)
    db_session.flush()
    return solicitud


def crear_reserva(db_session):
    solicitud = crear_solicitud(db_session)
    reserva = Reserva(
        codigo_reserva="RES-MEP-25-1", solicitud_id=solicitud.id_solicitud
    )
    db_session.add(reserva)
    db_session.flush()
    return reserva


def test_existen_25_tablas_en_el_mismo_metadata():
    esperadas = {
        "proveedores",
        "servicios",
        "tarifas",
        "clientes",
        "pasajeros",
        "solicitudes_reserva",
        "cotizaciones",
        "detalle_cotizacion",
        "reservas",
        "detalle_reserva",
        "paquetes_turisticos",
        "paquete_servicios",
        "itinerarios",
        "actividades_itinerario",
        "historial_estados",
        "personalizaciones_paquete",
        "destinos",
        "contactos_proveedor",
        "consultas_disponibilidad",
        "respuestas_proveedor",
        "disponibilidad_servicios",
        "asignaciones_reserva",
        "tipos_cambio",
        "documentos_reserva",
        "auditoria_eventos",
    }
    assert len(esperadas) == 25
    assert esperadas.issubset(Base.metadata.tables)


def test_destino_y_restriccion_de_duplicados(db_session):
    db_session.add_all(
        [
            Destino(nombre="Machu Picchu", region="Cusco"),
            Destino(nombre="Machu Picchu", region="Cusco"),
        ]
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_contacto_pertenece_a_proveedor(db_session):
    proveedor = crear_proveedor(db_session)
    db_session.add(
        ContactoProveedor(
            proveedor_id=proveedor.id_proveedor,
            nombre="Área de reservas",
            telefono="+51 999 100 200",
            principal=True,
        )
    )
    db_session.commit()
    contacto = db_session.scalar(select(ContactoProveedor))
    assert contacto.proveedor.nombre == "Operador turístico de prueba"


def test_consulta_y_respuestas_de_proveedor(db_session):
    proveedor, servicio = crear_servicio(db_session)
    solicitud = crear_solicitud(db_session)
    consulta = ConsultaDisponibilidad(
        solicitud_id=solicitud.id_solicitud,
        proveedor_id=proveedor.id_proveedor,
        servicio_id=servicio.id_servicio,
        fecha_servicio=date(2027, 1, 12),
        cantidad_personas=2,
    )
    consulta.respuestas.append(
        RespuestaProveedor(
            disponible=True,
            precio_ofertado=Decimal("125.00"),
            moneda="USD",
            cupos_ofrecidos=2,
        )
    )
    db_session.add(consulta)
    db_session.commit()
    consulta_guardada = db_session.scalar(select(ConsultaDisponibilidad))
    assert consulta_guardada.proveedor.id_proveedor == proveedor.id_proveedor
    assert len(consulta_guardada.respuestas) == 1
    assert consulta_guardada.respuestas[0].precio_ofertado == Decimal("125.00")


def test_rechaza_cantidad_de_personas_cero(db_session):
    proveedor, servicio = crear_servicio(db_session)
    solicitud = crear_solicitud(db_session)
    db_session.add(
        ConsultaDisponibilidad(
            solicitud_id=solicitud.id_solicitud,
            proveedor_id=proveedor.id_proveedor,
            servicio_id=servicio.id_servicio,
            fecha_servicio=date(2027, 1, 12),
            cantidad_personas=0,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_disponibilidad_no_admite_sobreventa(db_session):
    _, servicio = crear_servicio(db_session)
    db_session.add(
        DisponibilidadServicio(
            servicio_id=servicio.id_servicio,
            fecha=date(2027, 1, 12),
            cupos_totales=5,
            cupos_reservados=6,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_disponibilidad_unica_por_servicio_y_fecha(db_session):
    _, servicio = crear_servicio(db_session)
    db_session.add_all(
        [
            DisponibilidadServicio(
                servicio_id=servicio.id_servicio,
                fecha=date(2027, 1, 12),
                cupos_totales=5,
            ),
            DisponibilidadServicio(
                servicio_id=servicio.id_servicio,
                fecha=date(2027, 1, 12),
                cupos_totales=8,
            ),
        ]
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_asignacion_y_documento_de_reserva(db_session):
    reserva = crear_reserva(db_session)
    db_session.add_all(
        [
            AsignacionReserva(
                reserva_id=reserva.id_reserva,
                usuario_responsable="reservista-01",
            ),
            DocumentoReserva(
                reserva_id=reserva.id_reserva,
                tipo_documento="confirmacion",
                nombre_archivo="confirmacion.pdf",
                ruta_archivo="documentos/reservas/confirmacion.pdf",
            ),
        ]
    )
    db_session.commit()
    asignacion = db_session.scalar(select(AsignacionReserva))
    documento = db_session.scalar(select(DocumentoReserva))
    assert asignacion.reserva.codigo_reserva == "RES-MEP-25-1"
    assert documento.reserva.id_reserva == reserva.id_reserva


def test_tipo_cambio_mayor_que_cero(db_session):
    db_session.add(
        TipoCambio(
            moneda_origen="USD",
            moneda_destino="PEN",
            fecha=date(2027, 1, 1),
            tasa=Decimal("0"),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_tipo_cambio_fecha_unica(db_session):
    for _ in range(2):
        db_session.add(
            TipoCambio(
                moneda_origen="USD",
                moneda_destino="PEN",
                fecha=date(2027, 1, 1),
                tasa=Decimal("3.65"),
            )
        )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_auditoria_registra_actor_y_accion(db_session):
    db_session.add(
        AuditoriaEvento(
            entidad="reservas",
            entidad_id="RES-MEP-25-1",
            accion="crear",
            usuario_actor="reservista-01",
            detalle="Reserva creada desde la interfaz",
        )
    )
    db_session.commit()
    evento = db_session.scalar(select(AuditoriaEvento))
    assert evento.accion == "crear"
    assert evento.usuario_actor == "reservista-01"


def test_crear_nueve_tablas_no_borra_clientes_existentes(tmp_path):
    """Simula una BD con 16 tablas y añade las otras nueve."""
    from sqlalchemy import create_engine, inspect
    from sqlalchemy.orm import Session

    nuevas = {
        "destinos",
        "contactos_proveedor",
        "consultas_disponibilidad",
        "respuestas_proveedor",
        "disponibilidad_servicios",
        "asignaciones_reserva",
        "tipos_cambio",
        "documentos_reserva",
        "auditoria_eventos",
    }
    archivo = tmp_path / "prueba_ampliacion.sqlite3"
    motor = create_engine(f"sqlite+pysqlite:///{archivo}")
    anteriores = [
        tabla for tabla in Base.metadata.sorted_tables if tabla.name not in nuevas
    ]
    Base.metadata.create_all(motor, tables=anteriores)
    with Session(motor) as sesion:
        sesion.add(Cliente(nombre="Cliente anterior a la ampliación"))
        sesion.commit()

    Base.metadata.create_all(motor)
    assert len(inspect(motor).get_table_names()) == 25
    with Session(motor) as sesion:
        cliente = sesion.scalar(select(Cliente))
        assert cliente.nombre == "Cliente anterior a la ampliación"
    motor.dispose()


def test_clave_foranea_rechaza_contacto_sin_proveedor():
    """Valida integridad referencial con PRAGMA foreign_keys activado."""
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import Session

    motor = create_engine("sqlite+pysqlite:///:memory:")

    @event.listens_for(motor, "connect")
    def activar_fk(conexion, _registro):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(motor)
    with Session(motor) as sesion:
        sesion.add(
            ContactoProveedor(
                proveedor_id="PROVEEDOR-QUE-NO-EXISTE",
                nombre="Contacto inválido",
            )
        )
        with pytest.raises(IntegrityError):
            sesion.commit()
    motor.dispose()
