(() => {
  const home = document.querySelector('.home-opening');
  const contact = document.querySelector('.course-service [aria-haspopup="dialog"]');
  const notice = document.getElementById(contact.getAttribute('aria-controls'));
  contact.addEventListener('click', () => notice.showModal());
  notice.addEventListener('click', event => {
    if (event.target !== notice) return;
    const box = notice.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) notice.close();
  });
  const examples = home.querySelector('.home-example');
  const slides = JSON.parse(examples.querySelector('#home-example-data').textContent);
  const slide = examples.querySelector('.home-example-slide');
  const figure = slide.querySelector('figure');
  const scenario = slide.querySelector('.home-example-scenario');
  const table = slide.querySelector('.home-example-table');
  const preview = slide.querySelector('.home-example-preview');
  const question = slide.querySelector('h2');
  const lesson = slide.querySelector('.home-example-actions a');
  const solutionButton = slide.querySelector('[aria-controls="home-solution-dialog"]');
  const solutionDialog = document.querySelector('#home-solution-dialog');
  const solutionTitle = solutionDialog.querySelector('#home-solution-title');
  const storyNav = solutionDialog.querySelector('.discovery-nav');
  const storyPosition = storyNav.querySelector('[role="status"]');
  const stories = new Map([...solutionDialog.querySelectorAll('.discovery-story')].map(node => [node.id, node]));
  const status = examples.querySelector('#home-example-status');
  const recent = home.querySelector('#recent-reading');
  const studyChoices = home.querySelector('.home-study-choices');
  const art = home.querySelector('.home-opening-art');
  const afterDiscovery = home.querySelector('#nam-series-entry') || examples;
  const narrowOpening = window.matchMedia('(max-width: 800px)');
  function placeStudyChoices() {
    if (narrowOpening.matches) art.before(recent, studyChoices);
    else afterDiscovery.after(recent, studyChoices);
  }
  placeStudyChoices();
  narrowOpening.addEventListener('change', placeStudyChoices);
  let current = 0;
  const pagePicker = setupPicker(examples, show);
  const storyPicker = setupPicker(storyNav, selectStory);

  function setFigure(targetFigure, example) {
    targetFigure.replaceChildren();
    targetFigure.hidden = !example.src;
    if (example.src) {
      const image = document.createElement('img');
      image.alt = example.alt;
      if (example.imageWidth) image.style.maxWidth = example.imageWidth + 'em';
      image.decoding = 'async';
      image.src = example.src;
      targetFigure.append(image);
    }
  }

  function show(index) {
    current = (index + slides.length) % slides.length;
    pagePicker.update(current);
    storyPicker.update(current);
    const example = slides[current];
    setFigure(figure, example);
    scenario.innerHTML = example.scenario;
    scenario.hidden = !example.scenario;
    table.hidden = !example.table;
    table.innerHTML = example.table;
    preview.hidden = !example.preview;
    preview.innerHTML = example.preview || '';
    for (const panel of slide.querySelectorAll('.home-example-problem, .home-example-question')) panel.scrollTop = 0;
    question.innerHTML = example.question;
    lesson.href = example.href;
    status.textContent = `Bài ${current + 1} trên ${slides.length}. ${question.innerText}`;
    if (!solutionDialog.open) alignExample();
  }

  function alignExample() {
    // A taller card or the number picker can leave the new problem under the sticky header.
    requestAnimationFrame(() => {
      const top = (document.querySelector('.site-header')?.getBoundingClientRect().bottom || 0) + 8;
      const bounds = examples.getBoundingClientRect();
      if (bounds.top < top || bounds.bottom > window.innerHeight - 8) {
        window.scrollBy({top: bounds.top - top, behavior: 'instant'});
      }
    });
  }

  function setupPicker(root, select) {
    const picker = root.querySelector('.home-example-picker');
    const counter = picker.querySelector('span');
    const numbers = root.querySelector('.home-example-numbers');
    const choices = [...numbers.querySelectorAll('[data-example-index]')];
    const label = picker.getAttribute('aria-label');
    let focusIndex = 0;

    function update(index) {
      numbers.querySelector('[aria-current]')?.removeAttribute('aria-current');
      choices[index].setAttribute('aria-current', 'true');
      counter.textContent = `${index + 1} / ${choices.length}`;
      picker.setAttribute('aria-label', `${label}, hiện ở ${index + 1} trên ${choices.length}`);
    }
    function focusNumber(index) {
      choices[focusIndex].tabIndex = -1;
      focusIndex = index;
      choices[index].tabIndex = 0;
      choices[index].focus();
    }
    function close(restoreFocus = false) {
      numbers.hidden = true;
      picker.setAttribute('aria-expanded', 'false');
      if (restoreFocus) picker.focus({preventScroll: true});
    }
    function dismissOutside(target) {
      if (!numbers.hidden && !picker.contains(target) && !numbers.contains(target)) close();
    }
    picker.addEventListener('click', () => {
      if (!numbers.hidden) return close();
      numbers.hidden = false;
      picker.setAttribute('aria-expanded', 'true');
      focusNumber(current);
    });
    numbers.addEventListener('click', event => {
      const choice = event.target.closest('[data-example-index]');
      if (!choice) return;
      close(true);
      select(Number(choice.dataset.exampleIndex));
    });
    numbers.addEventListener('keydown', event => {
      const columns = getComputedStyle(numbers).gridTemplateColumns.split(' ').length;
      const targets = {
        ArrowLeft: focusIndex - 1, ArrowRight: focusIndex + 1,
        ArrowUp: focusIndex - columns, ArrowDown: focusIndex + columns,
        Home: 0, End: choices.length - 1
      };
      if (!Object.hasOwn(targets, event.key)) return;
      event.preventDefault();
      focusNumber(Math.max(0, Math.min(targets[event.key], choices.length - 1)));
    });
    root.addEventListener('keydown', event => {
      if (event.key !== 'Escape' || numbers.hidden) return;
      event.preventDefault();
      close(true);
    });
    root.addEventListener('focusout', event => {
      if (event.relatedTarget) dismissOutside(event.relatedTarget);
    });
    document.addEventListener('pointerdown', event => dismissOutside(event.target));
    update(current);
    return {update, close};
  }
  examples.querySelectorAll('[data-step]').forEach(button => {
    button.addEventListener('click', () => show(current + Number(button.dataset.step)));
  });
  function diceGrid(activity, instruction) {
    const guide = document.createElement('p');
    guide.textContent = instruction;
    const grid = document.createElement('div');
    grid.className = 'home-dice-grid';
    const count = document.createElement('output');
    const reset = document.createElement('button');
    reset.type = 'button';
    reset.textContent = 'Xóa dấu';
    function refresh() {
      const total = grid.querySelectorAll('[aria-pressed="true"]').length;
      count.textContent = 'Đã chọn ' + total + ' ô';
      reset.disabled = !total;
    }
    for (let row = 0; row <= 6; row++) {
      for (let col = 0; col <= 6; col++) {
        if (!row || !col) {
          const label = document.createElement('span');
          label.textContent = row || col || '';
          grid.append(label);
          continue;
        }
        const cell = document.createElement('button');
        cell.type = 'button';
        cell.setAttribute('aria-label', 'Cặp ' + row + ' và ' + col);
        cell.title = row + ' + ' + col + ' = ' + (row + col);
        cell.setAttribute('aria-pressed', 'false');
        cell.addEventListener('click', () => {
          cell.setAttribute('aria-pressed', String(cell.getAttribute('aria-pressed') !== 'true'));
          refresh();
        });
        grid.append(cell);
      }
    }
    reset.addEventListener('click', () => {
      grid.querySelectorAll('button').forEach(cell => cell.setAttribute('aria-pressed', 'false'));
      grid.querySelector('button').focus({preventScroll: true});
      refresh();
    });
    refresh();
    activity.append(guide, grid, count, reset);
  }
  function setupTangentPair(lab) {
    const range = lab.querySelector('input');
    const [a, b] = lab.querySelectorAll('.tangent-point');
    const values = lab.querySelectorAll('.tangent-values > span > span');
    const format = new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 3});
    function trace() {
      const x = range.valueAsNumber;
      const f = (x - 1) ** 3 + 2;
      const p = x ** 3 - 3 * x + 1;
      // Same viewBox, origin and unit lengths as tiep-tuyen-ngang.svg.
      const left = (46.534 + 137.97 * x) / 357.975 * 100 + '%';
      const top = y => (163.222 - 38.529 * y) / 246.283 * 100 + '%';
      // At x = 1 the two fixed red points already mark the current values.
      a.hidden = b.hidden = x === 1;
      a.style.left = b.style.left = left;
      a.style.top = top(f);
      b.style.top = top(p);
      const numbers = [x, f, p].map(n => format.format(n).replace('-', '−'));
      values.forEach((node, i) => { node.textContent = numbers[i]; });
      range.setAttribute('aria-valuetext', `x bằng ${numbers[0]}, f của x bằng ${numbers[1]}, p của x bằng ${numbers[2]}`);
    }
    range.addEventListener('input', trace);
    return () => {
      range.value = range.defaultValue;
      trace();
    };
  }

  function selectTrial(group, selected) {
    for (const trial of group.querySelectorAll('button')) {
      trial.setAttribute('aria-pressed', String(selected === trial));
      document.getElementById(trial.getAttribute('aria-controls')).hidden = selected !== trial;
    }
  }
  preview.addEventListener('click', event => {
    const trial = event.target.closest('.discovery-trials button');
    if (trial) selectTrial(trial.parentElement, trial);
  });

  const resetStories = new Map();
  // Keep the reader open, including its scroll position and current experiment.
  const zoom = solutionDialog.querySelector('.discovery-zoom');
  const stage = zoom.querySelector('.discovery-zoom-stage');
  const zoomButtons = zoom.querySelectorAll('[data-zoom]');
  let origin, scale, ratio;
  function resizeFigure(next = scale, x = stage.clientWidth / 2, y = stage.clientHeight / 2) {
    if (!zoom.open) return;
    // A scrollbar and a rounded SVG intrinsic size must not change the fit scale.
    const width = Math.floor(Math.min(stage.getBoundingClientRect().width, (window.innerHeight - 112) * ratio));
    const factor = next / scale;
    const left = (stage.scrollLeft + x) * factor - x;
    const top = (stage.scrollTop + y) * factor - y;
    scale = next;
    stage.classList.toggle('is-enlarged', scale > 1);
    stage.firstElementChild.style.width = (width * scale) + 'px';
    const height = stage.firstElementChild.getBoundingClientRect().height / scale;
    stage.style.height = Math.ceil(height || width / ratio) + 1 + 'px';
    stage.scrollTo(scale === 1 ? 0 : left, scale === 1 ? 0 : top);
    for (const button of zoomButtons) {
      const target = scale + Number(button.dataset.zoom);
      button.disabled = target < 1 || target > 3;
    }
  }
  function openFigure(target) {
    if (zoom.open) return;
    const image = target.querySelector('img') || target;
    if (image.tagName === 'IMG' && !image.naturalWidth) return;
    origin = target;
    const copy = target.cloneNode(true);
    for (const key of ['role', 'tabindex', 'aria-haspopup', 'aria-label', 'title']) copy.removeAttribute(key);
    if (image.tagName === 'IMG') {
      ratio = image.naturalWidth / image.naturalHeight;
      const enlarged = copy.querySelector('img') || copy;
      enlarged.loading = 'eager';
      enlarged.style.removeProperty('max-width');
    } else {
      const box = image.viewBox.baseVal;
      ratio = box.width / box.height;
      copy.setAttribute('role', 'img');
      copy.setAttribute('aria-label', target.dataset.description);
    }
    stage.replaceChildren(copy);
    scale = 1;
    zoom.showModal();
    resizeFigure();
    stage.scrollTo(0, 0);
  }
  for (const button of zoomButtons) {
    button.addEventListener('click', () => resizeFigure(scale + Number(button.dataset.zoom)));
  }
  stage.addEventListener('click', event => {
    const rect = stage.getBoundingClientRect();
    resizeFigure(scale === 1 ? 2 : 1, event.clientX - rect.left, event.clientY - rect.top);
  });
  zoom.addEventListener('click', event => {
    if (event.target !== zoom) return;
    const r = zoom.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) zoom.close();
  });
  zoom.addEventListener('keydown', event => event.stopPropagation());
  zoom.addEventListener('close', () => {
    stage.replaceChildren();
    origin?.focus({preventScroll: true});
  });
  window.addEventListener('resize', () => resizeFigure());
  for (const [id, story] of stories) {
    const visual = story.querySelector('.tangent-plot, .discovery-lab > img, .discovery-rotation');
    if (visual) {
      const description = visual.getAttribute('aria-label') || (visual.querySelector('img') || visual).alt;
      visual.dataset.description = description;
      visual.tabIndex = 0;
      visual.setAttribute('role', 'button');
      visual.setAttribute('aria-haspopup', 'dialog');
      visual.setAttribute('aria-label', 'Phóng to hình: ' + description);
      visual.title = 'Phóng to hình';
      visual.addEventListener('click', () => openFigure(visual));
      visual.addEventListener('keydown', event => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        if (!event.repeat) openFigure(visual);
      });
    }
    const lab = story.querySelector('.tangent-lab');
    if (lab) resetStories.set(id, setupTangentPair(lab));
    const trials = [...story.querySelectorAll('.discovery-trials button')];
    if (trials.length) {
      const ray = story.querySelector('.discovery-rotation g');
      const showTrial = selected => {
        selectTrial(selected.parentElement, selected);
        if (ray) {
          // The screen y-axis points down. Always start at the same initial ray.
          const degrees = parseInt(selected.textContent.replace('−', '-'), 10);
          const rotation = 'rotate(' + (-degrees) + 'deg)';
          ray.getAnimations().forEach(animation => animation.cancel());
          ray.style.transform = rotation;
          if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
            ray.animate([{transform: 'rotate(0deg)'}, {transform: rotation}],
                        {duration: 450 + 3 * Math.abs(degrees), easing: 'ease-in-out'});
          }
        }
      };
      for (const trial of trials) trial.addEventListener('click', () => showTrial(trial));
      resetStories.set(id, () => showTrial(trials[0]));
    }
  }
  function openExample() {
    const example = slides[current];
    const story = stories.get(example.id);
    solutionTitle.textContent = example.title;
    storyPosition.textContent = `Thẻ ${current + 1} trên ${slides.length}. ${example.title}`;
    for (const node of stories.values()) node.hidden = node !== story;
    if (example.activity?.type === 'dice') {
      const board = story.querySelector('.home-card-activity');
      board.replaceChildren();
      diceGrid(board, example.activity.instruction);
    } else resetStories.get(example.id)?.();
    if (!solutionDialog.open) solutionDialog.showModal();
    story.scrollTop = 0;
  }
  function selectStory(index) {
    if (zoom.open) zoom.close();
    show(index);
    openExample();
    if (!location.hash || stories.has(location.hash.slice(1))) {
      history.replaceState(history.state, '', '#' + slides[current].id);
    }
  }
  storyNav.querySelectorAll('[data-step]').forEach(button => {
    button.addEventListener('click', () => selectStory(current + Number(button.dataset.step)));
  });
  solutionDialog.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.defaultPrevented) return;
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    if (storyNav.hidden || event.target.closest('input, select, textarea, [contenteditable]')) return;
    event.preventDefault();
    const step = event.key === 'ArrowLeft' ? -1 : 1;
    storyNav.querySelector(`[data-step="${step}"]`).focus({preventScroll: true});
    selectStory(current + step);
  });
  solutionButton.addEventListener('click', openExample);
  solutionDialog.addEventListener('close', () => {
    if (zoom.open) zoom.close();
    storyPicker.close();
    alignExample();
    if (stories.has(location.hash.slice(1))) {
      history.replaceState(history.state, '', location.pathname + location.search);
    }
  });
  solutionButton.hidden = false;
  examples.querySelector('.home-example-controls').hidden = false;

  const placeResume = () => {
    const resume = recent.querySelector(':scope > a');
    if (resume) {
      resume.classList.add('button');
      resume.firstChild.textContent = 'Tiếp tục học ';
    }
  };
  new MutationObserver(placeResume).observe(recent, { attributes: true, attributeFilter: ['hidden'] });
  placeResume();

  const hoverNotes = matchMedia('(min-width: 486px) and (hover: hover) and (pointer: fine)');
  const strandList = home.querySelector('.home-strand-list');
  let activeTopic = null;

  function showTopicNote(topic = null) {
    if (topic === activeTopic) return;
    if (activeTopic) {
      activeTopic.querySelector('.home-topic-note').hidden = true;
      activeTopic.querySelector('.home-topic-info').setAttribute('aria-expanded', 'false');
    }
    activeTopic = topic;
    if (!topic) return;

    const note = topic.querySelector('.home-topic-note');
    note.hidden = false;
    topic.querySelector('.home-topic-info').setAttribute('aria-expanded', 'true');
    const rowBottom = topic.getBoundingClientRect().bottom;
    note.toggleAttribute('data-above', hoverNotes.matches && rowBottom + note.offsetHeight > document.documentElement.clientHeight);
  }

  strandList.querySelectorAll('.home-topic').forEach(topic => {
    const link = topic.querySelector('a');
    const button = topic.querySelector('.home-topic-info');
    button.hidden = false;
    button.addEventListener('click', () => showTopicNote(activeTopic === topic ? null : topic));
    link.addEventListener('pointerenter', event => {
      if (hoverNotes.matches && event.pointerType === 'mouse') showTopicNote(topic);
    });
    topic.addEventListener('pointerleave', () => {
      if (hoverNotes.matches && activeTopic === topic && !link.matches(':focus-visible')) showTopicNote();
    });
    link.addEventListener('focus', () => {
      if (hoverNotes.matches && link.matches(':focus-visible')) showTopicNote(topic);
    });
    link.addEventListener('blur', () => {
      if (activeTopic === topic && !topic.matches(':hover')) showTopicNote();
    });
  });
  strandList.addEventListener('toggle', event => {
    if (!event.target.open && event.target.contains(activeTopic)) showTopicNote();
  }, true);
  document.addEventListener('pointerdown', event => {
    if (activeTopic && !activeTopic.contains(event.target)) showTopicNote();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') showTopicNote();
  });
  hoverNotes.addEventListener('change', () => showTopicNote());

  // Only the legacy strand overview needs to be revealed on navigation.
  const details = [...document.querySelectorAll('[data-home-detail]')];
  function revealDetail() {
    const id = decodeURIComponent(location.hash.slice(1));
    if (stories.has(id)) {
      show(slides.findIndex(s => s.id === id));
      solutionButton.focus({preventScroll: true});
      openExample();
    }
    const target = document.getElementById(id);
    const selected = target?.closest('[data-home-detail]');
    details.forEach(section => { section.hidden = section !== selected; });
    if (selected) requestAnimationFrame(() => target.scrollIntoView());
  }
  addEventListener('hashchange', revealDetail);
  revealDetail();
})();
