(() => {
  const form = document.getElementById('cv-plan');
  if (!form) return;
  const branch = document.getElementById('cv-branch');
  const team = document.getElementById('cv-team');
  const rows = [...form.querySelectorAll('tr[data-branch]')];
  const available = [...form.querySelectorAll('[data-available]')];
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
      row.querySelector('[data-row-total]').textContent = total;
    });
    const budget = available.reduce((sum, input) => sum + Number(input.value || 0), 0);
    const summary = available.map(input => {
      const kind = input.dataset.available;
      const remaining = Number(input.value || 0) - assigned[kind];
      input.setCustomValidity(remaining < 0 ? `La asignación de ${kind} supera los disponibles.` : '');
      return `${kind}: ${assigned[kind]} asignados / ${remaining} sin asignar`;
    });
    if (budget === 0 || count === 0) available[0].setCustomValidity('Cargue pallets disponibles y al menos una asignación.');
    document.getElementById('cv-balance').textContent = `${summary.join(' · ')} · ${count} asignaciones`;
    document.getElementById('cv-empty-team').hidden = rows.some(row => !row.hidden);
  }
  form.addEventListener('input', update);
  branch.addEventListener('change', update);
  team.addEventListener('change', update);
  document.getElementById('cv-distribute').addEventListener('click', () => {
    const selected = rows.filter(row => !row.hidden && row.querySelector('.cv-select').checked);
    if (!selected.length || available.some(input => !Number.isInteger(Number(input.value)) || Number(input.value) < 0)) {
      window.alert('Seleccione operarios e ingrese cantidades enteras disponibles por tipo.'); return;
    }
    rows.filter(row => !row.hidden).forEach(row => row.querySelectorAll('.cv-qty').forEach(input => { input.value = 0; }));
    available.forEach(input => {
      const total = Number(input.value);
      selected.forEach((row, i) => {
        row.querySelector(`[data-kind="${input.dataset.available}"]`).value = Math.floor(total / selected.length) + (i < total % selected.length ? 1 : 0);
      });
    });
    update();
  });
  update();
})();
