# Magic Experiences Perú — Modelo de 25 tablas (SQLAlchemy)

## Estado

**Propuesta técnica de ampliación**, destinada a la rama `feature/DB-ampliacion-modelo-reservas`. El paquete agrega nueve tablas al modelo de 16 tablas existente. No sustituye `src/infraestructura/modelos.py`, ni altera los modelos previos.

### Distribución

| Módulo | Tablas | Cantidad |
|---|---|---:|
| Proveedores y catálogo | `proveedores`, `servicios`, `tarifas`, `destinos`, `contactos_proveedor`, `disponibilidad_servicios`, `tipos_cambio` | 7 |
| Clientes y paquetes | `clientes`, `pasajeros`, `paquetes_turisticos`, `paquete_servicios`, `personalizaciones_paquete` | 5 |
| Solicitudes y cotizaciones | `solicitudes_reserva`, `cotizaciones`, `detalle_cotizacion`, `consultas_disponibilidad`, `respuestas_proveedor` | 5 |
| Gestión de reservas | `reservas`, `detalle_reserva`, `historial_estados`, `asignaciones_reserva`, `documentos_reserva`, `auditoria_eventos` | 6 |
| Itinerarios | `itinerarios`, `actividades_itinerario` | 2 |
| **Total** | | **25** |

## Las nueve tablas agregadas

| Tabla | Clave primaria | Referencia principal | Propósito |
|---|---|---|---|
| `destinos` | `id_destino` | Catálogo independiente | Destinos turísticos y regiones |
| `contactos_proveedor` | `id_contacto` | `proveedor_id` → `proveedores` | Personal de contacto de hoteles u operadores |
| `consultas_disponibilidad` | `id_consulta` | `solicitud_id`, `proveedor_id`, `servicio_id` | Registro de consultas reales a proveedores |
| `respuestas_proveedor` | `id_respuesta` | `consulta_id` | Disponibilidad, precio ofertado y condiciones |
| `disponibilidad_servicios` | `id_disponibilidad` | `servicio_id` | Cupos por servicio y fecha |
| `asignaciones_reserva` | `id_asignacion` | `reserva_id` | Empleado responsable por reserva |
| `tipos_cambio` | `id_tipo_cambio` | Moneda/fecha | Tasas aplicadas por día |
| `documentos_reserva` | `id_documento` | `reserva_id` | Metadatos de vouchers y confirmaciones |
| `auditoria_eventos` | `id_evento` | Entidad/identificador como texto | Huella de operaciones y responsable |

## Relaciones destacadas

```mermaid
erDiagram
    PROVEEDORES ||--o{ SERVICIOS : ofrece
    SERVICIOS ||--o{ TARIFAS : cobra
    PROVEEDORES ||--o{ CONTACTOS_PROVEEDOR : tiene
    SERVICIOS ||--o{ DISPONIBILIDAD_SERVICIOS : registra
    CLIENTES ||--o{ SOLICITUDES_RESERVA : solicita
    SOLICITUDES_RESERVA ||--o{ CONSULTAS_DISPONIBILIDAD : necesita
    PROVEEDORES ||--o{ CONSULTAS_DISPONIBILIDAD : recibe
    SERVICIOS ||--o{ CONSULTAS_DISPONIBILIDAD : corresponde
    CONSULTAS_DISPONIBILIDAD ||--o{ RESPUESTAS_PROVEEDOR : obtiene
    SOLICITUDES_RESERVA ||--o{ COTIZACIONES : genera
    SOLICITUDES_RESERVA ||--o{ RESERVAS : origina
    RESERVAS ||--o{ ASIGNACIONES_RESERVA : asigna
    RESERVAS ||--o{ DOCUMENTOS_RESERVA : adjunta
    PAQUETES_TURISTICOS ||--o{ ITINERARIOS : organiza
```

`destinos` y `tipos_cambio` son catálogos autónomos. `auditoria_eventos` utiliza referencias genéricas como texto para auditar distintas tablas, por lo que esa referencia no constituye una clave foránea SQL.

## Restricciones y decisiones

- `disponibilidad_servicios`: una fila por servicio y fecha; cupos reservados no pueden superar los totales.
- `consultas_disponibilidad`: exige al menos una persona.
- `respuestas_proveedor`: precios y cupos ofrecidos nunca negativos; una consulta puede registrar varias respuestas u ofertas.
- `tipos_cambio`: tasa positiva; no se permite origen y destino idénticos; clave única por fecha y par de monedas.
- `destinos`: evita destinos duplicados con el mismo nombre, región y país.
- `asignaciones_reserva.usuario_responsable`: texto temporal; una futura integración con Django Auth deberá reemplazarlo por una referencia estable a usuarios.
- `documentos_reserva`: almacena **metadatos**, no el archivo binario. El backend deberá validar permisos y rutas de almacenamiento.
- `auditoria_eventos`: almacena el registro de eventos; el backend debe escribirlos. Nunca incluir contraseñas, tokens ni datos sensibles innecesarios.

## Límites deliberados

1. **No cambia la interfaz**. Varias pantallas todavía gestionan datos de demostración con `sessionStorage`. Para guardar en SQLAlchemy se necesitan endpoints/API, validación de formularios y servicios de dominio.
2. **No modifica las columnas originales**. `paquetes_turisticos.destino` sigue siendo un texto; la tabla nueva `destinos` puede alimentar los selectores, pero una clave foránea hacia ese catálogo requiere una migración futura. Lo mismo ocurre con la autenticación de usuarios.
3. **No crea tablas de Django Auth** ni credenciales duplicadas. Esas tablas se gestionarán cuando se active la autenticación real.
4. **No implementa servicios transaccionales de cupos**: la restricción de cupos protege cada fila, pero evitar sobreventa concurrente requiere transacciones y bloqueo/actualización atómica en el backend.
5. **No prueba Docker**: la base SQLite sobre disco sobrevive al reinicio del proceso; para persistir en Docker se necesitará montar un volumen.
6. **No crea migraciones Alembic**: `Base.metadata.create_all()` solo crea tablas inexistentes y no modifica esquemas ya creados. Antes de cambiar columnas o borrar información, crear respaldo y migración formal.

## Comprobación

Desde la raíz de `PROYECTO-MEP`, con `.venv` activado:

```powershell
python -m ruff format src/infraestructura/modelos_operacion.py scripts/inicializar_bd_mep.py tests/test_modelos_operacion.py
python -m ruff check src/infraestructura/modelos_operacion.py scripts/inicializar_bd_mep.py tests/test_modelos_operacion.py
python -m pytest tests/test_modelos_operacion.py -v
python -m pytest -q
python -m scripts.inicializar_bd_mep
```

La ejecución de las pruebas del nuevo módulo debe mostrar **13 pruebas aprobadas**. Junto a las 7 pruebas anteriores, el paquete fue probado localmente con **20 pruebas aprobadas** sobre una reproducción compatible de los tres modelos originales. El resultado definitivo del proyecto completo debe verificarse en la PC del equipo.
