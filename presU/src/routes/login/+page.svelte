<script>
  import { goto } from '$app/navigation';
  import Header from '$lib/components/Header.svelte';
  import Card from '$lib/components/Card.svelte';
  import CampoFormulario from '$lib/components/CampoFormulario.svelte';
  import Boton from '$lib/components/Boton.svelte';
  import Alerta from '$lib/components/Alerta.svelte';
  import { iniciarSesion } from '$lib/services/api_usuario.js';
  import { esNativo } from '$lib/token.js';
  import { onMount } from 'svelte';

  // App móvil: la dirección HTTPS de las APIs se puede cambiar sin recompilar el APK
  let nativo = false;
  let apiUrl = '';
  let apiAuxUrl = '';
  onMount(() => {
    nativo = esNativo();
    apiUrl = localStorage.getItem('api_url') || import.meta.env.VITE_API_URL || '';
    apiAuxUrl = localStorage.getItem('api_aux_url') || import.meta.env.VITE_API_AUX_URL || '';
  });
  function guardarServidor() {
    const limpiar = (u) => u.trim().replace(/\/+$/, '');
    if (apiUrl && !/^https:\/\//.test(limpiar(apiUrl))) {
      mensaje = 'Use una dirección HTTPS (Android bloquea HTTP sin cifrar)';
      return;
    }
    localStorage.setItem('api_url', limpiar(apiUrl));
    localStorage.setItem('api_aux_url', limpiar(apiAuxUrl));
    location.reload(); // los servicios leen la dirección al cargar
  }

  let correo = '';
  let contrasena = '';
  let mensaje = '';
  let enviando = false;

  async function entrar(evento) {
    evento.preventDefault();
    enviando = true;
    mensaje = '';
    try {
      await iniciarSesion(correo, contrasena);
      goto('/');
    } catch (error) {
      mensaje = 'No se pudo iniciar sesión: ' + error.message;
    }
    enviando = false;
  }
</script>

<div class="caja">
  <Header titulo="Iniciar sesión" subtitulo="Autenticación con JWT según su rol" />
  <Card>
    <form on:submit={entrar}>
      <CampoFormulario etiqueta="Correo institucional" nombre="correo" tipo="correo" requerido bind:valor={correo} />
      <CampoFormulario etiqueta="Contraseña" nombre="contrasena" tipo="clave" requerido bind:valor={contrasena} />
      <Boton tipo="submit" deshabilitado={enviando}>{enviando ? 'Ingresando...' : 'Ingresar'}</Boton>
    </form>
    <Alerta tipo="error" {mensaje} />
  </Card>
  {#if nativo}
    <Card>
      <details>
        <summary>Servidor (app móvil)</summary>
        <CampoFormulario etiqueta="URL API principal (FastAPI)" nombre="api_url" bind:valor={apiUrl} ayuda="p. ej. https://api-prestamos-fastapi.onrender.com" />
        <CampoFormulario etiqueta="URL API auxiliar (Express)" nombre="api_aux_url" bind:valor={apiAuxUrl} />
        <Boton variante="gris" on:click={guardarServidor}>Guardar y recargar</Boton>
      </details>
    </Card>
  {/if}
</div>

<style>
  .caja {
    max-width: 420px;
    margin: 40px auto;
  }
</style>
