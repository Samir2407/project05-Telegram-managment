/* Router — the single source of truth for which screens exist and what the
   tabs are called. Rename a tab here and it changes everywhere. */

export const SCREENS = [
  { id: 'baskets',  label: 'Baskets'  },
  { id: 'db',       label: 'Database' },
  { id: 'home',     label: 'Home'     },
  { id: 'telegram', label: 'Telegram' },
  { id: 'settings', label: 'Settings' },
];

export const DEFAULT_SCREEN = 'home';

const FRAGMENT = (id) => `screens/${id}.html`;
const cache = new Map();
const listeners = new Set();
let currentId = null;
let token = 0;

function notify(state) {
  for (const fn of listeners) fn(state);
}

export function current() {
  return currentId;
}

export function screenById(id) {
  return SCREENS.find((s) => s.id === id) || null;
}

/** Subscribe to screen changes. Listeners receive the view state to paint.
    Fires only on an actual change, so an initial `go()` always notifies.
    Returns an unsubscribe function. */
export function onScreenChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/**
 * Activate a screen. Subscribers registered with onScreenChange receive the
 * state — loading, then ready, or error — and paint it.
 */
export async function go(id) {
  const screen = screenById(id);
  if (!screen) {
    console.warn(`[router] unknown screen "${id}" — staying on "${currentId}".`);
    return false;
  }

  currentId = id;
  const mine = ++token;
  notify({ phase: 'loading', screen, view: null });

  let html = cache.get(id);
  if (html === undefined) {
    try {
      const res = await fetch(FRAGMENT(id), { cache: 'no-cache' });
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
      html = await res.text();
      cache.set(id, html);
    } catch (err) {
      if (mine !== token) return false; // a newer request already won
      notify({ phase: 'error', screen, error: err, view: null });
      return false;
    }
  }

  if (mine !== token) return false; // user switched away while we fetched

  const host = document.createElement('div');
  host.innerHTML = html;
  const view = host.firstElementChild;
  if (!view) {
    notify({ phase: 'error', screen, error: new Error('fragment is empty'), view: null });
    return false;
  }

  notify({ phase: 'ready', screen, view });
  return true;
}
