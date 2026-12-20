(() => {
  const form = document.getElementById('td-planner');
  if (!form) return;
  const data = JSON.parse(document.getElementById('td-data').textContent);
  const body = document.getElementById('td-rows');
  const error = document.getElementById('td-error');
  const tasks = new Map(data.tareas.map(t => [String(t.id), t]));
  function element(tag, text, attrs = {}) {
    const el = document.createElement(tag);
    if (text !== null) el.textContent = text;
    Object.entries(attrs).forEach(([key, val]) => el.setAttribute(key, val));
    return el;
  }
  function dayDate(index) {
    const date = new Date(data.semana + 'T12:00:00');
    date.setDate(date.getDate() + index);
    return [date.getFullYear(), String(date.getMonth() + 1).padStart(2, '0'), String(date.getDate()).padStart(2, '0')].join('-');
  }
  function filterRows() {
    const query = document.getElementById('td-search').value.trim().toLocaleLowerCase();
    let visible = 0;
    [...body.children].forEach(tr => {
      const names = [...tr.querySelectorAll('select')].map(select => select.selectedOptions[0]?.textContent || '').join(' ');
      tr.hidden = !names.toLocaleLowerCase().includes(query);
      if (!tr.hidden) visible++;
    });
    document.getElementById('td-no-results').hidden = !body.children.length || visible > 0;
  }
  document.getElementById('td-search').addEventListener('input', filterRows);
  function count() {
    const current = new Map([...body.children].map(tr => [tr.dataset.key, tr.getValue()]));
    let total = 0;
    current.forEach((row,key) => {
      const original = data.filas.find(item => item.clave === key);
      const times = row.horarios.length ? row.horarios : [null];
      row.dias.forEach(day => times.forEach(hour => {
        if (!(original?.registros || []).some(record => record.dia === day && (record.hora_programada || null) === hour && record.estado === 'cancelada')) total++;
      }));
    });
    document.getElementById('td-count').textContent = `${body.children.length} asignaciones · ${total} ejecuciones`;
    document.getElementById('td-empty').hidden = body.children.length > 0;
    const cancelling = data.filas.some(original => (original.registros || []).some(record =>
      record.estado === 'pendiente' && (!current.get(original.clave)?.dias.includes(record.dia)
        || !(current.get(original.clave).horarios.length ? current.get(original.clave).horarios : [null]).includes(record.hora_programada || null))));
    document.getElementById('td-cancel-reason').hidden = !cancelling;
    document.getElementById('td-cancel-note').required = cancelling;
    filterRows();
  }
  function add(row = {}) {
    const tr = document.createElement('tr');
    tr.dataset.key = row.clave || crypto.randomUUID();
    const employee = element('select', null, {'aria-label':'Empleado', required:''});
    employee.append(element('option', 'Seleccionar empleado', {value:''}));
    data.empleados.forEach(e => employee.append(element('option', e.nombre, {value:e.id})));
    if (row.empleado_id && !data.empleados.some(e => e.id === row.empleado_id)) employee.append(element('option', `Empleado #${row.empleado_id} (no activo en esta sucursal)`, {value:row.empleado_id}));
    employee.value = row.empleado_id || '';
    const task = element('select', null, {'aria-label':'Tarea', required:''});
    task.append(element('option', 'Seleccionar tarea', {value:''}));
    data.tareas.filter(t => t.activo || t.id === row.catalogo_id).forEach(t => task.append(element('option', t.nombre, {value:t.id})));
    task.value = row.catalogo_id || '';
    if (row.id) { employee.disabled = true; task.disabled = true; }
    const employeeCell = element('td', null, {'data-label':'Empleado'}); employeeCell.append(employee); tr.append(employeeCell);
    const taskCell = element('td', null, {'data-label':'Tarea y horarios'}); const frequency = element('small',''); taskCell.append(task,frequency); tr.append(taskCell);
    const hoursDetails = element('details', null, {class:'td-hours-details'});
    const hoursSummary = element('summary', 'Horarios'); hoursDetails.append(hoursSummary);
    const hoursHost = element('div', null, {class:'td-hours-editor'}); hoursDetails.append(hoursHost); taskCell.append(hoursDetails);
    function showHours(values) { hoursSummary.textContent = (values.length ? values.join(' · ') : 'Sin horario fijo') + ' · Editar'; }
    showHours(row.horarios || []);
    const activeRecords = (row.registros || []).filter(record => !['pendiente','cancelada'].includes(record.estado));
    const hoursEditor = window.FichaYaHorarios.create(hoursHost, {
      value:row.horarios || [], onChange:values => { showHours(values); count(); },
      locked:activeRecords.map(record => record.hora_programada).filter(Boolean),
      disabled:activeRecords.some(record => !record.hora_programada)
    });
    const location = element('input', null, {type:'text', maxlength:'200', placeholder:'Lugar', 'aria-label':'Lugar'}); location.value = row.lugar || '';
    const amount = element('input', null, {type:'number', min:'1', max:'1000000', placeholder:'Cantidad', 'aria-label':'Cantidad'}); amount.value = row.cantidad || '';
    const unit = element('small','');
    const scopeCell = element('td', null, {class:'td-row-fields', 'data-label':'Lugar / cantidad'}); scopeCell.append(location,amount,unit); tr.append(scopeCell);
    const checks = [];
    for (let i = 0; i < 7; i++) {
      const cell = element('td', null);
      cell.dataset.day = ['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'][i];
      if (i === 6) cell.classList.add('td-sunday');
      const check = element('input', null, {type:'checkbox', 'aria-label':`Asignar para ${dayDate(i)}`});
      check.checked = (row.dias || []).includes(i);
      const records = (row.registros || []).filter(r => r.dia === i);
      const locked = records.some(record => !['pendiente','cancelada'].includes(record.estado));
      check.dataset.locked = locked ? '1' : '0';
      if (locked) cell.classList.add('td-locked');
      const dayLabel = element('label', null, {class:'td-day-toggle'});
      dayLabel.append(check, element('span', cell.dataset.day));
      cell.append(dayLabel);
      const recordList = element('details', null, {class:'td-day-records'});
      recordList.append(element('summary', `${records.length} registros`));
      if (records.length) cell.append(recordList);
      records.forEach(record => recordList.append(element('a',`${record.hora_programada || 'Sin horario'} · #${record.id} · ${record.estado === 'cancelada' ? 'Anulada' : record.estado}`,
        {href:`${data.detalle_base}/${record.id}?empresa_id=${data.empresa_id}`})));
      checks.push(check); tr.append(cell);
      check.addEventListener('change', () => {
        const kind = row.frecuencia || tasks.get(task.value)?.frecuencia;
        if (kind === 'semanal' && check.checked) {
          checks.forEach(other => { if (other !== check && other.dataset.locked !== '1') other.checked = false; });
        }
        count();
      });
    }
    const last = element('td', null); const remove = element('button','Quitar',{type:'button',class:'btn btn-secondary btn-sm'});
    remove.disabled = checks.some(c => c.dataset.locked === '1');
    remove.addEventListener('click', () => { tr.remove(); count(); }); last.append(remove); tr.append(last);
    function refresh() {
      const catalog = tasks.get(task.value);
      const kind = row.frecuencia || catalog?.frecuencia;
      const allowed = (row.id ? row.dias_habilitados : catalog?.dias_habilitados) || [];
      frequency.textContent = (row.id ? row.periodicidad_descripcion : catalog?.periodicidad_descripcion) || '';
      if (kind === 'diaria') frequency.textContent = 'Lunes a sábado · Repetición sin fecha de fin';
      if (catalog && !['diaria', 'semanal'].includes(kind) && !allowed.length) frequency.textContent += ' · No corresponde esta semana';
      if (kind) window.FichaYaAyuda(frequency, kind);
      const rowUnit = Object.hasOwn(row, 'unidad') ? row.unidad : catalog?.unidad;
      unit.textContent = rowUnit || '';
      amount.hidden = !rowUnit;
      if (!rowUnit) amount.value = '';
      checks.forEach((check,i) => {
        const notAllowed = !allowed.includes(i) && !(row.id && (row.dias || []).includes(i));
        check.disabled = check.dataset.locked === '1' || (dayDate(i) < data.hoy && !check.checked) || notAllowed;
        if (notAllowed && check.dataset.locked !== '1') check.checked = false;
      });
      count();
    }
    task.addEventListener('change', () => {
      const catalog = tasks.get(task.value);
      hoursEditor.set(catalog?.horarios || []);
      showHours(catalog?.horarios || []);
      checks.forEach((check,i) => { check.checked = catalog && catalog.frecuencia !== 'semanal'
        && (catalog.frecuencia !== 'diaria' || i < 6)
        && catalog.dias_habilitados.includes(i) && dayDate(i) >= data.hoy; });
      refresh();
    });
    tr.getValue = () => ({clave:tr.dataset.key, empleado_id:employee.value, catalogo_id:task.value,
      lugar:location.value, cantidad:amount.value, horarios:hoursEditor.get(), dias:checks.flatMap((check,i) => check.checked ? [i] : [])});
    // Previously saved empty daily rows become visible working-day assignments
    // when the operator next saves; never create past occurrences.
    if ((row.frecuencia || tasks.get(task.value)?.frecuencia) === 'diaria' && !(row.dias || []).length && !(row.registros || []).length) {
      checks.forEach((check,i) => { check.checked = i < 6 && dayDate(i) >= data.hoy; });
    }
    employee.addEventListener('change', filterRows);
    body.append(tr); refresh();
  }
  data.filas.forEach(add);
  document.getElementById('td-add').addEventListener('click', () => { if (body.children.length < 200) { document.getElementById('td-search').value = ''; add(); body.lastElementChild.scrollIntoView({behavior:'smooth', block:'center'}); body.lastElementChild.querySelector('select').focus({preventScroll:true}); } });
  form.addEventListener('invalid', () => { document.getElementById('td-search').value = ''; filterRows(); }, true);
  form.addEventListener('submit', event => {
    if (event.defaultPrevented) return;
    error.textContent = '';
    const rows = [...body.children].map(tr => tr.getValue());
    if (rows.some(row => !row.empleado_id || !row.catalogo_id)) {
      event.preventDefault(); error.textContent = 'Seleccioná empleado y tarea en cada fila.'; return;
    }
    document.getElementById('td-rows-json').value = JSON.stringify(rows);
    document.getElementById('td-save').disabled = true;
  });
  count();
})();
