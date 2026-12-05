"""Valida cada KPI por TRES caminos independientes y reporta diferencias:
 (1) API /api/dashboard/datos (vistas), (2) SQL directo sobre las TABLAS base (sin vistas),
 (3) cálculo en Python sobre los CSV exportados para Power BI (lo que verá el .pbix).
Uso: python scripts/validar_kpis.py --api http://127.0.0.1:8000 --csv ../../out/datos_powerbi --salida validacion.csv
"""
import argparse
import csv
import pathlib
import sys

import httpx

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from sqlalchemy import text  # noqa: E402

from app.db.session import motor  # noqa: E402

CASOS = [("Todo el periodo", "2025-01-01", "2026-12-31", None), ("Año 2026", "2026-01-01", "2026-12-31", None),
         ("Sep-Nov 2026", "2026-09-01", "2026-11-30", None), ("Libros 2025-2026", "2025-01-01", "2026-12-31", "Libros"),
         ("Calculadoras 1er sem 2026", "2026-01-01", "2026-06-30", "Calculadoras")]

SQL = """
WITH p AS (
  SELECT p.id_prestamo, p.fecha_prestamo, p.fecha_devolucion_esperada, d.fecha_devolucion
  FROM prestamo p JOIN solicitud_prestamo s ON s.id_solicitud = p.id_solicitud
  JOIN objeto o ON o.id_objeto = s.id_objeto JOIN categoria_objeto c ON c.id_categoria = o.id_categoria
  LEFT JOIN devolucion d ON d.id_prestamo = p.id_prestamo AND d.estado
  WHERE p.estado AND p.fecha_prestamo::date BETWEEN :d AND :h AND (CAST(:c AS TEXT) IS NULL OR c.nombre = :c)),
s AS (
  SELECT s.id_solicitud, EXISTS(SELECT 1 FROM prestamo x WHERE x.id_solicitud = s.id_solicitud AND x.estado) con
  FROM solicitud_prestamo s JOIN objeto o ON o.id_objeto = s.id_objeto
  JOIN categoria_objeto c ON c.id_categoria = o.id_categoria
  WHERE s.estado AND s.fecha_inicio_deseada BETWEEN :d AND :h AND (CAST(:c AS TEXT) IS NULL OR c.nombre = :c))
SELECT (SELECT COUNT(*) FROM p) k1,
       (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE fecha_devolucion::date <= fecha_devolucion_esperada)
               / NULLIF(COUNT(fecha_devolucion), 0), 2) FROM p) k2,
       (SELECT ROUND(AVG(EXTRACT(EPOCH FROM fecha_devolucion - fecha_prestamo) / 86400)::numeric, 2) FROM p) k3,
       (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE con) / NULLIF(COUNT(*), 0), 2) FROM s) k4
"""


def desde_csv(carpeta, d, h, c):
    def leer(n):
        with open(carpeta / n, encoding="utf-8-sig") as f:
            return [r for r in csv.DictReader(f) if d <= r["fecha"] <= h and (c is None or r["categoria"] == c)]
    pr, so = leer("vw_dash_prestamos.csv"), leer("vw_dash_solicitudes.csv")
    dev = [r for r in pr if r["devuelto"] == "true"]
    k2 = round(100 * sum(r["devuelto_a_tiempo"] == "true" for r in dev) / len(dev), 2) if dev else None
    k3 = round(sum(float(r["dias_duracion"]) for r in dev) / len(dev), 2) if dev else None
    k4 = round(100 * sum(r["genero_prestamo"] == "true" for r in so) / len(so), 2) if so else None
    return [len(pr), k2, k3, k4]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--csv", default="datos_powerbi")
    ap.add_argument("--salida", default="validacion_kpis.csv")
    a = ap.parse_args()
    cl = httpx.Client(base_url=a.api, timeout=60)
    tok = cl.post("/api/auth/login-json", json={"correo": "admin@uni.edu.co", "contrasena": "Admin123*"}).json()["access_token"]
    nombres = ["K1 Préstamos realizados", "K2 Devolución a tiempo (%)", "K3 Duración media (días)", "K4 Conversión (%)"]
    filas, ok_total = [], True
    with motor.connect() as c:
        for caso, d, h, cat in CASOS:
            p = {"desde": d, "hasta": h}
            if cat:
                p["categoria"] = cat
            api = [k["valor"] for k in cl.get("/api/dashboard/datos", params=p, headers={"Authorization": f"Bearer {tok}"}).json()["kpis"]]
            r = c.execute(text(SQL), {"d": d, "h": h, "c": cat}).one()
            sql = [float(x) if x is not None else None for x in r]
            csvv = desde_csv(pathlib.Path(a.csv), d, h, cat)
            for i, n in enumerate(nombres):
                vals = [api[i], sql[i], csvv[i]]
                ok = all(v is not None for v in vals) and max(vals) - min(vals) <= 0.011 or all(v is None for v in vals)
                ok_total &= ok
                filas.append({"caso": caso, "desde": d, "hasta": h, "categoria": cat or "Todas", "kpi": n,
                              "api_vistas": api[i], "sql_tablas_base": sql[i], "csv_powerbi": csvv[i],
                              "coinciden": "SÍ" if ok else "NO"})
                print(filas[-1])
    with open(a.salida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print("TODOS COINCIDEN" if ok_total else "HAY DIFERENCIAS")


if __name__ == "__main__":
    main()
