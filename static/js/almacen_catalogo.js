// Catálogos de Almacén: listado y un solo formulario modal.
(() => {
  const dialog = document.getElementById('catalog-dialog');
  if (!dialog) return;
  const form = document.getElementById('catalog-form');
  const fields = document.getElementById('catalog-fields');
  const save = document.getElementById('catalog-save');
  const data = new Map(JSON.parse(document.getElementById('catalog-data').textContent).map(item => [String(item.id), item]));
  const buttons = [...document.querySelectorAll('[data-catalog-edit]')];
  const search = document.getElementById('catalog-search');
  const filter = document.getElementById('catalog-filter');
  const rows = [...document.querySelectorAll('[data-catalog-row]')];
  const hourHost = document.getElementById('catalog-hours');
  const hourEditor = hourHost ? window.FichaYaHorarios.create(hourHost, {
    onChange: values => { form.elements.horarios.value = JSON.stringify(values); }
  }) : null;
  const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase().trim();
  let opener;

  function frequency() {
    const container = document.getElementById('catalog-month-day');
    if (!container) return;
    const monthly = form.elements.frecuencia.value === 'mensual';
    container.hidden = !monthly;
    form.elements.dia_mes.disabled = !monthly;
    form.elements.dia_mes.required = monthly;
    const reference = document.getElementById('catalog-reference-date');
    const kind = form.elements.frecuencia.value;
    window.FichaYaAyuda?.(document.getElementById('catalog-frequency-help'), kind);
    const needsReference = ['quincenal', 'bimestral', 'trimestral', 'semestral', 'anual'].includes(kind);
    reference.hidden = !needsReference;
    form.elements.fecha_referencia.disabled = !needsReference;
    form.elements.fecha_referencia.required = needsReference;
    document.getElementById('catalog-reference-help').textContent = kind === 'quincenal'
      ? 'Cada 15 días desde esta fecha. Si cae domingo, pasa al lunes siguiente sin desplazar las próximas quincenas.'
      : 'Primera fecha del ciclo. Si el mes es más corto, se usa su último día.';
  }

  function open(button) {
    const item = button ? data.get(button.dataset.catalogEdit) : null;
    if (button && !item) return;
    opener = button || document.getElementById('catalog-create');
    form.reset();
    form.action = item ? button.dataset.action : form.dataset.createAction;
    form.querySelectorAll('[data-catalog-field]').forEach(field => {
      if (item && item[field.name] != null) field.value = String(item[field.name]);
    });
    const readonly = Boolean(item) && dialog.dataset.canEdit !== '1';
    if (hourEditor) {
      hourEditor.set(item?.horarios || [], readonly);
      form.elements.horarios.value = JSON.stringify(item?.horarios || []);
    }
    fields.disabled = readonly;
    save.hidden = readonly;
    save.disabled = false;
    save.textContent = item ? 'Guardar cambios' : 'Crear';
    document.getElementById('catalog-title').textContent = item
      ? (readonly ? dialog.dataset.viewTitle : dialog.dataset.editTitle)
      : dialog.dataset.createTitle;
    frequency();
    dialog.showModal();
    if (!readonly) form.elements.nombre.focus();
  }

  document.getElementById('catalog-create')?.addEventListener('click', () => open());
  buttons.forEach(button => button.addEventListener('click', () => open(button)));
  document.querySelectorAll('[data-catalog-close]').forEach(button => button.addEventListener('click', () => dialog.close()));
  dialog.addEventListener('close', () => opener?.focus());
  form.elements.frecuencia?.addEventListener('change', frequency);
  form.addEventListener('submit', event => {
    if (event.defaultPrevented) return;
    form.elements.nombre.value = form.elements.nombre.value.trim();
    if (!form.reportValidity()) { event.preventDefault(); return; }
    save.disabled = true;
    save.textContent = 'Guardando…';
  });
  window.addEventListener('pageshow', () => { save.disabled = false; save.textContent = 'Guardar'; });

  function update() {
    const query = normalize(search.value);
    let visible = 0;
    rows.forEach(row => {
      row.hidden = !normalize(row.dataset.name).includes(query) || Boolean(filter.value && row.dataset.active !== filter.value);
      if (!row.hidden) visible++;
    });
    document.getElementById('catalog-count').textContent = `${visible} de ${rows.length}`;
    document.getElementById('catalog-empty').hidden = visible !== 0;
  }
  search.addEventListener('input', update);
  filter.addEventListener('change', update);
  update();
  const selected = buttons.find(button => button.dataset.catalogEdit === dialog.dataset.selected);
  if (selected) open(selected);
  else if (dialog.dataset.new === '1') open();
})();
