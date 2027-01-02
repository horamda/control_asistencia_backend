(() => {
  const root = document.getElementById('asistencia-vivo');
  if (!root) return;
  const form = document.getElementById('av-filters');
  const status = document.getElementById('av-status');
  const content = document.getElementById('av-content');
  const sectorOptions = document.getElementById('av-sector-options');
  const allSectors = document.getElementById('av-all-sectors');
  const sectorChecks = () => [...sectorOptions.querySelectorAll('input[name="sector_id"]')];
  function sectorSummary() {
    const checked = sectorChecks().filter(input => input.checked);
    allSectors.checked = !checked.length;
    document.getElementById('av-sector-summary').textContent = checked.length
      ? checked.map(input => input.parentElement.textContent.trim()).join(', ')
      : 'Todos los sectores';
  }
  function sectorEntries(entries) {
    const current = new Map(sectorChecks().map(input => [input.value, input]));
    const available = new Set(entries.map(([id]) => String(id)));
    for (const [id, input] of current) {
      if (!available.has(id) && !input.checked) input.parentElement.remove();
    }
    for (const [id, name] of entries) {
      const existing = current.get(String(id));
      if (existing) { existing.parentElement.querySelector('span').textContent = name; continue; }
      const label = document.createElement('label'); label.className = 'av-sector-option';
      const input = document.createElement('input'); input.type = 'checkbox'; input.name = 'sector_id'; input.value = id;
      const text = document.createElement('span'); text.textContent = name;
      label.append(input, text); sectorOptions.append(label);
    }
    sectorSummary();
  }
  let controller, timer, sequence = 0, lastUpdate = '', unauthorized = false;
  function options(select, entries) {
    const selected = select.value;
    const selectedLabel = select.selectedOptions[0]?.textContent;
    const first = select.options[0].cloneNode(true);
    select.replaceChildren(first);
    for (const [id, label] of entries) select.add(new Option(label, id));
    if (selected && ![...select.options].some(option => option.value === selected)) select.add(new Option(selectedLabel, selected));
    if ([...select.options].some(option => option.value === selected)) select.value = selected;
  }
  async function refresh() {
    clearTimeout(timer);
    if (document.hidden || unauthorized) return;
    controller?.abort();
    controller = new AbortController();
    const requestController = controller;
    const current = ++sequence;
    const timeout = setTimeout(() => requestController.abort(), 15000);
    const params = new URLSearchParams(new FormData(form));
    status.textContent = 'Consultando ingresos…';
    try {
      const response = await fetch(`${root.dataset.url}?${params}`, {signal:requestController.signal, cache:'no-store', credentials:'same-origin', headers:{Accept:'application/json'}});
      if (response.redirected || response.status === 401 || response.status === 403) {
        if (current !== sequence) return;
        content.replaceChildren();
        unauthorized = true;
        status.textContent = 'La sesión venció o cambió el permiso. Volvé a iniciar sesión.';
        status.classList.add('is-error');
        return;
      }
      if (!response.ok) throw new Error('refresh');
      const data = await response.json();
      if (current !== sequence) return;
      const expanded = content.querySelector('details')?.open ?? true;
      content.innerHTML = data.html;
      if (content.querySelector('details')) content.querySelector('details').open = expanded;
      options(form.elements.sucursal_id, data.sucursales);
      sectorEntries(data.sectores);
      lastUpdate = data.actualizado;
      status.textContent = `En vivo · Actualiza cada 5 segundos · Última consulta: ${lastUpdate}`;
      status.classList.remove('is-error');
      history.replaceState(null, '', `${location.pathname}?${params}`);
    } catch (error) {
      if (current !== sequence) return;
      status.textContent = `No se pudo actualizar. ${lastUpdate ? 'Últimos datos: '+lastUpdate+'. ' : ''}Reintentando…`;
      status.classList.add('is-error');
    } finally {
      clearTimeout(timeout);
      if (current === sequence && !document.hidden && !unauthorized) timer = setTimeout(refresh, 5000);
    }
  }
  form.addEventListener('submit', event => { event.preventDefault(); refresh(); });
  form.addEventListener('change', event => {
    content.replaceChildren();
    lastUpdate = '';
    if (event.target.name === 'empresa_id') form.elements.sucursal_id.value = '';
    if (['empresa_id','sucursal_id'].includes(event.target.name) || event.target === allSectors) sectorChecks().forEach(input => { input.checked = false; });
    sectorSummary();
    refresh();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { clearTimeout(timer); controller?.abort(); } else refresh();
  });
  window.addEventListener('online', refresh);
  sectorSummary();
  refresh();
})();
