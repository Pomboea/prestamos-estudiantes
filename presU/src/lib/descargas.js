// $lib/descargas.js: guarda/abre un archivo (PDF o Excel) recibido de la API.
//  - Navegador: enlace temporal con URL de objeto (blob:) y atributo download.
//  - WebView de Android: el atributo download y las URL blob: NO descargan nada, por eso se escribe
//    el archivo con @capacitor/filesystem (carpeta de caché de la app) y se abre con el visor del
//    teléfono (@capacitor-community/file-opener); si no hay visor, se ofrece Compartir (@capacitor/share).
import { esNativo } from '$lib/token.js';

function aBase64(blob) {
  return new Promise((resolver, rechazar) => {
    const lector = new FileReader();
    lector.onload = () => resolver(String(lector.result).split(',')[1]);
    lector.onerror = rechazar;
    lector.readAsDataURL(blob);
  });
}

export async function guardarArchivo(blob, nombre) {
  if (!esNativo()) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = nombre;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    return 'Archivo descargado: ' + nombre;
  }
  const { Filesystem, Directory } = await import('@capacitor/filesystem');
  const escrito = await Filesystem.writeFile({ path: nombre, data: await aBase64(blob), directory: Directory.Cache });
  try {
    const { FileOpener } = await import('@capacitor-community/file-opener');
    await FileOpener.open({ filePath: escrito.uri, contentType: blob.type });
    return 'Archivo abierto: ' + nombre;
  } catch (e) {
    const { Share } = await import('@capacitor/share');
    await Share.share({ title: nombre, files: [escrito.uri] });
    return 'Archivo listo para compartir: ' + nombre;
  }
}
