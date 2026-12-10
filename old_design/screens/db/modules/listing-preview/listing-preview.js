/* On-demand peek card: photo and description, built only when a listing is
   hovered, focused or tapped. Nothing in the table loads an image by itself. */

import { el, icon } from '../../../../js/dom.js';
import { formatMoney, initials, oldPriceOf, priceOf, relativeTime } from '../../format.js';

const GAP = 10;
const EDGE = 12;

export function mountPreview() {
  const sources = new WeakMap();
  let card = null;
  let active = null;
  let pinned = false;
  let showTimer = 0;
  let hideTimer = 0;

  function clearShow() {
    clearTimeout(showTimer);
    showTimer = 0;
  }

  function clearHide() {
    clearTimeout(hideTimer);
    hideTimer = 0;
  }

  function clearAll() {
    clearShow();
    clearHide();
  }

  function open(trigger, { pin = false } = {}) {
    clearAll();

    if (active === trigger && card) {
      pinned = pinned || pin;
      return;
    }

    close(true);

    const data = sources.get(trigger)?.();
    if (!data) return;

    active = trigger;
    pinned = pin;
    card = buildCard(data);

    card.addEventListener('pointerenter', () => clearHide());
    card.addEventListener('pointerleave', () => scheduleClose());

    document.body.append(card);
    trigger.setAttribute('aria-expanded', 'true');
    place(card, trigger);

    const opening = card;
    requestAnimationFrame(() => opening.classList.add('is-open'));
  }

  function close(immediate = false) {
    clearAll();

    const closing = card;
    const trigger = active;

    card = null;
    active = null;
    pinned = false;

    trigger?.setAttribute('aria-expanded', 'false');
    if (!closing) return;

    if (immediate) {
      closing.remove();
      return;
    }

    closing.classList.remove('is-open');
    const remove = () => closing.remove();
    closing.addEventListener('transitionend', remove, { once: true });
    setTimeout(remove, 220);
  }

  function scheduleClose() {
    if (pinned) return;
    clearHide();
    hideTimer = setTimeout(() => close(), 160);
  }

  function bind(trigger, getData) {
    sources.set(trigger, getData);
    trigger.setAttribute('aria-haspopup', 'dialog');
    trigger.setAttribute('aria-expanded', 'false');

    trigger.addEventListener('pointerenter', (event) => {
      if (event.pointerType === 'touch') return;
      clearAll();
      showTimer = setTimeout(() => open(trigger), 90);
    });

    trigger.addEventListener('pointerleave', () => {
      clearShow();
      scheduleClose();
    });

    trigger.addEventListener('focus', () => open(trigger));
    trigger.addEventListener('blur', () => scheduleClose());

    trigger.addEventListener('click', (event) => {
      event.preventDefault();
      event.stopPropagation();
      if (active === trigger && pinned) close();
      else open(trigger, { pin: true });
    });
  }

  const onPointerDown = (event) => {
    if (!card) return;
    if (card.contains(event.target) || active?.contains(event.target)) return;
    close();
  };

  const onKeydown = (event) => {
    if (event.key !== 'Escape' || !card) return;
    const trigger = active;
    close();
    trigger?.focus();
  };

  const onScroll = (event) => {
    if (!card) return;
    if (event.target instanceof Node && card.contains(event.target)) return;
    close();
  };

  const onResize = () => close();

  document.addEventListener('pointerdown', onPointerDown, true);
  document.addEventListener('keydown', onKeydown);
  window.addEventListener('scroll', onScroll, true);
  window.addEventListener('resize', onResize);

  return {
    bind,
    close,
    destroy() {
      close(true);
      document.removeEventListener('pointerdown', onPointerDown, true);
      document.removeEventListener('keydown', onKeydown);
      window.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('resize', onResize);
    },
  };
}

function place(node, trigger) {
  const rect = trigger.getBoundingClientRect();
  const width = node.offsetWidth;
  const height = node.offsetHeight;

  let left = rect.left - width - GAP;
  if (left < EDGE) left = Math.min(rect.right - width, window.innerWidth - width - EDGE);
  left = Math.max(EDGE, left);

  let top = rect.top + rect.height / 2 - height / 2;
  const maxTop = Math.max(EDGE, window.innerHeight - height - EDGE);
  top = Math.min(Math.max(EDGE, top), maxTop);

  node.style.left = `${Math.round(left)}px`;
  node.style.top = `${Math.round(top)}px`;
}

function buildCard({ product, listing, store }) {
  const card = el('div', {
    class: 'peek',
    attrs: {
      role: 'dialog',
      'aria-label': `Photo and description for ${product.name_uz}`,
    },
  });

  const media = el('div', { class: 'peek__media' });
  if (listing.photo) {
    const img = el('img', {
      class: 'peek__img',
      attrs: {
        src: listing.photo,
        alt: '',
        loading: 'eager',
        decoding: 'async',
      },
    });
    img.addEventListener('error', () => fillEmptyMedia(media, product.name_uz));
    media.append(img);
  } else {
    fillEmptyMedia(media, product.name_uz);
  }

  const price = priceOf(listing);
  const oldPrice = oldPriceOf(listing);
  const active = listing.is_active !== false;
  const placeText = [store?.city, store?.address].filter(Boolean).join(', ');

  const body = el('div', { class: 'peek__body' }, [
    el('div', { class: 'peek__top' }, [
      el('div', { class: 'peek__identity' }, [
        el('div', { class: 'peek__storeline' }, [
          el('span', { class: `peek__dot${active ? ' is-live' : ''}` }),
          el('span', { class: 'peek__store', text: store?.name || 'Unknown store' }),
        ]),
        placeText ? el('span', { class: 'peek__place', text: placeText }) : null,
      ]),
      el('div', { class: 'peek__pricing' }, [
        el('span', { class: 'peek__price' }, [
          el('span', { text: formatMoney(price) }),
          el('span', { class: 'peek__currency', text: 'UZS' }),
        ]),
        oldPrice ? el('span', { class: 'peek__old', text: formatMoney(oldPrice) }) : null,
      ]),
    ]),
    el('h3', { class: 'peek__title', text: product.name_uz }),
    el('p', { class: 'peek__sub', text: product.name_ru }),
    el('p', {
      class: `peek__desc${listing.description ? '' : ' is-empty'}`,
      text: listing.description || 'No description for this listing yet.',
    }),
    el('div', { class: 'peek__meta' }, [
      listing.category ? el('span', { class: 'dbchip', text: listing.category }) : null,
      listing.brand ? el('span', { class: 'dbchip dbchip--ghost', text: listing.brand }) : null,
      !active ? el('span', { class: 'dbchip dbchip--quiet', text: 'Inactive' }) : null,
      listing.updated_at
        ? el('span', { class: 'peek__updated', text: `Updated ${relativeTime(listing.updated_at)}` })
        : null,
    ]),
  ]);

  card.append(media, body);
  return card;
}

function fillEmptyMedia(media, label) {
  media.textContent = '';
  media.classList.add('is-empty');
  media.append(
    icon('image', 18),
    el('span', { class: 'peek__monogram', text: initials(label) }),
    el('span', { class: 'peek__empty-label', text: 'No photo' }),
  );
}
