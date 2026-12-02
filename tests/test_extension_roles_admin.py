"""Pruebas de Fase 4 y 6: sistema de roles y administración (PBI-09, PBI-13)."""

import json
import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event

from src.dominio.permisos_usuario import verificar_autorizacion
from src.infraestructura.modelos import Base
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
def entorno_roles(tmp_path, monkeypatch):
    """Aísla las bases SQLite Auth y SQLAlchemy de negocio para pruebas de roles."""
    db_auth_original = settings.DATABASES["default"]["NAME"]
    db_auth_prueba = Path(tmp_path) / "roles_auth.sqlite3"
    connections.close_all()
    settings.DATABASES["default"]["NAME"] = db_auth_prueba
    connections.databases["default"]["NAME"] = db_auth_prueba
    call_command("migrate", verbosity=0)
    grupos = asegurar_grupos_roles()

    motor = create_engine(
        f"sqlite+pysqlite:///{(Path(tmp_path) / 'roles_negocio.sqlite3').as_posix()}"
    )

    @event.listens_for(motor, "connect")
    def activar_fk(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(motor)
    monkeypatch.setattr(persistencia_web, "ENGINE", motor)

    User = get_user_model()
    asesor = User.objects.create_user(
        username="asesor1",
        email="asesor1@magicexperiencesperu.com",
        password="ClaveAsesor2026!",
        first_name="Lucía",
        last_name="Morales",
        is_active=True,
    )
    asesor.groups.add(grupos["asesor"])

    lider = User.objects.create_user(
        username="lider1",
        email="lider1@magicexperiencesperu.com",
        password="ClaveLider2026!",
        first_name="Marco",
        last_name="Quispe",
        is_active=True,
    )
    lider.groups.add(grupos["lider"])

    admin = User.objects.create_superuser(
        username="admin@magicexperiencesperu.com",
        email="admin@magicexperiencesperu.com",
        password="MepLocal2026!",
    )

    yield {
        "asesor": asesor,
        "lider": lider,
        "admin": admin,
        "grupos": grupos,
    }

    connections.close_all()
    settings.DATABASES["default"]["NAME"] = db_auth_original
    connections.databases["default"]["NAME"] = db_auth_original
    motor.dispose()


def test_dominio_permisos_lider_y_administrador():
    assert verificar_autorizacion({"rol": "lider"}, "ver_panel_lider") is True
    assert verificar_autorizacion({"rol": "lider"}, "ver_auditoria") is True
    assert verificar_autorizacion({"rol": "lider"}, "gestionar_usuarios") is False
    assert verificar_autorizacion({"rol": "asesor"}, "ver_panel_lider") is False
    assert verificar_autorizacion({"rol": "asesor"}, "gestionar_usuarios") is False
    assert (
        verificar_autorizacion({"rol": "administrador"}, "gestionar_usuarios")
        is True
    )


def test_rutas_protegidas_bloquean_no_autenticados(entorno_roles):
    cliente = Client()

    assert cliente.get("/panel-lider/").status_code == 302
    assert cliente.get("/usuarios/").status_code == 302
    assert cliente.get("/api/panel-lider/").status_code == 401
    assert cliente.get("/api/usuarios/").status_code == 401


def test_asesor_no_accede_panel_lider_ni_administracion(entorno_roles):
    cliente = Client()
    assert cliente.login(username="asesor1", password="ClaveAsesor2026!") is True

    inicio_html = cliente.get("/inicio/").content.decode("utf-8")
    assert "Panel del Líder" not in inicio_html
    assert 'href="/usuarios/"' not in inicio_html

    assert cliente.get("/panel-lider/").status_code == 403
    assert cliente.get("/api/panel-lider/").status_code == 403
    assert cliente.get("/usuarios/").status_code == 403
    assert cliente.get("/api/usuarios/").status_code == 403

    # El asesor tampoco puede autoasignarse otro rol vía API.
    resp_escalada = cliente.post(
        "/api/usuarios/",
        data=json.dumps(
            {
                "accion": "rol",
                "usuario_id": entorno_roles["asesor"].id,
                "rol": "administrador",
            }
        ),
        content_type="application/json",
    )
    assert resp_escalada.status_code == 403

    # Pero sí puede usar operaciones permitidas de su rol.
    assert cliente.get("/api/clientes/todos/").status_code == 200
    assert cliente.get("/api/proveedores/").status_code == 200


def test_lider_accede_panel_lider_sin_ser_superadmin_ni_admin_usuarios(entorno_roles):
    lider = entorno_roles["lider"]
    assert lider.is_superuser is False
    assert lider.is_staff is False

    cliente = Client()
    assert cliente.login(username="lider1", password="ClaveLider2026!") is True

    inicio_html = cliente.get("/inicio/").content.decode("utf-8")
    assert "Panel del Líder" in inicio_html
    assert 'href="/usuarios/"' not in inicio_html

    assert cliente.get("/panel-lider/").status_code == 200
    assert cliente.get("/api/panel-lider/").status_code == 200
    assert cliente.get("/usuarios/").status_code == 403
    assert cliente.get("/api/usuarios/").status_code == 403


def test_admin_aprueba_pendiente_asigna_rol_y_restablece_clave(entorno_roles):
    cliente_reg = Client()
    resp_reg = cliente_reg.post(
        "/registro/",
        {
            "nombre_completo": "Elena Rojas",
            "username": "erojas",
            "email": "elena@magicexperiencesperu.com",
            "password1": "ClaveInicial2026!",
            "password2": "ClaveInicial2026!",
        },
    )
    assert resp_reg.status_code == 201

    User = get_user_model()
    elena = User.objects.get(username="erojas")
    assert elena.is_active is False

    # Administrador con cuenta existente inicia sesión y gestiona a Elena (PBI-13).
    cliente_admin = Client()
    resp_login_admin = cliente_admin.post(
        "/login/",
        {
            "usuario": "admin@magicexperiencesperu.com",
            "contrasena": "MepLocal2026!",
        },
    )
    assert resp_login_admin.status_code == 302
    assert cliente_admin.get("/usuarios/").status_code == 200

    resp_aprobar = cliente_admin.post(
        "/api/usuarios/",
        data=json.dumps({"accion": "estado", "usuario_id": elena.id, "activo": True}),
        content_type="application/json",
    )
    assert resp_aprobar.status_code == 200

    resp_rol = cliente_admin.post(
        "/api/usuarios/",
        data=json.dumps({"accion": "rol", "usuario_id": elena.id, "rol": "lider"}),
        content_type="application/json",
    )
    assert resp_rol.status_code == 200

    elena.refresh_from_db()
    assert elena.is_active is True
    assert elena.is_superuser is False
    assert list(elena.groups.values_list("name", flat=True)) == ["lider"]

    # Administrador restablece contraseña de forma segura.
    resp_clave = cliente_admin.post(
        "/api/usuarios/",
        data=json.dumps(
            {
                "accion": "restablecer_clave",
                "usuario_id": elena.id,
                "nueva_contrasena": "NuevaClaveLider2026!",
                "confirmar_contrasena": "NuevaClaveLider2026!",
            }
        ),
        content_type="application/json",
    )
    assert resp_clave.status_code == 200

    cliente_elena = Client()
    resp_login_elena = cliente_elena.post(
        "/login/",
        {
            "usuario": "elena@magicexperiencesperu.com",
            "contrasena": "NuevaClaveLider2026!",
        },
    )
    assert resp_login_elena.status_code == 302
    assert cliente_elena.get("/panel-lider/").status_code == 200
    assert cliente_elena.get("/usuarios/").status_code == 403


def test_usuario_sin_rol_asignado_es_rechazado_en_apis(entorno_roles):
    User = get_user_model()
    User.objects.create_user(
        username="sinrol",
        email="sinrol@magicexperiencesperu.com",
        password="ClaveSinRol2026!",
        is_active=True,
    )
    cliente = Client()
    assert cliente.login(username="sinrol", password="ClaveSinRol2026!") is True

    assert cliente.get("/api/clientes/todos/").status_code == 403
    assert cliente.get("/api/paquetes/").status_code == 403
