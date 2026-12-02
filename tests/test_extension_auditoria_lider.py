"""Pruebas de Fase 5 y 6: auditoría real y Panel del Líder (PBI-12)."""

import json
import os
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.orm import Session

from src.infraestructura.modelos import Base
from src.infraestructura.modelos_operacion import AuditoriaEvento
from src.servicios import persistencia_web

django = pytest.importorskip("django")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "src.ui.django_settings")
django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connections  # noqa: E402
from django.test import Client  # noqa: E402

from src.servicios.gestion_usuarios import asegurar_grupos_roles  # noqa: E402


@pytest.fixture
def entorno_auditoria(tmp_path, monkeypatch):
    """Aísla Auth y las 25 tablas SQLAlchemy para validar auditoría real."""
    db_auth_original = settings.DATABASES["default"]["NAME"]
    db_auth_prueba = Path(tmp_path) / "audit_auth.sqlite3"
    connections.close_all()
    settings.DATABASES["default"]["NAME"] = db_auth_prueba
    connections.databases["default"]["NAME"] = db_auth_prueba
    call_command("migrate", verbosity=0)
    grupos = asegurar_grupos_roles()

    motor = create_engine(
        f"sqlite+pysqlite:///{(Path(tmp_path) / 'audit_negocio.sqlite3').as_posix()}"
    )

    @event.listens_for(motor, "connect")
    def activar_fk(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(motor)
    monkeypatch.setattr(persistencia_web, "ENGINE", motor)

    User = get_user_model()
    asesor = User.objects.create_user(
        username="asesor_auditoria",
        email="asesor.auditoria@magicexperiencesperu.com",
        password="ClaveAsesor2026!",
        first_name="Sofía",
        last_name="Paredes",
        is_active=True,
    )
    asesor.groups.add(grupos["asesor"])

    lider = User.objects.create_user(
        username="lider_auditoria",
        email="lider.auditoria@magicexperiencesperu.com",
        password="ClaveLider2026!",
        first_name="Diego",
        last_name="Salazar",
        is_active=True,
    )
    lider.groups.add(grupos["lider"])

    admin = User.objects.create_superuser(
        username="admin_auditoria",
        email="admin.auditoria@magicexperiencesperu.com",
        password="ClaveAdmin2026!",
    )

    yield {
        "motor": motor,
        "asesor": asesor,
        "lider": lider,
        "admin": admin,
    }

    connections.close_all()
    settings.DATABASES["default"]["NAME"] = db_auth_original
    connections.databases["default"]["NAME"] = db_auth_original
    motor.dispose()


def test_conserva_exactamente_25_tablas_sqlalchemy(entorno_auditoria):
    tablas = inspect(entorno_auditoria["motor"]).get_table_names()
    assert len(tablas) == 25
    assert "auditoria_eventos" in tablas


def test_auditoria_registra_actor_autenticado_y_no_registra_en_fallos(
    entorno_auditoria,
):
    motor = entorno_auditoria["motor"]
    cliente_asesor = Client()
    assert (
        cliente_asesor.login(
            username="asesor_auditoria", password="ClaveAsesor2026!"
        )
        is True
    )

    # Intento fallido de crear cliente (no debe generar auditoría falsa).
    resp_invalido = cliente_asesor.post(
        "/api/clientes/todos/",
        data=json.dumps({"nombre": ""}),
        content_type="application/json",
    )
    assert resp_invalido.status_code == 400
    with Session(motor) as sesion:
        assert sesion.scalars(select(AuditoriaEvento)).all() == []

    # Crear cliente real (intentando suplantar actor desde JSON).
    resp_cli = cliente_asesor.post(
        "/api/clientes/todos/",
        data=json.dumps(
            {
                "nombre": "Andrés Quispe",
                "whatsapp": "+51 984 111 222",
                "email": "andres@ejemplo.com",
                "usuario_actor": "usuario_falso",
                "actor": "otro_falso",
            }
        ),
        content_type="application/json",
    )
    assert resp_cli.status_code == 200
    id_cliente = resp_cli.json()["id_cliente"]

    # Editar cliente.
    resp_cli_edit = cliente_asesor.post(
        "/api/clientes/todos/",
        data=json.dumps(
            {
                "id_cliente": id_cliente,
                "nombre": "Andrés Quispe Actualizado",
                "whatsapp": "+51 984 111 222",
            }
        ),
        content_type="application/json",
    )
    assert resp_cli_edit.status_code == 200

    # Crear paquete y luego editarlo.
    resp_paq = cliente_asesor.post(
        "/api/paquetes/",
        data=json.dumps(
            {
                "paquete": {
                    "id": "demo-1",
                    "nombre": "Cusco Imperial",
                    "destino": "Cusco",
                    "duracion": 2,
                    "pasajeros": 2,
                    "tipo": "Nuevo",
                    "costo_objetivo": "250.00",
                }
            }
        ),
        content_type="application/json",
    )
    assert resp_paq.status_code == 200
    paquete_id = resp_paq.json()["id"]

    # Crear proveedor.
    resp_prov = cliente_asesor.post(
        "/api/proveedores/",
        data=json.dumps(
            {
                "nombre": "Hotel Inti",
                "categoria": "Hospedaje",
                "nombre_servicio": "Suite Doble",
                "temporada": "Alta",
                "moneda": "USD",
                "precio": "95.00",
            }
        ),
        content_type="application/json",
    )
    assert resp_prov.status_code == 200

    tarifas = cliente_asesor.get("/api/proveedores/").json()["proveedores"]
    tarifa_id = tarifas[0]["tarifa_id"]

    # Seleccionar tarifa para el paquete.
    resp_sel = cliente_asesor.post(
        "/api/selecciones/",
        data=json.dumps(
            {
                "paquete_id": paquete_id,
                "accion": "agregar",
                "tarifa_id": tarifa_id,
                "cantidad": 2,
            }
        ),
        content_type="application/json",
    )
    assert resp_sel.status_code == 200

    # Crear reserva y cambiar su estado.
    resp_res = cliente_asesor.post(
        "/api/reservas/",
        data=json.dumps(
            {
                "cliente_id": id_cliente,
                "paquete_id": paquete_id,
                "fecha_inicio": (date.today() + timedelta(days=5)).isoformat(),
            }
        ),
        content_type="application/json",
    )
    assert resp_res.status_code == 200
    reserva_id = resp_res.json()["id"]

    resp_est = cliente_asesor.post(
        "/api/reservas/",
        data=json.dumps(
            {
                "accion": "estado",
                "reserva_id": reserva_id,
                "estado": "confirmada",
            }
        ),
        content_type="application/json",
    )
    assert resp_est.status_code == 200

    # Crear itinerario.
    resp_itin = cliente_asesor.post(
        "/api/itinerarios/",
        data=json.dumps(
            {
                "paquete_id": paquete_id,
                "actividades": ["City tour", "Machu Picchu"],
            }
        ),
        content_type="application/json",
    )
    assert resp_itin.status_code == 200

    with Session(motor) as sesion:
        eventos = sesion.scalars(
            select(AuditoriaEvento).order_by(AuditoriaEvento.id_evento)
        ).all()

    assert len(eventos) == 8
    assert all(ev.usuario_actor == "asesor_auditoria" for ev in eventos)
    entidades_acciones = [(ev.entidad, ev.accion) for ev in eventos]
    assert ("clientes", "crear") in entidades_acciones
    assert ("clientes", "editar") in entidades_acciones
    assert ("paquetes_turisticos", "crear") in entidades_acciones
    assert ("proveedores", "crear") in entidades_acciones
    assert ("paquete_servicios", "agregar") in entidades_acciones
    assert ("reservas", "crear") in entidades_acciones
    assert ("reservas", "estado") in entidades_acciones
    assert ("itinerarios", "crear") in entidades_acciones


def test_panel_lider_consulta_resumen_filtros_y_no_expone_secretos(
    entorno_auditoria,
):
    cliente_asesor = Client()
    assert (
        cliente_asesor.login(
            username="asesor_auditoria", password="ClaveAsesor2026!"
        )
        is True
    )
    cliente_asesor.post(
        "/api/clientes/todos/",
        data=json.dumps({"nombre": "Cliente Visible"}),
        content_type="application/json",
    )

    cliente_admin = Client()
    assert (
        cliente_admin.login(
            username="admin_auditoria", password="ClaveAdmin2026!"
        )
        is True
    )
    cliente_admin.post(
        "/api/usuarios/",
        data=json.dumps(
            {
                "accion": "restablecer_clave",
                "usuario_id": entorno_auditoria["asesor"].id,
                "nueva_contrasena": "SecretoUltraNuevo2026!",
                "confirmar_contrasena": "SecretoUltraNuevo2026!",
            }
        ),
        content_type="application/json",
    )

    cliente_lider = Client()
    assert (
        cliente_lider.login(
            username="lider_auditoria", password="ClaveLider2026!"
        )
        is True
    )
    resp = cliente_lider.get("/api/panel-lider/")
    assert resp.status_code == 200
    datos = resp.json()

    assert datos["resumen"]["usuarios_autorizados"] == 3
    assert datos["resumen"]["clientes_registrados"] == 1
    assert datos["resumen"]["actividades_recientes"] == 2

    cuerpo_texto = json.dumps(datos)
    assert "SecretoUltraNuevo2026!" not in cuerpo_texto
    assert "ClaveAsesor2026!" not in cuerpo_texto

    # Filtrar por usuario y módulo.
    resp_filtro = cliente_lider.get(
        "/api/panel-lider/?usuario=asesor_auditoria&modulo=clientes&accion=crear"
    )
    assert resp_filtro.status_code == 200
    actividades = resp_filtro.json()["auditoria"]["actividades"]
    assert len(actividades) == 1
    assert actividades[0]["usuario"] == "asesor_auditoria"
    assert actividades[0]["rol"] == "Asesor"
    assert actividades[0]["modulo_etiqueta"] == "Clientes"

    # Filtro de fecha inválido devuelve 400.
    assert (
        cliente_lider.get("/api/panel-lider/?fecha=no-es-fecha").status_code
        == 400
    )
