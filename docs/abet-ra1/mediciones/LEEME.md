# Mediciones de rendimiento — Módulo de Reportes (presU, ABET RA1)

Entorno: box Linux local, PostgreSQL 17 local, FastAPI/uvicorn 1 worker, datos 100 % sintéticos
(`scripts/generar_datos_sinteticos.py`, semilla 2026: 14 970 préstamos, 20 020 solicitudes).
Fecha: 2 dic 2026 (hora Bogotá, UTC-5). Mediana de 3 repeticiones (5 en el criterio de 10 000 filas).
**No se midió en Render** (las URL públicas no respondían): en el plan gratuito se esperan tiempos mayores.

## Modelo lineal a priori vs medición
Modelo: `t(n) = a + b·n`, `tamaño(n) = c + d·n`. Estimación a priori con **una** corrida piloto
(PDF b = 0,00041 s/fila, d = 0,223 KB/fila; Excel b = 0,0003 s/fila, d = 0,11 KB/fila).

| Versión | Archivo | Cambio | PDF 14 970 filas | b PDF (s/fila) | R² PDF |
|---|---|---|---|---|---|
| v1 | `v1_*` | una sola LongTable | **8,01 s** (superlineal, a < 0) | 0,000536 | 0,974 |
| v2 | `v2_*` | bloques de 300 filas | 3,55 s | 0,000232 | 0,995 |
| v3 (final) | sin prefijo | una tabla por página + salto de página | **3,37 s** | 0,000225 | 0,999 |

Excel (sin cambios): b = 0,000286 s/fila, R² = 0,9997; 14 970 filas en 4,32 s.

- `mediciones.csv`: filas por rango (1 semana 197 · 1 mes 836 · 3 meses 2 680 · 6 meses 3 957 · 12 meses 7 531 · todo 14 970), tiempo de búsqueda paginada, tiempo y tamaño de PDF/Excel.
- `modelo_vs_medicion.csv`: estimado a priori vs medido y error %. El piloto **sobrestimó** el PDF (~80–100 %) porque se tomó antes de optimizar; el Excel quedó dentro de ±6 % desde 2 680 filas.
- `ajuste_lineal.csv`: coeficientes ajustados por mínimos cuadrados y proyección a 10 000 filas (PDF 2,26 s / 1,66 MB; Excel 2,90 s / 0,97 MB).
- `grafica_rendimiento.png`, `grafica_busqueda_paginada.png`: la búsqueda paginada (20 filas) se mantiene en 15–29 ms en todos los rangos.

## Criterio de aceptación de 10 000 filas (`criterio_10000_filas.csv`)
Rango 2025-09-06 a 2026-11-30 = exactamente 10 000 filas. Criterio: mediana < 5 s.
PDF 2,22 s (máx 2,25), 1,63 MB → **cumple**. Excel 3,01 s (máx 3,12), 0,95 MB → **cumple**.
10 039 filas → HTTP 413 (límite `REPORTE_MAX_FILAS=10000`) → **cumple**.
Por qué 10 000: es ~2/3 del histórico total, el PDF resultante (~270 páginas, 1,6 MB) aún se adjunta a un
correo (límite habitual 20–25 MB) y el tiempo queda con margen ×2 bajo 5 s para absorber un servidor más lento.

## Correo síncrono vs asíncrono (`correo_sincrono_vs_asincrono.csv`)
| Caso | Síncrono (200) PDF / Excel | Asíncrono (202) PDF / Excel |
|---|---|---|
| 197 filas | 0,100 / 0,098 s | 0,013 / 0,012 s |
| 836 filas | 0,275 / 0,283 s | 0,015 / 0,013 s |
| 10 000 filas | 2,41 / 3,08 s | 0,018 / 0,017 s |

## Índices (`impacto_indices.csv`)
Con 15 000 préstamos el efecto de `ix_prestamo_fecha` y demás índices sobre la consulta es ≤ 1 ms (rangos cortos usan
Bitmap Index Scan; el rango total usa Seq Scan en ambos casos). El costo dominante es renderizar el documento, no la consulta.

Scripts (en el repo): `api-fastapi/scripts/medir_rendimiento.py`, `medir_criterio_10000.py`, `medir_correo.py`.
