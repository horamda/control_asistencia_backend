(() => {
  if (window.planillaFilaReady) return;
  window.planillaFilaReady = true;
  let state = null;
  function el(tag, text, attrs = {}) {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
    return node;
  }
  function empty(pair) { return !pair.ingreso?.hora && !pair.egreso?.hora; }
  const dialog = el('dialog', null, {class:'attendance-row-editor', 'aria-labelledby':'attendance-row-title'});
  const title = el('h2', '', {id:'attendance-row-title'});
  const help = el('p', 'Arrastrá «Mover tramo» a un tramo vacío. Completá el hueco y ajustá las horas necesarias. También podés mover una sola marca o usar «Mover a». Nada se guarda hasta confirmar.');
  const grid = el('div', null, {class:'attendance-row-grid'});
  const notice = el('p', '', {role:'status', 'aria-live':'polite'});
  const reason = el('textarea', null, {maxlength:'1000', placeholder:'Motivo de las correcciones', 'aria-label':'Motivo de las correcciones', required:''});
  const add = el('button', '+ Agregar tramo', {type:'button', class:'btn btn-secondary'});
  const save = el('button', 'Guardar correcciones', {type:'button', class:'btn'});
  const cancel = el('button', 'Cancelar', {type:'button', class:'btn btn-secondary'});
  const actions = el('div', null, {class:'actions'}); actions.append(add, save, cancel);
  dialog.append(title, help, grid, notice, reason, actions); document.body.append(dialog);
  const dirty = () => {
    state.dirty = true;
    const records = state.pairs.flatMap(pair => [pair.ingreso, pair.egreso]).filter(item => item?.hora);
    const ids = new Set(records.map(item => item.id));
    const removed = [...state.originalIds].filter(id => !ids.has(id)).length;
    notice.textContent = `Borrador sin guardar · ${records.filter(item => item.id == null).length} fichadas nuevas · ${removed} para eliminar. Revisá las horas antes de guardar.`;
  };
  function close() {
    if (state?.busy) return;
    if (state?.dirty && !window.confirm('¿Descartar las correcciones sin guardar?')) return;
    state = null; dialog.close();
  }
  cancel.addEventListener('click', close);
  dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });
  window.addEventListener('beforeunload', event => {
    if (state?.dirty) { event.preventDefault(); event.returnValue = ''; }
  });
  function move(source, target, side = null, targetSide = null) {
    if (state.busy || source === target && (!side || side === targetSide)) return;
    if (side) {
      if (state.pairs[target][targetSide]?.hora) { notice.textContent = 'La casilla está ocupada; no se sobrescribe.'; return; }
      state.pairs[target][targetSide] = state.pairs[source][side]; state.pairs[source][side] = null;
    } else {
      if (!empty(state.pairs[target])) { notice.textContent = 'El tramo de destino debe estar vacío.'; return; }
      state.pairs[target] = state.pairs[source]; state.pairs[source] = {};
    }
    dirty(); render();
  }
  function render() {
    grid.replaceChildren();
    state.pairs.forEach((pair, index) => {
      const card = el('section', null, {class:'attendance-row-pair', 'data-index':index});
      const handle = el('button', `↔ Mover tramo ${index + 1}`, {type:'button', draggable:empty(pair) ? 'false' : 'true', class:'attendance-row-handle'});
      handle.disabled = empty(pair);
      handle.addEventListener('dragstart', event => {
        state.drag = {source:index}; event.dataTransfer.effectAllowed = 'move';
        event.dataTransfer.setData('text/plain', `Tramo ${index + 1}`);
      });
      card.append(handle);
      ['ingreso','egreso'].forEach(side => {
        const box = el('div', null, {'data-side':side});
        const label = el('label', `${side === 'ingreso' ? 'Ingreso' : 'Egreso'} ${index + 1}`);
        const input = el('input', null, {type:'time', 'aria-label':label.textContent});
        input.value = pair[side]?.hora || '';
        input.addEventListener('input', () => {
          pair[side] = {id:pair[side]?.id ?? null, hora:input.value};
          handle.disabled = empty(pair); handle.draggable = !empty(pair); dirty();
        });
        const markHandle = el('button', '↔', {type:'button', draggable:'true', title:'Arrastrar solo esta marca', 'aria-label':`Mover ${label.textContent}`});
        markHandle.addEventListener('dragstart', event => {
          if (!pair[side]?.hora) { event.preventDefault(); return; }
          state.drag = {source:index, side}; event.dataTransfer.setData('text/plain', pair[side].hora);
        });
        label.append(input); box.append(label, markHandle); card.append(box);
      });
      const select = el('select', null, {'aria-label':`Mover tramo ${index + 1} a`});
      select.append(el('option','Mover a…',{value:''}));
      state.pairs.forEach((destination, target) => {
        if (target !== index && empty(destination)) select.append(el('option',`Tramo ${target + 1}`,{value:target}));
      });
      select.addEventListener('change', () => { if (select.value !== '' && !empty(pair)) move(index, Number(select.value)); });
      const clear = el('button','Vaciar tramo',{type:'button',class:'btn btn-secondary btn-sm'});
      clear.addEventListener('click', () => { state.pairs[index] = {}; dirty(); render(); });
      card.append(select, clear);
      card.addEventListener('dragover', event => {
        if (!state.drag) return;
        event.preventDefault(); card.classList.add('is-drop-target');
      });
      card.addEventListener('dragleave', () => card.classList.remove('is-drop-target'));
      card.addEventListener('drop', event => {
        event.preventDefault(); card.classList.remove('is-drop-target');
        if (!state.drag) return;
        const {source, side} = state.drag; state.drag = null;
        const targetSide = event.target.closest('[data-side]')?.dataset.side;
        if (side && !targetSide) { notice.textContent = 'Soltá la marca sobre Ingreso o Egreso.'; return; }
        move(source, index, side, targetSide);
      });
      grid.append(card);
    });
  }
  grid.addEventListener('dragend', () => {
    if (state) state.drag = null;
    grid.querySelectorAll('.is-drop-target').forEach(card => card.classList.remove('is-drop-target'));
  });
  add.addEventListener('click', () => {
    if (state.pairs.length >= 24) { notice.textContent = 'Máximo 24 tramos.'; return; }
    state.pairs.push({}); render();
  });
  reason.addEventListener('input', () => { if (state) dirty(); });
  save.addEventListener('click', async () => {
    if (!state || state.busy) return;
    if (!reason.value.trim()) { notice.textContent = 'Indicá el motivo de las correcciones.'; reason.focus(); return; }
    const pairs = state.pairs.map(pair => Object.fromEntries(['ingreso','egreso'].map(side => [side, pair[side]?.hora ? pair[side] : null])));
    while (pairs.length && empty(pairs[pairs.length - 1])) pairs.pop();
    if (!pairs.length || pairs.some((pair, index) => !pair.ingreso || !pair.egreso && index < pairs.length - 1)) {
      notice.textContent = 'Completá los huecos intermedios. Solo el último tramo puede quedar con entrada sin salida.'; return;
    }
    state.busy = true;
    dialog.querySelectorAll('button,input,select,textarea').forEach(node => node.disabled = true);
    try {
      const response = await fetch(state.url, {method:'POST', headers:{'Content-Type':'application/json',
        'X-CSRFToken':document.getElementById('planilla-row-csrf').value},
        body:JSON.stringify({pares:pairs, version:state.version, motivo:reason.value.trim()})});
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.error || 'No se pudo guardar la fila.');
      state.dirty = false; window.location.reload();
    } catch (error) {
      notice.textContent = error instanceof SyntaxError || error.message === 'Failed to fetch'
        ? 'No se confirmó el guardado. El borrador se conserva; verificá la conexión y la sesión.' : error.message;
      state.busy = false;
      dialog.querySelectorAll('button,input,select,textarea').forEach(node => node.disabled = false);
    }
  });
  document.addEventListener('click', async event => {
    const button = event.target.closest('[data-edit-attendance-row]');
    if (!button || state) return;
    button.disabled = true;
    try {
      const response = await fetch(button.dataset.url, {headers:{Accept:'application/json'}});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'No se pudo abrir la fila.');
      state = {url:button.dataset.url, version:result.version, pairs:[...result.pares, {}], dirty:false, busy:false,
        originalIds:new Set(result.pares.flatMap(pair => [pair.ingreso, pair.egreso]).filter(Boolean).map(item => item.id))};
      title.textContent = `${button.dataset.person} · ${result.fecha}`;
      reason.value = ''; notice.textContent = 'Borrador local. Arrastrá el tramo 2 al 3 para dejar un hueco intermedio.';
      render(); dialog.showModal();
    } catch (error) {
      state = null;
      const status = document.getElementById('planilla-correction-status');
      if (status) status.textContent = error instanceof SyntaxError ? 'No se pudo abrir la fila. Revisá la sesión y recargá la planilla.' : error.message;
    } finally { button.disabled = false; }
  });
})();
