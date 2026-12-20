(() => {
  const hydrateIcons = (root = document) => {
    root.querySelectorAll('[data-icon]').forEach((icon) => {
      if (icon.style.getPropertyValue('--icon-source')) return;
      icon.style.setProperty('--icon-source', `url("assets/icons/${icon.dataset.icon}.svg")`);
    });
  };

  window.hydrateIcons = hydrateIcons;
  hydrateIcons();
})();
