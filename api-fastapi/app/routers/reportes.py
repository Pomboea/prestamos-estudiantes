"""Módulo de REPORTES (ABET RA1): búsqueda con 6 criterios (incluye rango de fechas) sobre 8 tablas,
exportación PDF/Excel con formato corporativo y envío por correo (asíncrono por defecto).

Control de acceso (tabla moduloxrol, módulo 'reportes' + regla de negocio):
  - admin y coordinador: consultan, exportan y envían TODOS los préstamos (coordinador = solo lectura).
  - estudiante: solo préstamos donde es solicitante o propietario; solo puede enviarse el reporte a SÍ MISMO.
"""
import logging
import time
from datetime import date, datetime
from enum import Enum
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import models as m
from app.core.config import config
from app.core.security import requiere_permiso
from app.db.session import obtener_bd
from app.services import consulta_prestamos as cp
from app.services import correo
from app.services.documentos import generar_excel, generar_pdf

log = logging.getLogger("presu.reportes")
router = APIRouter(prefix="/reportes", tags=["Reportes (ABET RA1)"])

MIME = {"pdf": "application/pdf",
        "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
EXT = {"pdf": "pdf", "excel": "xlsx"}


class EstadoPrestamo(str, Enum):
    activo = "Activo"
    vencido = "Vencido"
    a_tiempo = "Devuelto a tiempo"
    con_retraso = "Devuelto con retraso"


class Formato(str, Enum):
    pdf = "pdf"
    excel = "excel"


class Criterios(BaseModel):
    """Criterios de búsqueda. Solo valores descriptivos: categoría por NOMBRE y programa por CÓDIGO."""
    fecha_desde: date = Field(..., description="Fecha inicial del préstamo (incluida)")
    fecha_hasta: date = Field(..., description="Fecha final del préstamo (incluida)")
    estado: Optional[EstadoPrestamo] = None
    categoria: Optional[str] = Field(None, max_length=60)
    programa: Optional[str] = Field(None, max_length=20, description="Código del programa, p. ej. ING-SIS")
    texto: Optional[str] = Field(None, min_length=2, max_length=60,
                                 description="Busca en objeto, código, solicitante o propietario")

    @field_validator("categoria", "programa", "texto", mode="before")
    @classmethod
    def vacio_a_none(cls, v):
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    @model_validator(mode="after")
    def validar_rango(self):
        if self.fecha_desde > self.fecha_hasta:
            raise ValueError("fecha_desde no puede ser posterior a fecha_hasta")
        if self.fecha_desde < date(2000, 1, 1) or self.fecha_hasta > date(2100, 12, 31):
            raise ValueError("rango de fechas fuera de los límites permitidos (2000-2100)")
        return self


class SolicitudCorreo(Criterios):
    formato: Formato = Formato.pdf
    destinatario: Optional[EmailStr] = Field(None, description="Por defecto, el correo del usuario autenticado")
    asincrono: bool = Field(True, description="True: responde 202 y envía en segundo plano (BackgroundTasks)")


def criterios_query(fecha_desde: date = Query(..., description="AAAA-MM-DD"),
                    fecha_hasta: date = Query(..., description="AAAA-MM-DD"),
                    estado: Optional[EstadoPrestamo] = Query(None),
                    categoria: Optional[str] = Query(None, max_length=60),
                    programa: Optional[str] = Query(None, max_length=20),
                    texto: Optional[str] = Query(None, max_length=60)) -> Criterios:
    try:
        return Criterios(fecha_desde=fecha_desde, fecha_hasta=fecha_hasta, estado=estado,
                         categoria=categoria, programa=programa, texto=texto)
    except ValueError as e:  # pydantic.ValidationError hereda de ValueError
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, _mensaje_validacion(e))


def _mensaje_validacion(e) -> str:
    try:
        return "; ".join(err["msg"].replace("Value error, ", "") for err in e.errors())
    except Exception:  # noqa: BLE001
        return str(e)


def _rol(bd: Session, usuario: m.Usuario) -> str:
    return bd.get(m.Rol, usuario.id_rol).nombre


def _filtros(bd: Session, c: Criterios, usuario: m.Usuario) -> cp.FiltrosReporte:
    """Convierte criterios en filtros validando catálogos y aplicando la restricción por rol."""
    if c.categoria and not bd.scalar(select(m.CategoriaObjeto.id_categoria).where(
            m.CategoriaObjeto.nombre == c.categoria)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"La categoría '{c.categoria}' no existe")
    if c.programa and not bd.scalar(select(m.ProgramaAcademico.id_programa).where(
            m.ProgramaAcademico.codigo == c.programa)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"El programa '{c.programa}' no existe")
    restringido = usuario.id_usuario if _rol(bd, usuario) == "estudiante" else None
    return cp.FiltrosReporte(c.fecha_desde, c.fecha_hasta, c.estado.value if c.estado else None,
                             c.categoria, c.programa, c.texto, restringido)


def _nombre_usuario(u: m.Usuario) -> str:
    return f"{u.nombres} {u.apellidos} ({u.correo})"


def _generar(bd: Session, f: cp.FiltrosReporte, formato: str, usuario: m.Usuario) -> tuple[bytes, int, int]:
    total = cp.contar(bd, f)
    if total > config.REPORTE_MAX_FILAS:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE,
                            f"La consulta devuelve {total} registros y el máximo por documento es "
                            f"{config.REPORTE_MAX_FILAS}. Acote el rango de fechas o agregue criterios.")
    filas = cp.todas(bd, f, config.REPORTE_MAX_FILAS)
    gen = generar_pdf if formato == "pdf" else generar_excel
    return gen(filas, f, _nombre_usuario(usuario), total), len(filas), total


def _nombre_archivo(formato: str) -> str:
    return f"reporte_prestamos_{datetime.now():%Y%m%d_%H%M%S}.{EXT[formato]}"


# ----------------------------- Endpoints -----------------------------
@router.get("/opciones", summary="Valores permitidos para los filtros (sin IDs)")
def opciones(bd: Session = Depends(obtener_bd), usuario: m.Usuario = Depends(requiere_permiso("reportes", "leer"))):
    cats = bd.scalars(select(m.CategoriaObjeto.nombre).where(m.CategoriaObjeto.estado.is_(True))
                      .order_by(m.CategoriaObjeto.nombre)).all()
    progs = bd.execute(select(m.ProgramaAcademico.codigo, m.ProgramaAcademico.nombre)
                       .where(m.ProgramaAcademico.estado.is_(True)).order_by(m.ProgramaAcademico.codigo)).all()
    return {"estados": [e.value for e in EstadoPrestamo], "categorias": cats,
            "programas": [{"codigo": c, "nombre": n} for c, n in progs],
            "max_filas_documento": config.REPORTE_MAX_FILAS, "max_tamano_pagina": config.REPORTE_MAX_FILAS_PAGINA,
            "alcance": "propio" if _rol(bd, usuario) == "estudiante" else "todos",
            "correo_configurado": correo.smtp_configurado()}


@router.get("/prestamos", summary="Buscar préstamos (paginado)")
def buscar(c: Criterios = Depends(criterios_query),
           pagina: int = Query(1, ge=1, le=100000),
           tamano: int = Query(20, ge=1, description="Filas por página (máximo REPORTE_MAX_FILAS_PAGINA)"),
           bd: Session = Depends(obtener_bd), usuario: m.Usuario = Depends(requiere_permiso("reportes", "leer"))):
    if tamano > config.REPORTE_MAX_FILAS_PAGINA:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"tamano máximo por página: {config.REPORTE_MAX_FILAS_PAGINA}")
    f = _filtros(bd, c, usuario)
    t0 = time.perf_counter()
    total = cp.contar(bd, f)
    filas = cp.buscar(bd, f, pagina, tamano)
    return {"total": total, "pagina": pagina, "tamano": tamano, "paginas": max(1, -(-total // tamano)),
            "columnas": [{"campo": k, "titulo": h} for k, h in cp.COLUMNAS],
            "filas": filas, "excede_limite_documento": total > config.REPORTE_MAX_FILAS,
            "tiempo_ms": round((time.perf_counter() - t0) * 1000, 1)}


def _descarga(formato: str, c: Criterios, bd: Session, usuario: m.Usuario) -> Response:
    f = _filtros(bd, c, usuario)
    t0 = time.perf_counter()
    contenido, n, total = _generar(bd, f, formato, usuario)
    ms = (time.perf_counter() - t0) * 1000
    log.info("Reporte %s: %d filas, %d bytes, %.0f ms, usuario=%s", formato, n, len(contenido), ms, usuario.correo)
    return Response(contenido, media_type=MIME[formato], headers={
        "Content-Disposition": f'attachment; filename="{_nombre_archivo(formato)}"',
        "X-Reporte-Filas": str(n), "X-Reporte-Tiempo-ms": f"{ms:.0f}",
        "Access-Control-Expose-Headers": "Content-Disposition, X-Reporte-Filas, X-Reporte-Tiempo-ms"})


@router.get("/prestamos/pdf", summary="Exportar el reporte a PDF (formato corporativo)",
            response_class=Response, responses={200: {"content": {MIME["pdf"]: {}}}})
def exportar_pdf(c: Criterios = Depends(criterios_query), bd: Session = Depends(obtener_bd),
                 usuario: m.Usuario = Depends(requiere_permiso("reportes", "leer"))):
    return _descarga("pdf", c, bd, usuario)


@router.get("/prestamos/excel", summary="Exportar el reporte a Excel .xlsx (formato corporativo)",
            response_class=Response, responses={200: {"content": {MIME["excel"]: {}}}})
def exportar_excel(c: Criterios = Depends(criterios_query), bd: Session = Depends(obtener_bd),
                   usuario: m.Usuario = Depends(requiere_permiso("reportes", "leer"))):
    return _descarga("excel", c, bd, usuario)


def _tarea_envio(f: cp.FiltrosReporte, formato: str, destinatario: str, id_usuario: int):
    """Se ejecuta DESPUÉS de responder (BackgroundTasks): abre su propia sesión de BD."""
    from app.db.session import SesionLocal
    bd = SesionLocal()
    try:
        usuario = bd.get(m.Usuario, id_usuario)
        contenido, n, _ = _generar(bd, f, formato, usuario)
        correo.enviar(_mensaje(destinatario, f, formato, contenido, n, usuario))
    except Exception:  # noqa: BLE001 - en segundo plano no hay a quién responder: se registra
        log.exception("Fallo el envío asíncrono del reporte a %s", destinatario)
    finally:
        bd.close()


def _mensaje(destinatario, f, formato, contenido, n, usuario):
    cuerpo = (f"Cordial saludo.\n\nAdjunto encontrará el reporte de préstamos de presU en formato "
              f"{formato.upper()} ({n} registros).\n\nCriterios aplicados:\n" +
              "\n".join(f"  - {k}: {v}" for k, v in f.descripcion()) +
              f"\n\nSolicitado por: {_nombre_usuario(usuario)}\nFecha: {datetime.now():%d/%m/%Y %H:%M}\n\n"
              "Este mensaje fue generado automáticamente por presU. No contiene identificadores internos.")
    asunto = f"presU - Reporte de préstamos {f.fecha_desde:%d/%m/%Y} a {f.fecha_hasta:%d/%m/%Y}"
    return correo.construir_mensaje(destinatario, asunto, cuerpo, contenido, _nombre_archivo(formato), MIME[formato])


@router.post("/prestamos/enviar-correo", summary="Enviar el reporte por correo con adjunto PDF o Excel",
             status_code=202)
def enviar_correo(datos: SolicitudCorreo, tareas: BackgroundTasks, respuesta: Response,
                  bd: Session = Depends(obtener_bd),
                  usuario: m.Usuario = Depends(requiere_permiso("reportes", "leer"))):
    if not correo.smtp_configurado():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "El envío de correo no está configurado en el servidor (variables SMTP_*)")
    destinatario = str(datos.destinatario or usuario.correo).lower()
    if _rol(bd, usuario) == "estudiante" and destinatario != usuario.correo.lower():
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Un estudiante solo puede enviarse el reporte a su propio correo")
    f = _filtros(bd, datos, usuario)
    total = cp.contar(bd, f)   # se valida el límite ANTES de aceptar la tarea
    if total > config.REPORTE_MAX_FILAS:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE,
                            f"La consulta devuelve {total} registros (máximo {config.REPORTE_MAX_FILAS}). Acote el rango.")
    if datos.asincrono:
        tareas.add_task(_tarea_envio, f, datos.formato.value, destinatario, usuario.id_usuario)
        return {"mensaje": f"Reporte en preparación: se enviará a {destinatario} en unos segundos",
                "destinatario": destinatario, "registros": total, "modo": "asincrono"}
    t0 = time.perf_counter()
    contenido, n, _ = _generar(bd, f, datos.formato.value, usuario)
    try:
        correo.enviar(_mensaje(destinatario, f, datos.formato.value, contenido, n, usuario))
    except Exception as e:  # noqa: BLE001
        log.exception("Fallo el envío síncrono")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"No fue posible enviar el correo: {type(e).__name__}")
    respuesta.status_code = status.HTTP_200_OK
    return {"mensaje": f"Reporte enviado a {destinatario}", "destinatario": destinatario, "registros": n,
            "modo": "sincrono", "tiempo_ms": round((time.perf_counter() - t0) * 1000, 1)}
