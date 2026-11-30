"""Pruebas de persistencia HTTP sin necesidad de levantar Django."""

import pytest
from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.orm import Session

import src.infraestructura.modelos_operacion  # noqa: F401
from src.infraestructura.modelos import Base
from src.infraestructura.modelos_reservas import (
    Cliente,
    PaqueteTuristico,
    PersonalizacionPaquete,
)
from src.servicios import persistencia_web as servicio


@pytest.fixture
def motor(tmp_path, monkeypatch):
    motor = create_engine(f"sqlite+pysqlite:///{(tmp_path / 'mep.sqlite3').as_posix()}")

    @event.listens_for(motor, "connect")
    def foraneas(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(motor)
    monkeypatch.setattr(servicio, "ENGINE", motor)
    yield motor
    motor.dispose()


def original(nombre="Cusco clásico", ident="demo-abc"):
    return {
        "id": ident,
        "nombre": nombre,
        "destino": "Cusco",
        "duracion": 3,
        "pasajeros": 2,
        "costo_objetivo": 250,
        "tipo": "Nuevo",
    }


def personalizado(origen_id="demo-abc", ident="demo-pers"):
    return {
        "id": ident,
        "nombre": "Cusco clásico - Personalizado",
        "destino": "Cusco",
        "duracion": 4,
        "pasajeros": 2,
        "costo_objetivo": 300,
        "tipo": "Personalizado",
        "paquete_original_id": origen_id,
        "cliente_referencia": "Ana Quispe",
        "contacto_cliente": "987654321",
        "cambio_solicitado": "Incluir Pisac",
    }


def test_25_tablas_y_paquete_persistente(motor):
    assert len(inspect(motor).get_table_names()) == 25
    respuesta = servicio.guardar_paquete({"paquete": original()})
    assert respuesta["id"] == "db-1"
    assert servicio.listar_paquetes()[0]["nombre"] == "Cusco clásico"
    assert servicio.listar_clientes() == []


def test_personalizacion_con_origen_demo_en_una_transaccion(motor):
    guardado = servicio.guardar_paquete(
        {"paquete": personalizado(), "origen": original()}
    )
    assert guardado == {"id": "db-2", "origen_id": "db-1"}
    assert servicio.listar_clientes() == [
        {
            "nombre": "Ana Quispe",
            "contacto": "987654321",
            "paquete": "Cusco clásico - Personalizado",
            "idPaquete": "db-2",
        }
    ]
    assert len(servicio.listar_paquetes()) == 2


def test_edicion_personalizada_no_duplica_registros(motor):
    r = servicio.guardar_paquete({"paquete": personalizado(), "origen": original()})
    datos = personalizado(origen_id=r["origen_id"], ident=r["id"])
    datos["cambio_solicitado"] = "Ampliar una noche"
    datos["cliente_referencia"] = "Otra Persona"
    actualizado = servicio.guardar_paquete(
        {
            "paquete": datos,
            "origen": original(ident=r["origen_id"]),
        }
    )
    assert actualizado == r
    with Session(motor) as s:
        assert len(s.scalars(select(PersonalizacionPaquete)).all()) == 1
        assert len(s.scalars(select(PaqueteTuristico)).all()) == 2
    assert servicio.listar_clientes()[0]["nombre"] == "Otra Persona"


def test_edicion_original_no_duplica(motor):
    guardado = servicio.guardar_paquete({"paquete": original()})
    modificado = original("Cusco nuevo", guardado["id"])
    respuesta = servicio.guardar_paquete({"paquete": modificado})
    assert respuesta["id"] == guardado["id"]
    assert servicio.listar_paquetes()[0]["nombre"] == "Cusco nuevo"
    with Session(motor) as s:
        assert len(s.scalars(select(PaqueteTuristico)).all()) == 1


def test_no_mutar_origen_al_personalizar(motor):
    guardado = servicio.guardar_paquete({"paquete": original()})
    atrasado = original(nombre="Nombre viejo", ident=guardado["id"])
    datos = personalizado(origen_id=guardado["id"])
    servicio.guardar_paquete({"paquete": datos, "origen": atrasado})
    assert servicio.listar_paquetes()[0]["nombre"] == "Cusco clásico"


def test_rechazar_datos_invalidos_y_no_guardar(motor):
    datos = original()
    datos["pasajeros"] = 0
    with pytest.raises(servicio.ErrorDatos):
        servicio.guardar_paquete({"paquete": datos})
    with Session(motor) as s:
        assert len(s.scalars(select(PaqueteTuristico)).all()) == 0


def test_rollback_si_falla_personalizacion(motor):
    datos = personalizado()
    datos["contacto_cliente"] = "abc"
    with pytest.raises(servicio.ErrorDatos):
        servicio.guardar_paquete({"paquete": datos, "origen": original()})
    with Session(motor) as s:
        assert len(s.scalars(select(Cliente)).all()) == 0
        assert len(s.scalars(select(PaqueteTuristico)).all()) == 0


def test_no_duplicar_cliente_misma_identidad_de_formulario(motor):
    r = servicio.guardar_paquete({"paquete": personalizado(), "origen": original()})
    otro = personalizado(origen_id=r["origen_id"], ident="demo-segundo")
    servicio.guardar_paquete(
        {"paquete": otro, "origen": original(ident=r["origen_id"])}
    )
    with Session(motor) as s:
        assert len(s.scalars(select(Cliente)).all()) == 1
        assert len(s.scalars(select(PersonalizacionPaquete)).all()) == 2


def test_db_inexistente_no_crea_paquete_automaticamente(motor):
    with pytest.raises(servicio.NoEncontrado):
        servicio.guardar_paquete({"paquete": original(ident="db-900")})


def test_consulta_no_borra_registros_existentes(motor):
    servicio.guardar_paquete({"paquete": original()})
    servicio.listar_clientes()
    servicio.listar_paquetes()
    with Session(motor) as sesion:
        assert sesion.get(PaqueteTuristico, 1) is not None
