import math
from collections import Counter
from typing import List, Dict, Any
from models import ClienteHistorico

RECOMENDACIONES = {
    "Fiel": "Cliente estable. Mantener comunicación habitual y considerar ofertas de upgrade o programa de referidos.",
    "En duda": "Monitorear de cerca. Enviar encuesta de satisfacción y ofrecer una sesión de acompañamiento.",
    "Riesgo de baja": "Acción inmediata recomendada: contactar al cliente, revisar tickets pendientes y evaluar un incentivo de retención.",
}

def _normalize(clientes: List[ClienteHistorico]):
    ant = [c.antiguedad_meses for c in clientes]
    tkt = [c.tickets_soporte for c in clientes]
    uso = [c.uso_mensual_hrs for c in clientes]
    pag = [c.pago_mensual for c in clientes]
    mins = (min(ant), min(tkt), min(uso), min(pag))
    maxs = (max(ant), max(tkt), max(uso), max(pag))
    return mins, maxs

def _scale(val: float, v_min: float, v_max: float) -> float:
    return (val - v_min) / (v_max - v_min) if v_max > v_min else 0.0

def predecir_churn_knn(
    clientes: List[ClienteHistorico],
    antiguedad_meses: float,
    tickets_soporte: float,
    uso_mensual_hrs: float,
    pago_mensual: float,
    k: int = 3,
    metrica: str = "euclidiana",
) -> Dict[str, Any]:
    if not clientes:
        raise ValueError("La base de clientes históricos está vacía. Un administrador debe cargar registros.")

    k_efectivo = min(k, len(clientes))
    mins, maxs = _normalize(clientes)

    q = (
        _scale(antiguedad_meses, mins[0], maxs[0]),
        _scale(tickets_soporte, mins[1], maxs[1]),
        _scale(uso_mensual_hrs, mins[2], maxs[2]),
        _scale(pago_mensual, mins[3], maxs[3]),
    )

    distancias = []
    for c in clientes:
        p = (
            _scale(c.antiguedad_meses, mins[0], maxs[0]),
            _scale(c.tickets_soporte, mins[1], maxs[1]),
            _scale(c.uso_mensual_hrs, mins[2], maxs[2]),
            _scale(c.pago_mensual, mins[3], maxs[3]),
        )
        if metrica == "manhattan":
            d = sum(abs(a - b) for a, b in zip(q, p))
        else:
            d = math.sqrt(sum((a - b) ** 2 for a, b in zip(q, p)))

        distancias.append({
            "id": c.id,
            "nombre_cliente": c.nombre_cliente,
            "antiguedad_meses": c.antiguedad_meses,
            "tickets_soporte": c.tickets_soporte,
            "uso_mensual_hrs": c.uso_mensual_hrs,
            "pago_mensual": c.pago_mensual,
            "estado": c.estado,
            "distancia": round(d, 4),
        })

    distancias.sort(key=lambda item: item["distancia"])
    vecinos = distancias[:k_efectivo]

    conteo = Counter(v["estado"] for v in vecinos)
    mejor_estado, mejor_votos = max(
        conteo.items(),
        key=lambda item: (
            item[1],
            -min(v["distancia"] for v in vecinos if v["estado"] == item[0]),
        ),
    )
    confianza = round((mejor_votos / k_efectivo) * 100, 2)

    return {
        "prediccion": mejor_estado,
        "confianza": confianza,
        "recomendacion": RECOMENDACIONES.get(mejor_estado, ""),
        "k": k_efectivo,
        "metrica": metrica,
        "vecinos": vecinos,
    }
