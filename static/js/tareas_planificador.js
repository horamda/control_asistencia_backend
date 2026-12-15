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
  function monthDays(day) {
    return [...Array(7).keys()].filter(i => {
      const d = new Date(dayDate(i) + 'T12:00:00');
      return d.getDate() === Math.min(day, new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate());
    });
  }
  function count() {
    const total = body.querySelectorAll('input[type=checkbox]:checked:not([data-cancelled="1"])').length;
    document.getElementById('td-count').textContent = `${body.children.length} filas · ${total} asignaciones marcadas`;
    document.getElementById('td-empty').hidden = body.children.length > 0;
    const current = new Map([...body.children].map(tr => [tr.dataset.key, tr.getValue()]));
    const cancelling = data.filas.some(original => (original.registros || []).some(record =>
      record.estado === 'pendiente' && !current.get(original.clave)?.dias.includes(record.dia)));
    document.getElementById('td-cancel-reason').hidden = !cancelling;
    document.getElementById('td-cancel-note').required = cancelling;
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
    const employeeCell = element('td', null); employeeCell.append(employee); tr.append(employeeCell);
    const taskCell = element('td', null); const frequency = element('small',''); taskCell.append(task,frequency); tr.append(taskCell);
    const location = element('input', null, {type:'text', maxlength:'200', placeholder:'Lugar', 'aria-label':'Lugar'}); location.value = row.lugar || '';
    const amount = element('input', null, {type:'number', min:'1', max:'1000000', placeholder:'Cantidad', 'aria-label':'Cantidad'}); amount.value = row.cantidad || '';
    const unit = element('small','');
    const scopeCell = element('td', null, {class:'td-row-fields'}); scopeCell.append(location,amount,unit); tr.append(scopeCell);
    const checks = [];
    for (let i = 0; i < 7; i++) {
      const cell = element('td', null);
      const check = element('input', null, {type:'checkbox', 'aria-label':`Asignar para ${dayDate(i)}`});
      check.checked = (row.dias || []).includes(i);
      const record = (row.registros || []).find(r => r.dia === i);
      const locked = record && !['pendiente','cancelada'].includes(record.estado);
      check.dataset.cancelled = record?.estado === 'cancelada' ? '1' : '0';
      check.dataset.locked = locked ? '1' : '0';
      if (locked) cell.classList.add('td-locked');
      cell.append(check);
      if (record) cell.append(element('a',`#${record.id} · ${record.estado === 'cancelada' ? 'Anulada' : record.estado}`,
        {href:`${data.detalle_base}/${record.id}?empresa_id=${data.empresa_id}`}));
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
      const monthDay = row.dia_mes || catalog?.dia_mes;
      frequency.textContent = catalog ? `${kind}${kind === 'mensual' ? ` · día ${monthDay}` : ''}` : '';
      const rowUnit = Object.hasOwn(row, 'unidad') ? row.unidad : catalog?.unidad;
      unit.textContent = rowUnit || '';
      amount.hidden = !rowUnit;
      if (!rowUnit) amount.value = '';
      checks.forEach((check,i) => {
        const notAllowed = kind === 'mensual' && !monthDays(monthDay).includes(i);
        check.disabled = check.dataset.locked === '1' || check.dataset.cancelled === '1' || (dayDate(i) < data.hoy && !check.checked) || notAllowed;
        if (notAllowed && check.dataset.locked !== '1') check.checked = false;
      });
      count();
    }
    task.addEventListener('change', () => {
      const catalog = tasks.get(task.value);
      checks.forEach((check,i) => { check.checked = catalog?.frecuencia === 'mensual' && monthDays(catalog.dia_mes).includes(i) && dayDate(i) >= data.hoy; });
      refresh();
    });
    tr.getValue = () => ({clave:tr.dataset.key, empleado_id:employee.value, catalogo_id:task.value,
      lugar:location.value, cantidad:amount.value, dias:checks.flatMap((check,i) => check.checked ? [i] : [])});
    body.append(tr); refresh();
  }
  data.filas.forEach(add);
  document.getElementById('td-add').addEventListener('click', () => { if (body.children.length < 200) add(); });
  form.addEventListener('submit', event => {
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
