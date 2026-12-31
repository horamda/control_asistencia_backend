(() => {
  const search = document.getElementById('cv-type-search');
  const state = document.getElementById('cv-type-state');
  if (!search || !state) return;
  const cards = [...document.querySelectorAll('[data-type-card]')];
  const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase();
  const update = () => {
    const term = normalize(search.value.trim());
    let count = 0;
    for (const card of cards) {
      card.hidden = !normalize(card.dataset.name).includes(term) || (state.value !== '' && state.value !== card.dataset.active);
      if (!card.hidden) count++;
    }
    document.getElementById('cv-type-count').textContent = count ? `${count} tipos encontrados` : 'No hay tipos con esos filtros.';
  };
  search.addEventListener('input', update);
  state.addEventListener('change', update);
  update();
})();
