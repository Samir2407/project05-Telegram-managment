/* screens/db — the database screen, products-centered for this stage.
   The screen is a thin composition: a heading, the view switch, and the table
   module. Data comes from the plug in data.js until the real read exists. */

import { el } from '../../js/dom.js';
import { PRODUCTS, STORES } from './data.js';
import { mountModeSwitch } from './modules/mode-switch/mode-switch.js';
import { mountProductsTable } from './modules/products-table/products-table.js';

export const meta = { id: 'db', title: 'Database' };

export function mount(root) {
  root.textContent = '';
  root.classList.add('screen--db');

  const listingCount = PRODUCTS.reduce(
    (total, product) => total + (product.listings?.length || 0),
    0,
  );

  const modeHost = el('div', { class: 'dbhead__mode' });
  const tableHost = el('div', { class: 'dbtable-wrap' });

  root.append(
    el('header', { class: 'dbhead' }, [
      el('div', { class: 'dbhead__intro' }, [
        el('div', { class: 'dbhead__title-row' }, [
          el('h1', { class: 'dbhead__title', text: 'Products' }),
          el('span', { class: 'dbhead__plug', text: 'Preview data' }),
        ]),
        el('p', {
          class: 'dbhead__sub',
          text: `${PRODUCTS.length} products, ${listingCount} store listings across ${STORES.length} stores`,
        }),
      ]),
      modeHost,
    ]),
    tableHost,
  );

  const mode = mountModeSwitch(modeHost, {
    value: 'products',
    onChange: (value) => console.info(`[db] ${value}-centered view — not built yet.`),
  });

  const table = mountProductsTable(tableHost, {
    products: PRODUCTS,
    stores: STORES,
  });

  return {
    unmount() {
      table.destroy();
      mode.destroy();
      root.textContent = '';
    },
  };
}
