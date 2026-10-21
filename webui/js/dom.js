/* Tiny DOM helpers. No framework, no build step. */

/** Create an element. `attrs` supports class/text/html/attrs/on/children. */
export function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);

  for (const [key, value] of Object.entries(attrs)) {
    if (value == null || value === false) continue;

    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key === 'html') node.innerHTML = value;
    else if (key === 'on') for (const [type, fn] of Object.entries(value)) node.addEventListener(type, fn);
    else if (key === 'attrs') for (const [k, v] of Object.entries(value)) node.setAttribute(k, v);
    else if (value === true) node.setAttribute(key, '');
    else node.setAttribute(key, value);
  }

  for (const child of [].concat(children)) {
    if (child == null || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

/** Icon from the sprite in assets/icons.svg. The `#i-name` reference is local
    on purpose: the sprite is inlined into this page by loadSprite(), and only a
    same-document reference inherits `currentColor` from the button around it.
    Pointing at the file path instead renders every icon in default black. */
export function icon(name, size = 16) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'icon');
  svg.setAttribute('width', size);
  svg.setAttribute('height', size);
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('focusable', 'false');
  const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
  use.setAttribute('href', `#i-${name}`);
  svg.append(use);
  return svg;
}

/** Load the SVG sprite once, before the first mount, so `#i-name` resolves. */
export async function loadSprite() {
  try {
    const res = await fetch('assets/icons.svg');
    if (!res.ok) throw new Error(String(res.status));
    const host = el('div', { class: 'sprite', attrs: { hidden: '', 'aria-hidden': 'true' } });
    host.innerHTML = await res.text();
    document.body.prepend(host);
  } catch (err) {
    console.warn('[icons] sprite failed to load — buttons will render without glyphs.', err);
  }
}

/** Remember a value; storage can throw in private mode. */
export function remember(key, value) {
  try { localStorage.setItem(key, String(value)); } catch { /* not fatal */ }
}

export function recall(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw === null ? fallback : raw;
  } catch { return fallback; }
}
