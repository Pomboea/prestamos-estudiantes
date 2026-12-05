// $lib/red.js: tiempo límite largo para todas las llamadas fetch (Render gratis tarda ~60 s en despertar).
import { browser } from '$app/environment';

const LIMITE_MS = 90000;

export function instalarTiempoLimite() {
  if (!browser || window.__fetchConTiempo) return;
  const original = window.fetch.bind(window);
  window.__fetchConTiempo = true;
  window.fetch = async (entrada, opciones = {}) => {
    if (opciones.signal) return original(entrada, opciones);
    const control = new AbortController();
    const reloj = setTimeout(() => control.abort(), LIMITE_MS);
    try {
      return await original(entrada, { ...opciones, signal: control.signal });
    } catch (e) {
      if (e && e.name === 'AbortError') {
        throw new Error('El servidor está despertando, espere un minuto e intente de nuevo');
      }
      throw e;
    } finally {
      clearTimeout(reloj);
    }
  };
}
