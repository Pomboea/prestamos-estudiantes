"""Criterio de aceptación de rendimiento: un documento de exactamente REPORTE_MAX_FILAS (10 000) filas
debe generarse en < 5 s (mediana de 5 repeticiones) y una consulta de 10 039 filas debe rechazarse (413).
Uso: python scripts/medir_criterio_10000.py --api http://127.0.0.1:8000 --salida ../../out/mediciones"""
import argparse, csv, pathlib, statistics, time
import httpx

ap = argparse.ArgumentParser()
ap.add_argument("--api", default="http://127.0.0.1:8000")
ap.add_argument("--salida", default="mediciones")
ap.add_argument("--rep", type=int, default=5)
a = ap.parse_args()
c = httpx.Client(base_url=a.api, timeout=300)
tok = c.post("/api/auth/login-json", json={"correo": "admin@uni.edu.co", "contrasena": "Admin123*"}).json()["access_token"]
h = {"Authorization": f"Bearer {tok}"}
p = {"fecha_desde": "2025-09-06", "fecha_hasta": "2026-11-30"}
n = c.get("/api/reportes/prestamos", params={**p, "tamano": 1}, headers=h).json()["total"]
filas = []
for fmt in ("pdf", "excel"):
    ts, kb = [], 0
    for _ in range(a.rep):
        t = time.perf_counter(); r = c.get(f"/api/reportes/prestamos/{fmt}", params=p, headers=h)
        ts.append(time.perf_counter() - t); kb = len(r.content) / 1024
        assert r.status_code == 200, r.text
    med = statistics.median(ts)
    filas.append({"formato": fmt, "filas": n, "repeticiones": a.rep, "mediana_s": round(med, 3), "max_s": round(max(ts), 3),
                  "tamano_mb": round(kb / 1024, 2), "criterio": "< 5 s", "cumple": "Sí" if med < 5 else "No"})
r = c.get("/api/reportes/prestamos/pdf", params={"fecha_desde": "2025-09-05", "fecha_hasta": "2026-11-30"}, headers=h)
filas.append({"formato": "pdf (rango 2025-09-05..)", "filas": "10039", "repeticiones": 1, "mediana_s": "", "max_s": "",
              "tamano_mb": "", "criterio": "HTTP 413", "cumple": "Sí" if r.status_code == 413 else f"No ({r.status_code})"})
out = pathlib.Path(a.salida); out.mkdir(parents=True, exist_ok=True)
with open(out / "criterio_10000_filas.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)
for x in filas: print(x)
