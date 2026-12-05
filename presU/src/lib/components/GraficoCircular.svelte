<script>
  // Gráfico circular (SVG) con leyenda y porcentajes
  export let titulo = '';
  export let pregunta = '';
  export let datos = [];
  const colores = ['#1e3a8a', '#f59e0b', '#16a34a', '#dc2626', '#7c3aed', '#0891b2', '#db2777', '#6b7280'];
  $: total = datos.reduce((s, d) => s + d.valor, 0);
  function arcos(lista, suma) {
    let angulo = -Math.PI / 2;
    return lista.map((d, i) => {
      const fraccion = suma ? d.valor / suma : 0;
      const inicio = angulo;
      angulo += fraccion * 2 * Math.PI;
      const grande = fraccion > 0.5 ? 1 : 0;
      const [x1, y1] = [50 + 45 * Math.cos(inicio), 50 + 45 * Math.sin(inicio)];
      const [x2, y2] = [50 + 45 * Math.cos(angulo), 50 + 45 * Math.sin(angulo)];
      const ruta = fraccion >= 0.9999 ? 'M 50 5 A 45 45 0 1 1 49.99 5 Z' : `M 50 50 L ${x1} ${y1} A 45 45 0 ${grande} 1 ${x2} ${y2} Z`;
      return { ...d, ruta, color: colores[i % colores.length], porcentaje: (fraccion * 100).toFixed(1) };
    });
  }
  $: segmentos = arcos(datos, total);
</script>

<figure class="grafico">
  <figcaption><strong>{titulo}</strong><span>{pregunta}</span></figcaption>
  {#if total === 0}
    <p class="vacio">Sin datos para los filtros seleccionados</p>
  {:else}
    <div class="cuerpo">
      <svg viewBox="0 0 100 100" role="img" aria-label={titulo}>
        {#each segmentos as s (s.etiqueta)}
          <path d={s.ruta} fill={s.color} stroke="white" stroke-width="0.6"><title>{s.etiqueta}: {s.valor} ({s.porcentaje} %)</title></path>
        {/each}
      </svg>
      <ul>
        {#each segmentos as s (s.etiqueta)}
          <li><span class="color" style="background: {s.color}"></span>{s.etiqueta}: <b>{s.valor.toLocaleString('es-CO')}</b> ({s.porcentaje} %)</li>
        {/each}
      </ul>
    </div>
  {/if}
</figure>

<style>
  .grafico { margin: 0; background: white; border: 1px solid #e5e7eb; border-top: 5px solid #16a34a; border-radius: 10px; padding: 14px; }
  figcaption { display: flex; flex-direction: column; margin-bottom: 10px; }
  figcaption span { font-size: 0.78rem; color: #6b7280; }
  .cuerpo { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
  svg { width: 150px; height: 150px; flex-shrink: 0; }
  ul { list-style: none; margin: 0; padding: 0; font-size: 0.8rem; display: flex; flex-direction: column; gap: 4px; }
  .color { display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 6px; vertical-align: middle; }
  .vacio { color: #9ca3af; font-size: 0.85rem; }
</style>
