"""Pruebas HTTP con RequestFactory sin depender de cuentas de usuario reales."""

import json
import os
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event

from src.infraestructura.modelos import Base
from src.servicios import persistencia_web

django = pytest.importorskip("django")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "src.ui.django_settings")
django.setup()

from django.test import RequestFactory  # noqa: E402

from src.ui import api_operaciones  # noqa: E402
from src.ui.api_persistencia import api_paquetes  # noqa: E402


@pytest.fixture
def api(tmp_path, monkeypatch):
    motor = create_engine(
        f"sqlite+pysqlite:///{(tmp_path / 'api.sqlite3').as_posix()}"
    )

    @event.listens_for(motor, "connect")
    def activar_fk(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(motor)
    monkeypatch.setattr(persistencia_web, "ENGINE", motor)
    fabrica = RequestFactory()

    def consultar(funcion, ruta, datos=None, autenticar=True):
        if datos is None:
            solicitud = fabrica.get(ruta)
        else:
            solicitud = fabrica.post(
                ruta,
                data=json.dumps(datos),
                content_type="application/json",
            )
        solicitud.user = SimpleNamespace(
            is_authenticated=autenticar,
            get_username=lambda: "operador-prueba",
        )
        respuesta = funcion(solicitud)
        return respuesta.status_code, json.loads(respuesta.content)

    yield consultar
    motor.dispose()


def test_api_sin_login_rechaza_datos(api):
    estado, _ = api(api_operaciones.proveedores, "/api/proveedores/", autenticar=False)
    assert estado == 401
    estado, _ = api(api_paquetes, "/api/paquetes/", autenticar=False)
    assert estado == 401


def test_api_registra_y_compara_proveedor_real(api):
    estado, datos = api(api_operaciones.proveedores, "/api/proveedores/", {
        "nombre": "Agencia Prueba",
        "categoria": "Guiado",
        "nombre_servicio": "Guía profesional",
        "temporada": "Alta",
        "moneda": "USD",
        "precio": "40.00",
    })
    assert estado == 200
    assert datos["nombre"] == "Agencia Prueba"
    estado, lista = api(api_operaciones.proveedores, "/api/proveedores/")
    assert estado == 200
    assert lista["proveedores"][0]["tarifa"] == 40


def test_api_paquetes_selecciones_e_itinerarios(api):
    estado, paq = api(api_paquetes, "/api/paquetes/", {"paquete": {
        "id": "demo-api", "nombre": "Ruta Cusco", "destino": "Cusco",
        "duracion": 2, "pasajeros": 2, "tipo": "Nuevo",
        "costo_objetivo": "180.00",
    }})
    assert estado == 200
    estado, itin = api(api_operaciones.itinerarios, "/api/itinerarios/", {
        "paquete_id": paq["id"],
        "actividades": ["Llegada", "Valle Sagrado"],
    })
    assert estado == 200
    estado, lista = api(api_operaciones.itinerarios, "/api/itinerarios/")
    assert lista["itinerarios"][0]["id"] == itin["id"]


def test_api_reportes_informa_paquetes(api):
    estado, datos = api(api_operaciones.reportes, "/api/reportes/")
    assert estado == 200
    assert datos["indicadores"]["reservas"] == 0


def test_api_rechaza_fecha_pasada(api):
    estado, datos = api(api_operaciones.reservas, "/api/reservas/", {
        "cliente_id": 1,
        "paquete_id": "db-1",
        "fecha_inicio": (date.today() - timedelta(days=1)).isoformat(),
    })
    assert estado == 400
    assert "error" in datos
