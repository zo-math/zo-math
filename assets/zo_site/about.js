(() => {
  const index = document.querySelector('.intro-label details');
  if (index) {
    const compact = !!index.closest('.long-read');
    const phone = matchMedia('(max-width:900px)');
    function adapt() { index.open = !compact && !phone.matches; }
    adapt();
    phone.addEventListener('change', adapt);
    index.addEventListener('click', e => {
      if ((compact || phone.matches) && e.target.closest('a')) index.open = false;
    });
  }
  const status = document.querySelector('main [role=status]');
  let timer;
  for (const button of document.querySelectorAll('[data-copy]')) {
    const value = button.previousElementSibling;
    button.addEventListener('click', async () => {
      clearTimeout(timer);
      button.dataset.dismiss = '';
      try {
        await navigator.clipboard.writeText(value.textContent.trim());
        status.textContent = 'Đã sao chép ' + button.dataset.copy;
      } catch {
        const selection = window.getSelection(), range = document.createRange();
        range.selectNodeContents(value);
        selection.removeAllRanges();
        selection.addRange(range);
        status.textContent = 'Đã chọn ' + button.dataset.copy + '. Bạn có thể sao chép thủ công.';
      }
      timer = setTimeout(() => status.textContent = '', 3500);
    });
    for (const event of ['blur','pointerleave'])
      button.addEventListener(event, () => delete button.dataset.dismiss);
  }
})();
