"""Ampliación del modelo SQLAlchemy para reservas turísticas de Magic Experiences Perú.

No modifica Proveedor, Servicio ni Tarifa; reutiliza su Base declarativa.
Importar este módulo antes de Base.metadata.create_all para registrar las tablas.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infraestructura.modelos import Base


class Cliente(Base):
    __tablename__ = "clientes"
    __table_args__ = (
        UniqueConstraint(
            "tipo_documento",
            "numero_documento",
            name="uq_cliente_documento",
        ),
    )

    id_cliente: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    tipo_documento: Mapped[str | None] = mapped_column(String(15))
    numero_documento: Mapped[str | None] = mapped_column(String(25))
    whatsapp: Mapped[str | None] = mapped_column(String(30), index=True)
    email: Mapped[str | None] = mapped_column(String(150))
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fecha_registro: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    solicitudes: Mapped[list["SolicitudReserva"]] = relationship(
        back_populates="cliente"
    )
    personalizaciones: Mapped[list["PersonalizacionPaquete"]] = relationship(
        back_populates="cliente"
    )


class PaqueteTuristico(Base):
    __tablename__ = "paquetes_turisticos"
    __table_args__ = (
        CheckConstraint("duracion_dias >= 1", name="ck_paquete_duracion"),
        CheckConstraint("cantidad_pasajeros >= 1", name="ck_paquete_pasajeros"),
        CheckConstraint(
            "costo_objetivo IS NULL OR costo_objetivo >= 0", name="ck_paquete_costo"
        ),
    )

    id_paquete: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    destino: Mapped[str] = mapped_column(String(100), nullable=False)
    duracion_dias: Mapped[int] = mapped_column(Integer, nullable=False)
    cantidad_pasajeros: Mapped[int] = mapped_column(Integer, nullable=False)
    costo_objetivo: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    moneda: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    tipo: Mapped[str] = mapped_column(String(30), nullable=False, default="nuevo")
    estado: Mapped[str] = mapped_column(
        String(30), nullable=False, default="en_preparacion", index=True
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    fecha_actualizacion: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )

    servicios: Mapped[list["PaqueteServicio"]] = relationship(
        back_populates="paquete", cascade="all, delete-orphan"
    )
    itinerarios: Mapped[list["Itinerario"]] = relationship(back_populates="paquete")


class PersonalizacionPaquete(Base):
    __tablename__ = "personalizaciones_paquete"

    id_personalizacion: Mapped[int] = mapped_column(Integer, primary_key=True)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id_cliente", ondelete="RESTRICT"), nullable=False
    )
    paquete_origen_id: Mapped[int] = mapped_column(
        ForeignKey("paquetes_turisticos.id_paquete", ondelete="RESTRICT"),
        nullable=False,
    )
    paquete_resultante_id: Mapped[int | None] = mapped_column(
        ForeignKey("paquetes_turisticos.id_paquete", ondelete="SET NULL")
    )
    cambio_solicitado: Mapped[str] = mapped_column(Text, nullable=False)
    whatsapp_contacto: Mapped[str] = mapped_column(String(30), nullable=False)
    fecha_registro: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    cliente: Mapped[Cliente] = relationship(back_populates="personalizaciones")
    paquete_origen: Mapped[PaqueteTuristico] = relationship(
        foreign_keys=[paquete_origen_id]
    )
    paquete_resultante: Mapped[PaqueteTuristico | None] = relationship(
        foreign_keys=[paquete_resultante_id]
    )


class PaqueteServicio(Base):
    __tablename__ = "paquete_servicios"
    __table_args__ = (
        CheckConstraint("cantidad >= 1", name="ck_paquete_servicio_cantidad"),
        CheckConstraint(
            "precio_estimado IS NULL OR precio_estimado >= 0",
            name="ck_paquete_servicio_precio",
        ),
    )

    id_paquete_servicio: Mapped[int] = mapped_column(Integer, primary_key=True)
    paquete_id: Mapped[int] = mapped_column(
        ForeignKey("paquetes_turisticos.id_paquete", ondelete="CASCADE"), nullable=False
    )
    servicio_id: Mapped[int] = mapped_column(
        ForeignKey("servicios.id_servicio", ondelete="RESTRICT"), nullable=False
    )
    tarifa_id: Mapped[int | None] = mapped_column(
        ForeignKey("tarifas.id_tarifa", ondelete="RESTRICT")
    )
    cantidad: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    precio_estimado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    observaciones: Mapped[str | None] = mapped_column(Text)

    paquete: Mapped[PaqueteTuristico] = relationship(back_populates="servicios")


class SolicitudReserva(Base):
    __tablename__ = "solicitudes_reserva"
    __table_args__ = (
        CheckConstraint("numero_pasajeros >= 1", name="ck_solicitud_pasajeros"),
        CheckConstraint(
            "presupuesto IS NULL OR presupuesto >= 0", name="ck_solicitud_presupuesto"
        ),
        CheckConstraint(
            "fecha_fin IS NULL OR fecha_inicio IS NULL OR fecha_fin >= fecha_inicio",
            name="ck_solicitud_fechas",
        ),
    )

    id_solicitud: Mapped[int] = mapped_column(Integer, primary_key=True)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id_cliente", ondelete="RESTRICT"), nullable=False
    )
    paquete_id: Mapped[int | None] = mapped_column(
        ForeignKey("paquetes_turisticos.id_paquete", ondelete="SET NULL")
    )
    destino: Mapped[str] = mapped_column(String(100), nullable=False)
    fecha_inicio: Mapped[date | None] = mapped_column(Date)
    fecha_fin: Mapped[date | None] = mapped_column(Date)
    numero_pasajeros: Mapped[int] = mapped_column(Integer, nullable=False)
    presupuesto: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    moneda: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    estado: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pendiente", index=True
    )
    observaciones: Mapped[str | None] = mapped_column(Text)
    fecha_registro: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    cliente: Mapped[Cliente] = relationship(back_populates="solicitudes")
    pasajeros: Mapped[list["Pasajero"]] = relationship(
        back_populates="solicitud", cascade="all, delete-orphan"
    )
    cotizaciones: Mapped[list["Cotizacion"]] = relationship(back_populates="solicitud")


class Pasajero(Base):
    __tablename__ = "pasajeros"

    id_pasajero: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(
        ForeignKey("solicitudes_reserva.id_solicitud", ondelete="CASCADE"),
        nullable=False,
    )
    nombre_completo: Mapped[str] = mapped_column(String(150), nullable=False)
    tipo_documento: Mapped[str | None] = mapped_column(String(15))
    numero_documento: Mapped[str | None] = mapped_column(String(25))
    fecha_nacimiento: Mapped[date | None] = mapped_column(Date)

    solicitud: Mapped[SolicitudReserva] = relationship(back_populates="pasajeros")


class Cotizacion(Base):
    __tablename__ = "cotizaciones"
    __table_args__ = (CheckConstraint("monto_total >= 0", name="ck_cotizacion_monto"),)

    id_cotizacion: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(
        ForeignKey("solicitudes_reserva.id_solicitud", ondelete="RESTRICT"),
        nullable=False,
    )
    numero: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    estado: Mapped[str] = mapped_column(String(30), nullable=False, default="borrador")
    moneda: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    monto_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    fecha_emision: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    fecha_vencimiento: Mapped[date | None] = mapped_column(Date)
    notas: Mapped[str | None] = mapped_column(Text)

    solicitud: Mapped[SolicitudReserva] = relationship(back_populates="cotizaciones")
    detalles: Mapped[list["DetalleCotizacion"]] = relationship(
        back_populates="cotizacion", cascade="all, delete-orphan"
    )


class DetalleCotizacion(Base):
    __tablename__ = "detalle_cotizacion"
    __table_args__ = (
        CheckConstraint("cantidad >= 1", name="ck_detalle_cotizacion_cantidad"),
        CheckConstraint("precio_unitario >= 0", name="ck_detalle_cotizacion_precio"),
        CheckConstraint("subtotal >= 0", name="ck_detalle_cotizacion_subtotal"),
    )

    id_detalle: Mapped[int] = mapped_column(Integer, primary_key=True)
    cotizacion_id: Mapped[int] = mapped_column(
        ForeignKey("cotizaciones.id_cotizacion", ondelete="CASCADE"), nullable=False
    )
    servicio_id: Mapped[int] = mapped_column(
        ForeignKey("servicios.id_servicio", ondelete="RESTRICT"), nullable=False
    )
    tarifa_id: Mapped[int | None] = mapped_column(
        ForeignKey("tarifas.id_tarifa", ondelete="RESTRICT")
    )
    descripcion: Mapped[str] = mapped_column(String(200), nullable=False)
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    cotizacion: Mapped[Cotizacion] = relationship(back_populates="detalles")


class Reserva(Base):
    __tablename__ = "reservas"

    id_reserva: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo_reserva: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    solicitud_id: Mapped[int] = mapped_column(
        ForeignKey("solicitudes_reserva.id_solicitud", ondelete="RESTRICT"),
        nullable=False,
    )
    cotizacion_id: Mapped[int | None] = mapped_column(
        ForeignKey("cotizaciones.id_cotizacion", ondelete="RESTRICT")
    )
    estado: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pendiente", index=True
    )
    fecha_reserva: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    codigo_confirmacion_proveedor: Mapped[str | None] = mapped_column(String(100))
    observaciones: Mapped[str | None] = mapped_column(Text)

    detalles: Mapped[list["DetalleReserva"]] = relationship(
        back_populates="reserva", cascade="all, delete-orphan"
    )
    historial: Mapped[list["HistorialEstado"]] = relationship(
        back_populates="reserva", cascade="all, delete-orphan"
    )


class DetalleReserva(Base):
    __tablename__ = "detalle_reserva"
    __table_args__ = (
        CheckConstraint("cantidad >= 1", name="ck_detalle_reserva_cantidad"),
        CheckConstraint("precio_acordado >= 0", name="ck_detalle_reserva_precio"),
    )

    id_detalle: Mapped[int] = mapped_column(Integer, primary_key=True)
    reserva_id: Mapped[int] = mapped_column(
        ForeignKey("reservas.id_reserva", ondelete="CASCADE"), nullable=False
    )
    servicio_id: Mapped[int] = mapped_column(
        ForeignKey("servicios.id_servicio", ondelete="RESTRICT"), nullable=False
    )
    tarifa_id: Mapped[int | None] = mapped_column(
        ForeignKey("tarifas.id_tarifa", ondelete="RESTRICT")
    )
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    precio_acordado: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    observaciones: Mapped[str | None] = mapped_column(Text)

    reserva: Mapped[Reserva] = relationship(back_populates="detalles")


class HistorialEstado(Base):
    __tablename__ = "historial_estados"

    id_historial: Mapped[int] = mapped_column(Integer, primary_key=True)
    reserva_id: Mapped[int] = mapped_column(
        ForeignKey("reservas.id_reserva", ondelete="CASCADE"), nullable=False
    )
    estado_anterior: Mapped[str | None] = mapped_column(String(30))
    estado_nuevo: Mapped[str] = mapped_column(String(30), nullable=False)
    responsable: Mapped[str] = mapped_column(String(100), nullable=False)
    observacion: Mapped[str | None] = mapped_column(Text)
    fecha_cambio: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    reserva: Mapped[Reserva] = relationship(back_populates="historial")


class Itinerario(Base):
    __tablename__ = "itinerarios"

    id_itinerario: Mapped[int] = mapped_column(Integer, primary_key=True)
    paquete_id: Mapped[int] = mapped_column(
        ForeignKey("paquetes_turisticos.id_paquete", ondelete="RESTRICT"),
        nullable=False,
    )
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    estado: Mapped[str] = mapped_column(String(30), nullable=False, default="borrador")
    fecha_creacion: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    paquete: Mapped[PaqueteTuristico] = relationship(back_populates="itinerarios")
    actividades: Mapped[list["ActividadItinerario"]] = relationship(
        back_populates="itinerario", cascade="all, delete-orphan"
    )


class ActividadItinerario(Base):
    __tablename__ = "actividades_itinerario"
    __table_args__ = (
        CheckConstraint("dia >= 1", name="ck_actividad_dia"),
        CheckConstraint("orden >= 1", name="ck_actividad_orden"),
        UniqueConstraint("itinerario_id", "dia", "orden", name="uq_actividad_orden"),
    )

    id_actividad: Mapped[int] = mapped_column(Integer, primary_key=True)
    itinerario_id: Mapped[int] = mapped_column(
        ForeignKey("itinerarios.id_itinerario", ondelete="CASCADE"),
        nullable=False,
    )
    dia: Mapped[int] = mapped_column(Integer, nullable=False)
    orden: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    descripcion: Mapped[str] = mapped_column(Text, nullable=False)
    lugar: Mapped[str | None] = mapped_column(String(120))
    hora_inicio: Mapped[str | None] = mapped_column(String(5))

    itinerario: Mapped[Itinerario] = relationship(back_populates="actividades")
