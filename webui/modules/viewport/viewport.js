/* modules/viewport — the lit work surface.
   Owns the scroll container and every state a screen can be in:
   loading, ready, error. A screen never renders as a blank pane. */

import { el } from '../../js/dom.js';

export const meta = { id: 'viewport', title: 'Viewport' };

export function mount(root) {
  root.textContent = '';
  let view = null;

  return {
    /** @param {{phase:'loading'|'ready'|'error', screen:object, view?:Node, error?:Error}} state */
    render(state) {
      view = state.view || null;
      root.setAttribute('aria-busy', String(state.phase === 'loading'));
      root.textContent = '';
      root.scrollTop = 0;

      if (state.phase === 'loading') {
        root.append(el('div', { class: 'skeleton', attrs: { 'aria-hidden': 'true' } }, [
          el('div', { class: 'skeleton__bar' }),
          el('div', { class: 'skeleton__bar' }),
          el('div', { class: 'skeleton__bar' }),
        ]));
        return;
      }

      if (state.phase === 'error') {
        root.append(el('div', { class: 'viewport__message' }, [
          el('h2', { text: "This screen didn't load" }),
          el('p', { html: `The file <code>screens/${state.screen.id}.html</code> is missing or unreadable. Restore it, then reload this screen from the toolbar.` }),
          el('p', { class: 'placeholder__kicker', text: state.error ? String(state.error.message || state.error) : '' }),
        ]));
        return;
      }

      root.append(view);
    },
    unmount() { root.textContent = ''; },
  };
}
