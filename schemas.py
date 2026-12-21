from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, Field

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=4, max_length=100)

class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=100)

class AdminCreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=100)
    role: Literal["admin", "user"] = "user"

class UserResponse(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class ClienteCreate(BaseModel):
    nombre_cliente: str = Field(..., min_length=2, max_length=100)
    antiguedad_meses: float = Field(..., ge=0, le=240)
    tickets_soporte: float = Field(..., ge=0, le=100)
    uso_mensual_hrs: float = Field(..., ge=0, le=500)
    pago_mensual: float = Field(..., ge=0, le=50000)
    estado: Literal["Fiel", "En duda", "Riesgo de baja"]

class ClienteUpdate(BaseModel):
    nombre_cliente: Optional[str] = Field(None, min_length=2, max_length=100)
    antiguedad_meses: Optional[float] = Field(None, ge=0, le=240)
    tickets_soporte: Optional[float] = Field(None, ge=0, le=100)
    uso_mensual_hrs: Optional[float] = Field(None, ge=0, le=500)
    pago_mensual: Optional[float] = Field(None, ge=0, le=50000)
    estado: Optional[Literal["Fiel", "En duda", "Riesgo de baja"]] = None

class ClienteResponse(BaseModel):
    id: int
    nombre_cliente: str
    antiguedad_meses: float
    tickets_soporte: float
    uso_mensual_hrs: float
    pago_mensual: float
    estado: str
    created_at: datetime

    class Config:
        from_attributes = True

class ChurnRequest(BaseModel):
    antiguedad_meses: float = Field(..., ge=0, le=240)
    tickets_soporte: float = Field(..., ge=0, le=100)
    uso_mensual_hrs: float = Field(..., ge=0, le=500)
    pago_mensual: float = Field(..., ge=0, le=50000)
    k: int = Field(3, ge=1, le=15)
    metrica: Literal["euclidiana", "manhattan"] = "euclidiana"

class VecinoDetalle(BaseModel):
    id: int
    nombre_cliente: str
    antiguedad_meses: float
    tickets_soporte: float
    uso_mensual_hrs: float
    pago_mensual: float
    estado: str
    distancia: float

class ChurnResponse(BaseModel):
    analisis_id: int
    prediccion: str
    confianza: float
    recomendacion: str
    k: int
    metrica: str
    vecinos: List[VecinoDetalle]

class AnalisisResponse(BaseModel):
    id: int
    user_id: int
    username: str
    antiguedad_meses: float
    tickets_soporte: float
    uso_mensual_hrs: float
    pago_mensual: float
    k: int
    metrica: str
    prediccion: str
    confianza: float
    created_at: datetime
