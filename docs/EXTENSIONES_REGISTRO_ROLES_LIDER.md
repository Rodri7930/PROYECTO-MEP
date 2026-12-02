# Extensiones MEP: Registro, Roles, Auditoría Real y Panel del Líder

Documento técnico de la ampliación incremental compatible con los **PBI-01 al PBI-10** originales y con el esquema SQLAlchemy de **25 tablas**.

## Nuevas Historias de Usuario (sin alterar PBI-01 a PBI-10)

### PBI-11 — Registro de usuarios
Como colaborador de Magic Experiences Perú, quiero solicitar una cuenta de usuario para poder acceder al sistema después de recibir autorización.

- **Criterio Gherkin:** Dado que un colaborador completa correctamente el formulario de registro (`/registro/`), cuando envía la solicitud, entonces el sistema crea su cuenta en Django Auth con rol básico `asesor` (`Group("asesor")`) y estado pendiente (`is_active=False`), sin permitirle iniciar sesión ni acceder a operaciones protegidas hasta la aprobación de un administrador.

### PBI-12 — Supervisión de actividades
Como líder de reservas, quiero consultar las acciones realizadas por los integrantes del equipo para supervisar la gestión de clientes, proveedores, paquetes y reservas.

- **Criterio Gherkin:** Dado que un usuario autorizado ejecuta una operación operativa (por ejemplo, registrar un nuevo cliente o paquete), cuando la transacción termina satisfactoriamente, entonces el sistema registra el evento real en `auditoria_eventos` con el usuario autenticado en el servidor y permite que el líder autorizado lo consulte en `/panel-lider/`.

### PBI-13 — Administración de usuarios
Como administrador, quiero aprobar cuentas y asignar roles para controlar quién puede utilizar cada funcionalidad del sistema.

- **Criterio Gherkin:** Dado que existe una cuenta pendiente, cuando un administrador autorizado la aprueba y le asigna uno de los roles permitidos (`asesor`, `lider`, `administrador`) desde `/usuarios/`, entonces el usuario puede iniciar sesión y acceder únicamente a las funcionalidades autorizadas para su rol.

## Arquitectura por capas y separación de bases SQLite

1. **Presentación (`src/ui`)**:
   - `login.html` / `login.css`: mantiene el diseño original con el botón `Registro` enlazado a `/registro/`.
   - `registro.html` + `RegistroUsuarioForm`: valida campos obligatorios, formato de correo, unicidad de usuario y correo, coincidencia de contraseñas y validadores nativos `AUTH_PASSWORD_VALIDATORS` de Django. Ignora cualquier intento de enviar roles o estado activo desde el cliente.
   - `panel_lider.html` + `panel_lider.js`: muestra resumen general, filtros (usuario, fecha, módulo, acción), historial paginable y modal de detalle seguro.
   - `usuarios.html` + `usuarios_admin.js`: administración exclusiva para `administrador` (aprobar/desactivar cuentas, asignar rol y restablecer contraseñas con validación segura).
   - `api_supervision.py`, `api_operaciones.py`, `api_persistencia.py`, `context_processors.py`: validación de sesión, CSRF y autorización en servidor en cada vista y endpoint.

2. **Servicios (`src/servicios`)**:
   - `gestion_usuarios.py`: registro seguro, grupos nativos de Django (`asesor`, `lider`, `administrador`), resolución de rol y administración de cuentas.
   - `auditoria.py`: escritura segura en la tabla existente `auditoria_eventos` y consultas filtradas con conversión de fecha/hora a `America/Lima`, descartando cualquier clave sensible (`password`, `token`, `secret`, `csrf`).
   - `operaciones_web.py` y `persistencia_web.py`: registran auditoría dentro de la misma transacción SQLAlchemy, garantizando que operaciones fallidas con rollback no generen registros falsos.

3. **Dominio (`src/dominio`)**:
   - `permisos_usuario.py`: conserva los permisos previos de `administrador` y `asesor` e incorpora el rol `lider` (`ver_panel_lider`, `ver_auditoria`, sin permisos de superadministrador ni `gestionar_usuarios`).

4. **Infraestructura (`src/infraestructura`)**:
   - Conserva intactas las **25 tablas SQLAlchemy** en `data/mep_reservas.sqlite3`.
   - `data/mep_auth.sqlite3` (Django Auth) y `data/mep_reservas.sqlite3` permanecen separadas **sin llaves foráneas entre archivos SQLite**.
   - **Asociación estable de usuario**: `auditoria_eventos.usuario_actor` almacena el `username` autenticado por Django en el servidor (`request.user.get_username()`). Al consultar el Panel del Líder, `src/servicios/auditoria.py` cruza en memoria ese `username` contra `User.objects.filter(username__in=...).prefetch_related("groups")` para mostrar nombre y rol actual sin acoplamiento SQL entre archivos.
