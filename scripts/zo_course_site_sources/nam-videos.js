/* Both surfaces load the same episode catalog when opened. */
(() => {
  const config = document.currentScript.dataset;
  const manifest = new URL(config.namManifest, location.href);
  const series = new URL(config.series, location.href);
  const seriesHost = document.getElementById('nam-series');
  const youtubeId = /^[A-Za-z0-9_-]{11}$/;
  const topicCode = /^R[1-8]-G\d{2}$/;
  const playbacks = new WeakMap();

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function episodeSection(host, episode, overview) {
    playbacks.get(host)?.destroy();
    playbacks.delete(host);
    host.classList.remove('nam-episode-open');
    const title = element(overview ? 'h3' : 'h2', 'nam-title', episode.title);
    title.id = 'nam-episode-title';
    host.setAttribute('aria-labelledby', title.id);
    host.dataset.episode = episode.id;
    const copy = element('div', 'nam-copy');
    copy.append(element('p', 'nam-number', overview ? `Hành trình của Nam · Tập ${episode.number}` : `Tập ${episode.number}`), title);
    const player = element('div', 'nam-player');
    const cover = element('img');
    cover.alt = '';
    cover.src = new URL(episode.cover, manifest);
    cover.width = 1920;
    cover.height = 1080;
    if (youtubeId.test(episode.youtubeId)) {
      const launch = element('button', 'nam-cover');
      launch.type = 'button';
      launch.setAttribute('aria-label', `Mở video tập ${episode.number}: ${episode.title}`);
      launch.append(cover, element('span', 'nam-play-label', '▶ Xem video'));
      const status = element('p', 'nam-topic-status');
      status.setAttribute('role', 'status');
      status.hidden = true;
      copy.append(status);
      let pending = false;
      async function openVideo() {
        if (pending) return;
        pending = true;
        playbacks.get(host)?.destroy();
        try {
          const {mountYouTube, playbackMessage} = await import('../js/zo_course_video_player.mjs');
          if (!player.isConnected) return;
          const playback = mountYouTube(player, episode.youtubeId, {
            title: `Hành trình của Nam · Tập ${episode.number} · ${episode.title}`,
            onStatus(state) {
              status.replaceChildren(document.createTextNode(playbackMessage(state)));
              status.hidden = state === 'playing';
              if (state === 'unavailable' || state === 'unconfirmed') {
                const retry = element('button', 'button secondary', 'Thử lại');
                retry.type = 'button';
                retry.addEventListener('click', openVideo, {once: true});
                status.append(' ', retry);
              }
            },
          });
          playbacks.set(host, playback);
          if (overview) host.classList.add('nam-episode-open');
        } catch {
          status.textContent = 'Chưa mở được video. Em thử bấm lại.';
          status.hidden = false;
          player.replaceChildren(launch);
        } finally {
          pending = false;
        }
      }
      launch.addEventListener('click', openVideo);
      player.append(launch);
    } else {
      player.append(cover, element('p', 'nam-play-label', 'Video chưa phát hành'));
    }
    host.replaceChildren(player, copy);
    host.hidden = false;
    return copy;
  }

  async function allowTopic(destination, episode, disabled, status) {
    try {
      const response = await fetch(destination, {cache: 'no-store'});
      if (!response.ok || new URL(response.url).origin !== location.origin) throw new Error();
      const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
      const page = JSON.parse(doc.getElementById('page-data').textContent);
      if (page.course?.id !== episode.topic.toLowerCase().replace('-', '_') ||
          !doc.getElementById('tong-quan')) throw new Error();
      const link = element('a', 'button primary', disabled.textContent);
      link.href = destination;
      disabled.replaceWith(link);
      status.remove();
    } catch {
      status.textContent = 'Trang này chưa phát hành';
    }
  }

  function showSeries(episodes) {
    const host = seriesHost.querySelector('.nam-episode');
    const picker = seriesHost.querySelector('.nam-picker');
    const mobile = document.querySelector('.nam-mobile-picker');
    const selectMenu = mobile.querySelector('select');
    const links = new Map();
    const list = picker.querySelector('ol');
    for (const episode of episodes) {
      const item = element('li');
      const link = element('a');
      link.href = `#${episode.id}`;
      link.append(element('span', 'nam-picker-number', `Tập ${episode.number}`),
        element('span', '', episode.title));
      item.append(link);
      links.set(episode.id, link);
      list.append(item);
      const option = element('option', '', `Tập ${episode.number} · ${episode.title}`);
      option.value = episode.id;
      selectMenu.append(option);
    }
    function select() {
      const episode = episodes.find(ep => `#${ep.id}` === location.hash) || episodes[0];
      selectMenu.value = episode.id;
      if (host.dataset.episode === episode.id) return;
      const copy = episodeSection(host, episode, false);
      for (const [id, link] of links) {
        if (id === episode.id) link.setAttribute('aria-current', 'true');
        else link.removeAttribute('aria-current');
      }
      const actions = element('div', 'nam-topic-actions');
      const disabled = element('button', 'button primary', 'Vào chuyên đề');
      disabled.type = 'button';
      disabled.disabled = true;
      const status = element('p', 'nam-topic-status', 'Đang kiểm tra trang chuyên đề…');
      status.setAttribute('role', 'status');
      actions.append(disabled, status);
      copy.append(actions);
      const key = episode.topic.toLowerCase().replace('-', '_');
      const destination = new URL(`../../hoc_lieu/${key}/index.html#tong-quan`, series);
      allowTopic(destination, episode, disabled, status);
    }
    picker.hidden = false;
    mobile.hidden = false;
    selectMenu.addEventListener('change', () => { location.hash = selectMenu.value; });
    select();
    window.addEventListener('hashchange', select);
  }

  async function load() {
    const response = await fetch(manifest, {cache: 'no-store'});
    if (!response.ok) throw new Error();
    const episodes = (await response.json()).filter(ep => topicCode.test(ep.topic));
    if (!episodes.length) throw new Error();
    if (seriesHost) {
      showSeries(episodes);
      document.getElementById('nam-catalog-status').hidden = true;
      return;
    }
    const episode = episodes.find(ep => ep.topic === config.topic);
    const intro = document.querySelector('#tong-quan #overview-introduction');
    if (!episode || !intro) return;
    const host = element('section', 'nam-episode nam-episode-compact');
    const copy = episodeSection(host, episode, true);
    const all = element('a', 'text-link nam-all', 'Xem các tập Hành trình của Nam');
    all.href = new URL(`#${episode.id}`, series);
    copy.append(all);
    intro.after(host);
  }

  load().catch(() => {
    const status = document.getElementById('nam-catalog-status');
    if (status) status.textContent = 'Chưa tải được danh sách tập. Em thử tải lại trang.';
  });
})();
