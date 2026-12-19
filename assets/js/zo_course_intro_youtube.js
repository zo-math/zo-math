/* Start the embedded player on request, using YouTube's live playback state. */
(() => {
  for (const host of document.querySelectorAll('.home-youtube[data-youtube-id]')) {
    const button = host.querySelector('button');
    const notice = host.parentElement.querySelector('.home-youtube-notice');
    if (!button || !notice || !/^[A-Za-z0-9_-]{11}$/.test(host.dataset.youtubeId)) continue;
    let playback;
    let pending = false;
    button.disabled = false;

    async function openVideo() {
      if (pending) return;
      pending = true;
      playback?.destroy();
      try {
        const {mountYouTube, playbackMessage} = await import('./zo_course_video_player.mjs');
        playback = mountYouTube(host, host.dataset.youtubeId, {
          title: button.getAttribute('aria-label'),
          autoplay: true,
          onStatus(state) {
            notice.replaceChildren(document.createTextNode(playbackMessage(state)));
            notice.hidden = state === 'playing';
            if (state === 'unavailable' || state === 'unconfirmed') {
              const retry = document.createElement('button');
              retry.type = 'button';
              retry.className = 'button secondary';
              retry.textContent = 'Thử lại';
              retry.addEventListener('click', openVideo, {once: true});
              notice.append(' ', retry);
            }
          },
        });
      } catch {
        notice.textContent = 'Chưa mở được video. Em thử bấm lại.';
        notice.hidden = false;
        host.replaceChildren(button);
      } finally {
        pending = false;
      }
    }
    button.addEventListener('click', openVideo);
  }
})();
