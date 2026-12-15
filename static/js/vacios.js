(() => {
  const form = document.getElementById('cv-plan');
  if (!form) return;
  const branch = document.getElementById('cv-branch');
  const available = document.getElementById('cv-available');
  const team = document.getElementById('cv-team');
  const rows = [...form.querySelectorAll('tr[data-branch]')];
  function update() {
    let assigned = 0;
    rows.forEach(row => {
      const visible = row.dataset.branch === branch.value && (team.value === 'todos' || row.dataset.default === '1');
      row.hidden = !visible;
      row.querySelectorAll('input').forEach(input => { input.disabled = !visible; });
      if (visible) assigned += Number(row.querySelector('.cv-qty').value || 0);
    });
    document.getElementById('cv-balance').textContent = `Asignados: ${assigned} · Sin asignar: ${Number(available.value || 0) - assigned}`;
    document.getElementById('cv-empty-team').hidden = rows.some(row => !row.hidden);
  }
  form.addEventListener('input', update);
  branch.addEventListener('change', update);
  team.addEventListener('change', update);
  document.getElementById('cv-distribute').addEventListener('click', () => {
    const selected = rows.filter(row => !row.hidden && row.querySelector('.cv-select').checked);
    const total = Number(available.value);
    if (!selected.length || !Number.isInteger(total) || total < selected.length) {
      window.alert('Seleccione operarios y al menos un pallet disponible por persona.'); return;
    }
    rows.filter(row => !row.hidden).forEach(row => { row.querySelector('.cv-qty').value = 0; });
    selected.forEach((row, i) => { row.querySelector('.cv-qty').value = Math.floor(total / selected.length) + (i < total % selected.length ? 1 : 0); });
    update();
  });
  update();
})();
