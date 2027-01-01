const siteBase = new URL(".", document.currentScript.src);
const get = id => document.getElementById(id);
const root = document.documentElement;
function theme(dark) {
  root.toggleAttribute('data-dark',dark);
  get('mode').setAttribute('aria-pressed',String(dark));
  get('mode').dataset.tip = dark ? 'Chuyển sang sáng' : 'Chuyển sang tối';
}
// Share the course preference, retaining its independent monochrome option.
const appearanceKey = 'zomath:website-2027:appearance';
function readAppearance() {
  try { return JSON.parse(localStorage.getItem(appearanceKey)) || {}; }
  catch { return {}; }
}
function restoreTheme() {
  const appearance = readAppearance();
  if (appearance.canvas) {
    theme(['gray-7','gray-3','gray-4'].includes(appearance.canvas));
    return;
  }
  theme(false);
  try {
    if (localStorage.getItem('zo-site-theme') === 'dark') {
      theme(true);
      localStorage.setItem(appearanceKey, JSON.stringify({...appearance, canvas:'gray-7'}));
    }
  } catch {}
}
restoreTheme();
window.addEventListener('pageshow', event => { if (event.persisted) restoreTheme(); });
window.addEventListener('storage', event => { if (event.key === appearanceKey) restoreTheme(); });
get('mode').onclick = () => {
  const dark = !root.hasAttribute('data-dark');
  theme(dark);
  try {
    localStorage.setItem(appearanceKey, JSON.stringify({...readAppearance(), canvas: dark ? 'gray-7' : 'gray-1'}));
  } catch {}
};
function menu(open) {
  get('nav').classList.toggle('open',open);
  get('menu').setAttribute('aria-expanded',String(open));
}
const header = document.querySelector('header');
new ResizeObserver(() => {
  root.style.setProperty('--bar', header.offsetHeight + 'px');
}).observe(header);
document.addEventListener('click',e=>{
  if (!get('menu').contains(e.target)) menu(false);
});
document.addEventListener('focusin',e=>{
  if (!header.contains(e.target)) menu(false);
});
matchMedia('(max-width:960px)').addEventListener('change',()=>menu(false));
get('menu').onclick = () => {
  menu(!get('nav').classList.contains('open'));
  if (get('nav').classList.contains('open')) get('nav').querySelector('a').focus({preventScroll:true});
};
document.addEventListener('keydown',e => {
  if(e.key==='Escape' && get('nav').classList.contains('open')) {
    menu(false);
    get('menu').focus({preventScroll:true});
  }
});
const fold = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('đ','d');
const siteBaseRoot = document.querySelector('.logo').href;
const query = get('query');
const box = get('results');
let pages, worker, timer;
let searchState = 'loading';

function results(matches = []) {
  const term = query.value.trim();
  const words = fold(term).split(/\s+/);
  const found = new Map();
  for (const [url, title] of Object.entries(pages || {})) {
    if (words.every(w => fold(title).includes(w))) found.set(url, {title});
    if (found.size === 12) break;
  }
  for (const match of matches) {
    const path = match.href.split('#')[0];
    // The same local pages as the title picker, including their original fragments.
    if (!Object.hasOwn(pages, path) || found.has(match.href)) continue;
    found.set(match.href, match);
  }
  const list = document.createDocumentFragment();
  for (const [href, item] of found) {
    const a = document.createElement('a');
    const url = new URL(href, siteBaseRoot);
    if (item.href) url.searchParams.set('q', term);
    a.href = url;
    a.textContent = [item.title, item.section].filter(Boolean).join(' · ');
    if (item.excerpt) {
      const small = document.createElement('small');
      small.textContent = item.excerpt;
      a.append(small);
    }
    list.append(a);
  }
  const status = !pages ? 'Đang tải danh sách trang…'
    : searchState === 'failed' ? 'Chỉ tìm được theo tên trang. Hãy mở lại để thử tải nội dung.'
    : term && searchState !== 'done' ? 'Đang tìm trong nội dung…'
    : !found.size ? 'Không tìm thấy kết quả. Thử một cụm từ khác.' : '';
  if (status) list.append(status);
  box.replaceChildren(list);
}

function search() {
  clearTimeout(timer);
  const term = query.value.trim();
  if (worker) {
    searchState = 'loading';
    if (term) timer = setTimeout(() => worker?.postMessage(term), 140);
  }
  results();
}
function fallback() {
  worker?.terminate();
  worker = null;
  searchState = 'failed';
  results();
}
query.oninput = search;
get('find').onclick = async () => {
  menu(false);
  document.querySelector('dialog').showModal();
  try {
    if (!pages) {
      const response = await fetch(new URL('pages.json', siteBase));
      if (!response.ok) throw new Error('pages.json');
      pages = await response.json();
    }
    if (!worker) {
      worker = new Worker(new URL('search-worker.js', siteBase));
      worker.onerror = fallback;
      worker.onmessage = ({data}) => {
        if (data.failed) return fallback();
        if (data.term !== query.value.trim()) return;
        searchState = 'done';
        results(data.matches);
      };
    }
    search();
  } catch {
    if (pages) fallback();
    else box.textContent = 'Chưa tải được danh sách trang. Hãy thử lại.';
  }
};

const topLink=document.querySelector('.return a[href="#top"]');
function updateTopLink(){
  topLink.hidden=document.documentElement.scrollHeight<=innerHeight;
}
new ResizeObserver(updateTopLink).observe(document.body);
window.addEventListener('resize',updateTopLink);
updateTopLink();

const film=get('film'), watchFilm=get('watch');
if (film && watchFilm) {
  function poster(){
    film.controls=false;
    watchFilm.hidden=false;
  }
  poster();
  watchFilm.addEventListener('click',async ()=>{
    watchFilm.hidden=true;
    film.controls=true;
    film.focus({preventScroll:true});
    try {await film.play()} catch {
      const link=document.createElement('a');
      link.href=film.src;
      link.textContent='Mở phim';
      film.after(link);
    }
  });
  film.addEventListener('ended',()=>{
    const focused=document.activeElement===film;
    film.load();
    poster();
    if(focused)watchFilm.focus({preventScroll:true});
  });
}

for(const el of document.querySelectorAll('.bar button, #watch, .return a[title], .course-strip [data-tip]')){
  el.dataset.tip ||= el.title;
  el.removeAttribute('title');
  const reset=()=>delete el.dataset.dismiss;
  el.addEventListener('pointerleave',reset);
  el.addEventListener('blur',reset);
  el.addEventListener('click',()=>{el.dataset.dismiss=''});
}
document.addEventListener('keydown',e=>{
  if(e.key==='Escape') for(const el of document.querySelectorAll('[data-tip]:is(:hover,:focus)')) el.dataset.dismiss='';
});
