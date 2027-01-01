(() => {
  // Quarto's delegated legacy handler can report success before a write completes.
  for (const button of document.querySelectorAll('pre .code-copy-button')) {
    let reset;
    button.addEventListener('click', async event => {
      const code = button.closest('pre').querySelector('code');
      if (!code || !navigator.clipboard?.writeText) return;
      event.stopPropagation();
      clearTimeout(reset);
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.classList.add('code-copy-button-checked');
        button.dataset.tip = 'Đã sao chép';
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        button.classList.remove('code-copy-button-checked');
        button.dataset.tip = 'Đã chọn văn bản';
      }
      button.setAttribute('aria-label', button.dataset.tip);
      reset = setTimeout(() => {
        button.classList.remove('code-copy-button-checked');
        button.dataset.tip = 'Sao chép';
        button.setAttribute('aria-label', button.dataset.tip);
      }, 1600);
    });
  }
  // Leave ordinary inline math on the text baseline. Scroll only oversized expressions.
  function fitInline(){
    const inline = [...document.querySelectorAll('.prose .math.inline mjx-container')];
    const wide = inline.map(el => el.getBoundingClientRect().width > el.parentElement.parentElement.clientWidth);
    inline.forEach((el,i) => el.parentElement.classList.toggle('wide', wide[i]));
  }
  window.addEventListener('load', fitInline);
  window.addEventListener('resize', fitInline);
  document.addEventListener('toggle', fitInline, true);
  if(window.MathJax?.startup?.promise) window.MathJax.startup.promise.then(fitInline);
  // Restore a direct section link after equations and figures have taken their final size.
  const initialHash = location.hash;
  if (initialHash) {
    let interacted = false;
    for (const type of ['wheel','touchstart','pointerdown','keydown'])
      window.addEventListener(type, () => { interacted = true; }, {once:true, passive:true});
    window.addEventListener('load', async () => {
      await Promise.allSettled([document.fonts.ready, window.MathJax?.startup?.promise]);
      if (!interacted && location.hash === initialHash) document.querySelector(':target')?.scrollIntoView();
    }, {once:true});
  }
  const guide = document.querySelector('.reading-guide');
  const buttons = [...guide.querySelectorAll('button[aria-controls]')];
  const panels = buttons.map(btn => document.getElementById(btn.getAttribute('aria-controls')));
  let current = -1;
  function show(index){
    current = index;
    buttons.forEach((btn,i)=>{
      btn.setAttribute('aria-expanded', String(i === index));
      panels[i].hidden = i !== index;
    });
  }
  buttons.forEach((btn,i)=>{
    btn.addEventListener('click',()=>{
      show(current === i ? -1 : i);
      btn.dataset.dismiss = '';
    });
    btn.addEventListener('pointerleave',()=>delete btn.dataset.dismiss);
    btn.addEventListener('blur',()=>delete btn.dataset.dismiss);
    btn.addEventListener('keydown',e=>{
      if(e.key === 'ArrowDown'){
        e.preventDefault();
        show(i);
        panels[i].querySelector('a').focus();
      }
    });
  });
  const links = [...guide.querySelectorAll('#TOC a[href^="#"]')];
  const parts = links.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  let previous = -1;
  function highlight(){
    const edge = guide.getBoundingClientRect().bottom + 48;
    let active = 0;
    parts.forEach((part,i)=>{if(part && part.getBoundingClientRect().top <= edge) active = i;});
    if(active === previous) return;
    previous = active;
    links.forEach((a,i)=>{
      if(i === active) a.setAttribute('aria-current','location');
      else a.removeAttribute('aria-current');
    });
  }
  window.addEventListener('scroll', highlight, {passive:true});
  window.addEventListener('load', highlight);
  document.addEventListener('click', e=>{
    if(current >= 0 && !e.target.closest('.reading-guide button')) show(-1);
  });
  document.addEventListener('focusin', e=>{
    if(current >= 0 && !guide.contains(e.target)) show(-1);
  });
  document.addEventListener('keydown', e=>{
    if(current >= 0 && e.key === 'Escape'){
      const trigger = buttons[current];
      show(-1);
      trigger.focus({preventScroll:true});
    }
  });
  highlight();
})();
