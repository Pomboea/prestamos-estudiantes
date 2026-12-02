# Guion del video E6 (máximo 3 minutos): APK de presU en un dispositivo real

**Antes de grabar:**
- Las API deben estar en línea con HTTPS. Pruebe en el navegador del teléfono que `https://<api>/salud` responde `{"estado":"ok"}`.
- Tenga el APK en el teléfono.
- Active la grabación de pantalla, o grabe con otro celular para que también se vea el teléfono físico.

| Tiempo | Qué mostrar | Qué decir (resumen) |
|---|---|---|
| 0:00–0:20 | El teléfono físico. Luego **Ajustes → Acerca del teléfono**: marca, modelo y **versión de Android** | "Este es un <marca> <modelo> con Android <versión>" |
| 0:20–0:50 | Abrir `presU-debug.apk`, permitir "Instalar apps desconocidas", instalar y mostrar el ícono de presU | "Instalamos el APK generado con Capacitor" |
| 0:50–1:15 | Abrir la app. Si hace falta, **Servidor (app móvil)** para mostrar la URL HTTPS. Luego iniciar sesión con `patricia.restrepo@uni.edu.co` / `Coordinador123*` | "El token se guarda cifrado en el Keystore de Android" |
| 1:15–1:35 | Abrir el menú ☰ y mostrar que salen los módulos del rol coordinador, incluidos **Tablero** y **Reportes** | "El menú sale de la tabla moduloxrol" |
| 1:35–2:05 | **Tablero**: pestaña Power BI (iframe), luego el tablero de respaldo. Cambiar el filtro de categoría y ver cómo cambian los KPIs | "4 KPIs, 6 gráficos, 2 filtros" |
| 2:05–2:45 | **Reportes**: elegir un rango de 1 mes y una categoría, pulsar Buscar y luego **⬇ PDF**. El PDF se abre en el visor del teléfono; mostrar el logo y "Página 1 de N". Repetir con **⬇ Excel** | "La descarga en WebView se resolvió con Filesystem y FileOpener" |
| 2:45–3:00 | Cerrar sesión. Iniciar sesión como estudiante (`ana@uni.edu.co`) y mostrar que **no aparece Tablero** | "Los roles se respetan también en el móvil" |

Además, tome capturas de cada paso para el informe: dispositivo, login, menú, tablero, reporte y PDF abierto.
