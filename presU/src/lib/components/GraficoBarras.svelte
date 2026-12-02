<script>
  // Gráfico de barras horizontales (HTML/CSS, sin librerías: funciona igual en navegador y WebView)
  export let titulo = '';
  export let pregunta = '';
  export let datos = []; // [{ etiqueta, valor }]
  $: maximo = Math.max(1, ...datos.map((d) => d.valor));
  $: total = datos.reduce((s, d) => s + d.valor, 0);
</script>

<figure class="grafico">
  <figcaption><strong>{titulo}</strong><span>{pregunta}</span></figcaption>
  {#if datos.length === 0}
    <p class="vacio">Sin datos para los filtros seleccionados</p>
  {:else}
    <div class="barras">
      {#each datos as d (d.etiqueta)}
        <div class="fila" title="{d.etiqueta}: {d.valor} ({total ? ((100 * d.valor) / total).toFixed(1) : 0} %)">
          <span class="etiqueta">{d.etiqueta}</span>
          <span class="pista"><span class="barra" style="width: {(100 * d.valor) / maximo}%"></span></span>
          <span class="numero">{d.valor.toLocaleString('es-CO')}</span>
        </div>
      {/each}
    </div>
  {/if}
</figure>

<style>
  .grafico { margin: 0; background: white; border: 1px solid #e5e7eb; border-top: 5px solid #16a34a; border-radius: 10px; padding: 14px; }
  figcaption { display: flex; flex-direction: column; margin-bottom: 10px; }
  figcaption span { font-size: 0.78rem; color: #6b7280; }
  .barras { display: flex; flex-direction: column; gap: 5px; max-height: 330px; overflow-y: auto; }
  .fila { display: grid; grid-template-columns: minmax(80px, 38%) 1fr auto; align-items: center; gap: 8px; font-size: 0.8rem; }
  .etiqueta { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .pista { background: #f3f4f6; border-radius: 4px; height: 14px; }
  .barra { display: block; height: 100%; background: #1e3a8a; border-radius: 4px; min-width: 2px; }
  .numero { font-weight: bold; color: #1f2937; min-width: 38px; text-align: right; }
  .vacio { color: #9ca3af; font-size: 0.85rem; }
</style>
