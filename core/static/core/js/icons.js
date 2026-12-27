(() => {
  const iconBase = '/static/core/icons/';

  const hydrateIcons = (root = document) => {
    root.querySelectorAll('[data-icon]').forEach((icon) => {
      if (icon.style.getPropertyValue('--icon-source')) return;
      icon.style.setProperty('--icon-source', `url("${iconBase}${icon.dataset.icon}.svg")`);
    });
  };

  window.hydrateIcons = hydrateIcons;
  hydrateIcons();
})();
