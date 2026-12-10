/* modules/tabs — the Chrome-style tab strip.
   Labels, icons and order come from js/router.js SCREENS; nothing is hard-coded
   here. A screen's id is also its icon name in assets/icons.svg.
   The strip's right corner carries the app-level controls: language, account
   and the overflow menu. */

import { el, icon } from '../../js/dom.js';
import { SCREENS, current } from '../../js/router.js';

export const meta = { id: 'tabs', title: 'Tab strip' };

let controller = null;

export function mount(root, ctx) {
  root.textContent = '';

  const list = el('div', {
    class: 'tabstrip__list',
    attrs: { role: 'tablist', 'aria-label': 'Screens' },
  });

  const tabs = new Map();
  for (const screen of SCREENS) {
    const label = el('span', { class: 'tab__label', text: screen.label });
    const tab = el('button', {
      class: 'tab',
      type: 'button',
      text: undefined,
      attrs: { role: 'tab', 'data-screen': screen.id },
      on: { click: () => ctx.router.go(screen.id) },
    }, [icon(screen.id, 15), label]);
    tabs.set(screen.id, tab);
    list.append(tab);
  }

  // Roving tabindex: one tab stop for the whole strip; the chosen tab follows.
  const goTo = (index) => {
    const screen = SCREENS[index];
    if (!screen) return;
    ctx.router.go(screen.id);
    tabs.get(screen.id)?.focus();
  };

  const stepTo = (from, delta) => {
    const index = SCREENS.findIndex((s) => s.id === from);
    if (index < 0) return;
    goTo((index + delta + SCREENS.length) % SCREENS.length);
  };

  // Bound to the window, not the strip: on a fresh load focus sits on <body>,
  // so a strip-scoped listener stayed deaf until the first click.
  const onKeydown = (event) => {
    // Never steal keys mid-typing, nor from browser shortcuts (Alt+← is Back).
    if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
    const target = event.target;
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(target?.tagName || '') || target?.isContentEditable) return;

    // Left/Right work from anywhere: the strip is the app's screen switcher.
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      stepTo(current(), event.key === 'ArrowRight' ? 1 : -1);
      return;
    }

    // Up/Down and Home/End are the tablist's own keys, so they stay inside the
    // strip — out on the page they belong to scrolling.
    if (!(target instanceof Node) || !list.contains(target)) return;
    switch (event.key) {
      case 'ArrowDown': event.preventDefault(); stepTo(current(), 1); break;
      case 'ArrowUp': event.preventDefault(); stepTo(current(), -1); break;
      case 'Home': event.preventDefault(); goTo(0); break;
      case 'End': event.preventDefault(); goTo(SCREENS.length - 1); break;
      default: break;
    }
  };

  window.addEventListener('keydown', onKeydown);

  // The strip's right corner: language, account and the overflow menu, pinned
  // right of the list.
  const actions = el('div', { class: 'tabstrip__actions' }, [
    el('button', {
      class: 'tabstrip__lang',
      type: 'button',
      attrs: { 'aria-label': 'Language: English' },
      text: 'EN',
    }),
    el('button', {
      class: 'tabstrip__account',
      type: 'button',
      attrs: { 'aria-label': 'Account' },
      on: { click: () => console.info('[tabs] Account menu — not wired up yet.') },
    }, [
      el('span', { class: 'avatar', text: 'SA' }),
      el('span', { class: 'tabstrip__account-name', text: 'Owner' }),
    ]),
    el('button', {
      class: 'tbtn',
      type: 'button',
      attrs: { 'aria-label': 'More' },
      on: { click: () => console.info('[tabs] More menu — not wired up yet.') },
    }, [icon('menu', 16)]),
  ]);

  root.append(list, actions);

  controller = {
    /** @param {{screen:string}} state */
    sync(state) {
      for (const [screenId, tab] of tabs) {
        const isActive = screenId === state.screen;
        tab.classList.toggle('is-active', isActive);
        tab.setAttribute('aria-selected', String(isActive));
        tab.tabIndex = isActive ? 0 : -1;
      }
    },
    unmount() {
      window.removeEventListener('keydown', onKeydown);
      root.textContent = '';
    },
  };

  return controller;
}
