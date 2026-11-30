"""Crear las 25 tablas MEP sin eliminar registros existentes.

Desde la raíz del proyecto:
    python -m scripts.inicializar_bd_mep

Crea las tablas faltantes en data/mep_reservas.sqlite3.
NO cambia columnas de tablas existentes. Para ello se requiere una migración.
"""

import os
from pathlib import Path

from sqlalchemy import create_engine, event, inspect

import src.infraestructura.modelos_operacion  # noqa: F401
import src.infraestructura.modelos_reservas  # noqa: F401
from src.infraestructura.modelos import Base

RAIZ = Path(__file__).resolve().parents[1]
ARCHIVO = RAIZ / "data" / "mep_reservas.sqlite3"
ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
URL = os.getenv("MEP_DATABASE_URL", f"sqlite+pysqlite:///{ARCHIVO.as_posix()}")

engine = create_engine(URL, echo=False)


@event.listens_for(engine, "connect")
def activar_claves_foraneas(conexion, _registro):
    if engine.url.get_backend_name() == "sqlite":
        cursor = conexion.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    nombres = inspect(engine).get_table_names()
    print(f"Base de datos: {URL}")
    print(f"Tablas creadas/disponibles: {len(nombres)}")
    for nombre in nombres:
        print(f" - {nombre}")
    print("No se borró ningún registro existente.")
    print("Aviso: create_all no altera columnas de tablas ya existentes.")
