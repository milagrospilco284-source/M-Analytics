import json
from collections import Counter
from contextlib import asynccontextmanager
from typing import List

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database import Base, engine, get_db, SessionLocal
from models import Usuario, ClienteHistorico, AnalisisChurn
from schemas import (
    LoginRequest,
    RegisterRequest,
    AdminCreateUserRequest,
    UserResponse,
    TokenResponse,
    ClienteCreate,
    ClienteUpdate,
    ClienteResponse,
    ChurnRequest,
    ChurnResponse,
    AnalisisResponse,
)
from auth import hash_password, verify_password, create_access_token, get_current_user, require_admin
from knn import predecir_churn_knn


def seed_database():
    db = SessionLocal()
    try:
        if not db.query(Usuario).filter(Usuario.username == "admin").first():
            db.add(Usuario(
                username="admin",
                full_name="Gerente de Retención",
                password_hash=hash_password("Admin2026!"),
                role="admin",
            ))
        if not db.query(Usuario).filter(Usuario.username == "ejecutivo").first():
            db.add(Usuario(
                username="ejecutivo",
                full_name="Ejecutivo de Cuenta",
                password_hash=hash_password("User2026!"),
                role="user",
            ))
        if db.query(ClienteHistorico).count() == 0:
            muestras = [
                ("TechNova SAC", 36, 1, 95, 450, "Fiel"),
                ("Grupo Andino", 28, 0, 82, 380, "Fiel"),
                ("Soluciones Sur", 24, 1, 78, 320, "Fiel"),
                ("Inversiones El Sol", 14, 3, 45, 220, "En duda"),
                ("Comercial Lima", 12, 4, 38, 190, "En duda"),
                ("AgroDatos Perú", 10, 3, 42, 210, "En duda"),
                ("Logística Express", 3, 9, 10, 120, "Riesgo de baja"),
                ("Retail Norte", 4, 8, 12, 150, "Riesgo de baja"),
                ("Servicios Alfa", 2, 11, 6, 95, "Riesgo de baja"),
            ]
            for nombre, ant, tkt, uso, pag, est in muestras:
                db.add(ClienteHistorico(
                    nombre_cliente=nombre,
                    antiguedad_meses=ant,
                    tickets_soporte=tkt,
                    uso_mensual_hrs=uso,
                    pago_mensual=pag,
                    estado=est,
                ))
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_database()
    yield


app = FastAPI(
    title="M-Analytics — Predicción de Fuga de Clientes",
    description="API REST con FastAPI, algoritmo KNN y control estricto de roles (Administrador / Ejecutivo).",
    version="1.0.0",
    lifespan=lifespan,
)

# ==================== AUTENTICACIÓN ====================

@app.post("/login", response_model=TokenResponse, tags=["Autenticación"])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(Usuario).filter(Usuario.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos.",
        )
    token = create_access_token(user.id, user.username, user.role)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@app.post("/register", response_model=UserResponse, status_code=201, tags=["Autenticación"])
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(Usuario).filter(Usuario.username == payload.username).first():
        raise HTTPException(status_code=400, detail="Ese nombre de usuario ya existe.")
    user = Usuario(
        username=payload.username,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.get("/me", response_model=UserResponse, tags=["Autenticación"])
def get_me(current_user: Usuario = Depends(get_current_user)):
    return current_user


# ==================== CLIENTES HISTÓRICOS (Lectura: ambos | Escritura: SOLO ADMIN) ====================

@app.get("/clientes", response_model=List[ClienteResponse], tags=["Clientes Históricos"])
def listar_clientes(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
):
    return db.query(ClienteHistorico).order_by(ClienteHistorico.id.asc()).all()


@app.post("/clientes", response_model=ClienteResponse, status_code=201, tags=["Clientes Históricos (Solo Admin)"])
def crear_cliente(
    payload: ClienteCreate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    c = ClienteHistorico(**payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@app.put("/clientes/{cliente_id}", response_model=ClienteResponse, tags=["Clientes Históricos (Solo Admin)"])
def actualizar_cliente(
    cliente_id: int,
    payload: ClienteUpdate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    c = db.query(ClienteHistorico).filter(ClienteHistorico.id == cliente_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    for campo, valor in payload.model_dump(exclude_unset=True).items():
        setattr(c, campo, valor)
    db.commit()
    db.refresh(c)
    return c


@app.delete("/clientes/{cliente_id}", tags=["Clientes Históricos (Solo Admin)"])
def eliminar_cliente(
    cliente_id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    c = db.query(ClienteHistorico).filter(ClienteHistorico.id == cliente_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    db.delete(c)
    db.commit()
    return {"mensaje": "Cliente eliminado correctamente.", "id": cliente_id}


# ==================== PREDICCIÓN DE CHURN (KNN) ====================

@app.post("/churn/predecir", response_model=ChurnResponse, tags=["Predicción Churn (KNN)"])
def predecir_churn(
    payload: ChurnRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
):
    clientes = db.query(ClienteHistorico).all()
    try:
        resultado = predecir_churn_knn(
            clientes=clientes,
            antiguedad_meses=payload.antiguedad_meses,
            tickets_soporte=payload.tickets_soporte,
            uso_mensual_hrs=payload.uso_mensual_hrs,
            pago_mensual=payload.pago_mensual,
            k=payload.k,
            metrica=payload.metrica,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    registro = AnalisisChurn(
        user_id=current_user.id,
        antiguedad_meses=payload.antiguedad_meses,
        tickets_soporte=payload.tickets_soporte,
        uso_mensual_hrs=payload.uso_mensual_hrs,
        pago_mensual=payload.pago_mensual,
        k=resultado["k"],
        metrica=resultado["metrica"],
        prediccion=resultado["prediccion"],
        confianza=resultado["confianza"],
        vecinos_json=json.dumps(resultado["vecinos"]),
    )
    db.add(registro)
    db.commit()
    db.refresh(registro)

    return ChurnResponse(analisis_id=registro.id, **resultado)


@app.get("/analisis", response_model=List[AnalisisResponse], tags=["Historial"])
def listar_analisis(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
):
    query = db.query(AnalisisChurn).join(Usuario)
    if current_user.role != "admin":
        query = query.filter(AnalisisChurn.user_id == current_user.id)
    registros = query.order_by(AnalisisChurn.id.desc()).all()
    return [
        AnalisisResponse(
            id=r.id,
            user_id=r.user_id,
            username=r.usuario.username,
            antiguedad_meses=r.antiguedad_meses,
            tickets_soporte=r.tickets_soporte,
            uso_mensual_hrs=r.uso_mensual_hrs,
            pago_mensual=r.pago_mensual,
            k=r.k,
            metrica=r.metrica,
            prediccion=r.prediccion,
            confianza=r.confianza,
            created_at=r.created_at,
        )
        for r in registros
    ]


@app.delete("/analisis/{analisis_id}", tags=["Historial"])
def eliminar_analisis(
    analisis_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
):
    reg = db.query(AnalisisChurn).filter(AnalisisChurn.id == analisis_id).first()
    if not reg:
        raise HTTPException(status_code=404, detail="Análisis no encontrado.")
    if current_user.role != "admin" and reg.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puedes eliminar el análisis de otro ejecutivo.",
        )
    db.delete(reg)
    db.commit()
    return {"mensaje": "Análisis eliminado.", "id": analisis_id}


# ==================== ADMINISTRACIÓN (SOLO ADMIN) ====================

@app.get("/admin/stats", tags=["Administración (Solo Admin)"])
def obtener_estadisticas(
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    clientes = db.query(ClienteHistorico).all()
    analisis = db.query(AnalisisChurn).all()
    usuarios_count = db.query(Usuario).count()

    dist_clientes = dict(Counter(c.estado for c in clientes))
    dist_predicciones = dict(Counter(a.prediccion for a in analisis))
    pago_promedio = round(sum(c.pago_mensual for c in clientes) / len(clientes), 2) if clientes else 0

    return {
        "total_usuarios": usuarios_count,
        "total_clientes_base": len(clientes),
        "total_analisis": len(analisis),
        "pago_promedio": pago_promedio,
        "distribucion_clientes": dist_clientes,
        "distribucion_predicciones": dist_predicciones,
    }


@app.get("/usuarios", response_model=List[UserResponse], tags=["Administración (Solo Admin)"])
def listar_usuarios(
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    return db.query(Usuario).order_by(Usuario.id.asc()).all()


@app.post("/usuarios", response_model=UserResponse, status_code=201, tags=["Administración (Solo Admin)"])
def crear_usuario_admin(
    payload: AdminCreateUserRequest,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    if db.query(Usuario).filter(Usuario.username == payload.username).first():
        raise HTTPException(status_code=400, detail="Ese nombre de usuario ya existe.")
    user = Usuario(
        username=payload.username,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.delete("/usuarios/{user_id}", tags=["Administración (Solo Admin)"])
def eliminar_usuario(
    user_id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="No puedes eliminarte a ti mismo.")
    user = db.query(Usuario).filter(Usuario.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    db.delete(user)
    db.commit()
    return {"mensaje": "Usuario eliminado.", "id": user_id}


# ==================== FRONTEND ESTÁTICO ====================

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", include_in_schema=False)
def serve_index():
    return FileResponse("static/index.html")
