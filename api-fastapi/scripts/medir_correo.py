"""Compara el envío de reportes por correo síncrono vs asíncrono (BackgroundTasks) contra el SMTP local.
Mide el tiempo de respuesta HTTP percibido por el usuario (mediana de 3).
Uso: python scripts/medir_correo.py --api http://127.0.0.1:8000 --salida ../../out/mediciones"""
import argparse, csv, pathlib, statistics, time
import httpx

ap = argparse.ArgumentParser()
ap.add_argument("--api", default="http://127.0.0.1:8000")
ap.add_argument("--salida", default="mediciones")
a = ap.parse_args()
c = httpx.Client(base_url=a.api, timeout=300)
tok = c.post("/api/auth/login-json", json={"correo": "admin@uni.edu.co", "contrasena": "Admin123*"}).json()["access_token"]
h = {"Authorization": f"Bearer {tok}"}
casos = [("1 semana", "2026-11-24", "2026-11-30"), ("1 mes", "2026-11-01", "2026-11-30"),
         ("10 000 filas", "2025-09-06", "2026-11-30")]
filas = []
for nombre, d, hst in casos:
    for fmt in ("pdf", "excel"):
        for asincrono in (False, True):
            ts = []
            for _ in range(3):
                t = time.perf_counter()
                r = c.post("/api/reportes/prestamos/enviar-correo", headers=h, json={
                    "fecha_desde": d, "fecha_hasta": hst, "formato": fmt, "asincrono": asincrono,
                    "destinatario": "medicion@uni.edu.co"})
                ts.append(time.perf_counter() - t)
                assert r.status_code == (202 if asincrono else 200), r.text
                if asincrono:
                    time.sleep(4 if "10 000" in nombre else 1)  # no solapar con el envío en segundo plano
            filas.append({"caso": nombre, "filas": r.json()["registros"], "formato": fmt,
                          "modo": "asíncrono (202)" if asincrono else "síncrono (200)",
                          "respuesta_http_mediana_s": round(statistics.median(ts), 3)})
            print(filas[-1])
out = pathlib.Path(a.salida); out.mkdir(parents=True, exist_ok=True)
with open(out / "correo_sincrono_vs_asincrono.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)
