# Cómo compilar e instalar el APK de presU (Capacitor 9)

El APK **`presU-debug.apk`** de esta carpeta se compiló en una máquina Linux sin Android Studio, solo con herramientas de línea de comandos. La sección 2 explica cómo repetirlo en Windows.

## 1. Datos del APK entregado

| Campo | Valor |
|---|---|
| Paquete | `co.edu.iub.presu` (versionName 1.0, versionCode 1) |
| Tipo | **debug**: firmado con la clave de depuración, no sirve para Play Store |
| minSdk / targetSdk | 26 (Android 8.0) / 37 |
| Permisos | Solo `INTERNET` |
| URL de las API incluidas | `https://api-prestamos-fastapi.onrender.com` y `https://api-prestamos-express.onrender.com` (archivo `presU/.env.movil`) |
| Herramientas usadas | Node 24, Capacitor 9.0.0, JDK 21 (Temurin), Android SDK Platform 37 y Build-Tools 37.0.0, Gradle 9.8.2 (wrapper), AGP 9.4.1 |

Las huellas SHA-256 están en `SHA256SUMS.txt`, y la información del paquete (salida de `aapt2 dump badging`) en `apk_badging.txt`.

## 2. Compilar de nuevo (Windows o Linux)

**Requisitos:**
- Node.js 20 o superior.
- **Android Studio**, que trae JDK 21 y el Android SDK. Con él basta.
- Si prefiere no instalar Android Studio: JDK 21 más las *Android command-line tools*, y luego `sdkmanager "platforms;android-37.0" "build-tools;37.0.0" "platform-tools"`.

```bash
cd presU
npm install
# 1) Ajuste presU/.env.movil si las API tienen otra dirección (deben ser HTTPS)
# 2) Compile la web en modo móvil y cópiela al proyecto Android
npm run build:movil              # = vite build --mode movil && npx cap sync android
# 3a) Con Android Studio:  npx cap open android  ->  Build > Build App Bundle(s)/APK(s) > Build APK(s)
# 3b) Por consola:
cd android
gradlew.bat assembleDebug        # Linux/Mac: ./gradlew assembleDebug
# Resultado: presU/android/app/build/outputs/apk/debug/app-debug.apk
```

Si Gradle no encuentra el SDK, cree el archivo `presU/android/local.properties` con la línea `sdk.dir=C:\\Users\\<usuario>\\AppData\\Local\\Android\\Sdk`.

## 3. Instalar en un teléfono real

1. Copie `presU-debug.apk` al teléfono por cable, Drive o WhatsApp a usted mismo.
2. Ábralo. Android pedirá permitir **"Instalar apps desconocidas"** para la app con la que lo abrió (Archivos o Drive). Acepte e instale.
3. También se puede instalar con cable usando la *Depuración USB*: `adb install -r presU-debug.apk`.

## 4. Antes de probar: la API debe estar en línea y con HTTPS

La app trae la interfaz dentro del APK, pero los datos llegan de las API por Internet.
- **Render (nube).** Las API estaban caídas el 2 de diciembre de 2026. Entre al panel de Render y revise:
  - que el servicio no esté suspendido;
  - que la base PostgreSQL gratuita no haya expirado: las bases gratis de Render vencen a los 30 días y hay que recrearlas;
  - los logs.
- **Otra dirección.** En la pantalla de inicio de sesión de la app aparece la sección **"Servidor (app móvil)"**. Ahí puede escribir otra URL **HTTPS** de las API sin recompilar. Por ejemplo, un túnel `cloudflared`/`ngrok` hacia su PC con `uvicorn` corriendo. Android bloquea `http://` sin cifrar.
- **CORS.** El origen del WebView es `https://localhost`. Con `CORS_ORIGINS=*` funciona tal cual. Si restringe CORS, agregue `https://localhost` en las dos API.

## 5. Diferencias entre navegador y WebView, y cómo se resolvieron

| Aspecto | Navegador | WebView de Android (Capacitor) | Solución implementada |
|---|---|---|---|
| URL de la API | Relativa (`/api`) gracias al proxy de Vite | No hay proxy: la app se sirve desde `https://localhost` | URL absoluta HTTPS en `.env.movil`, que se puede cambiar en tiempo de ejecución (`window.__PRESU_API__`, guardada desde la pantalla de login) |
| HTTPS | Opcional en local | Android bloquea el tráfico *cleartext* por defecto | Solo URL `https://`. El formulario de servidor rechaza `http://` |
| Token JWT | `localStorage` | `localStorage` del WebView se puede extraer en un equipo con root o de una copia de seguridad | `capacitor-secure-storage-plugin` (Android Keystore, AES) más `allowBackup=false`. El token se mantiene en memoria y no queda en `localStorage` (`src/lib/token.js`) |
| Descarga de PDF/Excel | `<a download>` con URL `blob:` | El WebView **ignora** `download` y `blob:` | `@capacitor/filesystem` lo escribe en la caché, `@capacitor-community/file-opener` lo abre con el visor del teléfono y, si no hay visor, se usa `@capacitor/share` (`src/lib/descargas.js`) |
| iframe de Power BI | Funciona | Funciona si hay Internet y JavaScript (Capacitor lo habilita). Algunos *popups* de inicio de sesión de Microsoft no abren dentro del WebView | Se usa la URL de *Publicar en la web*, que no pide inicio de sesión. Si se usa la incrustación segura, el usuario debe iniciar sesión, lo que en el WebView puede fallar; en ese caso se recomienda abrirla en el navegador |
| Red | Estable | Móvil: latencia alta o sin conexión | Mensajes de error claros, indicador de carga y paginación (20 filas por página), para no descargar miles de filas al teléfono |

## 6. Estado de verificación (honesto)

- ✅ El APK compila (`BUILD SUCCESSFUL`). `aapt2` confirma el paquete, el SDK y el permiso de Internet, y el APK incluye la web compilada con la URL HTTPS de la API.
- ✅ Los plugins de Capacitor se registran en el build (Filesystem, Share, Preferences, SecureStorage, FileOpener) y el `FileProvider` queda en el manifiesto final.
- ⏳ **Pendiente en dispositivo real:** instalación, inicio de sesión, navegación, tablero, reportes, descarga y apertura de PDF y Excel, e iframe de Power BI. La caja de compilación no tiene emulador (no hay KVM) ni teléfono, así que estas pruebas no se ejecutaron y en la matriz figuran como *pendiente de ejecución en dispositivo*.
