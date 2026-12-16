// Editor compartido para horarios del catálogo y de cada fila del planificador.
window.FichaYaHorarios = {
  create(host, {value = [], onChange = () => {}, locked = [], disabled = false} = {}) {
    let hours = [...value].sort();
    let readonly = disabled;
    const protectedHours = new Set(locked);
    const controls = document.createElement('div'); controls.className = 'td-time-controls';
    const input = document.createElement('input'); input.type = 'time'; input.step = '60'; input.setAttribute('aria-label', 'Horario de ejecución');
    const add = document.createElement('button'); add.type = 'button'; add.className = 'btn btn-secondary btn-sm'; add.textContent = 'Agregar horario';
    const list = document.createElement('div'); list.className = 'td-time-list'; list.setAttribute('aria-label', 'Horarios elegidos');
    const error = document.createElement('small'); error.setAttribute('role', 'alert');
    const helper = document.createElement('small'); helper.textContent = 'Sin horarios: una ejecución por día.';
    controls.append(input, add); host.append(controls, list, helper, error);
    function render() {
      list.replaceChildren(); error.textContent = '';
      input.disabled = readonly; add.disabled = readonly || hours.length >= 24;
      hours.forEach(hour => {
        const chip = document.createElement('span'); chip.className = 'td-time-chip';
        const text = document.createElement('span'); text.textContent = hour;
        const remove = document.createElement('button'); remove.type = 'button'; remove.className = 'btn btn-secondary btn-sm';
        remove.textContent = '×'; remove.setAttribute('aria-label', `Quitar horario ${hour}`);
        remove.disabled = readonly || protectedHours.has(hour);
        remove.addEventListener('click', () => { hours = hours.filter(item => item !== hour); render(); onChange([...hours]); });
        chip.append(text, remove); list.append(chip);
      });
      helper.hidden = hours.length > 0;
    }
    function append() {
      if (readonly) return;
      const hour = input.value;
      if (!/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(hour)) { error.textContent = 'Seleccioná una hora válida.'; return; }
      if (hours.includes(hour)) { error.textContent = 'Ese horario ya está agregado.'; return; }
      if (hours.length >= 24) { error.textContent = 'Máximo 24 horarios.'; return; }
      hours.push(hour); hours.sort(); input.value = ''; render(); onChange([...hours]);
    }
    add.addEventListener('click', append);
    input.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); append(); } });
    // Evita guardar una hora escrita pero aún no agregada.
    host.closest('form')?.addEventListener('submit', event => {
      if (host.isConnected && !readonly && input.value) { event.preventDefault(); error.textContent = 'Presioná Agregar horario o vaciá la hora antes de guardar.'; input.focus(); }
    }, true);
    render();
    return {
      get: () => [...hours],
      set(values, isReadonly = readonly) { hours = [...values].sort(); readonly = isReadonly; input.value = ''; render(); }
    };
  }
};
