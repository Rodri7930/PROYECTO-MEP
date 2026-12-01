# Magic Experiences Perú — Integración inicial Django + SQLAlchemy

## Alcance

Este paquete conecta **nuevo paquete**, **personalizar paquete**, **listado de paquetes** y **pantalla de clientes** con `data/mep_reservas.sqlite3`, reutilizando las 25 tablas existentes.

- **GET `/api/paquetes/`**: devuelve paquetes creados y personalizados en SQLite.
- **POST `/api/paquetes/`**: crea o actualiza paquetes. Si son personalizados, crea/actualiza además `clientes` y `personalizaciones_paquete`. Requiere token CSRF.
- **GET `/api/clientes/`**: devuelve clientes asociados con paquetes personalizados.
- El navegador conserva `sessionStorage` como **caché de compatibilidad** con otras pantallas existentes (resumen, comparar proveedores, reportes), pero el guardado de los formularios conectados **debe completarse en SQLite antes de mostrar éxito**.
- Los paquetes demostrativos antiguos se conservan localmente; se migran cuando se editan o se utilizan como origen de una personalización. No se eliminan automáticamente.

## Archivos incluidos

- `src/ui/urls.py` — añade dos rutas sin eliminar rutas antiguas.
- `src/ui/api_persistencia.py` — vistas JSON con CSRF de Django.
- `src/servicios/persistencia_web.py` — operaciones SQLAlchemy, validaciones y transacciones.
- `src/ui/static/ui/js/paquetes_temporales.js` — persiste nuevo/editar y personalizar/editar.
- `src/ui/static/ui/js/clientes.js` — obtiene clientes persistidos y mantiene datos demo anteriores.
- `tests/test_persistencia_web.py` — diez pruebas unitarias de SQLite.

**No se reemplazan** `src/infraestructura/modelos.py`, `modelos_reservas.py`, `modelos_operacion.py`, ninguna plantilla HTML ni los estilos CSS.

## Instalación Windows PowerShell

Descomprimir `MEP_Integracion_Clientes_Django_SQLAlchemy.zip` en la raíz del repositorio `C:\Users\braham\Proyectos\PROYECTO-MEP`, **respaldando previamente** los tres archivos que se sobreescriben:

1. `src/ui/urls.py`
2. `src/ui/static/ui/js/clientes.js`
3. `src/ui/static/ui/js/paquetes_temporales.js`

No confundir la ruta visible del Explorador **Descargas** con la ruta física, que puede ser `Descargas` o `Downloads` según Windows. El bloque PowerShell proporcionado en el chat detecta ambas rutas.

## Comprobaciones

```powershell
python -m ruff check src/ui/urls.py src/ui/api_persistencia.py src/servicios/persistencia_web.py tests/test_persistencia_web.py --fix
python -m ruff format src/ui/urls.py src/ui/api_persistencia.py src/servicios/persistencia_web.py tests/test_persistencia_web.py
python manage.py check
python -m pytest tests/test_persistencia_web.py -v
python -m pytest -q
python -m scripts.inicializar_bd_mep
```

### Prueba visual

1. Iniciar `python manage.py runserver`.
2. Abrir `/reservas/nuevo/`, crear un paquete de prueba, comprobar que aparece en `/reservas/`.
3. Abrir `/reservas/personalizar/`, seleccionar ese paquete, registrar un cliente ficticio y guardar.
4. Abrir `/clientes/` y verificar nombre, WhatsApp y paquete.
5. Reiniciar el servidor y abrir una sesión nueva del navegador; los registros persistidos siguen apareciendo al visitar `/reservas/` o `/clientes/`.
6. Comprobar `SELECT COUNT(*) FROM clientes;` y `SELECT COUNT(*) FROM personalizaciones_paquete;` en SQLite.

## Seguridad y próximos pasos

**Esta integración es para desarrollo/prototipo académico, no para datos personales reales ni despliegue público.** El login actual es demostrativo y se almacena en el navegador. La API exige usuario autenticado cuando `DEBUG=False`; en `DEBUG=True` permite trabajar con las pantallas demo. Falta implementar autenticación y permisos reales, autorización por rol, migraciones, controles contra solicitudes simultáneas, y pruebas integrales end-to-end.

Los proveedores asociados mediante JS, itinerarios y reportes aún **no** guardan toda su información en SQLite. Se abordarán en etapas siguientes. La base SQLite real y los respaldos siguen excluidos de Git.
