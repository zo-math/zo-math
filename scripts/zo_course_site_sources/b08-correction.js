(() => {
  const routes = /* B08 routes */ {};
  const layout = matchMedia('(max-width: 600px)');

  function updateCorrection() {
    const codes = new URLSearchParams(location.search).getAll('loi');
    const code = codes.length === 1 ? codes[0] : '';
    const question = Object.hasOwn(routes, code) ? routes[code] : '';
    const selected = question && (location.hash === '#' + question ||
      location.hash === '#loi-giai-' + question);

    for (const link of document.querySelectorAll('[data-b08-route], [data-b08-return]')) {
      const back = link.hasAttribute('data-b08-return');
      const linkQuestion = back ? link.dataset.b08Return : link.dataset.b08Route;
      const url = new URL(link.href);
      url.searchParams.delete('loi');
      if (back) url.hash = '';
      if (selected && linkQuestion === question) {
        if (back) {
          url.hash = 'loi-' + code;
        } else {
          url.searchParams.set('loi', code);
        }
      }
      link.href = url.href;
      if (back) link.textContent = url.hash ? 'Về đúng lỗi vừa sửa' : 'Về danh sách lỗi';
    }

    document.querySelector('.exam-correction-short .selected-error')?.classList.remove('selected-error');
    const error = location.hash.slice(1).replace(/^loi-/, '');
    if (location.hash !== '#loi-' + error || !Object.hasOwn(routes, error)) return;
    const row = document.getElementById((layout.matches ? 'the-loi-' : 'loi-') + error);
    if (!row) return;
    row.classList.add('selected-error');
    row.scrollIntoView({block: 'start'});
    row.focus({preventScroll: true});
  }

  addEventListener('hashchange', updateCorrection);
  // A browser can finish its native fragment navigation after the inline script.
  addEventListener('pageshow', () => requestAnimationFrame(updateCorrection));
  layout.addEventListener('change', updateCorrection);
  updateCorrection();
})();
