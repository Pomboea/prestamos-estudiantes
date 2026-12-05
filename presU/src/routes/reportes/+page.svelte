<script>
  // Página /reportes (módulo 'reportes' de moduloxrol). Búsqueda con 6 criterios (incluye rango de
  // fechas), tabla paginada en el servidor y exportación a PDF/Excel o envío por correo.
  // No se muestra ningún ID interno: el préstamo se identifica con el código de su solicitud.
  import { onMount } from 'svelte';
  import { sesion } from '$lib/index.js';
  import Header from '$lib/components/Header.svelte';
  import Card from '$lib/components/Card.svelte';
  import Boton from '$lib/components/Boton.svelte';
  import Alerta from '$lib/components/Alerta.svelte';
  import Cargando from '$lib/components/Cargando.svelte';
  import { guardarArchivo } from '$lib/descargas.js';
  import {
    obtenerOpcionesReporte,
    buscarPrestamos,
    descargarReporte,
    enviarReportePorCorreo
  } from '$lib/services/api_reportes.js';

  const hoy = new Date();
  const iso = (d) => d.toISOString().slice(0, 10);
  let criterios = {
    fecha_desde: iso(new Date(hoy.getFullYear(), hoy.getMonth() - 1, 1)),
    fecha_hasta: iso(hoy),
    estado: '',
    categoria: '',
    programa: '',
    texto: ''
  };
  let opciones = { estados: [], categorias: [], programas: [], max_filas_documento: 10000, max_tamano_pagina: 100 };
  let resultado = null;
  let pagina = 1;
  let tamano = 20;
  let cargando = false;
  let generando = '';
  let mensaje = '';
  let tipoMensaje = 'info';
  let destinatario = '';
  let formatoCorreo = 'pdf';
  let aplicados = null; // criterios de la última búsqueda (lo que se exporta)

  const formato = (campo, v) => {
    if (v === null || v === undefined || v === '') return '—';
    if (campo === 'fecha_prestamo' || campo === 'fecha_devolucion')
      return new Date(v).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' });
    if (campo === 'fecha_devolucion_esperada') return v.split('-').reverse().join('/');
    return v;
  };

  function avisar(texto, tipo = 'info') {
    mensaje = texto;
    tipoMensaje = tipo;
  }

  function validar() {
    if (!criterios.fecha_desde || !criterios.fecha_hasta) return 'El rango de fechas es obligatorio';
    if (criterios.fecha_desde > criterios.fecha_hasta) return 'La fecha inicial no puede ser posterior a la final';
    if (criterios.texto && criterios.texto.trim().length < 2) return 'El texto debe tener al menos 2 caracteres';
    return '';
  }

  async function buscar(nuevaPagina = 1) {
    const error = validar();
    if (error) return avisar(error, 'error');
    cargando = true;
    avisar('');
    try {
      pagina = nuevaPagina;
      aplicados = { ...criterios, texto: criterios.texto.trim() };
      resultado = await buscarPrestamos(aplicados, pagina, tamano);
      if (resultado.total === 0) avisar('No hay préstamos que cumplan los criterios.', 'info');
      else if (resultado.excede_limite_documento)
        avisar(`La búsqueda tiene ${resultado.total} registros: para exportar, acote a máximo ${opciones.max_filas_documento}.`, 'error');
    } catch (e) {
      avisar(e.message, 'error');
    }
    cargando = false;
  }

  async function exportar(fmt) {
    if (!aplicados) return avisar('Primero realice una búsqueda', 'error');
    generando = fmt;
    try {
      const { blob, nombre } = await descargarReporte(fmt, aplicados);
      avisar(await guardarArchivo(blob, nombre), 'exito');
    } catch (e) {
      avisar(e.message, 'error');
    }
    generando = '';
  }

  async function enviar() {
    if (!aplicados) return avisar('Primero realice una búsqueda', 'error');
    generando = 'correo';
    try {
      const r = await enviarReportePorCorreo(aplicados, formatoCorreo, destinatario.trim());
      avisar(r.mensaje, 'exito');
    } catch (e) {
      avisar(e.message, 'error');
    }
    generando = '';
  }

  function limpiar() {
    criterios = { ...criterios, estado: '', categoria: '', programa: '', texto: '' };
    resultado = null;
    aplicados = null;
    avisar('');
  }

  onMount(async () => {
    try {
      opciones = await obtenerOpcionesReporte();
    } catch (e) {
      avisar(e.message, 'error');
    }
    destinatario = '';
    await buscar(1);
  });
</script>

<Header titulo="Reportes de préstamos" subtitulo="Búsqueda por criterios, exportación a PDF/Excel y envío por correo" />

<Card>
  <form class="criterios" on:submit|preventDefault={() => buscar(1)}>
    <div class="campo"><label for="fd">Fecha desde *</label><input id="fd" type="date" bind:value={criterios.fecha_desde} required /></div>
    <div class="campo"><label for="fh">Fecha hasta *</label><input id="fh" type="date" bind:value={criterios.fecha_hasta} required /></div>
    <div class="campo">
      <label for="es">Estado del préstamo</label>
      <select id="es" bind:value={criterios.estado}>
        <option value="">Todos</option>
        {#each opciones.estados as e (e)}<option value={e}>{e}</option>{/each}
      </select>
    </div>
    <div class="campo">
      <label for="ca">Categoría</label>
      <select id="ca" bind:value={criterios.categoria}>
        <option value="">Todas</option>
        {#each opciones.categorias as c (c)}<option value={c}>{c}</option>{/each}
      </select>
    </div>
    <div class="campo">
      <label for="pr">Programa del solicitante</label>
      <select id="pr" bind:value={criterios.programa}>
        <option value="">Todos</option>
        {#each opciones.programas as p (p.codigo)}<option value={p.codigo}>{p.codigo} · {p.nombre}</option>{/each}
      </select>
    </div>
    <div class="campo"><label for="tx">Objeto, código o persona</label><input id="tx" type="text" maxlength="60" placeholder="p. ej. Calculadora" bind:value={criterios.texto} /></div>
    <div class="botones">
      <Boton tipo="submit" deshabilitado={cargando}>{cargando ? 'Buscando…' : 'Buscar'}</Boton>
      <Boton variante="gris" on:click={limpiar}>Limpiar</Boton>
    </div>
  </form>
  {#if opciones.alcance === 'propio'}
    <p class="nota">Como estudiante, solo ve los préstamos en los que usted es solicitante o propietario.</p>
  {/if}
  <Alerta tipo={tipoMensaje} {mensaje} />
</Card>

{#if cargando && !resultado}
  <Cargando />
{:else if resultado}
  <Card>
    <div class="barra">
      <strong>{resultado.total.toLocaleString('es-CO')} préstamos encontrados</strong>
      <span class="exportar">
        <Boton variante="borrar" deshabilitado={!!generando || resultado.total === 0 || resultado.excede_limite_documento} on:click={() => exportar('pdf')}>{generando === 'pdf' ? 'Generando…' : '⬇ PDF'}</Boton>
        <Boton variante="exito" deshabilitado={!!generando || resultado.total === 0 || resultado.excede_limite_documento} on:click={() => exportar('excel')}>{generando === 'excel' ? 'Generando…' : '⬇ Excel'}</Boton>
      </span>
    </div>
    <div class="correo">
      <input type="email" placeholder={'Destinatario (vacío = ' + ($sesion?.usuario || 'mi correo') + ')'} bind:value={destinatario} />
      <select bind:value={formatoCorreo}><option value="pdf">PDF</option><option value="excel">Excel</option></select>
      <Boton variante="editar" deshabilitado={!!generando || resultado.total === 0 || resultado.excede_limite_documento} on:click={enviar}>{generando === 'correo' ? 'Enviando…' : '✉ Enviar por correo'}</Boton>
    </div>
    <div class="tabla-scroll">
      <table class="tabla">
        <thead><tr>{#each resultado.columnas as c (c.campo)}<th>{c.titulo}</th>{/each}</tr></thead>
        <tbody>
          {#each resultado.filas as f (f.codigo_prestamo)}
            <tr>
              {#each resultado.columnas as c (c.campo)}
                <td class:estado={c.campo === 'estado_prestamo'} data-estado={c.campo === 'estado_prestamo' ? f[c.campo] : null}>{formato(c.campo, f[c.campo])}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
    <div class="paginacion">
      <Boton variante="gris" deshabilitado={pagina <= 1 || cargando} on:click={() => buscar(pagina - 1)}>Anterior</Boton>
      <span>Página {resultado.pagina} de {resultado.paginas}</span>
      <Boton variante="gris" deshabilitado={pagina >= resultado.paginas || cargando} on:click={() => buscar(pagina + 1)}>Siguiente</Boton>
      <select bind:value={tamano} on:change={() => buscar(1)} aria-label="Filas por página">
        {#each [10, 20, 50, 100] as t (t)}<option value={t}>{t} por página</option>{/each}
      </select>
      <small>Consulta: {resultado.tiempo_ms} ms</small>
    </div>
  </Card>
{/if}

<style>
  .criterios { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; align-items: end; }
  .campo { display: flex; flex-direction: column; }
  .campo label { font-weight: bold; margin-bottom: 5px; font-size: 0.9rem; }
  .campo input, .campo select, .correo input, .correo select, .paginacion select {
    padding: 8px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.95rem; font-family: inherit;
  }
  .botones { display: flex; gap: 4px; }
  .barra { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
  .correo { display: flex; gap: 8px; flex-wrap: wrap; margin: 10px 0; align-items: center; }
  .correo input { flex: 1; min-width: 220px; }
  .tabla-scroll { overflow-x: auto; }
  .tabla { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
  .tabla th { background: #1e3a8a; color: white; padding: 8px 6px; text-align: left; white-space: nowrap; }
  .tabla td { padding: 6px; border-bottom: 1px solid #e5e7eb; white-space: nowrap; }
  .tabla tbody tr:nth-child(even) { background: #f9fafb; }
  td.estado[data-estado='Vencido'] { color: #b91c1c; font-weight: bold; }
  td.estado[data-estado='Devuelto con retraso'] { color: #b45309; }
  td.estado[data-estado='Activo'] { color: #1d4ed8; }
  .paginacion { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-top: 12px; }
  .paginacion small, .nota { color: #6b7280; font-size: 0.8rem; }
</style>
