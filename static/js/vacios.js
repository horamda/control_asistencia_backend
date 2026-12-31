(() => {
  const form = document.getElementById('cv-plan');
  if (!form) return;
  const branch = document.getElementById('cv-branch');
  const team = document.getElementById('cv-team');
  const rows = [...form.querySelectorAll('tr[data-branch]')];
  const available = [...form.querySelectorAll('[data-available]')];
  if (!available.length) return;
  const unit = document.getElementById('cv-load-unit');
  let previousUnit = unit.value;
  const rounded = n => Math.round(n * 100) / 100;
  unit.addEventListener('change', () => {
    const factor = unit.value === 'cajones' ? 50 : 1 / 50;
    [...available, ...form.querySelectorAll('.cv-qty')].forEach(input => {
      if (previousUnit !== unit.value) input.value = rounded(Number(input.value) * factor);
      input.step = unit.value === 'cajones' ? '1' : '0.02';
      input.max = unit.value === 'cajones' ? '50000000' : '1000000';
    });
    previousUnit = unit.value;
    form.querySelectorAll('[data-unit-label]').forEach(label => label.textContent = unit.value);
    update();
  });
  function update() {
    const assigned = Object.fromEntries(available.map(input => [input.dataset.available, 0]));
    let count = 0;
    rows.forEach(row => {
      const visible = row.dataset.branch === branch.value && (team.value === 'todos' || row.dataset.default === '1');
      row.hidden = !visible;
      row.querySelectorAll('input').forEach(input => { input.disabled = !visible; });
      let total = 0;
      row.querySelectorAll('.cv-qty').forEach(input => {
        const qty = Number(input.value || 0);
        if (visible) { assigned[input.dataset.kind] += qty; count += qty > 0 ? 1 : 0; total += qty; }
      });
      row.querySelector('[data-row-total]').textContent = rounded(total);
    });
    const budget = available.reduce((sum, input) => sum + Number(input.value || 0), 0);
    const summary = available.map(input => {
      const kind = input.dataset.available;
      assigned[kind] = rounded(assigned[kind]);
      const remaining = rounded(Number(input.value || 0) - assigned[kind]);
      input.setCustomValidity(remaining < 0 ? `La asignación de ${kind} supera los disponibles.` : '');
      const balance = form.querySelector(`[data-balance="${kind}"]`);
      balance.textContent = `${assigned[kind]} ${unit.value} asignados · ${remaining} sin asignar`;
      balance.classList.toggle('cv-status-rojo', remaining < 0);
      return `${kind}: ${assigned[kind]} asignados / ${remaining} sin asignar`;
    });
    if (budget === 0 || count === 0) available[0].setCustomValidity('Cargue cantidades disponibles y al menos una asignación.');
    const selectedCount = rows.filter(row => !row.hidden && row.querySelector('.cv-select').checked).length;
    document.getElementById('cv-balance').textContent = `${selectedCount} operarios seleccionados para repartir · ${count} asignaciones a crear`;
    form.dataset.summary = summary.join('\n') + `\n${count} asignaciones a crear`;
    document.getElementById('cv-empty-team').hidden = rows.some(row => !row.hidden);
  }
  form.addEventListener('input', update);
  branch.addEventListener('change', update);
  team.addEventListener('change', update);
  document.getElementById('cv-select-all').addEventListener('click', () => {
    rows.filter(row => !row.hidden).forEach(row => { row.querySelector('.cv-select').checked = true; }); update();
  });
  document.getElementById('cv-select-none').addEventListener('click', () => {
    rows.forEach(row => { row.querySelector('.cv-select').checked = false; }); update();
  });
  document.getElementById('cv-distribute').addEventListener('click', () => {
    const selected = rows.filter(row => !row.hidden && row.querySelector('.cv-select').checked);
    if (!selected.length || available.some(input => { const n = Number(input.value); const boxes = n * (unit.value === 'cajones' ? 1 : 50); return !Number.isFinite(n) || n < 0 || boxes > 50000000 || Math.abs(boxes - Math.round(boxes)) > 0.000001; })) {
      window.alert('Seleccione operarios e ingrese cantidades válidas disponibles por tipo.'); return;
    }
    const kindFilter = document.getElementById('cv-distribute-kind').value;
    const inputs = available.filter(input => kindFilter === 'todos' || input.dataset.available === kindFilter);
    const visible = rows.filter(row => !row.hidden);
    if (visible.some(row => [...row.querySelectorAll('.cv-qty')].some(input => !input.checkValidity()))) {
      window.alert('Corregí las cantidades antes de repartir.'); return;
    }
    const remaining = inputs.map(input => ({ input, total: rounded(Number(input.value) - visible.reduce((sum, row) =>
      sum + Number(row.querySelector(`[data-kind="${input.dataset.available}"]`).value), 0)) }));
    if (remaining.some(item => item.total < 0)) {
      window.alert('Hay más cantidad asignada que disponibles. Corregí las cantidades antes de repartir.'); return;
    }
    remaining.forEach(({ input, total }) => {
      const scale = unit.value === 'cajones' || Number.isInteger(total) ? 1 : 50;
      const count = Math.round(total * scale);
      selected.forEach((row, i) => {
        const field = row.querySelector(`[data-kind="${input.dataset.available}"]`);
        field.value = rounded(Number(field.value) + (Math.floor(count / selected.length) + (i < count % selected.length ? 1 : 0)) / scale);
      });
    });
    update();
  });
  form.addEventListener('submit', event => {
    const branchName = branch.selectedOptions[0]?.textContent || '';
    if (!window.confirm(`Crear asignaciones para ${branchName}, ${form.elements.fecha.value}:\n\n${form.dataset.summary}`)) {
      event.preventDefault(); return;
    }
    document.getElementById('cv-plan-submit').disabled = true;
  });
  update();
})();
