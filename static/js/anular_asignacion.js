(() => {
  const dialog = document.getElementById('assignment-cancel-dialog');
  const opener = document.getElementById('assignment-cancel-open');
  if (!dialog || !opener) return;
  opener.addEventListener('click', () => dialog.showModal());
  dialog.querySelectorAll('[data-cancel-close]').forEach(button => button.addEventListener('click', () => dialog.close()));
  dialog.addEventListener('close', () => opener.focus());
  dialog.querySelector('form').addEventListener('submit', event => {
    const reason = event.target.elements.motivo;
    reason.value = reason.value.trim();
    if (!event.target.reportValidity()) event.preventDefault();
  });
})();
