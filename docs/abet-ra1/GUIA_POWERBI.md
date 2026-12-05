# Guía paso a paso: dashboard de presU en Power BI Desktop

Esta guía sirve para armar el archivo `.pbix` del **Módulo 1 – Dashboard** de la actividad ABET RA1 (COM11). Los datos son los CSV de esta misma carpeta. Al final se publica el informe y se obtiene la URL del `<iframe>` para el módulo **Tablero** de presU.

> **Requisitos.** Un PC con Windows, Power BI Desktop (gratis, desde Microsoft Store o microsoft.com/power-bi) y su cuenta institucional de Microsoft para publicar.
> Microsoft Store suele instalar sin permisos de administrador. Si su portátil no lo permite, use un PC de la universidad.

## 0. Archivos que va a usar

| Archivo | Qué contiene | Filas* |
|---|---|---|
| `vw_dash_prestamos.csv` | Un registro por préstamo: fecha, mes, categoría, facultad, estado, devuelto, devuelto a tiempo, días de duración y condición de devolución | 14 970 |
| `vw_dash_solicitudes.csv` | Un registro por solicitud: fecha, mes, categoría, estado de la solicitud y si generó préstamo | 20 020 |
| `vw_dash_sanciones.csv` | Un registro por sanción: fecha, mes, categoría, motivo y días de sanción | 1 205 |
| `vw_kpi_mensual.csv` | Totales por mes y categoría. Es opcional y sirve para comprobar cifras | 230 |
| `vw_dim_categoria.csv` | Lista de categorías (para el segmentador) | 11 |
| `ficha_exportacion.json` | Fecha de exportación y columnas de cada archivo | — |

\*Con el conjunto de datos sintético ampliado de la caja (`scripts/generar_datos_sinteticos.py`).

**Privacidad.** Ningún archivo trae nombres, correos, teléfonos, códigos ni IDs. Por eso se pueden publicar.

## 1. Importar los CSV

1. Abra Power BI Desktop y vaya a **Inicio → Obtener datos → Texto/CSV**.
2. Elija `vw_dash_prestamos.csv` y revise la ventana de vista previa:
   - **Origen del archivo:** `65001: Unicode (UTF-8)`.
   - **Delimitador:** `Coma`.
3. Pulse **Transformar datos**, no "Cargar", para revisar los tipos en Power Query.
4. En Power Query, ponga a cada columna su tipo. Para eso haga clic en el icono a la izquierda del nombre de la columna:
   - `fecha` y `mes` → **Fecha**.
   - `devuelto` y `devuelto_a_tiempo` → **Verdadero/Falso**.
   - `dias_duracion` → **Número decimal**.
   - El resto → **Texto**.
5. **Importante si Windows está en español.** Los decimales del CSV usan **punto** (7.31). Si al cambiar el tipo los valores salen 731 o con error, haga clic derecho en la columna y elija **Cambiar tipo → Usar configuración regional…**. Ahí ponga el tipo *Número decimal* y la configuración regional *Inglés (Estados Unidos)*. Haga lo mismo con las fechas si fallan.
6. Repita los pasos 1 a 5 con estos archivos:
   - `vw_dash_solicitudes.csv`: `fecha` como Fecha y `genero_prestamo` como Verdadero/Falso.
   - `vw_dash_sanciones.csv`: `fecha` como Fecha y `dias_sancion` como Número entero.
   - `vw_dim_categoria.csv`.
7. Pulse **Cerrar y aplicar**.

## 2. Tabla Calendario (para el filtro de fechas)

Vaya a **Modelado → Nueva tabla** y pegue:

```DAX
Calendario =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2025, 1, 1 ), DATE ( 2026, 12, 31 ) ),
    "Mes", FORMAT ( [Date], "YYYY-MM" ),
    "Año", YEAR ( [Date] )
)
```

Luego marque la tabla como tabla de fechas: clic derecho sobre **Calendario → Marcar como tabla de fechas** y elija la columna `Date`.

## 3. Relaciones (vista Modelo)

Vaya a la vista **Modelo** (el tercer icono a la izquierda). Cree estas relaciones arrastrando un campo sobre otro. Todas son de **uno a varios (1:*)** con dirección de filtro **única**:

| Desde (lado 1) | Hacia (lado *) |
|---|---|
| `Calendario[Date]` | `vw_dash_prestamos[fecha]` |
| `Calendario[Date]` | `vw_dash_solicitudes[fecha]` |
| `Calendario[Date]` | `vw_dash_sanciones[fecha]` |
| `vw_dim_categoria[categoria]` | `vw_dash_prestamos[categoria]` |
| `vw_dim_categoria[categoria]` | `vw_dash_solicitudes[categoria]` |
| `vw_dim_categoria[categoria]` | `vw_dash_sanciones[categoria]` |

Con estas relaciones los **2 segmentadores** filtran a la vez los 4 KPIs y los 6 gráficos.

## 4. Medidas DAX: los 4 KPIs y los conteos

Seleccione la tabla `vw_dash_prestamos`, vaya a **Modelado → Nueva medida** y cree una por una:

```DAX
Préstamos = COUNTROWS ( vw_dash_prestamos )

Devolución a tiempo % =
DIVIDE (
    CALCULATE ( COUNTROWS ( vw_dash_prestamos ), vw_dash_prestamos[devuelto_a_tiempo] = TRUE () ),
    CALCULATE ( COUNTROWS ( vw_dash_prestamos ), vw_dash_prestamos[devuelto] = TRUE () )
) * 100

Duración media (días) =
CALCULATE ( AVERAGE ( vw_dash_prestamos[dias_duracion] ), vw_dash_prestamos[devuelto] = TRUE () )

Solicitudes = COUNTROWS ( vw_dash_solicitudes )

Conversión solicitud→préstamo % =
DIVIDE (
    CALCULATE ( COUNTROWS ( vw_dash_solicitudes ), vw_dash_solicitudes[genero_prestamo] = TRUE () ),
    COUNTROWS ( vw_dash_solicitudes )
) * 100

Sanciones = COUNTROWS ( vw_dash_sanciones )
```

Dé formato a las medidas: las de % y días con **2 decimales**, y `Préstamos` como número entero con separador de miles.

## 5. Los 4 KPIs (tarjetas, recuadro ROJO)

Inserte 4 objetos visuales **Tarjeta** en la parte superior:

| # | Tarjeta | Medida | Fórmula (para el informe) | Fuente | Periodo |
|---|---|---|---|---|---|
| K1 | Préstamos realizados | `Préstamos` | COUNT(préstamos con fecha en el periodo) | vw_dash_prestamos | El que fije el filtro de fechas |
| K2 | Devolución a tiempo | `Devolución a tiempo %` | devueltos a tiempo ÷ devueltos × 100 | vw_dash_prestamos | ídem |
| K3 | Duración media del préstamo | `Duración media (días)` | promedio de (fecha devolución − fecha préstamo) de los devueltos | vw_dash_prestamos | ídem |
| K4 | Conversión solicitud → préstamo | `Conversión solicitud→préstamo %` | solicitudes con préstamo ÷ solicitudes × 100 | vw_dash_solicitudes | ídem |

En **Formato → Efectos visuales → Borde**, active el borde en **rojo** (#DC2626), como pide la guía del docente: rojo para indicadores.

## 6. Los 6 gráficos (solo barras o circular, recuadro VERDE)

| # | Visual | Eje / Leyenda | Valores | Pregunta de negocio que responde |
|---|---|---|---|---|
| G1 | Gráfico de **columnas agrupadas** | `Calendario[Mes]` | `Préstamos` | ¿En qué meses se concentra la demanda para planear inventario y personal? |
| G2 | Gráfico de **barras agrupadas** | `vw_dash_prestamos[categoria]` | `Préstamos` | ¿Qué categorías de objetos se piden más y conviene promover o ampliar? |
| G3 | Gráfico **circular** | `vw_dash_prestamos[estado_prestamo]` | `Préstamos` | ¿Qué proporción se devuelve a tiempo, con retraso o sigue vencida? |
| G4 | Gráfico de **barras agrupadas** | `vw_dash_prestamos[facultad]` | `Préstamos` | ¿Qué facultades usan más el servicio, para focalizar campañas? |
| G5 | Gráfico **circular** | `vw_dash_solicitudes[estado_solicitud]` | `Solicitudes` | ¿Cuántas solicitudes se rechazan o cancelan (demanda no atendida)? |
| G6 | Gráfico de **barras agrupadas** | `vw_dash_sanciones[motivo]` | `Sanciones` | ¿Cuál es la principal causa de sanción, para definir políticas preventivas? |

En cada gráfico:
- Ordene de mayor a menor (en G1, por mes).
- Active las etiquetas de datos.
- Ponga el título exactamente como aparece en la tabla.
- Active el borde **verde** (#16A34A).

## 7. Los 2 filtros (segmentadores, recuadro VIOLETA)

1. **Filtro de fechas.** Inserte un visual **Segmentación de datos** con el campo `Calendario[Date]`. En Formato, elija el estilo **Entre** para que salga el control deslizante con las dos fechas.
2. **Filtro de categoría.** Inserte otra **Segmentación de datos** con `vw_dim_categoria[categoria]`, con el estilo **Lista desplegable** y la selección múltiple activada.
3. Ponga a los dos el borde **violeta** (#7C3AED).
4. Compruebe que funcionan: al mover las fechas o elegir "Libros", deben cambiar las 4 tarjetas y los 6 gráficos.

## 8. Comprobar las cifras (control de calidad)

Sin filtros, con todo el periodo, el tablero debe mostrar las mismas cifras que el tablero de respaldo de la app y que la validación SQL (`out/pruebas/validacion_kpis.csv`):

| KPI | Todo el periodo | Solo "Libros" |
|---|---|---|
| Préstamos | 14 970 | 1 676 |
| Devolución a tiempo | 82,56 % | 80,67 % |
| Duración media | 7,31 días | 7,41 días |
| Conversión | 74,78 % | 73,90 % |

Si alguna cifra no coincide, casi siempre se debe a una de dos cosas: los decimales importados sin la configuración regional del paso 1.5, o una relación que falta en el paso 3.

Guarde el archivo como **`Dashboard_presU.pbix`**.

## 9. Publicar y obtener la URL del iframe

1. Vaya a **Inicio → Publicar**, inicie sesión con su cuenta institucional y elija **Mi área de trabajo**.
2. Abra el informe en el navegador, en app.powerbi.com.
3. Para la opción que elegimos, porque los datos son agregados y anonimizados, vaya a **Archivo → Insertar informe → Publicar en la web (público)** y pulse **Crear código para insertar**.
   - Si sale el aviso *"Publicar en la web está deshabilitado"*, el administrador de la IUB bloqueó esa opción. En ese caso use **Archivo → Insertar informe → Sitio web o portal**, que es la incrustación segura. Ese enlace exige que quien lo ve inicie sesión con una cuenta que tenga acceso, y para compartirlo hace falta licencia Pro o Fabric. Anote en el informe cuál de las dos usó.
4. Copie **solo la URL** del atributo `src` del código `<iframe>`. Tiene la forma `https://app.powerbi.com/view?r=...`.
5. En el proyecto, edite `presU/.env`, que se crea a partir de `presU/.env.example`, y añada:
   ```
   VITE_POWERBI_URL=https://app.powerbi.com/view?r=XXXXXXXX
   ```
6. Reinicie `npm run dev` o recompile con `npm run build`. Luego entre a **Tablero → Power BI (iframe)**: ahí debe verse su dashboard. Tome la captura para la evidencia E4.

## 10. Estrategia de actualización de datos (ficha para el informe)

- **Fuente.** Las vistas `vw_dash_*` de PostgreSQL, exportadas a CSV con `api-fastapi/scripts/exportar_powerbi.py`. La exportación completa tarda menos de 1 s y genera unos 2,6 MB.
- **Frecuencia recomendada.** **1 vez al día** (por ejemplo a las 02:00), porque las decisiones de dirección son semanales o mensuales. Así la base transaccional recibe 5 lecturas secuenciales al día, en lugar de una consulta cada vez que alguien abre el tablero.
- **Automatización posible.**
  - Un *Cron Job* de Render o el Programador de tareas de Windows ejecuta el script.
  - El script deja los CSV en OneDrive/SharePoint institucional.
  - En el servicio Power BI se programa la **actualización programada** del modelo 30 minutos después. OneDrive y SharePoint no necesitan gateway.
- **Manual (lo mínimo para la entrega).** Ejecute el script, reemplace los CSV y pulse **Actualizar** y luego **Publicar**.
- **Costo para la base de datos.** Despreciable: la exportación lee unas 36 000 filas agregadas una vez al día. Con DirectQuery, en cambio, cada clic de cada usuario en el tablero sería una consulta a la base transaccional.

## 11. Pasos para el video (E6/E8)

Muestre en el video, en este orden:
1. El `.pbix` en Power BI Desktop.
2. Los 2 filtros cambiando los KPIs.
3. La publicación.
4. El tablero dentro de presU, en **Tablero → Power BI (iframe)**, tanto en el navegador como en la app móvil.
