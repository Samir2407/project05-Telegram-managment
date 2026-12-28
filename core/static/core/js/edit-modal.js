(() => {
  const dialog = document.getElementById('edit-modal');
  if (!dialog) return;

  const titleEl = dialog.querySelector('.edit-modal__title');
  const bodyEl = dialog.querySelector('.edit-modal__body');
  const footerEl = dialog.querySelector('.edit-modal__footer');
  const errorEl = dialog.querySelector('.edit-modal__error');
  let trigger = null;
  let loading = false;
  let submitting = false;
  let submitController = null;

  const setError = (message) => {
    errorEl.textContent = message;
    errorEl.hidden = !message;
  };

  const position = () => {
    const main = document.querySelector('.main-content');
    const rect = main
      ? main.getBoundingClientRect()
      : { left: 0, right: window.innerWidth, top: 0, bottom: window.innerHeight };
    const left = Math.max(rect.left, 0);
    const right = Math.min(rect.right, window.innerWidth);
    const top = Math.max(rect.top, 0);
    const bottom = Math.min(rect.bottom, window.innerHeight);
    dialog.style.left = `${(left + right) / 2}px`;
    dialog.style.top = `${(top + bottom) / 2}px`;
  };

  const sizeFor = (content) => {
    const controls = content.querySelectorAll('input:not([type="hidden"]), select, textarea');
    return controls.length >= 4 || content.querySelector('textarea') ? 'standard' : 'compact';
  };

  const bindSubmit = (form, url) => {
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (submitting) return;
      submitting = true;

      const data = event.submitter ? new FormData(form, event.submitter) : new FormData(form);
      const buttons = [...footerEl.querySelectorAll('button[type="submit"]')];
      buttons.forEach((button) => { button.disabled = true; });
      setError('');
      const controller = new AbortController();
      submitController = controller;

      try {
        const response = await fetch(url, {
          method: 'POST',
          body: data,
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
          signal: controller.signal,
        });
        if (!response.ok) throw new Error('submit failed');
        if (!dialog.open) return;
        if (response.redirected) {
          window.location.assign(response.url);
          return;
        }
        const html = await response.text();
        const doc = new DOMParser().parseFromString(html, 'text/html');
        if (!fill(doc, url)) throw new Error('missing form');
      } catch (error) {
        if (submitController === controller) {
          if (error.name !== 'AbortError') setError(dialog.dataset.submitError);
          buttons.forEach((button) => { button.disabled = false; });
        }
      } finally {
        if (submitController === controller) {
          submitting = false;
          submitController = null;
        }
      }
    });
  };

  const fill = (doc, url) => {
    const content = doc.querySelector('.form-stack') || doc.querySelector('.form-card');
    if (!content) return false;
    const title = doc.querySelector('.page-header h1') || doc.querySelector('h1');
    titleEl.textContent = title ? title.textContent.trim() : '';
    bodyEl.replaceChildren(content.cloneNode(true));
    footerEl.replaceChildren();
    footerEl.hidden = true;
    bodyEl.scrollTop = 0;
    setError('');

    const form = bodyEl.querySelector('form');
    if (form) {
      const actions = form.querySelector('.form-actions');
      if (actions) {
        const formId = form.id || 'edit-modal-form';
        form.id = formId;
        actions.querySelectorAll('button[type="submit"]').forEach((button) => {
          button.setAttribute('form', formId);
        });
        footerEl.append(actions);
        footerEl.hidden = false;
      }
    }

    dialog.dataset.size = sizeFor(bodyEl);
    window.hydrateIcons?.(bodyEl);
    window.initSearchSelects?.();
    if (form) bindSubmit(form, url);
    return true;
  };

  const close = () => {
    if (dialog.open) dialog.close();
  };

  const handleResize = () => {
    if (window.innerWidth <= 700) {
      close();
      return;
    }
    position();
  };

  const openDialog = async (url, link) => {
    if (loading || dialog.open) return;
    loading = true;
    try {
      const response = await fetch(url, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        cache: 'no-store',
      });
      if (!response.ok) throw new Error('load failed');
      if (response.redirected) {
        window.location.assign(response.url);
        return;
      }
      const html = await response.text();
      const doc = new DOMParser().parseFromString(html, 'text/html');
      if (!fill(doc, url)) throw new Error('missing form');
      trigger = link;
      dialog.showModal();
      document.body.classList.add('is-modal-open');
      position();
      window.addEventListener('resize', handleResize);
      window.addEventListener('scroll', position, true);
    } catch {
      window.location.assign(url);
    } finally {
      loading = false;
    }
  };

  document.addEventListener('click', (event) => {
    const link = event.target.closest?.('a[data-modal]');
    if (!link) return;
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (link.target && link.target !== '_self') return;
    event.preventDefault();
    openDialog(link.href, link);
  });

  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) {
      close();
      return;
    }
    const closer = event.target.closest?.('[data-modal-close]');
    if (closer) {
      event.preventDefault();
      close();
    }
  });

  dialog.addEventListener('close', () => {
    window.removeEventListener('resize', handleResize);
    window.removeEventListener('scroll', position, true);
    document.body.classList.remove('is-modal-open');
    submitController?.abort();
    submitController = null;
    submitting = false;
    bodyEl.replaceChildren();
    footerEl.replaceChildren();
    footerEl.hidden = true;
    titleEl.textContent = '';
    setError('');
    delete dialog.dataset.size;
    trigger?.focus();
    trigger = null;
  });
})();
