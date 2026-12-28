(() => {
  const init = (root) => {
    if (root.dataset.ready === 'true') return;
    root.dataset.ready = 'true';

    const input = root.querySelector('.search-select__input');
    const suggestions = root.querySelector('.search-select__suggestions');
    const selected = root.querySelector('.search-select__selected');
    const multiple = root.dataset.multiple === 'true';
    const name = root.dataset.name;
    const url = root.dataset.url;
    const noResults = root.dataset.noResults;
    const removeLabel = root.dataset.removeLabel;
    let timer;
    let controller;
    let results = [];
    let active = -1;
    let suppressFocusSearch = false;

    const focusInput = () => {
      if (document.activeElement === input) return;
      suppressFocusSearch = true;
      input.focus();
    };

    const close = () => {
      clearTimeout(timer);
      controller?.abort();
      suggestions.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
      active = -1;
      results = [];
    };

    const selectedIds = () => new Set(
      [...selected.querySelectorAll('input[type="hidden"]')].map((item) => item.value)
    );

    const notify = () => root.dispatchEvent(new Event('change', { bubbles: true }));

    const bindRemove = (chip, button) => {
      button.addEventListener('click', () => {
        chip.remove();
        notify();
        focusInput();
      });
    };

    const addChip = (item) => {
      const chip = document.createElement('li');
      chip.className = 'search-select__chip';
      const label = document.createElement('span');
      label.textContent = item.label;
      const hidden = document.createElement('input');
      hidden.type = 'hidden';
      hidden.name = name;
      hidden.value = item.id;
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'search-select__remove';
      remove.setAttribute('aria-label', removeLabel);
      remove.textContent = '×';
      bindRemove(chip, remove);
      chip.append(label, hidden, remove);
      selected.append(chip);
    };

    selected.querySelectorAll('.search-select__chip').forEach((chip) => {
      bindRemove(chip, chip.querySelector('.search-select__remove'));
    });

    const select = (item) => {
      if (selectedIds().has(item.id)) return;
      if (!multiple) selected.replaceChildren();
      addChip(item);
      input.value = '';
      notify();
      focusInput();
      if (multiple) search('');
      else close();
    };

    const setActive = (index) => {
      active = index;
      const options = [...suggestions.querySelectorAll('.search-select__option')];
      options.forEach((option, optionIndex) => {
        option.classList.toggle('is-active', optionIndex === index);
        option.setAttribute('aria-selected', optionIndex === index ? 'true' : 'false');
      });
      const current = options[index];
      if (current) {
        input.setAttribute('aria-activedescendant', current.id);
        current.scrollIntoView({ block: 'nearest' });
      } else {
        input.removeAttribute('aria-activedescendant');
      }
    };

    const render = (items) => {
      suggestions.replaceChildren();
      const taken = selectedIds();
      results = items.filter((item) => !taken.has(item.id));
      results.forEach((item, index) => {
        const option = document.createElement('button');
        option.type = 'button';
        option.className = 'search-select__option';
        option.id = `${suggestions.id}-${index}`;
        option.setAttribute('role', 'option');
        option.setAttribute('aria-selected', 'false');
        option.textContent = item.label;
        option.addEventListener('click', () => select(item));
        suggestions.append(option);
      });
      if (!results.length) {
        const empty = document.createElement('p');
        empty.className = 'search-select__empty';
        empty.textContent = noResults;
        suggestions.append(empty);
      }
      suggestions.hidden = false;
      input.setAttribute('aria-expanded', 'true');
      active = -1;
      input.removeAttribute('aria-activedescendant');
    };

    const search = async (query) => {
      clearTimeout(timer);
      controller?.abort();
      controller = new AbortController();
      const target = new URL(url, window.location.origin);
      if (query) target.searchParams.set('q', query);
      else target.searchParams.delete('q');
      try {
        const response = await fetch(target, {
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
          signal: controller.signal,
        });
        if (!response.ok) return;
        const data = await response.json();
        render(data.results || []);
      } catch (error) {
        if (error.name !== 'AbortError') close();
      }
    };

    const queueSearch = (query) => {
      clearTimeout(timer);
      timer = setTimeout(() => search(query), 180);
    };

    input.addEventListener('focus', () => {
      if (suppressFocusSearch) {
        suppressFocusSearch = false;
        return;
      }
      if (suggestions.hidden) search(input.value.trim());
    });

    input.addEventListener('mousedown', () => {
      if (document.activeElement === input && suggestions.hidden) search(input.value.trim());
    });

    input.addEventListener('input', (event) => {
      event.stopPropagation();
      queueSearch(input.value.trim());
    });
    input.addEventListener('change', (event) => event.stopPropagation());

    input.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        if (suggestions.hidden) {
          search(input.value.trim());
          return;
        }
        event.preventDefault();
        if (!results.length) return;
        const direction = event.key === 'ArrowDown' ? 1 : -1;
        setActive((active + direction + results.length) % results.length);
      } else if (event.key === 'Enter') {
        event.preventDefault();
        if (suggestions.hidden) {
          search(input.value.trim());
          return;
        }
        if (results.length) select(results[active >= 0 ? active : 0]);
      } else if (event.key === 'Escape' && !suggestions.hidden) {
        event.preventDefault();
        event.stopPropagation();
        close();
      }
    });

    root.addEventListener('focusout', () => {
      setTimeout(() => {
        if (!root.contains(document.activeElement)) close();
      }, 0);
    });

    root.addEventListener('search-select-close', close);
  };

  const initAll = () => document.querySelectorAll('[data-search-select]').forEach(init);
  initAll();
  window.initSearchSelects = initAll;

  document.addEventListener('click', (event) => {
    document.querySelectorAll('[data-search-select]').forEach((root) => {
      if (!root.contains(event.target)) root.dispatchEvent(new Event('search-select-close'));
    });
  });
})();
