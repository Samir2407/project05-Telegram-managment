/* Display helpers for the database screen. Values stay raw in the data plug;
   only this module decides how they read. */

const money = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 });
const relative = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

export function formatMoney(value) {
  return Number.isFinite(value) ? money.format(value) : '—';
}

export function priceOf(listing) {
  return listing?.promo && Number.isFinite(listing.promo.value)
    ? listing.promo.value
    : listing?.price;
}

export function oldPriceOf(listing) {
  return listing?.promo && Number.isFinite(listing.promo.old_value)
    ? listing.promo.old_value
    : null;
}

export function relativeTime(iso) {
  const time = Date.parse(iso);
  if (!Number.isFinite(time)) return '';

  const diff = time - Date.now();
  const abs = Math.abs(diff);
  const units = [
    ['year', 31_536_000_000],
    ['month', 2_592_000_000],
    ['week', 604_800_000],
    ['day', 86_400_000],
    ['hour', 3_600_000],
    ['minute', 60_000],
  ];

  for (const [unit, ms] of units) {
    if (abs >= ms) return relative.format(Math.round(diff / ms), unit);
  }
  return 'just now';
}

export function initials(text) {
  return String(text || '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0])
    .join('')
    .toUpperCase();
}
