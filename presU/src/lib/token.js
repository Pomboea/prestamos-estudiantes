// $lib/token.js: almacenamiento del token JWT.
//  - Navegador: localStorage.
//  - App móvil (Capacitor): almacenamiento SEGURO del sistema (capacitor-secure-storage-plugin) con
//    TIEMPO LÍMITE; si el plugin falla o no responde se usa @capacitor/preferences como respaldo.
//    Así la app nunca se queda esperando para siempre.
import { browser } from '$app/environment';
import { Capacitor } from '@capacitor/core';

let token = browser ? localStorage.getItem('token') : null;
const ESPERA_MS = 2500;

export function esNativo() {
  return browser && Capacitor.isNativePlatform();
}

// Rechaza si la promesa no termina a tiempo
function conTiempo(promesa, ms = ESPERA_MS) {
  return Promise.race([
    Promise.resolve(promesa),
    new Promise((_, rechazar) => setTimeout(() => rechazar(new Error('tiempo agotado')), ms))
  ]);
}

async function almacenSeguro() {
  const { SecureStoragePlugin } = await import('capacitor-secure-storage-plugin');
  return SecureStoragePlugin;
}

async function preferencias() {
  const { Preferences } = await import('@capacitor/preferences');
  return Preferences;
}

async function leerNativo() {
  try {
    const almacen = await conTiempo(almacenSeguro());
    const r = await conTiempo(almacen.get({ key: 'token' }));
    if (r && r.value) return r.value;
  } catch (e) {
    /* sin clave o plugin colgado: probar el respaldo */
  }
  try {
    const p = await conTiempo(preferencias());
    const r = await conTiempo(p.get({ key: 'token' }));
    return (r && r.value) || null;
  } catch (e) {
    return null;
  }
}

// Se llama una vez en +layout.svelte antes de mostrar las páginas
export async function cargarToken() {
  if (!esNativo()) return token;
  token = await leerNativo();
  try { localStorage.removeItem('token'); } catch (e) {}
  return token;
}

export function obtenerToken() {
  return token;
}

export async function guardarToken(nuevo) {
  token = nuevo; // en memoria siempre: el login sigue aunque el almacenamiento falle
  if (esNativo()) {
    try {
      const almacen = await conTiempo(almacenSeguro());
      await conTiempo(almacen.set({ key: 'token', value: nuevo }));
      return;
    } catch (e) {
      /* usar respaldo */
    }
    try {
      const p = await conTiempo(preferencias());
      await conTiempo(p.set({ key: 'token', value: nuevo }));
    } catch (e) {
      /* queda solo en memoria */
    }
  } else if (browser) {
    localStorage.setItem('token', nuevo);
  }
}

export function borrarToken() {
  token = null;
  if (!browser) return;
  localStorage.removeItem('token');
  if (esNativo()) {
    conTiempo(almacenSeguro()).then((a) => conTiempo(a.remove({ key: 'token' }))).catch(() => {});
    conTiempo(preferencias()).then((p) => conTiempo(p.remove({ key: 'token' }))).catch(() => {});
  }
}
