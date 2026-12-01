"""Nueve tablas operativas adicionales para Magic Experiences Perú.

Reutiliza Base y los modelos ORM existentes. No sustituye ni altera
las 16 tablas ya creadas en la ampliación inicial.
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

import src.infraestructura.modelos_reservas  # noqa: F401
from src.infraestructura.modelos import Base


class Destino(Base):
    __tablename__ = "destinos"
    __table_args__ = (
        UniqueConstraint("nombre", "region", "pais", name="uq_destino_lugar"),
    )

    id_destino: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(120), nullable=False)
    pais: Mapped[str] = mapped_column(String(80), nullable=False, default="Perú")
    descripcion: Mapped[str | None] = mapped_column(Text)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class ContactoProveedor(Base):
    __tablename__ = "contactos_proveedor"

    id_contacto: Mapped[int] = mapped_column(Integer, primary_key=True)
    proveedor_id: Mapped[str] = mapped_column(
        ForeignKey("proveedores.id_proveedor", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    cargo: Mapped[str | None] = mapped_column(String(100))
    telefono: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(150))
    principal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    proveedor = relationship("Proveedor")


class ConsultaDisponibilidad(Base):
    __tablename__ = "consultas_disponibilidad"
    __table_args__ = (
        CheckConstraint("cantidad_personas >= 1", name="ck_consulta_personas"),
    )

    id_consulta: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(
        ForeignKey("solicitudes_reserva.id_solicitud", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    proveedor_id: Mapped[str] = mapped_column(
        ForeignKey("proveedores.id_proveedor", ondelete="RESTRICT"),
        nullable=False,
    )
    servicio_id: Mapped[int] = mapped_column(
        ForeignKey("servicios.id_servicio", ondelete="RESTRICT"),
        nullable=False,
    )
    fecha_servicio: Mapped[date] = mapped_column(Date, nullable=False)
    cantidad_personas: Mapped[int] = mapped_column(Integer, nullable=False)
    estado: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pendiente", index=True
    )
    canal: Mapped[str] = mapped_column(String(30), nullable=False, default="manual")
    fecha_consulta: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    observaciones: Mapped[str | None] = mapped_column(Text)

    solicitud = relationship("SolicitudReserva")
    proveedor = relationship("Proveedor")
    servicio = relationship("Servicio")
    respuestas: Mapped[list["RespuestaProveedor"]] = relationship(
        back_populates="consulta", cascade="all, delete-orphan"
    )


class RespuestaProveedor(Base):
    __tablename__ = "respuestas_proveedor"
    __table_args__ = (
        CheckConstraint(
            "precio_ofertado IS NULL OR precio_ofertado >= 0",
            name="ck_respuesta_precio",
        ),
        CheckConstraint(
            "cupos_ofrecidos IS NULL OR cupos_ofrecidos >= 0",
            name="ck_respuesta_cupos",
        ),
    )

    id_respuesta: Mapped[int] = mapped_column(Integer, primary_key=True)
    consulta_id: Mapped[int] = mapped_column(
        ForeignKey("consultas_disponibilidad.id_consulta", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    disponible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    precio_ofertado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    moneda: Mapped[str | None] = mapped_column(String(3))
    cupos_ofrecidos: Mapped[int | None] = mapped_column(Integer)
    condiciones: Mapped[str | None] = mapped_column(Text)
    fecha_vigencia: Mapped[date | None] = mapped_column(Date)
    fecha_respuesta: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    consulta: Mapped[ConsultaDisponibilidad] = relationship(back_populates="respuestas")


class DisponibilidadServicio(Base):
    __tablename__ = "disponibilidad_servicios"
    __table_args__ = (
        UniqueConstraint(
            "servicio_id", "fecha", name="uq_disponibilidad_servicio_fecha"
        ),
        CheckConstraint("cupos_totales >= 0", name="ck_disp_total"),
        CheckConstraint("cupos_reservados >= 0", name="ck_disp_reservados"),
        CheckConstraint("cupos_reservados <= cupos_totales", name="ck_disp_cupos"),
    )

    id_disponibilidad: Mapped[int] = mapped_column(Integer, primary_key=True)
    servicio_id: Mapped[int] = mapped_column(
        ForeignKey("servicios.id_servicio", ondelete="RESTRICT"),
        nullable=False,
    )
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    cupos_totales: Mapped[int] = mapped_column(Integer, nullable=False)
    cupos_reservados: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    observaciones: Mapped[str | None] = mapped_column(Text)

    servicio = relationship("Servicio")


class AsignacionReserva(Base):
    __tablename__ = "asignaciones_reserva"

    id_asignacion: Mapped[int] = mapped_column(Integer, primary_key=True)
    reserva_id: Mapped[int] = mapped_column(
        ForeignKey("reservas.id_reserva", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Hasta integrar Django Auth, guardamos el identificador funcional.
    usuario_responsable: Mapped[str] = mapped_column(String(150), nullable=False)
    rol: Mapped[str] = mapped_column(String(40), nullable=False, default="reservista")
    fecha_asignacion: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    fecha_finalizacion: Mapped[datetime | None] = mapped_column(DateTime)
    observaciones: Mapped[str | None] = mapped_column(Text)

    reserva = relationship("Reserva")


class TipoCambio(Base):
    __tablename__ = "tipos_cambio"
    __table_args__ = (
        UniqueConstraint(
            "moneda_origen",
            "moneda_destino",
            "fecha",
            name="uq_tipo_cambio_fecha",
        ),
        CheckConstraint("tasa > 0", name="ck_tipo_cambio_tasa"),
        CheckConstraint("moneda_origen <> moneda_destino", name="ck_moneda_diferente"),
    )

    id_tipo_cambio: Mapped[int] = mapped_column(Integer, primary_key=True)
    moneda_origen: Mapped[str] = mapped_column(String(3), nullable=False)
    moneda_destino: Mapped[str] = mapped_column(String(3), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    tasa: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    fuente: Mapped[str | None] = mapped_column(String(150))


class DocumentoReserva(Base):
    __tablename__ = "documentos_reserva"

    id_documento: Mapped[int] = mapped_column(Integer, primary_key=True)
    reserva_id: Mapped[int] = mapped_column(
        ForeignKey("reservas.id_reserva", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    tipo_documento: Mapped[str] = mapped_column(String(40), nullable=False)
    nombre_archivo: Mapped[str] = mapped_column(String(255), nullable=False)
    ruta_archivo: Mapped[str] = mapped_column(String(500), nullable=False)
    fecha_emision: Mapped[date | None] = mapped_column(Date)
    fecha_registro: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    observaciones: Mapped[str | None] = mapped_column(Text)

    reserva = relationship("Reserva")


class AuditoriaEvento(Base):
    __tablename__ = "auditoria_eventos"

    id_evento: Mapped[int] = mapped_column(Integer, primary_key=True)
    entidad: Mapped[str] = mapped_column(String(80), nullable=False)
    entidad_id: Mapped[str] = mapped_column(String(80), nullable=False)
    accion: Mapped[str] = mapped_column(String(30), nullable=False)
    usuario_actor: Mapped[str] = mapped_column(String(150), nullable=False)
    fecha_evento: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    detalle: Mapped[str | None] = mapped_column(Text)
