/* Browser-local study state. No analytics or account tracking. */
(() => {
  'use strict';
  const data = JSON.parse(document.querySelector('#page-data').textContent);
  const catalog = data.catalog || [];
  if (document.body.dataset.page === 'home' && (new URLSearchParams(location.search).has('intent') || ['#chuyen-de','#hoc-lieu-hien-co'].includes(location.hash))) {
    location.replace('chuyen-de.html' + location.search + '#chuyen-de'); return;
  }
  const storageKey = 'zomath:course-2027:study-v1';
  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => [...root.querySelectorAll(s)];
  const courseIcons = {"pdfDownload": "<svg class=\"icon\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.65\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M12 3v12m-5-5 5 5 5-5M3 15v6h18v-6\"/></svg>"};
/* zo-section-style course-tooltip-behavior */
  const iconControls = '.icon-button, .header-saved, .reader-outline-toggle, .zo-full-text-toggle, .zo-page-navigation > a, #mobile-save, .nav-course-identity[tabindex]';
  const answerControls = 'a.zo-answer-action, summary.zo-answer-action, .reader-content a[href^="#"]';
  const iconHint = document.createElement('span');
  iconHint.className = 'zo-icon-hint';
  iconHint.hidden = true;
  iconHint.setAttribute('aria-hidden', 'true');
  let hintControl;
  let hintTimer;

  function compactIcon(target) {
    const control = target.closest(`${iconControls}, ${answerControls}`);
    if (!control || control.matches(':disabled, [aria-disabled="true"]')) return null;
    if (control.matches(iconControls)) return control;
    if (getComputedStyle(control).fontSize !== '0px') return null;
    control.classList.add('zo-icon-answer');
    return control;
  }

  function hideIconHint() {
    clearTimeout(hintTimer);
    iconHint.hidden = true;
    hintControl = null;
  }

  function tooltipControl(target) {
    const titled = target.closest('[title], [data-course-tooltip]');
    if (titled instanceof HTMLElement && titled.hasAttribute('title')) {
      const title = titled.getAttribute('title').trim();
      titled.removeAttribute('title');
      if (title) {
        titled.dataset.courseTooltip = title;
        if (titled.matches(iconControls) && !titled.hasAttribute('aria-label')) {
          titled.setAttribute('aria-label', title);
        }
        if (!titled.hasAttribute('aria-description') && title !== titled.getAttribute('aria-label')) {
          titled.setAttribute('aria-description', title);
        }
      } else {
        delete titled.dataset.courseTooltip;
      }
    }
    return titled instanceof HTMLElement && titled.dataset.courseTooltip ? titled : compactIcon(target);
  }

  function showIconHint(control, delay) {
    if (!control || control === hintControl) return;
    hideIconHint();
    const label = control.dataset.courseTooltip || control.getAttribute('aria-label') || control.textContent.trim();
    if (!label || label === '×') return;
    hintControl = control;
    hintTimer = setTimeout(() => {
      if (!control.getClientRects().length) return hideIconHint();
      (control.closest('dialog[open]') || document.body).append(iconHint);
      iconHint.textContent = label;
      iconHint.hidden = false;
      const anchor = control.getBoundingClientRect();
      const {width, height} = iconHint.getBoundingClientRect();
      const edge = 8;
      const viewport = document.documentElement;
      const left = Math.max(edge, Math.min((anchor.left + anchor.right - width) / 2, viewport.clientWidth - width - edge));
      const below = anchor.bottom + 6;
      const top = below + height <= viewport.clientHeight - edge ? below : Math.max(edge, anchor.top - height - 6);
      iconHint.style.left = `${left}px`;
      iconHint.style.top = `${top}px`;
    }, delay);
  }

  let keyboardHints = false;
  document.addEventListener('keydown', () => { keyboardHints = true; }, true);
  document.addEventListener('pointerdown', () => {
    keyboardHints = false;
    hideIconHint();
  }, true);
  document.addEventListener('pointerover', event => {
    if (event.pointerType === 'mouse' || event.pointerType === 'pen') showIconHint(tooltipControl(event.target), 250);
  });
  document.addEventListener('pointerout', event => {
    if (hintControl?.contains(event.target) && !hintControl.contains(event.relatedTarget)) hideIconHint();
  });
  document.addEventListener('focusin', event => {
    if (keyboardHints && event.target.matches(':focus-visible')) showIconHint(tooltipControl(event.target), 0);
  });
  document.addEventListener('focusout', event => {
    if (event.target === hintControl) hideIconHint();
  });
  document.addEventListener('click', hideIconHint, true);
  document.addEventListener('scroll', hideIconHint, {capture: true, passive: true});
  window.addEventListener('resize', hideIconHint);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') hideIconHint();
  });
/* /zo-section-style */

  const clean = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();
  const escape = (s) => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function readingUrl(course, record, resume = false) {
    const query = new URLSearchParams();
    if (resume) query.set('resume', '1');
    if (record.view === 'toan-van') query.set('view', 'toan-van');
    return course.url + (query.size ? '?' + query : '') + (record.target ? '#' + encodeURIComponent(record.target) : '');
  }
  let state = {bookmarks: [], recent: null};
  // Scroll updates must never write a tab's snapshot of the bookmarks.
  const recentKey = storageKey + ':recent';
  function readBookmarks() {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    return Array.isArray(saved?.bookmarks) ? saved : {bookmarks: [], recent: null};
  }
  try {
    state = readBookmarks();
    const recent = localStorage.getItem(recentKey);
    if (recent !== null) state.recent = JSON.parse(recent);
  } catch (_) { /* The page remains usable with in-memory state. */ }
  let toastTimer;
  function toast(message) {
    const node = $('.toast');
    node.textContent = message; node.hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(() => node.hidden = true, 3500);
  }
  function persistRecent() {
    try { localStorage.setItem(recentKey, JSON.stringify(state.recent)); }
    catch (_) { /* Keep the reading position in memory. */ }
  }
  const sameMark = (a,b) => a.id === b.id && a.kind === b.kind && a.target === b.target;
  function setMark(mark, add) {
    let saved;
    try { saved = readBookmarks(); } catch (_) { /* Use local state below. */ }
    const marks = (saved || state).bookmarks.filter(b => !sameMark(b, mark));
    if (add) marks.unshift(mark);
    state.bookmarks = marks;
    try {
      if (saved) {
        localStorage.setItem(storageKey, JSON.stringify({...saved, bookmarks: marks}));
        return true;
      }
    } catch (_) { /* Storage blocked or full. */ }
    toast('Trình duyệt chưa cho phép lưu trên máy. Dấu lưu chỉ giữ trong lần mở này.');
    return false;
  }
  let syncView = () => {};
  function syncMarks() {
    try { state.bookmarks = readBookmarks().bookmarks; } catch (_) { return; }
    updateBadges();
    syncView();
  }
  window.addEventListener('storage', e => {
    if (e.key === storageKey || e.key === null) syncMarks();
  });
  window.addEventListener('pageshow', e => { if (e.persisted) syncMarks(); });
  function updateBadges() {
    $$('.saved-count').forEach(n => {n.textContent = state.bookmarks.length; n.hidden = !state.bookmarks.length;});
    $$('[data-save]').forEach(button => {
      const saved = state.bookmarks.some(b => b.id === button.dataset.save && b.kind === 'course');
      const p = catalog.find(p => p.id === button.dataset.save);
      button.setAttribute('aria-pressed', String(saved));
      button.setAttribute('aria-label', (saved ? 'Bỏ lưu chuyên đề ' : 'Lưu chuyên đề ') + (p?.title || ''));
    });
  }
  $$('[data-save]').forEach(button => button.addEventListener('click', () => {
    const p = catalog.find(p => p.id === button.dataset.save);
    const add = button.getAttribute('aria-pressed') !== 'true';
    if (setMark({id:p.id, kind:'course', title:p.title, code:p.code, url:p.url, label:'Chuyên đề'}, add))
      toast(add ? 'Đã lưu chuyên đề. Mở “Đã lưu” để tìm lại.' : 'Đã bỏ lưu chuyên đề.');
    updateBadges();
  }));
  updateBadges();

  if (document.body.dataset.page === 'topics') {
    const search = $('#course-search');
    const strand = $('#course-strand');
    const strandToggle = strand.querySelector('summary');
    const strandPanel = strand.querySelector('.catalog-strand-options');
    const strandOptions = strand.querySelectorAll('[data-strand]');
    const cards = $$('.course-card');
    let filter = 'all';

    function selectStrand(option) {
      filter = option.dataset.strand;
      strandToggle.querySelector('span').textContent = option.textContent;
      strandOptions.forEach(item => item.setAttribute('aria-pressed', String(item === option)));
      strand.open = false;
    }
    function filterCards() {
      const query = clean(search.value.trim());
      let count = 0;
      cards.forEach(card => {
        const p = catalog.find(p => p.id === card.dataset.course);
        const haystack = clean([p.title, p.summary, p.code, card.dataset.searchExtra].filter(Boolean).join(' '));
        const matches = query === 'mot' && card.dataset.searchExtra
          ? clean(card.dataset.searchExtra).split(/\s+/).includes(query)
          : haystack.includes(query);
        const visible = (filter === 'all' || p.group === filter) && matches;
        card.hidden = !visible; if (visible) count++;
      });
      $$('.topic-strand').forEach(group => { group.hidden = !Array.from(group.querySelectorAll('.course-card')).some(card => !card.hidden); });
      $$('.catalog-note-geometry').forEach(group => { group.hidden = !group.querySelector('.topic-card:not([hidden])'); });
      $$('.topic-strand .catalog-note-heading > .catalog-note-help').forEach(help => { help.hidden = Boolean(query); });
      const emptyHelp = $('#catalog-empty-help');
      if (emptyHelp) {
        emptyHelp.textContent = filter === 'all'
          ? 'Thử từ khóa ngắn hơn, chẳng hạn “trung vị”.'
          : 'Chọn “Tất cả các mạch” để tìm từ khóa này trong cả danh mục.';
      }
      $('#filter-status').textContent = count ? 'Tìm thấy ' + count + ' chuyên đề' : '';
      $('#filter-status').classList.toggle('visually-hidden', !query && filter === 'all');
      $('#no-courses').hidden = count !== 0;
    }
    search.addEventListener('input', filterCards);
    strandOptions.forEach(option => option.addEventListener('click', () => {
      selectStrand(option);
      filterCards();
      strandToggle.focus();
    }));
    strand.addEventListener('keydown', event => {
      if (event.key !== 'Escape' || !strand.open) return;
      event.preventDefault();
      strand.open = false;
      strandToggle.focus();
    });
    function fitStrandPanel() {
      if (!strand.open) return;
      const footerTop = $('#course-presence')?.getBoundingClientRect().top ?? window.innerHeight;
      const space = Math.min(footerTop, window.innerHeight) - strandPanel.getBoundingClientRect().top;
      strandPanel.style.setProperty('--catalog-strand-room', `${Math.max(0, space - 8)}px`);
    }
    strand.addEventListener('toggle', fitStrandPanel);
    window.addEventListener('resize', fitStrandPanel);
    window.addEventListener('scroll', fitStrandPanel, {passive: true});
    document.addEventListener('click', event => {
      if (strand.open && !strand.contains(event.target)) strand.open = false;
    });
    $('#clear-search').addEventListener('click', () => {
      selectStrand(strandOptions[0]);
      search.value = '';
      filterCards();
      search.focus();
    });
    filterCards();
  }
  if ($('#recent-reading') && state.recent && catalog.some(p => p.id === state.recent.id)) {
      const r = state.recent, p = catalog.find(p => p.id === r.id);
      const target = r.target || 'tong-quan';
      const recent = $('#recent-reading');
      const href = escape(readingUrl(p,{...r,target},true));
      const position = `${escape(p.title)} · ${escape(r.label)}`;
      recent.innerHTML = recent.classList.contains('catalog-resume')
        ? `<a href="${href}"><span>Đọc tiếp <span aria-hidden="true">→</span></span><strong>${position}</strong></a>`
        : `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg><div><small>VỊ TRÍ ĐỌC GẦN NHẤT</small><strong>${position}</strong></div><a href="${href}">Tiếp tục đọc <span aria-hidden="true">→</span></a>`;
      recent.hidden = false;
      const dismiss = document.createElement('button'); dismiss.className='icon-button'; dismiss.textContent='×';
      dismiss.setAttribute('aria-label','Bỏ vị trí đọc gần nhất');
      dismiss.addEventListener('click', () => {state.recent=null;persistRecent();recent.hidden=true;});
      recent.append(dismiss);
    }

  if (document.body.dataset.page === 'saved') {
    function savedCourse(bookmark) {
      const course = catalog.find(p => p.id === bookmark.id);
      if (course) return course;
      // The public saved page may predate a newly released specialist page.
      // Recover its canonical route from the locally saved package ID.
      if (!/^(?:d0|r\d+_g\d+)$/.test(bookmark.id) || !bookmark.title) return null;
      return {title: bookmark.title, url: `../../hoc_lieu/${bookmark.id}/index.html`};
    }
    function renderSaved() {
      const list = $('#saved-list'); list.replaceChildren();
      state.bookmarks.forEach(b => {
        const p = savedCourse(b);
        if (!p) return;
        const item = document.createElement('article'); item.className = 'saved-item';
        const a = document.createElement('a'); a.className = 'saved-item-link';
        a.href = readingUrl(p,b);
        a.innerHTML = `<small>${b.kind === 'course' ? 'CHUYÊN ĐỀ' : 'VỊ TRÍ ĐỌC'}</small><h2>${escape(p.title)}</h2><p>${escape(b.label)}</p>`;
        const remove = document.createElement('button'); remove.textContent = 'Bỏ lưu';
        remove.setAttribute('aria-label', `Bỏ lưu ${p.title} · ${b.label}`);
        remove.addEventListener('click', () => {
          if (setMark(b, false)) toast('Đã bỏ dấu lưu.');
          renderSaved(); updateBadges();
        });
        item.append(a, remove); list.append(item);
      });
      $('#saved-empty').hidden = list.children.length > 0;
    }
    syncView = renderSaved;
    renderSaved();
  }

  if (document.body.dataset.page !== 'reader') return;
  const p = data.course;
  const root = $('.reader-content');
  const readerNav = $('.lesson-nav');
  const courseGroup = /^r(\d+)_g\d+$/i.exec(p.id);
  const pdfDownloadsPaused = p.id === 'd0' || Boolean(courseGroup && (true || Number(courseGroup[1]) >= 2));
  if (pdfDownloadsPaused) applyPdfDownloadNotice(root, readerNav);
  if (['r3_g01', 'r1_g01', 'r1_g02', 'r1_g03', 'r1_g04', 'r1_g05', 'r2_g01', 'r2_g02', 'r3_g02', 'r3_g03', 'r3_g04', 'r3_g05', 'r3_g06', 'r3_g07', 'r3_g08', 'r3_g09', 'r3_g10', 'r3_g11', 'r3_g12', 'r3_g13', 'r3_g14', 'r3_g15', 'r3_g16', 'r3_g17', 'r3_g18', 'r3_g19', 'r4_g01', 'r4_g02', 'r4_g03', 'r4_g04', 'r4_g05', 'r4_g06', 'r5_g01', 'r5_g02', 'r5_g03', 'r5_g04', 'r5_g05', 'r5_g06', 'r5_g07', 'r5_g08', 'r5_g09', 'r6_g01', 'r6_g02', 'r6_g03', 'r6_g04'].includes(p.id)) {
    for (const id of ['nguon', 'tai-tai-lieu', 'toan-van']) {
      const link = $(`:scope > a[data-view="${id}"]`, readerNav);
      if (link) readerNav.append(link);
    }
  }

  function applyPdfDownloadNotice(reader, nav) {
    const id = 'tai-tai-lieu';
    let section = document.getElementById(id);
    if (!section) {
      section = document.createElement('section');
      section.id = id;
      section.className = 'level2';
      reader.append(section);
    }
    section.innerHTML = '<div class="reading-region"><h2 data-anchor-id="tai-tai-lieu">Tải PDF</h2><p>Chuyên đề này chưa có PDF để tải.</p></div>';

    if (p.id === 'd0') $('p', section).textContent = 'Bài khảo sát này chưa có PDF để tải.';
    let link = $('a[data-view="tai-tai-lieu"]', nav);
    if (!link) {
      link = document.createElement('a');
      link.href = '#'+id;
      link.dataset.view = id;
      const references = $('a[data-view="nguon"]', nav);
      if (references) references.before(link);
      else nav.append(link);
    }
    link.setAttribute('aria-label', 'Tải PDF — Chưa có PDF');
    link.title = 'Chưa có PDF';
    link.innerHTML = courseIcons.pdfDownload + '<span>Tải PDF<small class="nav-pdf-status">Chưa có PDF</small></span>';
  }

  if (p.id === 'r1_g01' || p.id === 'r1_g02') {
    for (const summary of $$('.zo-learning-video > summary', root)) {
      const title = summary.textContent.trim().replace(/^Video:\s*/iu, '');
      const icon = document.createElement('span');
      icon.className = 'zo-video-play-icon';
      icon.setAttribute('aria-hidden', 'true');
      summary.classList.add('zo-video-card-title');
      summary.replaceChildren(icon, title);
    }
  }
  if (['r6_g05','r6_g06','r6_g07','r7_g01','r7_g02','r7_g03','r7_g04','r7_g05','r8_g01','r8_g02','r8_g03','r8_g04','r8_g05','r8_g06'].includes(p.id)) {
    // Keep the approved reading order even without a downloadable PDF.
    for (const key of ['nguon', 'tai-tai-lieu', 'toan-van']) {
      const link = $('a[data-view="' + key + '"]', readerNav);
      if (link?.parentElement === readerNav) readerNav.append(link);
    }
  }
  const overview = $('#tong-quan');
  const overviewOutlineStart = $('[data-zo-overview-outline]', overview);
  const overviewHome = overview.nextElementSibling;
  const fullTextOverview = overview.querySelector('#overview-introduction[data-reading-scale]') || (['r4_g02','r4_g03','r4_g04','r4_g05','r4_g06','r5_g01','r5_g02','r5_g03','r5_g04','r5_g05','r5_g06','r5_g07','r5_g08','r5_g09','r6_g01','r6_g02','r6_g03','r6_g04','r6_g05','r6_g06','r6_g07','r7_g01','r7_g02','r7_g03','r7_g04','r7_g05','r8_g01','r8_g02','r8_g03','r8_g04','r8_g05','r8_g06'].includes(p.id) && overview.querySelector('#overview-introduction[data-zo-full-text-overview="true"]'))
    ? $('#bat-dau > .reading-region', root) : null;
  const tabOverview = overview.querySelector('[data-zo-full-text-overview="true"]');
  // Opt in only after this topic's existing overview and all cards are reviewed.
  const assembleLegacyOverview = Boolean(tabOverview && ['R1-G01', 'R1-G02', 'R1-G03', 'R1-G04', 'R1-G05', 'R2-G01', 'R2-G02', 'R3-G02', 'R3-G03', 'R3-G04', 'R3-G05', 'R3-G06', 'R3-G07','R3-G08','R3-G09','R3-G10','R3-G11','R3-G12','R3-G13','R3-G14','R3-G15','R3-G16','R3-G17','R3-G18','R3-G19','R4-G01','R4-G02','R4-G03','R4-G04','R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G05','R6-G06','R6-G07','R7-G01','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code));
  if (assembleLegacyOverview) {
    root.classList.add('zo-assembled-text');
    // Internal route history already restores our own reading position.
    history.scrollRestoration = 'manual';
  }
  if (tabOverview) {
    const tabSections = $$('.lesson-nav > a[data-view]').map(link => {
      const id = link.dataset.view === 'tong-quan' ? 'bat-dau' : link.dataset.view;
      return document.getElementById(id);
    }).filter(section => section?.parentElement === root);
    root.append(...tabSections);
  }
  const topicOverview = p.id !== 'd0';
  const overviewLayout = 'orientation-12';
  const overviewAliases = data.overviewAliases || {};
  const sections = [...root.children].filter(n => n.id);
  const fromDiagnostic = new URLSearchParams(location.search);
  const diagnosticDetour = fromDiagnostic.get('r1-return-page') === 'd0'
    && /^doi-chieu-(?:minh-hoa|r[1-8]-0[1-3])$/.test(fromDiagnostic.get('r1-return') || '');
  // D0 has one picker and one question in progress. Full text shares the
  // original question/answer nodes, so a bookmark never points at a clone.
  function prepareDiagnostic(nav) {
    const prep = $('#khai-bao-pham-vi', root);
    const survey = $('#khao-sat', root);
    const review = $('#doc-ket-qua', root);
    const start = $('#chọn-câu-khảo-sát .reading-region', prep);
    const reviewStart = $(':scope > .reading-region', review);
    const reviewLink = $('[data-view="doc-ket-qua"]', readerNav);
    const pickLink = $('[data-view="khai-bao-pham-vi"]', readerNav);
    const answers = $$('details[id^="doi-chieu-"]', root);
    const make = (tag, cls, text) => {
      const node = document.createElement(tag);
      if (cls) node.className = cls;
      if (text) node.textContent = text;
      return node;
    };
    function link(href, label, cls = 'button text') {
      const anchor = make('a', cls, label);
      anchor.href = href;
      return anchor;
    }
    for (const anchor of $$('a[href$="#hoc-lieu-hien-co"]', root)) anchor.href = nav.catalog;
    const intro = $(':scope > .reading-region', prep);
    const prompt = $('p', intro);
    prompt.append(' ', $('p', start).textContent);
    $('p', start).replaceWith(prompt);
    intro.hidden = true;
    for (const id of ['ghi-bài-làm-thế-nào', 'vi-du-gia-lap']) {
      const section = document.getElementById(id);
      const panel = make('details', 'd0-help');
      const title = $('h3', section);
      panel.append(make('summary', '', nodeText(title)));
      title.remove();
      section.before(panel);
      panel.append(section);
    }
    $('#doi-chieu-minh-hoa summary', prep).textContent = 'Đối chiếu Bài 00';
    const index = make('nav', 'd0-picker');
    index.setAttribute('aria-label', 'Chọn câu theo mạch');
    start.append(index);
    const answerIndex = make('nav', 'd0-picker');
    answerIndex.setAttribute('aria-label', 'Chọn bài để đối chiếu');
    reviewStart.append(answerIndex);
    const strands = make('nav', 'd0-strands');
    strands.setAttribute('aria-label', 'Chuyên đề theo mạch');
    $('.d0-data-table', root.querySelector('#chon-mach')).replaceWith(strands);
    strands.after($('.d0-live-materials', root));
    const groups = [];
    const pairs = [];
    for (const {title, anchor, url, count} of nav.strands) {
      const strand = document.getElementById(anchor);
      $('h3', strand).textContent = title;
      const topic = link(url, '', 'd0-choice');
      topic.append(make('span', '', title));
      topic.append(make('small', '', count + ' chuyên đề'));
      if (count) strands.append(topic);
      const group = make('details', 'd0-group');
      group.id = 'chon-' + anchor;
      group.name = 'd0-questions';
      const tasks = $$('.d0-primary-task', strand);
      const range = tasks.map(task => nodeText($('h4', task)).split(' — ')[0].slice(-2));
      const heading = make('summary');
      heading.append(make('small', '', 'Bài ' + range[0] + ' – ' + range.at(-1)), make('span', '', title));
      group.append(heading);
      const lookup = make('details', 'd0-group');
      lookup.name = 'd0-answers';
      lookup.append(heading.cloneNode(true));
      groups.push({strand, group, lookup});
      for (const question of tasks) {
        const row = question.parentElement;
        const action = $('a[href^="#doi-chieu-"]', row);
        const answer = document.getElementById(action.hash.slice(1));
        const name = nodeText($('h4', question));
        const number = name.split(' — ')[0];
        const grade = nodeText($('.d0-task-meta p', question)).match(/Lớp \d+/u)?.[0];
        const pick = link('#' + question.id, '', 'd0-choice');
        pick.append(make('small', '', number), make('span', '', name.slice(number.length + 3)));
        if (grade) pick.append(make('small', '', grade));
        group.append(pick);
        const check = pick.cloneNode(true);
        check.href = '#' + answer.id;
        lookup.append(check);

        // Keep the authored pair as the sole action in each direction.
        const actions = make('nav', 'd0-actions');
        action.parentElement.replaceWith(actions);
        action.className = 'button primary';
        action.textContent = 'Đối chiếu ' + number;
        actions.append(action, link('#' + group.id, 'Chọn câu khác'));
        const back = $('a[href="#' + question.id + '"]', answer);
        const returns = make('nav', 'd0-actions');
        back.parentElement.replaceWith(returns);
        back.className = 'button secondary';
        back.textContent = 'Xem lại đề ' + number;
        returns.append(back, link('#' + group.id, 'Chọn câu khác'), link('#chon-mach', 'Chọn mạch ôn'));
        pairs.push({row, question, answer, group, lookup, action});
      }
      index.append(group);
      answerIndex.append(lookup);
    }
    $('.r1-section-toc', survey)?.remove();
    for (const answer of answers) {
      answer.name = 'd0-solutions';
      for (const ref of $$('a[href*="/index.html#"]', answer)) {
        ref.textContent = ref.textContent.replace(/\s*→$/, '');
        ref.classList.add('d0-study');
        ref.closest('p').classList.add('d0-study-line');
      }
    }
    return (target, view) => {
      const full = view === 'toan-van';
      const node = document.getElementById(target);
      const active = pairs.find(pair => pair.question.contains(node) || pair.answer.contains(node));
      // Only a deliberate link to an answer may reveal it on navigation.
      // The normal reader opens that target after it makes its section visible.
      for (const answer of answers) answer.open = false;
      for (const help of $$('.d0-help', prep)) help.open = help.contains(node);
      for (const {strand, group, lookup} of groups) {
        group.open = group.contains(node);
        lookup.open = lookup.contains(node);
        strand.hidden = !full && !strand.contains(node);
        $('h3', strand).hidden = !full && !!active;
      }
      $(':scope > .reading-region', survey).hidden = !full;
      for (const pair of pairs) {
        pair.row.hidden = !full && !!active && active !== pair;
        pair.answer.hidden = !full && active !== pair;
      }
      reviewStart.hidden = !full && !!active;
      answerIndex.hidden = full;
      $('#ghi-điều-em-nhận-ra', review).hidden = !full && target !== 'ghi-điều-em-nhận-ra';
      reviewLink.href = view === 'khao-sat' && active ? active.action.hash : '#doc-ket-qua';
      if (view === 'khao-sat') pickLink.setAttribute('aria-current', 'page');
      for (const ref of $$('.d0-study', root)) {
        const url = new URL(ref.href);
        url.searchParams.set('r1-return-view', full ? 'toan-van' : sectionFor(ref.closest('details').id));
        ref.href = url.href;
      }
    };
  }
  const diagnostic = p.id === 'd0' && data.diagnosticNavigation?.strands[0]?.anchor
    ? prepareDiagnostic(data.diagnosticNavigation) : null;
  if (p.id === 'd0') {
    // A diagnostic review may lead to any local topic.
    const lessonLibrary = new URL('../', location.href);
    for (const link of $$('details[id^="doi-chieu-"] a[href]', root)) {
      const url = new URL(link.href);
      if (url.origin !== lessonLibrary.origin || !url.hash
          || !url.pathname.startsWith(lessonLibrary.pathname)
          || !/^r[1-8]_g\d{2}\/index\.html$/.test(url.pathname.slice(lessonLibrary.pathname.length))) continue;
      const answer = link.closest('details[id^="doi-chieu-"]');
      const view = sections.find(section => section.contains(answer));
      if (!view) continue;
      url.searchParams.set('r1-return-page', p.id);
      url.searchParams.set('r1-return', answer.id);
      url.searchParams.set('r1-return-view', view.id);
      link.href = url.href;
    }
  }
  if (p.id === 'r1_g02' && $('#on-nen [data-zo-foundation-layout="local-practice"]', root)) {
    // The graph renderer supplies the scroll frame after the native source
    // has been projected. Preserve label size and make panning apparent.
    for (const id of ['fig-nen-do-thi-01', 'fig-nen-do-thi-02']) {
      const frame = $('#'+id+' .figure-viewport', root);
      if (!frame) continue;
      frame.tabIndex = 0;
      frame.setAttribute('role', 'region');
      frame.setAttribute('aria-label', 'Đồ thị; cuộn ngang để xem toàn bộ hình');
      const hint = document.createElement('p');
      hint.className = 'zo-foundation-figure-pan-note';
      hint.textContent = 'Vuốt ngang để xem toàn bộ hình.';
      frame.before(hint);
    }
  }
  const practiceReview = $('#on-lai:has([data-zo-review-layout="practice"])', root);
  if (practiceReview) {
    // Preserve the existing anchors when updating a page built with round disclosures.
    for (const panel of $$(':scope > section[data-zo-context^="round:"] > details.r01-review-round', practiceReview)) {
      const owner = panel.parentElement;
      const summary = $(':scope > summary', panel);
      const body = $(':scope > .zo-block-body', panel) || panel;
      if (!summary) continue;
      panel.before(...summary.childNodes);
      summary.remove();
      panel.replaceWith(...body.childNodes);
      owner.removeAttribute('data-zo-review-disclosure');
    }
  }
  const testView = $('#tu-kiem-tra', root);
  const testTaskSelector = '[data-zo-function="function.test"][data-zo-type="task"][id]';
  const testPaper = $('#tu-kiem-tra [data-zo-test-layout="paper"]', root)
    || (root.dataset.r1Code === 'R3-G01' && $('#de-bai-kiem-tra-vecto', root));
  const testMetadata = testPaper && $('#thong-tin-de-kiem-tra', testPaper);
  const testTitle = testPaper && $('h3[data-anchor-id]', testPaper);
  if (testMetadata && testTitle && !$(':scope > .zo-test-paper', testPaper)) {
    const tasks = $$(testTaskSelector, testPaper);
    const frame = document.createElement('div');
    frame.className = 'zo-test-paper';
    frame.append(testMetadata);
    for (const task of tasks) {
      const region = task.parentElement;
      frame.append(region.matches('.reading-region') && region.childElementCount === 1 ? region : task);
    }
    const titleRegion = testTitle.closest('.reading-region');
    if (titleRegion && titleRegion.parentElement !== testPaper) testPaper.prepend(titleRegion);
    testPaper.append(frame);
  }
  if (testView) {
    const frame = $('.zo-test-paper', testView) || frameTestTasks(testView);
    if (frame) {
      let paperGroup = frame;
      while (paperGroup.parentElement !== testView) paperGroup = paperGroup.parentElement;
      const paperTitle = testTitle || $$('h3', paperGroup).find(heading => heading.textContent.trim() === 'Đề bài');
      if (paperTitle) {
        const region = paperTitle.closest('.reading-region');
        const intro = region && !region.contains(frame) ? region : paperTitle;
        intro.classList.add('zo-test-paper-intro');
      }
      const nextGroup = paperGroup.nextElementSibling;
      const nextTitle = nextGroup && $('h3', nextGroup);
      if (nextGroup?.matches('section.level3') && nextTitle) {
        nextGroup.classList.add('zo-test-after-paper');
        nextTitle.classList.add('zo-test-after-paper-title');
      }
    }
    const checkpointContainer = ':is(section, div, aside)[data-zo-type="checkpoint"]';
    for (const checkpoint of $$(checkpointContainer, testView)) {
      checkpoint.classList.add('zo-test-checkpoint-frame');
    }
    // Older pages may identify a checkpoint with its visible heading alone.
    for (const title of $$('.reading-region > :is(h3, h4):first-child', testView)) {
      if (/^Điểm dừng(?:\s|$)/iu.test(title.textContent.trim()) &&
          !title.parentElement.closest(checkpointContainer)) {
        title.parentElement.classList.add('zo-test-checkpoint-frame');
      }
    }
  }

  function frameTestTasks(section) {
    const tasks = $$(testTaskSelector, section);
    if (!tasks.length) return null;
    let container = tasks[0].parentElement;
    while (!tasks.every(task => container.contains(task))) container = container.parentElement;
    const units = tasks.map(task => {
      let unit = task;
      while (unit.parentElement !== container) unit = unit.parentElement;
      return unit;
    });
    // Leave interleaved content in place if the tasks do not form a contiguous run.
    if (units.slice(1).some((unit, index) => units[index].nextElementSibling !== unit)) return null;
    const frame = document.createElement('div');
    frame.className = 'zo-test-paper';
    units[0].before(frame);
    frame.append(...units);
    return frame;
  }
  const labels = {'tong-quan':'Tổng quan','bat-dau':'Bắt đầu','bai-hoc':'Bài học','phieu-luyen':'Luyện tập','tu-kiem-tra':'Kiểm tra','on-lai':'Ôn lại','on-nen':'Ôn nền','sua-loi':'Sửa lỗi','nhat-ky':'Nhật kí','loi-giai':'Lời giải','nguon':'Tài liệu','tai-tai-lieu':'Tải PDF','toan-van':'Toàn văn','khai-bao-pham-vi':'Chọn phạm vi','khao-sat':'Khảo sát','doc-ket-qua':'Đọc kết quả','chon-mach':'Chọn mạch học'};
  if (p.id === 'd0') Object.assign(labels, {
    'khai-bao-pham-vi': 'Chọn câu', 'khao-sat': 'Làm bài', 'doc-ket-qua': 'Đối chiếu', 'chon-mach': 'Chọn mạch',
  });
  const supportViews = new Set(['on-lai','on-nen','sua-loi','nhat-ky','loi-giai','doc-ket-qua']);
  const contextReturn = $('#context-return');
  const returnButton = $('#return-to-task');
  returnButton.classList.add('icon-button');
  const legacyBackIcon = $(':scope > .icon', contextReturn);
  returnButton.replaceChildren(legacyBackIcon || $('.icon', returnButton));
  contextReturn.replaceChildren(returnButton);
  const saveButton = $('#save-position');
  if (contextReturn.nextElementSibling !== saveButton) saveButton.before(contextReturn);
  const viewLabel = $('#current-view-label');
  const supportGate = $('#support-gate');
  const finishTestButton = $('button[value="end"]', supportGate);
  const finishTestLabel = finishTestButton.firstChild;
  if (finishTestLabel?.nodeType === Node.TEXT_NODE) finishTestLabel.nodeValue = 'Đã kết thúc ';
  let view = '', origin = null, pendingSupport = null, testEnded = false;
  const assessmentLink = $('#cach-thuc-hien-sau-kiem-tra a[href^="#"]', root)
    || $('#sau-khi-hoan-thanh-kiem-tra a[href="#lg-kiem-tra"]', root);
  const assessmentSolutions = (assessmentLink && document.getElementById(assessmentLink.hash.slice(1)))
    || $('#loi-giai-kiem-tra, #lg-kiem-tra[data-zo-solution-group="true"]', root);
  const assessmentSolutionsTarget = assessmentSolutions ? '#' + assessmentSolutions.id : '';
  const testReviewRegion = '#tu-kiem-tra .zo-post-test-review';
  const testReview = $(testReviewRegion, root)
    ? [testReviewRegion + ':not([data-zo-test-review="visible"])', assessmentSolutionsTarget].filter(Boolean).join(', ') : null;
  const testReviewPanels = testReview
    ? $$(testReview, root).flatMap(region => $$('details', region)) : [];
  const isTestReview = node => testReview && node?.closest(testReview);
  function requestTestEnd(pending) {
    // Let cancel return to the test instead of a drawer behind the dialog.
    if (document.body.classList.contains('nav-open')) {
      closeNav();
      if (pending.options) pending.options.fromDrawer = true;
    }
    pendingSupport = pending;
    supportGate.returnValue = '';
    supportGate.showModal();
  }
  testReviewPanels.forEach(panel => {
    panel.addEventListener('toggle', () => {
      if (!testEnded) panel.open = false;
    });
    $(':scope > summary', panel)?.addEventListener('click', event => {
      if (testEnded || panel.open) return;
      event.preventDefault();
      requestTestEnd({panel});
    });
  });
  let crossPageOrigin = null;
  let originFocus = null, outlineLinks = [], scrollTimer, suppressSave = true;
  const inlineReturnMarkers = $$('#loi-giai [data-zo-solution-return="inline"]', root);
  const solutionsWithInlineReturn = inlineReturnMarkers
    .find(marker => !marker.closest('details.r1-solution'))?.closest('#loi-giai')
    || (root.dataset.r1Code === 'R1-G04' && $('#loi-giai:has([data-zo-solution-prompts="true"])', root));
  const warmupSolutionLink = $('#sau-khi-lam-xong a[href^="#"]', root)
    || $('#bai-hoc a[href="#lg-khoi-dong"]', root);
  const warmupDestination = warmupSolutionLink && document.getElementById(warmupSolutionLink.hash.slice(1));
  const warmupGroup = warmupDestination?.closest('#loi-giai') && warmupDestination;
  const testGroup = assessmentLink && assessmentSolutions?.matches(
    '[data-zo-solution-group="true"], :has(h3[data-zo-solution-group="true"])')
    && assessmentSolutions;
  const solutionReturnControls = new Map();
  const solutionUnit = 'details.r1-solution[id], [data-zo-type="solution"][id]';
  function returnsToTaskStart(control) {
    return root.dataset.r1Code === 'R1-G01' && control.getAttribute('href') === '#lt01'
      && control.closest('#loi-giai-2');
  }
  function bindSolutionReturn(control, target) {
    control.addEventListener('click', event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const entry = activeSolutionReturn();
      if (entry?.target !== target) return;
      event.preventDefault();
      if (returnsToTaskStart(control)) {
        // The practice prompt is long: its own return link opens the heading.
        // The reader's separate return control still restores the source position.
        navigate('lt01', {source:control, focusDestination:true});
      } else {
        returnToReadingPosition(entry.position, solutionSourceLink(entry), entry.sourceOffset, remediationParentOrigin(entry));
      }
    });
  }
  function styleSolutionReturn(link) {
    link.classList.add('icon-button', 'solution-return');
    link.setAttribute('aria-label', 'Quay lại đề bài');
    const backIcon = $('.icon', returnButton);
    if (backIcon) link.replaceChildren(backIcon.cloneNode(true));
  }
/* zo-section-style reader-plain-solution-returns */
  if (root.dataset.r1Code === 'R1-G05') {
    for (const link of $$('#loi-giai [data-zo-type="solution"] a[href^="#"]', root)) {
      if (link.textContent.trim() === 'Xem đề bài') styleSolutionReturn(link);
    }
  }
/* /zo-section-style */
  if (solutionsWithInlineReturn) {
    $$('.answer-link a[href^="#"]', solutionsWithInlineReturn).forEach(link => {
      const block = link.closest('.answer-link');
      const destination = block.closest(`${solutionUnit}, section[id]`);
      if (!destination) return;
      styleSolutionReturn(link);
      block.replaceChildren(link);
      const cards = destination.matches('details.r1-solution')
        ? [] : $$('details.r1-solution[id]', destination).filter(card =>
          !($('.zo-answer-return a[href^="#g01-khoi-dong-"]', card)
            && root.dataset.r1Code === 'R1-G01'));
      const controls = cards.length ? cards.map((card, index) => {
        const footer = index === 0 ? block : block.cloneNode(true);
        if (index > 0) footer.removeAttribute('id');
        card.append(footer);
        return $('a', footer);
      }) : [link];
      if (root.dataset.r1Code === 'R1-G01' && destination.id === 'loi-giai-kiem-tra') {
        // The shared source footer is cloned into the five test answers.
        // Bind each copy to the question with the same authored task identity.
        const tasks = $$('#de-kiem-tra [data-zo-type="task"][data-zo-task][id]', root);
        controls.forEach(control => {
          const answer = control.closest('details.r1-solution[data-zo-task][id]');
          const task = answer && tasks.find(question => question.dataset.zoTask === answer.dataset.zoTask);
          if (!task) return;
          control.setAttribute('href', '#' + task.id);
          bindSolutionReturn(control, answer.id);
          solutionReturnControls.set(answer.id, [control]);
        });
        // Keep the group-level toolbar return for the common assessment action.
        solutionReturnControls.set(destination.id, []);
        return;
      }
      controls.forEach(control => bindSolutionReturn(control, destination.id));
      solutionReturnControls.set(destination.id, controls);
    });
  }
  for (const group of [warmupGroup, testGroup].filter(Boolean)) {
    if (!solutionReturnControls.has(group.id)) {
      const controls = $$('details.r1-solution .answer-link a[href^="#"]', group);
      const exactTestReturn = group === testGroup && Boolean(testPaper && testPaper.hasAttribute('data-zo-test-layout'));
      controls.forEach(control => {
        styleSolutionReturn(control);
        if (!exactTestReturn) bindSolutionReturn(control, group.id);
      });
      // In the test paper, an answer's own return follows its question href;
      // the reader's separate return button still restores the group origin.
      if (controls.length && !exactTestReturn) solutionReturnControls.set(group.id, controls);
    }
  }
  if (!solutionsWithInlineReturn) {
    inlineReturnMarkers.forEach(marker => {
      const answer = marker.closest('details.r1-solution');
      const target = answer?.closest(solutionUnit);
      const control = answer && $('.answer-link a[href^="#"]', answer);
      if (!target || !control || solutionReturnControls.has(target.id)) return;
      styleSolutionReturn(control);
      bindSolutionReturn(control, target.id);
      solutionReturnControls.set(target.id, [control]);
    });
  }
  // Bind the selected early R3 practice answers to their own task. This layout
  // still uses the legacy answer footer; a retained origin is not a substitute
  // for the actual source of the current answer action.
  if (['R3-G02','R3-G03','R3-G04','R3-G05','R3-G06','R3-G07','R3-G08','R3-G09','R3-G10','R3-G11','R3-G12','R3-G13','R3-G14','R3-G15','R3-G16','R3-G17','R3-G18','R3-G19','R4-G01','R4-G02','R4-G03','R4-G04','R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G05','R6-G06','R6-G07','R7-G01','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code)) {
    $$('#phieu-luyen [data-zo-function="function.practice"][id] a:is([href^="#lg"],[href^="#giai"])', root)
      .forEach(link => {
        const task = link.closest('[data-zo-function="function.practice"][id]');
        const answer = document.getElementById(link.hash.slice(1));
        const control = answer && $('.zo-answer-return a[href^="#"]', answer);
        if (!task || !control || !answer.closest('#loi-giai')) return;
        control.setAttribute('href', '#' + task.id);
        styleSolutionReturn(control);
        control.closest('.answer-link')?.replaceChildren(control);
        if (!solutionReturnControls.has(answer.id)) bindSolutionReturn(control, answer.id);
        solutionReturnControls.set(answer.id, [control]);
      });
  }
  // These packages retain plain task links in some legacy answer footers.
  if (['R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code)) {
    $$('.zo-learning-task[id] a.zo-answer-action[href^="#"]', root).forEach(link => {
      const task = link.closest('.zo-learning-task[id]');
      const answer = document.getElementById(link.hash.slice(1));
      if (!answer?.closest('#loi-giai') || solutionReturnControls.has(answer.id)) return;
      const control = $$('a[href^="#"]', answer).find(a =>
        a.hash === '#' + task.id && !a.closest('.zo-solution-prompt'));
      if (!control) return;
      styleSolutionReturn(control);
      bindSolutionReturn(control, answer.id);
      solutionReturnControls.set(answer.id, [control]);
    });
  }
  // R1-G01 has separate warmup actions but also preserves its legacy group return.
  // An atomic answer returns to the atomic question, without changing the group fallback.
  if (root.dataset.r1Code === 'R1-G01') {
    $$('#bai-hoc [data-zo-function="function.warmup"][id] a[href^="#lg-g01-khoi-dong-"]', root)
      .forEach(link => {
        const task = link.closest('[data-zo-function="function.warmup"][id]');
        const answer = document.getElementById(link.hash.slice(1));
        const control = answer && $('.answer-link a[href^="#"]', answer);
        if (!task || !control) return;
        control.setAttribute('href', '#' + task.id);
        styleSolutionReturn(control);
        if (!solutionReturnControls.has(answer.id)) bindSolutionReturn(control, answer.id);
        solutionReturnControls.set(answer.id, [control]);
      });
  }
  function closeSolutionPrompt(answer) {
    const prompt = $('details.zo-solution-prompt[open]', answer);
    if (prompt) prompt.open = false;
  }
  root.addEventListener('toggle', event => {
    const answer = event.target;
    if (answer.matches('#loi-giai details.r1-solution[id]') && !answer.open)
      closeSolutionPrompt(answer);
  }, true);
  let renderVersion = 0;
  let bookmarkPosition = null;
  // Opening an embedded question can scroll its enclosing answer down
  // past the reading line. Keep that answer while it is still being read.
  let openedAnswer = null;
  root.addEventListener('toggle', event => {
    const panel = event.target;
    const answer = panel.parentElement?.closest('details.r1-solution[open][id]');
    if (panel.open && answer && !panel.matches('.r1-solution')) {
      openedAnswer = answer;
    } else if (panel === openedAnswer && !panel.open) {
      openedAnswer = null;
    } else return;
    if (!suppressSave) updatePositionButton();
  }, true);
  history.scrollRestoration = 'manual';
  const originalRecent = state.recent?.id === p.id ? {...state.recent} : null;
  function nodeText(node, {omitReadingLabel = false} = {}) {
    if (!node) return '';
    if (node.dataset?.zoOutlineLabel) return node.dataset.zoOutlineLabel;
    const clone = node.cloneNode(true);
    const excluded = omitReadingLabel ? 'annotation,.anchorjs-link,[data-reading-label]' : 'annotation,.anchorjs-link';
    $$(excluded, clone).forEach(n => n.remove());
    return clone.textContent.replace(/\s+/g, ' ').trim();
  }
  function sectionFor(target) {
    if (target === 'tong-quan' || target === 'toan-van') return target;
    let node = document.getElementById(target);
    if (node && overview.contains(node)) return 'tong-quan';
    if (!node || !root.contains(node)) return 'tong-quan';
    while (node.parentElement !== root) node = node.parentElement;
    // Detailed legacy guidance remains available in its original full text.
    if (topicOverview && node.id === 'bat-dau') return 'toan-van';
    return node.id || 'tong-quan';
  }
  function orientationTarget(target, mode) {
    if (tabOverview) {
      const retired = {
        'cach-hoc-r3g01': 'overview-start',
        'tien-quyet-va-diem-vao': 'overview-start',
        'ban-do-hoc': 'nut-that',
        'r3g01-table-02': 'nut-that',
        'khi-nao-hoan-tat-luot-chinh': 'diem-dung04',
      };
      if (assembleLegacyOverview && root.dataset.r1Code === 'R1-G01') Object.assign(retired, {
        'cách-học-với-tài-liệu-này': 'overview-start',
        'ban-do-hoc': 'overview-start',
        'r1-table-t01': 'overview-start',
        'g01-ho-tro-khi-can': 'on-nen',
        'g01-chuyen-goi': 'cp-kt',
        'chọn-nơi-bắt-đầu': 'overview-start',
        'học-xong-em-cần-làm-được-gì': 'overview-goals',
        'r1-table-t02': 'overview-goals',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R1-G02') Object.assign(retired, {
        'cách-học-với-tài-liệu-này': 'overview-start',
        'chọn-nơi-bắt-đầu': 'overview-start',
        'cach-thuc-hien-su-dung-tai-lieu': 'overview-start',
        'bản-đồ-học': 'overview-start',
        'r1-g02-table-t08': 'on-nen',
        'g02-ho-tro-khi-can': 'on-nen',
        'g02-chuyen-goi': 'cp-kt',
        'học-xong-em-cần-làm-được-gì': 'overview-goals',
        'r1-g02-table-t09': 'overview-goals',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R1-G03') Object.assign(retired, {
        'cách-học': 'overview-start',
        'tiên-quyết': 'overview-prerequisites',
        'chọn-nơi-bắt-đầu': 'overview-start',
        'bản-đồ-học': 'overview-start',
        'khi-cần-hỗ-trợ': 'on-nen',
        'g03-table-01': 'on-nen',
        'khi-nào-hoàn-tất-lượt-chính': 'CPK',
        'mục-tiêu': 'overview-goals',
        'g03-table-02': 'overview-goals',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R1-G04') Object.assign(retired, {
        'tiên-quyết': 'overview-prerequisites',
        'cách-học-và-chọn-nơi-bắt-đầu': 'overview-start',
        'cach-doc-bat-dau': 'overview-start',
        'bản-đồ-học-và-hỗ-trợ': 'overview-start',
        'g04-table-01': 'on-nen',
        'khi-nào-hoàn-tất-lượt-chính': 'CPK',
        'mục-tiêu': 'overview-goals',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R1-G05') Object.assign(retired, {
        'diem-vao': 'overview-start',
        'g05-table-02': 'overview-start',
        'hoan-tat': 'cp-05',
        'muc-tieu': 'overview-goals',
        'g05-table-01': 'overview-goals',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R2-G01') Object.assign(retired, {
        'chọn-nơi-bắt-đầu': 'overview-start',
        'huong-dan-cach-hoc': 'overview-start',
        'r2g01-table-02': 'overview-start',
        'thời-gian-và-điều-kiện-hoàn-tất': 'dung04',
        'lich-on': 'on-lai',
        'r2g01-table-29': 'on-lai',
        'muc-tieu': 'overview-goals',
        'r2g01-table-01': 'overview-goals',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R2-G02') Object.assign(retired, {
        'cách-học': 'overview-start',
        'muc-tieu': 'overview-goals',
        'r2g02-table-01': 'overview-goals',
        'lich-on': 'on-lai',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G02') Object.assign(retired, {
        'cach-hoc-va-ban-do-hoc': 'overview-start',
        'tien-quyet-va-diem-vao': 'overview-start',
        'muc-tieu': 'overview-goals',
        'r3g02-table-01': 'overview-goals',
        'r3g02-table-02': 'nut-that',
        'khi-nao-chuyen-sang-on-lai': 'ket-qua',
        'lich-on': 'on-lai',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G03') Object.assign(retired, {
        'tien-quyet-va-diem-vao': 'overview-start',
        'muc-tieu': 'overview-goals',
        'r3g03-table-01': 'overview-goals',
        'khi-nao-hoan-tat-luot-chinh': 'dung03',
        'lich-on': 'on-lai',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G04') Object.assign(retired, {
        'tien-quyet': 'overview-prerequisites',
        'cach-hoc-va-chon-noi-bat-dau': 'overview-start',
        'muc-tieu': 'overview-goals',
        'r3g04-table-01': 'overview-goals',
        'r3g04-table-02': 'on-nen',
        'khi-nao-hoan-tat-luot-chinh': 'dung03',
        'lich-on': 'on-lai',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G05') Object.assign(retired, {
        'tien-quyet': 'overview-prerequisites',
        'cach-hoc-va-chon-noi-bat-dau': 'overview-start',
        'ban-do-hoc': 'overview-start',
        'muc-tieu': 'overview-goals',
        'r3g05-table-01': 'overview-goals',
        'khi-can-ho-tro': 'on-nen',
        'r3g05-table-02': 'on-nen',
        'khi-nao-hoan-tat-luot-chinh': 'doc-ket-qua',
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G06') Object.assign(retired, {"tiên-quyết": "overview-prerequisites", "chọn-điểm-vào": "overview-start", "đường-đi": "overview-start", "khi-cần-hỗ-trợ": "on-nen", "khi-nào-có-thể-chuyển-tiếp": "dung-kiem-tra-r3g06", "muc-tieu": "overview-goals", "r3g06-table-01": "overview-goals"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G07') Object.assign(retired, {"tiên-quyết": "overview-prerequisites", "cách-học-và-chọn-nơi-bắt-đầu": "overview-start", "muc-tieu": "overview-goals", "r3g07-table-01": "overview-goals", "r3g07-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G08') Object.assign(retired, {"tiên-quyết": "overview-prerequisites", "cách-học-và-chọn-nơi-bắt-đầu": "overview-start", "muc-tieu": "overview-goals", "r3g08-table-01": "overview-goals", "r3g08-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G09') Object.assign(retired, {"tien-quyet": "overview-prerequisites", "duong-hoc": "overview-start", "hoan-tat": "dung-sau-kiem-tra", "muc-tieu": "overview-goals", "r3g09-table-01": "overview-goals", "r3g09-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G10') Object.assign(retired, {"tien-quyet": "overview-prerequisites", "duong-hoc": "overview-start", "muc-tieu": "overview-goals", "r3g10-table-01": "overview-goals", "r3g10-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G11') Object.assign(retired, {"tien-quyet": "overview-prerequisites", "duong-hoc": "overview-start", "muc-tieu": "overview-goals", "r3g11-table-01": "overview-goals", "r3g11-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G12') Object.assign(retired, {"tien-quyet": "overview-prerequisites", "duong-hoc": "overview-start", "muc-tieu": "overview-goals", "r3g12-table-01": "overview-goals", "r3g12-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G13') Object.assign(retired, {"tien-quyet": "overview-prerequisites", "duong-hoc": "overview-start", "muc-tieu": "overview-goals", "r3g13-table-01": "overview-goals", "r3g13-table-02": "on-nen", "hoan-tat": "dung-sau-kiem-tra"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G14') Object.assign(retired, {"tien-quyet": "overview-prerequisites", "duong-hoc": "overview-start", "muc-tieu": "overview-goals", "r3g14-table-01": "overview-goals", "r3g14-table-02": "on-nen", "hoan-tat": "dung-sau-kiem-tra"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G15') Object.assign(retired, {"tien-quyet": "overview-prerequisites", "duong-hoc": "overview-start", "muc-tieu": "overview-goals", "r3g15-table-01": "overview-goals", "r3g15-table-02": "on-nen", "hoan-tat": "dung-sau-kiem-tra"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G16') Object.assign(retired, {"diem-vao": "overview-start", "muc-tieu": "overview-goals", "r3g16-table-01": "overview-goals", "r3g16-table-02": "on-nen", "hoan-tat": "dung04"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G17') Object.assign(retired, {"diem-vao": "overview-start", "muc-tieu": "overview-goals", "r3g17-table-01": "overview-goals", "r3g17-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G18') Object.assign(retired, {"diem-vao": "overview-start", "muc-tieu": "overview-goals", "r3g18-table-01": "overview-goals", "r3g18-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R3-G19') Object.assign(retired, {"diem-vao": "overview-start", "muc-tieu": "overview-goals", "r3g19-table-01": "overview-goals", "r3g19-table-02": "on-nen"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R4-G01') Object.assign(retired, {"diem-vao": "overview-prerequisites"});
      if (assembleLegacyOverview && root.dataset.r1Code === 'R4-G02') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "cách-học-và-nơi-bắt-đầu": "overview-start",
        "muc-tieu": "overview-goals",
        "r4g02-table-01": "overview-goals",
        "r4g02-table-02": "tra-loi"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R4-G03') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r4g03-table-01": "overview-goals"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R4-G04') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r4g04-table-01": "overview-goals",
        "bản-đồ-học": "overview-start",
        "r4g04-table-02": "on-nen",
        "hoàn-tất-lượt-chính": "pd04"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R4-G05') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r4g05-table-01": "overview-goals",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R4-G06') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r4g06-table-01": "overview-goals",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G01') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g01-table-01": "overview-goals",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G02') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g02-table-01": "overview-goals",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G03') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g03-table-01": "overview-goals",
        "r5g03-table-02": "overview-start",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G04') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g04-table-01": "overview-goals",
        "r5g04-table-02": "overview-start",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G05') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g05-table-01": "overview-goals",
        "r5g05-table-02": "overview-start",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G06') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g06-table-01": "overview-goals",
        "r5g06-table-02": "overview-start",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G07') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g07-table-01": "overview-goals",
        "r5g07-table-02": "overview-start",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G08') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g08-table-01": "overview-goals",
        "r5g08-table-02": "overview-start",
        "ban-do-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R5-G09') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r5g09-table-01": "overview-goals",
        "r5g09-table-02": "overview-start",
        "ban-do-hoc": "overview-start",
        "ho-tro": "sua-loi",
        "khep-goi": "sau-kiem"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R6-G01') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r6g01-table-01": "overview-goals",
        "ban-do-hoc": "overview-start",
        "ho-tro": "sua-loi",
        "khep-goi": "sau-kiem"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R6-G02') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r6g02-table-01": "overview-goals",
        "duong-hoc": "overview-start",
        "r6g02-table-02": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R6-G03') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r6g03-table-01": "overview-goals",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R6-G04') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r6g04-table-01": "overview-goals",
        "cach-hoc": "overview-start",
        "r6g04-table-02": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R6-G05') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r6g05-table-01": "overview-goals",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R6-G06') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r6g06-table-01": "overview-goals",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R6-G07') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r6g07-table-01": "overview-goals",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R7-G01') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r7g01-table-01": "overview-goals",
        "cach-hoc": "overview-start",
        "r7g01-table-02": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R7-G02') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r7g02-table-01": "overview-goals",
        "cach-hoc": "overview-start",
        "r7g02-table-02": "overview-start",
        "khi-nao-hoan-tat-luot-chinh": "dung03"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R7-G03') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r7g03-table-01": "overview-goals",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R7-G04') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r7g04-table-01": "overview-goals",
        "thoi-gian-va-dieu-kien-hoan-tat": "overview-start",
        "thời-gian-và-điều-kiện-hoàn-tất": "overview-start",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R7-G05') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r7g05-table-01": "overview-goals",
        "r7g05-table-02": "overview-start",
        "khi-nào-hoàn-tất-lượt-chính": "dung04",
        "khi-nao-hoan-tat-luot-chinh": "dung04",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R8-G01') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r8g01-table-01": "overview-goals",
        "r8g01-table-02": "overview-start",
        "khi-nào-hoàn-tất-lượt-chính": "dung04",
        "khi-nao-hoan-tat-luot-chinh": "dung04",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R8-G02') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r8g02-table-01": "overview-goals",
        "r8g02-table-02": "overview-start",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R8-G03') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r8g03-table-01": "overview-goals",
        "khi-nào-hoàn-tất-lượt-chính": "dung04",
        "khi-nao-hoan-tat-luot-chinh": "dung04"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R8-G04') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r8g04-table-01": "overview-goals",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R8-G05') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r8g05-table-01": "overview-goals",
        "cach-hoc": "overview-start"
      });
      if (assembleLegacyOverview && root.dataset.r1Code === 'R8-G06') Object.assign(retired, {
        "tien-quyet": "overview-prerequisites",
        "muc-tieu": "overview-goals",
        "r8g06-table-01": "overview-goals",
        "cach-hoc": "overview-start"
      });
      target = retired[target] || target;
    }
    if (mode === 'toan-van' && fullTextOverview && overviewAliases[target] === 'overview-goals') {
      return 'overview-goals';
    }
    if (diagnostic && mode !== 'toan-van') {
      if (target === 'khao-sat') return 'khai-bao-pham-vi';
      if (/^mach-r[1-8]$/.test(target)) return 'chon-' + target;
    }
    return mode === 'toan-van' ? target : overviewAliases[target] || target;
  }
  function hashTarget() {
    let legacyView = new URLSearchParams(location.search).get('r1-view');
    if (legacyView === 'luyen-tap') legacyView = 'phieu-luyen';
    if (legacyView === 'kiem-tra') legacyView = 'tu-kiem-tra';
    if (/^on-lai-\d+$/.test(legacyView || '')) legacyView='on-lai';
    if (p.id === 'd0') legacyView ||= new URLSearchParams(location.search).get('d0-view');
    const fallback = legacyView && (legacyView === 'toan-van' || sections.some(n => n.id === legacyView)) ? legacyView : 'tong-quan';
    try { return decodeURIComponent(location.hash.slice(1)) || fallback; }
    catch (_) { return 'tong-quan'; }
  }
  function activeSolutionReturn() {
    const entry = history.state?.zoSolutionReturn;
    if (entry?.remediation && (view === 'loi-giai' || view === 'toan-van')) return entry;
    return (solutionReturnControls.size || (['R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G05','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code) && history.state?.zoSolutionReturn?.target === testGroup?.id)) && (view === 'loi-giai' || view === 'toan-van')
      ? history.state?.zoSolutionReturn : null;
  }
  function solutionSourceLinks(href) {
    return $$('a[href]', root).filter(link => link.getAttribute('href') === href);
  }
  function solutionSourceLink(entry) {
    const links = solutionSourceLinks(entry.sourceHref || '#' + entry.target);
    return entry.sourceIndex === undefined && links.length !== 1 ? null : links[entry.sourceIndex ?? 0];
  }
  function returnContext() {
    return activeSolutionReturn()?.position || (origin && (view !== origin.view || (view === 'toan-van' && origin.withinAssembledSupport)) ? origin : crossPageOrigin);
  }
  function updateReturnContext() {
    const context = returnContext();
    contextReturn.hidden = !context;
    const solutionReturn = activeSolutionReturn();
    function labelSolutionReturn(control, label) {
      control.setAttribute('aria-label', label);
    }
    solutionReturnControls.forEach(controls => {
      controls.forEach(control => labelSolutionReturn(control, 'Quay lại đề bài'));
    });
    solutionReturnControls.get(solutionReturn?.target)?.forEach(control => {
      if (!returnsToTaskStart(control)) labelSolutionReturn(control, 'Quay lại chỗ vừa đọc');
    });
    const destination = !context ? '' : context.crossPage
      ? context.courseTitle + ' · ' + context.label
      : context.label === labels[context.view] ? context.label : (labels[context.view] || '') + ' · ' + context.label;
    returnButton.setAttribute('aria-label', destination ? 'Quay lại ' + destination : 'Quay lại');
  }
  async function loadCrossPageOrigin() {
    const query = new URLSearchParams(location.search);
    const sourcePage = query.get('r1-return-page');
    const target = query.get('r1-return');
    // Only known local courses can be destinations; the query never supplies a URL.
    let sourcePath=''; try {sourcePath=sourcePage ? new URL(sourcePage,location.href).pathname : '';} catch (_) {return;}
    const course = catalog.find(c => c.id !== p.id && (sourcePage === c.id || sourcePage === c.url || sourcePath===new URL(c.url,location.href).pathname));
    if (!course || !target || target.length > 256 || /[\s\u0000-\u001f]/u.test(target)) return;
    const sourceUrl = new URL(course.url, location.href);
    if (sourceUrl.origin !== location.origin || sourceUrl.pathname === location.pathname) return;
    try {
      // Validate the actual destination and its reading section, rather than trusting query labels.
      const response = await fetch(sourceUrl, {credentials:'same-origin'});
      if (!response.ok || response.url !== sourceUrl.href) return;
      const sourceDoc = new DOMParser().parseFromString(await response.text(), 'text/html');
      const sourceRoot = sourceDoc.querySelector('.reader-content');
      const node = sourceDoc.getElementById(target);
      if (!sourceRoot || !node || !sourceRoot.contains(node)) return;
      let section = node;
      while (section.parentElement !== sourceRoot) section = section.parentElement;
      if (!section.id || !Object.hasOwn(labels, section.id)) return;
      const returnView = query.get('r1-return-view') === 'toan-van' ? 'toan-van' : section.id;
      const heading = node.matches('details') ? $('summary', node) : $('h2,h3,h4,h5', node);
      crossPageOrigin = {crossPage:true, id:course.id, courseTitle:course.title,
        view:returnView, target, label:nodeText(heading) || labels[section.id],
        url:readingUrl(course, {target,view:returnView})};
      updateReturnContext();
    } catch (_) { /* An unavailable source never produces a speculative return link. */ }
  }
  function position() {
    const current = view === 'tong-quan' ? $('#tong-quan') : view === 'toan-van' ? root : document.getElementById(view);
    let chosen = current;
    if (current) {
      $$('[id]', current).forEach(node => {
        if (diagnostic && node.matches('details:not([open])')) return;
        if (node.matches('section,details,.zo-learning-task,[data-zo-type="checkpoint"]') && node.getClientRects().length && node.getBoundingClientRect().top <= 185) chosen = node;
      });
    }
    if (openedAnswer) {
      const rect = openedAnswer.getBoundingClientRect();
      if (!openedAnswer.open || !current?.contains(openedAnswer) || !rect.height ||
          rect.bottom <= 185 || rect.top >= window.innerHeight - 80) openedAnswer = null;
      else if (rect.top > 185) chosen = openedAnswer;
    }
    const heading = chosen && (chosen.matches('details') ? $('summary', chosen) : $('h2,h3,h4,h5,.zo-activity-label', chosen));
    return {id:p.id, view, target:chosen?.id || view, label:nodeText(heading) || labels[view] || view,
      scroll:window.scrollY, width:document.documentElement.clientWidth, offset:chosen?.getBoundingClientRect().top || 0,
      ...(topicOverview && view === 'tong-quan' ? {overviewLayout} : {})};
  }
  function saveHistoryPosition() {
    history.replaceState({...history.state,zoPosition:position(),zoView:view,zoOrigin:origin,zoTestEnded:testEnded},'');
  }
  function routeUrl(target, mode) {
    const url = new URL(location.href);
    url.searchParams.delete('resume');
    if (mode === 'toan-van' && target !== 'toan-van') url.searchParams.set('view','toan-van');
    else url.searchParams.delete('view');
    url.hash = encodeURIComponent(target);
    return url;
  }
  function restorePosition(record) {
    const target = document.getElementById(record.target);
    const changedWidth = record.width && record.width !== document.documentElement.clientWidth;
    const top = changedWidth && target ? window.scrollY + target.getBoundingClientRect().top - (record.offset || 0) : record.scroll;
    window.scrollTo({top:Math.max(0,top || 0),behavior:'instant'});
  }
  function remember() {
    if (suppressSave) return;
    const keepTopicRecent = p.id === 'd0' && state.recent && state.recent.id !== 'd0';
    if (!keepTopicRecent && !diagnosticDetour) {
      state.recent = position();
      persistRecent();
    }
    saveHistoryPosition();
  }
  function openAncestors(node) {
    for (let ancestor = node; ancestor && ancestor !== root; ancestor = ancestor.parentElement) {
      // A video fragment locates the card; playback is requested from its summary.
      if (ancestor.matches('details:not(.zo-learning-video)')) ancestor.open = true;
    }
    if (node?.matches('[data-zo-review-disclosure="closed"]')) {
      const round = $(':scope > details.r01-review-round', node);
      if (round) round.open = true;
    }
    // A solution anchor may own a section whose disclosure is a child.
    // Open only that unit's solution, never all answers in a group.
    if (node?.matches('[data-zo-type="solution"][data-zo-task]') && node.tagName !== 'DETAILS') {
      const owned = [...node.querySelectorAll('details.r1-solution,details.zo-learning-solution,details.solution')]
        .find(answer => answer.closest('[data-zo-task]') === node);
      if (owned) owned.open = true;
    }
  }
  // Canonical contents take precedence. Other packages retain their complete
  // semantic heading/activity structure, without making activity names headings.
  const authoredContents = JSON.parse(root.dataset.zoContents || '[]');
  const uniformOutline = root.dataset.r1Code === 'R1-G01';
  const g02FullText = root.dataset.r1Code === 'R1-G02';
  const nestedFullText = g02FullText || ['R1-G03','R1-G04','R1-G05','R2-G01','R2-G02','R3-G02','R3-G03','R3-G04','R3-G05','R3-G06','R3-G07','R3-G08','R3-G09','R3-G10','R3-G11','R3-G12','R3-G13','R3-G14','R3-G15','R3-G16','R3-G17','R3-G18','R3-G19','R4-G01','R4-G02','R4-G03','R4-G04','R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G05','R6-G06','R6-G07','R7-G01','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code)
    || Boolean($('#on-lai #cach-thuc-hien-on-lai [data-lesson-intro-end]', root));
  const editedLesson = root.dataset.r1Code === 'R1-G02'
    && $('#bai-hoc:has(.zo-lesson-intro [data-lesson-intro-end])', root);
  const editedPractice = $('#phieu-luyen:has(#dinh-huong-luyen-tap [data-lesson-intro-end])', root);
  const editedTest = $('#tu-kiem-tra:has(#dinh-huong-kiem-tra)', root);
  const editedReview = ['R1-G03','R1-G04','R1-G05'].includes(root.dataset.r1Code)
    && $('#on-lai:has(#cach-thuc-hien-on-lai [data-lesson-intro-end])', root);
  const readerToolbar = viewLabel.parentElement;
  const presenceDock = $('#course-presence');
  const titleTools = document.createElement('div');
  titleTools.className = 'reader-title-tools';
  viewLabel.before(titleTools);
  titleTools.append(viewLabel);
  const mainLearningViews = new Set(['bai-hoc', 'phieu-luyen', 'tu-kiem-tra', 'sua-loi']);
  if (root.dataset.r1Code === 'R3-G01') {
    mainLearningViews.add('on-lai');
    mainLearningViews.add('on-nen');
    mainLearningViews.add('loi-giai');
    mainLearningViews.add('nhat-ky');
  }
  const readerHeading = topicOverview && document.createElement('h2');
  if (readerHeading) {
    readerHeading.className = 'zo-reader-view-heading';
    readerHeading.hidden = true;
    titleTools.append(readerHeading);
  }
  const outlineButton = document.createElement('button');
  outlineButton.type = 'button';
  outlineButton.className = 'reader-outline-toggle';
  outlineButton.setAttribute('aria-label', 'Mục lục');
  outlineButton.setAttribute('aria-expanded', 'false');
  outlineButton.setAttribute('aria-controls', 'page-outline');
  outlineButton.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 6h12M8 12h12M8 18h12M4 6h.1M4 12h.1M4 18h.1"/></svg>';
  outlineButton.hidden = true;
  const outlineNav = document.createElement('nav');
  outlineNav.id = 'page-outline';
  outlineNav.className = 'reader-outline-popover';
  outlineNav.hidden = true;
  titleTools.append(outlineButton, outlineNav);
  $('.reading-layout > .reading-outline')?.remove();

  function closeOutline(restoreFocus = false) {
    if (outlineNav.hidden) return;
    outlineNav.hidden = true;
    outlineButton.setAttribute('aria-expanded', 'false');
    if (restoreFocus) outlineButton.focus({preventScroll:true});
  }
  function fitOutline() {
    if (outlineNav.hidden) return;
    const viewportBottom = document.documentElement.clientHeight;
    const dockTop = presenceDock?.getClientRects().length ? presenceDock.getBoundingClientRect().top : viewportBottom;
    const available = Math.min(viewportBottom, dockTop) - readerToolbar.getBoundingClientRect().bottom - 8;
    outlineNav.style.setProperty('--reader-outline-room', Math.max(0, available) + 'px');
  }
  outlineButton.addEventListener('click', () => {
    if (!outlineNav.hidden) { closeOutline(); return; }
    outlineNav.hidden = false;
    outlineButton.setAttribute('aria-expanded', 'true');
    fitOutline();
  });
  window.addEventListener('resize', fitOutline);
  document.addEventListener('click', event => {
    if (!titleTools.contains(event.target)) closeOutline();
  });
  titleTools.addEventListener('focusout', event => {
    if (event.relatedTarget && !titleTools.contains(event.relatedTarget)) closeOutline();
  });
  titleTools.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !outlineNav.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeOutline(true);
    }
  });

  function updateOutline() {
    closeOutline();
    outlineNav.replaceChildren();
    outlineButton.hidden = !outlineLinks.some(({node}) => node.id !== view);
    if (outlineButton.hidden) return;

    const list = document.createElement('ul');
    const parents = [];
    for (const {a} of outlineLinks) {
      const depth = Number(a.dataset.depth);
      while (parents.length && parents.at(-1).depth >= depth) parents.pop();
      const parent = parents.at(-1);
      if (parent && !parent.children) {
        parent.children = document.createElement('ul');
        parent.item.append(parent.children);
      }
      const item = document.createElement('li');
      item.append(a);
      (parent?.children || list).append(item);
      parents.push({depth,item});
    }
    outlineNav.append(list);
  }

/* zo-section-style reader-page-navigation */
  const pageNavigation = document.createElement('nav');
  pageNavigation.className = 'zo-page-navigation';
  pageNavigation.setAttribute('aria-label','Chuyển phần học liệu');
  $('.reading-column').append(pageNavigation);
  const pageSequence = $$(':scope > a[data-view]', readerNav);
  function updatePageNavigation() {
    pageNavigation.replaceChildren();
    if (diagnostic) { pageNavigation.hidden = true; return; }
    const index = pageSequence.findIndex(a => a.dataset.view === view);
    pageNavigation.hidden = index < 0;
    if (index < 0) return;
    for (const [offset,direction] of [[-1,'previous'],[1,'next']]) {
      const destination = pageSequence[index+offset]; if (!destination) continue;
      const a = document.createElement('a'); a.href = destination.getAttribute('href');
      a.className = 'zo-page-navigation__'+direction; a.rel = offset < 0 ? 'prev' : 'next';
      const label = labels[destination.dataset.view] || nodeText(destination);
      a.setAttribute('aria-label',(offset < 0 ? 'Phần trước: ' : 'Phần tiếp theo: ')+label);
      const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
      svg.setAttribute('viewBox','0 0 24 24'); svg.setAttribute('aria-hidden','true');
      const path = document.createElementNS('http://www.w3.org/2000/svg','path');
      path.setAttribute('d',offset < 0 ? 'M19 12H5M12 5l-7 7 7 7' : 'M5 12h14M12 5l7 7-7 7');
      svg.append(path); a.append(svg); pageNavigation.append(a);
    }
  }
/* /zo-section-style */
/* zo-section-style activity-outline */
  function rebuildOutline(current, groupPractice, groupReview) {
    outlineLinks = [];
    if (!current || (diagnostic && view !== 'toan-van')) return;
    const seen = new Set();
    const showOutlineKinds = topicOverview && (mainLearningViews.has(view)
      || (view === 'toan-van' && tabOverview));
    const activity = view === 'loi-giai'
      ? ':is(details.r1-solution)'
      : ':is([data-zo-type="task"], [data-zo-type="example"], [data-zo-type="checkpoint"], .zo-learning-example, [id^="diem-dung"])';
    function add(node,label,depth=0) {
      // Quarto can retain a heading section inside the task with the same title.
      // Use the task anchor for both representations in the outline.
      const task = node?.closest('[data-zo-type="task"][id]');
      if (task && task !== node && /^Nhiệm vụ\s+\d/iu.test(label)) {
        const title = $('.zo-activity-label, .zo-task-title', task) || $('h4,h5,:scope > p > strong', task);
        if (nodeText(title, {omitReadingLabel:true}) === label) node = task;
      }
      if (!node?.id || seen.has(node.id) || !label) return;
      const a = document.createElement('a'); a.href = '#'+encodeURIComponent(node.id);
      a.textContent = label; a.dataset.depth = String(Math.min(depth,3));
      if (showOutlineKinds) {
        const answerEntry = assembleLegacyOverview && view === 'toan-van' && node.matches('details.r1-solution');
        a.dataset.outlineKind = node.matches(activity) || answerEntry ? 'activity' : 'heading';
      }
      outlineLinks.push({a,node}); seen.add(node.id);
    }
    function addOverview(depth) {
      if (overviewOutlineStart) add(overviewOutlineStart, overviewOutlineStart.dataset.zoOverviewOutline, depth);
      $$('.topic-overview-section[id]', overview).forEach(node =>
        add(node, nodeText($(':scope > :is(h2, summary)', node)), depth));
    }
    const useActivityLabels = /^R[1-8]-/.test(root.dataset.r1Code);
    function addActivityLabels(section, depth) {
      if (!useActivityLabels || !section) return;
      for (const unit of $$('[id]:is([data-zo-type="task"], [data-zo-type="example"], [data-zo-type="checkpoint"], .zo-learning-example)', section)) {
        const title = $('.zo-activity-label, .zo-task-title', unit) || $('h4,h5,:scope > p > strong', unit);
        const label = nodeText(title, {omitReadingLabel:true});
        if (/^(Nhiệm vụ|Ví dụ|Điểm dừng)\s+\d/iu.test(label)) add(unit, label, depth);
      }
      for (const title of $$('.zo-activity-title', section)) {
        const target = document.getElementById(title.dataset.anchorId) || title.closest('[id]');
        add(target, nodeText(title, {omitReadingLabel:true}), depth);
      }
    }
    if (view === 'tong-quan') {
      if (!topicOverview || overviewOutlineStart) addOverview(0);
      return;
    }
    if (view === 'toan-van') {
      if (!uniformOutline && !nestedFullText) {
        $$('h2',current).forEach(h => {
          const section = h.closest('[id]');
          add(section, nodeText(h));
          if (overviewOutlineStart && section?.id === 'bat-dau') addOverview(1);
          if (section === editedLesson || (section?.id === 'bai-hoc' && useActivityLabels)) {
            collectSectionOutline(section, 'bai-hoc', (node,label,depth=0) => add(node,label,depth+1));
          }
          if (section === editedPractice || (root.dataset.r1Code === 'R3-G01' && section?.id === 'phieu-luyen')) {
            collectSectionOutline(section, 'phieu-luyen', (node,label,depth=0) => add(node,label,depth+1), true);
          }
          if (section === editedTest) {
            collectSectionOutline(section, 'tu-kiem-tra', (node,label,depth=0) => add(node,label,depth+1));
          }
          if (section === editedReview) {
            collectSectionOutline(section, 'on-lai', (node,label,depth=0) => add(node,label,depth+1), false, true);
          }
          if (section?.id === 'loi-giai' && authoredContents.some(group => group.view === 'loi-giai')) {
            collectSectionOutline(section, 'loi-giai', (node,label,depth=0) => add(node,label,depth+1));
          }
          addActivityLabels(section, 2);
        });
        return;
      }
      sections.forEach(section => {
        const heading = $(':scope > .reading-region > h2', section);
        if (!heading) return;
        add(section, nodeText(heading, {omitReadingLabel:true}));
        if (section.contains(overview)) {
          addOverview(1);
          if (tabOverview) return;
        }
        collectSectionOutline(section, section.id, (node,label,depth=0) => add(node,label,depth+1),
          section.id === 'phieu-luyen' && Boolean($('#dinh-huong-luyen-tap [data-lesson-intro-end]', section)),
          section.id === 'on-lai' && Boolean($('#cach-thuc-hien-on-lai [data-lesson-intro-end]', section)));
        addActivityLabels(section, 2);
      });
      return;
    }
    collectSectionOutline(current, view, add, groupPractice, groupReview);
    addActivityLabels(current, 1);
    if (!showOutlineKinds || view === 'on-nen') return;

    for (const node of $$(`[id]${activity}:not([data-zo-lead], [data-zo-function="function.guided_thinking"])`, current)) {
      if (seen.has(node.id)) continue;
      const title = $('.zo-activity-label, .zo-task-title', node)
        || $(':scope > summary, :scope > p:first-child > strong, h3, h4, h5', node);
      const label = nodeText(title, {omitReadingLabel:true});
      if (/^(Nhiệm vụ|Ví dụ|Điểm dừng)(?:\s|$)/iu.test(label)) add(node, label, 1);
    }
    const headingDepths = new Map(outlineLinks.filter(({a}) => a.dataset.outlineKind === 'heading')
      .map(({a, node}) => [node, Number(a.dataset.depth)]));
    for (const {a, node} of outlineLinks) {
      if (a.dataset.outlineKind !== 'activity') continue;
      for (let owner = node.parentElement; owner && owner !== current; owner = owner.parentElement) {
        if (!headingDepths.has(owner)) continue;
        a.dataset.depth = String(Math.min(headingDepths.get(owner) + 1, 3));
        break;
      }
    }
    outlineLinks.sort((left, right) =>
      left.node.compareDocumentPosition(right.node) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1);
  }
  function collectSectionOutline(current, sectionView, add, groupPractice, groupReview) {
    if (sectionView === 'nhat-ky' && $('#huong-dan-ghi-nhat-ki [data-lesson-intro-end]',current)) {
      if (['R7-G01','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code)) {
        for (const heading of $$('h3:is(#ghi-nhanh-nhat-ki,#ghi-chi-tiet-nhat-ki)', current)) add(heading, nodeText(heading));
      }
      return;
    }
    if (sectionView === 'tai-tai-lieu') return;
    if (sectionView === 'nguon' && ($('#tai-lieu-doi-chieu',current) || (root.dataset.r1Code === 'R5-G09' && $('#tai-lieu-noi-dung',current)) || (root.dataset.r1Code === 'R6-G01' && $('#r6g01-table-07',current)) || (root.dataset.r1Code === 'R6-G02' && $('#tai-lieu-doi-chieu',current)) || (root.dataset.r1Code === 'R6-G03' && $('#tai-lieu-doi-chieu',current)))) return;
    if (sectionView === 'on-nen') {
      const cards = $$('details.r1-foundation-unit[id]', current);
      if (cards.length && !$('[data-zo-foundation-layout="local-practice"]', current)) {
        cards.forEach(card => {
          const title = $(':scope > summary > h3', card) || $(':scope > summary', card);
          add(card, nodeText(title, {omitReadingLabel:true}));
          if (root.dataset.r1Code === 'R3-G01' || $('[data-zo-foundation-layout="nested-practice"]', current)) {
            for (const task of $$('[data-zo-type="task"][id]', card)) {
              add(task, nodeText($('.zo-activity-label, h4', task), {omitReadingLabel:true}), 1);
            }
          }
        });
        return;
      }
    }
    if (sectionView === 'tu-kiem-tra' && $('[data-zo-test-layout="paper"]', current)) {
      for (const group of $$(':scope > section[id]', current)) {
        const title = $('h3', group);
        if (!title) continue;
        add(group, nodeText(title, {omitReadingLabel:true}));
        for (const item of $$('[data-zo-type="task"][id], [data-zo-type="checkpoint"][id]', group)) {
          const selector = ['R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G07','R7-G01','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code)
            ? '.zo-activity-label, h4, :scope > p:first-child > strong'
            : '.zo-activity-label, h4';
          const label = $(selector, item);
          add(item, nodeText(label, {omitReadingLabel:true}), 1);
        }
      }
      return;
    }
    const bindingView = {'phieu-luyen':'luyen-tap','tu-kiem-tra':'kiem-tra'}[sectionView] || sectionView;
    const declared = authoredContents.find(g => g.view === bindingView);
    if (declared) {
      function visit(items,depth=0) {
        items.forEach(item => {
          const node = document.getElementById(item.target);
          add(node,item.label,depth);
          if (item.children?.length) {
            visit(item.children,depth+1);
          } else if (sectionView === 'loi-giai' && node?.matches('[data-zo-solution-group]')) {
            $$('details.r1-solution[id]',node).forEach(answer => {
              add(answer,nodeText($(':scope > summary',answer), {omitReadingLabel:true}),depth+1);
            });
          }
        });
      }
      visit(declared.items); return;
    }
    if (current === editedTest) {
      for (const group of $$(':scope > section[id]', current)) {
        add(group,nodeText($('h3',group),{omitReadingLabel:true}));
        for (const item of $$('[data-zo-type="task"][id], [data-zo-type="checkpoint"][id]',group)) {
          add(item,nodeText($('.zo-activity-label,h4',item),{omitReadingLabel:true}),1);
        }
      }
      return;
    }
    if (sectionView === 'sua-loi' && $(':scope > section[data-zo-review-disclosure="closed"]', current)) {
      for (const group of $$(':scope > section[id]', current)) {
        add(group,nodeText($('h3',group),{omitReadingLabel:true}));
        for (const task of $$('[data-zo-type="task"][id]',group)) {
          add(task,nodeText($('.zo-activity-label,h4',task),{omitReadingLabel:true}),1);
        }
      }
      return;
    }
    if (current === practiceReview
        || (root.dataset.r1Code === 'R3-G01' && ['phieu-luyen','tu-kiem-tra'].includes(sectionView))) {
      for (const group of $$(':scope > section[id]', current)) {
        add(group, nodeText($('h3', group), {omitReadingLabel:true}));
        for (const unit of $$('[data-zo-type="task"][id], [id^="diem-dung"]', group)) {
          const title = $('.zo-activity-label, :scope > p:first-child > strong, h4', unit);
          add(unit, nodeText(title, {omitReadingLabel:true}), 1);
        }
      }
      return;
    }
    if (groupPractice || (root.dataset.r1Code === 'R6-G04' && sectionView === 'phieu-luyen'
                          && $(':scope > section[data-zo-outline-group="true"]', current))) {
      const groups = $$(':scope > section[id]', current);
      for (const group of groups) {
        const heading = $('h3', group);
        if (!heading) continue;
        const marked = group.hasAttribute('data-zo-outline-group') || heading.hasAttribute('data-zo-outline-group');
        add(group, nodeText(heading, {omitReadingLabel:true}), marked ? 0 : 1);
        if (!marked) continue;
        for (const unit of $$('[data-zo-type="task"][id], [data-zo-type="checkpoint"][id]', group)) {
          const title = $('.zo-activity-label,h3,h4', unit);
          if (title) add(unit, nodeText(title, {omitReadingLabel:true}), 1);
        }
      }
      return;
    }
    if (groupReview) {
      $$('details.r01-review-round', current).forEach(round => {
        const task = $('.zo-learning-task[id]', round);
        const checkpoint = $('[data-zo-type="checkpoint"][id]', round);
        const section = round.closest('section[data-zo-review-disclosure][id]');
        add(section || task, nodeText($('summary', round)));
        if (section && task) add(task, nodeText($('.zo-activity-label,h3,h4', task)), 1);
        if (checkpoint) add(checkpoint, nodeText($('.zo-activity-label,h3,h4', checkpoint)), 1);
      });
      return;
    }
    const items = $$('h3,h4,h5,.zo-activity-title,.zo-lesson-activity,details[id]',current);
    let hasEntries = false;
    function addEntry(node, label, depth) {
      if (!node?.id || !label) return;
      hasEntries = true;
      add(node, label, depth);
    }
    items.forEach(n => {
      if (n.matches('h3,h4,h5')) {
        const target = n.dataset.anchorId && document.getElementById(n.dataset.anchorId);
        const checkpointSummary = sectionView === 'bai-hoc' && n.parentElement.matches('summary')
          && target?.matches('[data-zo-type="checkpoint"]') && target.contains(n);
        if (n.closest('.zo-lesson-activity') || (n.closest('details') && !checkpointSummary)) return;
        const depth = Number(n.tagName.slice(1))-3;
        addEntry(target || n.closest('[id]'),nodeText(n),depth);
      } else if (n.matches('.zo-activity-title')) {
        const target = n.dataset.anchorId && document.getElementById(n.dataset.anchorId);
        addEntry(target || n.closest('[id]'), nodeText(n, {omitReadingLabel:true}), 1);
      } else if (n.matches('.zo-lesson-activity')) {
        if (n.hasAttribute('data-zo-lead')) return;
        const title = $('p > strong,.zo-task-title',n);
        const target = n.id ? n : $('[id]',n);
        addEntry(target,nodeText(title),n.parentElement.closest('.level4,.zo-knowledge-section')?2:1);
      } else if (!n.parentElement.closest('details') && !n.closest('#bai-hoc')) {
        addEntry(n,nodeText($('summary',n)),0);
      }
    });
    if (!hasEntries) add(current,labels[sectionView]||sectionView);
  }
  for (const task of $$('#bai-hoc div[data-zo-type="task"][data-zo-function="function.self_check"]', root)) {
    const title = $$(':scope > p', task).find(p => /^Nhiệm vụ\s+\d/iu.test(nodeText(p)));
    if (!title) continue;

    const details = document.createElement('details');
    for (const {name, value} of task.attributes) details.setAttribute(name, value);
    details.classList.add('zo-lesson-task-disclosure');

    const summary = document.createElement('summary');
    for (const {name, value} of title.attributes) summary.setAttribute(name, value);
    for (const paragraph of $$(':scope > p:has(> span[id]:only-child:empty)', task)) {
      if (paragraph.textContent.trim() || !(paragraph.compareDocumentPosition(title) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
      summary.append(paragraph.firstElementChild);
      paragraph.remove();
    }
    summary.append(...title.childNodes);
    title.remove();

    const content = document.createElement('div');
    content.className = 'zo-lesson-task-content';
    content.append(...task.childNodes);
    details.append(summary, content);
    task.replaceWith(details);
  }
/* /zo-section-style */
  let disclosureReloadGuard;
  document.addEventListener('click', event => {
    if (event.defaultPrevented) return;
    const target = event.target;
    if (target.matches(':is(.reader-content, #tong-quan) details')) {
      const summary = $(':scope > summary:not([hidden])', target);
      if (summary && (!target.open || event.clientY <= summary.getBoundingClientRect().bottom)) {
        summary.click();
      }
      return;
    }
    if (target.closest('a, button, input, select, textarea, label, [role="button"]')) return;
    const heading = target.closest('h2, h3');
    const button = heading && $(':scope > .zo-full-text-toggle', heading);
    if (button?.getClientRects().length) button.click();
  });

  function addReadingDisclosure(heading, details, summary) {
    const title = nodeText(heading);
    const button = document.createElement('button');
    if (!details.id) details.id = heading.dataset.anchorId + '-noi-dung';
    details.classList.add('zo-full-text-disclosure');
    summary.hidden = true;
    summary.dataset.zoOutlineLabel = title;
    button.type = 'button';
    button.className = 'zo-full-text-toggle';
    button.setAttribute('aria-controls', details.id);
    function updateToggle() {
      button.setAttribute('aria-expanded', String(details.open));
      button.setAttribute('aria-label', (details.open ? 'Thu gọn ' : 'Mở ') + title);
    }
    button.addEventListener('click', () => {
      disclosureReloadGuard?.abort();
      details.open = !details.open;
      updateToggle();
    });
    details.addEventListener('toggle', updateToggle);
    heading.append(button);
    updateToggle();
    return updateToggle;
  }
  const referenceDisclosures = new Map();
  if (tabOverview && ['R3-G01', 'R1-G02', 'R1-G03', 'R1-G04', 'R1-G05', 'R2-G01', 'R2-G02', 'R3-G02', 'R3-G03', 'R3-G04', 'R3-G05', 'R3-G06', 'R3-G07','R3-G08','R3-G09','R3-G10','R3-G11','R3-G12','R3-G13','R3-G14','R3-G15','R3-G16','R3-G17','R3-G18','R3-G19','R4-G01','R4-G02','R4-G03','R4-G04','R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03'].includes(root.dataset.r1Code)) {
    const nested = root.dataset.r1Code === 'R1-G02'
      ? '#tong-quan details > summary:has(> h3)'
      : ':is(#tong-quan, #on-nen, #sua-loi) details > summary:has(> h3), #mau-nhat-ki-chi-tiet > summary';
    for (const summary of $$(nested)) {
      const details = summary.parentElement;
      if (['R3-G05','R3-G06','R3-G07','R3-G08','R3-G09','R3-G10','R3-G11','R3-G12','R3-G13','R3-G14','R3-G15','R3-G16','R3-G17','R3-G18','R3-G19','R4-G01','R4-G02','R4-G03','R4-G04','R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04'].includes(root.dataset.r1Code) && details.id === 'mau-nhat-ki-chi-tiet') continue;
      const nestedHeading = $(':scope > h3', summary);
      if (nestedHeading) details.before(nestedHeading);
      addReadingDisclosure(details.previousElementSibling, details, summary);
    }
  }
/* zo-section-style journal-detail-disclosure */
  {
    const details = $('#nhat-ky details#mau-nhat-ki-chi-tiet:not(.zo-full-text-disclosure)', root);
    const heading = details?.previousElementSibling;
    const summary = details && $(':scope > summary', details);
    if (heading?.id === 'ghi-chi-tiet-nhat-ki' && summary) {
      addReadingDisclosure(heading, details, summary);
    }
  }
/* /zo-section-style */
  if (assembleLegacyOverview && root.dataset.r1Code === 'R7-G04') {
    for (const summary of $$('#tong-quan details > summary:has(> h3)')) {
      const details = summary.parentElement;
      const heading = $(':scope > h3', summary);
      details.before(heading);
      addReadingDisclosure(heading, details, summary);
    }
  }
  if (assembleLegacyOverview && root.dataset.r1Code === 'R7-G05') {
    for (const summary of $$('#tong-quan details > summary:has(> h3)')) {
      const details = summary.parentElement;
      const heading = $(':scope > h3', summary);
      details.before(heading);
      addReadingDisclosure(heading, details, summary);
    }
  }
  if (assembleLegacyOverview && ['R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code)) {
    for (const summary of $$('#tong-quan details > summary:has(> h3)')) {
      const details = summary.parentElement;
      const heading = $(':scope > h3', summary);
      details.before(heading);
      addReadingDisclosure(heading, details, summary);
    }
  }
  if (tabOverview && (root.dataset.r1Code === 'R3-G01' || assembleLegacyOverview)) {
    for (const id of ['nguon', 'tai-tai-lieu']) {
      const heading = $(`#${id} > .reading-region > h2`, root);
      if (!heading) continue;
      const details = document.createElement('details');
      details.className = 'zo-reference-disclosure';
      const summary = document.createElement('summary');
      details.append(summary);
      while (heading.nextSibling) details.append(heading.nextSibling);
      heading.after(details);
      referenceDisclosures.set(id, {details, updateToggle: addReadingDisclosure(heading, details, summary)});
    }
  }

  for (const summary of $$('details.zo-block:not(.zo-learning-video) > summary', root)) {
    if (/^Đọc thêm(?:\s|[:—–-]|$)/iu.test(summary.textContent.trim())) {
      summary.parentElement.classList.add('zo-learning-context-note');
    }
  }
  for (const guide of $$('#on-nen details.zo-learning-guidance', root)) {
    if ($(':scope > summary', guide)?.textContent.trim() === 'Đối chiếu bước vừa làm') {
      guide.classList.add('zo-foundation-comparison');
    }
  }
  for (const details of $$('#sua-loi .zo-learning-task[data-zo-type="task"] details.zo-learning-guidance', root)) {
    const summary = $(':scope > summary', details);
    const body = $(':scope > .zo-block-body', details);
    if (summary?.textContent.trim() !== 'Mở đề tự kiểm' || !body) continue;
    const prompt = document.createElement('div');
    prompt.className = 'zo-remediation-prompt';
    if (details.id) prompt.id = details.id;
    if (body.id) {
      body.classList.remove('zo-block-body');
      prompt.append(body);
    } else {
      prompt.append(...body.childNodes);
    }
    details.replaceWith(prompt);
  }

  const activityHeadingOwner = '[data-zo-type="task"], [data-zo-type="example"], [data-zo-type="checkpoint"], .zo-lesson-activity, .zo-test-checkpoint-frame, [id^="diem-dung"], .overview-mode, .reader-course-support';
  const layoutMarker = '[hidden], [data-reading-label], script, template';
  const transparentRegion = 'section:not(.zo-block), .reading-region, .zo-block-body, .overview-introduction, .zo-full-text-disclosure';
  for (const heading of new Set([...$$('h3', root), ...$$('h3', overview)])) {
    const viewSection = heading.closest('.level2, #tong-quan');
    if (!viewSection || heading.closest(activityHeadingOwner)) continue;
    heading.classList.add('zo-section-heading');

    const summary = heading.parentElement.closest('summary');
    const disclosure = summary || heading.nextElementSibling?.matches('details.zo-full-text-disclosure');
    let sectionStart = summary?.parentElement || heading;
    let previous;
    // The heading may sit at the start of several transparent reading wrappers.
    while (sectionStart.parentElement !== viewSection.parentElement) {
      previous = sectionStart.previousElementSibling;
      while (previous?.matches(layoutMarker)) previous = previous.previousElementSibling;
      if (previous || sectionStart.parentElement === viewSection) break;
      if (!sectionStart.parentElement.matches(transparentRegion)) break;
      sectionStart = sectionStart.parentElement;
    }
    if (!previous || previous.matches('h2, .reading-region:has(> h2:only-child)')) continue;
    sectionStart.classList.add('zo-section-heading-transition');
    if (disclosure) sectionStart.classList.add('zo-section-heading-disclosure');
    // Remove only trailing space before the title. Keep the padding inside content frames.
    for (let tail = previous; tail;) {
      tail.classList.add('zo-before-section-heading');
      if (!tail.matches(transparentRegion)) break;
      let child = tail.lastElementChild;
      while (child?.matches(layoutMarker)) child = child.previousElementSibling;
      tail = child;
    }
  }

  const reviewActivity = '[data-zo-function="function.review"][data-zo-type="task"], :is(section, div, aside)[data-zo-type="checkpoint"]';
  const reviewRegion = '.reading-region, .zo-block-body';
  const review = $('#on-lai', root);
  if (review) {
    for (const frame of $$(reviewActivity, review)) {
      if (frame.parentElement.closest(reviewActivity)) continue;
      frame.classList.add('zo-review-activity');
      let start = frame;
      let previous;
      while (true) {
        previous = start.previousElementSibling;
        while (previous?.matches(layoutMarker)) previous = previous.previousElementSibling;
        if (previous || !start.parentElement.matches(reviewRegion)) break;
        start = start.parentElement;
      }
      if (!previous) continue;
      start.classList.add('zo-review-activity-start');
      for (let tail = previous; tail;) {
        tail.classList.add('zo-before-review-activity');
        if (!tail.matches(reviewRegion)) break;
        let child = tail.lastElementChild;
        while (child?.matches(layoutMarker)) child = child.previousElementSibling;
        tail = child;
      }
    }
  }

  let anchorGuard;
  function alignReaderAnchor(node) {
    // Opening disclosures and loading figures above the target can move it
    // after the first layout. Never compete with a later route or user input.
    const guard = anchorGuard = new AbortController();
    const stop = () => guard.abort();
    const align = () => {
      if (guard.signal.aborted || !node.getClientRects().length) return;
      const margin = parseFloat(getComputedStyle(node).scrollMarginTop) || 0;
      const delta = node.getBoundingClientRect().top - margin;
      if (Math.abs(delta) > 1) window.scrollBy({top:delta, behavior:'instant'});
    };
    for (const event of ['wheel','touchstart','pointerdown','keydown'])
      window.addEventListener(event, stop, {once:true, passive:true, signal:guard.signal});
    // A lazy figure can finish after the document load event. Its new height
    // may also be offset by another disclosure collapsing in the same frame.
    const observer = new ResizeObserver(align);
    observer.observe(node.closest('.level2') || root);
    root.addEventListener('load', align, {capture:true, signal:guard.signal});
    guard.signal.addEventListener('abort', () => observer.disconnect(), {once:true});
    align();
    requestAnimationFrame(align);
  }
  function renderRoute(target, options = {}) {
    anchorGuard?.abort();
    disclosureReloadGuard?.abort();
    disclosureReloadGuard = undefined;
    const oldTarget = target;
    const explicitFoundationTask = ['R4-G02','R4-G03','R4-G04','R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G05','R6-G06','R6-G07'].includes(root.dataset.r1Code)
      && document.getElementById(target)?.closest('#on-nen [data-zo-type="task"][id]');
    const explicitG05RemediationTask = ['R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G05','R6-G06','R6-G07','R7-G01'].includes(root.dataset.r1Code)
      && document.getElementById(target)?.closest('#sua-loi :is([data-zo-type="task"],[data-zo-prompt-part="independent"])[id]');
    const reloadedPanel = options.reload && !explicitFoundationTask && !explicitG05RemediationTask ? document.getElementById(target)?.closest(
      '#on-nen details.r1-foundation-unit[id], :is(#on-lai,#sua-loi) [data-zo-review-disclosure="closed"][id]'
    ) : null;
    if (reloadedPanel) {
      target = reloadedPanel.id;
      options = {...options, position:undefined, scroll:undefined};
    }
    target = orientationTarget(target, options.mode);
    const migrated = oldTarget !== target;
    const staleOverviewPosition = topicOverview && options.position?.view === 'tong-quan'
      && options.position.overviewLayout !== overviewLayout;
    if (migrated || staleOverviewPosition || (topicOverview && options.position?.view === 'bat-dau')) {
      options = {...options, position:undefined, scroll:undefined};
    }
    suppressSave = true;
    $('#save-position').disabled = true; $('#mobile-save').disabled = true;
    const version = ++renderVersion;
    const previousView = view;
    view = options.mode === 'toan-van' ? 'toan-van' : sectionFor(target);
    const legacyGuidance = topicOverview && view === 'toan-van' && options.mode !== 'toan-van' && target !== 'toan-van';
    if (migrated || legacyGuidance) history.replaceState({...history.state,zoView:view}, '', routeUrl(target,view));
    document.body.classList.toggle('overview-open', topicOverview && view === 'tong-quan');
    if (view === 'tu-kiem-tra' && !options.returning && previousView !== view && !origin) testEnded = false;
    if (!testEnded) testReviewPanels.forEach(panel => {panel.open = false;});
    if (view === 'nhat-ky' && target === 'nhat-ky') {
      const journalTemplate = $('#nhat-ky details#mau-nhat-ki-chi-tiet', root);
      if (journalTemplate) journalTemplate.open = false;
    }
    const fullText = view === 'toan-van';
    if (assembleLegacyOverview && fullTextOverview) {
      const oldHeading = $(':scope > h2', fullTextOverview);
      const currentHeading = $('.zo-overview-print-heading', overview);
      if (oldHeading && currentHeading) oldHeading.textContent = nodeText(currentHeading);
    }
    if (fullText && fullTextOverview) {
      if (fullTextOverview.nextElementSibling !== overview) fullTextOverview.after(overview);
    } else if (overview.nextElementSibling !== overviewHome) {
      overviewHome.before(overview);
    }
    overview.hidden = view !== 'tong-quan' && !(fullText && fullTextOverview);
    root.hidden = view === 'tong-quan';
    root.classList.toggle('reading-full-text', fullText);
    root.classList.toggle('reading-single-section', topicOverview && !fullText && view !== 'tong-quan');
    sections.forEach(section => section.hidden = !fullText && section.id !== view);
    for (const [id, {details, updateToggle}] of referenceDisclosures) {
      if (!fullText || previousView !== view || options.initial) details.open = !fullText;
      if (fullText && target === id) details.open = true;
      updateToggle();
    }
    $$('[data-view]').forEach(a => {
      if (a.dataset.view === view) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    if (diagnostic) diagnostic(target, view);
    viewLabel.textContent = labels[view] || view;
    viewLabel.classList.toggle('zo-reader-view-heading', fullText);
    if (readerHeading) {
      readerHeading.hidden = view !== 'tong-quan' && !mainLearningViews.has(view);
      viewLabel.hidden = !readerHeading.hidden;
      readerHeading.textContent = viewLabel.textContent;
    }
    $('#mobile-view').textContent = labels[view] || view;
    updateReturnContext();
    const current = view === 'tong-quan' ? $('#tong-quan') : view === 'toan-van' ? root : document.getElementById(view);
    const practiceIntro = view === 'phieu-luyen' && $('#dinh-huong-luyen-tap [data-lesson-intro-end]', current);
    const reviewIntro = view === 'on-lai' && $('#cach-thuc-hien-on-lai [data-lesson-intro-end]', current);
    outlineNav.setAttribute('aria-label', 'Mục lục ' + (labels[view] || view).toLowerCase());
    rebuildOutline(current, Boolean(practiceIntro), Boolean(reviewIntro));
    updateOutline();
    updatePageNavigation();
    const node = document.getElementById(target);
    const reloadedDisclosure = reloadedPanel?.matches('details') ? reloadedPanel
      : reloadedPanel && $(':scope > details.r01-review-round', reloadedPanel);
    if (reloadedDisclosure?.matches('.r1-foundation-unit, .r01-review-round') && reloadedPanel.closest('#on-lai,#on-nen')) {
      const guard = new AbortController();
      disclosureReloadGuard = guard;
      const observer = new MutationObserver(() => {
        // Native fragment restoration can reveal the former inner target
        // even after the URL has been replaced with the round's heading.
        if (reloadedDisclosure.open) {
          reloadedDisclosure.open = false;
          reloadedPanel.scrollIntoView({block:'start',behavior:'instant'});
        }
      });
      observer.observe(reloadedDisclosure, {attributes:true,attributeFilter:['open']});
      guard.signal.addEventListener('abort', () => observer.disconnect(), {once:true});
      $(':scope > summary', reloadedDisclosure).addEventListener('click', () => guard.abort(), {signal:guard.signal});
    }
/* zo-section-style reader-lesson-entry */
    if (view === 'bai-hoc' && (target === 'bai-hoc' || options.initial)) {
      $$('#bai-hoc details.zo-lesson-task-disclosure[open]', root).forEach(task => { task.open = false; });
    }
    const initialTaskHeading = options.initial && view === 'bai-hoc'
      && (node?.matches('details.zo-lesson-task-disclosure')
        || node?.closest('details.zo-lesson-task-disclosure > summary'));
    const warmupAnswer = uniformOutline && (options.initial || options.returning)
      ? node?.closest('#loi-giai-khoi-dong details.r1-solution') : null;
    if (node && root.contains(node)) {
      if (!options.returning && node.matches('#loi-giai details.r1-solution[id]'))
        closeSolutionPrompt(node);
      if (node === warmupGroup || node.matches('#loi-giai, #loi-giai > section[data-zo-solution-group]')) {
        $$('details.r1-solution[open]', node).forEach(answer => { answer.open = false; });
      }
      if (reloadedPanel) {
        // A fragment inside a closed panel makes the browser reveal it on load.
        // The panel's own anchor keeps its heading reachable without opening it.
        if (reloadedDisclosure) reloadedDisclosure.open = false;
      } else if (warmupAnswer) {
        // A restored fragment inside a closed answer would make the browser reveal it.
        if (node !== warmupAnswer) history.replaceState(history.state, '', routeUrl(warmupAnswer.id, view));
        warmupAnswer.open = false;
      } else if (!initialTaskHeading && (testEnded || !isTestReview(node))) {
        openAncestors(node);
      }
    } else if (overviewOutlineStart && node && overview.contains(node)) {
      openAncestors(node);
    }
/* /zo-section-style */
    requestAnimationFrame(() => {
      if (version !== renderVersion) return;
      if (reloadedDisclosure) {
        reloadedDisclosure.open = false;
        reloadedPanel.scrollIntoView({block:'start',behavior:'instant'});
      } else if (warmupAnswer) {
        warmupAnswer.open = false;
        warmupAnswer.scrollIntoView({block:'start', behavior:'instant'});
      }
      else if (options.returnLink?.getClientRects().length && Number.isFinite(options.returnOffset)) {
        window.scrollTo({
          top: window.scrollY + options.returnLink.getBoundingClientRect().top - options.returnOffset,
          behavior: 'instant'
        });
      }
      else if (assembleLegacyOverview && fullText && options.initial) {
        // A deep full-text URL is an explicit anchor. Saved scroll pixels can
        // place that heading under the sticky tools, especially after reflow.
        const align = () => {
          if (version !== renderVersion) return;
          const y = node && target !== 'toan-van'
            ? window.scrollY + node.getBoundingClientRect().top - 155 : 0;
          window.scrollTo({top: Math.max(0, y), behavior:'instant'});
        };
        align();
        // Above-anchor content can change height while fonts and images
        // settle. Do not realign after the reader has started interacting.
        const alignment = new AbortController();
        for (const e of ['wheel', 'pointerdown', 'keydown', 'touchstart'])
          window.addEventListener(e, () => alignment.abort(), {once:true, passive:true, signal:alignment.signal});
        const pageLoaded = document.readyState === 'complete' ? Promise.resolve()
          : new Promise(resolve => window.addEventListener('load', resolve, {once:true}));
        Promise.all([pageLoaded, document.fonts.ready]).then(() => {
          requestAnimationFrame(() => {
            if (!alignment.signal.aborted) align();
            alignment.abort();
          });
        });
      }
      else if (options.position) restorePosition(options.position);
      else if (options.scroll !== undefined) window.scrollTo({top:options.scroll, behavior:'instant'});
      else if (target === view) window.scrollTo({top:0, behavior:'instant'});
      else if (!options.initial && node && target !== 'tong-quan' && target !== 'toan-van') alignReaderAnchor(node);
      else if (!options.initial || topicOverview && target === 'tong-quan') window.scrollTo({top:0, behavior:'instant'});
      else if (node && target !== view) alignReaderAnchor(node);
      if ((options.fromOutline || options.focusDestination) && node) {
        const disclosure = referenceDisclosures.get(node.id)?.details || (node.matches('details.zo-full-text-disclosure') ? node
          : $(':scope > details.zo-full-text-disclosure', node));
        const toggle = disclosure && $(':scope > .zo-full-text-toggle', disclosure.previousElementSibling);
        if (toggle) {
          anchorGuard?.abort();
          toggle.parentElement.scrollIntoView({block:'start', behavior:'instant'});
        }
        const destination = toggle || (node.matches('details') ? $(':scope > summary', node)
          : (node.matches('[data-zo-type="checkpoint"]') && $(':scope > .reading-region > details > summary', node))
            || $(':scope > .reading-region > :is(h2,h3,h4,h5), :scope > :is(h2,h3,h4,h5)', node) || node);
        if (destination && !destination.hasAttribute('tabindex') && !destination.matches('summary')) destination.tabIndex = -1;
        destination?.focus({preventScroll:true});
      }
      suppressSave = false;
      $('#save-position').disabled = false; $('#mobile-save').disabled = false;
      document.body.classList.add('zo-reader-ready');
      remember(); updatePositionButton();
    });
  }
  function navigate(target, options = {}) {
    openedAnswer = null;
    const fromOutline = options.fromOutline || (options.source && outlineNav.contains(options.source));
    const withinFullText = view === 'toan-van' && options.source && (root.contains(options.source) || fromOutline);
    target = orientationTarget(target, withinFullText ? 'toan-van' : undefined);
    const targetSection = sectionFor(target);
    const nextView = withinFullText ? 'toan-van' : targetSection;
    const revealsSupport = supportViews.has(targetSection) || ['tong-quan','bai-hoc','toan-van'].includes(targetSection)
      || (targetSection === 'tai-tai-lieu' && !pdfDownloadsPaused);
    const fromTest = view === 'tu-kiem-tra' || (withinFullText && options.source.closest('#tu-kiem-tra'));
    if (!options.approved && !testEnded &&
        ((fromTest && revealsSupport) || isTestReview(document.getElementById(target)))) {
      if (fromOutline) closeOutline(true);
      requestTestEnd({target, options:{...options,fromOutline}});
      return;
    }
    saveHistoryPosition();
    const localFoundationOrigin = targetSection === 'on-nen' && $('[data-zo-foundation-layout="local-practice"]', root)
      ? options.source?.closest('.reader-content section[id]') : null;
    const reserveCaller = root.dataset.r1Code === 'R6-G02' && /^giai31[a-g]$/.test(target)
      ? options.source?.closest('#nv31 section.level4[id^="nv31"]')
      : root.dataset.r1Code === 'R6-G03' && target === 'giai30g'
        ? options.source?.closest('#nv30g')
        : (root.dataset.r1Code === 'R6-G04' && /^(giai30b|giai32f)$/.test(target))
          || (root.dataset.r1Code === 'R6-G05' && /^(lg24c|lg27e)$/.test(target))
          ? options.source?.closest('[data-zo-prompt-part="independent"][id]') : null;
    const foundationCaller = ['R6-G03','R6-G04','R6-G05'].includes(root.dataset.r1Code)
      ? options.source?.closest('#on-nen details.r1-foundation-unit[id]') : null;
    const r6g05CheckSupport = root.dataset.r1Code === 'R6-G05' && /^(nv24c|nv27c|nv27e)$/.test(target);
    const r6g06TestSupport = root.dataset.r1Code === 'R6-G06' && options.source?.closest('#pd04');
    const r6g07TestSupport = root.dataset.r1Code === 'R6-G07' && options.source?.closest('#pd05');
    const r7g01Support = ['R7-G01','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code) && options.source?.closest(
      '.zo-review-activity-start[id], .zo-test-checkpoint-frame[id], .r1-foundation-unit[id], .zo-learning-task[id]');
    const assembledCaller = (root.dataset.r1Code === 'R6-G04' || r6g05CheckSupport || r6g06TestSupport || r6g07TestSupport || r7g01Support) && withinFullText
      ? r7g01Support || options.source?.closest('.zo-review-activity-start[id], .zo-test-checkpoint-frame[id], .r1-foundation-unit[id]') : null;
    // R7-G01 has separately opened remediation subquestions with their own answers.
    const localRemediationPart = root.dataset.r1Code === 'R7-G01' && /^lg2[789][a-h]$/.test(target)
      ? document.getElementById(target.replace(/^lg/, 'nv')) : null;
    const exactRemediationPart = options.source && localRemediationPart?.closest('details')?.contains(options.source) ? localRemediationPart : null;
    const practiceRepairCaller = withinFullText && targetSection === 'sua-loi'
      && options.source.closest('#phieu-luyen [data-zo-type="checkpoint"][id]');
    const solutionContextCaller = options.source?.closest('.zo-solution-prompt')?.closest('details.r1-solution[id]');
    const caller = practiceRepairCaller || exactRemediationPart || reserveCaller || solutionContextCaller || options.source?.closest('.zo-learning-task[id], [data-zo-type="checkpoint"][id]') || foundationCaller || localFoundationOrigin || assembledCaller;
    const assembledSupport = (root.dataset.r1Code === 'R6-G04' || r6g05CheckSupport || r6g06TestSupport || r6g07TestSupport || r7g01Support) && withinFullText && caller
      && ['bai-hoc', 'on-nen', 'sua-loi'].includes(targetSection) && sectionFor(caller.id) !== targetSection;
    const contextualLink = (options.source && root.contains(options.source) && nextView !== view && target !== nextView)
      || (view === 'tu-kiem-tra' && nextView !== view && revealsSupport);
    // In full text, the practice checkpoint and its retry task share the view.
    // Keep an explicit return to the checkpoint, just as in the separate card.
    const continuingPracticeRepair = origin?.withinPracticeRepair && withinFullText
      && options.source.closest('#sua-loi') && ['sua-loi','loi-giai'].includes(targetSection);
    if (practiceRepairCaller || ((assembledSupport || (nextView !== view && (supportViews.has(nextView) || contextualLink))) && !origin)) {
      origin = position(); originFocus = practiceRepairCaller ? options.source : document.activeElement;
      if (assembledSupport || practiceRepairCaller) origin.withinAssembledSupport = true;
      if (practiceRepairCaller) origin.withinPracticeRepair = true;
      if (caller) {
        origin.target = caller.id;
        origin.label = nodeText(solutionContextCaller === caller ? $('summary', caller) : $('h3,h4,h5,.zo-activity-label', caller)) || origin.label;
        origin.offset = caller.getBoundingClientRect().top;
      }
    } else if (!supportViews.has(nextView) && !contextualLink && !assembledSupport && !continuingPracticeRepair
        && !(withinFullText && exactRemediationPart && origin?.withinAssembledSupport)) origin = null;
    let solutionReturn = null;
    // Preserve a separate return to the test's common eye in the assembled view.
    // Individual answers continue returning to their questions.
    const assembledTestReturn = (['R3-G06','R3-G07','R3-G08','R3-G09','R3-G10','R3-G11','R3-G12','R3-G13','R3-G14','R3-G15','R3-G16','R3-G17','R3-G18','R3-G19','R4-G01','R4-G02','R4-G03','R4-G04','R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G05','R6-G06','R6-G07','R7-G01','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code) || (withinFullText && ['R2-G01','R2-G02','R3-G02','R3-G03','R3-G04','R3-G05'].includes(root.dataset.r1Code)))
      && target === testGroup?.id && options.source === assessmentLink;
    // A remediation answer can retain plain legacy footer links.
    // The reader button still returns to the exact task that opened it.
    const answer = document.getElementById(target);
    const remediationReturn = Boolean(caller?.matches('[data-zo-function="function.remediation"]')
      && caller.closest('#sua-loi') && answer?.closest('#loi-giai')
      && ((caller.dataset.zoTask && caller.dataset.zoTask === answer.closest('[data-zo-task]')?.dataset.zoTask)
        || $$('a[href^="#"]', answer).some(link => link.hash === '#' + caller.id)));
    if ((nextView === 'loi-giai' || withinFullText)
        && (solutionReturnControls.has(target) || assembledTestReturn || remediationReturn)
        && options.source && root.contains(options.source) && !options.source.closest('#loi-giai')
        && ['Xem lời giải', 'Xem công thức để kiểm tra'].includes(nodeText(options.source))) {
      const sourceHref = options.source.getAttribute('href');
      const sourceIndex = solutionSourceLinks(sourceHref).indexOf(options.source);
      const sourceOffset = options.source.getBoundingClientRect().top;
      const sourcePosition = position();
      if (assembledTestReturn) {
        sourcePosition.target = ['R6-G07','R7-G01'].includes(root.dataset.r1Code) ? 'sau-kiem' : root.dataset.r1Code === 'R6-G06' ? 'ket-thuc-kiem' : ['R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code) ? 'cach-thuc-hien-sau-kiem-tra' : 'sau-khi-hoan-thanh-kiem-tra';
        sourcePosition.label = nodeText(document.getElementById(sourcePosition.target)?.querySelector('h3')) || sourcePosition.label;
      } else if (caller) {
        sourcePosition.target = caller.id;
        sourcePosition.offset = caller.getBoundingClientRect().top;
        if (caller.matches('[data-zo-function="function.remediation"]')) {
          const taskLabel = $(':scope > .reading-region > .zo-activity-title > .zo-activity-label', caller);
          sourcePosition.label = nodeText(taskLabel)
            || (caller.dataset.zoNumber ? 'Nhiệm vụ ' + caller.dataset.zoNumber : sourcePosition.label);
        }
        if (exactRemediationPart) sourcePosition.label = nodeText($('summary', exactRemediationPart.closest('details'))) || sourcePosition.label;
        if (['R3-G02','R3-G03','R3-G04','R3-G05','R3-G06','R3-G07','R3-G08','R3-G09','R3-G10','R3-G11','R3-G12','R3-G13','R3-G14','R3-G15','R3-G16','R3-G17','R3-G18','R3-G19','R4-G01','R4-G02','R4-G03','R4-G04','R4-G05','R4-G06','R5-G01','R5-G02','R5-G03','R5-G04','R5-G05','R5-G06','R5-G07','R5-G08','R5-G09','R6-G01','R6-G02','R6-G03','R6-G04','R6-G05','R6-G06','R6-G07','R7-G01','R7-G02','R7-G03','R7-G04','R7-G05','R8-G01','R8-G02','R8-G03','R8-G04','R8-G05','R8-G06'].includes(root.dataset.r1Code) && caller.closest('#phieu-luyen')) {
          const taskHeading = $('h4,h5,.zo-activity-label', caller) || $('h3', caller);
          sourcePosition.label = nodeText(taskHeading) || sourcePosition.label;
        }
      }
      solutionReturn = {target, position:sourcePosition, sourceHref, sourceIndex, sourceOffset, remediation:remediationReturn};
    }
    // D0 provides its own exact return beside each answer, including in full text.
    if (diagnostic) origin = null;
    history.pushState({zoOrigin:origin,zoView:nextView,zoTestEnded:testEnded,zoSolutionReturn:solutionReturn}, '', routeUrl(target,nextView));
    const mobileWasOpen = options.fromDrawer || document.body.classList.contains('nav-open');
    closeNav(false);
    renderRoute(target, {...options,mode:nextView,fromOutline});
    if (mobileWasOpen) {const main = $('#main-content'); main.tabIndex = -1; main.focus({preventScroll:true});}
  }
  document.addEventListener('click', event => {
    const a = event.target.closest('a[href]');
    if (!a || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const u = new URL(a.href, location.href);
    if (u.origin === location.origin && u.pathname !== location.pathname) {
      const destination=catalog.find(c=>new URL(c.url,location.href).pathname===u.pathname);
      const foundation=u.pathname.endsWith('/_dung_chung/nen/so_gan_dung_sai_so.html');
      const pdf=u.pathname.endsWith('.pdf');
      if(view==='tu-kiem-tra' && !testEnded && (destination||foundation||pdf)) {
        event.preventDefault();requestTestEnd({href:u.href});return;
      }
      if((destination||foundation)&&root.contains(a)) {
        const current=position();
        const caller=a.closest('.zo-learning-task[id],details[id],section[id],.reading-region[id]');
        const declared=u.searchParams.get('r1-return-page')===p.id ? document.getElementById(u.searchParams.get('r1-return')) : null;
        if(declared&&root.contains(declared))current.target=declared.id;
        else if(caller&&root.contains(caller))current.target=caller.id;
        u.searchParams.set('r1-return-page',p.id);
        u.searchParams.set('r1-return',current.target);u.searchParams.set('r1-return-view',current.view);
        const journalExample = p.id === 'r8_g01' && destination?.id === 'r1_g01'
          && a.closest('#mau-nhat-ky') && ['#lt02','#sc02'].includes(u.hash);
        if (journalExample && current.view === 'toan-van') {
          u.searchParams.delete('r1-view');
          u.searchParams.set('view', 'toan-van');
        }
        if (['r1_g03','r1_g05','r3_g03','r3_g06'].includes(p.id) && destination && current.view === 'toan-van'
            && a.closest('#on-nen') && (u.searchParams.get('r1-view') === 'on-nen'
              || (p.id === 'r1_g05' && a.closest('#g05-table-05'))
              || (['r3_g03','r3_g06'].includes(p.id) && a.closest('#huong-dan-on-nen')))) {
          u.searchParams.delete('r1-view');
          u.searchParams.set('view', 'toan-van');
        }
        a.href=u.href; // Preserve native link navigation, including browser tooling.
      }
      return;
    }
    if (u.origin !== location.origin || u.pathname !== location.pathname || !u.hash) return;
    let target; try {target = decodeURIComponent(u.hash.slice(1));} catch (_) {return;}
    const targetNode = document.getElementById(target);
    if (target !== 'tong-quan' && target !== 'toan-van' && !overviewAliases[target] && (!targetNode || !root.contains(targetNode) && !overview.contains(targetNode))) return;
    event.preventDefault(); navigate(target, {source:a});
  });
  window.addEventListener('popstate', () => {
    origin = history.state?.zoOrigin || null;
    testEnded = !!history.state?.zoTestEnded;
    closeNav(false); renderRoute(hashTarget(), {returning:true,mode:history.state?.zoView || new URLSearchParams(location.search).get('view'),position:history.state?.zoPosition});
  });
  supportGate.addEventListener('close', () => {
    const pending = pendingSupport; pendingSupport = null;
    if (supportGate.returnValue === 'end' && pending) {
      testEnded = true;
      if (pending.panel) {
        history.replaceState({...history.state, zoTestEnded:true}, '');
        pending.panel.open = true;
      } else if (pending.href) {
        location.assign(pending.href);
      } else {
        navigate(pending.target, {...pending.options, approved:true});
      }
    }
  });
  function returnToReadingPosition(context, focus, sourceOffset, parentOrigin = null) {
    if (!context) return;
    saveHistoryPosition();
    if (context.crossPage) {location.assign(context.url); return;}
    origin = parentOrigin;
    history.pushState({zoOrigin:parentOrigin,zoView:context.view,zoPosition:context,zoTestEnded:testEnded}, '', routeUrl(context.target,context.view));
    renderRoute(context.target, {returning:true, mode:context.view, position:context,
      returnLink:focus, returnOffset:sourceOffset});
    if (focus?.isConnected && focus.getClientRects().length) focus.focus({preventScroll:true});
  }
  function remediationParentOrigin(entry) {
    if (origin?.withinPracticeRepair && entry?.remediation) return origin;
    return root.dataset.r1Code === 'R7-G01' && /^nv2[789][a-h]$/.test(entry?.position?.target || '')
      && origin && origin.view !== 'sua-loi' ? origin : null;
  }
  returnButton.addEventListener('click', () => {
    const entry = activeSolutionReturn();
    returnToReadingPosition(returnContext(), entry ? solutionSourceLink(entry) : originFocus, entry?.sourceOffset,
      remediationParentOrigin(entry));
  });
  function updatePositionButton() {
    const pos = position();
    bookmarkPosition = pos;
    const saved = state.bookmarks.some(b => b.id === p.id && b.kind === 'position' && b.target === pos.target);
    $('#save-position').setAttribute('aria-pressed', String(saved));
    $('#save-position').setAttribute('aria-label', (saved ? 'Bỏ lưu vị trí: ' : 'Lưu chỗ đang đọc: ') + pos.label);
    $('#mobile-save').setAttribute('aria-pressed', String(saved));
  }
  function savePosition() {
    // Save the same reading location named by the visible control, even if
    // focusing the sticky toolbar changes the viewport during activation.
    const pos = bookmarkPosition || position();
    const add = $('#save-position').getAttribute('aria-pressed') !== 'true';
    const stored = setMark({...pos, kind:'position', title:p.title, code:p.code}, add);
    // Focusing a sticky control must not move the learner away from the saved spot.
    if (Math.abs(window.scrollY - pos.scroll) > 1) restorePosition(pos);
    if (stored) toast(add ? 'Đã lưu “' + pos.label + '”.' : 'Đã bỏ dấu lưu tại vị trí này.');
    updatePositionButton(); updateBadges();
  }
  syncView = updatePositionButton;
  $('#save-position').addEventListener('click', savePosition);
  $('#mobile-save').addEventListener('click', savePosition);
  $('#text-size').addEventListener('click', () => {
    const large = document.body.classList.toggle('large-type');
    $('#text-size').setAttribute('aria-label', large ? 'Dùng cỡ chữ thường' : 'Tăng cỡ chữ');
    $('#text-size').setAttribute('aria-pressed', String(large));
  });
  const focusToggle = $('#focus-mode');
  $('.exit-focus')?.remove();
  function setFocus(on) {
    document.body.classList.toggle('focus-on', on);
    focusToggle.setAttribute('aria-pressed', String(on));
    focusToggle.setAttribute('aria-label', on ? 'Thoát chế độ tập trung' : 'Bật chế độ tập trung');
  }
  focusToggle.addEventListener('click', () => setFocus(!document.body.classList.contains('focus-on')));
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || event.defaultPrevented || event.repeat ||
        !document.body.classList.contains('focus-on') || $('dialog[open]') || !outlineNav.hidden ||
        document.body.classList.contains('nav-open')) return;
    event.preventDefault();
    setFocus(false);
    focusToggle.focus({preventScroll: true});
  });
  const sidebar = $('#reader-sidebar'), media = matchMedia('(max-width:760px)');
  const sidebarScroll = $('#reader-nav-scroll', sidebar) || sidebar;
  const coursePicker = $('dialog#course-switcher', sidebar);
  if (coursePicker) {
    const trigger = $('.course-switcher-trigger', sidebar);
    const search = $('input[type="search"]', coursePicker);
    const list = $('.course-switcher-list', coursePicker);
    // The diagnostic is a separate entry on Home, not a topic.
    $('[data-course-page="d0"]', list)?.remove();
    const empty = $('.course-switcher-empty', list);
    let strands = $$('.course-switcher-strand', list);
    const words = value => clean(value).replace(/[^a-z0-9]+/g, ' ').trim();
    const indexTopics = () => $$('a[data-course-page]', list).map(link => {
      const code = words(link.dataset.coursePage);
      return {link, text: `${code} ${words(link.textContent)} ${code.replaceAll(' ', '')}`};
    });
    let topics = indexTopics();
    let current = $('a[aria-current="page"]', list);
    let localCatalog;

    async function syncLocalTopics() {
      const response = await fetch(trigger.href);
      if (!response.ok) return;
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      const payload = $('#page-data', page);
      if (!payload) return;
      const items = JSON.parse(payload.textContent).catalog;
      const groups = $$('.topic-strands > .topic-strand', page);
      if (!groups.length || !items?.some(item => item.id === data.course.id)) return;

      function topicLink(item) {
        const link = document.createElement('a');
        link.dataset.coursePage = item.id;
        link.href = new URL(item.url, response.url).href;
        link.textContent = item.title;
        if (item.id === data.course.id) link.setAttribute('aria-current', 'page');
        return link;
      }

      const rows = [];
      const byId = new Map(items.map(item => [item.id, item]));
      for (const group of groups) {
        const section = document.createElement('section');
        section.className = 'course-switcher-strand';
        const heading = document.createElement('h3');
        heading.id = `course-switcher-${group.getAttribute('aria-labelledby')}`;
        heading.textContent = $('h2', group).textContent;
        section.setAttribute('aria-labelledby', heading.id);
        section.append(heading);
        for (const card of $$('.course-card[data-course]', group)) {
          section.append(topicLink(byId.get(card.dataset.course)));
        }
        rows.push(section);
      }
      list.replaceChildren(...rows, empty);
      strands = $$('.course-switcher-strand', list);
      topics = indexTopics();
      current = $('a[aria-current="page"]', list);
      filterTopics();
      if (coursePicker.open && !search.value) scrollToCurrentTopic();
    }

    function filterTopics() {
      const terms = words(search.value).split(' ').filter(Boolean);
      let found = false;
      for (const {link, text} of topics) {
        link.hidden = !terms.every(term => text.includes(term));
        if (!link.hidden) found = true;
      }
      for (const strand of strands) strand.hidden = !$('a:not([hidden])', strand);
      empty.hidden = found;
      list.scrollTop = 0;
    }
    function scrollToCurrentTopic() {
      if (!current) return;
      const start = current.closest('.course-switcher-strand') || current;
      list.scrollTop = start.getBoundingClientRect().top - list.getBoundingClientRect().top;
    }
    trigger.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (coursePicker.open) return;
      search.value = '';
      filterTopics();
      coursePicker.showModal();
      if (!media.matches) search.focus({preventScroll: true});
      scrollToCurrentTopic();
      if (['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname)) {
        localCatalog ??= syncLocalTopics().catch(() => { localCatalog = undefined; });
      }
    });
    search.addEventListener('input', filterTopics);
    $('[data-close-course-switcher]', coursePicker).addEventListener('click', () => coursePicker.close());
    coursePicker.addEventListener('keydown', event => {
      if (event.key !== 'Escape') return;
      event.preventDefault();
      coursePicker.close();
    });
    coursePicker.addEventListener('click', event => {
      if (event.target.closest('a[aria-current="page"]') === current && current &&
          !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
        event.preventDefault();
        coursePicker.close();
      } else if (event.target === coursePicker) {
        const box = coursePicker.getBoundingClientRect();
        if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) {
          coursePicker.close();
        }
      }
    });
  }
  let sidebarScrollTimer;
  sidebarScroll.addEventListener('scroll', () => {
    sidebarScroll.classList.add('is-scrolling');
    clearTimeout(sidebarScrollTimer);
    sidebarScrollTimer = setTimeout(() => sidebarScroll.classList.remove('is-scrolling'), 700);
  }, {passive: true});
  function closeNav(focus = true) {
    const wasOpen = document.body.classList.contains('nav-open');
    document.body.classList.remove('nav-open'); $('.nav-scrim').hidden = true;
    $('#mobile-contents').setAttribute('aria-expanded','false');
    sidebar.inert = media.matches;
    if (focus && wasOpen) $('#mobile-contents').focus({preventScroll:true});
  }
  $('#mobile-contents').setAttribute('aria-expanded','false');
  $('#mobile-contents').setAttribute('aria-controls','reader-sidebar');
  $('#mobile-contents').addEventListener('click', () => {
    sidebar.inert = false; document.body.classList.add('nav-open'); $('.nav-scrim').hidden = false;
    $('#mobile-contents').setAttribute('aria-expanded','true'); $('.mobile-nav-close').focus();
  });
  $('.mobile-nav-close').addEventListener('click', () => closeNav());
  $('.nav-scrim').addEventListener('click', () => closeNav());
  document.addEventListener('keydown', event => {
    if (event.defaultPrevented || coursePicker?.open || !document.body.classList.contains('nav-open')) return;
    if (event.key === 'Escape') {event.preventDefault(); closeNav();}
    if (event.key === 'Tab') {
      const focusable = $$('a[href],button,summary', sidebar).filter(n => n.getClientRects().length);
      const first = focusable[0], last = focusable.at(-1);
      if (event.shiftKey && document.activeElement === first) {event.preventDefault();last.focus();}
      else if (!event.shiftKey && document.activeElement === last) {event.preventDefault();first.focus();}
    }
  });
  media.addEventListener('change', () => {closeNav(false);sidebar.inert=media.matches;});
  sidebar.inert = media.matches;
  // Local scrolling preserves the intended scale of mathematical figures/tables.
  $$('table', root).forEach(table => {
    if (table.closest('.table-scroll,.figure-viewport,.safe-table-scroll,.zo-course-table-frame')) return;
    const wrapper = document.createElement('div'); wrapper.className = 'safe-table-scroll'; wrapper.tabIndex = 0;
    wrapper.setAttribute('role','region'); wrapper.setAttribute('aria-label','Bảng nội dung; cuộn ngang khi cần');
    table.before(wrapper); wrapper.append(table);
  });
  window.addEventListener('resize', () => {
    const saved = history.state?.zoPosition;
    if (view !== 'toan-van' || suppressSave || saved?.view !== view ||
        saved.width === document.documentElement.clientWidth) return;
    restorePosition(saved);
    remember();
  });
/* zo-section-style reader-recent-position */
  window.addEventListener('scroll', () => {
    fitOutline();
    clearTimeout(scrollTimer); scrollTimer = setTimeout(() => {remember();updatePositionButton();}, 220);
    let active = null;
    outlineLinks.forEach(pair => {if (pair.node.getBoundingClientRect().top <= 190) active = pair; pair.a.removeAttribute('aria-current');});
    active?.a.setAttribute('aria-current','location');
  }, {passive:true});
  // The last visible reading position is saved by renderRoute or the scroll listener.
  // Measuring the page again as it is hidden can overwrite the correct heading.
  window.addEventListener('pagehide', () => clearTimeout(scrollTimer));
/* /zo-section-style */
  origin = history.state?.zoOrigin || null;
  const initialHistory = history.state?.zoPosition;
  testEnded = !!history.state?.zoTestEnded;
  const query = new URLSearchParams(location.search);
  if (query.has('resume') && originalRecent) {
    document.fonts.ready.then(() => {
      renderRoute(originalRecent.target || 'tong-quan', {returning:true,mode:originalRecent.view,position:originalRecent});
      loadCrossPageOrigin();
    });
  } else {
    const reload = performance.getEntriesByType('navigation')[0]?.type === 'reload';
    renderRoute(hashTarget(), {initial:true,reload,mode:query.get('view') || history.state?.zoView,position:initialHistory});
    loadCrossPageOrigin();
  }
})();

// Public aggregate only: no API credential or visitor details reach this page.
(() => {
  const footer = document.querySelector('.site-footer .footer-inner');
  if (!footer) return;
  const row = document.createElement('p');
  row.className = 'site-views';
  row.setAttribute('aria-live', 'polite');
  function lines(today, total) {
    const first = document.createElement('span'), second = document.createElement('span');
    first.textContent = 'Lượt xem trong ngày: ' + today;
    second.textContent = total;
    first.style.display = second.style.display = 'block';
    row.replaceChildren(first, second);
  }
  lines('đang tải…', 'Tổng lượt xem: đang tải…');
  footer.append(row);
  const local = ['127.0.0.1', 'localhost'].includes(location.hostname);
  const endpoint = local ? 'http://127.0.0.1:8878/api/site-views' : 'https://zo-math-site-views.khongvamot2024.workers.dev/api/site-views';
  let busy = false, last = null;
  const format = new Intl.NumberFormat('vi-VN');
  const date = value => new Date(value).toLocaleDateString('vi-VN', {timeZone:'Asia/Ho_Chi_Minh'});
  const vietnamDay = value => new Intl.DateTimeFormat('en-CA', {timeZone:'Asia/Ho_Chi_Minh',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(value));
  function show(value, stale) {
    const currentDay = value.day === vietnamDay(Date.now());
    lines(currentDay ? format.format(value.today) : 'chưa cập nhật', 'Tổng lượt xem tính từ ' + date(value.since) + ': ' + format.format(value.total));
    row.title = (stale || !currentDay ? 'Chưa cập nhật được số mới. ' : '') + 'Nguồn: Cloudflare. Cập nhật: ' + new Date(value.updated_at).toLocaleString('vi-VN') + '. Đã loại bot.';
  }
  async function refresh() {
    if (busy || document.hidden) return;
    busy = true;
    try {
      const response = await fetch(endpoint, {cache:'no-store',credentials:'omit',signal:AbortSignal.timeout(10000)});
      if (!response.ok) throw Error('Unavailable');
      const value = await response.json();
      if (value.source !== 'Cloudflare Web Analytics' || value.metric !== 'page_views' || value.scope !== 'website'
          || !Number.isSafeInteger(value.total) || value.total < 0 || value.exclude_bots !== true
          || !Number.isSafeInteger(value.today) || value.today < 0 || value.day_timezone !== 'Asia/Ho_Chi_Minh'
          || value.day !== vietnamDay(value.updated_at)
          || !Number.isFinite(Date.parse(value.since)) || !Number.isFinite(Date.parse(value.updated_at))
          || Date.parse(value.updated_at) > Date.now()+60000 || Date.parse(value.since) > Date.parse(value.updated_at)) throw Error('Invalid aggregate');
      last = value;
      show(value, value.stale === true || Date.now()-Date.parse(value.updated_at)>20*60000);
    } catch {
      if (last) show(last, true);
      else lines('chưa lấy được số liệu', 'Tổng lượt xem: chưa lấy được số liệu');
    } finally { busy = false; }
  }
  refresh();
  setInterval(refresh, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
})();

/* zo-section-style reader-cover-preview */
(() => {
  const coverTrigger = document.querySelector('.site-reader .nav-course-identity');
  const cover = coverTrigger?.querySelector('img.nav-course-cover');
  const content = document.querySelector('#main-content');
  if (!cover && !content?.querySelector('img')) return;

  const coverTitle = coverTrigger?.getAttribute('aria-label');
  const template = document.createElement('template');
  template.innerHTML = `
    <svg class="reader-cover-halo-defs" aria-hidden="true" focusable="false" width="0" height="0">
      <defs>
        <filter id="reader-cover-halo">
          <feGaussianBlur in="SourceAlpha" stdDeviation=".65"/>
          <feComponentTransfer result="edge"><feFuncA type="linear" slope="6"/></feComponentTransfer>
          <feFlood flood-color="white"/>
          <feComposite in2="edge" operator="in" result="halo"/>
          <feMerge><feMergeNode in="halo"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
      </defs>
    </svg>
    <dialog class="reader-cover-preview" aria-labelledby="reader-cover-preview-title">
      <header>
        <h2 id="reader-cover-preview-title"></h2>
        <form method="dialog"><button class="icon-button" aria-label="Đóng ảnh" autofocus>×</button></form>
      </header>
      <div class="reader-cover-preview-media"><img alt=""></div>
    </dialog>`;
  const dialog = template.content.querySelector('dialog');
  const heading = dialog.querySelector('h2');
  const image = dialog.querySelector('img');
  document.body.append(template.content);
  let opener;

  function openPreview(thumbnail, trigger, kind) {
    const src = thumbnail.currentSrc || thumbnail.src;
    if (!src || dialog.open) return;
    opener = trigger;
    dialog.dataset.previewKind = kind;
    dialog.toggleAttribute('data-vector-image', /\.svg(?:[?#]|$)|^data:image\/svg\+xml/i.test(src));
    heading.textContent = kind === 'cover' ? coverTitle || 'Ảnh bìa' : 'Ảnh học liệu';
    image.alt = thumbnail.alt.trim() || thumbnail.closest('figure')?.querySelector('figcaption')?.textContent.trim()
      || heading.textContent;
    image.src = src;
    dialog.showModal();
  }

  function activateFromKeyboard(event, trigger) {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    event.stopPropagation();
    if (!event.repeat) trigger.click();
  }

  if (cover) {
    coverTrigger.setAttribute('role', 'button');
    coverTrigger.setAttribute('aria-haspopup', 'dialog');
    coverTrigger.setAttribute('aria-label', coverTitle ? `Phóng to ảnh bìa: ${coverTitle}` : 'Phóng to ảnh bìa');
    coverTrigger.addEventListener('click', () => openPreview(cover, coverTrigger, 'cover'));
    coverTrigger.addEventListener('keydown', event => activateFromKeyboard(event, coverTrigger));
  }

  if (content) {
    const imageSelector = 'img[src], img[srcset]';
    const interactive = 'a[href], button, summary, [role="button"]';
    function enablePreviews(node) {
      if (node.nodeType !== Node.ELEMENT_NODE) return;
      const thumbnails = node.matches(imageSelector) ? [node] : node.querySelectorAll(imageSelector);
      for (const thumbnail of thumbnails) {
        if (thumbnail.closest(interactive)) continue;
        thumbnail.classList.add('course-image-preview-trigger');
        thumbnail.tabIndex = 0;
        thumbnail.setAttribute('role', 'button');
        thumbnail.setAttribute('aria-haspopup', 'dialog');
        thumbnail.setAttribute('aria-label', thumbnail.alt.trim() ? `Phóng to ảnh: ${thumbnail.alt.trim()}` : 'Phóng to ảnh');
      }
    }
    enablePreviews(content);
    const observer = new MutationObserver(records => {
      for (const record of records) for (const node of record.addedNodes) enablePreviews(node);
    });
    observer.observe(content, {childList: true, subtree: true});
    content.addEventListener('click', event => {
      if (event.target.matches('img.course-image-preview-trigger')) openPreview(event.target, event.target, 'image');
    });
    content.addEventListener('keydown', event => {
      if (event.target.matches('img.course-image-preview-trigger')) activateFromKeyboard(event, event.target);
    });
  }

  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const {left, right, top, bottom} = dialog.getBoundingClientRect();
    if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) dialog.close();
  });
  // The drawer has its own Escape and Tab handlers. The open modal owns these keys.
  dialog.addEventListener('keydown', event => event.stopPropagation());
  dialog.addEventListener('close', () => opener?.focus({preventScroll: true}));
})();
/* /zo-section-style */

/* zo-section-style reader-page-jumps */
(() => {
  const save = document.querySelector('.site-reader .reader-tools #save-position');
  if (!save) return;
  for (const [edge, label, path] of [
    ['top', 'Về đầu trang', 'M5 4h14M12 20V8m-5 5 5-5 5 5'],
    ['bottom', 'Về cuối trang', 'M5 20h14M12 4v12m-5-5 5 5 5-5'],
  ]) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'icon-button reader-page-jump';
    button.dataset.pageJump = edge;
    button.setAttribute('aria-label', label);
    button.title = label;
    button.innerHTML = `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
    button.addEventListener('click', () => {
      const page = document.scrollingElement;
      window.scrollTo({ top: edge === 'top' ? 0 : page.scrollHeight - page.clientHeight, behavior: 'instant' });
    });
    save.before(button);
  }
})();
/* /zo-section-style */

/* zo-section-style reader-topic-neighbors */
(() => {
  const cover = document.querySelector('.site-reader .nav-course-identity:has(.nav-course-cover)');
  const switcher = document.querySelector('.site-reader .course-switcher-trigger');
  if (!cover || !switcher) return;
  const topic = JSON.parse(document.querySelector('#page-data').textContent).course?.id;
  if (!topic || topic === 'd0') return;

  const navigation = document.createElement('nav');
  navigation.className = 'reader-topic-nav';
  navigation.setAttribute('aria-label', 'Điều hướng chuyên đề');
  switcher.classList.add('icon-button');
  switcher.setAttribute('aria-label', 'Danh sách chuyên đề');
  switcher.querySelector(':scope > span')?.remove();
  navigation.append(switcher);
  cover.after(navigation);

  async function addTopicNeighbors() {
    // Follow the cards actually available on this site, including their strand order.
    const response = await fetch(switcher.href);
    if (!response.ok) return;
    const catalog = new DOMParser().parseFromString(await response.text(), 'text/html');
    const links = [...catalog.querySelectorAll('.topic-strands .topic-card-entry[data-course-page][href]')];
    const current = links.findIndex(link => link.dataset.coursePage === topic);
    if (current === -1 || links.length < 2) return;

    for (const [offset, direction, label] of [[-1, 'prev', 'Chuyên đề trước'], [1, 'next', 'Chuyên đề kế tiếp']]) {
      const card = links[current + offset];
      if (!card) continue;
      const title = card.querySelector('h3').textContent.trim();
      const link = document.createElement('a');
      link.className = 'icon-button reader-topic-neighbor';
      link.rel = direction;
      link.href = new URL(card.getAttribute('href'), response.url);
      link.setAttribute('aria-label', `${label}: ${title}`);
      link.title = `${label}: ${title}`;
      link.innerHTML = '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6"/></svg>';
      if (direction === 'prev') switcher.before(link);
      else navigation.append(link);
    }
  }

  addTopicNeighbors().catch(() => { /* The existing course switcher remains available. */ });
})();
/* /zo-section-style */

/* zo-section-style inline-links */
(() => {
  // The overview and the lesson panels are siblings under the same main.
  const reader = document.querySelector('.site-reader #main-content');
  if (!reader) return;
  const globe = document.createElement('span');
  globe.className = 'zo-link-globe';
  globe.setAttribute('aria-hidden', 'true');
  globe.innerHTML = '<svg viewBox="0 0 16 16" width="14" height="14" focusable="false" fill="none" stroke="currentColor" stroke-width="1.25">'
    + '<circle cx="8" cy="8" r="6.75"/><ellipse cx="8" cy="8" rx="3" ry="6.75"/>'
    + '<path d="M1.25 8h13.5"/></svg>';
  const selector = ':is(p, li, td, th, dt, dd, figcaption) a[href]';
  function decorate(link) {
    if (!link.textContent.trim() || link.matches('nav a, .button, .icon-button, .zo-pdf-download, [role="button"], [aria-disabled="true"], .zo-answer-action, .zo-icon-answer, .zo-page-navigation a')
        || link.querySelector('img, svg')) return;
    link.prepend(globe.cloneNode(true));
  }
  reader.querySelectorAll(selector).forEach(decorate);
  // Browser hit testing rounds an entire pixel into a neighbouring link.
  // Keep direct hits on text/icons, but resolve the blank line gap before routing.
  const mobileLinks = matchMedia('(max-width: 760px)');
  const container = 'p, li, td, th, dt, dd, figcaption';
  reader.addEventListener('click', event => {
    if (!mobileLinks.matches || event.defaultPrevented || !event.detail || event.button !== 0
        || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey
        || event.target.closest('button, input, textarea, select, label, summary, [role="button"], [contenteditable], .zo-link-globe')
        || !window.getSelection()?.isCollapsed) return;
    const {clientX: x, clientY: y} = event;
    let block = event.target.closest(container);
    // An inline link can extend into a paragraph's margin. Its gap then
    // belongs to the surrounding section. Look for its two adjacent lines.
    if (!block) {
      for (const offset of [-9, 9]) {
        const link = document.elementFromPoint(x, y + offset)?.closest('a[href]');
        if (link && event.target.contains(link)) {
          block = link.closest(container);
          if (block) break;
        }
      }
    }
    if (!block) return;
    const direct = event.target.closest('a');
    const covers = rect => x >= rect.left && x < rect.right;
    if (direct && (!direct.firstElementChild?.matches('.zo-link-globe')
        || direct.matches('[aria-disabled="true"]')
        || Array.from(direct.getClientRects()).some(r => covers(r) && y >= r.top && y < r.bottom))) return;

    let best = null, distance = Infinity;
    for (const link of block.querySelectorAll('a[href]')) {
      if (!link.firstElementChild?.matches('.zo-link-globe') || link.matches('[aria-disabled="true"]')
          || link.closest(container) !== block) continue;
      const lines = link.getClientRects();
      for (let i = 1; i < lines.length; i++) {
        const above = lines[i - 1], below = lines[i];
        const gap = below.top - above.bottom;
        if (gap <= 0 || gap > 16 || y < above.bottom || y >= below.top) continue;
        // Only extend a fragment over its half of the gap, sharing the middle pixel.
        const delta = Math.min(covers(above) ? y - above.bottom : Infinity,
                               covers(below) ? below.top - y : Infinity);
        if (delta > (gap + 1) / 2 || delta >= distance) continue;
        best = link;
        distance = delta;
      }
    }
    if (!best || best === direct) return;
    event.preventDefault();
    event.stopPropagation();
    best.click();
  }, true);
  // The full-text view can insert new guidance after the initial render.
  new MutationObserver(changes => {
    for (const change of changes) for (const node of change.addedNodes) {
      if (node.nodeType !== 1 || node.classList.contains('zo-link-globe')) continue;
      if (node.matches(selector)) decorate(node);
      else node.querySelectorAll(selector).forEach(decorate);
    }
  }).observe(reader, { childList: true, subtree: true });
})();
/* /zo-section-style */

/* zo-section-style reader-scroll-hints */
(() => {
  const reader = document.querySelector('.site-reader .reader-content');
  if (reader) {
    // Keep the original MathML, annotation and identifiers. Only separate
    // independent expressions at explicit, top-level TeX spacing.
    const narrow = matchMedia('(max-width: 760px)');
    reader.addEventListener('toggle', event => {
      const video = event.target;
      if (!narrow.matches || !video.matches('details.zo-learning-video[open]')) return;
      const player = video.querySelector('.zo-video-player');
      if (!player) return;
      const fit = new ResizeObserver(() => {
        if (!video.open) return fit.disconnect();
        if (!player.clientHeight) return;
        fit.disconnect();
        const top = Math.max(0, ...[...document.querySelectorAll('.site-header, .reader-tools')]
          .map(bar => bar.getBoundingClientRect().bottom)) + 8;
        const bottom = (document.querySelector('#course-presence')?.getBoundingClientRect().top || innerHeight) - 8;
        const box = video.getBoundingClientRect();
        if (box.top < bottom && box.bottom > top && (box.bottom > bottom || box.top < top))
          window.scrollBy(0, box.top - top);
      });
      fit.observe(player);
      video.addEventListener('toggle', function stopFit() {
        if (video.open) return;
        fit.disconnect();
        video.removeEventListener('toggle', stopFit);
      });
    }, true);
    const stacks = [];
    for (const math of reader.querySelectorAll('math[display="block"]')) {
      if (math.closest('table, .zo-display-scroll')) continue;
      const frame = document.createElement('span');
      frame.className = 'zo-display-scroll';
      math.before(frame);
      frame.append(math);
      const row = math.querySelector(':scope > semantics > mrow');
      if (!row) continue;
      const segments = [[]];
      for (const el of row.children) {
        if (el.localName === 'mspace' && /^[12](?:\.0+)?em$/.test(el.getAttribute('width'))
            && /^[,;]$/.test(el.previousElementSibling?.textContent)) {
          segments.push([]);
        } else segments.at(-1).push(el);
      }
      if (segments.length < 2 || !segments.every(group =>
        group.some(el => el.localName === 'mo' && /^[=≈≠<>≤≥]$/.test(el.textContent)))) continue;
      const original = [...row.childNodes];
      const make = tag => document.createElementNS(math.namespaceURI, tag);
      const table = make('mtable');
      const cells = segments.map(() => {
        const line = make('mtr'), cell = make('mtd');
        table.append(line);
        line.append(cell);
        return cell;
      });
      stacks.push(() => {
        if (narrow.matches) {
          cells.forEach((cell, i) => cell.append(...segments[i]));
          row.replaceChildren(table);
        } else row.replaceChildren(...original);
      });
    }
    const layout = () => stacks.forEach(update => update());
    if (narrow.matches) layout();
    narrow.addEventListener('change', layout);
  }
  const figureHints = [
    '.r1g05-overview-hint',
    '.r3g01-figure-scroll-hint',
    '.r4g04-overview-tree-hint',
    '.r4g05-overview-tree-hint',
    '.r5g07-overview-hint',
    '.r5g08-overview-hint',
    '.r5g09-overview-hint',
    '.r8g01-overview-hint',
    '.r8g03-overview-hint',
    '.r8g04-overview-hint',
  ];
  const adjacentHints = '.zo-foundation-figure-pan-note, .r1-table-scroll-hint, .zo-figure-scroll-hint';
  const recoveryGraphs = document.querySelectorAll(
    '.reader-content[data-r1-code="R1-G03"] :is(#S-L05, #S-O03) .figure-viewport',
  );
  for (const frame of recoveryGraphs) {
    const hint = document.createElement('p');
    hint.className = 'zo-figure-scroll-hint';
    hint.id = frame.closest('#S-L05, #S-O03').id + '-graph-scroll-hint';
    hint.textContent = 'Cuộn ngang để xem hết đồ thị.';
    hint.hidden = true;
    if (!frame.hasAttribute('tabindex')) frame.tabIndex = 0;
    if (!frame.hasAttribute('role')) frame.setAttribute('role', 'region');
    if (!frame.hasAttribute('aria-label')) frame.setAttribute('aria-label', 'Đồ thị');
    frame.before(hint);
  }
  const reviewReader = document.querySelector('.reader-content[data-r1-code]');
  const reviewCodes = /^(?:R3-G(?:02|09|1[0-4]|16)|R4-G(?:02|05|06)|R5-G0[345689])$/;
  if (reviewReader && reviewCodes.test(reviewReader.dataset.r1Code)) {
    const frames = reviewReader.querySelectorAll(
      '.zo-geometry-size-scroll, .figure-viewport, .zo-statistical-scroll',
    );
    for (const [index, frame] of [...frames].entries()) {
      if (frame.previousElementSibling?.matches(adjacentHints)) continue;
      if (frame.closest('figure')?.querySelector(figureHints.join(', '))) continue;
      const hint = document.createElement('p');
      hint.className = 'zo-figure-scroll-hint';
      hint.id = 'zo-reading-overflow-' + (index + 1);
      hint.textContent = 'Cuộn ngang để xem hết hình.';
      hint.hidden = true;
      if (!frame.hasAttribute('tabindex')) hint.dataset.scrollKeyboard = 'true';
      frame.before(hint);
    }
  }

  for (const table of document.querySelectorAll('.course-material table')) {
    if (table.closest('.zo-math-grid-source')) {
      table.classList.add('zo-math-grid');
      for (const row of table.querySelectorAll('tbody > tr')) {
        const label = row.firstElementChild;
        if (label?.tagName !== 'TD') continue;
        const header = document.createElement('th');
        header.scope = 'row';
        header.append(...label.childNodes);
        label.replaceWith(header);
      }
    }
    if (table.closest('.zo-course-table-frame')) continue;
    const frame = document.createElement('div');
    frame.className = 'zo-course-table-frame';
    table.before(frame);
    frame.append(table);
  }
  for (const [index, frame] of [...document.querySelectorAll(
    ':is(.reader-content, .course-material) :is(.zo-course-table-frame, .safe-table-scroll)',
  )].entries()) {
    const table = frame.querySelector('table');
    if (!table || frame.previousElementSibling?.matches('.r1-table-scroll-hint')) continue;
    const hint = document.createElement('p');
    hint.className = 'r1-table-scroll-hint';
    hint.id = `zo-course-table-overflow-${index + 1}`;
    hint.textContent = 'Cuộn ngang để xem hết bảng.';
    hint.hidden = true;
    frame.before(hint);
    if (!frame.hasAttribute('tabindex')) frame.tabIndex = 0;
    if (!frame.hasAttribute('role')) frame.setAttribute('role', 'region');
    if (!frame.hasAttribute('aria-label')) {
      frame.setAttribute('aria-label', table.getAttribute('aria-label') || table.caption?.textContent.trim() || 'Bảng nội dung');
    }
  }
  const selector = [...figureHints, adjacentHints].join(', ');
  for (const hint of document.querySelectorAll(selector)) {
    const frame = hint.matches(adjacentHints) ? hint.nextElementSibling : hint.parentElement;
    if (!frame) continue;

    if (hint.matches('.zo-foundation-figure-pan-note')) {
      hint.id = frame.closest('figure[id]').id + '-pan-hint';
      frame.setAttribute('aria-label', 'Đồ thị');
    }
    const otherDescriptions = (frame.getAttribute('aria-describedby') || '')
      .split(/\s+/).filter(id => id && id !== hint.id);

    // The older styles use width thresholds. Use the measured scroll area instead.
    hint.hidden = true;
    hint.classList.add('zo-scroll-description');
    function syncHint() {
      const overflowX = getComputedStyle(frame).overflowX;
      const overflowing = frame.clientWidth > 0 && frame.scrollWidth > frame.clientWidth
        && (overflowX === 'auto' || overflowX === 'scroll');
      hint.hidden = !overflowing;
      if (hint.dataset.scrollKeyboard) {
        if (overflowing) frame.setAttribute('tabindex', '0');
        else frame.removeAttribute('tabindex');
      }
      if (hint.id) {
        const descriptions = overflowing ? [...otherDescriptions, hint.id] : otherDescriptions;
        if (descriptions.length) frame.setAttribute('aria-describedby', descriptions.join(' '));
        else frame.removeAttribute('aria-describedby');
      }
    }

    const observer = new ResizeObserver(() => requestAnimationFrame(syncHint));
    observer.observe(frame);
    for (const content of frame.querySelectorAll('img, svg, table')) observer.observe(content);
    syncHint();
  }
  const formulaObserver = new ResizeObserver(entries => {
    for (const {target: frame} of entries) {
      if (frame.clientWidth && frame.scrollWidth > frame.clientWidth + 1) {
        frame.tabIndex = 0;
        frame.setAttribute('role', 'region');
        frame.setAttribute('aria-label', 'Công thức có thể cuộn ngang');
      } else {
        for (const name of ['tabindex', 'role', 'aria-label']) frame.removeAttribute(name);
      }
    }
  });
  reader?.querySelectorAll('.zo-display-scroll').forEach(frame => formulaObserver.observe(frame));
})();
/* /zo-section-style */

/* zo-section-style checkpoint-task-labels */
(() => {
  const ownerSelector = '[data-zo-type="task"][id]';
  const checkpointSelector = '[data-zo-type="checkpoint"], .zo-learning-checkpoint, .zo-test-checkpoint-frame';
  const clean = text => text.replace(/\s+/g, ' ').trim();
  const titlePattern = /^Nhiệm vụ (\d+)\s*[–—-]\s*(.+)$/u;

  function taskTitle(task) {
    for (const node of task.querySelectorAll('h4, h5, .zo-activity-label, p > strong:first-child')) {
      if (node.closest(ownerSelector) !== task) continue;
      const title = clean(node.textContent).match(titlePattern);
      if (title) return {
        id: task.id,
        number: title[1],
        name: title[2].replace(/\s*(?:\(\d+(?:[,.]\d+)? điểm\)|[–—-]\s*\d+(?:[,.]\d+)? điểm)$/u, '')
      };
    }
  }

  function reference(link, tasks, view, matchTitle = false) {
    const href = link?.getAttribute('href');
    if (!href?.startsWith('#')) return null;
    const id = href.slice(1);
    const target = document.getElementById(id);
    const owner = target?.closest(ownerSelector);
    const task = owner && view.contains(owner) ? tasks.get(owner.id) : tasks.get(id);
    const text = clean(link.textContent);
    if (matchTitle && task?.name === text) return { task, suffix: '' };
    const label = text.match(/^(?:Nhiệm vụ\s+)?(\d+)(?=$|\s|[(:,a-z–—-])(.*)$/iu);
    if (!task || !label || Number(label[1]) !== Number(task.number)) return null;
    return { task, suffix: label[2].trim() };
  }

  function makeLabel(task, test) {
    const strong = document.createElement('strong');
    const number = 'Nhiệm vụ ' + task.number;
    if (!test) {
      strong.textContent = number;
      return strong;
    }
    const link = document.createElement('a');
    link.setAttribute('href', '#' + task.id);
    link.textContent = number;
    strong.append(link, ' — ' + task.name);
    return strong;
  }

  function leadingReference(block, tasks, view) {
    const first = block.firstElementChild;
    if (!first) return null;
    const before = [...block.childNodes].slice(0, [...block.childNodes].indexOf(first));
    const prefix = clean(before.map(node => node.textContent).join(''));
    if (prefix && !/^(Ở|Trong|Với)$/u.test(prefix)) return null;
    const link = first.matches('a') ? first : first.matches('strong') ? first.querySelector(':scope > a:first-child') : null;
    if (!link || (first !== link && !/^[.:\s]*$/.test(first.textContent.replace(link.textContent, '')))) return null;
    const ref = reference(link, tasks, view);
    return ref && { ...ref, first, before };
  }

  function remainingLabel(suffix) {
    const subpart = suffix.match(/^\(([^)]+)\)(.*)$/u);
    if (subpart) {
      const detail = subpart[2].replace(/^[,:\s]+/u, '');
      return 'Ý ' + subpart[1] + (detail ? ' — ' + detail : '');
    }
    return suffix.replace(/^[,:\s]+/u, '');
  }

  for (const [id, test] of [['phieu-luyen', false], ['tu-kiem-tra', true]]) {
    const view = document.getElementById(id);
    if (!view) continue;
    const tasks = new Map([...view.querySelectorAll(ownerSelector)].map(task => [task.id, taskTitle(task)]));
    const checkpoints = [...view.querySelectorAll(checkpointSelector)];
    for (const checkpoint of checkpoints.filter(node => !node.parentElement.closest(checkpointSelector))) {
      // Existing standalone group labels, including the approved R3-G01 form.
      for (const p of checkpoint.querySelectorAll('p')) {
        if (p.closest('li, td, th') || p.children.length !== 1) continue;
        const lead = p.firstElementChild;
        if (!lead.matches('strong, a') || clean(p.textContent) !== clean(lead.textContent)) continue;
        const link = lead.matches('a') ? lead : lead.querySelector('a');
        const ref = reference(link, tasks, view);
        if (!ref) continue;
        if (test && link.textContent.trim() === 'Nhiệm vụ ' + ref.task.number &&
            titlePattern.test(clean(p.textContent))) continue;
        p.replaceChildren(makeLabel(ref.task, test));
      }

      for (const list of checkpoint.querySelectorAll('ul')) {
        if (list.id || list.closest('li, td, th')) continue;
        const entries = [...list.children].map(item => {
          const content = item.firstElementChild?.matches('p:first-child') ? item.firstElementChild : item;
          return {item, ref: leadingReference(content, tasks, view)};
        });
        if (!entries.some(({ref}) => ref)) continue;
        let previous, segment;
        for (const {item, ref} of entries) {
          if (!segment || ref?.task !== previous) {
            if (ref) {
              const label = document.createElement('p');
              label.append(makeLabel(ref.task, test));
              list.before(label);
            }
            segment = list.cloneNode(false);
            list.before(segment);
          }
          if (ref) {
            ref.before.forEach(node => node.remove());
            const following = ref.first.nextSibling;
            const detail = remainingLabel(ref.suffix);
            if (following?.nodeType === Node.TEXT_NODE) {
              const text = following.nodeValue.replace(/^[.,:\s]+/u, '');
              following.nodeValue = text.replace(/^./u, character => character.toLocaleUpperCase('vi'));
            }
            if (detail) ref.first.replaceWith(detail + '. ');
            else ref.first.remove();
          }
          segment.append(item);
          previous = ref?.task;
        }
        list.remove();
      }

      // Tables retain their rows and columns. Expand only references to tasks in this view.
      for (const cell of checkpoint.querySelectorAll('td, th')) {
        for (const link of cell.querySelectorAll('a[href^="#"]')) {
          const ref = reference(link, tasks, view, true);
          if (!ref) continue;
          const suffix = ref.suffix;
          if (test) {
            const detail = /^[–—-]/u.test(suffix) ? '' : remainingLabel(suffix);
            const label = makeLabel(ref.task, true);
            if (detail) label.append(' (' + detail + ')');
            link.replaceWith(label);
          } else {
            const label = makeLabel(ref.task, false);
            link.replaceWith(label, /^[–—-]/u.test(suffix) || !suffix ? '' : ' ' + suffix);
          }
        }
      }
    }
  }
})();
/* /zo-section-style */

/* zo-section-style comparison-disclosures */
(() => {
  for (const summary of document.querySelectorAll('#main-content details > summary')) {
    const disclosure = summary.parentElement;
    if (disclosure.classList.contains('zo-activity-comparison') ||
        /^Đối chiếu(?:\s|[:—–-]|$)/iu.test(summary.textContent.trim())) {
      disclosure.classList.add('zo-comparison-disclosure');
    }
  }
})();
/* /zo-section-style */
