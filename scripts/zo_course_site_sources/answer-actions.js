/* Give standalone solution actions one layout before the reader initializes. */
(() => {
  'use strict';
  const label = 'Xem lời giải';
  const text = node => node.textContent.trim().replace(/\s+/g, ' ');
  for (const link of document.querySelectorAll('.reader-content a[href^="#"]')) {
    if (text(link) !== label) continue;
    link.classList.add('zo-answer-action');
    const paragraph = link.parentElement;
    if (paragraph.tagName !== 'P') continue;
    const first = [...paragraph.childNodes].find(node => node.textContent.trim());
    if (first !== link) continue;
    // Keep the link's node and destination so native and course listeners still work.
    const tail = link.nextSibling;
    if (tail?.nodeType === Node.TEXT_NODE) tail.textContent = tail.textContent.replace(/^\s*\.\s*/, '');
    if (!link.nextElementSibling && ![...paragraph.childNodes].slice(1).some(node => node !== link && node.textContent.trim())) {
      paragraph.classList.add('zo-answer-action-row');
      continue;
    }
    const row = document.createElement('p');
    row.className = 'zo-answer-action-row';
    paragraph.before(row);
    row.append(link);
  }
  for (const summary of document.querySelectorAll('.reader-content details > summary')) {
    if (text(summary) === label) summary.classList.add('zo-answer-action');
  }
})();
