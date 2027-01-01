// Reuse Quarto's public index and scoring without blocking typing or playback.
importScripts('../../site_libs/quarto-search/fuse.min.js');

let index;
let pending = '';
async function loadIndex() {
  const response = await fetch('../../search.json');
  if (!response.ok) throw new Error('search.json');
  const docs = await response.json();
  index = new Fuse(docs, {
    keys: [{name:'title', weight:20}, {name:'section', weight:20}, {name:'text', weight:10}],
    ignoreLocation:true,
    threshold:0.1
  });
  if (pending) lookup(pending);
}

function lookup(term) {
  const matches = index.search(term, {limit:50}).map(({item}) => {
    const text = (item.text || '').replace(/\s+/g, ' ');
    const at = text.toLowerCase().indexOf(term.toLowerCase());
    const start = at > 50 ? text.lastIndexOf(' ', at - 50) + 1 : 0;
    const endOfWord = text.indexOf(' ', Math.max(at + term.length + 60, start + 155));
    const end = endOfWord < 0 ? text.length : endOfWord;
    const excerpt = at < 0 ? '' :
      (start ? '…' : '') + text.slice(start, end) + (end < text.length ? '…' : '');
    return {href:item.href.replace(/^\.\//, ''), title:item.title, section:item.section, excerpt};
  });
  postMessage({term, matches});
}

onmessage = ({data}) => {
  if (index) lookup(data);
  else pending = data;
};
loadIndex().catch(() => postMessage({failed:true}));
