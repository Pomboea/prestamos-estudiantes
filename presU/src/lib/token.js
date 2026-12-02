// $lib/token.js: almacenamiento del token JWT.
//  - Navegador: localStorage (igual que antes del módulo móvil).
//  - App móvil (Capacitor): almacenamiento SEGURO del sistema (Android Keystore, plugin
//    capacitor-secure-storage-plugin). El token se carga una vez al iniciar (cargarToken) y se
//    mantiene en memoria para que los servicios lo lean de forma síncrona.
import { browser } from '$app/environment';
import { Capacitor } from '@capacitor/core';

let token = browser ? localStorage.getItem('token') : null;

export function esNativo() {
  return browser && Capacitor.isNativePlatform();
}

async function almacenSeguro() {
  const { SecureStoragePlugin } = await import('capacitor-secure-storage-plugin');
  return SecureStoragePlugin;
}

// Se llama una vez en +layout.svelte antes de mostrar las páginas
export async function cargarToken() {
  if (!esNativo()) return token;
  try {
    const almacen = await almacenSeguro();
    token = (await almacen.get({ key: 'token' })).value;
  } catch (e) {
    token = null; // no existe la clave: no hay sesión
  }
  localStorage.removeItem('token'); // nunca dejar el token en texto plano en el WebView
  return token;
}

export function obtenerToken() {
  return token;
}

export async function guardarToken(nuevo) {
  token = nuevo;
  if (esNativo()) {
    const almacen = await almacenSeguro();
    await almacen.set({ key: 'token', value: nuevo });
  } else if (browser) {
    localStorage.setItem('token', nuevo);
  }
}

export function borrarToken() {
  token = null;
  if (!browser) return;
  localStorage.removeItem('token');
  if (esNativo()) almacenSeguro().then((a) => a.remove({ key: 'token' }).catch(() => {}));
}
