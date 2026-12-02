"""Generador de datos SINTÉTICOS verosímiles para medir rendimiento (actividad ABET RA1).

Amplía la semilla (no la reemplaza) con estudiantes, objetos, solicitudes, préstamos,
devoluciones, calificaciones y sanciones distribuidos entre ENERO-2025 y NOVIEMBRE-2026.
Todos los nombres se combinan al azar desde listas genéricas: NO son personas reales.
Determinista (semilla aleatoria fija) para que las mediciones sean reproducibles.

Uso:  python scripts/generar_datos_sinteticos.py --prestamos 15000
      (DATABASE_URL se toma del .env / variable de entorno, igual que la API)
"""
import argparse
import random
import sys
import pathlib
from datetime import date, datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from psycopg2.extras import execute_values  # noqa: E402

from app.db.session import motor  # noqa: E402

NOMBRES = ["Alejandro", "Natalia", "Kevin", "Mariana", "Esteban", "Luisa", "Brayan", "Gabriela", "Óscar", "Juliana",
           "Samuel", "Tatiana", "Nicolás", "Verónica", "Emmanuel", "Carolina", "Iván", "Melissa", "Jorge", "Lina",
           "Ricardo", "Ximena", "David", "Adriana", "Hugo", "Manuela", "Fabián", "Salomé", "Tomás", "Yuliana"]
APELLIDOS = ["Acosta", "Barrios", "Cabrera", "Díaz", "Escobar", "Fuentes", "Guerrero", "Hoyos", "Ibarra", "Jaramillo",
             "Luna", "Molina", "Núñez", "Ospina", "Peña", "Quintero", "Rueda", "Salazar", "Toro", "Urrea",
             "Valencia", "Zapata", "Arango", "Bedoya", "Cuello", "Durán", "Galvis", "Mejía", "Polo", "Suárez"]
OBJETOS = {1: ["Calculadora Casio fx-570", "Calculadora HP 50g", "Calculadora TI-84"],
           2: ["Física de Serway", "Álgebra de Baldor", "Química de Chang", "Cálculo de Larson"],
           3: ["Cargador USB-C 65W", "Cargador Dell 90W", "Cargador iPhone 20W"],
           4: ["Portátil Lenovo IdeaPad", "Tableta Samsung Tab A", "Portátil HP 240"],
           5: ["Audífonos Sony WH-CH520", "Diadema Logitech H390", "Audífonos Xiaomi Buds"],
           6: ["Bata de laboratorio talla M", "Gafas de seguridad", "Kit de disección"],
           7: ["Juego de escuadras", "Compás Staedtler", "Regla T 60 cm"],
           8: ["Balón de fútbol", "Raqueta de tenis", "Juego de conos"],
           9: ["Guitarra acústica", "Teclado Yamaha", "Flauta dulce"],
           10: ["Mouse inalámbrico", "Adaptador HDMI", "Memoria USB 64GB"]}
# Popularidad relativa de cada categoría (para que los gráficos no sean planos)
PESO_CATEGORIA = {1: 14, 2: 12, 3: 16, 4: 9, 5: 8, 6: 7, 7: 6, 8: 10, 9: 4, 10: 14}
MENSAJES = ["Lo necesito para un parcial", "Para estudiar en grupo", "Para una exposición", "Para un laboratorio",
            "Para un trabajo final", "Para práctica deportiva"]
MOTIVOS = ["Devolución tardía", "Objeto devuelto con desgaste", "Incumplimiento de horario de entrega"]
HASH_ESTUDIANTE = "$2b$12$UWPN5ujVE5wven/vqvFc2uXQJaWyyiuarPSufOmbr.3fzFL7DO1kS"  # Estudiante123*
INICIO, FIN = date(2025, 1, 1), date(2026, 11, 30)
HOY = date(2026, 12, 1)


def factor_mes(d: date) -> float:
    """Estacionalidad académica: más préstamos en parciales/finales, menos en vacaciones."""
    return {1: 0.3, 2: 0.9, 3: 1.2, 4: 1.3, 5: 1.4, 6: 0.5, 7: 0.4, 8: 1.0, 9: 1.2, 10: 1.4, 11: 1.3, 12: 0.4}[d.month]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prestamos", type=int, default=15000, help="préstamos aproximados a generar")
    ap.add_argument("--estudiantes", type=int, default=300)
    ap.add_argument("--objetos", type=int, default=1200)
    ap.add_argument("--semilla", type=int, default=2026)
    a = ap.parse_args()
    rnd = random.Random(a.semilla)
    con = motor.raw_connection()
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM usuario WHERE correo LIKE '%%@sint.uni.edu.co'")
    if cur.fetchone()[0]:
        print("Ya existen datos sintéticos (correos @sint.uni.edu.co). No se duplican.")
        return
    cur.execute("SELECT id_rol FROM rol WHERE nombre='estudiante'")
    rol_est = cur.fetchone()[0]

    # Estudiantes sintéticos
    filas = []
    for i in range(a.estudiantes):
        n, ap1 = rnd.choice(NOMBRES), rnd.choice(APELLIDOS)
        filas.append((n, ap1, f"est{i + 1:04d}@sint.uni.edu.co", f"S{2025000 + i + 1}", None,
                      HASH_ESTUDIANTE, rol_est, rnd.randint(1, 10)))
    est_ids = [r[0] for r in execute_values(cur, """INSERT INTO usuario (nombres, apellidos, correo, codigo_estudiantil,
        telefono, contrasena_hash, id_rol, id_programa) VALUES %s RETURNING id_usuario""", filas, fetch=True)]
    cur.execute("SELECT id_usuario FROM usuario WHERE id_rol=%s AND correo NOT LIKE '%%@sint.uni.edu.co'", (rol_est,))
    est_ids += [r[0] for r in cur.fetchall()]

    # Objetos
    cats = list(PESO_CATEGORIA)
    filas = []
    for i in range(a.objetos):
        c = rnd.choices(cats, weights=[PESO_CATEGORIA[k] for k in cats])[0]
        filas.append((f"OBJ-S{i + 1:05d}", rnd.choice(OBJETOS[c]), "Objeto sintético para pruebas de volumen",
                      c, rnd.choice([1, 2, 3, 4]), rnd.choice(est_ids), True))
    obj = execute_values(cur, """INSERT INTO objeto (codigo, nombre, descripcion, id_categoria, id_condicion,
        id_propietario, disponible) VALUES %s RETURNING id_objeto, id_propietario""", filas, fetch=True)

    # Solicitudes: se reparten por día con estacionalidad; ~75 % termina en préstamo
    dias = [(INICIO + timedelta(d)) for d in range((FIN - INICIO).days + 1)]
    pesos = [factor_mes(d) * (0.35 if d.weekday() >= 5 else 1.0) for d in dias]
    n_sol = int(a.prestamos / 0.75)
    sols, meta = [], []
    for i in range(n_sol):
        d = rnd.choices(dias, weights=pesos)[0]
        id_obj, id_prop = rnd.choice(obj)
        id_sol = rnd.choice(est_ids)
        while id_sol == id_prop:
            id_sol = rnd.choice(est_ids)
        dur = rnd.choice([3, 5, 7, 7, 7, 10, 14])
        u = rnd.random()
        estado = 2 if u < 0.75 else (3 if u < 0.87 else (4 if u < 0.95 else 1))  # Aprobada/Rechazada/Cancelada/Pendiente
        sols.append((f"SOL-S{i + 1:06d}", id_obj, id_sol, estado, d, d + timedelta(dur), rnd.choice(MENSAJES),
                     datetime.combine(d - timedelta(rnd.randint(0, 3)), datetime.min.time()) + timedelta(hours=rnd.randint(7, 20))))
        meta.append((d, dur, estado, id_sol, id_prop))
    sol_ids = [r[0] for r in execute_values(cur, """INSERT INTO solicitud_prestamo (codigo, id_objeto, id_solicitante,
        id_estado_solicitud, fecha_inicio_deseada, fecha_fin_deseada, mensaje, creado) VALUES %s RETURNING id_solicitud""",
        sols, fetch=True, page_size=2000)]

    # Préstamos de las solicitudes aprobadas
    pres, pres_meta = [], []
    for id_s, (d, dur, estado, id_sol, id_prop) in zip(sol_ids, meta):
        if estado != 2:
            continue
        fp = datetime.combine(d, datetime.min.time()) + timedelta(hours=rnd.randint(7, 18), minutes=rnd.choice([0, 15, 30, 45]))
        pres.append((id_s, fp, d + timedelta(dur), rnd.choice([5, 6]), rnd.choice(["Entregado en Biblioteca Central",
                     "Entregado en Bienestar", "Entregado en cafetería bloque B"])))
        pres_meta.append((fp, d + timedelta(dur), id_sol, id_prop))
    pres_ids = [r[0] for r in execute_values(cur, """INSERT INTO prestamo (id_solicitud, fecha_prestamo,
        fecha_devolucion_esperada, id_condicion_entrega, observaciones) VALUES %s RETURNING id_prestamo""",
        pres, fetch=True, page_size=2000)]

    # Devoluciones (~82 % a tiempo), calificaciones y sanciones
    devs, cals, sans = [], [], []
    for id_p, (fp, esperada, id_sol, id_prop) in zip(pres_ids, pres_meta):
        u = rnd.random()
        if u < 0.82:
            fd = datetime.combine(esperada - timedelta(rnd.randint(0, 2)), datetime.min.time()) + timedelta(hours=rnd.randint(8, 18))
            fd = max(fd, fp + timedelta(hours=4))
        else:
            fd = datetime.combine(esperada + timedelta(rnd.choice([1, 1, 2, 3, 5, 8])), datetime.min.time()) + timedelta(hours=rnd.randint(8, 18))
        if fd.date() >= HOY and rnd.random() < 0.9:   # aún no devuelto: queda activo o vencido
            continue
        if fd.date() >= HOY:
            fd = datetime.combine(HOY - timedelta(1), datetime.min.time()) + timedelta(hours=10)
        tarde = fd.date() > esperada
        cond = rnd.choices([5, 6, 7, 8], weights=[60, 25, 12, 3])[0]
        devs.append((id_p, fd, cond, "Devuelto con retraso" if tarde else "Devuelto a tiempo"))
        if rnd.random() < 0.6:
            cals.append((id_p, id_sol, id_prop, rnd.choices([5, 4, 3, 2, 1], weights=[45, 30, 15, 7, 3])[0], "Calificación sintética"))
        if tarde and rnd.random() < 0.45:
            ini = fd.date() + timedelta(1)
            sans.append((f"SAN-S{len(sans) + 1:06d}", id_sol, id_p, rnd.choice(MOTIVOS), ini, ini + timedelta(rnd.choice([7, 15, 30]))))
    execute_values(cur, """INSERT INTO devolucion (id_prestamo, fecha_devolucion, id_condicion_devolucion, observaciones)
        VALUES %s""", devs, page_size=2000)
    execute_values(cur, """INSERT INTO calificacion (id_prestamo, id_evaluador, id_evaluado, puntaje, comentario)
        VALUES %s""", cals, page_size=2000)
    execute_values(cur, """INSERT INTO sancion (codigo, id_usuario, id_prestamo, motivo, fecha_inicio, fecha_fin)
        VALUES %s""", sans, page_size=2000)
    con.commit()
    cur.execute("ANALYZE")
    con.commit()
    print(f"Generados: {len(est_ids)} estudiantes (total), {len(obj)} objetos, {len(sol_ids)} solicitudes, "
          f"{len(pres_ids)} préstamos, {len(devs)} devoluciones, {len(cals)} calificaciones, {len(sans)} sanciones.")
    con.close()


if __name__ == "__main__":
    main()
