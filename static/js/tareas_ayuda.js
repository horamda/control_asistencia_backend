(() => {
  const cycle = (months, example) =>
    `Se repite cada ${months} meses desde la fecha de referencia. ${example} Si el día no existe, se usa el último del mes.`;
  const help = {
    diaria: 'Se realiza de lunes a sábado, sin domingos, y se repite sin fecha de fin. Cada horario genera una ejecución. Los cambios de días son excepciones de esa semana.',
    semanal: 'Marcá un solo día por fila. Para hacerla todos los lunes a las 08:00, marcá el lunes y agregá ese horario.',
    quincenal: 'Se realiza cada 15 días desde la fecha de referencia. Por ejemplo, el 1 y el 16 de abril de 2027. Si cae domingo, pasa al lunes sin mover las fechas siguientes.',
    mensual: 'Elegí un día del 1 al 31. Por ejemplo, el 15 de cada mes. Si elegís el 31, en abril se realiza el 30 y en febrero el 28 o 29.',
    bimestral: cycle(2, 'Por ejemplo, el 10 de enero, marzo y mayo.'),
    trimestral: cycle(3, 'Por ejemplo, el 10 de enero, abril, julio y octubre.'),
    semestral: cycle(6, 'Por ejemplo, el 10 de enero y el 10 de julio.'),
    anual: 'Se realiza cada año en la fecha de referencia. Por ejemplo, cada 10 de enero. El 29 de febrero pasa al 28 en años no bisiestos.',
  };
  let id = 0;
  window.FichaYaAyuda = (host, kind) => {
    if (!host || !help[kind]) return;
    host.querySelector('.td-help')?.remove();
    const wrap = document.createElement('span');
    wrap.className = 'td-help';
    const button = document.createElement('span');
    button.tabIndex = 0;
    button.setAttribute('role', 'button');
    button.textContent = '?';
    button.setAttribute('aria-label', 'Ayuda sobre frecuencia ' + kind);
    const tip = document.createElement('span');
    tip.id = 'td-help-' + ++id;
    tip.setAttribute('role', 'tooltip');
    tip.setAttribute('popover', 'manual');
    tip.textContent = help[kind] + (kind === 'diaria' ? '' : ' Para continuar en semanas futuras, activá la repetición automática del plan completo de la sucursal. Las semanas ya guardadas se conservan.');
    button.setAttribute('aria-describedby', tip.id);
    wrap.append(button, tip);
    host.append(wrap);
    let pinned = false;
    const hide = () => {
      pinned = false;
      if (tip.matches(':popover-open')) tip.hidePopover();
      tip.hidden = true;
    };
    hide();
    const show = () => {
      tip.hidden = false;
      // Top layer avoids clipping inside tables and modal dialogs. Fixed
      // positioning keeps the help from resizing its row and retriggering hover.
      if (tip.showPopover && !tip.matches(':popover-open')) tip.showPopover();
      const anchor = button.getBoundingClientRect();
      const box = tip.getBoundingClientRect();
      tip.style.left = Math.max(8, Math.min(anchor.left, window.innerWidth - box.width - 8)) + 'px';
      const below = anchor.bottom + 8;
      tip.style.top = Math.max(8, below + box.height <= window.innerHeight - 8
        ? below : anchor.top - box.height - 8) + 'px';
    };
    wrap.addEventListener('mouseenter', show);
    wrap.addEventListener('mouseleave', () => { if (!pinned) hide(); });
    button.addEventListener('focus', show);
    button.addEventListener('blur', hide);
    window.addEventListener('resize', hide);
    document.addEventListener('scroll', hide, true);
    button.addEventListener('click', () => {
      if (pinned) return hide();
      button.focus();
      pinned = true;
      show();
    });
    button.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        button.click();
      }
      if (event.key === 'Escape' && !tip.hidden) {
        event.preventDefault();
        event.stopPropagation();
        hide();
      }
    });
  };
  document.querySelectorAll('[data-frequency-help]').forEach(host =>
    window.FichaYaAyuda(host, host.dataset.frequencyHelp));
})();
