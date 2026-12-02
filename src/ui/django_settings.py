"""Configuración Django para las interfaces de Magic Experiences Perú."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

SECRET_KEY = os.environ.get(
    "MEP_DJANGO_SECRET_KEY", "mep-solo-desarrollo-local-cambiar-en-produccion"
)

DEBUG = os.environ.get("MEP_DEBUG", "1") == "1"
if not DEBUG and not os.environ.get("MEP_DJANGO_SECRET_KEY"):
    raise RuntimeError("Configure MEP_DJANGO_SECRET_KEY antes de desplegar.")

ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]

ROOT_URLCONF = "src.ui.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "src" / "ui" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "src.ui.context_processors.contexto_roles",
            ],
        },
    },
]

STATIC_URL = "static/"

STATICFILES_DIRS = [
    BASE_DIR / "src" / "ui" / "static",
]

LANGUAGE_CODE = "es-pe"

TIME_ZONE = "America/Lima"

USE_I18N = True

USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Autenticacion Django separada de las 25 tablas de negocio SQLAlchemy.
# Ambos archivos se encuentran en data/ (carpeta excluida de Git).
(BASE_DIR / "data").mkdir(exist_ok=True)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "data" / "mep_auth.sqlite3",
    }
}
LOGIN_URL = "/login/"
_VALIDADORES_BASE = "django.contrib.auth.password_validation."
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"{_VALIDADORES_BASE}UserAttributeSimilarityValidator"},
    {
        "NAME": f"{_VALIDADORES_BASE}MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": f"{_VALIDADORES_BASE}CommonPasswordValidator"},
    {"NAME": f"{_VALIDADORES_BASE}NumericPasswordValidator"},
]
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # JavaScript envia cabecera X-CSRFToken
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
