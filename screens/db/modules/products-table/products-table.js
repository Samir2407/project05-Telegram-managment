/* The products-centered table: one row per product, one expandable panel of
   store listings underneath. The module never reads the database itself — it
   renders the ready fields it is handed. */

import { el, icon } from '../../../../js/dom.js';
import { formatMoney, initials, oldPriceOf, priceOf } from '../../format.js';
import { mountPreview } from '../listing-preview/listing-preview.js';

let tableCount = 0;

export function mountProductsTable(host, { products = [], stores = [] } = {}) {
  host.textContent = '';

  const preview = mountPreview();
  const storeById = new Map(stores.map((store) => [store.id, store]));

  if (!products.length) {
    host.append(
      el('div', { class: 'dbempty' }, [
        icon('package', 22),
        el('h2', { text: 'No products yet' }),
        el('p', { text: 'When the database is connected, products will appear here.' }),
      ]),
    );
    return { destroy: () => cleanup() };
  }

  const id = ++tableCount;
  const table = el('table', { class: 'dbtable' }, [
    el('caption', { class: 'sr-only', text: 'Products with their store listings' }),
    el('colgroup', {}, [
      el('col', { class: 'dbtable__col-toggle' }),
      el('col'),
      el('col'),
      el('col', { class: 'dbtable__col-unit' }),
      el('col', { class: 'dbtable__col-stores' }),
    ]),
    el('thead', {}, [
      el('tr', {}, [
        el('th', { class: 'dbtable__cell--toggle', attrs: { scope: 'col' } }, [
          el('span', { class: 'sr-only', text: 'Expand' }),
        ]),
        el('th', { attrs: { scope: 'col' }, text: 'Name (UZ)' }),
        el('th', { attrs: { scope: 'col' }, text: 'Name (RU)' }),
        el('th', { class: 'dbtable__cell--unit', attrs: { scope: 'col' }, text: 'Unit' }),
        el('th', { class: 'dbtable__cell--stores', attrs: { scope: 'col' }, text: 'Stores' }),
      ]),
    ]),
    el('tbody'),
  ]);

  const tbody = table.querySelector('tbody');

  products.forEach((product, index) => {
    const listings = Array.isArray(product.listings) ? product.listings : [];
    const panelId = `db-panel-${id}-${index}`;

    const toggle = el('button', {
      class: 'product__toggle',
      type: 'button',
      attrs: {
        'aria-expanded': 'false',
        'aria-controls': panelId,
        'aria-label': `Show stores for ${product.name_uz}`,
      },
    }, [icon('chevron', 14)]);

    const row = el('tr', { class: 'product__row' }, [
      el('td', { class: 'dbtable__cell--toggle' }, [toggle]),
      el('td', {}, [
        el('span', {
          class: 'product__name',
          text: product.name_uz,
          attrs: { title: product.name_uz },
        }),
      ]),
      el('td', {}, [
        el('span', {
          class: 'product__name product__name--ru',
          text: product.name_ru,
          attrs: { title: product.name_ru },
        }),
      ]),
      el('td', { class: 'dbtable__cell--unit' }, [
        el('span', { class: 'dbunit', text: product.unit || '—' }),
      ]),
      el('td', { class: 'dbtable__cell--stores' }, [
        el('span', {
          class: `product__stores${listings.length ? '' : ' is-empty'}`,
          attrs: { title: `${listings.length} store listings` },
        }, [
          icon('store', 13),
          el('span', { text: String(listings.length) }),
        ]),
      ]),
    ]);

    const panel = el('div', { class: 'product__panel-inner', attrs: { id: panelId } });

    if (listings.length) {
      const list = el('div', { class: 'listings' });
      for (const listing of listings) {
        list.append(buildListing(product, listing, storeById.get(listing.store_id)));
      }
      panel.append(list);
    } else {
      panel.append(
        el('div', { class: 'listings__empty' }, [
          icon('store', 14),
          el('span', { text: 'No store listings for this product yet.' }),
        ]),
      );
    }

    const panelRow = el('tr', { class: 'product__panel' }, [
      el('td', { attrs: { colspan: '5' } }, [panel]),
    ]);
    panelRow.hidden = true;

    const setOpen = (open) => {
      row.classList.toggle('is-open', open);
      panelRow.hidden = !open;
      toggle.setAttribute('aria-expanded', String(open));
      toggle.setAttribute('aria-label', `${open ? 'Hide' : 'Show'} stores for ${product.name_uz}`);
    };

    toggle.addEventListener('click', (event) => {
      event.stopPropagation();
      setOpen(panelRow.hidden);
    });

    row.addEventListener('click', (event) => {
      if (!(event.target instanceof Element)) return;
      if (event.target.closest('button, a, input, select, textarea')) return;
      setOpen(panelRow.hidden);
    });

    tbody.append(row, panelRow);
  });

  host.append(table);

  return { destroy: () => cleanup() };

  function cleanup() {
    preview.destroy();
    host.textContent = '';
  }

  function buildListing(product, listing, store) {
    const live = listing.is_active !== false;
    const value = priceOf(listing);
    const old = oldPriceOf(listing);
    const place = [store?.city, store?.address].filter(Boolean).join(', ');

    const mapLink = store?.map_url
      ? el('a', {
        class: 'listing__map',
        attrs: {
          href: store.map_url,
          target: '_blank',
          rel: 'noreferrer',
          title: 'Open in maps',
          'aria-label': `Open ${store.name} in maps`,
        },
        on: { click: (event) => event.stopPropagation() },
      }, [icon('map-pin', 13)])
      : null;

    const tags = (listing.category || listing.brand)
      ? el('div', { class: 'listing__tags' }, [
        listing.category ? el('span', { class: 'dbchip', text: listing.category }) : null,
        listing.brand ? el('span', { class: 'dbchip dbchip--ghost', text: listing.brand }) : null,
      ])
      : null;

    const peek = el('button', {
      class: 'listing__peek',
      type: 'button',
      attrs: {
        'aria-label': `Show photo and description for ${product.name_uz} at ${store?.name || 'this store'}`,
      },
    }, [icon('image', 14), el('span', { text: 'Preview' })]);

    const node = el('div', { class: `listing${live ? '' : ' is-inactive'}` }, [
      el('span', {
        class: 'listing__mark',
        text: initials(store?.name || '?'),
        attrs: { 'aria-hidden': 'true' },
      }),
      el('div', { class: 'listing__info' }, [
        el('div', { class: 'listing__storeline' }, [
          el('span', {
            class: `listing__dot${live ? ' is-live' : ''}`,
            attrs: { title: live ? 'Active' : 'Inactive' },
          }),
          el('span', { class: 'listing__store', text: store?.name || 'Unknown store' }),
          live ? null : el('span', { class: 'listing__state', text: 'Inactive' }),
        ]),
        el('div', { class: 'listing__where' }, [
          el('span', { class: 'listing__place', text: place || 'No address' }),
          mapLink,
        ]),
        tags,
      ]),
      el('div', { class: 'listing__price' }, [
        el('div', { class: 'listing__amount' }, [
          el('span', { class: 'listing__value', text: formatMoney(value) }),
          el('span', { class: 'listing__currency', text: 'UZS' }),
          el('span', { class: 'listing__per', text: `/ ${product.unit || 'unit'}` }),
        ]),
        old ? el('span', { class: 'listing__old', text: `was ${formatMoney(old)}` }) : null,
      ]),
      peek,
    ]);

    preview.bind(peek, () => ({ product, listing, store }));
    return node;
  }
}
