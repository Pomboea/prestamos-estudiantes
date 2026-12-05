<script>
  // Página /tablero (módulo 'tablero' de moduloxrol: admin y coordinador).
  // 1) Si existe VITE_POWERBI_URL, incrusta el dashboard publicado de Power BI con <iframe>.
  // 2) Tablero de respaldo en la propia app con los MISMOS 4 KPIs, 6 gráficos y 2 filtros, alimentado
  //    por /api/dashboard (mismas vistas que Power BI). El respaldo NO reemplaza el archivo .pbix.
  import { onMount } from 'svelte';
  import Header from '$lib/components/Header.svelte';
  import Card from '$lib/components/Card.svelte';
  import Boton from '$lib/components/Boton.svelte';
  import Alerta from '$lib/components/Alerta.svelte';
  import Cargando from '$lib/components/Cargando.svelte';
  import TarjetaKpi from '$lib/components/TarjetaKpi.svelte';
  import GraficoBarras from '$lib/components/GraficoBarras.svelte';
  import GraficoCircular from '$lib/components/GraficoCircular.svelte';
  import { obtenerFiltrosTablero, obtenerDatosTablero } from '$lib/services/api_dashboard.js';

  const urlPowerBI = import.meta.env.VITE_POWERBI_URL || '';
  let vista = urlPowerBI ? 'powerbi' : 'respaldo';
  let iframeCargado = false;

  let categorias = [];
  let desde = '2025-01-01';
  let hasta = '2026-12-31';
  let categoria = '';
  let datos = null;
  let cargando = false;
  let mensaje = '';

  async function cargar() {
    cargando = true;
    mensaje = '';
    try {
      datos = await obtenerDatosTablero(desde, hasta, categoria);
    } catch (e) {
      mensaje = e.message;
    }
    cargando = false;
  }

  function limpiar() {
    desde = rango.min || '2025-01-01';
    hasta = rango.max || '2026-12-31';
    categoria = '';
    cargar();
  }

  let rango = {};
  onMount(async () => {
    try {
      const f = await obtenerFiltrosTablero();
      categorias = f.categorias;
      rango = { min: f.fecha_min, max: f.fecha_max };
      if (f.fecha_min) desde = f.fecha_min;
      if (f.fecha_max) hasta = f.fecha_max;
    } catch (e) {
      mensaje = e.message;
    }
    await cargar();
  });
</script>

<Header titulo="Tablero de indicadores" subtitulo="Préstamos entre estudiantes · datos agregados y anonimizados" />

<div class="pestanas">
  <button class:activa={vista === 'powerbi'} on:click={() => (vista = 'powerbi')}>Power BI (iframe)</button>
  <button class:activa={vista === 'respaldo'} on:click={() => (vista = 'respaldo')}>Tablero de respaldo en la app</button>
</div>

{#if vista === 'powerbi'}
  <Card>
    {#if urlPowerBI}
      {#if !iframeCargado}<Cargando />{/if}
      <iframe
        title="Dashboard Power BI presU"
        src={urlPowerBI}
        class="powerbi"
        allowfullscreen
        loading="lazy"
        referrerpolicy="no-referrer"
        on:load={() => (iframeCargado = true)}
      ></iframe>
      <p class="nota">Dashboard publicado en Power BI. Solo contiene datos agregados (sin nombres, correos ni IDs).</p>
    {:else}
      <Alerta tipo="info" mensaje="Aún no se ha configurado la URL del dashboard de Power BI (variable VITE_POWERBI_URL). Mientras tanto use el tablero de respaldo." />
      <p class="nota">Cuando publique el informe, copie el enlace de inserción en <code>presU/.env</code> como <code>VITE_POWERBI_URL=…</code> y vuelva a compilar.</p>
    {/if}
  </Card>
{:else}
  <Card>
    <form class="filtros" on:submit|preventDefault={cargar}>
      <div class="filtro">
        <label for="desde">Desde</label>
        <input id="desde" type="date" bind:value={desde} min={rango.min} max={hasta} required />
      </div>
      <div class="filtro">
        <label for="hasta">Hasta</label>
        <input id="hasta" type="date" bind:value={hasta} min={desde} max={rango.max} required />
      </div>
      <div class="filtro">
        <label for="categoria">Categoría</label>
        <select id="categoria" bind:value={categoria} on:change={cargar}>
          <option value="">Todas</option>
          {#each categorias as c (c)}<option value={c}>{c}</option>{/each}
        </select>
      </div>
      <div class="acciones">
        <Boton tipo="submit" deshabilitado={cargando}>Aplicar</Boton>
        <Boton variante="gris" on:click={limpiar}>Limpiar</Boton>
      </div>
    </form>
    <Alerta tipo="error" {mensaje} />
  </Card>

  {#if cargando && !datos}
    <Cargando />
  {:else if datos}
    <div class="kpis" class:atenuado={cargando}>
      {#each datos.kpis as k (k.clave)}
        <TarjetaKpi nombre={k.nombre} valor={k.valor} unidad={k.unidad} formula={k.formula} />
      {/each}
    </div>
    <div class="graficos" class:atenuado={cargando}>
      {#each datos.graficos as g (g.clave)}
        {#if g.tipo === 'circular'}
          <GraficoCircular titulo={g.titulo} pregunta={g.pregunta} datos={g.datos} />
        {:else}
          <GraficoBarras titulo={g.titulo} pregunta={g.pregunta} datos={g.datos} />
        {/if}
      {/each}
    </div>
    <p class="nota">Fuente: {datos.fuente}. Este tablero de respaldo replica el dashboard de Power BI; no reemplaza el archivo .pbix.</p>
  {/if}
{/if}

<style>
  .pestanas { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
  .pestanas button { border: 1px solid #1e3a8a; background: white; color: #1e3a8a; padding: 8px 14px; border-radius: 6px; cursor: pointer; font-weight: bold; }
  .pestanas button.activa { background: #1e3a8a; color: white; }
  .powerbi { width: 100%; height: 75vh; min-height: 480px; border: 0; }
  .filtros { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; border: 2px solid #7c3aed; border-radius: 10px; padding: 12px; }
  .filtro { display: flex; flex-direction: column; min-width: 150px; flex: 1; }
  .filtro label { font-weight: bold; margin-bottom: 4px; color: #6d28d9; }
  .filtro input, .filtro select { padding: 8px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.95rem; }
  .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 18px; }
  .graficos { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; }
  .atenuado { opacity: 0.55; }
  .nota { font-size: 0.8rem; color: #6b7280; margin-top: 12px; }
  @media (max-width: 500px) { .graficos { grid-template-columns: 1fr; } }
</style>
