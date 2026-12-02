"""Pruebas de la actividad ABET RA1: módulos de Reportes y Tablero (roles, criterios, límites,
formato corporativo, correo y validación de KPIs contra consultas SQL independientes).
Los identificadores R-xx / D-xx corresponden a la matriz de pruebas (out/pruebas/matriz_pruebas.md)."""
import io
import time
from email import message_from_bytes, policy

import pytest
from aiosmtpd.controller import Controller
from openpyxl import load_workbook
from pypdf import PdfReader

from app.core.config import config
from tests.conftest import token

R = "/api/reportes/prestamos"
RANGO = {"fecha_desde": "2026-01-01", "fecha_hasta": "2026-12-31"}


@pytest.fixture(scope="module")
def coord(cliente):
    return token(cliente, "patricia.restrepo@uni.edu.co", "Coordinador123*")


# ------------------------------ SMTP local de prueba ------------------------------
class _Buzon:
    def __init__(self):
        self.mensajes = []

    async def handle_DATA(self, server, session, envelope):
        self.mensajes.append(message_from_bytes(envelope.original_content, policy=policy.default))
        return "250 OK"


@pytest.fixture()
def smtp(monkeypatch):
    buzon = _Buzon()
    ctl = Controller(buzon, hostname="127.0.0.1", port=1026)
    ctl.start()
    for k, v in {"SMTP_HOST": "127.0.0.1", "SMTP_PORT": 1026, "SMTP_TLS": "none",
                 "SMTP_FROM": "reportes@presu.test", "SMTP_USER": "", "SMTP_PASSWORD": ""}.items():
        monkeypatch.setattr(config, k, v)
    yield buzon
    ctl.stop()


def _esperar(buzon, n=1, seg=5):
    fin = time.time() + seg
    while len(buzon.mensajes) < n and time.time() < fin:
        time.sleep(0.05)
    return buzon.mensajes


# --------------------------------- REPORTES ---------------------------------
def test_R01_admin_busqueda_rango_fechas_sin_ids(cliente, admin):
    r = cliente.get(R, params={**RANGO, "tamano": 100}, headers=admin)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["total"] == 20 and len(d["filas"]) == 20
    for f in d["filas"]:
        assert not any(k.startswith("id") or k.startswith("_") for k in f), f.keys()
        assert f["codigo_prestamo"].startswith("SOL-") and f["categoria"] and f["solicitante"]
    assert not any(c["campo"].startswith("id") for c in d["columnas"])


def test_R02_criterios_combinados_filtran(cliente, admin):
    todos = cliente.get(R, params={**RANGO, "tamano": 100}, headers=admin).json()["filas"]
    cat = todos[0]["categoria"]
    r = cliente.get(R, params={**RANGO, "categoria": cat, "estado": todos[0]["estado_prestamo"], "tamano": 100},
                    headers=admin).json()
    assert r["total"] >= 1 and all(f["categoria"] == cat and f["estado_prestamo"] == todos[0]["estado_prestamo"]
                                   for f in r["filas"])
    prog = cliente.get(R, params={**RANGO, "programa": "ING-SIS", "tamano": 100}, headers=admin).json()
    assert all(f["programa"].startswith("ING-SIS") for f in prog["filas"])
    texto = cliente.get(R, params={**RANGO, "texto": "calculadora"}, headers=admin).json()
    assert texto["total"] >= 1 and all("alculadora" in f["objeto"] for f in texto["filas"])
    vacio = cliente.get(R, params={"fecha_desde": "2020-01-01", "fecha_hasta": "2020-01-31"}, headers=admin).json()
    assert vacio["total"] == 0 and vacio["filas"] == []


def test_R03_estudiante_solo_ve_sus_prestamos(cliente, ana):
    d = cliente.get(R, params={**RANGO, "tamano": 100}, headers=ana).json()
    assert d["total"] >= 1
    assert all("Ana Gómez" in (f["solicitante"], f["propietario"]) for f in d["filas"])


def test_R04_coordinador_exporta_pdf_corporativo(cliente, coord):
    r = cliente.get(R + "/pdf", params=RANGO, headers=coord)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert "attachment" in r.headers["content-disposition"]
    pdf = PdfReader(io.BytesIO(r.content))
    texto = "\n".join(p.extract_text() for p in pdf.pages)
    n = len(pdf.pages)
    assert f"Página 1 de {n}" in texto and "Patricia Restrepo" in texto and "Generado:" in texto
    assert "Reporte de préstamos" in texto and "SOL-0001" in texto
    assert "id_" not in texto


def test_R05_excel_corporativo_sin_ids(cliente, admin):
    r = cliente.get(R + "/excel", params=RANGO, headers=admin)
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"]
    wb = load_workbook(io.BytesIO(r.content))
    ws = wb["Préstamos"]
    celdas = [str(c.value) for fila in ws.iter_rows() for c in fila if c.value is not None]
    assert any("Reporte de préstamos" in c for c in celdas)
    assert any("Admin Sistema" in c for c in celdas)
    assert ws.oddFooter.right.text == "Página &P de &N" and len(ws._images) == 1
    encabezados = [c.value for c in ws[ws.freeze_panes and int(ws.freeze_panes[1:]) - 1]]
    assert "Código préstamo" in encabezados and not any(str(h).lower().startswith("id") for h in encabezados)
    assert wb["Resumen"]["B7"].value == 20


@pytest.mark.parametrize("params,esperado", [
    ({"fecha_desde": "2026-12-01", "fecha_hasta": "2026-01-01"}, "posterior"),
    ({**RANGO, "texto": "a"}, "at least 2"),
    ({**RANGO, "categoria": "Naves espaciales"}, "no existe"),
    ({**RANGO, "programa": "XXX"}, "no existe"),
    ({**RANGO, "estado": "Perdido"}, "Input should be"),
    ({**RANGO, "tamano": 500}, "máximo"),
    ({"fecha_desde": "2026-13-45", "fecha_hasta": "2026-12-31"}, "date"),
    ({"fecha_hasta": "2026-12-31"}, "Field required"),
])
def test_R06_validacion_entradas_422(cliente, admin, params, esperado):
    r = cliente.get(R, params=params, headers=admin)
    assert r.status_code == 422, r.text
    assert esperado.lower() in r.text.lower()


def test_R07_limite_de_filas_413(cliente, admin, monkeypatch):
    monkeypatch.setattr(config, "REPORTE_MAX_FILAS", 5)
    r = cliente.get(R + "/pdf", params=RANGO, headers=admin)
    assert r.status_code == 413 and "máximo" in r.json()["detail"]
    assert cliente.get(R, params=RANGO, headers=admin).json()["excede_limite_documento"] is True


def test_R08_sin_token_401(cliente):
    assert cliente.get(R, params=RANGO).status_code == 401
    assert cliente.get(R + "/excel", params=RANGO, headers={"Authorization": "Bearer x.y.z"}).status_code == 401


def test_R09_correo_asincrono_con_adjunto(cliente, admin, smtp):
    r = cliente.post(R + "/enviar-correo", json={**RANGO, "formato": "excel", "destinatario": "auditoria@uni.edu.co"},
                     headers=admin)
    assert r.status_code == 202 and r.json()["modo"] == "asincrono"
    msgs = _esperar(smtp)
    assert len(msgs) == 1
    m = msgs[0]
    assert m["To"] == "auditoria@uni.edu.co" and m["Subject"].startswith("presU - Reporte de préstamos")
    adj = [p for p in m.walk() if p.get_filename()]
    assert len(adj) == 1 and adj[0].get_filename().endswith(".xlsx") and len(adj[0].get_payload(decode=True)) > 5000


def test_R10_correo_sincrono_y_estudiante(cliente, ana, smtp):
    r = cliente.post(R + "/enviar-correo", json={**RANGO, "formato": "pdf", "asincrono": False}, headers=ana)
    assert r.status_code == 200 and r.json()["destinatario"] == "ana@uni.edu.co"
    assert _esperar(smtp)[0]["To"] == "ana@uni.edu.co"
    r = cliente.post(R + "/enviar-correo", json={**RANGO, "destinatario": "otro@uni.edu.co"}, headers=ana)
    assert r.status_code == 403


def test_R11_correo_errores_controlados(cliente, admin, monkeypatch):
    monkeypatch.setattr(config, "SMTP_HOST", "")
    assert cliente.post(R + "/enviar-correo", json=RANGO, headers=admin).status_code == 503
    for k, v in {"SMTP_HOST": "127.0.0.1", "SMTP_PORT": 1, "SMTP_TLS": "none", "SMTP_FROM": "x@presu.test",
                 "SMTP_TIMEOUT": 2}.items():
        monkeypatch.setattr(config, k, v)
    r = cliente.post(R + "/enviar-correo", json={**RANGO, "asincrono": False}, headers=admin)
    assert r.status_code == 502 and "No fue posible" in r.json()["detail"]
    r = cliente.post(R + "/enviar-correo", json={**RANGO, "destinatario": "no-es-correo"}, headers=admin)
    assert r.status_code == 422


def test_R12_opciones_sin_ids(cliente, coord, ana):
    o = cliente.get("/api/reportes/opciones", headers=coord).json()
    assert len(o["estados"]) == 4 and "Libros" in o["categorias"] and o["alcance"] == "todos"
    assert all(set(p) == {"codigo", "nombre"} for p in o["programas"])
    assert cliente.get("/api/reportes/opciones", headers=ana).json()["alcance"] == "propio"


# --------------------------------- TABLERO ---------------------------------
D = "/api/dashboard/datos"


def test_D01_admin_4_kpis_6_graficos(cliente, admin):
    d = cliente.get(D, headers=admin).json()
    assert len(d["kpis"]) == 4 and len(d["graficos"]) == 6
    assert {g["tipo"] for g in d["graficos"]} <= {"barras", "circular"}
    assert all(g["pregunta"].startswith("¿") for g in d["graficos"])


def test_D02_roles_tablero(cliente, coord, ana):
    assert cliente.get(D, headers=coord).status_code == 200
    assert cliente.get(D, headers=ana).status_code == 403
    assert cliente.get(D).status_code == 401
    assert cliente.get("/api/dashboard/filtros", headers=ana).status_code == 403


def test_D03_kpis_coinciden_con_sql_independiente(cliente, admin, sql):
    """Cada KPI se recalcula directamente sobre las TABLAS (sin usar las vistas)."""
    k = {x["clave"]: x["valor"] for x in cliente.get(D, params={"desde": "2026-01-01", "hasta": "2026-12-31"},
                                                     headers=admin).json()["kpis"]}
    ref = sql("""
      SELECT (SELECT COUNT(*) FROM prestamo WHERE estado AND fecha_prestamo::date BETWEEN '2026-01-01' AND '2026-12-31') k1,
             (SELECT ROUND(100.0*SUM(CASE WHEN d.fecha_devolucion::date <= p.fecha_devolucion_esperada THEN 1 ELSE 0 END)/COUNT(*),2)
                FROM prestamo p JOIN devolucion d ON d.id_prestamo=p.id_prestamo AND d.estado
               WHERE p.estado AND p.fecha_prestamo::date BETWEEN '2026-01-01' AND '2026-12-31') k2,
             (SELECT ROUND(AVG(EXTRACT(EPOCH FROM d.fecha_devolucion-p.fecha_prestamo)/86400)::numeric,2)
                FROM prestamo p JOIN devolucion d ON d.id_prestamo=p.id_prestamo AND d.estado
               WHERE p.estado AND p.fecha_prestamo::date BETWEEN '2026-01-01' AND '2026-12-31') k3,
             (SELECT ROUND(100.0*COUNT(p.id_prestamo)/COUNT(*),2) FROM solicitud_prestamo s
                LEFT JOIN prestamo p ON p.id_solicitud=s.id_solicitud AND p.estado
               WHERE s.estado AND s.fecha_inicio_deseada BETWEEN '2026-01-01' AND '2026-12-31') k4""")[0]
    assert k["prestamos"] == ref["k1"]
    assert k["tasa_a_tiempo"] == float(ref["k2"])
    assert abs(k["duracion_media"] - float(ref["k3"])) <= 0.01
    assert k["tasa_conversion"] == float(ref["k4"])


def test_D04_filtros_afectan_kpis_y_graficos(cliente, admin):
    todo = cliente.get(D, headers=admin).json()
    g = {x["clave"]: x for x in todo["graficos"]}
    assert sum(x["valor"] for x in g["por_categoria"]["datos"]) == todo["kpis"][0]["valor"]
    cat = g["por_categoria"]["datos"][0]["etiqueta"]
    f = cliente.get(D, params={"categoria": cat}, headers=admin).json()
    assert f["kpis"][0]["valor"] == g["por_categoria"]["datos"][0]["valor"]
    assert [x["etiqueta"] for x in {y["clave"]: y for y in f["graficos"]}["por_categoria"]["datos"]] == [cat]
    vacio = cliente.get(D, params={"desde": "2020-01-01", "hasta": "2020-02-01"}, headers=admin).json()
    assert vacio["kpis"][0]["valor"] == 0 and vacio["kpis"][1]["valor"] is None


def test_D05_validacion_fechas(cliente, admin):
    assert cliente.get(D, params={"desde": "2026-12-01", "hasta": "2026-01-01"}, headers=admin).status_code == 422


def test_D06_vistas_sin_datos_personales(sql):
    cols = sql("""SELECT table_name, column_name FROM information_schema.columns
                  WHERE table_name LIKE 'vw\\_dash\\_%' OR table_name LIKE 'vw\\_kpi\\_%'""")
    assert cols
    prohibidas = ("id", "nombres", "apellidos", "correo", "telefono", "codigo")
    assert not [c for c in cols if c["column_name"].startswith(prohibidas)], cols


def test_D07_menu_por_rol(cliente, admin, coord, ana):
    def rutas(h):
        return {m["ruta"] for m in cliente.get("/api/auth/mis-modulos", headers=h).json()["modulos"]}
    assert {"/tablero", "/reportes"} <= rutas(admin)
    assert {"/tablero", "/reportes"} <= rutas(coord)
    assert "/reportes" in rutas(ana) and "/tablero" not in rutas(ana)


def test_R13_pdf_paginado_encabezado_una_vez_por_pagina(cliente, admin):
    """Regresión del defecto cosmético v2: con bloques fijos de 300 filas el encabezado de la tabla
    se repetía a mitad de página. Se generan 700 filas (a partir de filas reales replicadas)."""
    from datetime import date
    from app.services.consulta_prestamos import FiltrosReporte
    from app.services.documentos import generar_pdf
    base = cliente.get(R, params={**RANGO, "tamano": 100}, headers=admin).json()["filas"]
    filas = [dict(base[i % len(base)], codigo_prestamo=f"SOL-T{i:05d}") for i in range(700)]
    pdf = PdfReader(io.BytesIO(generar_pdf(filas, FiltrosReporte(date(2026, 1, 1), date(2026, 12, 31)), "Prueba", 700)))
    paginas = [p.extract_text() for p in pdf.pages]
    assert len(paginas) >= 15
    assert all(t.count("Propietario") == 1 for t in paginas), [t.count("Propietario") for t in paginas]
    assert sum(t.count("SOL-T") for t in paginas) == 700
    assert "Resumen por estado" in paginas[-1] and f"Página {len(paginas)} de {len(paginas)}" in paginas[-1]
