-- =====================================================================
-- Actividad ABET RA1 (COM11): ampliación de presU con Tablero y Reportes.
-- Script IDEMPOTENTE: se puede ejecutar varias veces sobre una BD existente
-- (local o nube) sin romper datos. Lo aplica app/db/inicializar.py.
--  1) Módulos 'tablero' y 'reportes' + permisos en moduloxrol
--  2) Índices para las consultas de reportes y tablero
--  3) Vistas agregadas/anonimizadas para el tablero (Power BI y respaldo)
-- =====================================================================

-- 1) Módulos y permisos ------------------------------------------------
INSERT INTO modulo (nombre, ruta, descripcion) VALUES
 ('tablero',  '/tablero',  'Tablero de indicadores'),
 ('reportes', '/reportes', 'Reportes de préstamos')
ON CONFLICT (nombre) DO NOTHING;

-- admin: todo; coordinador: solo lectura (consulta, exporta y envía, no modifica datos)
INSERT INTO moduloxrol (id_rol, id_modulo, puede_leer, puede_crear, puede_actualizar, puede_eliminar)
SELECT r.id_rol, m.id_modulo, TRUE, r.nombre = 'admin', r.nombre = 'admin', r.nombre = 'admin'
FROM rol r CROSS JOIN modulo m
WHERE r.nombre IN ('admin', 'coordinador') AND m.nombre IN ('tablero', 'reportes')
ON CONFLICT (id_rol, id_modulo) DO NOTHING;

-- estudiante: solo 'reportes' (y el backend le filtra únicamente SUS préstamos).
-- El tablero es para dirección/coordinación: el estudiante NO lo ve.
INSERT INTO moduloxrol (id_rol, id_modulo, puede_leer, puede_crear, puede_actualizar, puede_eliminar)
SELECT r.id_rol, m.id_modulo, TRUE, FALSE, FALSE, FALSE
FROM rol r CROSS JOIN modulo m
WHERE r.nombre = 'estudiante' AND m.nombre = 'reportes'
ON CONFLICT (id_rol, id_modulo) DO NOTHING;

-- 2) Índices (las FK en PostgreSQL NO crean índice automáticamente) ------
CREATE INDEX IF NOT EXISTS ix_prestamo_fecha       ON prestamo (fecha_prestamo) WHERE estado;
CREATE INDEX IF NOT EXISTS ix_solicitud_objeto     ON solicitud_prestamo (id_objeto);
CREATE INDEX IF NOT EXISTS ix_solicitud_solicitante ON solicitud_prestamo (id_solicitante);
CREATE INDEX IF NOT EXISTS ix_solicitud_fecha      ON solicitud_prestamo (fecha_inicio_deseada);
CREATE INDEX IF NOT EXISTS ix_objeto_categoria     ON objeto (id_categoria);
CREATE INDEX IF NOT EXISTS ix_objeto_propietario   ON objeto (id_propietario);
CREATE INDEX IF NOT EXISTS ix_sancion_prestamo     ON sancion (id_prestamo);

-- 3) Vistas del tablero: SIN nombres, correos, teléfonos, códigos ni IDs ----
-- Hecho principal: un registro por préstamo activo (estado = TRUE)
CREATE OR REPLACE VIEW vw_dash_prestamos AS
SELECT p.fecha_prestamo::date                              AS fecha,
       date_trunc('month', p.fecha_prestamo)::date         AS mes,
       c.nombre                                            AS categoria,
       COALESCE(f.nombre, 'Sin facultad')                  AS facultad,
       CASE WHEN d.id_devolucion IS NOT NULL AND d.fecha_devolucion::date <= p.fecha_devolucion_esperada THEN 'Devuelto a tiempo'
            WHEN d.id_devolucion IS NOT NULL THEN 'Devuelto con retraso'
            WHEN CURRENT_DATE > p.fecha_devolucion_esperada THEN 'Vencido'
            ELSE 'Activo' END                              AS estado_prestamo,
       (d.id_devolucion IS NOT NULL)                       AS devuelto,
       (d.id_devolucion IS NOT NULL AND d.fecha_devolucion::date <= p.fecha_devolucion_esperada) AS devuelto_a_tiempo,
       ROUND((EXTRACT(EPOCH FROM (d.fecha_devolucion - p.fecha_prestamo)) / 86400.0)::numeric, 2) AS dias_duracion,
       cd.nombre                                           AS condicion_devolucion
FROM prestamo p
JOIN solicitud_prestamo s ON s.id_solicitud = p.id_solicitud
JOIN objeto o             ON o.id_objeto = s.id_objeto
JOIN categoria_objeto c   ON c.id_categoria = o.id_categoria
JOIN usuario u            ON u.id_usuario = s.id_solicitante
LEFT JOIN programa_academico pa ON pa.id_programa = u.id_programa
LEFT JOIN facultad f      ON f.id_facultad = pa.id_facultad
LEFT JOIN devolucion d    ON d.id_prestamo = p.id_prestamo AND d.estado
LEFT JOIN condicion_objeto cd ON cd.id_condicion = d.id_condicion_devolucion
WHERE p.estado;

-- Solicitudes (fecha de referencia = fecha de inicio deseada)
CREATE OR REPLACE VIEW vw_dash_solicitudes AS
SELECT s.fecha_inicio_deseada                         AS fecha,
       date_trunc('month', s.fecha_inicio_deseada)::date AS mes,
       c.nombre                                       AS categoria,
       e.nombre                                       AS estado_solicitud,
       EXISTS (SELECT 1 FROM prestamo p WHERE p.id_solicitud = s.id_solicitud AND p.estado) AS genero_prestamo
FROM solicitud_prestamo s
JOIN objeto o           ON o.id_objeto = s.id_objeto
JOIN categoria_objeto c ON c.id_categoria = o.id_categoria
JOIN estado_solicitud e ON e.id_estado_solicitud = s.id_estado_solicitud
WHERE s.estado;

-- Sanciones (categoría del objeto del préstamo asociado, si lo hay)
CREATE OR REPLACE VIEW vw_dash_sanciones AS
SELECT sa.fecha_inicio                                AS fecha,
       date_trunc('month', sa.fecha_inicio)::date     AS mes,
       COALESCE(c.nombre, 'Sin préstamo asociado')    AS categoria,
       sa.motivo,
       (sa.fecha_fin - sa.fecha_inicio)               AS dias_sancion
FROM sancion sa
LEFT JOIN prestamo p            ON p.id_prestamo = sa.id_prestamo
LEFT JOIN solicitud_prestamo s  ON s.id_solicitud = p.id_solicitud
LEFT JOIN objeto o              ON o.id_objeto = s.id_objeto
LEFT JOIN categoria_objeto c    ON c.id_categoria = o.id_categoria
WHERE sa.estado;

-- KPIs agregados por mes y categoría (fuente compacta para Power BI y para validar)
CREATE OR REPLACE VIEW vw_kpi_mensual AS
WITH pr AS (
  SELECT mes, categoria, COUNT(*) AS prestamos,
         COUNT(*) FILTER (WHERE devuelto) AS devueltos,
         COUNT(*) FILTER (WHERE devuelto_a_tiempo) AS devueltos_a_tiempo,
         COALESCE(SUM(dias_duracion), 0) AS suma_dias_duracion
  FROM vw_dash_prestamos GROUP BY mes, categoria),
so AS (
  SELECT mes, categoria, COUNT(*) AS solicitudes,
         COUNT(*) FILTER (WHERE genero_prestamo) AS solicitudes_con_prestamo
  FROM vw_dash_solicitudes GROUP BY mes, categoria)
SELECT COALESCE(pr.mes, so.mes) AS mes, COALESCE(pr.categoria, so.categoria) AS categoria,
       COALESCE(pr.prestamos, 0) AS prestamos, COALESCE(pr.devueltos, 0) AS devueltos,
       COALESCE(pr.devueltos_a_tiempo, 0) AS devueltos_a_tiempo,
       COALESCE(pr.suma_dias_duracion, 0) AS suma_dias_duracion,
       COALESCE(so.solicitudes, 0) AS solicitudes,
       COALESCE(so.solicitudes_con_prestamo, 0) AS solicitudes_con_prestamo
FROM pr FULL JOIN so ON so.mes = pr.mes AND so.categoria = pr.categoria;

-- KPIs globales (una fila) para validación rápida
CREATE OR REPLACE VIEW vw_kpi_global AS
SELECT SUM(prestamos) AS kpi1_prestamos,
       ROUND(100.0 * SUM(devueltos_a_tiempo) / NULLIF(SUM(devueltos), 0), 2) AS kpi2_tasa_devolucion_a_tiempo,
       ROUND(SUM(suma_dias_duracion) / NULLIF(SUM(devueltos), 0), 2)          AS kpi3_duracion_media_dias,
       ROUND(100.0 * SUM(solicitudes_con_prestamo) / NULLIF(SUM(solicitudes), 0), 2) AS kpi4_tasa_conversion
FROM vw_kpi_mensual;

-- Dimensión de categorías (para el segmentador de Power BI)
CREATE OR REPLACE VIEW vw_dim_categoria AS
SELECT nombre AS categoria, descripcion FROM categoria_objeto WHERE estado
UNION ALL SELECT 'Sin préstamo asociado', 'Sanciones sin préstamo vinculado';
