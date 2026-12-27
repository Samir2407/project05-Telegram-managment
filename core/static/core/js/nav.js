// Sidebar sections remember their last page for this browser tab.
(() => {
  const links = document.querySelectorAll('.nav-item[data-section]');
  const active = document.querySelector('.nav-item.is-active[data-section]');

  if (active) {
    const key = `nav-${active.dataset.section}`;
    sessionStorage.setItem(key, location.pathname + location.search);
  }

  links.forEach((link) => {
    if (link === active) return;
    const saved = sessionStorage.getItem(`nav-${link.dataset.section}`);
    if (saved) link.href = saved;
  });
})();
