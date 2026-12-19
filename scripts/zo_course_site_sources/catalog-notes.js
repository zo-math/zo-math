document.querySelectorAll('.catalog-note-help').forEach(help => {
  const button = help.querySelector('button');
  function dismiss() {
    help.removeAttribute('data-open');
    help.setAttribute('data-dismissed', '');
    button.setAttribute('aria-expanded', 'false');
  }
  button.addEventListener('click', () => {
    if (help.hasAttribute('data-open')) return dismiss();
    help.removeAttribute('data-dismissed');
    help.setAttribute('data-open', '');
    button.setAttribute('aria-expanded', 'true');
  });
  help.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      button.focus();
      dismiss();
    }
  });
  help.addEventListener('focusout', event => {
    if (!help.contains(event.relatedTarget)) dismiss();
  });
  help.addEventListener('pointerleave', () => help.removeAttribute('data-dismissed'));
  help.addEventListener('pointerenter', () => help.removeAttribute('data-dismissed'));
  button.addEventListener('focus', () => help.removeAttribute('data-dismissed'));
});
