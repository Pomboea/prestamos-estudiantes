<script>
  // Tarjeta de indicador (KPI): nombre, valor, unidad y fórmula
  export let nombre = '';
  export let valor = null;
  export let unidad = '';
  export let formula = '';
  $: texto = valor === null || valor === undefined ? '—' : Number(valor).toLocaleString('es-CO', { maximumFractionDigits: 2 });
</script>

<div class="kpi" title={formula}>
  <span class="nombre">{nombre}</span>
  <span class="valor">{texto}{#if unidad && texto !== '—'}<small> {unidad}</small>{/if}</span>
  <span class="formula">{formula}</span>
</div>

<style>
  .kpi {
    background: white;
    border: 1px solid #e5e7eb;
    border-left: 6px solid #dc2626;
    border-radius: 10px;
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 4px;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.06);
  }
  .nombre { font-size: 0.85rem; color: #6b7280; font-weight: bold; text-transform: uppercase; }
  .valor { font-size: 1.9rem; font-weight: bold; color: #1e3a8a; }
  .valor small { font-size: 0.95rem; color: #4b5563; }
  .formula { font-size: 0.75rem; color: #9ca3af; }
</style>
