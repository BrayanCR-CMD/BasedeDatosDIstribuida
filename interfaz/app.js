/* =====================================================================
   Panel de la Base de Datos Distribuida.
   Interfaz web nativa: se conecta por LAN a la API de cada nodo.
   ===================================================================== */

const $ = (sel, raiz = document) => raiz.querySelector(sel);
const $$ = (sel, raiz = document) => Array.from(raiz.querySelectorAll(sel));

// Columnas que son llave foranea -> catalogo al que apuntan (para dibujar select).
const FK = {
  IdMarca: 'Marcas',
  IdLinea: 'Lineas',
  IdMedida: 'Medidas',
  IdSucursal: 'Sucursales',
  IdCliente: 'Clientes',
  IdProducto: 'Productos',
};

const ESTADO = {
  nodos: [],
  porNombre: {},
  matriz: null,
  catalogos: [],
  escritura: false,
  datos: {},
  catalogoActual: null,
  catalogoInfo: null,
};

// ------------------------------------------------------------- utilidades
function esc(valor) {
  if (valor === null || valor === undefined) return '';
  return String(valor).replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
  ));
}

function toast(mensaje, tipo = '') {
  const cont = $('#notificaciones');
  const el = document.createElement('div');
  el.className = 'toast ' + tipo;
  el.textContent = mensaje;
  cont.appendChild(el);
  setTimeout(() => el.remove(), 3600);
}

function avisar(selector, mensaje, tipo = 'info') {
  const el = $(selector);
  if (!mensaje) { el.classList.add('oculto'); return; }
  el.className = `aviso aviso-${tipo}`;
  el.innerHTML = mensaje;
}

async function pedir(nombreNodo, ruta, opciones = {}) {
  const nodo = ESTADO.porNombre[nombreNodo];
  if (!nodo) throw new Error(`Nodo desconocido: ${nombreNodo}`);
  const resp = await fetch(nodo.url + ruta, {
    headers: { 'Content-Type': 'application/json' },
    ...opciones,
  });
  let datos = {};
  try { datos = await resp.json(); } catch (e) { /* sin cuerpo */ }
  if (!resp.ok) throw new Error(datos.error || `Error ${resp.status}`);
  return datos;
}

function chipsConexion(nodos) {
  const conectados = nodos.filter((n) => n.conectado).length;
  const chip = $('#estado-global');
  const total = nodos.length;
  chip.className = 'chip ' + (conectados === total ? 'chip-ok' : 'chip-error');
  chip.textContent = `${conectados}/${total} nodos en línea`;
}

// --------------------------------------------------------------- PANEL
function resumenReplicacion(repl) {
  if (!repl || repl.error) return '';
  if (repl.rol === 'matriz') {
    const subs = (repl.suscriptores || []).map((s) => esc(s.suscriptor)).join(', ') || '—';
    return `<div class="dato"><span>Replicación</span><span>Publica a: ${subs}</span></div>`;
  }
  const s = repl.suscripcion;
  const estado = repl.agente ? repl.agente.ultima.estado : '—';
  return `<div class="dato"><span>Suscripción</span><span>${s ? esc(s.publicacion) : '—'} · ${esc(estado)}</span></div>`;
}

function tarjetaNodo(n) {
  const estado = n.conectado
    ? '<span class="chip chip-ok">Conectado</span>'
    : '<span class="chip chip-error">Sin conexión</span>';
  const tablas = Object.entries(n.tablas || {})
    .map(([t, c]) => `<span class="pastilla">${esc(t)} <b>${c}</b></span>`).join('');
  return `
    <article class="tarjeta">
      <span class="rol">${esc(n.rol)} · IdSucursal ${n.id_sucursal}</span>
      <h3>${esc(n.nodo)} — ${esc(n.base)}</h3>
      <div class="meta"><code>${esc(n.host)}:${n.puerto}</code> &nbsp; ${estado}</div>
      ${tablas ? `<div class="lista-tablas">${tablas}</div>` : ''}
      ${resumenReplicacion(n.replicacion)}
    </article>`;
}

async function recargarPanel() {
  const cont = $('#tarjetas-nodos');
  cont.innerHTML = '<div class="vacio">Consultando el estado de los nodos…</div>';
  try {
    const data = await pedir(ESTADO.matriz.nodo, '/api/nodos');
    cont.innerHTML = data.nodos.map(tarjetaNodo).join('');
    chipsConexion(data.nodos);
  } catch (e) {
    cont.innerHTML = `<div class="aviso aviso-error">No se pudo consultar la Matriz: ${esc(e.message)}</div>`;
    const chip = $('#estado-global');
    chip.className = 'chip chip-error';
    chip.textContent = 'Matriz sin conexión';
  }
}

// ------------------------------------------------------------ CATALOGOS
async function cargarInfoCatalogos() {
  const info = await pedir(ESTADO.matriz.nodo, '/api/catalogos');
  ESTADO.catalogos = info.catalogos;
  ESTADO.escritura = info.escritura;
  $('#selector-catalogo').innerHTML = ESTADO.catalogos
    .map((c) => `<option value="${esc(c.tabla)}">${esc(c.tabla)}</option>`).join('');
  $('#boton-nuevo-catalogo').style.display = ESTADO.escritura ? '' : 'none';
}

async function cargarTodosLosCatalogos() {
  ESTADO.datos = {};
  for (const c of ESTADO.catalogos) {
    try {
      const r = await pedir(ESTADO.matriz.nodo, `/api/catalogos/${c.tabla}`);
      ESTADO.datos[c.tabla] = r.filas;
    } catch (e) {
      ESTADO.datos[c.tabla] = [];
    }
  }
  llenarSelectProductos();
}

async function cargarTablaCatalogo() {
  avisar('#aviso-catalogo', '');
  ESTADO.catalogoActual = $('#selector-catalogo').value;
  ESTADO.catalogoInfo = ESTADO.catalogos.find((c) => c.tabla === ESTADO.catalogoActual);
  const cont = $('#tabla-catalogo');
  cont.innerHTML = '<div class="vacio">Cargando…</div>';
  try {
    const data = await pedir(ESTADO.matriz.nodo, `/api/catalogos/${ESTADO.catalogoActual}`);
    const filas = data.filas || [];
    if (!filas.length) { cont.innerHTML = '<div class="vacio">Sin registros.</div>'; return; }
    const cols = Object.keys(filas[0]);
    const pk = ESTADO.catalogoInfo.pk;
    const head = cols.map((c) => `<th>${esc(c)}</th>`).join('') + (ESTADO.escritura ? '<th>Acciones</th>' : '');
    const body = filas.map((f) => {
      const celdas = cols.map((c) => `<td>${esc(f[c])}</td>`).join('');
      const acciones = ESTADO.escritura
        ? `<td class="acciones">
             <button class="boton boton-suave boton-mini" data-editar="${esc(f[pk])}">Editar</button>
             <button class="boton boton-peligro boton-mini" data-eliminar="${esc(f[pk])}">Eliminar</button>
           </td>` : '';
      return `<tr>${celdas}${acciones}</tr>`;
    }).join('');
    cont.innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
  } catch (e) {
    cont.innerHTML = `<div class="vacio">Error: ${esc(e.message)}</div>`;
  }
}

function campoCatalogo(col, info, fila) {
  const valor = fila ? fila[col] : '';
  const esPk = col === info.pk;
  const ref = FK[col];
  if (ref && ESTADO.datos[ref] && ESTADO.datos[ref].length && !esPk) {
    const opciones = ESTADO.datos[ref].map((r) => {
      const id = r[Object.keys(r)[0]];
      const texto = r.Nombre || id;
      const sel = String(id) === String(valor) ? 'selected' : '';
      return `<option value="${esc(id)}" ${sel}>${esc(id)} · ${esc(texto)}</option>`;
    }).join('');
    return `<label>${esc(col)}<select data-campo="${col}"><option value="">—</option>${opciones}</select></label>`;
  }
  const tipo = /precio|total/i.test(col) ? 'number' : (/^Id/i.test(col) ? 'number' : 'text');
  const extra = (esPk && fila) ? 'readonly' : '';
  return `<label>${esc(col)}<input data-campo="${col}" type="${tipo}" step="any" value="${esc(valor)}" ${extra}></label>`;
}

function abrirFormCatalogo(fila) {
  const info = ESTADO.catalogoInfo;
  const campos = info.columnas.map((c) => campoCatalogo(c, info, fila)).join('');
  const cont = $('#form-catalogo');
  cont.innerHTML = `
    <h3>${fila ? 'Editar' : 'Nuevo'} registro · ${esc(info.tabla)}</h3>
    <div class="rejilla-form">${campos}</div>
    <div class="acciones-form">
      <button class="boton" id="guardar-catalogo">Guardar</button>
      <button class="boton boton-suave" id="cancelar-catalogo">Cancelar</button>
    </div>`;
  cont.classList.remove('oculto');
  $('#cancelar-catalogo').onclick = () => cont.classList.add('oculto');
  $('#guardar-catalogo').onclick = () => guardarCatalogo(fila);
}

async function guardarCatalogo(fila) {
  const info = ESTADO.catalogoInfo;
  const datos = {};
  $$('#form-catalogo [data-campo]').forEach((el) => {
    let v = el.value;
    if (v === '') v = null;
    else if (el.type === 'number') v = Number(v);
    datos[el.dataset.campo] = v;
  });
  try {
    if (fila) {
      await pedir(ESTADO.matriz.nodo, `/api/catalogos/${info.tabla}/${fila[info.pk]}`,
        { method: 'PUT', body: JSON.stringify(datos) });
      toast('Registro actualizado. Se replicará a las sucursales.', 'ok');
    } else {
      await pedir(ESTADO.matriz.nodo, `/api/catalogos/${info.tabla}`,
        { method: 'POST', body: JSON.stringify(datos) });
      toast('Registro creado. Se replicará a las sucursales.', 'ok');
    }
    $('#form-catalogo').classList.add('oculto');
    await cargarTodosLosCatalogos();
    await cargarTablaCatalogo();
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

async function eliminarCatalogo(pkVal) {
  if (!window.confirm(`¿Eliminar el registro ${pkVal} de ${ESTADO.catalogoActual}?`)) return;
  try {
    await pedir(ESTADO.matriz.nodo, `/api/catalogos/${ESTADO.catalogoActual}/${pkVal}`, { method: 'DELETE' });
    toast('Registro eliminado.', 'ok');
    await cargarTodosLosCatalogos();
    await cargarTablaCatalogo();
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

// --------------------------------------------------------------- VENTAS
async function recargarVentas() {
  const nodo = $('#selector-ventas').value;
  const cont = $('#tabla-ventas');
  cont.innerHTML = '<div class="vacio">Cargando…</div>';
  try {
    const data = await pedir(nodo, '/api/ventas');
    const ventas = data.ventas || [];
    if (!ventas.length) { cont.innerHTML = '<div class="vacio">Sin ventas registradas.</div>'; return; }
    const body = ventas.map((v) => `
      <tr>
        <td>${v.IdVenta}</td>
        <td>${esc(v.FolioVenta)}</td>
        <td>${esc(v.Cliente)}</td>
        <td>${esc(String(v.Fecha).slice(0, 19).replace('T', ' '))}</td>
        <td>${v.Partidas}</td>
        <td>$ ${Number(v.Total).toFixed(2)}</td>
        <td class="acciones"><button class="boton boton-suave boton-mini" data-ver-venta="${v.IdVenta}">Ver</button></td>
      </tr>`).join('');
    cont.innerHTML = `<table><thead><tr><th>ID</th><th>Folio</th><th>Cliente</th><th>Fecha</th><th>Partidas</th><th>Total</th><th></th></tr></thead><tbody>${body}</tbody></table>`;
  } catch (e) {
    cont.innerHTML = `<div class="vacio">Error: ${esc(e.message)}</div>`;
  }
}

function abrirFormVenta() {
  const nodo = $('#selector-ventas').value;
  const clientes = ESTADO.datos.Clientes || [];
  const cont = $('#form-venta');
  cont.innerHTML = `
    <h3>Registrar venta en ${esc(nodo)}</h3>
    <label>Cliente
      <select id="venta-cliente">
        ${clientes.map((c) => `<option value="${c.IdCliente}">${esc(c.IdCliente)} · ${esc(c.Nombre)}</option>`).join('')}
      </select>
    </label>
    <div id="lineas-venta" style="margin-top:14px"></div>
    <button class="boton boton-suave" id="agregar-linea">+ Agregar producto</button>
    <h3 style="margin-top:16px">Total: <span id="venta-total">$ 0.00</span></h3>
    <div class="acciones-form">
      <button class="boton" id="guardar-venta">Registrar venta</button>
      <button class="boton boton-suave" id="cancelar-venta">Cancelar</button>
    </div>`;
  cont.classList.remove('oculto');
  $('#agregar-linea').onclick = agregarLineaVenta;
  $('#cancelar-venta').onclick = () => cont.classList.add('oculto');
  $('#guardar-venta').onclick = guardarVenta;
  agregarLineaVenta();
}

function agregarLineaVenta() {
  const productos = ESTADO.datos.Productos || [];
  if (!productos.length) { toast('No hay productos disponibles.', 'error'); return; }
  const cont = $('#lineas-venta');
  const div = document.createElement('div');
  div.className = 'linea-venta';
  const ops = productos.map((p) => `<option value="${p.IdProducto}">${esc(p.IdProducto)} · ${esc(p.Nombre)}</option>`).join('');
  div.innerHTML = `
    <label>Producto<select class="lv-producto">${ops}</select></label>
    <label>Precio<input class="lv-precio" type="number" step="0.01" value="${Number(productos[0].Precio).toFixed(2)}"></label>
    <label>Cantidad<input class="lv-cantidad" type="number" min="1" value="1"></label>
    <div class="total-linea lv-subtotal">$ 0.00</div>
    <button class="boton boton-peligro boton-mini lv-quitar">Quitar</button>`;
  cont.appendChild(div);

  const selP = $('.lv-producto', div);
  const inpPrecio = $('.lv-precio', div);
  const inpCant = $('.lv-cantidad', div);
  selP.onchange = () => {
    const p = productos.find((x) => String(x.IdProducto) === String(selP.value));
    if (p) inpPrecio.value = Number(p.Precio).toFixed(2);
    recalcularTotalVenta();
  };
  inpPrecio.oninput = recalcularTotalVenta;
  inpCant.oninput = recalcularTotalVenta;
  $('.lv-quitar', div).onclick = () => { div.remove(); recalcularTotalVenta(); };
  recalcularTotalVenta();
}

function recalcularTotalVenta() {
  let total = 0;
  $$('#lineas-venta .linea-venta').forEach((div) => {
    const precio = Number($('.lv-precio', div).value) || 0;
    const cantidad = Number($('.lv-cantidad', div).value) || 0;
    const subtotal = precio * cantidad;
    $('.lv-subtotal', div).textContent = `$ ${subtotal.toFixed(2)}`;
    total += subtotal;
  });
  const etiqueta = $('#venta-total');
  if (etiqueta) etiqueta.textContent = `$ ${total.toFixed(2)}`;
}

async function guardarVenta() {
  const nodo = $('#selector-ventas').value;
  const idCliente = Number($('#venta-cliente').value);
  const detalles = $$('#lineas-venta .linea-venta').map((div) => ({
    IdProducto: Number($('.lv-producto', div).value),
    Cantidad: Number($('.lv-cantidad', div).value),
    PrecioUnitario: Number($('.lv-precio', div).value),
  })).filter((d) => d.IdProducto && d.Cantidad > 0);
  if (!detalles.length) { toast('Agrega al menos un producto.', 'error'); return; }
  try {
    const r = await pedir(nodo, '/api/ventas', { method: 'POST', body: JSON.stringify({ IdCliente: idCliente, Detalles: detalles }) });
    toast(`Venta ${r.FolioVenta} registrada por $ ${Number(r.Total).toFixed(2)}.`, 'ok');
    $('#form-venta').classList.add('oculto');
    await recargarVentas();
    if ($('#selector-inventario').value === nodo) await recargarInventario();
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

async function verVenta(id) {
  const nodo = $('#selector-ventas').value;
  try {
    const d = await pedir(nodo, `/api/ventas/${id}`);
    const filas = (d.detalles || []).map((x) => `
      <tr><td>${esc(x.Producto)}</td><td>${x.Cantidad}</td>
      <td>$ ${Number(x.PrecioUnitario).toFixed(2)}</td><td>$ ${Number(x.Subtotal).toFixed(2)}</td></tr>`).join('');
    const cont = $('#detalle-venta');
    cont.innerHTML = `
      <h3>Venta ${esc(d.venta.FolioVenta)} · Total $ ${Number(d.venta.Total).toFixed(2)}</h3>
      <div class="contenedor-tabla">
        <table><thead><tr><th>Producto</th><th>Cantidad</th><th>Precio</th><th>Subtotal</th></tr></thead>
        <tbody>${filas}</tbody></table>
      </div>
      <div class="acciones-form"><button class="boton boton-suave" id="cerrar-detalle">Cerrar</button></div>`;
    cont.classList.remove('oculto');
    $('#cerrar-detalle').onclick = () => cont.classList.add('oculto');
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

// ----------------------------------------------------------- INVENTARIO
function llenarSelectProductos() {
  const sel = $('#inv-producto');
  if (!sel) return;
  const productos = ESTADO.datos.Productos || [];
  sel.innerHTML = productos.map((p) => `<option value="${p.IdProducto}">${esc(p.IdProducto)} · ${esc(p.Nombre)}</option>`).join('');
}

async function recargarInventario() {
  const nodo = $('#selector-inventario').value;
  const cont = $('#tabla-inventario');
  cont.innerHTML = '<div class="vacio">Cargando…</div>';
  try {
    const data = await pedir(nodo, '/api/inventarios');
    const filas = data.inventarios || [];
    if (!filas.length) { cont.innerHTML = '<div class="vacio">Sin existencias registradas.</div>'; return; }
    const body = filas.map((i) => {
      const bajo = i.StockActual <= i.StockMinimo ? ' style="color:#dc2626;font-weight:600"' : '';
      return `<tr><td>${esc(i.Producto)}</td><td${bajo}>${i.StockActual}</td><td>${i.StockMinimo}</td></tr>`;
    }).join('');
    cont.innerHTML = `<table><thead><tr><th>Producto</th><th>Stock actual</th><th>Stock mínimo</th></tr></thead><tbody>${body}</tbody></table>`;
  } catch (e) {
    cont.innerHTML = `<div class="vacio">Error: ${esc(e.message)}</div>`;
  }
}

async function guardarInventario() {
  const nodo = $('#selector-inventario').value;
  const datos = {
    IdProducto: Number($('#inv-producto').value),
    StockActual: Number($('#inv-stock').value),
    StockMinimo: Number($('#inv-minimo').value),
  };
  try {
    await pedir(nodo, '/api/inventarios', { method: 'POST', body: JSON.stringify(datos) });
    toast('Inventario actualizado.', 'ok');
    await recargarInventario();
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

// ---------------------------------------------------------- REPLICACION
async function recargarReplicacion() {
  const cont = $('#contenido-replicacion');
  cont.innerHTML = '<div class="vacio">Consultando la replicación…</div>';
  try {
    const pub = await pedir(ESTADO.matriz.nodo, '/api/replicacion/estado');
    const suscriptores = (pub.suscriptores || [])
      .map((s) => `${esc(s.suscriptor)} (${esc(s.tipo)})`).join(', ') || '—';
    let html = `
      <div class="tarjeta-repl">
        <h3>Publicador · ${esc(ESTADO.matriz.base)}</h3>
        <div class="dato"><span>Publicación</span><span>${esc(pub.publicacion)}</span></div>
        <div class="dato"><span>Base de distribución</span><span>${esc(pub.base_distribucion)}</span></div>
        <div class="dato"><span>Suscriptores</span><span>${suscriptores}</span></div>
      </div>`;

    if ((pub.agentes || []).length) {
      const filas = pub.agentes.map((a) => `
        <tr><td>${esc(a.suscriptor)}</td>
        <td><span class="chip ${a.ultima.estado === 'Correcto' ? 'chip-ok' : 'chip-neutro'}">${esc(a.ultima.estado)}</span></td>
        <td>${esc(a.ultima.fecha)}</td></tr>`).join('');
      html += `<div class="tarjeta-repl"><h3>Agentes de distribución</h3>
        <div class="contenedor-tabla"><table><thead><tr><th>Suscriptor</th><th>Último resultado</th><th>Fecha</th></tr></thead>
        <tbody>${filas}</tbody></table></div></div>`;
    }

    for (const n of ESTADO.nodos.filter((x) => x.rol === 'sucursal')) {
      try {
        const rep = await pedir(n.nodo, '/api/replicacion/estado');
        const s = rep.suscripcion;
        html += `
          <div class="tarjeta-repl">
            <h3>Suscriptor · ${esc(n.base)}</h3>
            <div class="dato"><span>Publicación</span><span>${s ? esc(s.publicacion) : '—'}</span></div>
            <div class="dato"><span>Modo</span><span>${s ? esc(s.modo) : '—'}</span></div>
            <div class="dato"><span>Última sincronización</span><span>${s ? esc(s.ultima_sincronizacion) : '—'}</span></div>
            <div class="dato"><span>Agente</span><span>${rep.agente ? esc(rep.agente.ultima.estado) + ' · ' + esc(rep.agente.ultima.fecha) : '—'}</span></div>
          </div>`;
      } catch (e) {
        html += `<div class="tarjeta-repl"><h3>Suscriptor · ${esc(n.nodo)}</h3><div class="vacio">Sin respuesta: ${esc(e.message)}</div></div>`;
      }
    }
    cont.innerHTML = html;
  } catch (e) {
    cont.innerHTML = `<div class="aviso aviso-error">Error consultando la replicación: ${esc(e.message)}</div>`;
  }
}

async function accionSnapshot() {
  try {
    const r = await pedir(ESTADO.matriz.nodo, '/api/replicacion/snapshot', { method: 'POST' });
    toast(r.mensaje || 'Instantánea solicitada.', 'ok');
    setTimeout(recargarReplicacion, 1500);
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

async function accionSincronizar() {
  try {
    const r = await pedir(ESTADO.matriz.nodo, '/api/replicacion/sincronizar', { method: 'POST' });
    toast('Agentes de distribución disparados.', 'ok');
    setTimeout(recargarReplicacion, 1500);
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

// ------------------------------------------------------------- navegacion
function cambiarVista(nombre) {
  $$('.pestana').forEach((p) => p.classList.toggle('activa', p.dataset.vista === nombre));
  $$('.vista').forEach((v) => v.classList.toggle('activa', v.id === `vista-${nombre}`));
  if (nombre === 'panel') recargarPanel();
  if (nombre === 'catalogos') cargarTablaCatalogo();
  if (nombre === 'ventas') recargarVentas();
  if (nombre === 'inventario') recargarInventario();
  if (nombre === 'replicacion') recargarReplicacion();
}

function llenarSelectorNodos(selector) {
  $(selector).innerHTML = ESTADO.nodos
    .map((n) => `<option value="${esc(n.nodo)}">${esc(n.nodo)} · ${esc(n.base)}</option>`).join('');
}

function enlazarEventos() {
  $$('.pestana').forEach((p) => { p.onclick = () => cambiarVista(p.dataset.vista); });

  $('#boton-refrescar').onclick = () => {
    const activa = $('.pestana.activa').dataset.vista;
    cambiarVista(activa);
  };

  $('#selector-catalogo').onchange = cargarTablaCatalogo;
  $('#boton-nuevo-catalogo').onclick = () => abrirFormCatalogo(null);
  $('#tabla-catalogo').addEventListener('click', (e) => {
    const editar = e.target.dataset.editar;
    const eliminar = e.target.dataset.eliminar;
    if (editar !== undefined) {
      const fila = (ESTADO.datos[ESTADO.catalogoActual] || [])
        .find((f) => String(f[ESTADO.catalogoInfo.pk]) === String(editar));
      if (fila) abrirFormCatalogo(fila);
    } else if (eliminar !== undefined) {
      eliminarCatalogo(eliminar);
    }
  });

  $('#selector-ventas').onchange = recargarVentas;
  $('#boton-nueva-venta').onclick = abrirFormVenta;
  $('#tabla-ventas').addEventListener('click', (e) => {
    const id = e.target.dataset.verVenta;
    if (id !== undefined) verVenta(id);
  });

  $('#selector-inventario').onchange = recargarInventario;
  $('#boton-guardar-inventario').onclick = guardarInventario;

  $$('[data-accion]').forEach((b) => {
    const acciones = {
      'recargar-panel': recargarPanel,
      'recargar-catalogo': cargarTablaCatalogo,
      'recargar-ventas': recargarVentas,
      'recargar-inventario': recargarInventario,
      'recargar-replicacion': recargarReplicacion,
      snapshot: accionSnapshot,
      sincronizar: accionSincronizar,
    };
    if (acciones[b.dataset.accion]) b.onclick = acciones[b.dataset.accion];
  });
}

async function iniciar() {
  try {
    const resp = await fetch('config.json');
    const cfg = await resp.json();
    ESTADO.nodos = cfg.nodos.map((n) => ({ ...n, url: `http://${n.host}:${n.puerto}` }));
    ESTADO.porNombre = Object.fromEntries(ESTADO.nodos.map((n) => [n.nodo, n]));
    ESTADO.matriz = ESTADO.nodos.find((n) => n.rol === 'matriz') || ESTADO.nodos[0];

    llenarSelectorNodos('#selector-ventas');
    llenarSelectorNodos('#selector-inventario');
    enlazarEventos();

    await cargarInfoCatalogos();
    await cargarTodosLosCatalogos();
    await recargarPanel();
  } catch (e) {
    toast('No se pudo inicializar la interfaz: ' + e.message, 'error');
  }
}

window.addEventListener('DOMContentLoaded', iniciar);
