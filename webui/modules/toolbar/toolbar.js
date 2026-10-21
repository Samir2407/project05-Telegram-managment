/* modules/toolbar — the narrow line above the viewport, left of the sidebar.
   Left: reload the current screen.
   Centre: the tool rail where future tools will live, plus live status.
   Right: the Post sidebar toggle. The action cluster (new post, language,
   account, menu) belongs to the sidebar now — see modules/post-panel. */

import { el, icon } from '../../js/dom.js';

export const meta = { id: 'toolbar', title: 'Toolbar' };

export function mount(root, ctx) {
  root.textContent = '';

  const nav = el('div', { class: 'toolbar__nav' }, [
    button('refresh', 'Reload this screen', () => ctx.reload()),
  ]);

  // The "URL line", repurposed: a rail that future tools get appended to.
  const rail = el('div', { class: 'toolbar__tools', attrs: { 'aria-label': 'Tools' } }, [
    button('search', 'Search', () => console.info('[toolbar] Search — not wired up yet.')),
    button('sliders', 'Filters', () => console.info('[toolbar] Filters — not wired up yet.')),
    el('div', {
      class: 'toolbar__status',
      html: '<b>Home</b> is a placeholder in this stage<span class="sep">·</span>layout only',
    }),
  ]);

  // On screen only while the sidebar is closed — as soon as it is open, the
  // sidebar header's own copy replaces this one (see css/global.css).
  const toggle = el('button', {
    class: 'tbtn toolbar__panel-toggle',
    type: 'button',
    attrs: { 'aria-label': 'Post sidebar', 'aria-pressed': String(ctx.panel.isOpen()) },
    on: { click: () => ctx.togglePanel() },
  }, [icon('rail-right', 16)]);

  root.append(nav, rail, toggle);

  return {
    sync(state) {
      toggle.setAttribute('aria-pressed', String(state.panel));
    },
    unmount() { root.textContent = ''; },
  };

  function button(name, label, onClick) {
    return el('button', {
      class: 'tbtn',
      type: 'button',
      attrs: { 'aria-label': label },
      on: { click: onClick },
    }, [icon(name, 16)]);
  }
}
