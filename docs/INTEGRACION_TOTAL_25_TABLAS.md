# Integración integral MEP — Django + SQLAlchemy (25 tablas)

## Qué se implementó

- **Autenticación Django:** sesión real, contraseña verificada en el servidor, protección CSRF. No hay usuarios ni contraseñas de demostración.
- **Inicio, Paquetes, Clientes, Personalización, Resumen y Reportes:** lectura desde SQLite. Alta/edición de paquetes y clientes con persistencia.
- **Proveedores:** pantalla `/proveedores/` para registrar proveedor, servicio y tarifa; catálogo desde tablas SQLAlchemy.
- **Comparación PBI-03:** consulta tarifas vigentes para la categoría, temporada y número de pasajeros; no fabrica proveedores ni precios.
- **Costos PBI-04:** suma las tarifas seleccionadas según cantidades introducidas en la comparación; aplica descuento porcentual referencial y utiliza el tipo de cambio registrado para convertir PEN a USD. No presume cupos disponibles ni precios confirmados.
- **Reservas:** pantalla `/reservas/gestionar/` para registrar cliente, paquete, fecha y cotización con detalles. Se almacenan la reserva, su historial y asignación de usuario. Estados: pendiente, confirmada y cancelada; son estados **internos**, no confirmaciones automáticas del proveedor.
- **Itinerarios:** selección de paquetes persistidos, días y actividades guardados, listado de itinerarios reales.
- **Reportes:** indicadores SQLite, listado de paquetes, listado de reservas, CSV y opción imprimir/guardar como PDF.
- **Auditoría:** altas y cambios operativos en la tabla `auditoria_eventos`.

## Arquitectura y preservación

Las **25 tablas de negocio** se mantienen en `data/mep_reservas.sqlite3`. No se modifica `src/infraestructura/modelos.py`, `modelos_reservas.py` ni `modelos_operacion.py`.

Django Auth guarda sus tablas técnicas de sesión/usuarios por separado en `data/mep_auth.sqlite3` (archivo ignorado por Git). Por ello el recuento **de tablas de negocio sigue siendo 25**, aunque la base de autenticación tenga sus propias tablas.

No se incluyen ni se copian archivos `.sqlite3`, datos personales, credenciales o `.env` en el ZIP de integración. Se respeta la base de negocio existente.

## Instalación desde Descargas (Windows PowerShell)

1. Detener `python manage.py runserver` usando `Ctrl+C` en la terminal donde se ejecuta.
2. Descargar ambos archivos: `MEP_INTEGRACION_TOTAL_25_TABLAS.zip` y `MEP_INSTALAR_TOTAL.ps1`, en la carpeta **Descargas**.
3. Ejecutar en PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$HOME\Descargas\MEP_INSTALAR_TOTAL.ps1"
```

Si la ruta física del perfil es `Downloads` aunque en el Explorador se muestre "Descargas", utilizar la ruta física que informe el Explorador. El instalador busca el ZIP primero en `Descargas` y luego en `Downloads`.

El instalador hace una copia de los archivos que va a sobrescribir en `Descargas\MEP_RESPALDO_*`, descomprime el parche, ejecuta migraciones **de autenticación**, comprueba la base de datos, aplica Ruff y ejecuta la suite completa de pruebas. Se detiene con error si una comprobación falla. No realiza `git commit` ni `git push`.

4. Crear una cuenta **solo una vez**:

```powershell
cd C:\Users\braham\Proyectos\PROYECTO-MEP
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Introducir un **correo como nombre de usuario** (porque el formulario de login recibe un correo), el correo de contacto y una contraseña que no se compartirá. Si ya existe una cuenta administrativa, omitir este paso.

5. Iniciar Django:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Acceso: `http://127.0.0.1:8000/login/`. Los datos de clientes y paquetes que ya existen permanecen en la base de negocio.

## Flujo de uso sin registros ficticios

1. Crear un paquete desde **Reservas → Nuevo paquete**.
2. Registrar proveedores/tarifas en **Proveedores** (moneda USD o PEN). Para comparar una tarifa PEN, registrar previamente una tasa de cambio PEN→USD con fecha y fuente.
3. Desde **Resumen → Comparar proveedores**, filtrar categoría, temporada y número de pasajeros, elegir proveedores y especificar cuántas unidades del servicio se cotizan.
4. Registrar clientes en **Clientes** o desde **Personalizar paquete**.
5. Registrar una reserva en **Reservas → Gestionar reservas**, seleccionando cliente, paquete con al menos un servicio y fecha futura. Se crea una cotización referencial y el historial de reserva.
6. Registrar días de viaje en **Itinerarios → Nuevo itinerario**.
7. Consultar **Inicio** y **Reportes** para ver registros actuales y exportarlos.

## Qué NO hace el sistema por sí mismo

- No consulta hoteles, vuelos o proveedores externos en tiempo real, ni valida cupos antes de una reserva; se requiere confirmación manual o futuras integraciones.
- No genera pagos ni emite boletos.
- Las cantidades en el costo son unidades elegidas por el usuario; el sistema no presume automáticamente noches de alojamiento o entradas por pasajero cuando una tarifa no define su unidad.
- No ofrece todavía administración avanzada para cada una de las 25 tablas (por ejemplo documentos, cupos y contactos individuales). Las pantallas existentes sí consultan/guardan los módulos descritos arriba.
- El login autentica usuarios, pero **faltan permisos granulares por rol** para un despliegue multiusuario real. Las vistas HTML pueden cargarse sin sesión, pero las APIs de datos exigen autenticación.
- No desplegar con `DEBUG=1`; configurar `MEP_DEBUG=0`, `MEP_DJANGO_SECRET_KEY` segura, HTTPS, dominios, acceso a DB, respaldos y permisos antes de producción.

## Pruebas

En entorno Python con SQLAlchemy se verificaron **49 pruebas ORM** (incluidas las 12 nuevas de operaciones). Se verificó también la sintaxis de los archivos JavaScript con Node.js y Python con `compileall`.

La suite Django completa y las 5 pruebas nuevas de endpoints Django deben ejecutarse en tu PC, donde está instalado Django 6. El instalador lo hace automáticamente; el resultado final correcto se confirma **solo si Ruff, Django check y pytest pasan en Windows**. No afirmar un número de pruebas antes de obtener el log.

## Git

Se trabaja sobre la rama `feature/DB-ampliacion-modelo-reservas`. Antes del commit: `git status --short` y revisar `git diff --stat`. No subir `.venv`, `data/`, `.env` ni respaldos `.bak`. Los cambios en backend y frontend deberán revisarse con el equipo al preparar el Pull Request.
