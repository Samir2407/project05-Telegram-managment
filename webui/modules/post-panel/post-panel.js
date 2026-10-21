/* modules/post-panel — the right sidebar, docked (~30% by default).
   Its own chrome row carries the panel toggle and sits on the toolbar's band,
   which now stops at this sidebar. Language, account and the overflow menu live
   in the tab strip. The composer's fields are not built yet. */

import { el, icon, remember, recall } from '../../js/dom.js';

export const meta = { id: 'post-panel', title: 'Post panel' };

const MIN_PX = 320;
const MAX_FRACTION = 0.46;

/* --w-post lives on :root, not on this element: the tab strip's right corner
   reads the same value, so the two stay the same width. */
const host = document.documentElement;

export function mount(root, ctx) {
  root.textContent = '';

  root.append(
    el('div', { class: 'postpanel__handle' }),
    el('div', { class: 'postpanel__head' }, [
      el('h2', { class: 'postpanel__title', text: 'Post' }),
      // The panel toggle, at the right end of this header while the sidebar is
      // open. While it is closed, the toolbar's copy is the one on screen —
      // see the :has() rule in css/global.css.
      el('button', {
        class: 'tbtn',
        type: 'button',
        attrs: { 'aria-label': 'Hide the Post sidebar' },
        on: { click: () => ctx.panel.close() },
      }, [icon('rail-right', 16)]),
    ]),
  );

  const width = recall('postPanelWidth', '');
  if (width) host.style.setProperty('--w-post', width);

  const clamp = () => {
    const raw = getComputedStyle(host).getPropertyValue('--w-post').trim();
    if (!raw) return;
    const px = raw.endsWith('%') ? (parseFloat(raw) / 100) * window.innerWidth : parseFloat(raw);
    if (Number.isNaN(px)) return;
    const next = Math.min(Math.max(px, MIN_PX), maxWidth());
    host.style.setProperty('--w-post', `${Math.round(next)}px`);
  };
  window.addEventListener('resize', clamp);

  wireDrag(root.querySelector('.postpanel__handle'), root);

  return {
    sync(state) {
      root.hidden = !state.panel;
    },
    unmount() {
      window.removeEventListener('resize', clamp);
      root.textContent = '';
    },
  };
}

/** The sidebar's ceiling: a share of the window, but never past the width the
    tab list keeps for itself. */
function maxWidth() {
  const tabs = parseFloat(getComputedStyle(host).getPropertyValue('--w-tabs')) || 0;
  return Math.min(window.innerWidth * MAX_FRACTION, window.innerWidth - tabs);
}

/* Parked for future use: the header's "+ New post" button. It has no job right
   now — the sidebar is opened from the panel toggle — so only its shape is kept
   here, for when the composer needs a second entry point:

     el('button', {
       class: 'tbtn tbtn--primary',
       attrs: { 'aria-label': 'New post' },
     }, [icon('plus', 15), el('span', { text: 'New post' })])

   Its row styles also stay in css/global.css (.postpanel__actions). */

function wireDrag(handle, root) {
  const setFromPointer = (event) => {
    const next = Math.min(Math.max(window.innerWidth - event.clientX, MIN_PX), maxWidth());
    host.style.setProperty('--w-post', `${Math.round(next)}px`);
  };

  handle.addEventListener('pointerdown', (event) => {
    event.preventDefault();
    handle.setPointerCapture(event.pointerId);
    root.classList.add('is-dragging');
    document.body.style.cursor = 'col-resize';
  });

  handle.addEventListener('pointermove', (event) => {
    if (!handle.hasPointerCapture?.(event.pointerId)) return;
    setFromPointer(event);
  });

  const end = (event) => {
    if (!handle.hasPointerCapture?.(event.pointerId)) return;
    handle.releasePointerCapture(event.pointerId);
    root.classList.remove('is-dragging');
    document.body.style.cursor = '';
    const width = getComputedStyle(host).getPropertyValue('--w-post').trim();
    if (width) remember('postPanelWidth', width);
  };

  handle.addEventListener('pointerup', end);
  handle.addEventListener('pointercancel', end);
}
