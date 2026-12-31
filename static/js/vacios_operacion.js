(() => {
  function revealEdit() {
    if (location.hash === '#editar-asignacion') {
      const edit = document.getElementById('editar-asignacion');
      if (edit) edit.open = true;
    }
  }
  revealEdit();
  window.addEventListener('hashchange', revealEdit);
  document.querySelectorAll('[data-quantity-unit]').forEach(select => {
    let previous = select.value;
    select.addEventListener('change', () => {
      const input = select.form.querySelector('[data-quantity-value]');
      if (input.value !== '' && previous !== select.value) {
        input.value = Math.round(Number(input.value) * (select.value === 'cajones' ? 50 : 1 / 50) * 100) / 100;
      }
      input.step = select.value === 'cajones' ? '1' : '0.02';
      if (Number(input.min) > 0) input.min = input.step;
      input.max = select.value === 'cajones' ? '50000000' : '1000000';
      previous = select.value;
    });
  });
  const clock = document.getElementById('cv-clock');
  if (clock) {
    const started = performance.now();
    const format = seconds => {
      const value = Math.max(0, Math.floor(seconds));
      return [Math.floor(value / 3600), Math.floor(value / 60) % 60, value % 60]
        .map(v => String(v).padStart(2, '0')).join(':');
    };
    const tick = () => {
      const elapsed = (performance.now() - started) / 1000;
      for (const key of ['total', 'pause', 'effective']) {
        const running = key === 'total' || (key === 'pause' ? clock.dataset.state === 'pausada' : clock.dataset.state === 'en_curso');
        clock.querySelector(`[data-clock="${key}"]`).textContent = format(Number(clock.dataset[key]) + (running ? elapsed : 0));
      }
    };
    tick();
    window.setInterval(tick, 1000);
  }
  document.querySelectorAll('.cv-module form').forEach(form => {
    let sending = false;
    form.addEventListener('submit', event => {
      if (sending) { event.preventDefault(); return; }
      const files = [...(form.querySelector('input[type="file"]')?.files || [])];
      if (files.length > 5 || files.some(file => file.size > 5 * 1024 * 1024)) {
        event.preventDefault();
        window.alert('Se permiten hasta 5 fotos de 5 MiB cada una.');
        return;
      }
      sending = true;
      form.querySelectorAll('button[type="submit"], button:not([type])').forEach(button => { button.disabled = true; });
    });
  });
})();
