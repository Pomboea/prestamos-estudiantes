# Actividad de medición ABET RA1 (COM11): Tablero, Reportes y App móvil

> Rama `feature/abet-ra1`. Esta rama amplía presU con tres módulos sin crear un proyecto nuevo:
> **Tablero** (Power BI más un tablero de respaldo), **Reportes** (PDF, Excel y correo) y **versión móvil** (APK con Capacitor).
> La documentación técnica de apoyo está en [`docs/abet-ra1/`](docs/abet-ra1/).

## Qué se agregó

| Módulo | Backend (FastAPI) | Frontend (SvelteKit) | Base de datos |
|---|---|---|---|
| Tablero | `GET /api/dashboard/filtros`, `GET /api/dashboard/datos` (4 KPIs y 6 gráficos) | `/tablero`: `<iframe>` de Power BI (`VITE_POWERBI_URL`) más un tablero de respaldo con 4 KPIs, 6 gráficos de barras o circulares y 2 filtros | Vistas `vw_dash_prestamos`, `vw_dash_solicitudes`, `vw_dash_sanciones`, `vw_kpi_mensual`, `vw_kpi_global` y `vw_dim_categoria` (agregadas, sin datos personales) |
| Reportes | `GET /api/reportes/opciones`, `GET /api/reportes/prestamos` (paginado), `GET /api/reportes/prestamos/pdf`, `GET /api/reportes/prestamos/excel`, `POST /api/reportes/prestamos/enviar-correo` | `/reportes`: 6 criterios (rango de fechas obligatorio, estado, categoría, programa y texto), tabla paginada, botones PDF, Excel y correo | Consulta de 8 tablas (`prestamo ⋈ solicitud_prestamo ⋈ objeto ⋈ categoria_objeto ⋈ usuario×2 ⋈ programa_academico ⋈ condicion_objeto ⟕ devolucion`) e índices nuevos |
| Móvil | CORS para `https://localhost` | Capacitor 9 (`presU/android`), token en almacenamiento seguro (Android Keystore), descargas con Filesystem y FileOpener, URL de la API configurable | — |

Los permisos de los módulos nuevos están en `moduloxrol` y se crean con `api-fastapi/sql/abet_ra1.sql`. Ese script es idempotente y lo aplica `python -m app.db.inicializar` en cada arranque, así que una BD existente, local o en la nube, se actualiza sola.

| Rol | Tablero | Reportes |
|---|---|---|
| admin | Sí | Todos los préstamos. Envía a cualquier correo |
| coordinador | Sí (solo lectura) | Todos los préstamos (solo lectura). Envía a cualquier correo |
| estudiante | No (403) | Solo sus préstamos, como solicitante o como propietario. Solo puede enviarse el reporte a su propio correo |

Usuarios de prueba:
- `admin@uni.edu.co` / `Admin123*`
- `patricia.restrepo@uni.edu.co` y `hernan.villa@uni.edu.co` / `Coordinador123*`
- `ana@uni.edu.co` y `carlos@uni.edu.co` / `Estudiante123*`

## Instalación y ejecución local

```bash
# 1) PostgreSQL: cree las BD 'prestamos' y 'prestamos_test'. MySQL: 'prestamos_aux' y 'prestamos_aux_test'.
# 2) API FastAPI
cd api-fastapi
python -m venv .venv && .venv\Scripts\activate        # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env                                 # ajuste DATABASE_URL, SECRET_KEY y SMTP_*
python -m app.db.inicializar                           # esquema + semilla + ampliación ABET (idempotente)
python scripts/generar_datos_sinteticos.py --prestamos 15000   # OPCIONAL: volumen sintético para medir
uvicorn app.main:app --reload --port 8000              # Swagger: http://localhost:8000/docs
# 3) API Express
cd ../api-express && npm install && copy .env.example .env && npm start   # puerto 3000
# 4) Frontend
cd ../presU && npm install && npm run dev               # http://localhost:5173
```

En Windows también sirve `iniciar-todo.bat`.

## Variables de entorno (sin secretos en el repositorio)

| Archivo | Variables nuevas |
|---|---|
| `api-fastapi/.env.example` | `REPORTE_MAX_FILAS` (10000), `REPORTE_MAX_FILAS_PAGINA` (100), `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS` (`starttls`, `ssl` o `none`), `SMTP_TIMEOUT` |
| `api-express/.env.example` | Sin variables nuevas. `CORS_ORIGINS` debe aceptar `https://localhost` para la app móvil (igual en FastAPI; en producción use una lista, no `*`) |
| `presU/.env.example` | `VITE_POWERBI_URL` (URL del `src` del iframe de Power BI) |
| `presU/.env.movil` | URL HTTPS de las API para compilar el APK. No tiene secretos |

**Correo en producción.** Ponga credenciales reales solo como variables de entorno, en el panel de Render o en el `.env` local, nunca en el código. Ejemplo con Gmail:
1. Active la verificación en 2 pasos.
2. Cree una contraseña de aplicación.
3. Configure: `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_TLS=starttls`, `SMTP_USER=cuenta@gmail.com`, `SMTP_PASSWORD=<contraseña de aplicación>`, `SMTP_FROM=cuenta@gmail.com`.

Para probar sin Internet, levante un servidor SMTP de prueba (por ejemplo `python -m aiosmtpd -n -l 127.0.0.1:1025`, o [Mailpit](https://mailpit.axllent.org/) que además ofrece un buzón web en `http://127.0.0.1:8025`) y configure `SMTP_HOST=127.0.0.1`, `SMTP_PORT=1025` y `SMTP_TLS=none`.

## Tablero (Power BI)

1. Exporte las vistas a CSV con `python scripts/exportar_powerbi.py --salida datos_powerbi`. Se recomienda 1 vez al día.
2. Arme el `.pbix` siguiendo `docs/abet-ra1/GUIA_POWERBI.md`, que explica las medidas DAX, los 6 visuales y los 2 segmentadores.
3. Publique el informe y copie la URL del iframe en `presU/.env` como `VITE_POWERBI_URL=...`.
4. Mientras no exista esa URL, la pestaña **Tablero de respaldo en la app** muestra los mismos KPIs, gráficos y filtros calculados por la API.

**Este respaldo no reemplaza el archivo `.pbix` ni la publicación en Power BI que pide la guía.**

## Reportes

- La búsqueda es paginada: máximo 100 filas por página.
- Cada documento admite como máximo `REPORTE_MAX_FILAS` filas. Si la consulta tiene más, la API responde **413** y pide acotar el rango.
- El correo es **asíncrono** por defecto (`BackgroundTasks`): la API responde 202 y envía después.
- La consulta SQL está documentada en `api-fastapi/app/services/consulta_prestamos.py`.
- Medición de referencia (servidor local, mediana de 5): 10 000 filas se generan en **2,2 s (PDF, 1,6 MB, ~270 páginas)** y **3,0 s (Excel, 0,95 MB)**. Ver `docs/abet-ra1/mediciones/LEEME.md`.

## App móvil (APK)

Las instrucciones reproducibles están en `docs/abet-ra1/COMO_COMPILAR.md`. En resumen:

```bash
cd presU
npm run build:movil              # vite build --mode movil + cap sync android
cd android && gradlew assembleDebug   # requiere JDK 21 y Android SDK 37 (o abrir la carpeta android/ en Android Studio)
# APK: presU/android/app/build/outputs/apk/debug/app-debug.apk
```

## Pruebas

```bash
cd api-fastapi && pytest -v        # 43 pruebas (27 nuevas en tests/test_abet_ra1.py: reportes, tablero, roles, correo, KPIs, paginación PDF)
cd api-express && npm test         # 7 pruebas
python scripts/validar_kpis.py --csv datos_powerbi --salida validacion_kpis.csv   # KPI: API = SQL = CSV
python scripts/medir_rendimiento.py --api http://127.0.0.1:8001 --salida mediciones # requiere API con REPORTE_MAX_FILAS alto
python scripts/medir_criterio_10000.py --salida mediciones   # criterio: 10 000 filas < 5 s y 10 039 → 413
python scripts/medir_correo.py --salida mediciones           # correo síncrono vs asíncrono
```

La matriz de pruebas completa, con los resultados, está en `docs/abet-ra1/matriz_pruebas.md`.

---

# Sistema web de préstamos de objetos entre estudiantes universitarios — Parcial I

Proyecto con **dos APIs y dos bases de datos**:

| Componente | Tecnología | Carpeta | Puerto local |
|---|---|---|---|
| BD principal (17 tablas) + API principal con JWT | PostgreSQL + FastAPI | `api-fastapi/` | 8000 |
| BD auxiliar (4 tablas) + API auxiliar | MySQL + Express (Node.js) | `api-express/` | 3000 |

La API Express **acepta el mismo token JWT** que emite FastAPI (comparten `SECRET_KEY`).

## Estructura
```
prestamos-estudiantes/
├── RESUMEN.md / Resumen_propuesta.docx   # Punto 0: resumen de la propuesta
├── GUIA_EXPOSICION.md                    # Qué mostrar en la exposición
├── render.yaml                           # Blueprint de despliegue en Render
├── docs/  (DESPLIEGUE.md, diagramas ER .mmd y .png)
├── api-fastapi/
│   ├── app/ core/(config, security) db/(session, inicializar) models/ schemas/ routers/(auth, crud, recursos, flujo) main.py
│   ├── sql/ schema.sql  seed.sql  verificar.sql
│   ├── tests/ (pytest)   requests.http   Dockerfile   docker-compose.yml   .env.example
└── api-express/
    ├── src/ app.js server.js db.js inicializar.js middleware/auth.js routes/(crud.js, index.js)
    ├── sql/ schema.sql  seed.sql  verificar.sql
    ├── tests/ (node:test + supertest)   requests.http   Dockerfile   docker-compose.yml   .env.example
```

## Requisitos del parcial en TODAS las tablas
| Requisito | PostgreSQL | MySQL |
|---|---|---|
| Llave primaria | `SERIAL PRIMARY KEY` | `INT AUTO_INCREMENT PRIMARY KEY` |
| Campos únicos | `UNIQUE` (nombre, correo, código, …) | `UNIQUE` |
| `estado` | `BOOLEAN DEFAULT TRUE` | `BOOLEAN DEFAULT 1` |
| `creado` | `DEFAULT CURRENT_TIMESTAMP` + trigger que impide cambiarlo | `DEFAULT CURRENT_TIMESTAMP` + trigger |
| `actualizado` | trigger `BEFORE UPDATE` (`fn_auditoria_actualizado`) | `ON UPDATE CURRENT_TIMESTAMP` |

- **DELETE** nunca borra físicamente: hace `estado = false`.
- **GET** lista solo `estado = true` (el admin puede usar `?incluir_inactivos=true`); un `PUT` con `{"estado": true}` reactiva.
- El cliente **nunca envía** `creado`/`actualizado`.
- Verificación: `api-fastapi/sql/verificar.sql` y `api-express/sql/verificar.sql`.

## Usuarios de prueba (API FastAPI)
| Rol | Correo | Contraseña |
|---|---|---|
| admin | admin@uni.edu.co | Admin123* |
| coordinador | patricia.restrepo@uni.edu.co | Coordinador123* |
| coordinador | hernan.villa@uni.edu.co | Coordinador123* |
| estudiante | ana@uni.edu.co | Estudiante123* |
| estudiante | carlos@uni.edu.co | Estudiante123* |

## Ejecución local SIN Docker (Windows)
### 1. API FastAPI + PostgreSQL
```powershell
cd api-fastapi
# Crear la base (use su usuario/clave de PostgreSQL)
psql -U postgres -c "CREATE DATABASE prestamos"
psql -U postgres -d prestamos -f sql/schema.sql
psql -U postgres -d prestamos -f sql/seed.sql
# Entorno Python 3.12
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env      # edite DATABASE_URL, p. ej. postgresql+psycopg2://postgres:SU_CLAVE@localhost:5432/prestamos
uvicorn app.main:app --reload
```
Swagger: http://localhost:8000/docs → botón **Authorize** (username = correo, password = contraseña).

### 2. API Express + MySQL
```powershell
cd api-express
mysql -u root -p -e "CREATE DATABASE prestamos_aux CHARACTER SET utf8mb4"
mysql -u root -p prestamos_aux < sql/schema.sql
mysql -u root -p prestamos_aux < sql/seed.sql
npm install
copy .env.example .env      # edite DB_USER, DB_PASSWORD y la MISMA SECRET_KEY de FastAPI
npm run dev
```
> Sin MySQL instalado puede usar XAMPP/MariaDB o Docker (abajo).

### Pruebas automáticas
```powershell
# FastAPI (usa la BD prestamos_test; créela antes: psql -U postgres -c "CREATE DATABASE prestamos_test")
set DATABASE_URL=postgresql+psycopg2://postgres:SU_CLAVE@localhost:5432/prestamos_test
pytest -v
# Express (usa la BD prestamos_aux_test; créela antes)
npm test
```

## Ejecución local CON Docker
```bash
cd api-fastapi && docker compose up --build    # API en :8000, PostgreSQL en :5433
cd api-express && docker compose up --build    # API en :3000, MySQL en :3307
```
Las tablas y datos semilla se crean solos al arrancar si la BD está vacía.

## Despliegue
Ver [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) (Render Blueprint con `render.yaml`, alternativa Railway; MySQL en Railway/Aiven).

## Endpoints — API FastAPI (101 operaciones, ver /docs)
**Autenticación:** `POST /auth/registro`, `POST /auth/login` (formulario OAuth2), `POST /auth/login-json`, `GET /auth/yo`

**CRUD (17 tablas)** — cada recurso tiene `GET /recurso`, `GET /recurso/{id}`, `POST /recurso`, `PUT /recurso/{id}`, `DELETE /recurso/{id}` (lógico):
`/roles`, `/modulos`, `/moduloxrol`, `/usuarios`, `/facultades`, `/programas`, `/categorias`, `/condiciones`, `/objetos`, `/imagenes`, `/estados-solicitud`, `/solicitudes`, `/prestamos`, `/devoluciones`, `/calificaciones`, `/notificaciones`, `/sanciones`

**Flujo de negocio:**
| Método | Ruta | Descripción |
|---|---|---|
| GET | /flujo/objetos-disponibles | Objetos activos y disponibles (`?id_categoria=`) |
| POST | /flujo/publicar-objeto | Publicar objeto propio |
| POST | /flujo/solicitar | Solicitar préstamo (valida disponibilidad, que no sea propio, sanciones) |
| POST | /flujo/solicitudes/{id}/decision | Propietario aprueba/rechaza `{"aprobar": true}` |
| POST | /flujo/solicitudes/{id}/prestar | Registra el préstamo → objeto **no disponible** |
| POST | /flujo/prestamos/{id}/devolver | Registra devolución y condición → objeto **disponible**; sanción si hay retraso |
| GET | /flujo/mis-prestamos | Préstamos como prestador o prestatario |
| GET | /flujo/mis-solicitudes · /flujo/solicitudes-recibidas · /flujo/mis-notificaciones | Consultas personales |

**Seguridad:** sin token o token inválido/expirado → **401**; rol sin permiso en `moduloxrol` → **403** (p. ej. un estudiante en `/roles`); un estudiante solo edita/elimina sus propios objetos (403 si no); duplicado en campo único → **409**; validación → **422**.

## Endpoints — API Express (`/api`)
| Recurso | GET (lista / id) | POST / PUT / DELETE |
|---|---|---|
| /api/puntos-entrega | público | token rol **admin** |
| /api/horarios | público | token rol **admin** |
| /api/tipos-incidencia | público | token rol **admin** |
| /api/reportes-incidencia | token | token (el estudiante solo modifica sus reportes) |

Además: `GET /salud`. Errores: 401, 403, 404, 409 (duplicado/FK), 422 (validación con express-validator).

## Diagrama ER — PostgreSQL (principal)
![ER PostgreSQL](docs/er_postgres.png)

Todas las tablas además tienen `estado`, `creado` y `actualizado` (se omiten en algunas cajas por espacio). Tablas: rol, modulo, moduloxrol, usuario, facultad, programa_academico, categoria_objeto, condicion_objeto, objeto, imagen_objeto, estado_solicitud, solicitud_prestamo, prestamo, devolucion, calificacion, notificacion, sancion.

```mermaid
erDiagram
  rol ||--o{ usuario : tiene
  rol ||--o{ moduloxrol : permisos
  modulo ||--o{ moduloxrol : permisos
  facultad ||--o{ programa_academico : agrupa
  programa_academico ||--o{ usuario : cursa
  usuario ||--o{ objeto : publica
  categoria_objeto ||--o{ objeto : clasifica
  condicion_objeto ||--o{ objeto : condicion_actual
  objeto ||--o{ imagen_objeto : fotos
  objeto ||--o{ solicitud_prestamo : solicitado
  usuario ||--o{ solicitud_prestamo : solicita
  estado_solicitud ||--o{ solicitud_prestamo : estado
  solicitud_prestamo ||--o| prestamo : genera
  condicion_objeto ||--o{ prestamo : entrega
  prestamo ||--o| devolucion : cierra
  condicion_objeto ||--o{ devolucion : recibe
  prestamo ||--o{ calificacion : evalua
  usuario ||--o{ calificacion : evaluador_evaluado
  usuario ||--o{ notificacion : recibe
  usuario ||--o{ sancion : sancionado
  prestamo ||--o{ sancion : origina
  rol { int id_rol PK
        varchar nombre UK
        boolean estado
        timestamp creado
        timestamp actualizado }
  modulo { int id_modulo PK
        varchar nombre UK
        varchar ruta UK
        boolean estado }
  moduloxrol { int id_moduloxrol PK
        int id_rol FK
        int id_modulo FK
        boolean puede_leer
        boolean puede_crear
        boolean puede_actualizar
        boolean puede_eliminar
        boolean estado }
  usuario { int id_usuario PK
        varchar correo UK
        varchar codigo_estudiantil UK
        varchar contrasena_hash
        int id_rol FK
        int id_programa FK
        boolean estado }
  objeto { int id_objeto PK
        varchar codigo UK
        varchar nombre
        int id_categoria FK
        int id_condicion FK
        int id_propietario FK
        boolean disponible
        boolean estado }
  solicitud_prestamo { int id_solicitud PK
        varchar codigo UK
        int id_objeto FK
        int id_solicitante FK
        int id_estado_solicitud FK
        date fecha_inicio_deseada
        date fecha_fin_deseada }
  prestamo { int id_prestamo PK
        int id_solicitud FK,UK
        date fecha_devolucion_esperada
        int id_condicion_entrega FK }
  devolucion { int id_devolucion PK
        int id_prestamo FK,UK
        int id_condicion_devolucion FK }
```

## Diagrama ER — MySQL (auxiliar)
![ER MySQL](docs/er_mysql.png)

```mermaid
erDiagram
  punto_entrega ||--o{ horario_atencion : atiende
  punto_entrega ||--o{ reporte_incidencia : lugar
  tipo_incidencia ||--o{ reporte_incidencia : clasifica
  punto_entrega { int id_punto PK
        varchar codigo UK
        varchar nombre UK
        varchar ubicacion
        varchar sede
        boolean estado
        timestamp creado
        timestamp actualizado }
  horario_atencion { int id_horario PK
        int id_punto FK
        tinyint dia_semana "UK(id_punto,dia_semana)"
        time hora_apertura
        time hora_cierre
        boolean estado
        timestamp creado
        timestamp actualizado }
  tipo_incidencia { int id_tipo PK
        varchar nombre UK
        enum gravedad
        boolean estado
        timestamp creado
        timestamp actualizado }
  reporte_incidencia { int id_reporte PK
        varchar codigo UK
        int id_tipo FK
        int id_punto FK
        int id_prestamo "ref BD principal"
        int id_usuario_reporta "ref BD principal"
        boolean resuelto
        boolean estado
        timestamp creado
        timestamp actualizado }
```

---

# Taller 1 – Corte 2: Frontend SvelteKit + APIs

Esta versión adapta el proyecto a la estructura del documento **"CRUD SvelteKit + FastAPI"** y a los requisitos del Taller 1.
El documento completo está en `Taller1_Corte2_Documentacion.docx`.

## Cambios principales
- **APIs**: todas las rutas de FastAPI quedan en `/api/<recurso>/` (con barra final, como en el documento CRUD). Hay dos endpoints nuevos:
  - `GET /api/auth/mis-modulos`: devuelve el menú del rol desde `moduloxrol`.
  - `GET /api/auth/directorio`: devuelve nombres para mostrar en lugar de IDs.
- **Roles**: hay 3 roles, `admin`, `coordinador` y `estudiante`. Los permisos por módulo se leen de la base de datos.
- **Datos**: 20 registros en las tablas principales y 10 en las secundarias (generados con `herramientas/generar_seed.py`).
- **`presU/`** (nombre del proyecto frontend; en `package.json` es `"name": "presu"` porque npm exige minúsculas): proyecto SvelteKit (`npx sv create`, plantilla minimal, JavaScript) con la misma estructura de la imagen del docente:
  - `src/lib/assets/`, `src/lib/components/` (10 componentes reutilizables: Navbar, Footer, Header, Card, Boton, Alerta, Cargando, Insignia, CampoFormulario, DataTable) y `src/lib/index.js` (sesión compartida).
  - `src/lib/services/`: solo `api_<recurso>.js`, uno por tabla (21). Cada uno es autocontenido: su propio `URL_BASE`, `encabezados()` (JWT) y `procesarRespuesta`, más `obtenerX`, `obtenerXPorId`, `crearX`, `actualizarX`, `eliminarX`. El login vive en `api_usuario.js` y el flujo de préstamo en `api_solicitud.js` / `api_prestamo.js`.
  - `src/routes/+layout.svelte` (Navbar, `<slot />`, Footer, protección por rol) y `src/routes/+page.svelte` (inicio).
  - `src/routes/<modulo>/+page.svelte`: una carpeta por módulo con solo `+page.svelte`, que trae su propio CRUD como en el documento (`cargarX`, `limpiarFormulario`, `guardarX`, `prepararEdicion`, `borrarX`, `idEditando`, `confirm()`), con DataTables.

```
presU/src/
├── lib/
│   ├── assets/
│   │   └── favicon.png
│   ├── components/
│   │   ├── Alerta.svelte
│   │   ├── Boton.svelte
│   │   ├── CampoFormulario.svelte
│   │   ├── Card.svelte
│   │   ├── Cargando.svelte
│   │   ├── DataTable.svelte
│   │   ├── Footer.svelte
│   │   ├── Header.svelte
│   │   ├── Insignia.svelte
│   │   └── Navbar.svelte
│   ├── services/
│   │   ├── api_calificacion.js
│   │   ├── api_categoria.js
│   │   ├── api_condicion.js
│   │   ├── api_devolucion.js
│   │   ├── api_estado_solicitud.js
│   │   ├── api_facultad.js
│   │   ├── api_horario.js
│   │   ├── api_imagen.js
│   │   ├── api_modulo.js
│   │   ├── api_moduloxrol.js
│   │   ├── api_notificacion.js
│   │   ├── api_objeto.js
│   │   ├── api_prestamo.js
│   │   ├── api_programa.js
│   │   ├── api_punto_entrega.js
│   │   ├── api_reporte_incidencia.js
│   │   ├── api_rol.js
│   │   ├── api_sancion.js
│   │   ├── api_solicitud.js
│   │   ├── api_tipo_incidencia.js
│   │   └── api_usuario.js
│   └── index.js
├── routes/
│   ├── calificaciones/
│   │   └── +page.svelte
│   ├── categorias/
│   │   └── +page.svelte
│   ├── condiciones/
│   │   └── +page.svelte
│   ├── devoluciones/
│   │   └── +page.svelte
│   ├── estados-solicitud/
│   │   └── +page.svelte
│   ├── facultades/
│   │   └── +page.svelte
│   ├── horarios/
│   │   └── +page.svelte
│   ├── imagenes/
│   │   └── +page.svelte
│   ├── login/
│   │   └── +page.svelte
│   ├── modulos/
│   │   └── +page.svelte
│   ├── moduloxrol/
│   │   └── +page.svelte
│   ├── notificaciones/
│   │   └── +page.svelte
│   ├── objetos/
│   │   └── +page.svelte
│   ├── prestamos/
│   │   └── +page.svelte
│   ├── programas/
│   │   └── +page.svelte
│   ├── puntos-entrega/
│   │   └── +page.svelte
│   ├── reportes-incidencia/
│   │   └── +page.svelte
│   ├── roles/
│   │   └── +page.svelte
│   ├── sanciones/
│   │   └── +page.svelte
│   ├── solicitudes/
│   │   └── +page.svelte
│   ├── tipos-incidencia/
│   │   └── +page.svelte
│   ├── usuarios/
│   │   └── +page.svelte
│   ├── +layout.svelte
│   └── +page.svelte
└── app.html
```
- **`access/`**: base de datos en Microsoft Access (`.accdb`) con relaciones. Ver `access/GUIA_ACCESS.md`.
- **`capturas/`**: capturas numeradas de cada paso.

## Ejecutar en local
**Windows (sin admin):** doble clic en `iniciar-todo.bat` (raíz del proyecto). Inicia MySQL como proceso (`C:\Users\POMBO\mysql-data`, config `C:\Users\POMBO\mysql-data-config\my.ini`), abre una ventana para FastAPI (venv Python 3.12, `uvicorn app.main:app` en el puerto 8000), otra para Express (`npm run dev`, 3000) y otra para presU (`npm run dev`, 5173; si falta `node_modules` hace `npm install`), espera unos segundos y abre http://localhost:5173. Si falta un `.env`, lo copia de `.env.example`. PostgreSQL debe estar encendido.

```bash
# 1. Bases de datos: crear 'prestamos' (PostgreSQL) y 'prestamos_aux' (MySQL), luego:
python herramientas/cargar_bd.py          # ejecuta schema.sql + seed.sql en las dos (o use psql / mysql)
# 2. API FastAPI
cd api-fastapi && python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env && .venv/bin/uvicorn app.main:app --reload --port 8000
# 3. API Express
cd api-express && npm install && cp .env.example .env && npm run dev     # puerto 3000
# 4. Frontend
cd presU && npm install && npm run dev                        # http://localhost:5173
```
Las dos APIs deben usar la **misma `SECRET_KEY`** en su `.env`.

## Usuarios de prueba
| Rol | Correo | Contraseña |
|---|---|---|
| admin | admin@uni.edu.co | Admin123* |
| coordinador | patricia.restrepo@uni.edu.co / hernan.villa@uni.edu.co | Coordinador123* |
| estudiante | ana@uni.edu.co, carlos@uni.edu.co (y 18 más) | Estudiante123* |

## Pruebas
- `api-fastapi`: `pytest`. Resultado: 16 pruebas aprobadas. Usa la base `prestamos_test`; defina `DATABASE_URL` si su usuario no es `prestamos`.
- `api-express`: `npm test`. Resultado: 7 pruebas aprobadas. Usa la base `prestamos_aux_test`; defina `DB_USER` y `DB_PASSWORD`.

## Nube
Para publicar el proyecto, siga estos pasos:
1. Despliegue las dos APIs como antes (ver `render.yaml` y `docs/DESPLIEGUE.md`).
2. Publique el frontend como sitio estático. El build usa `adapter-static`.
   - Comando de build: `npm install && npm run build`.
   - Carpeta a publicar: `build`.
   - Variables de entorno: `VITE_API_URL` (la URL de FastAPI) y `VITE_API_AUX_URL` (la URL de Express). Hay un ejemplo en `presU/.env.example`.
   - Regla de reescritura: `/*` → `/index.html`.

## Taller 1 · Conformidad con el documento CRUD y la estructura del docente

| Punto | Estado |
|---|---|
| Carpeta del proyecto `presU` creada con `npx sv create` (minimal, JavaScript) | Cumple (`name` en package.json: `presu`, npm no acepta mayúsculas) |
| `src/lib/{assets, components, services, index.js}` | Cumple |
| `src/lib/services/` solo con `api_<recurso>.js`, autocontenidos con `procesarRespuesta` | Cumple (21 archivos, uno por tabla) |
| `src/routes/<modulo>/+page.svelte` (solo ese archivo), `+layout.svelte`, `+page.svelte`, `src/app.html` | Cumple (sin `+layout.js`, grupos, parámetros ni hooks) |
| Cada página con su CRUD como el documento (`idEditando`, `guardarX`, `prepararEdicion`, `borrarX`, `confirm()`, `onMount`) | Cumple |
| `vite.config.js` con `'/api': 'http://localhost:8000'` | Cumple; además `'/api-aux'` hacia Express |
| Tabla con columna ID | No se muestra: el taller prohíbe IDs visibles. Se usa DataTables (requisito del taller) |
