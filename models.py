from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from database import Base

class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    full_name = Column(String(100), nullable=False, default="")
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="user")  # 'admin' o 'user' (ejecutivo)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    analisis = relationship("AnalisisChurn", back_populates="usuario", cascade="all, delete-orphan")


class ClienteHistorico(Base):
    __tablename__ = "clientes_historicos"

    id = Column(Integer, primary_key=True, index=True)
    nombre_cliente = Column(String(100), nullable=False)
    antiguedad_meses = Column(Float, nullable=False)
    tickets_soporte = Column(Float, nullable=False)
    uso_mensual_hrs = Column(Float, nullable=False)
    pago_mensual = Column(Float, nullable=False)
    estado = Column(String(50), nullable=False)  # 'Fiel', 'En duda', 'Riesgo de baja'
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AnalisisChurn(Base):
    __tablename__ = "analisis_churn"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    antiguedad_meses = Column(Float, nullable=False)
    tickets_soporte = Column(Float, nullable=False)
    uso_mensual_hrs = Column(Float, nullable=False)
    pago_mensual = Column(Float, nullable=False)
    k = Column(Integer, nullable=False)
    metrica = Column(String(30), nullable=False, default="euclidiana")
    prediccion = Column(String(50), nullable=False)
    confianza = Column(Float, nullable=False)
    vecinos_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    usuario = relationship("Usuario", back_populates="analisis")
