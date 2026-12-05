// Servicio de Reportes - API FastAPI (PostgreSQL). Módulo ABET RA1.
// Dirección de la API: en local '' (proxy de vite.config.js); en la nube o en la app móvil VITE_API_URL
// o la dirección configurada en la pantalla de inicio de sesión (window.__PRESU_API__).
import { obtenerToken, borrarToken } from '$lib/token.js';
const API = (typeof window !== 'undefined' && window.__PRESU_API__) || import.meta.env.VITE_API_URL || '';

function encabezados(conJson = false) {
  const cabeceras = {};
  if (conJson) cabeceras['Content-Type'] = 'application/json';
  const token = obtenerToken();
  if (token) cabeceras['Authorization'] = 'Bearer ' + token;
  return cabeceras;
}

async function error(respuesta) {
  let detalle = respuesta.statusText;
  try {
    const cuerpo = await respuesta.json();
    detalle = cuerpo.detail || cuerpo.error || detalle;
    if (typeof detalle !== 'string') detalle = detalle.map((d) => d.msg).join(', ');
  } catch (e) {}
  if (respuesta.status === 401) {
    borrarToken();
    localStorage.removeItem('sesion');
  }
  return new Error('Error ' + respuesta.status + ': ' + detalle);
}

async function procesarRespuesta(respuesta) {
  if (!respuesta.ok) throw await error(respuesta);
  return await respuesta.json();
}

const URL_BASE = API + '/api/reportes/';

// Convierte los criterios en parámetros de consulta (omite los vacíos)
function parametros(criterios) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(criterios)) if (v !== null && v !== undefined && v !== '') p.append(k, v);
  return p.toString();
}

// GET /api/reportes/opciones -> estados, categorías, programas y límites
export async function obtenerOpcionesReporte() {
  return await procesarRespuesta(await fetch(URL_BASE + 'opciones', { headers: encabezados() }));
}

// GET /api/reportes/prestamos -> búsqueda paginada
export async function buscarPrestamos(criterios, pagina = 1, tamano = 20) {
  const url = URL_BASE + 'prestamos?' + parametros({ ...criterios, pagina, tamano });
  return await procesarRespuesta(await fetch(url, { headers: encabezados() }));
}

// GET /api/reportes/prestamos/pdf | /excel -> { blob, nombre }
export async function descargarReporte(formato, criterios) {
  const respuesta = await fetch(URL_BASE + 'prestamos/' + formato + '?' + parametros(criterios), { headers: encabezados() });
  if (!respuesta.ok) throw await error(respuesta);
  const disposicion = respuesta.headers.get('Content-Disposition') || '';
  const nombre = (disposicion.match(/filename="([^"]+)"/) || [])[1] || 'reporte.' + (formato === 'pdf' ? 'pdf' : 'xlsx');
  return { blob: await respuesta.blob(), nombre };
}

// POST /api/reportes/prestamos/enviar-correo
export async function enviarReportePorCorreo(criterios, formato, destinatario) {
  const cuerpo = { ...criterios, formato, asincrono: true };
  if (destinatario) cuerpo.destinatario = destinatario;
  for (const k of Object.keys(cuerpo)) if (cuerpo[k] === '' || cuerpo[k] === null) delete cuerpo[k];
  const respuesta = await fetch(URL_BASE + 'prestamos/enviar-correo', {
    method: 'POST',
    headers: encabezados(true),
    body: JSON.stringify(cuerpo)
  });
  return await procesarRespuesta(respuesta);
}
