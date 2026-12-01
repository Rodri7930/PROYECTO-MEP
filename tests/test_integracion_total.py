"""Pruebas de integración transaccional sobre SQLite aislado sin levantar Django."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session

import src.infraestructura.modelos_operacion  # noqa: F401
from src.infraestructura.modelos import Base, Proveedor
from src.infraestructura.modelos_operacion import AuditoriaEvento, TipoCambio
from src.infraestructura.modelos_reservas import (
    Cliente,
    Cotizacion,
    HistorialEstado,
    Itinerario,
    PaqueteServicio,
)
from src.servicios import operaciones_web as ops
from src.servicios import persistencia_web as persistencia


@pytest.fixture
def motor(tmp_path, monkeypatch):
    archivo = tmp_path / "operaciones.sqlite3"
    motor = create_engine(f"sqlite+pysqlite:///{archivo.as_posix()}")

    @event.listens_for(motor, "connect")
    def activar_fk(dbapi, _):
        dbapi.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(motor)
    monkeypatch.setattr(persistencia, "ENGINE", motor)
    yield motor
    motor.dispose()


@pytest.fixture
def paquete(motor):
    return persistencia.guardar_paquete(
        {
            "paquete": {
                "id": "demo-prueba",
                "nombre": "Cusco Prueba",
                "destino": "Cusco",
                "duracion": 2,
                "pasajeros": 2,
                "costo_objetivo": 300,
                "tipo": "Nuevo",
            }
        }
    )["id"]


@pytest.fixture
def proveedor(motor):
    return ops.alta_proveedor(
        {
            "nombre": "Hotel Ensayo",
            "categoria": "Hospedaje",
            "nombre_servicio": "Habitación doble",
            "temporada": "Alta",
            "moneda": "USD",
            "precio": "100.00",
        },
        "usuario-prueba",
    )


def test_proveedor_y_tarifa_real(motor, proveedor):
    tarifas = ops.lista_proveedores("Hospedaje", "Alta")
    assert len(tarifas) == 1
    assert tarifas[0]["nombre"] == "Hotel Ensayo"
    assert tarifas[0]["tarifa"] == 100.00
    assert ops.lista_proveedores("Hospedaje", "Baja") == []
    assert ops.lista_proveedores("Hospedaje", "Alta", "99.99") == []


def test_proveedor_rechaza_importes_negativos_y_ruc_malo(motor):
    datos = {
        "nombre": "Prueba",
        "categoria": "Hospedaje",
        "nombre_servicio": "Cama",
        "temporada": "Alta",
        "moneda": "USD",
        "precio": "-10",
    }
    with pytest.raises(ops.ErrorDatos):
        ops.alta_proveedor(datos)
    datos["precio"] = "20.00"
    datos["ruc"] = "1"
    with pytest.raises(ops.ErrorDatos):
        ops.alta_proveedor(datos)
    with Session(motor) as s:
        assert not s.scalars(select(Proveedor)).all()


def test_tarifa_pens_sin_tipo_cambio_no_simula_usd(motor):
    ops.alta_proveedor(
        {
            "nombre": "Transporte Sol",
            "categoria": "Transporte",
            "nombre_servicio": "Movilidad",
            "temporada": "Alta",
            "moneda": "PEN",
            "precio": "70",
        }
    )
    assert ops.lista_proveedores("Transporte", "Alta") == []
    with Session(motor) as s, s.begin():
        s.add(
            TipoCambio(
                moneda_origen="PEN",
                moneda_destino="USD",
                fecha=date.today(),
                tasa=Decimal("0.27"),
            )
        )
    assert ops.lista_proveedores("Transporte", "Alta")[0]["tarifa"] == 18.90


def test_seleccion_se_guarda_y_se_elimina(motor, paquete, proveedor):
    tarifa = ops.lista_proveedores("Hospedaje", "Alta")[0]
    datos = {"paquete_id": paquete, "tarifa_id": tarifa["tarifa_id"]}
    ops.seleccionar_proveedor({**datos, "accion": "agregar"}, "test")
    ops.seleccionar_proveedor({**datos, "accion": "agregar"}, "test")
    ops.seleccionar_proveedor({**datos, "accion": "agregar", "cantidad": 3})
    assert ops.calcular_costo(paquete)["costo_estimado"] == 300
    assert len(persistencia.listar_paquetes()[0]["proveedores"]) == 1
    ops.seleccionar_proveedor({**datos, "accion": "quitar"}, "test")
    assert ops.calcular_costo(paquete)["costo_estimado"] == 0
    with Session(motor) as s:
        assert not s.scalars(select(PaqueteServicio)).all()


def test_cliente_y_edicion(motor):
    cliente = ops.guardar_cliente({"nombre": "Ana Perez", "whatsapp": "987654321"})
    ops.guardar_cliente(
        {
            "id_cliente": cliente["id_cliente"],
            "nombre": "Ana Sánchez",
            "whatsapp": "987654321",
        }
    )
    assert ops.listar_clientes_totales()[0]["nombre"] == "Ana Sánchez"
    with Session(motor) as s:
        assert len(s.scalars(select(Cliente)).all()) == 1


def test_itinerario_crear_editar_no_duplicar(motor, paquete):
    respuesta = ops.guardar_itinerario(
        {
            "paquete_id": paquete,
            "actividades": ["Llegada al hotel", "Visitar centro histórico"],
        }
    )
    assert len(ops.listar_itinerarios()) == 1
    ops.guardar_itinerario(
        {
            "id": respuesta["id"],
            "paquete_id": paquete,
            "actividades": ["Llegada al hotel", "Visitar Valle Sagrado"],
        }
    )
    assert len(ops.listar_itinerarios()) == 1
    actividad = ops.listar_itinerarios()[0]["actividades"][1]["descripcion"]
    assert "Valle Sagrado" in actividad
    with Session(motor) as s:
        assert len(s.scalars(select(Itinerario)).all()) == 1


def test_itinerario_exige_dias_del_paquete(motor, paquete):
    with pytest.raises(ops.ErrorDatos):
        ops.guardar_itinerario({"paquete_id": paquete, "actividades": ["Solo un día"]})
    assert ops.listar_itinerarios() == []


def test_registro_reserva_con_cotizacion_historial(motor, paquete, proveedor):
    cliente = ops.guardar_cliente({"nombre": "Miguel Torres"})
    tarifa = ops.lista_proveedores("Hospedaje", "Alta")[0]
    ops.seleccionar_proveedor(
        {"paquete_id": paquete, "tarifa_id": tarifa["tarifa_id"], "accion": "agregar"}
    )
    resp = ops.registrar_reserva(
        {
            "cliente_id": cliente["id_cliente"],
            "paquete_id": paquete,
            "fecha_inicio": (date.today() + timedelta(days=5)).isoformat(),
        },
        "prueba",
    )
    assert resp["codigo"].startswith("RES-")
    assert ops.listar_reservas()[0]["monto_total"] == 100
    ops.estado_reserva({"reserva_id": resp["id"], "estado": "confirmada"}, "prueba")
    assert ops.listar_reservas()[0]["estado"] == "confirmada"
    with Session(motor) as s:
        assert len(s.scalars(select(Cotizacion)).all()) == 1
        assert len(s.scalars(select(HistorialEstado)).all()) == 2
        assert len(s.scalars(select(AuditoriaEvento)).all()) >= 3
    assert ops.datos_reportes()["confirmadas"] == 1


def test_reserva_no_se_puede_sin_proveedores(motor, paquete):
    cliente = ops.guardar_cliente({"nombre": "Carla Paredes"})
    with pytest.raises(ops.ErrorDatos):
        ops.registrar_reserva(
            {
                "cliente_id": cliente["id_cliente"],
                "paquete_id": paquete,
                "fecha_inicio": (date.today() + timedelta(days=1)).isoformat(),
            }
        )
    assert ops.listar_reservas() == []


def test_reserva_rechaza_fechas_pasadas(motor, paquete):
    with pytest.raises(ops.ErrorDatos):
        ops.registrar_reserva(
            {
                "cliente_id": 1,
                "paquete_id": paquete,
                "fecha_inicio": (date.today() - timedelta(days=1)).isoformat(),
            }
        )


def test_estado_cancelado_no_reactivable(motor, paquete, proveedor):
    cliente = ops.guardar_cliente({"nombre": "Mario Jiménez"})
    tarifa = ops.lista_proveedores("Hospedaje", "Alta")[0]
    ops.seleccionar_proveedor(
        {"paquete_id": paquete, "tarifa_id": tarifa["tarifa_id"], "accion": "agregar"}
    )
    reserva = ops.registrar_reserva(
        {
            "cliente_id": cliente["id_cliente"],
            "paquete_id": paquete,
            "fecha_inicio": (date.today() + timedelta(days=2)).isoformat(),
        }
    )
    ops.estado_reserva({"reserva_id": reserva["id"], "estado": "cancelada"})
    with pytest.raises(ops.ErrorDatos):
        ops.estado_reserva({"reserva_id": reserva["id"], "estado": "confirmada"})


def test_no_mutar_las_25_tablas(motor):
    from sqlalchemy import inspect

    assert len(inspect(motor).get_table_names()) == 25
