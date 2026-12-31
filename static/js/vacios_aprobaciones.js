(() => {
  const form = document.getElementById('cv-approve-form');
  if (!form) return;
  const boxes = [...form.querySelectorAll('input[name="asignaciones"]')];
  const button = document.getElementById('cv-approve-submit');
  const summary = document.getElementById('cv-approve-summary');
  function update() {
    const selected = boxes.filter(box => box.checked);
    const pallets = (form.dataset.unit === 'cajones' ? 50 : 1) * selected.reduce((sum, box) => sum + Number(box.dataset.pallets), 0);
    summary.textContent = `${selected.length} asignaciones · ${pallets.toLocaleString('es-AR', { maximumFractionDigits: 2 })} ${form.dataset.unit || 'pallets'} realizados`;
    button.disabled = selected.length === 0 || selected.length > 100;
    if (selected.length > 100) summary.textContent += ' · Seleccioná como máximo 100';
  }
  form.addEventListener('change', update);
  document.getElementById('cv-approve-all').addEventListener('click', () => {
    boxes.forEach((box, index) => { box.checked = index < 100; }); update();
  });
  document.getElementById('cv-approve-none').addEventListener('click', () => {
    boxes.forEach(box => { box.checked = false; }); update();
  });
  form.addEventListener('submit', event => {
    const count = boxes.filter(box => box.checked).length;
    if (!count || count > 100 || !window.confirm(`¿Aprobar producción y tiempos de ${count} asignaciones?\n${summary.textContent}`)) {
      event.preventDefault(); return;
    }
    button.disabled = true;
  });
  update();
})();
