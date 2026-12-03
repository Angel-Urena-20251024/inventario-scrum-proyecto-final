const $ = id => document.getElementById(id);
const money = new Intl.NumberFormat('es-DO', {style: 'currency', currency: 'DOP'});
let editing = null;
let pendingDelete = null;
let loadSequence = 0;
let lowOnly = false;
let movementProduct = null;
function notice(message, error = false) {
  $('notice').textContent = message;
  $('notice').classList.toggle('error', error);
}
async function api(url, method = 'GET', data) {
  const response = await fetch(url, {method,
    headers: data ? {'Content-Type': 'application/json'} : {},
    body: data ? JSON.stringify(data) : undefined});
  const result = await response.json();
  if (response.status === 401) window.location.assign('/login');
  if (!response.ok) throw new Error(result.error || 'No se pudo completar la operación.');
  return result;
}
function reset() {
  editing = null;
  $('product-form').reset();
  $('form-title').textContent = 'Nuevo producto';
  $('save').textContent = 'Guardar producto';
  $('cancel').hidden = true;
}
async function load() {
  const sequence = ++loadSequence;
  try {
    const q = $('query').value.trim();
    const params = new URLSearchParams({q, category: $('category-filter').value, low: lowOnly ? '1' : '0'});
    const products = await api('/api/inventory?' + params);
    if (sequence !== loadSequence) return;
    $('rows').replaceChildren();
    for (const product of products) {
      const tr = document.createElement('tr');
      tr.dataset.id = product.id;
      for (const [index, text] of [product.name, product.category, money.format(product.price), product.stock + (product.low_stock ? ' · Reponer' : '')].entries()) {
        const td = document.createElement('td');
        if (index === 0) td.className = 'product-name';
        td.textContent = text;
        tr.append(td);
      }
      const actions = document.createElement('td');
      const edit = document.createElement('button');
      edit.textContent = 'Editar'; edit.className = 'secondary edit';
      edit.addEventListener('click', () => {
        editing = product.id;
        $('name').value = product.name; $('price').value = product.price; $('stock').value = product.stock;
        $('category').value = product.category; $('min-stock').value = product.min_stock;
        $('form-title').textContent = 'Editar producto'; $('save').textContent = 'Guardar cambios';
        $('cancel').hidden = false; notice('Editando «' + product.name + '».'); $('name').focus();
      });
      const remove = document.createElement('button');
      remove.textContent = 'Eliminar'; remove.className = 'danger remove';
      remove.addEventListener('click', () => {
        pendingDelete = product;
        $('delete-name').textContent = product.name;
        $('delete-dialog').showModal();
      });
      const movement = document.createElement('button');
      movement.textContent = 'Movimiento'; movement.className = 'secondary movement';
      movement.addEventListener('click', () => {
        movementProduct = product.id; $('movement-name').textContent = product.name;
        $('movement-form').reset(); $('movement-notice').textContent = '';
        $('movement-dialog').showModal();
      });
      actions.append(edit, movement, remove); tr.append(actions); $('rows').append(tr);
    }
    $('count').textContent = products.length === 1 ? '1 producto' : products.length + ' productos';
    if (!products.length) {
      const tr = document.createElement('tr'), td = document.createElement('td');
      td.colSpan = 5; td.className = 'empty';
      td.textContent = lowOnly ? 'No hay productos con existencias bajas.' : (q || $('category-filter').value) ? 'No hay productos que coincidan.' : 'Todavía no hay productos. Registra el primero.';
      tr.append(td); $('rows').append(tr);
    }
  } catch (error) { notice(error.message, true); }
}
$('product-form').addEventListener('submit', async event => {
  event.preventDefault();
  const name = $('name').value.trim(), price = $('price').value, stock = $('stock').value;
  if (!name || name.length > 100) { notice('El nombre debe tener entre 1 y 100 caracteres.', true); return; }
  if (!price || !Number.isFinite(Number(price)) || Number(price) < 0 || Number(price) > 9999999 || !/^\d+(\.\d{1,2})?$/.test(price)) {
    notice('El precio debe estar entre 0 y 9999999 y tener como máximo dos decimales.', true); return;
  }
  if (!stock || !Number.isInteger(Number(stock)) || Number(stock) < 0 || Number(stock) > 1000000) {
    notice('Las existencias deben ser un entero entre 0 y 1000000.', true); return;
  }
  const minimum = $('min-stock').value;
  if (!minimum.trim() || !Number.isInteger(Number(minimum)) || Number(minimum) < 0 || Number(minimum) > 1000000) { notice('El mínimo debe ser un entero entre 0 y 1000000.', true); return; }
  const wasEditing = editing !== null;
  $('save').disabled = true;
  try {
    await api(wasEditing ? '/api/products/' + editing : '/api/products', wasEditing ? 'PUT' : 'POST', {name, price, stock: Number(stock), category: $('category').value, min_stock: Number($('min-stock').value)});
    reset(); await load(); await loadHistory(); notice(wasEditing ? 'Producto actualizado correctamente.' : 'Producto guardado correctamente.');
  } catch (error) { notice(error.message, true); }
  finally { $('save').disabled = false; }
});
$('cancel').addEventListener('click', () => { reset(); notice('Edición cancelada.'); });
$('search').addEventListener('submit', event => { event.preventDefault(); notice(''); load(); });
$('all').addEventListener('click', () => { $('query').value = ''; $('category-filter').value = ''; lowOnly = false; $('low-stock').setAttribute('aria-pressed', 'false'); notice(''); load(); });
$('delete-cancel').addEventListener('click', () => { $('delete-dialog').close(); pendingDelete = null; notice('Eliminación cancelada. El producto se conserva.'); });
$('delete-dialog').addEventListener('cancel', () => { pendingDelete = null; notice('Eliminación cancelada. El producto se conserva.'); });
$('delete-confirm').addEventListener('click', async () => {
  if (!pendingDelete) return;
  const id = pendingDelete.id;
  $('delete-confirm').disabled = true;
  try {
    await api('/api/products/' + id, 'DELETE');
    if (editing === id) reset();
    $('delete-dialog').close(); pendingDelete = null; await load(); await loadHistory(); notice('Producto eliminado correctamente.');
  } catch (error) { $('delete-dialog').close(); pendingDelete = null; notice(error.message, true); }
  finally { $('delete-confirm').disabled = false; }
});
$('logout').addEventListener('click', async () => {
  try { await api('/api/logout', 'POST'); window.location.assign('/login'); }
  catch (error) { notice(error.message, true); }
});
$('category-filter').addEventListener('change', () => load());
$('low-stock').addEventListener('click', () => { lowOnly = !lowOnly; $('low-stock').setAttribute('aria-pressed', String(lowOnly)); load(); });
$('movement-cancel').addEventListener('click', () => $('movement-dialog').close());
$('movement-form').addEventListener('submit', async event => {
  event.preventDefault(); $('movement-save').disabled = true;
  try {
    const raw = $('delta').value;
    if (!raw.trim() || !Number.isInteger(Number(raw))) throw new Error('Introduce una cantidad entera.');
    await api('/api/movements', 'POST', {product_id: movementProduct, delta: Number(raw), reason: $('reason').value});
    $('movement-dialog').close(); await load(); await loadHistory(); notice('Movimiento registrado correctamente.');
  } catch(error) { $('movement-notice').textContent = error.message; }
  finally { $('movement-save').disabled = false; }
});
$('export').addEventListener('click', async () => {
  try {
    const result = await api('/api/export');
    $('export-preview').textContent = result.csv; $('export-result').hidden = false; $('export-result').open = true;
    const url = URL.createObjectURL(new Blob(['\uFEFF' + result.csv], {type:'text/csv;charset=utf-8'}));
    const link = document.createElement('a'); link.href = url; link.download = 'inventario.csv'; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 3000); notice('Exportación generada: ' + result.count + ' productos.');
  } catch(error) { $('export-result').hidden = true; $('export-preview').textContent = ''; notice(error.message, true); }
});
async function loadHistory() {
  try {
    const rows = await api('/api/movements'); $('history').replaceChildren();
    if (!rows.length) { $('history').textContent = 'Sin movimientos registrados.'; return; }
    const list = document.createElement('ol');
    for (const row of rows) { const item = document.createElement('li'); item.textContent = row.created_at + ' — ' + row.name + ': ' + (row.delta > 0 ? '+' : '') + row.delta + ' — ' + row.reason; list.append(item); }
    $('history').append(list);
  } catch(error) { notice(error.message, true); }
}
load(); loadHistory();
