# Modelo ampliado de base de datos — Magic Experiences Perú

## Alcance

**Reutiliza 3 tablas existentes:** `proveedores`, `servicios`, `tarifas` del archivo `src/infraestructura/modelos.py`.

**Añade 13 tablas SQLAlchemy:** `clientes`, `pasajeros`, `solicitudes_reserva`, `cotizaciones`, `detalle_cotizacion`, `reservas`, `detalle_reserva`, `paquetes_turisticos`, `paquete_servicios`, `itinerarios`, `actividades_itinerario`, `historial_estados`, `personalizaciones_paquete`.

Total del módulo: **16 tablas**. No se crea una tabla «reportes»: se obtienen agregando datos existentes. Tampoco se crea un usuario duplicado; el inicio de sesión actual es demostrativo y la autenticación real requerirá integrar `django.contrib.auth` u otra solución aprobada.

## Relación con las pantallas de interfaz

| Interfaz | Datos que persistirán al integrar el backend |
|---|---|
| Nuevo paquete | nombre, destino, duración, pasajeros, costo objetivo → paquetes_turisticos |
| Personalizar paquete | cliente, WhatsApp, cambio, paquete origen/destino → clientes, personalizaciones_paquete |
| Comparar proveedores | servicios, tarifas, alternativas seleccionadas → paquete_servicios |
| Itinerarios | paquete y actividades por día → itinerarios, actividades_itinerario |
| Clientes | nombre, WhatsApp, documento → clientes |
| Solicitudes y reservas | solicitud, cotización, servicios contratados, cambios de estado → tablas de reservas |
| Reportes | consultas agregadas de paquetes, reservas y cotizaciones |

## Claves foráneas y cardinalidades

```mermaid
erDiagram
  PROVEEDORES ||--o{ SERVICIOS : ofrece
  SERVICIOS ||--o{ TARIFAS : tiene
  CLIENTES ||--o{ SOLICITUDES_RESERVA : solicita
  SOLICITUDES_RESERVA ||--o{ PASAJEROS : incluye
  PAQUETES_TURISTICOS ||--o{ SOLICITUDES_RESERVA : referencia
  PAQUETES_TURISTICOS ||--o{ PAQUETE_SERVICIOS : incluye
  SERVICIOS ||--o{ PAQUETE_SERVICIOS : seleccionado
  TARIFAS ||--o{ PAQUETE_SERVICIOS : tarifa
  CLIENTES ||--o{ PERSONALIZACIONES_PAQUETE : solicita
  PAQUETES_TURISTICOS ||--o{ PERSONALIZACIONES_PAQUETE : origen
  SOLICITUDES_RESERVA ||--o{ COTIZACIONES : genera
  COTIZACIONES ||--o{ DETALLE_COTIZACION : contiene
  SERVICIOS ||--o{ DETALLE_COTIZACION : cotiza
  SOLICITUDES_RESERVA ||--o{ RESERVAS : origina
  COTIZACIONES ||--o{ RESERVAS : respalda
  RESERVAS ||--o{ DETALLE_RESERVA : contrata
  RESERVAS ||--o{ HISTORIAL_ESTADOS : registra
  PAQUETES_TURISTICOS ||--o{ ITINERARIOS : organiza
  ITINERARIOS ||--o{ ACTIVIDADES_ITINERARIO : programa
```

## Consideraciones importantes

1. **La creación de tablas NO conecta todavía la interfaz**: su JS actual usa sessionStorage. Hace falta agregar endpoints HTTP y sustituir la escritura/lectura temporal por llamadas al backend.
2. El `manage.py` usa `src.ui.django_settings`: en el PR #31 `INSTALLED_APPS` solo incluye `django.contrib.staticfiles`. Por tanto las tablas nuevas se crean con **SQLAlchemy** mediante script independiente, sin introducir modelos Django duplicados.
3. El script genera `data/mep_reservas.sqlite3`; es una BD persistente local. Para Docker hay que montar `data/` como volumen antes de probar reinicios de contenedor.
4. En un entorno real, evitar eliminar físicamente proveedores/servicios ya asociados a cotizaciones y reservas; usar `activo=False` para conservar el historial.
5. La propuesta es una ampliación técnica del modelo, no un cambio ya aprobado por el Product Owner. La rama local preserva el trabajo actual y se revisará por PR.
6. `Base.metadata.create_all()` crea tablas faltantes pero **no modifica columnas de tablas existentes**. Para evolucionar una BD con datos se requieren migraciones controladas (por ejemplo Alembic), respaldo y verificación previa.
7. Se mantienen los importes `Numeric(12,2)` y el código ISO de moneda; convertir USD/PEN requiere tipos de cambio y reglas explícitas, no se mezcla moneda sin convertir.
