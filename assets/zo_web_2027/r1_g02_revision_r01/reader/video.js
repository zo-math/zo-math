/* Optional media is loaded when the card is open, regardless of local dates. */
(() => {
  'use strict';
  const videos = [...document.querySelectorAll('.zo-learning-video[data-youtube-id]')];
  const attempts = new Map();

  function visible(video) {
    if (!video.open || video.closest('[hidden]') || !video.getClientRects().length) return false;
    for (let node = video.parentElement; node; node = node.parentElement) {
      if (node.matches('details:not([open])')) return false;
    }
    return true;
  }

  function clearNotice(video) {
    video.querySelectorAll('.zo-video-status, .zo-video-retry').forEach(node => node.remove());
  }

  function stop(video) {
    attempts.get(video)?.playback?.destroy();
    attempts.delete(video);
    video.querySelector('.zo-video-player').replaceChildren();
    clearNotice(video);
  }

  async function start(video) {
    if (!visible(video)) return;
    stop(video);
    const host = video.querySelector('.zo-video-player');
    const id = video.dataset.youtubeId;
    if (!/^[A-Za-z0-9_-]{11}$/.test(id || '')) return;
    const attempt = {};
    attempts.set(video, attempt);
    const status = document.createElement('p');
    status.className = 'zo-video-status';
    status.setAttribute('role', 'status');
    host.before(status);
    const retry = document.createElement('button');
    retry.className = 'zo-video-retry button secondary';
    retry.type = 'button';
    retry.textContent = 'Thử lại';
    retry.hidden = true;
    status.after(retry);
    retry.addEventListener('click', () => start(video));
    try {
      const {mountYouTube, playbackMessage} = await import('./zo_course_video_player.mjs');
      if (attempts.get(video) !== attempt || !visible(video)) return;
      attempt.playback = mountYouTube(host, id, {
        title: video.querySelector('summary').textContent.trim(),
        onStatus(state) {
          if (attempts.get(video) !== attempt) return;
          status.textContent = playbackMessage(state);
          status.hidden = state === 'playing';
          retry.hidden = !['unavailable', 'unconfirmed'].includes(state);
        },
      });
    } catch {
      if (attempts.get(video) !== attempt) return;
      status.textContent = 'Chưa mở được video. Em thử lại sau.';
      status.hidden = false;
      retry.hidden = false;
    }
  }

  function sync() {
    for (const video of videos) {
      if (!video.querySelector('.zo-video-player')) continue;
      if (!visible(video)) {
        if (attempts.has(video)) stop(video);
      } else if (!attempts.has(video)) {
        start(video);
      }
    }
  }

  document.addEventListener('toggle', sync, true);
  window.addEventListener('hashchange', sync);
  window.addEventListener('popstate', sync);
  window.addEventListener('focus', sync);
  new MutationObserver(sync).observe(document.body, {
    subtree: true, attributes: true, attributeFilter: ['hidden', 'open'],
  });
  sync();
})();
