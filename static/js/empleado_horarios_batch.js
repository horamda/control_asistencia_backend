(() => {
  const form = document.getElementById('asignacion-grupal');
  if (!form) return;
  const rows = [...form.querySelectorAll('[data-empleado-row]')];
  const boxes = rows.map(row => row.querySelector('[name="empleado_ids"]'));
  const all = document.getElementById('seleccionar-visibles');
  const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  function update() {
    const count = boxes.filter(box => box.checked).length;
    document.getElementById('cantidad-seleccionada').textContent = `${count} personas seleccionadas`;
    const visible = rows.filter(row => !row.hidden).map(row => row.querySelector('input'));
    all.checked = visible.length > 0 && visible.every(box => box.checked);
    all.indeterminate = visible.some(box => box.checked) && !all.checked;
    all.disabled = !visible.length;
    form.querySelector('button[type="submit"]').disabled = count === 0;
  }
  boxes.forEach(box => box.addEventListener('change', update));
  all.addEventListener('change', () => {
    rows.filter(row => !row.hidden).forEach(row => { row.querySelector('input').checked = all.checked; });
    update();
  });
  document.getElementById('buscar-empleado').addEventListener('input', event => {
    const query = normalize(event.target.value.trim());
    rows.forEach(row => {
      const text = row.querySelector('[data-label="Empleado"]').textContent + ' ' + row.querySelector('[data-label="Empresa"]').textContent;
      row.hidden = !normalize(text).includes(query);
      row.style.display = row.hidden ? 'none' : '';
    });
    update();
  });
  update();
})();
