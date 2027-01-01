"""Project the series page and its two entry points into the current course."""
import json
import re
from datetime import datetime
from html import escape
from pathlib import Path

from . import context as c

TITLE = 'Hành trình của Nam'
PAGE = c.HOME / 'hanh-trinh-cua-nam.html'
DATA = c.ROOT / c.HOME / '_data/hanh_trinh_cua_nam.json'
ASSETS = c.ASSETS.relative_to(c.OUT)
MANIFEST = ASSETS / 'nam-episodes.json'
HOME_COVER = ASSETS / 'nam-covers/v2/hanh-trinh-cua-nam.webp'
HOME_STYLE = ASSETS / 'nam-home.css'
HOME_NAV = re.compile(r'(<nav\b[^>]*\bclass="home-opening-strands"[^>]*>)(.*?)(</nav>)', re.S)
HOME_ENTRY = re.compile(r'\n?<aside\b[^>]*\bid="nam-series-entry"[^>]*>.*?</aside>', re.S)
HOME_DISCOVERY_END = re.compile(r'<script\b[^>]*\bid="home-example-data"[^>]*>.*?</script>\s*</section>', re.S)
HOME_STYLE_LINK = re.compile(r'<link\b[^>]*\bid="nam-home-style"[^>]*>')
COURSE_TITLE = re.compile(r'(<h2 id="home-strands-summary">).*?(</h2>)', re.S)
READER_ASSETS = re.compile(r'<!-- nam-videos -->.*?<!-- /nam-videos -->', re.S)


def load():
    episodes = json.loads(DATA.read_text('utf-8'))
    for field in ('id', 'topic', 'number'):
        if len({ep[field] for ep in episodes}) != len(episodes):
            raise ValueError(f'Trùng {field} trong danh sách Hành trình của Nam')
    for ep in episodes:
        legacy_id = re.fullmatch(r'ZO-V\d{6}', ep['id'])
        dossier_id = (re.fullmatch(r'R[1-8]-G\d{2}', ep['topic'])
                      and ep['id'] == 'HANH-TRINH-NAM-' + ep['topic'])
        if (not (legacy_id or dossier_id) or ep['topic'].lower().replace('-', '_') not in c.KEYS
                or not isinstance(ep['number'], int) or ep['number'] < 1 or not ep['title'].strip()
                or ep['cover'] not in (f"nam-covers/{ep['id']}.png", f"nam-covers/v2/{ep['id']}.png")
                or ep['status'] not in ('published', 'scheduled', 'unpublished')
                or (ep['status'] != 'unpublished' and not re.fullmatch(r'[\w-]{11}', ep['youtubeId'], re.ASCII))):
            raise ValueError(f"Dữ liệu tập không hợp lệ: {ep['id']}")
        if ep['status'] == 'scheduled' and datetime.fromisoformat(ep['publishAt']).tzinfo is None:
            raise ValueError(f"Thiếu múi giờ công bố: {ep['id']}")
    return sorted(episodes, key=lambda ep: ep['number'])


def project_home(html):
    from .build import btn

    home = c.PAGES['home']
    action = btn(PAGE.name, 'Chọn tập để xem')
    entry = f'''<aside id="nam-series-entry" class="nam-home-card" aria-labelledby="nam-home-title">
<img src="{c.rel(HOME_COVER, home)}" width="960" height="540" alt="" loading="lazy">
<div class="nam-home-copy">
<h2 id="nam-home-title">{TITLE}</h2>
<p>Theo chân Nam qua từng chuyên đề và xem cậu gỡ những chỗ vướng khi ôn Toán.</p>
{action}</div></aside>'''

    def update_heading(match):
        # This is the visible successor of the Home QMD's topic catalog.
        topics, count = COURSE_TITLE.subn(r'\g<1>Hôm nay, em muốn học gì?\g<2>', match[2])
        if count != 1:
            raise ValueError('Thiếu tiêu đề chọn học trên trang chủ')
        return match[1] + topics + match[3]

    rendered, count = HOME_NAV.subn(update_heading, HOME_ENTRY.sub('', html))
    if count != 1:
        raise ValueError('Thiếu mục chọn học trên trang chủ')
    rendered, count = HOME_DISCOVERY_END.subn(lambda match: match[0] + '\n' + entry, rendered)
    if count != 1:
        raise ValueError('Thiếu điểm đặt thẻ sau Thẻ khám phá')
    style = f'<link id="nam-home-style" rel="stylesheet" href="{c.rel(HOME_STYLE, home)}">'
    return HOME_STYLE_LINK.sub('', rendered).replace('</head>', style + '</head>', 1)


def runtime(html, page, topic=None):
    attrs = f' data-topic="{topic}"' if topic else ''
    marker = ('<!-- nam-videos -->'
              f'<link rel="stylesheet" href="{c.rel(ASSETS / "nam-videos.css", page)}">'
              f'<script src="{c.rel(ASSETS / "nam-videos.js", page)}"'
              f' data-nam-manifest="{c.rel(MANIFEST, page)}" data-series="{c.rel(PAGE, page)}"'
              f'{attrs} defer></script><!-- /nam-videos -->')
    return READER_ASSETS.sub('', html).replace('</head>', marker + '</head>', 1)


def project_page(html, page):
    if page == c.PAGES['home']:
        return project_home(html)
    code = page.parent.name.upper().replace('_', '-')
    if page == c.PAGES.get(page.parent.name) and any(ep['topic'] == code for ep in load()):
        return runtime(html, page, code)
    return html


def series_page():
    from .build import document, footer, header

    previous = c.PAGE
    c.PAGE = c.PAGES['home']
    try:
        return _series_document(document, footer, header)
    finally:
        c.PAGE = previous


def _series_document(document, footer, header):
    body = f"""{header()}<main id="main-content" class="utility-main nam-series">
    <h1>{escape(TITLE)}</h1>
    <p class="utility-intro">Theo chân Nam khi cậu gỡ từng chỗ vướng trong lúc ôn Toán.</p>
    <label class="nam-mobile-picker" hidden>Chọn tập theo chuyên đề
      <select></select>
    </label>
    <div class="nam-layout" id="nam-series">
      <section class="nam-episode" aria-labelledby="nam-episode-title" hidden></section>
      <nav class="nam-picker" aria-label="Chọn tập theo chuyên đề" hidden>
        <h2>Chọn tập theo chuyên đề</h2><ol></ol>
      </nav>
    </div><p id="nam-catalog-status" role="status">Đang tải danh sách tập…</p></main>{footer()}"""
    return runtime(c.finish(document(TITLE, body, 'nam-videos'), PAGE), PAGE)


def asset_sources(episodes):
    from zo_course_player_assets import PLAYER
    sources = {MANIFEST: DATA, **{ASSETS / name: c.DESIGN / name
                                 for name in ('nam-videos.js', 'nam-videos.css')}}
    sources[PLAYER] = c.ROOT / PLAYER
    sources[HOME_STYLE] = c.DESIGN / HOME_STYLE.name
    sources[HOME_COVER] = c.ROOT / c.HOME / 'assets/video/hanh_trinh_cua_nam/v2' / HOME_COVER.name
    for ep in episodes:
        cover = Path(ep['cover'])
        sources[ASSETS / cover] = c.ROOT / c.HOME / 'assets/video/hanh_trinh_cua_nam' / cover.relative_to('nam-covers')
    return sources


def rebuild(site):
    """Refresh only the series, Home entry, matching overviews and their assets."""
    from zo_course_site_sections import build_lock, digest, publish_changes

    episodes = load()
    pages = [c.PAGES['home'], *(c.PAGES[ep['topic'].lower().replace('-', '_')] for ep in episodes)]
    with build_lock(site.ROOT / '.quarto/course-site-sections.lock'):
        changes = {}
        def stage(path, after):
            path.parent.mkdir(parents=True, exist_ok=True)
            changes[path] = (path.read_bytes() if path.exists() else None, after)

        original = site.CURRENT.read_bytes()
        record = json.loads(original)
        for page in pages:
            path = c.OUT / page
            before = path.read_bytes()
            if record['outputs'].get(page.as_posix()) != digest(before):
                raise ValueError(f'HTML hiện hành không khớp biên nhận: {page}')
            stage(path, project_page(before.decode('utf-8'), page).encode('utf-8'))
        stage(c.OUT / PAGE, series_page().encode('utf-8'))
        for page in [*pages, PAGE]:
            record['outputs'][page.as_posix()] = digest(changes[c.OUT / page][1])

        from zo_course_ink_assets import BINDINGS, displayed_cover
        bindings = json.loads((c.ROOT/BINDINGS).read_bytes()) if (c.ROOT/BINDINGS).exists() else {}
        for output, source in asset_sources(episodes).items():
            content = displayed_cover(c.OUT, c.OUT/output, source.read_bytes(), bindings, build=True)
            stage(c.OUT / output, content)
            record['assets'][output.as_posix()] = digest(content)
        stage(site.CURRENT, (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
        publish_changes(changes)
    return {'pages': [str(p) for p in [*pages, PAGE]], 'episodes': len(episodes)}
