"""Exportación PROGRAMADA de las vistas del tablero a CSV para Power BI (estrategia elegida).

Solo exporta vistas agregadas/anonimizadas (vw_dash_*, vw_kpi_*, vw_dim_categoria): ningún nombre,
correo, teléfono, código ni ID. Pensado para ejecutarse 1 vez al día (cron/Render Cron Job/Programador
de tareas de Windows) fuera de horas pico; Power BI programa su actualización después.
CSV: UTF-8 con BOM, separador coma, punto decimal, fechas ISO (AAAA-MM-DD).
Uso: python scripts/exportar_powerbi.py --salida ../../out/datos_powerbi
"""
import argparse
import csv
import json
import pathlib
import sys
import time
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from sqlalchemy import text  # noqa: E402

from app.db.session import motor  # noqa: E402

VISTAS = ["vw_dash_prestamos", "vw_dash_solicitudes", "vw_dash_sanciones", "vw_kpi_mensual", "vw_dim_categoria"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="datos_powerbi")
    a = ap.parse_args()
    out = pathlib.Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    ficha = {"generado": datetime.now().isoformat(timespec="seconds"), "origen": "PostgreSQL (vistas anonimizadas)",
             "archivos": []}
    with motor.connect() as c:
        for v in VISTAS:
            t0 = time.perf_counter()
            r = c.execute(text(f"SELECT * FROM {v}"))
            cols = list(r.keys())
            filas = r.fetchall()
            ruta = out / f"{v}.csv"
            with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(cols)
                for fila in filas:
                    w.writerow(["true" if x is True else "false" if x is False else "" if x is None else x for x in fila])
            ficha["archivos"].append({"archivo": ruta.name, "vista": v, "filas": len(filas), "columnas": cols,
                                      "kb": round(ruta.stat().st_size / 1024, 1),
                                      "ms": round((time.perf_counter() - t0) * 1000, 1)})
            print(f"{ruta.name}: {len(filas)} filas, {ruta.stat().st_size / 1024:.1f} KB")
    (out / "ficha_exportacion.json").write_text(json.dumps(ficha, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
