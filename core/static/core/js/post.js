(() => {
  const form = document.getElementById('post-form');
  if (!form || form.dataset.autosave !== 'true') return;

  const state = document.getElementById('post-save-state');
  const savingText = form.dataset.saving;
  const savedText = form.dataset.saved;
  const notSavedText = form.dataset.notSaved;
  const previewPane = form.querySelector('.post-view__pane--preview');
  const previewTab = form.dataset.tab === 'preview';
  // The submit buttons are named "action", so form.action is not a URL.
  const saveUrl = form.getAttribute('action') || location.href;
  let timer;
  let previewRequest = 0;

  const setState = (text) => {
    if (state) state.textContent = text;
  };

  const save = async ({ refresh = false } = {}) => {
    const data = new FormData(form);
    data.delete('scheduled_at'); // the date is only applied by the Schedule button
    const requestId = refresh ? ++previewRequest : 0;
    setState(savingText);
    try {
      const response = await fetch(saveUrl, {
        method: 'POST',
        body: data,
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
      });
      if (refresh && response.ok) {
        const html = await response.text();
        if (requestId === previewRequest && previewPane) previewPane.innerHTML = html;
      }
      setState(response.ok ? savedText : notSavedText);
    } catch {
      setState(notSavedText);
    }
  };

  const scheduleSave = (event) => {
    if (event.target.name === 'scheduled_at') return;

    // Uploading or clearing a photo reloads the page, so the file input is fresh.
    if (event.target.name === 'photo' || event.target.name === 'photo-clear') {
      if (event.type === 'change') {
        clearTimeout(timer);
        form.requestSubmit();
      }
      return;
    }

    if (previewTab) {
      // The autosave response contains the fresh preview fragment.
      if (event.type === 'change') {
        clearTimeout(timer);
        save({ refresh: true });
        return;
      }
      // Selects and checkboxes also fire "input"; the change above is enough.
      if (event.target.tagName === 'SELECT' || event.target.type === 'checkbox') return;
    }

    clearTimeout(timer);
    const delay = event.target.name === 'text' || event.target.name === 'extra_hashtags' ? 700 : 0;
    timer = setTimeout(save, delay);
  };

  form.addEventListener('input', scheduleSave);
  form.addEventListener('change', scheduleSave);
})();
