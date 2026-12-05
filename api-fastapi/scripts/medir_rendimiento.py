"""Medición real: rango de fechas -> filas -> tamaño del archivo -> tiempo (PI2.3 / E7).

Requiere la API corriendo (por defecto http://127.0.0.1:8001 con REPORTE_MAX_FILAS alto para poder
medir también 'todo'). Mide 3 repeticiones por punto y reporta la MEDIANA.
Salidas: mediciones.csv, modelo_vs_medicion.csv, indices.csv y graficas PNG en --salida.
Uso: python scripts/medir_rendimiento.py --api http://127.0.0.1:8001 --salida ../../out/mediciones
"""
import argparse
import csv
import pathlib
import statistics
import sys
import time

import httpx

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

RANGOS = [("1 semana", "2026-11-24", "2026-11-30"), ("1 mes", "2026-11-01", "2026-11-30"),
          ("3 meses", "2026-09-01", "2026-11-30"), ("6 meses", "2026-06-01", "2026-11-30"),
          ("12 meses", "2025-12-01", "2026-11-30"), ("todo (23 meses)", "2025-01-01", "2026-11-30")]

# Estimación PREVIA (hipótesis antes de medir), modelo lineal t = a + b·n y s = c + d·n.
# a = costo fijo (login ya hecho, consulta, arranque del documento); b = costo por fila.
# Valores tomados de UNA medición piloto (1 mes = 1 009 filas: PDF 0,46 s / 229 KB; Excel 0,38 s / 61 KB
# con 109 filas) y extrapolados linealmente sin más datos.
ESTIMADO = {"pdf": {"a": 0.05, "b": 0.00041, "c": 4.0, "d": 0.223},     # s, s/fila, KB, KB/fila
            "excel": {"a": 0.05, "b": 0.00030, "c": 12.0, "d": 0.11}}


def mediana(f, n=3):
    vals = [f() for _ in range(n)]
    return statistics.median(v[0] for v in vals), vals[-1][1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8001")
    ap.add_argument("--salida", default="mediciones")
    ap.add_argument("--rep", type=int, default=3)
    a = ap.parse_args()
    out = pathlib.Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    c = httpx.Client(base_url=a.api, timeout=300)
    tok = c.post("/api/auth/login-json", json={"correo": "admin@uni.edu.co", "contrasena": "Admin123*"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    filas = []
    for nombre, d, hst in RANGOS:
        p = {"fecha_desde": d, "fecha_hasta": hst}

        def busqueda():
            t = time.perf_counter()
            r = c.get("/api/reportes/prestamos", params={**p, "tamano": 20}, headers=h)
            return time.perf_counter() - t, r.json()["total"]
        t_bus, n = mediana(busqueda, a.rep)
        fila = {"rango": nombre, "desde": d, "hasta": hst, "dias": None, "filas": n, "t_busqueda_pagina_s": round(t_bus, 4)}
        for fmt in ("pdf", "excel"):
            def doc():
                t = time.perf_counter()
                r = c.get(f"/api/reportes/prestamos/{fmt}", params=p, headers=h)
                r.raise_for_status()
                return time.perf_counter() - t, len(r.content)
            t_doc, tam = mediana(doc, a.rep)
            fila[f"t_{fmt}_s"] = round(t_doc, 3)
            fila[f"kb_{fmt}"] = round(tam / 1024, 1)
        from datetime import date
        fila["dias"] = (date.fromisoformat(hst) - date.fromisoformat(d)).days + 1
        filas.append(fila)
        print(fila, flush=True)
    with open(out / "mediciones.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

    # Ajuste por mínimos cuadrados (modelo lineal medido) y comparación con la estimación previa
    def ajuste(x, y):
        mx, my = statistics.mean(x), statistics.mean(y)
        b = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y)) / sum((xi - mx) ** 2 for xi in x)
        a_ = my - b * mx
        ss_res = sum((yi - (a_ + b * xi)) ** 2 for xi, yi in zip(x, y))
        ss_tot = sum((yi - my) ** 2 for yi in y)
        return a_, b, 1 - ss_res / ss_tot if ss_tot else 1.0
    ns = [f["filas"] for f in filas]
    modelo = []
    resumen = {}
    for fmt in ("pdf", "excel"):
        at, bt, r2t = ajuste(ns, [f[f"t_{fmt}_s"] for f in filas])
        as_, bs, r2s = ajuste(ns, [f[f"kb_{fmt}"] for f in filas])
        resumen[fmt] = {"a": at, "b": bt, "r2_t": r2t, "c": as_, "d": bs, "r2_s": r2s}
        e = ESTIMADO[fmt]
        for f in filas:
            n = f["filas"]
            modelo.append({"formato": fmt, "rango": f["rango"], "filas": n,
                           "t_estimado_s": round(e["a"] + e["b"] * n, 3), "t_medido_s": f[f"t_{fmt}_s"],
                           "error_t_%": round(100 * ((e["a"] + e["b"] * n) - f[f"t_{fmt}_s"]) / f[f"t_{fmt}_s"], 1),
                           "kb_estimado": round(e["c"] + e["d"] * n, 1), "kb_medido": f[f"kb_{fmt}"],
                           "t_modelo_ajustado_s": round(at + bt * n, 3)})
    with open(out / "modelo_vs_medicion.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(modelo[0]))
        w.writeheader()
        w.writerows(modelo)
    with open(out / "ajuste_lineal.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["formato", "a_s", "b_s_por_fila", "R2_tiempo", "c_KB", "d_KB_por_fila", "R2_tamano",
                    "t_10000_filas_s", "kb_10000_filas", "a_estimado", "b_estimado"])
        for fmt, r in resumen.items():
            w.writerow([fmt, f"{r['a']:.4f}", f"{r['b']:.7f}", f"{r['r2_t']:.4f}", f"{r['c']:.2f}", f"{r['d']:.4f}",
                        f"{r['r2_s']:.4f}", f"{r['a'] + r['b'] * 10000:.2f}", f"{r['c'] + r['d'] * 10000:.0f}",
                        ESTIMADO[fmt]["a"], ESTIMADO[fmt]["b"]])
    print(resumen)

    # Gráficas
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(17, 5.2))
    xs = list(range(0, max(ns) + 500, 250))
    for fmt, color in (("pdf", "#dc2626"), ("excel", "#16a34a")):
        r, e = resumen[fmt], ESTIMADO[fmt]
        ax[0].plot(ns, [f[f"t_{fmt}_s"] for f in filas], "o", color=color, label=f"{fmt.upper()} medido")
        ax[0].plot(xs, [r["a"] + r["b"] * x for x in xs], "-", color=color, alpha=.6,
                   label=f"{fmt.upper()} ajuste t={r['a']:.3f}+{r['b'] * 1000:.3f}·n/1000 (R²={r['r2_t']:.3f})")
        ax[0].plot(xs, [e["a"] + e["b"] * x for x in xs], "--", color=color, alpha=.5, label=f"{fmt.upper()} estimación previa")
        ax[1].plot(ns, [f[f"kb_{fmt}"] for f in filas], "o-", color=color, label=f"{fmt.upper()} (KB)")
    ax[0].axvline(10000, color="#6b7280", ls=":", label="límite 10 000 filas")
    ax[0].set(title="Tiempo de generación vs. filas", xlabel="filas (n)", ylabel="segundos")
    ax[0].legend(fontsize=7)
    ax[1].axvline(10000, color="#6b7280", ls=":")
    ax[1].set(title="Tamaño del archivo vs. filas", xlabel="filas (n)", ylabel="KB")
    ax[1].legend(fontsize=8)
    ax[2].bar([f["rango"] for f in filas], [f["filas"] for f in filas], color="#1e3a8a")
    ax[2].set(title="Filas por rango de fechas", ylabel="filas")
    ax[2].tick_params(axis="x", rotation=30, labelsize=8)
    for i, f in enumerate(filas):
        ax[2].text(i, f["filas"], str(f["filas"]), ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "grafica_rendimiento.png", dpi=160)

    # Búsqueda paginada: el tiempo casi no depende del rango (solo COUNT + 20 filas)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(ns, [f["t_busqueda_pagina_s"] * 1000 for f in filas], "o-", color="#7c3aed")
    ax.set(title="Búsqueda paginada (20 filas por página) vs. filas coincidentes", xlabel="filas coincidentes", ylabel="ms")
    fig.tight_layout()
    fig.savefig(out / "grafica_busqueda_paginada.png", dpi=160)


if __name__ == "__main__":
    main()
