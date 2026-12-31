(() => {
  function revealEdit() {
    if (location.hash === '#editar-asignacion') {
      const edit = document.getElementById('editar-asignacion');
      if (edit) edit.open = true;
    }
  }
  revealEdit();
  window.addEventListener('hashchange', revealEdit);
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
