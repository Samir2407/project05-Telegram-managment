/* App entry — mounts the shell, owns the tiny bit of shared state,
   and wires the router to the modules. No framework, no build step. */

import { loadSprite } from './dom.js';
import * as router from './router.js';
import { mount as mountTabs } from '../modules/tabs/tabs.js';
import { mount as mountToolbar } from '../modules/toolbar/toolbar.js';
import { mount as mountViewport } from '../modules/viewport/viewport.js';
import { mount as mountPostPanel } from '../modules/post-panel/post-panel.js';
import * as dbScreen from '../screens/db/db.js';

/* Screens that need behaviour on top of their fragment register here. A screen
   without an entry stays a plain piece of HTML. Screen-owned modules live in
   that screen's own folder. */
const screenViews = {
  db: dbScreen,
};

const state = {
  screen: null,
  panel: true,
};

/** The shell contract: every mount point must exist in index.html. */
function mountPoint(id) {
  const node = document.getElementById(id);
  if (!node) throw new Error(`[app] missing mount point #${id} in index.html`);
  return node;
}

const roots = {
  tabs: mountPoint('tabstrip'),
  toolbar: mountPoint('toolbar'),
  viewport: mountPoint('viewport'),
  postpanel: mountPoint('postpanel'),
};

// Optional: announced to screen readers when there is one, skipped when not.
const live = document.getElementById('live');

/* The controller of the screen currently mounted inside the viewport. */
let screenController = null;

await loadSprite();

const modules = {
  tabs: mountTabs(roots.tabs, ctx()),
  toolbar: mountToolbar(roots.toolbar, ctx()),
  viewport: mountViewport(roots.viewport, ctx()),
  postpanel: mountPostPanel(roots.postpanel, ctx()),
};

// The router drives the view: every screen change repaints the viewport and
// lets each module resync. Nothing else calls the viewport directly.
router.onScreenChange((update) => {
  state.screen = update.screen.id;
  render(update);
});

wireShortcuts();
await router.go(router.DEFAULT_SCREEN);

function ctx() {
  return {
    router,
    state,
    reload: () => router.go(state.screen),
    togglePanel,
    panel: {
      isOpen: () => state.panel,
      open: () => setPanel(true),
      close: () => setPanel(false),
      toggle: togglePanel,
    },
  };
}

function setPanel(open) {
  state.panel = open;
  render();
}

function togglePanel() {
  setPanel(!state.panel);
}

function render(update) {
  if (update) {
    screenController?.unmount?.();
    screenController = null;

    modules.viewport.render(update);

    if (update.phase === 'ready') {
      const screenView = screenViews[update.screen.id];
      screenController = screenView?.mount?.(update.view, ctx()) ?? null;
    }
  }
  for (const mod of Object.values(modules)) mod.sync?.(state);
}

function announce(text) {
  if (live) live.textContent = text;
}

function wireShortcuts() {
  window.addEventListener('keydown', (event) => {
    const meta = event.metaKey || event.ctrlKey;
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(event.target?.tagName || '')
      || event.target?.isContentEditable;

    if (meta && event.key === '.') {
      event.preventDefault();
      togglePanel();
      announce(`Post panel ${state.panel ? 'opened' : 'closed'}`);
      return;
    }

    if (meta && !event.shiftKey && !event.altKey && /^[1-9]$/.test(event.key)) {
      const index = Number(event.key) - 1;
      const target = router.SCREENS[index];
      if (target) {
        event.preventDefault();
        router.go(target.id);
      }
      return;
    }

    if (event.key === 'Escape' && state.panel && !typing) {
      setPanel(false);
      roots.toolbar.querySelector('.toolbar__panel-toggle')?.focus();
    }
  });
}
