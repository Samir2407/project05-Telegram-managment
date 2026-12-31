(() => {
  const showSelection = (input) => {
    const field = input.closest('[data-photo-field]');
    if (!field || !input.files || !input.files[0]) return;

    const file = input.files[0];
    const preview = field.querySelector('[data-photo-preview]');
    const name = field.querySelector('[data-photo-name]');
    const clear = field.querySelector('[data-photo-clear]');
    if (!preview) return;

    let image = preview.querySelector('img');
    if (!image) {
      preview.replaceChildren();
      image = document.createElement('img');
      image.alt = '';
      preview.append(image);
    }
    image.src = URL.createObjectURL(file);

    if (name) name.textContent = file.name;
    if (clear) clear.checked = false;
    field.classList.remove('is-removing');
  };

  document.addEventListener('change', (event) => {
    const input = event.target.closest?.('input[data-photo-input]');
    if (input) {
      showSelection(input);
      return;
    }

    const clear = event.target.closest?.('input[data-photo-clear]');
    if (!clear) return;
    const field = clear.closest('[data-photo-field]');
    if (field) field.classList.toggle('is-removing', clear.checked);
  });
})();
