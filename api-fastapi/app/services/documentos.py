"""Generación de documentos con formato corporativo presU: PDF (reportlab) y Excel (openpyxl).

Formato corporativo común: logo, título, encabezado con filtros aplicados, fecha de generación,
usuario solicitante, pie con 'Página X de Y' y leyenda de confidencialidad. Sin IDs internos.
"""
import io
import pathlib
from datetime import datetime, date

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.consulta_prestamos import COLUMNAS, ESTADOS_PRESTAMO, resumen

LOGO = pathlib.Path(__file__).resolve().parents[1] / "recursos" / "logo_presu.png"
AZUL = colors.HexColor("#1E3A8A")
AMBAR = colors.HexColor("#F59E0B")
GRIS = colors.HexColor("#F3F4F6")
TITULO = "Reporte de préstamos de objetos entre estudiantes"
LEYENDA = "presU · Documento generado automáticamente · Uso institucional: no contiene identificadores internos"


def _fmt(v):
    if v is None:
        return "—"
    if isinstance(v, datetime):
        return v.strftime("%d/%m/%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d/%m/%Y")
    return str(v)


# ------------------------------- PDF ---------------------------------
class _CanvasNumerado(rl_canvas.Canvas):
    """Canvas que difiere el dibujo del pie para conocer el total de páginas (Página X de Y)."""

    def __init__(self, *a, meta=None, **k):
        super().__init__(*a, **k)
        self._paginas = []
        self._meta = meta or {}

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self._encabezado_pie(total)
            super().showPage()
        super().save()

    def _encabezado_pie(self, total):
        ancho, alto = self._pagesize
        # Encabezado: logo + título + franja corporativa
        if LOGO.exists():
            self.drawImage(str(LOGO), 1.0 * cm, alto - 2.0 * cm, width=4.2 * cm, height=1.13 * cm, mask="auto")
        self.setFont("Helvetica-Bold", 12)
        self.setFillColor(AZUL)
        self.drawRightString(ancho - 1.0 * cm, alto - 1.25 * cm, TITULO)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#4B5563"))
        self.drawRightString(ancho - 1.0 * cm, alto - 1.7 * cm,
                             f"Generado: {self._meta.get('fecha')}  ·  Solicitado por: {self._meta.get('usuario')}")
        self.setFillColor(AMBAR)
        self.rect(1.0 * cm, alto - 2.25 * cm, ancho - 2.0 * cm, 0.08 * cm, stroke=0, fill=1)
        # Pie: leyenda + paginación
        self.setFillColor(AZUL)
        self.rect(1.0 * cm, 1.3 * cm, ancho - 2.0 * cm, 0.04 * cm, stroke=0, fill=1)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor("#4B5563"))
        self.drawString(1.0 * cm, 0.85 * cm, LEYENDA)
        self.setFont("Helvetica-Bold", 8)
        self.drawRightString(ancho - 1.0 * cm, 0.85 * cm, f"Página {self._pageNumber} de {total}")


# Columnas del PDF (documento para auditoría: legible en una sola línea por registro).
# El Excel conserva TODAS las columnas con fecha y hora completas.
COLUMNAS_PDF = [  # (campo, encabezado, ancho en cm)
    ("codigo_prestamo", "Código", 1.9), ("fecha_prestamo", "Préstamo", 1.6),
    ("fecha_devolucion_esperada", "Esperada", 1.6), ("fecha_devolucion", "Devuelto", 1.6),
    ("estado_prestamo", "Estado", 2.5), ("dias_retraso", "Retraso", 1.0), ("codigo_objeto", "Cód. objeto", 1.7),
    ("objeto", "Objeto", 2.85), ("categoria", "Categoría", 3.0), ("solicitante", "Solicitante", 2.7),
    ("codigo_estudiantil", "Cód. est.", 1.4), ("programa_codigo", "Programa", 1.6), ("propietario", "Propietario", 2.45),
]
FUENTE, TAM = "Helvetica", 6.8


def _corto(v, ancho_cm):
    """Texto de una línea recortado al ancho de la celda (evita párrafos: 10x más rápido)."""
    t = _fmt(v.date() if isinstance(v, datetime) else v)
    maximo = ancho_cm * cm - 6
    if stringWidth(t, FUENTE, TAM) <= maximo:
        return t
    while t and stringWidth(t + "…", FUENTE, TAM) > maximo:
        t = t[:-1]
    return t + "…"


def generar_pdf(filas: list[dict], filtros, usuario: str, total_coincidencias: int) -> bytes:
    buf = io.BytesIO()
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
    doc = SimpleDocTemplate(buf, pagesize=landscape(letter), leftMargin=1.0 * cm, rightMargin=1.0 * cm,
                            topMargin=2.6 * cm, bottomMargin=1.7 * cm, title=TITULO, author="presU",
                            subject=f"Solicitado por {usuario}")
    est = getSampleStyleSheet()
    normal = ParagraphStyle("n", parent=est["Normal"], fontSize=8.5, leading=11)
    elementos = []
    meta = [[Paragraph(f"<b>{k}:</b> {v}", normal) for k, v in filtros.descripcion()[i:i + 3]]
            for i in range(0, 6, 3)]
    meta.append([Paragraph(f"<b>Registros incluidos:</b> {len(filas)} de {total_coincidencias}", normal),
                 Paragraph(f"<b>Fecha de generación:</b> {fecha}", normal),
                 Paragraph(f"<b>Usuario solicitante:</b> {usuario}", normal)])
    t = Table(meta, colWidths=[8.6 * cm] * 3)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GRIS), ("BOX", (0, 0), (-1, -1), 0.5, AZUL),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    elementos += [t, Spacer(1, 0.3 * cm)]
    encabezado = [h for _, h, _ in COLUMNAS_PDF]
    cuerpo = [[_corto(f.get(k), a) for k, _, a in COLUMNAS_PDF] for f in filas]
    # Una sola LongTable larga hace que reportlab la parta página a página re-midiendo el resto en cada
    # corte (costo ~ n², medición v1 en out/mediciones). Por eso se pagina explícitamente más abajo.
    estilo = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), AZUL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTNAME", (0, 1), (-1, -1), FUENTE),
        ("FONTSIZE", (0, 0), (-1, -1), TAM), ("LEADING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#D1D5DB")),
        ("BOX", (0, 0), (-1, -1), 0.5, AZUL), ("ALIGN", (5, 1), (5, -1), "CENTER")])
    anchos = [a * cm for _, _, a in COLUMNAS_PDF]
    # Paginación propia: se calcula cuántas filas caben en cada página (todas las filas son de una
    # línea, alto fijo) y se arma UNA tabla por página con su encabezado, seguida de salto de página.
    # Así el costo es lineal (v2 en out/mediciones) y el encabezado aparece solo arriba de cada página
    # (con bloques fijos de 300 filas el encabezado se repetía a mitad de página, defecto cosmético v2).
    alto_util = doc.height - 12  # 12 pt = relleno superior e inferior del marco
    _, alto_fila = Table([encabezado], colWidths=anchos, style=estilo).wrap(doc.width, alto_util)
    ocupado = sum(e.wrap(doc.width, alto_util)[1] for e in elementos)
    por_pagina = max(int(alto_util // alto_fila) - 2, 1)          # -1 encabezado, -1 margen de seguridad
    en_primera = max(int((alto_util - ocupado) // alto_fila) - 2, 1)
    i, n = 0, 0
    while i < len(cuerpo):
        cupo = en_primera if n == 0 else por_pagina
        tabla = Table([encabezado] + cuerpo[i:i + cupo], colWidths=anchos, repeatRows=1)
        tabla.setStyle(estilo)
        elementos.append(tabla)
        i += cupo; n += 1
        if i < len(cuerpo):
            elementos.append(PageBreak())
    if not filas:
        elementos.append(Paragraph("No hay préstamos que cumplan los criterios seleccionados.", normal))
    r = resumen(filas)
    elementos += [Spacer(1, 0.4 * cm), Paragraph("<b>Resumen por estado</b>", normal),
                  Table([list(ESTADOS_PRESTAMO) + ["Total"], [str(r[e]) for e in ESTADOS_PRESTAMO] + [str(len(filas))]],
                        style=TableStyle([("BACKGROUND", (0, 0), (-1, 0), AZUL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                                          ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9CA3AF")),
                                          ("FONTSIZE", (0, 0), (-1, -1), 8), ("ALIGN", (0, 0), (-1, -1), "CENTER")])),
                  Spacer(1, 0.2 * cm),
                  Paragraph("Programas: código del programa académico del solicitante. El préstamo se identifica con el "
                            "código único de su solicitud (relación 1:1). El detalle completo (horas, programa y "
                            "condiciones) está en la exportación a Excel.", ParagraphStyle("p", parent=normal, fontSize=7))]
    doc.build(elementos, canvasmaker=lambda *a, **k: _CanvasNumerado(*a, meta={"fecha": fecha, "usuario": usuario}, **k))
    return buf.getvalue()


# ------------------------------ EXCEL --------------------------------
def generar_excel(filas: list[dict], filtros, usuario: str, total_coincidencias: int) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Préstamos"
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
    azul, blanco = "1E3A8A", "FFFFFF"
    n = len(COLUMNAS)
    if LOGO.exists():
        img = XLImage(str(LOGO))
        img.width, img.height = 200, 54
        ws.add_image(img, "A1")
    ws.row_dimensions[1].height = 22
    ws.row_dimensions[2].height = 22
    ws.merge_cells(start_row=1, start_column=4, end_row=1, end_column=n)
    ws.cell(1, 4, TITULO).font = Font(bold=True, size=15, color=azul)
    ws.merge_cells(start_row=2, start_column=4, end_row=2, end_column=n)
    ws.cell(2, 4, f"Generado: {fecha}   ·   Usuario solicitante: {usuario}").font = Font(size=10, color="4B5563")
    fila = 4
    for k, v in filtros.descripcion() + [("Registros incluidos", f"{len(filas)} de {total_coincidencias}")]:
        ws.cell(fila, 1, k).font = Font(bold=True, color=azul)
        ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=5)
        ws.cell(fila, 2, v)
        fila += 1
    fila += 1
    borde = Border(*(Side(style="thin", color="D1D5DB"),) * 4)
    for j, (_, h) in enumerate(COLUMNAS, 1):
        c = ws.cell(fila, j, h)
        c.font = Font(bold=True, color=blanco)
        c.fill = PatternFill("solid", fgColor=azul)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = borde
    cab = fila
    gris = PatternFill("solid", fgColor="F3F4F6")
    for i, f in enumerate(filas, 1):
        for j, (k, _) in enumerate(COLUMNAS, 1):
            v = f[k]
            c = ws.cell(cab + i, j, v if v is not None else "—")
            if isinstance(v, datetime):
                c.number_format = "dd/mm/yyyy hh:mm"
            elif isinstance(v, date):
                c.number_format = "dd/mm/yyyy"
            c.border = borde
            if i % 2 == 0:
                c.fill = gris
    ultima = cab + max(len(filas), 1)
    anchos = [16, 17, 14, 17, 20, 9, 13, 30, 22, 26, 13, 34, 26, 14, 14]
    for j, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(j)].width = a
    ws.freeze_panes = ws.cell(cab + 1, 1)
    ws.auto_filter.ref = f"A{cab}:{get_column_letter(n)}{ultima}"
    # Impresión: horizontal, títulos repetidos, encabezado/pie con 'Página X de Y'
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{cab}:{cab}"
    ws.oddHeader.left.text = "presU - " + TITULO
    ws.oddHeader.right.text = f"Generado: {fecha} - {usuario}"
    ws.oddFooter.left.text = "Uso institucional - sin identificadores internos"
    ws.oddFooter.right.text = "Página &P de &N"
    # Hoja de resumen
    rs = wb.create_sheet("Resumen")
    rs["A1"] = "Resumen por estado del préstamo"
    rs["A1"].font = Font(bold=True, size=13, color=azul)
    r = resumen(filas)
    for i, e in enumerate(ESTADOS_PRESTAMO, 3):
        rs.cell(i, 1, e)
        rs.cell(i, 2, r[e])
    rs.cell(len(ESTADOS_PRESTAMO) + 3, 1, "Total").font = Font(bold=True)
    rs.cell(len(ESTADOS_PRESTAMO) + 3, 2, len(filas)).font = Font(bold=True)
    rs.column_dimensions["A"].width = 28
    wb.properties.creator = "presU"
    wb.properties.title = TITULO
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
