// Servicio del Tablero (respaldo del dashboard de Power BI) - API FastAPI. Módulo ABET RA1.
import { obtenerToken, borrarToken } from '$lib/token.js';
const API = (typeof window !== 'undefined' && window.__PRESU_API__) || import.meta.env.VITE_API_URL || '';

function encabezados() {
  const token = obtenerToken();
  return token ? { Authorization: 'Bearer ' + token } : {};
}

async function procesarRespuesta(respuesta) {
  if (!respuesta.ok) {
    let detalle = respuesta.statusText;
    try {
      detalle = (await respuesta.json()).detail || detalle;
    } catch (e) {}
    if (respuesta.status === 401) {
      borrarToken();
      localStorage.removeItem('sesion');
    }
    throw new Error('Error ' + respuesta.status + ': ' + detalle);
  }
  return await respuesta.json();
}

const URL_BASE = API + '/api/dashboard/';

// GET /api/dashboard/filtros -> rango de fechas disponible y categorías
export async function obtenerFiltrosTablero() {
  return await procesarRespuesta(await fetch(URL_BASE + 'filtros', { headers: encabezados() }));
}

// GET /api/dashboard/datos?desde&hasta&categoria -> 4 KPIs y 6 gráficos
export async function obtenerDatosTablero(desde, hasta, categoria) {
  const p = new URLSearchParams({ desde, hasta });
  if (categoria) p.append('categoria', categoria);
  return await procesarRespuesta(await fetch(URL_BASE + 'datos?' + p.toString(), { headers: encabezados() }));
}
