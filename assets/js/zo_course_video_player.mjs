/* Shared, lazy YouTube playback for the 2027 course. */
let apiRequest;

function youtubeAPI() {
  if (window.YT?.Player) return Promise.resolve(window.YT);
  if (apiRequest) return apiRequest;
  apiRequest = new Promise((resolve, reject) => {
    const script = document.createElement('script');
    const previous = window.onYouTubeIframeAPIReady;
    const failed = () => {
      clearTimeout(timer);
      script.remove();
      reject(new Error('YouTube API unavailable'));
    };
    const timer = setTimeout(failed, 15000);
    window.onYouTubeIframeAPIReady = () => {
      clearTimeout(timer);
      if (window.YT?.Player) resolve(window.YT);
      else failed();
      if (typeof previous === 'function') previous();
    };
    script.src = 'https://www.youtube.com/iframe_api';
    script.async = true;
    script.onerror = failed;
    document.head.append(script);
  }).catch(error => { apiRequest = null; throw error; });
  return apiRequest;
}

export function validVideoId(id) {
  return /^[A-Za-z0-9_-]{11}$/.test(id || '');
}

export function playbackMessage(state) {
  return {
    connecting: 'Đang mở video trên YouTube…',
    ready: 'Bấm phát trong khung YouTube để xem video.',
    blocked: 'Bấm phát trong khung YouTube để bắt đầu xem.',
    unavailable: 'Video hiện chưa xem được trong khung YouTube. Em có thể thử lại sau.',
    unconfirmed: 'Chưa xác nhận được khả năng phát video. Em có thể thử lại.',
    playing: '',
  }[state];
}

export function mountYouTube(host, id, {title, autoplay = false, onStatus = () => {}}) {
  if (!validVideoId(id)) throw new Error('Invalid YouTube video ID');
  let active = true;
  let player;
  let readyTimer;
  let progressTimer;
  let confirmed = false;
  const frame = document.createElement('iframe');
  const params = new URLSearchParams({playsinline: '1', rel: '0', enablejsapi: '1', origin: location.origin});
  if (autoplay) params.set('autoplay', '1');
  frame.src = `https://www.youtube-nocookie.com/embed/${id}?${params}`;
  frame.title = title;
  frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
  frame.allowFullscreen = true;
  frame.referrerPolicy = 'strict-origin-when-cross-origin';
  host.replaceChildren(frame);

  function report(state, detail) {
    if (!active) return;
    host.dataset.playbackState = state;
    onStatus(state, detail);
  }

  function stopWatching() {
    clearInterval(progressTimer);
    progressTimer = undefined;
  }

  function failure(state, detail) {
    clearTimeout(readyTimer);
    stopWatching();
    report(state, detail);
  }

  function watchPlayback(event, YT) {
    stopWatching();
    if (event.data !== YT.PlayerState.PLAYING || confirmed) return;
    const start = event.target.getCurrentTime();
    // A ready or cued iframe does not establish playback. Require progress.
    progressTimer = setInterval(() => {
      if (!active) { stopWatching(); return; }
      if (event.target.getPlayerState() === YT.PlayerState.PLAYING &&
          event.target.getCurrentTime() > start + 0.15) {
        confirmed = true;
        stopWatching();
        report('playing');
      }
    }, 250);
  }

  report('connecting');
  readyTimer = setTimeout(() => failure('unconfirmed'), 20000);
  youtubeAPI().then(YT => {
    if (!active || !host.contains(frame)) return;
    player = new YT.Player(frame, {events: {
      onReady() { clearTimeout(readyTimer); if (!confirmed) report('ready'); },
      onStateChange(event) { if (active) watchPlayback(event, YT); },
      onError(event) { failure('unavailable', event.data); },
      onAutoplayBlocked() { if (!confirmed) report('blocked'); },
    }});
  }).catch(() => failure('unconfirmed'));

  return {
    destroy() {
      active = false;
      clearTimeout(readyTimer);
      stopWatching();
      player?.destroy();
      frame.remove();
      delete host.dataset.playbackState;
    },
  };
}
