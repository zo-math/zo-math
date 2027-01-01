/* Shared course utilities; all dates and bank details come from canonical course sources. */
(() => {
  'use strict';
  const info = JSON.parse(document.querySelector('#page-data').textContent).presence;
  const dock = document.querySelector('#course-presence');
  // Reserve its measured height inside the white footer, without a canvas gap.
  const syncDockHeight = () => document.documentElement.style.setProperty('--dock-height', dock.getBoundingClientRect().height + 'px');
  if ('ResizeObserver' in window) new ResizeObserver(syncDockHeight).observe(dock);
  addEventListener('resize', syncDockHeight);
  syncDockHeight();
  const dialog = document.querySelector('#presence-dialog');
  const dialogTitle = document.querySelector('#presence-dialog-title');
  const supportCopy = {"title": "Mời ZO Math một ly trà sữa 🧋", "invitation": "Nếu tài liệu giúp bạn học Toán dễ hơn một chút, tụi mình vui lắm! Một ly trà sữa từ bạn sẽ tiếp sức cho ZO Math soạn thêm bài và chia sẻ miễn phí.", "brand_thought": "Học trong kỉ nguyên trí tuệ nhân tạo, học để tìm lại chính mình.", "course_title": "Ôn toán 2027", "home_lead": ["Bộ tài liệu tự học ", "miễn phí", " giúp học sinh củng cố kiến thức và rèn kĩ năng giải toán để chuẩn bị cho kì thi tốt nghiệp THPT và tuyển sinh vào đại học."], "appearance_swatches": "<label class=\"theme-choice\"><input type=\"radio\" name=\"canvas\" value=\"gray-1\" aria-label=\"Trắng ấm\" checked><span class=\"theme-color\" style=\"--swatch:var(--zo-gray-1)\"></span><span>Trắng ấm</span></label><label class=\"theme-choice\"><input type=\"radio\" name=\"canvas\" value=\"gray-7\" aria-label=\"Xám\"><span class=\"theme-color\" style=\"--swatch:var(--zo-gray-7)\"></span><span>Xám</span></label>", "tea_icon": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"40\" height=\"40\" viewBox=\"0 0 40 40\" role=\"img\" aria-label=\"Ly trà sữa ZO Math\">\n  <path d=\"M24 12l4-8 6-2\" fill=\"none\" stroke=\"#BF4240\" stroke-width=\"3\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>\n  <path d=\"M8 13h24l-2.5 19a5 5 0 0 1-5 4.4h-9a5 5 0 0 1-5-4.4z\" fill=\"#FFE9A9\"/>\n  <path d=\"M9 19c4.5-3 7 .9 11.5.9 4.8 0 7-3.3 10.6-1.3l-1.6 13.4a5 5 0 0 1-5 4.4h-9a5 5 0 0 1-5-4.4z\" fill=\"#FFD968\"/>\n  <path d=\"M8 13h24l-2.5 19a5 5 0 0 1-5 4.4h-9a5 5 0 0 1-5-4.4z\" fill=\"none\" stroke=\"#3E3A35\" stroke-width=\"1.8\" stroke-linejoin=\"round\"/>\n  <rect x=\"6.5\" y=\"10\" width=\"27\" height=\"5\" rx=\"2.5\" fill=\"#F8F5F0\" stroke=\"#3E3A35\" stroke-width=\"1.8\"/>\n  <g fill=\"#3E3A35\">\n    <circle cx=\"15.9\" cy=\"28.4\" r=\"2\"/>\n    <circle cx=\"24.8\" cy=\"27.4\" r=\"2\"/>\n    <circle cx=\"20.3\" cy=\"32.3\" r=\"2\"/>\n  </g>\n</svg>"};
  // Keep the shared header current on pages whose reading content was built earlier.
  const courseLink = document.querySelector('.site-header .global-nav > a:first-child');
  if (courseLink?.textContent.trim() === 'Khóa 2027') {
    courseLink.textContent = supportCopy.course_title;
  }
  // Older readers share this script at assets/course_site_2027/presence.js.
  const brand = document.querySelector('.site-header a.brand');
  if (brand && document.currentScript?.src) {
    brand.href = new URL('../../index.html', document.currentScript.src).href;
    brand.setAttribute('aria-label', 'Trang chủ ZO Math');
  }
  const homeTitle = document.querySelector('.course-home #home-title');
  const oldCourseTitle = 'Ôn thi Toán THPT 2027';
  if (homeTitle?.textContent.trim().replace(/\s+/g, ' ') === oldCourseTitle) {
    const year = homeTitle.querySelector('.home-year, span');
    if (year && homeTitle.firstChild?.nodeType === Node.TEXT_NODE) {
      homeTitle.firstChild.textContent = supportCopy.course_title.slice(0, -year.textContent.length).trimEnd() + '\u00a0';
      year.style.display = 'inline';
      year.style.marginTop = '0';
    } else {
      homeTitle.textContent = supportCopy.course_title;
    }
    document.title = document.title.replace(oldCourseTitle, supportCopy.course_title);
    document.querySelector('.course-section-nav')?.setAttribute('aria-label', 'Trong trang ' + supportCopy.course_title);
    const intro = [...document.querySelectorAll('.course-home p')].find(p => p.textContent.includes(oldCourseTitle));
    if (intro?.firstChild?.nodeType === Node.TEXT_NODE) {
      intro.firstChild.textContent = intro.firstChild.textContent.replace(oldCourseTitle, supportCopy.course_title);
    }
    const video = document.querySelector('.home-youtube-launch[aria-label]');
    if (video) video.setAttribute('aria-label', video.getAttribute('aria-label').replace(oldCourseTitle, supportCopy.course_title));
  }
  const homeLead = document.querySelector('.course-home .exam-hero .hero-lead');
  if (homeLead) {
    const [before, emphasis, after] = supportCopy.home_lead;
    if (homeLead.textContent.trim() !== before + emphasis + after) {
      const bold = document.createElement('strong');
      bold.textContent = emphasis;
      homeLead.replaceChildren(before, bold, after);
    }
  }
  const introPoster = document.querySelector('.course-home .home-youtube-launch img');
  if (introPoster?.getAttribute('src')?.endsWith('/80f0f970f88e_gioi_thieu_khoa_hoc_2027_ban_01.png')) {
    introPoster.src = 'assets/video/gioi_thieu_khoa_hoc_2027_ban_01.png';
  }
  const supportTitle = supportCopy.title.replace(/\s*🧋$/u, '');
  function createTeaIcon() {
    const icon = document.createElement('span');
    icon.className = 'presence-tea-icon';
    icon.setAttribute('aria-hidden', 'true');
    icon.innerHTML = supportCopy.tea_icon;
    return icon;
  }
  const dialogTeaIcon = createTeaIcon();
  dialogTitle.replaceChildren(supportTitle, dialogTeaIcon);
  document.querySelectorAll('.support-content > #r1-support-title').forEach(title => {
    title.replaceChildren(supportTitle, createTeaIcon());
  });
  dialog.querySelector('[data-presence-panel="support"] > p').textContent = supportCopy.invitation;
  const thought = document.createElement('div');
  thought.className = 'presence-brand-thought';
  const motto = document.createElement('p');
  motto.className = 'presence-brand-motto';
  const clauses = supportCopy.brand_thought.match(/^(.+?,) (.+)$/u);
  if (clauses) {
    const continuation = document.createElement('span');
    continuation.textContent = clauses[2];
    motto.append(clauses[1], ' ', continuation);
  } else {
    motto.textContent = supportCopy.brand_thought;
  }
  thought.append(motto);
  dock.prepend(thought);
  const supportButton = dock.querySelector('.presence-support');
  const teaIcon = createTeaIcon();
  teaIcon.querySelector('svg').insertAdjacentHTML('afterbegin', `<defs>
    <filter id="presence-qr-red" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
      <feComponentTransfer in="SourceGraphic" result="lightModules">
        <feFuncR type="linear" slope="-1" intercept="1"/>
        <feFuncG type="linear" slope="-1" intercept="1"/>
        <feFuncB type="linear" slope="-1" intercept="1"/>
      </feComponentTransfer>
      <feFlood flood-color="var(--zo-red-5)" result="brandRed"/>
      <feBlend in="lightModules" in2="brandRed" mode="screen"/>
    </filter>
  </defs>`);
  supportButton.querySelector('.presence-support-label').replaceWith(teaIcon);
  supportButton.title = supportTitle;
  const target = Date.parse(info.target);
  const auto = document.querySelector('#exam-auto');
  let returnFocus = null;
  let running = true;
  let frozen = null;
  const appearanceKey = 'zomath:website-2027:appearance';
  const themeOptions = dialog.querySelector('.theme-options');
  // Keep the current palette on previously rendered pages as well.
  themeOptions.querySelectorAll('.theme-choice').forEach(option => option.remove());
  themeOptions.insertAdjacentHTML('beforeend', supportCopy.appearance_swatches);
  if (!dialog.querySelector('#grayscale')) {
    themeOptions.insertAdjacentHTML('afterend', '<label class="exam-auto"><input type="checkbox" id="grayscale"> Sắc xám</label>');
  }
  const grayscale = dialog.querySelector('#grayscale');
  const canvasOptions = [...themeOptions.querySelectorAll('input[name="canvas"]')];
  const allowedCanvases = canvasOptions.map(input => input.value);
  const defaultCanvas = 'gray-1';
  let appearance = {canvas: defaultCanvas, grayscale: false};
  try {
    const stored = JSON.parse(localStorage.getItem(appearanceKey));
    appearance.grayscale = stored?.grayscale === true;
    if (stored?.canvas === 'aqua-splash') {
      // Apply the replacement even when the browser permits reads but blocks writes.
      appearance.canvas = 'gray-1';
      localStorage.setItem(appearanceKey, JSON.stringify({...stored, canvas: appearance.canvas}));
    } else if (['gray-3', 'gray-4'].includes(stored?.canvas)) {
      appearance.canvas = 'gray-7';
      localStorage.setItem(appearanceKey, JSON.stringify({...stored, canvas: appearance.canvas}));
    } else if (allowedCanvases.includes(stored?.canvas)) {
      appearance.canvas = stored.canvas;
    }
  } catch (_) {}
  function applyAppearance() {
    document.documentElement.dataset.zoCanvas = appearance.canvas;
    document.documentElement.style.setProperty('--canvas', 'var(--zo-' + appearance.canvas + ')');
    document.documentElement.classList.toggle('monochrome', appearance.grayscale);
    canvasOptions.forEach(input => { input.checked = input.value === appearance.canvas; });
    grayscale.checked = appearance.grayscale;
  }
  applyAppearance();
  [...canvasOptions, grayscale].forEach(input => input.addEventListener('change', () => {
    appearance = {canvas: canvasOptions.find(option => option.checked)?.value || defaultCanvas,
                  grayscale: grayscale.checked};
    applyAppearance();
    try { localStorage.setItem(appearanceKey, JSON.stringify(appearance)); } catch (_) {}
  }));
  const study = document.querySelector('#mobile-contents');
  const save = document.querySelector('#mobile-save');
  if (study) dock.querySelector('.presence-study-tools').append(study);
  if (save) dock.querySelector('.presence-save').append(save);
  if (study) document.querySelector('.mobile-reader-bar').hidden = true;

  const compactClock = dock.querySelector('.presence-time');
  const largeClock = document.querySelector('.course-home #exam-hero-clock .exam-readout');
  if (largeClock) {
    const header = document.querySelector('.site-header');
    let pendingFrame = false;
    function syncClockVisibility() {
      pendingFrame = false;
      const rect = largeClock.getBoundingClientRect();
      const top = Math.max(0, header.getBoundingClientRect().bottom);
      const bottom = Math.min(innerHeight, dock.getBoundingClientRect().top);
      const visibleHeight = Math.max(0, Math.min(rect.bottom, bottom) - Math.max(rect.top, top));
      const visibleWidth = Math.max(0, Math.min(rect.right, innerWidth) - Math.max(rect.left, 0));
      // Keep the compact clock until its larger counterpart can actually be read.
      const visible = rect.height > 0 && rect.width > 0 &&
        visibleHeight >= rect.height * .9 && visibleWidth >= rect.width * .9 &&
        !compactClock.contains(document.activeElement);
      dock.classList.toggle('home-clock-in-view', visible);
      compactClock.inert = visible;
      if (visible) compactClock.setAttribute('aria-hidden', 'true');
      else compactClock.removeAttribute('aria-hidden');
    }
    function queueClockVisibility() {
      if (!pendingFrame) {
        pendingFrame = true;
        requestAnimationFrame(syncClockVisibility);
      }
    }
    addEventListener('scroll', queueClockVisibility, {passive:true});
    addEventListener('resize', queueClockVisibility);
    addEventListener('pageshow', queueClockVisibility);
    compactClock.addEventListener('focusout', queueClockVisibility);
    if ('ResizeObserver' in window) {
      const observer = new ResizeObserver(queueClockVisibility);
      [largeClock, header, dock].forEach(element => observer.observe(element));
    }
    document.fonts?.ready.then(queueClockVisibility);
    queueClockVisibility();
  }

  function update() {
    const stamp = running ? Date.now() : frozen;
    const seconds = Math.max(0, Math.ceil((target - stamp) / 1000));
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor(seconds % 86400 / 3600);
    const minutes = Math.floor(seconds % 3600 / 60);
    const remainder = seconds % 60;
    for (const [selector,value] of [['days',days],['hours',String(hours).padStart(2,'0')],['minutes',String(minutes).padStart(2,'0')],['seconds',String(remainder).padStart(2,'0')]]) {
      document.querySelectorAll('[data-'+selector+']').forEach(n => { n.textContent = value; });
    }
    document.querySelectorAll('.exam-readout').forEach(n => {
      n.setAttribute('aria-label', `Còn ${days} ngày, ${hours} giờ, ${minutes} phút, ${remainder} giây đến ngày thi tạm tính${running ? '' : '; đã tạm dừng cập nhật'}`);
    });
    compactClock.setAttribute('aria-label', `Còn ${days} ngày, ${hours} giờ, ${minutes} phút, ${remainder} giây đến ngày thi tạm tính${running ? '' : '; đã tạm dừng cập nhật'}. Ngày thi và tùy chọn đồng hồ`);
    document.querySelectorAll('.exam-paused').forEach(n => { n.hidden = running; });
    if (seconds === 0) {
      document.querySelectorAll('.presence-count').forEach(n => { n.textContent = 'Đã đến ngày tạm tính'; });
      document.querySelectorAll('.exam-reference > span').forEach(n => { n.textContent = 'Đã đến ngày tạm tính'; });
    }
  }
  auto.addEventListener('change', () => {
    running = auto.checked;
    frozen = running ? null : Date.now();
    update();
  });
  if (Number.isFinite(target) && info.status === 'reference') {
    update();
    setInterval(() => { if (running && !document.hidden) update(); }, 1000);
    addEventListener('pageshow', update);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) update(); });
  } else {
    dock.querySelector('.presence-count').textContent = 'Chưa có ngày thi';
    auto.disabled = true;
  }

  document.querySelectorAll('[data-open-presence]').forEach(button => button.addEventListener('click', () => {
    returnFocus = button;
    const name = button.dataset.openPresence;
    dialog.querySelectorAll('[data-presence-panel]').forEach(n => { n.hidden = n.dataset.presencePanel !== name; });
    if (name === 'support') {
      dialogTitle.replaceChildren(supportTitle, dialogTeaIcon);
    } else {
      dialogTitle.textContent = name === 'timer' ? 'Ngày thi Toán 2027' : 'Tùy chọn giao diện';
    }
    document.querySelector('.presence-copy-status').textContent = '';
    update();
    dialog.showModal();
  }));
  dialog.querySelector('[data-close-presence]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', e => {
    if (e.target !== dialog) return;
    const r = dialog.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.close();
  });
  dialog.addEventListener('close', () => returnFocus?.focus({preventScroll:true}));
  document.querySelector('[data-copy-account]').addEventListener('click', async () => {
    const status = document.querySelector('.presence-copy-status');
    try {
      await navigator.clipboard.writeText(info.account);
      status.textContent = 'Đã sao chép số tài khoản ' + info.account + '.';
    } catch (_) {
      status.textContent = 'Chưa sao chép được. Số tài khoản: ' + info.account;
    }
  });
})();
