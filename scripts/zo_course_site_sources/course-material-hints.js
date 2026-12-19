// Keep the action clear without hovering. Offer extra guidance on hover or keyboard focus.
(() => {
  const main = document.querySelector('main');
  const hint = document.createElement('div');
  hint.className = 'exam-hint';
  hint.setAttribute('aria-hidden', 'true');
  hint.hidden = true;
  document.body.append(hint);
  let timer;

  function hide() {
    clearTimeout(timer);
    hint.hidden = true;
  }

  function linkHint(link) {
    const url = new URL(link.href);
    if (url.origin !== location.origin) return 'Đọc văn bản nguồn của hướng dẫn này.';
    // The correction and return scripts can resolve relative links and add a query.
    const sameFolder = new URL('.', url).pathname === new URL('.', location.href).pathname;
    const page = url.pathname.split('/').pop();
    const hash = decodeURIComponent(url.hash);
    const href = link.getAttribute('href').startsWith('#') ? hash :
      (sameFolder ? (page === 'index.html' ? './index.html' : page) : url.pathname) + hash;
    if (link.matches('[data-b08-return]')) return 'Trở lại bước chọn lỗi để xem lại câu tự hỏi và phần cần ôn.';
    if (href === '#trước-ngày-thi') return 'Xem giấy tờ và dụng cụ cần chuẩn bị trước ngày thi.';
    if (href === '#trong-buổi-thi-toán') return 'Xem những việc cần làm từ lúc nhận đề đến khi nộp bài.';
    if (href === '#thông-tin-còn-chờ-công-bố') return 'Xem những mốc thời gian cần đối chiếu với giấy báo dự thi.';
    if (href.endsWith('/thi-thu.html')) return 'Chọn đề khi đã chuẩn bị xong bảng ghi thời gian.';
    if (href.endsWith('#soat-phieu')) return 'Đánh dấu lần lượt sáu việc cần soát trên phiếu.';
    if (href.includes('#luot-')) return 'Đến lượt thực hành tương ứng trên giấy.';
    if (href.includes('#doi-chieu-') || href.includes('#cach-doi-chieu')) return 'Mở cách đối chiếu của phần em vừa thực hành.';
    if (href.includes('chuyen-de.html')) return 'Chọn chuyên đề cần ôn rồi tìm bài tập về bước em còn vướng.';
    if (href.startsWith('#chấm-')) return 'So từng bước giải với tiêu chí để tự cho điểm.';
    if (href.startsWith('#câu-')) return href.includes('điểm') ?
      'Bắt đầu với bài toán tìm vị trí lắp đầu đọc.' : 'Đối chiếu cách làm và số điểm của câu này.';
    if (href === '#s1') return 'Luyện tìm điểm gần nhất khi chỉ dùng được một phần của ray.';
    if (href === '#s2') return 'Tìm bán kính và xét xem có mặt cắt thứ hai thỏa điều kiện hay không.';
    if (href.includes('/hoc_lieu/')) return 'Xem lại đúng mục trong chuyên đề rồi trở về bằng nút quay lại của trình duyệt.';
    if (href.includes('phan-tich-thoi-gian/')) return 'Xem cách ghi thời gian đã dùng cho từng phần của bài.';
    if (href.includes('chua-theo-loi/')) return 'Tra theo bước sai đầu tiên rồi thử một câu cùng dạng.';
    if (href.includes('checklist-thao-tac/')) return 'Thử chuyển kết quả từ nháp sang phiếu và tìm các ô ghi nhầm.';
    if (href.includes('#chon-cau')) return 'Trở về tám dạng câu để chọn lỗi em cần luyện.';
    if (href.startsWith('#cau-')) return 'Đến câu tự làm. Thử giải trên giấy trước khi xem lời giải.';
    if (href.includes('loi-giai.html#') || href.startsWith('#loi-giai-')) return 'Xem lời giải của riêng câu này và so từng bước với bài làm.';
    if (href.startsWith('loi-giai.html')) return 'So từng bước với lời giải sau khi tự làm xong.';
    if (href.startsWith('chua-bai.html#')) return 'Xem lại dấu hiệu sai và câu luyện ứng với lỗi này.';
    if (href.startsWith('chua-bai.html')) return 'Tìm dòng giống với bài làm để biết cần sửa bước nào.';
    if (href.startsWith('kiem-lai.html')) return 'Sau khoảng một tuần, thử lại với dữ kiện mới.';
    if (href.startsWith('sau-chua.html')) return 'Làm câu cùng dạng với lỗi vừa sửa.';
    if (href.startsWith('./index.html#')) return link.closest('.exam-error-guide') ?
      'Thử giải một câu cùng dạng với lỗi này.' : 'Trở lại đúng câu hoặc phần bài vừa làm.';
    if (href.startsWith('./index.html')) return 'Trở về đầu bài để xem lại yêu cầu.';
    return '';
  }

  function show(control) {
    hide();
    timer = setTimeout(() => {
      const box = control.getBoundingClientRect();
      hint.textContent = control.getAttribute('aria-description');
      hint.hidden = false;
      const width = document.documentElement.clientWidth;
      const footer = document.querySelector('#course-presence')?.getBoundingClientRect();
      const bottom = Math.min(innerHeight, footer?.top || innerHeight);
      const left = (box.left + box.right - hint.offsetWidth) / 2;
      const top = box.bottom + 10;
      const above = box.top - hint.offsetHeight - 10;
      hint.style.left = Math.max(12, Math.min(width - hint.offsetWidth - 12, left)) + 'px';
      hint.style.top = (top + hint.offsetHeight < bottom - 10 || above < 10 ? top : Math.max(10, above)) + 'px';
    }, 320);
  }

  for (const control of main.querySelectorAll('[title], a[href], summary')) {
    const description = control.title || control.getAttribute('aria-description') ||
      (control.matches('summary') ? 'Mở hoặc thu gọn riêng lời giải này.' : linkHint(control));
    if (!description) continue;
    control.setAttribute('aria-description', description);
    control.removeAttribute('title');
    control.addEventListener('pointerenter', event => {
      if (event.pointerType === 'mouse') show(control);
    });
    control.addEventListener('pointerleave', hide);
    control.addEventListener('focus', () => {
      if (control.matches(':focus-visible')) show(control);
    });
    control.addEventListener('blur', hide);
  }
  document.addEventListener('keydown', event => { if (event.key === 'Escape') hide(); });
  document.addEventListener('scroll', hide, true);
  document.addEventListener('click', hide, true);
  // A zoom or viewport change may keep the pointer over the same control.
  addEventListener('resize', () => {
    const active = main.querySelector('[aria-description]:is(:hover,:focus-visible)');
    if (active && !hint.hidden) {
      hint.style.left = Math.max(12, Math.min(innerWidth - hint.offsetWidth - 12, hint.offsetLeft)) + 'px';
      hint.style.top = Math.max(10, Math.min(innerHeight - hint.offsetHeight - 10, hint.offsetTop)) + 'px';
    }
  });
  addEventListener('pagehide', hide);
})();
