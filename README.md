# M-Analytics — Predicción de Fuga de Clientes (KNN)

Proyecto completo en **FastAPI** con algoritmo **K Vecinos Más Cercanos (KNN)** aplicado a marketing y retención de clientes, con separación estricta de roles (**Administrador / Gerencia** vs. **Ejecutivo**).

## Variables del modelo KNN
- `antiguedad_meses`: Tiempo que lleva el cliente en la empresa
- `tickets_soporte`: Cantidad de reclamos/tickets registrados
- `uso_mensual_hrs`: Nivel de uso mensual del servicio
- `pago_mensual`: Valor de su suscripción ($)

Clases predichas: **`Fiel`**, **`En duda`**, **`Riesgo de baja`** (además devuelve una recomendación de acción).

## Cómo ejecutar
```cmd
copy .env.example .env
"C:\Users\Asus\AppData\Local\Python\pythoncore-3.15-64\python.exe" -m uvicorn main:app --reload
```

## Credenciales
- **Administrador:** `admin` / `Admin2026!`
- **Ejecutivo:** `ejecutivo` / `User2026!`
