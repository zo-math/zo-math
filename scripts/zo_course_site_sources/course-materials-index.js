// Older bookmarks used a query for the paper and a fragment for the picker.
(() => {
  const {items, anchors} = JSON.parse(document.querySelector('[data-routes]').dataset.routes);
  function followBookmark() {
    const paper = new URLSearchParams(location.search).get('de');
    const anchor = location.hash.slice(1);
    if (Object.hasOwn(items, paper)) location.replace(items[paper]);
    else if (Object.hasOwn(anchors, anchor)) location.replace(anchors[anchor]);
  }
  addEventListener('hashchange', followBookmark);
  followBookmark();
})();
