"""Pruebas de Fase 2 y Fase 3: botón Registro y registro seguro (PBI-11)."""

import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event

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


@pytest.fixture
def entorno_aislado(tmp_path, monkeypatch):
    """Aísla las bases SQLite de Auth y de negocio durante las pruebas."""
    db_auth_original = settings.DATABASES["default"]["NAME"]
    db_auth_prueba = Path(tmp_path) / "test_auth.sqlite3"
    connections.close_all()
    settings.DATABASES["default"]["NAME"] = db_auth_prueba
    connections.databases["default"]["NAME"] = db_auth_prueba
    call_command("migrate", verbosity=0)

    motor = create_engine(
        f"sqlite+pysqlite:///{(Path(tmp_path) / 'test_negocio.sqlite3').as_posix()}"
    )

    @event.listens_for(motor, "connect")
    def activar_fk(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(motor)
    monkeypatch.setattr(persistencia_web, "ENGINE", motor)

    yield Client()

    connections.close_all()
    settings.DATABASES["default"]["NAME"] = db_auth_original
    connections.databases["default"]["NAME"] = db_auth_original
    motor.dispose()


def test_login_incluye_boton_registro_sin_alterar_original(entorno_aislado):
    respuesta = entorno_aislado.get("/login/")
    contenido = respuesta.content.decode("utf-8")

    assert respuesta.status_code == 200
    assert 'href="/registro/"' in contenido
    assert "Registro" in contenido
    assert 'id="form-login"' in contenido
    assert "Ingresar" in contenido


def test_pantalla_registro_muestra_campos_y_enlace_login(entorno_aislado):
    respuesta = entorno_aislado.get("/registro/")
    contenido = respuesta.content.decode("utf-8")

    assert respuesta.status_code == 200
    assert 'name="nombre_completo"' in contenido
    assert 'name="username"' in contenido
    assert 'name="email"' in contenido
    assert 'name="password1"' in contenido
    assert 'name="password2"' in contenido
    assert 'href="/login/"' in contenido


def test_registro_crea_asesor_pendiente_con_clave_cifrada(entorno_aislado):
    respuesta = entorno_aislado.post(
        "/registro/",
        {
            "nombre_completo": "Lucía Morales",
            "username": "lmorales",
            "email": "lucia@magicexperiencesperu.com",
            "password1": "ClaveSegura2026!",
            "password2": "ClaveSegura2026!",
            # Intento malicioso de autoelevación de privilegios
            "rol": "administrador",
            "is_superuser": "1",
            "is_active": "1",
        },
    )

    assert respuesta.status_code == 201
    User = get_user_model()
    usuario = User.objects.get(username="lmorales")
    assert usuario.email == "lucia@magicexperiencesperu.com"
    assert usuario.is_active is False
    assert usuario.is_staff is False
    assert usuario.is_superuser is False
    assert list(usuario.groups.values_list("name", flat=True)) == ["asesor"]
    assert usuario.password != "ClaveSegura2026!"
    assert usuario.check_password("ClaveSegura2026!") is True


def test_usuario_pendiente_no_puede_iniciar_sesion_ni_usar_apis(entorno_aislado):
    entorno_aislado.post(
        "/registro/",
        {
            "nombre_completo": "Carlos Vega",
            "username": "cvega",
            "email": "cvega@magicexperiencesperu.com",
            "password1": "ClaveSegura2026!",
            "password2": "ClaveSegura2026!",
        },
    )

    resp_login = entorno_aislado.post(
        "/login/",
        {"usuario": "cvega@magicexperiencesperu.com", "contrasena": "ClaveSegura2026!"},
    )
    assert resp_login.status_code == 403
    assert "pendiente de autorización" in resp_login.content.decode("utf-8")

    resp_api = entorno_aislado.get("/api/paquetes/")
    assert resp_api.status_code == 401


def test_registro_rechaza_duplicados_y_claves_debiles_o_distintas(entorno_aislado):
    User = get_user_model()
    User.objects.create_user(
        username="existente",
        email="existente@magicexperiencesperu.com",
        password="OtraClaveSegura2026!",
    )

    resp_dup_user = entorno_aislado.post(
        "/registro/",
        {
            "nombre_completo": "Otro Nombre",
            "username": "EXISTENTE",
            "email": "nuevo@magicexperiencesperu.com",
            "password1": "ClaveSegura2026!",
            "password2": "ClaveSegura2026!",
        },
    )
    assert resp_dup_user.status_code == 400
    assert "usuario ya existe" in resp_dup_user.content.decode("utf-8")

    resp_dup_email = entorno_aislado.post(
        "/registro/",
        {
            "nombre_completo": "Otro Nombre",
            "username": "nuevo_user",
            "email": "EXISTENTE@magicexperiencesperu.com",
            "password1": "ClaveSegura2026!",
            "password2": "ClaveSegura2026!",
        },
    )
    assert resp_dup_email.status_code == 400
    assert (
        "correo electrónico ya está registrado"
        in resp_dup_email.content.decode("utf-8")
    )

    resp_mismatch = entorno_aislado.post(
        "/registro/",
        {
            "nombre_completo": "Ana Torres",
            "username": "atorres",
            "email": "atorres@magicexperiencesperu.com",
            "password1": "ClaveSegura2026!",
            "password2": "OtraClave2026!",
        },
    )
    assert resp_mismatch.status_code == 400
    assert "no coinciden" in resp_mismatch.content.decode("utf-8")

    resp_debil = entorno_aislado.post(
        "/registro/",
        {
            "nombre_completo": "Ana Torres",
            "username": "atorres",
            "email": "atorres@magicexperiencesperu.com",
            "password1": "123456",
            "password2": "123456",
        },
    )
    assert resp_debil.status_code == 400
