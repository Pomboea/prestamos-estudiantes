"""Consulta del reporte de préstamos (JOIN de 8 tablas) con filtros, control por rol y paginación.

Regla de presentación: NUNCA se devuelven IDs internos (id_prestamo, id_usuario, ...).
La trazabilidad se garantiza con CÓDIGOS DE NEGOCIO únicos: el préstamo se identifica con el
código de su solicitud (relación 1:1 por la restricción UNIQUE prestamo.id_solicitud), el objeto
con objeto.codigo y el estudiante con su codigo_estudiantil.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

ESTADOS_PRESTAMO = ("Activo", "Vencido", "Devuelto a tiempo", "Devuelto con retraso")

# Columnas visibles (clave interna -> encabezado) en el mismo orden para pantalla, PDF y Excel
COLUMNAS = [
    ("codigo_prestamo", "Código préstamo"),
    ("fecha_prestamo", "Fecha préstamo"),
    ("fecha_devolucion_esperada", "Devolución esperada"),
    ("fecha_devolucion", "Fecha devolución"),
    ("estado_prestamo", "Estado"),
    ("dias_retraso", "Días retraso"),
    ("codigo_objeto", "Código objeto"),
    ("objeto", "Objeto"),
    ("categoria", "Categoría"),
    ("solicitante", "Solicitante"),
    ("codigo_estudiantil", "Cód. estudiantil"),
    ("programa", "Programa"),
    ("propietario", "Propietario"),
    ("condicion_entrega", "Condición entrega"),
    ("condicion_devolucion", "Condición devolución"),
]

# --- SQL documentado (también se copia en el README/informe) ---
SQL_BASE = """
SELECT * FROM (
  SELECT s.codigo                                   AS codigo_prestamo,
         p.fecha_prestamo                           AS fecha_prestamo,
         p.fecha_devolucion_esperada                AS fecha_devolucion_esperada,
         d.fecha_devolucion                         AS fecha_devolucion,
         CASE WHEN d.id_devolucion IS NOT NULL AND d.fecha_devolucion::date <= p.fecha_devolucion_esperada
                   THEN 'Devuelto a tiempo'
              WHEN d.id_devolucion IS NOT NULL THEN 'Devuelto con retraso'
              WHEN CURRENT_DATE > p.fecha_devolucion_esperada THEN 'Vencido'
              ELSE 'Activo' END                     AS estado_prestamo,
         GREATEST(0, COALESCE(d.fecha_devolucion::date, CURRENT_DATE) - p.fecha_devolucion_esperada) AS dias_retraso,
         o.codigo                                   AS codigo_objeto,
         o.nombre                                   AS objeto,
         c.nombre                                   AS categoria,
         us.nombres || ' ' || us.apellidos          AS solicitante,
         us.codigo_estudiantil                      AS codigo_estudiantil,
         COALESCE(pa.codigo || ' - ' || pa.nombre, 'Sin programa') AS programa,
         pa.codigo                                  AS programa_codigo,
         up.nombres || ' ' || up.apellidos          AS propietario,
         ce.nombre                                  AS condicion_entrega,
         cd.nombre                                  AS condicion_devolucion,
         s.id_solicitante                           AS _id_solicitante,
         o.id_propietario                           AS _id_propietario
  FROM prestamo p
  JOIN solicitud_prestamo s   ON s.id_solicitud  = p.id_solicitud            -- 1:1
  JOIN objeto o               ON o.id_objeto     = s.id_objeto               -- N:1
  JOIN categoria_objeto c     ON c.id_categoria  = o.id_categoria            -- N:1
  JOIN usuario us             ON us.id_usuario   = s.id_solicitante          -- N:1 (solicitante)
  LEFT JOIN programa_academico pa ON pa.id_programa = us.id_programa         -- N:1 (opcional)
  JOIN usuario up             ON up.id_usuario   = o.id_propietario          -- N:1 (propietario)
  JOIN condicion_objeto ce    ON ce.id_condicion = p.id_condicion_entrega    -- N:1
  LEFT JOIN devolucion d      ON d.id_prestamo   = p.id_prestamo AND d.estado -- 1:0..1
  LEFT JOIN condicion_objeto cd ON cd.id_condicion = d.id_condicion_devolucion
  WHERE p.estado
    AND p.fecha_prestamo >= :desde AND p.fecha_prestamo < :hasta_exclusivo
) r
WHERE (CAST(:estado AS TEXT) IS NULL OR r.estado_prestamo = :estado)
  AND (CAST(:categoria AS TEXT) IS NULL OR r.categoria = :categoria)
  AND (CAST(:programa AS TEXT) IS NULL OR r.programa_codigo = :programa)
  AND (CAST(:texto AS TEXT) IS NULL OR r.objeto ILIKE :texto OR r.codigo_objeto ILIKE :texto
       OR r.solicitante ILIKE :texto OR r.propietario ILIKE :texto OR r.codigo_prestamo ILIKE :texto)
  AND (CAST(:id_usuario AS INTEGER) IS NULL OR r._id_solicitante = :id_usuario OR r._id_propietario = :id_usuario)
"""


@dataclass
class FiltrosReporte:
    fecha_desde: date
    fecha_hasta: date
    estado: Optional[str] = None
    categoria: Optional[str] = None
    programa: Optional[str] = None
    texto: Optional[str] = None
    # Restricción por rol (no es un filtro del usuario: la impone el backend)
    id_usuario_restringido: Optional[int] = field(default=None, repr=False)

    def parametros(self) -> dict:
        return {"desde": self.fecha_desde, "hasta_exclusivo": self.fecha_hasta + timedelta(days=1),
                "estado": self.estado, "categoria": self.categoria, "programa": self.programa,
                "texto": f"%{self.texto}%" if self.texto else None, "id_usuario": self.id_usuario_restringido}

    def descripcion(self) -> list[tuple[str, str]]:
        """Filtros legibles para el encabezado del PDF/Excel."""
        return [("Rango de fechas", f"{self.fecha_desde:%d/%m/%Y} a {self.fecha_hasta:%d/%m/%Y}"),
                ("Estado", self.estado or "Todos"), ("Categoría", self.categoria or "Todas"),
                ("Programa", self.programa or "Todos"), ("Texto", self.texto or "—"),
                ("Alcance", "Solo préstamos del usuario" if self.id_usuario_restringido else "Todos los préstamos")]


def _limpiar(fila) -> dict:
    d = {k: fila[k] for k, _ in COLUMNAS}
    d["programa_codigo"] = fila["programa_codigo"] or "—"
    return d


def contar(bd: Session, f: FiltrosReporte) -> int:
    return bd.execute(text(f"SELECT COUNT(*) FROM ({SQL_BASE}) t"), f.parametros()).scalar_one()


def buscar(bd: Session, f: FiltrosReporte, pagina: int, tamano: int) -> list[dict]:
    sql = SQL_BASE + " ORDER BY r.fecha_prestamo DESC, r.codigo_prestamo LIMIT :lim OFFSET :off"
    filas = bd.execute(text(sql), {**f.parametros(), "lim": tamano, "off": (pagina - 1) * tamano}).mappings().all()
    return [_limpiar(x) for x in filas]


def todas(bd: Session, f: FiltrosReporte, limite: int) -> list[dict]:
    sql = SQL_BASE + " ORDER BY r.fecha_prestamo, r.codigo_prestamo LIMIT :lim"
    filas = bd.execute(text(sql), {**f.parametros(), "lim": limite}).mappings().all()
    return [_limpiar(x) for x in filas]


def resumen(filas: list[dict]) -> dict:
    """Totales por estado para el pie del documento."""
    r = {e: 0 for e in ESTADOS_PRESTAMO}
    for x in filas:
        r[x["estado_prestamo"]] = r.get(x["estado_prestamo"], 0) + 1
    return r
