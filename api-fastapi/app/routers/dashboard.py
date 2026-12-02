"""Módulo TABLERO (respaldo del dashboard de Power BI): 4 KPIs, 6 gráficos y 2 filtros.

Lee SOLO las vistas agregadas/anonimizadas (vw_dash_*), las mismas que se exportan a Power BI,
por lo que ambos tableros muestran las mismas cifras. Acceso: módulo 'tablero' en moduloxrol
(admin y coordinador). El estudiante no tiene el módulo y recibe 403.
"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import models as m
from app.core.security import requiere_permiso
from app.db.session import obtener_bd

router = APIRouter(prefix="/dashboard", tags=["Tablero (ABET RA1)"])

FILTRO = "fecha BETWEEN :desde AND :hasta AND (CAST(:categoria AS TEXT) IS NULL OR categoria = :categoria)"

KPIS = [
    {"clave": "prestamos", "nombre": "Préstamos realizados", "unidad": "",
     "formula": "COUNT(préstamos con fecha_prestamo en el periodo)"},
    {"clave": "tasa_a_tiempo", "nombre": "Devolución a tiempo", "unidad": "%",
     "formula": "devueltos a tiempo / devueltos × 100"},
    {"clave": "duracion_media", "nombre": "Duración media del préstamo", "unidad": "días",
     "formula": "AVG(fecha_devolucion − fecha_prestamo) de los devueltos"},
    {"clave": "tasa_conversion", "nombre": "Conversión solicitud → préstamo", "unidad": "%",
     "formula": "solicitudes con préstamo / solicitudes × 100"},
]

GRAFICOS = [
    ("por_mes", "barras", "Préstamos por mes", "¿En qué meses se concentra la demanda para planear inventario y personal?",
     "SELECT to_char(mes,'YYYY-MM') etiqueta, COUNT(*) valor FROM vw_dash_prestamos WHERE {f} GROUP BY mes ORDER BY mes"),
    ("por_categoria", "barras", "Préstamos por categoría", "¿Qué categorías de objetos se piden más y conviene promover o ampliar?",
     "SELECT categoria etiqueta, COUNT(*) valor FROM vw_dash_prestamos WHERE {f} GROUP BY categoria ORDER BY valor DESC"),
    ("por_estado", "circular", "Estado de los préstamos", "¿Qué proporción se devuelve a tiempo, con retraso o sigue vencida?",
     "SELECT estado_prestamo etiqueta, COUNT(*) valor FROM vw_dash_prestamos WHERE {f} GROUP BY 1 ORDER BY valor DESC"),
    ("por_facultad", "barras", "Préstamos por facultad del solicitante", "¿Qué facultades usan más el servicio para focalizar campañas?",
     "SELECT facultad etiqueta, COUNT(*) valor FROM vw_dash_prestamos WHERE {f} GROUP BY 1 ORDER BY valor DESC"),
    ("solicitudes_estado", "circular", "Solicitudes por estado", "¿Cuántas solicitudes se rechazan o cancelan (demanda no atendida)?",
     "SELECT estado_solicitud etiqueta, COUNT(*) valor FROM vw_dash_solicitudes WHERE {f} GROUP BY 1 ORDER BY valor DESC"),
    ("sanciones_motivo", "barras", "Sanciones por motivo", "¿Cuál es la principal causa de sanción para definir políticas preventivas?",
     "SELECT motivo etiqueta, COUNT(*) valor FROM vw_dash_sanciones WHERE {f} GROUP BY 1 ORDER BY valor DESC"),
]

SQL_KPI = f"""
SELECT (SELECT COUNT(*) FROM vw_dash_prestamos WHERE {FILTRO}) AS prestamos,
       (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE devuelto_a_tiempo) / NULLIF(COUNT(*) FILTER (WHERE devuelto), 0), 2)
          FROM vw_dash_prestamos WHERE {FILTRO}) AS tasa_a_tiempo,
       (SELECT ROUND(AVG(dias_duracion), 2) FROM vw_dash_prestamos WHERE {FILTRO} AND devuelto) AS duracion_media,
       (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE genero_prestamo) / NULLIF(COUNT(*), 0), 2)
          FROM vw_dash_solicitudes WHERE {FILTRO}) AS tasa_conversion
"""


def _params(desde, hasta, categoria):
    if desde > hasta:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "desde no puede ser posterior a hasta")
    return {"desde": desde, "hasta": hasta, "categoria": (categoria or "").strip() or None}


@router.get("/filtros", summary="Opciones de los 2 filtros: rango de fechas disponible y categorías")
def filtros(bd: Session = Depends(obtener_bd), _: m.Usuario = Depends(requiere_permiso("tablero", "leer"))):
    r = bd.execute(text("SELECT MIN(fecha), MAX(fecha) FROM vw_dash_prestamos")).one()
    cats = bd.scalars(text("SELECT categoria FROM vw_dim_categoria ORDER BY 1")).all()
    return {"fecha_min": r[0], "fecha_max": r[1], "categorias": cats}


@router.get("/datos", summary="KPIs y series de los 6 gráficos con los filtros aplicados")
def datos(desde: date = Query(date(2025, 1, 1)), hasta: date = Query(date(2026, 12, 31)),
          categoria: Optional[str] = Query(None, max_length=60),
          bd: Session = Depends(obtener_bd), _: m.Usuario = Depends(requiere_permiso("tablero", "leer"))):
    p = _params(desde, hasta, categoria)
    k = bd.execute(text(SQL_KPI), p).mappings().one()
    kpis = [{**d, "valor": float(k[d["clave"]]) if k[d["clave"]] is not None else None} for d in KPIS]
    graficos = []
    for clave, tipo, titulo, pregunta, sql in GRAFICOS:
        filas = bd.execute(text(sql.format(f=FILTRO)), p).all()
        graficos.append({"clave": clave, "tipo": tipo, "titulo": titulo, "pregunta": pregunta,
                         "datos": [{"etiqueta": e, "valor": int(v)} for e, v in filas]})
    return {"filtros": {"desde": desde, "hasta": hasta, "categoria": p["categoria"]}, "kpis": kpis, "graficos": graficos,
            "fuente": "Vistas vw_dash_prestamos, vw_dash_solicitudes y vw_dash_sanciones (datos agregados, sin datos personales)"}
