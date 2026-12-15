(() => {
  const form = document.getElementById('cv-plan');
  if (!form) return;
  const branch = document.getElementById('cv-branch');
  const available = document.getElementById('cv-available');
  const rows = [...form.querySelectorAll('tr[data-branch]')];
  function update() {
    let assigned = 0;
    rows.forEach(row => {
      const visible = row.dataset.branch === branch.value;
      row.hidden = !visible;
      row.querySelectorAll('input').forEach(input => { input.disabled = !visible; });
      if (visible) assigned += Number(row.querySelector('.cv-qty').value || 0);
    });
    document.getElementById('cv-balance').textContent = `Asignados: ${assigned} · Sin asignar: ${Number(available.value || 0) - assigned}`;
  }
  form.addEventListener('input', update);
  branch.addEventListener('change', update);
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
