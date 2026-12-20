(() => {
  if (window.planillaCorreccionesReady) return;
  window.planillaCorreccionesReady = true;
  let dragged = null;
  function notify(message) {
    const status = document.getElementById('planilla-correction-status');
    if (status) status.textContent = message;
  }
  function clearTargets() {
    document.querySelectorAll('.planilla-drop-target').forEach(cell => cell.classList.remove('planilla-drop-target'));
  }
  document.addEventListener('dragstart', event => {
    const mark = event.target.closest?.('[data-move-mark]');
    if (!mark) return;
    dragged = mark;
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', mark.textContent.trim());
    notify('Soltá en una casilla vacía de la misma persona. Vas a revisar el cambio antes de guardarlo.');
  });
  document.addEventListener('dragover', event => {
    const cell = event.target.closest?.('[data-mark-action]');
    clearTargets();
    if (!dragged || !cell || cell.closest('tr') !== dragged.closest('tr') || cell.dataset.markHour) return;
    event.preventDefault();
    cell.classList.add('planilla-drop-target');
  });
  document.addEventListener('drop', event => {
    if (!dragged) return;
    event.preventDefault();
    clearTargets();
    const mark = dragged;
    dragged = null;
    const cell = event.target.closest?.('[data-mark-action]');
    if (!cell || cell.closest('tr') !== mark.closest('tr')) {
      notify('Solo se pueden corregir fichadas de la misma persona.');
      return;
    }
    if (cell.dataset.markHour) {
      notify('La casilla ya tiene una fichada. Editala o eliminá el duplicado con un motivo; no se sobrescribe.');
      return;
    }
    const url = new URL(mark.dataset.editUrl, window.location.href);
    url.searchParams.set('accion_sugerida', cell.dataset.markAction);
    window.location.assign(url.href);
  });
  document.addEventListener('dragend', () => { dragged = null; clearTargets(); });
  // Keep a regular required field available without JavaScript.
  function enhanceDeletes() {
    document.querySelectorAll('.planilla-delete-reason').forEach(input => {
      input.type = 'hidden'; input.required = false;
    });
  }
  document.addEventListener('submit', event => {
    const form = event.target;
    const button = form.querySelector?.('[data-delete-mark]');
    if (!button) return;
    const reason = window.prompt(`Eliminar ${button.dataset.deleteMark}. Indicá el motivo de la corrección:`);
    if (!reason?.trim() || reason.trim().length > 1000) {
      event.preventDefault();
      notify('No se eliminó la fichada. Se requiere un motivo de hasta 1000 caracteres.');
      return;
    }
    form.elements.observaciones.value = reason.trim();
  });
  enhanceDeletes();
  document.addEventListener('htmx:afterSwap', enhanceDeletes);
})();
