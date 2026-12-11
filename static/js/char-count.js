// Shows "12 / 500" under text fields marked data-char-count, so people see a limit before the
// box stops accepting characters (#163). The field's maxlength is the limit.
(() => {
  const addCounter = (input) => {
    const max = input.maxLength;
    if (!(max > 0)) return;

    const counter = input.ownerDocument.createElement('div');
    counter.className = 'field-help field-count';
    counter.id = `${input.id}_count`;
    // After the input's box, or after the row it shares with a button.
    (input.closest('[data-char-count-anchor]') || input.closest('.input-wrap') || input).after(counter);

    const describedBy = input.getAttribute('aria-describedby');
    input.setAttribute('aria-describedby', describedBy ? `${describedBy} ${counter.id}` : counter.id);

    const update = () => {
      const length = input.value.length;
      counter.textContent = `${length} / ${max}`;
      counter.classList.toggle('field-count--full', length >= max);
    };
    input.addEventListener('input', update);
    update();
  };

  document.querySelectorAll('[data-char-count]').forEach(addCounter);
})();
