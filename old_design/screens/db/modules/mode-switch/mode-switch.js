/* The database's two points of view. Only the products-centered one is built
   in this stage, so Stores stays visible but disabled — the shape of the
   control is already the final one. */

import { el, icon } from '../../../../js/dom.js';

const MODES = [
  { id: 'products', label: 'Products', icon: 'package' },
  { id: 'stores', label: 'Stores', icon: 'store', disabled: true, note: 'soon' },
];

export function mountModeSwitch(host, { value = 'products', onChange } = {}) {
  host.textContent = '';
  let current = value;

  const group = el('div', {
    class: 'dbmode',
    attrs: { role: 'group', 'aria-label': 'Database view' },
  });

  const buttons = new Map();

  for (const mode of MODES) {
    const button = el('button', {
      class: 'dbmode__item',
      type: 'button',
      attrs: {
        'aria-pressed': String(mode.id === current),
        disabled: mode.disabled || null,
        title: mode.disabled ? 'Stores-centered view is coming next' : null,
      },
      on: {
        click: () => {
          if (mode.disabled || mode.id === current) return;
          select(mode.id);
        },
      },
    }, [
      icon(mode.icon, 14),
      el('span', { text: mode.label }),
      mode.note ? el('span', { class: 'dbmode__soon', text: mode.note }) : null,
    ]);

    button.classList.toggle('is-active', mode.id === current);
    buttons.set(mode.id, button);
    group.append(button);
  }

  host.append(group);

  function select(id) {
    current = id;
    for (const [modeId, button] of buttons) {
      const active = modeId === current;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', String(active));
    }
    onChange?.(current);
  }

  return {
    get value() { return current; },
    destroy() { host.textContent = ''; },
  };
}
