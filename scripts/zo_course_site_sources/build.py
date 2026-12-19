"""Canonical r20 presentation of freshly rendered course sources."""
from pathlib import Path
from html import escape as esc
from urllib.parse import urlsplit, unquote, quote
import json, re, shutil, sys
from bs4 import BeautifulSoup
import yaml
from functools import lru_cache
from datetime import datetime
from . import context as c
from .context import DESIGN, PAGES, KEYS, OUT, sha, native_ref as resolved_ref, catalog, presence_data
from .guidance_content import GUIDES
from .catalog_notes import add_catalog_notes
from .learning_pages import guide_hub, self_check_article
from .reader_overview import overview_content, overview_aliases


ICONS = {
 'arrow':'M5 12h14m-6-6 6 6-6 6', 'back':'M19 12H5m6-6-6 6 6 6',
 'book':'M12 5v15m0-15C8 2 4 3 2 4v15c3-1 7-1 10 1 3-2 7-2 10-1V4c-3-1-7-2-10 1Z',
 'pen':'m15 4 5 5M4 20l4-1L21 6l-5-5L3 14l-1 8Z',
 'check':'m8 12 3 3 6-7M9 3H5v18h14V3h-4M9 1h6v4H9Z',
 'repeat':'M20 8A8 8 0 0 0 6 5L3 8m0-5v5h5m-4 8a8 8 0 0 0 14 3l3-3m0 5v-5h-5',
 'bookmark':'M6 3h12v18l-6-4-6 4Z', 'search':'M21 21l-5-5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z',
 'grid':'M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z',
 'menu':'M4 6h16M4 12h16M4 18h16', 'close':'m6 6 12 12M6 18 18 6',
 'help':'M9 8a3 3 0 1 1 5 2c-2 1-2 2-2 3m0 4h.01M22 12A10 10 0 1 1 2 12a10 10 0 0 1 20 0Z',
 'focus':'M9 3H3v6m12-6h6v6M3 15v6h6m12-6v6h-6',
 'clock':'M12 7v5l3 2m7-2A10 10 0 1 1 2 12a10 10 0 0 1 20 0Z',
 'download':'M12 3v12m-5-5 5 5 5-5M3 15v6h18v-6',
 'layers':'m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5',
 'bulb':'M9 18c0-4-4-4-4-9a7 7 0 0 1 14 0c0 5-4 5-4 9H9Zm0 3h6',
 'notebook':'M6 3h13a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6V3ZM3 7h6m-6 5h6m-6 5h6m3-8h5m-5 4h5',
 'folder-open':'M3 19V6a2 2 0 0 1 2-2h5l2 3h6a2 2 0 0 1 2 2v2M3 19l3-8h16l-3 8H3Z',
 'text-page':'M6 3h8l4 4v14H6V3Zm8 0v4h4M9 11h6m-6 3h6m-6 3h6',
 'course-panel':'M6 4.5h12a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3v-9a3 3 0 0 1 3-3ZM7 8v8',
 'sliders':'M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10M7 4h4v4H7Zm6 6h4v4h-4ZM7 16h4v4H7Z',
 'chevron':'m9 5 7 7-7 7', 'spark':'m12 2 3 7 7 3-7 3-3 7-3-7-7-3 7-3Z',
}
APPEARANCE_ICON = 'sliders'

def icon(name, *, size=None, viewbox_x=0):
    dimensions = '' if size is None else f' style="width:{size}px;height:{size}px"'
    return f'<svg class="icon"{dimensions} viewBox="{viewbox_x} 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'

def btn(href,text,style='primary',name='arrow',extra=''):
    return f'<a class="button {style}" href="{esc(href)}" {extra}>{esc(text)}{icon(name)}</a>'

def header(active='course', reader=False):
    if reader:active='topics'
    course_title = esc(course_program()['title'])
    return f'''<a class="skip-link" href="#main-content">Đến nội dung</a>
<header class="site-header"><a class="brand" href="index.html" aria-label="ZO Math · {course_title}"><img src="logo.svg" alt="ZO Math" width="117" height="32"></a>
<nav class="global-nav" aria-label="Điều hướng khóa học"><a href="index.html" {'aria-current="page"' if active=='course' else ''}>{course_title}</a><a href="chuyen-de.html" {'aria-current="page"' if active=='topics' else ''}>Chuyên đề</a><a href="cach-hoc.html" {'aria-current="page"' if active=='guide' else ''}>Cách học</a></nav>
<div class="header-controls"><a class="header-saved" href="da-luu.html" aria-label="Học liệu đã lưu" {'aria-current="page"' if active=='saved' else ''}>{icon('bookmark')}<span class="saved-count" hidden>0</span></a><button class="icon-button appearance-open" data-open-presence="appearance" aria-label="Tùy chọn giao diện" title="Tùy chọn giao diện">{icon(APPEARANCE_ICON)}</button></div></header>'''

def footer():
    config=yaml.safe_load((c.ROOT/'_quarto.yml').read_text('utf-8'))
    center=config['website']['page-footer']['center']
    import re
    info=''.join('<a href="'+esc(c.rel(Path(href.lstrip('/')).with_suffix('.html')),quote=True)+'">'+esc(label)+'</a>' for label,href in re.findall(r'\[([^\]]+)\]\(([^)]+)\)',center))
    social=''.join('<a href="'+esc(a['href'],quote=True)+'">'+esc(a.get('title',''))+'</a>' for a in BeautifulSoup(center,'html.parser').select('a[href]'))
    copyright=re.search(r'©\s*\d{4}\s+ZO Math',center)
    assert copyright and info and social,'Canonical footer missing'
    return '<footer class="site-footer" aria-label="Chân trang ZO Math"><div class="footer-inner"><nav aria-label="Thông tin ZO Math">'+info+'</nav><nav class="footer-social" aria-label="Kết nối ZO Math">'+social+'</nav><p class="footer-copyright">'+copyright.group()+' · Học liệu miễn phí</p></div></footer>'

def document(title,body,kind='home',data=None,css=None):
    source=c.ROOT/c.PAGE.with_suffix('.qmd')
    if not source.is_file():source=c.ROOT/c.PAGES['home'].with_suffix('.qmd')
    metadata=yaml.safe_load(source.read_text('utf-8').split('---',2)[1])
    robots='noindex,nofollow' if metadata.get('draft',False) else 'index,follow'
    extra=''.join(f'<link rel="stylesheet" href="{esc(h)}">' for h in (css or []))
    payload=json.dumps(dict(data or {},presence=presence_data()),ensure_ascii=False).replace('</','<\\/')
    return f'''<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="{robots}"><title>{esc(title)} · ZO Math</title>{extra}<link rel="stylesheet" href="zo-colors.css"><link rel="stylesheet" href="site.css"><link rel="stylesheet" href="course-redesign.css"><link rel="stylesheet" href="learning-redesign.css"><link rel="stylesheet" href="guidance.css"><link rel="stylesheet" href="review-rounds.css"><link rel="stylesheet" href="learning-format.css"></head><body class="site-{kind} zo-web-2027-production" data-page="{kind}">{body}{presence_shell()}<div class="toast" role="status" aria-live="polite" hidden></div><script id="page-data" type="application/json">{payload}</script><script src="app.js" defer></script><script src="presence.js" defer></script><script src="review-rounds.js" defer></script></body></html>'''


def time_readout():
    units=[('days','ngày'),('hours','giờ'),('minutes','phút'),('seconds','giây')]
    return '<div class="exam-readout" role="timer" aria-live="off">'+''.join(f'<div class="exam-unit"><strong data-{key}>—</strong><span>{label}</span></div>' for key,label in units)+'</div>'


def hero_clock(show_caption=True):
    p=presence_data()
    caption='<span class="exam-caption">THI TỐT NGHIỆP THPT 2027</span>' if show_caption else ''
    return f'''<section class="exam-hero-clock" id="exam-hero-clock" aria-label="Đếm ngược ngày thi"><div class="exam-heading">{caption}<h2>Đếm ngược ngày thi</h2><button class="exam-date" data-open-presence="timer">Ngày tạm tính · {p['date']} {icon('chevron')}</button></div>{time_readout()}<span class="exam-paused" hidden>Đã tạm dừng cập nhật</span></section>'''


def appearance_panel():
    return '<section data-presence-panel="appearance" hidden><p>Chọn màu nền quanh trang. Phần đọc luôn giữ nền trắng.</p><fieldset class="theme-options"><legend>Màu nền</legend>'+c.appearance_swatches()+'</fieldset><label class="exam-auto"><input type="checkbox" id="grayscale"> Sắc xám</label><p class="presence-timer-note">Lựa chọn được lưu trên trình duyệt này.</p></section>'


def presence_shell():
    p=presence_data()
    clock=''.join(f'<span class="presence-unit"><strong data-{key}>—</strong><span>{label}</span></span>' for key,label in [('days','ngày'),('hours','giờ'),('minutes','phút'),('seconds','giây')])
    return f'''<aside class="course-presence" id="course-presence" aria-label="Đồng hồ và bảo trợ"><div class="presence-study-tools"></div><button class="presence-time" data-open-presence="timer" aria-label="Đếm ngược ngày thi. Mở thông tin ngày thi" title="Thông tin ngày thi"><span class="presence-count">{clock}</span><small class="exam-paused" hidden>Đã tạm dừng</small></button><button class="presence-support" data-open-presence="support" aria-label="Mời ZO Math một ly trà sữa. Mở mã QR bảo trợ" title="Mở mã QR bảo trợ"><img class="presence-qr" src="{p['qr']}" alt="" width="64" height="64"><span class="presence-support-label"><span>Mời ZO Math</span><strong>một ly trà sữa 🧋</strong><small class="presence-support-compact">Mời trà sữa</small></span></button><div class="presence-save"></div></aside>
<dialog id="presence-dialog" class="presence-dialog" aria-labelledby="presence-dialog-title"><div class="presence-dialog-head"><h2 id="presence-dialog-title">{esc(p['title'])}</h2><button class="icon-button" data-close-presence aria-label="Đóng bảng tiện ích">{icon('close')}</button></div><section data-presence-panel="support"><p>{esc(p['invitation'])}</p><img class="dialog-qr" src="{p['qr']}" alt="Mã QR Vietcombank để bảo trợ ZO Math" width="256" height="256"><dl class="presence-bank"><div><dt>Ngân hàng</dt><dd>{esc(p['bank'])}</dd></div><div><dt>Chủ tài khoản</dt><dd>{esc(p['owner'])}</dd></div><div><dt>Số tài khoản</dt><dd>{esc(p['account'])}</dd></div><div><dt>Nội dung chuyển khoản</dt><dd>{esc(p['memo'])}</dd></div></dl><div class="presence-actions"><button class="button primary" data-copy-account>Sao chép số tài khoản</button><a class="button secondary" href="{p['qr']}" download="QR-bao-tro-ZO-Math.jpg">Lưu QR {icon('download')}</a></div><p class="presence-copy-status" role="status"></p></section><section data-presence-panel="timer" hidden>{time_readout()}<p class="exam-target">{p['date']} · Giờ Việt Nam</p><p><strong>Ngày tạm tính.</strong> {esc(p['notice'])}</p><a class="text-link" href="{esc(p['source'])}" target="_blank" rel="noopener">Xem lịch thi năm 2026 {icon('arrow')}</a><label class="exam-auto"><input type="checkbox" id="exam-auto" checked> Tự động cập nhật thời gian</label><p class="presence-timer-note">Khi bật lại, đồng hồ cập nhật theo thời gian hiện tại.</p></section>{appearance_panel()}</dialog>'''

def snapshot_stats(root):
    return {'text':sha_text(root.get_text()),'math':[str(m) for m in root.select('math')],
            'ids':[n['id'] for n in root.select('[id]')],
            'headings':[(n.name,n.get_text()) for n in root.select('h1,h2,h3,h4,h5,h6')],
            'images':len(root.select('img')),'tables':len(root.select('table'))}

def sha_text(text):
    import hashlib
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

MODES=[('bai-hoc','Bài học','Hiểu ý tưởng và cách làm','book'),('phieu-luyen','Luyện tập','Tự làm, đối chiếu, sửa lỗi','pen'),
       ('tu-kiem-tra','Kiểm tra','Thử sức trong một lượt tự làm','check'),('on-lai','Ôn lại','Gọi lại kiến thức sau một khoảng nghỉ','repeat')]

def card(p, square_cover, title_reference):
    key = p['id']
    return f'''<article class="course-card topic-card" id="{key.replace('_', '-')}" data-course="{key}" data-group="{p['group']}" aria-labelledby="title-{key}">
<a class="topic-card-entry" href="{esc(p['url'])}" data-overview data-course-page="{key}" aria-labelledby="title-{key}">
<figure class="topic-art"><img src="{esc(square_cover)}" alt="{esc(p['coverAlt'])}" loading="lazy"></figure>
<div class="topic-title-band" data-title-reference="{esc(title_reference)}"><h3 id="title-{key}">{esc(p['title'])}</h3><span class="topic-card-arrow">{icon('arrow')}</span></div>
</a>
<button class="save-course icon-button" data-save="{key}" aria-label="Lưu chuyên đề {esc(p['title'])}" aria-pressed="false">{icon('bookmark')}</button>
</article>'''

def home(items, *, opening_data, opening_cards):
    source=c.OUT/PAGES['home']
    original=c.fresh('home')
    def fragment(selector):
        node=BeautifulSoup(str(original.select_one(selector)),'html.parser').find()
        assert node is not None,selector
        for element in [node]+node.select('[src],[href],[data-canonical-href]'):
            for attr in ['src','href','data-canonical-href']:
                if element.get(attr):element[attr]=resolved_ref(element[attr],source)
        return node
    title=original.select_one('#home-title').decode_contents()
    lead=original.select_one('.home-lead').decode_contents()
    art=fragment('.home-journey img')
    video=fragment('.home-video-media')
    scope=fragment('#tám-mạch');scope['class']=['course-section','course-scope']
    for badge in scope.select('.home-topic-number'):badge.decompose()
    service=fragment('#hoc-truc-tiep');service['class']=['course-section','course-service']
    faq=fragment('#cau-hoi-thuong-gap');faq['class']=['course-section','course-faq']
    support=fragment('#ung-ho');support['class']=['course-section','course-support']
    support.select_one('h3').name='h2'
    support.select_one('.support-content > p').replace_with(fragment('.home-support-note'))
    journey=fragment('#lo-trinh-on-thi')
    journey.select_one('#cach-hoc')['href']='cach-hoc.html'
    # These destinations are generated by the site and have no individual QMD.
    from .course_materials import DIRECTORY
    from .course_materials_index import COPY
    for area in (journey, faq):
        for link in area.select('a[href="#hoc-lieu-hien-co"]'):
            link['href']='chuyen-de.html#chuyen-de'
    branches=yaml.safe_load((c.ROOT/COPY).read_text('utf-8'))['branches']
    for link in journey.select('span[data-branch]'):
        branch=link.attrs.pop('data-branch')
        if branch not in branches:
            raise ValueError('Unknown course material branch: '+branch)
        if link.parent.name=='p':
            link.parent.unwrap()
        link.name='a'
        link['href']=c.rel(DIRECTORY/(branch+'.html'), PAGES['home'])
    for link in journey.select('.journey-step a[href]'):
        link.append(BeautifulSoup(icon('arrow'),'html.parser'))
        if urlsplit(link['href']).path.endswith('/d0/index.html'):link['data-course-page']='d0'
    contact=service.select_one('.home-action')
    contact.name='button'
    contact['type']='button'
    contact['aria-controls']=contact.attrs.pop('href').removeprefix('#')
    contact['aria-haspopup']='dialog'
    for link in journey.select('a.button,a.text-link'):
        link.append(BeautifulSoup(icon('arrow'),'html.parser'))
    body=header()+f'''<main id="main-content" class="home-main course-home home-editorial"><span id="hoc-lieu-hien-co" hidden></span><span id="chuyen-de" hidden></span><section class="hero exam-hero"><div class="hero-copy"><h1 id="home-title">{title}</h1><p class="hero-lead">{lead}</p><div class="hero-actions">{btn('chuyen-de.html','Chuyên đề')}{btn('#hoc-truc-tiep','Học trực tiếp','secondary','book')}</div></div><figure class="course-hero-art">{art}</figure></section>{hero_clock(show_caption=False)}
<section id="recent-reading" class="resume-strip" aria-label="Vị trí đọc gần nhất" hidden></section>
{video}
{scope}
{journey}
{faq}{service}{support}</main>'''+footer()
    from .home_opening import project as project_home_opening
    return project_home_opening(
        document(course_program()['title'], body, data={'catalog': items}),
        course_program(),
        data=opening_data,
        cards=opening_cards,
    )

@lru_cache(maxsize=1)
def course_program():
    return yaml.safe_load(c.DATA.read_text('utf-8'))['program']


def topics(items, *, square_assets=None):
    from zo_course_cover import square_catalog_cover, website_library
    from zo_topic_art import load_registry
    program=course_program()
    strands=program['strands']
    local_keys=program['local_topic_catalog']
    available={p['id']:p for p in items}
    if len(local_keys)!=len(set(local_keys)) or not set(local_keys)<=available.keys() or 'd0' in local_keys:
        raise ValueError('Invalid local topic catalog')
    local_items=[available[key] for key in local_keys]
    longest_title = max((item['title'] for item in local_items), key=len)
    title_reference = f'{longest_title} và vận dụng'
    art_registry = load_registry(c.ROOT)
    library = website_library(c.ROOT)
    if library:
        local_items = [dict(item, coverAlt=library[item['id']]['alt']) for item in local_items]
    covers = {}
    for item in local_items:
        key = item['id']
        source = (c.OUT / c.PAGE).parent / item['cover']
        suffix, data = square_catalog_cover(c.ROOT, key, source, art_registry, library)
        target = c.ASSETS / 'catalog-covers' / (key + suffix)
        if square_assets is not None:
            square_assets[target] = data
        elif not target.is_file() or target.read_bytes() != data:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        covers[key] = c.rel(target.relative_to(c.OUT))
    groups=[]
    filters=[]
    for strand in strands:
        members=[p for p in local_items if p['group']==strand['id']]
        if not members:
            continue
        tone=' shaded' if len(groups)%2 else ''
        heading='strand-'+strand['id'].lower()
        groups.append(f'<section class="topic-strand{tone}" aria-labelledby="{heading}"><h2 id="{heading}">{esc(strand["title"])}</h2><div class="topic-grid">'+''.join(card(p, covers[p['id']], title_reference) for p in members)+'</div></section>')
        filters.append(f'<button type="button" data-strand="{strand["id"]}" aria-pressed="false">{esc(strand["title"])}</button>')
    rows=''.join(groups)
    strand_options=''.join(filters)
    search=f'<label class="catalog-search">{icon("search")}<span class="visually-hidden">Tìm chuyên đề</span><input id="course-search" type="search" placeholder="Tìm chuyên đề…" autocomplete="off"></label>'
    body=header('topics')+f'''<main id="main-content" class="catalog-page"><header class="catalog-heading"><h1>Chuyên đề</h1>
<section id="recent-reading" class="catalog-resume" aria-label="Vị trí đọc gần nhất" hidden></section></header>
<section class="catalog" id="chuyen-de" aria-labelledby="catalog-title"><h2 id="catalog-title" class="visually-hidden">Danh sách chuyên đề</h2>
<div class="catalog-toolbar">{search}<details id="course-strand" class="catalog-strand">
<summary><span>Tất cả các mạch</span>{icon('chevron')}</summary>
<div class="catalog-strand-options" role="group" aria-label="Mạch kiến thức">
<button type="button" data-strand="all" aria-pressed="true">Tất cả các mạch</button>{strand_options}
</div></details></div>
<p id="filter-status" class="visually-hidden" role="status"></p>
<div class="topic-strands">{rows}</div><div id="no-courses" class="empty-state" hidden><h3>Chưa tìm thấy chuyên đề phù hợp</h3><p>Thử một từ ngắn hơn hoặc chọn “Tất cả các mạch”.</p><button id="clear-search" class="button secondary">Xóa bộ lọc</button></div></section>
</main>'''+footer()
    return add_catalog_notes(document('Chuyên đề',body,'topics',data={'catalog':[available['d0'],*local_items]}))

FULL_TEXT_LABEL = 'Toàn văn'

READER_NAV_ICONS = {
    'tong-quan': 'grid',
    **{key: icon_name for key, _, _, icon_name in MODES},
    'on-nen': 'layers',
    'sua-loi': 'search',
    'loi-giai': 'bulb',
    'nhat-ky': 'notebook',
    'nguon': 'folder-open',
    'tai-tai-lieu': 'download',
    'toan-van': 'text-page',
    'bat-dau': 'book',
    'khai-bao-pham-vi': 'pen',
    'khao-sat': 'check',
    'doc-ket-qua': 'repeat',
    'chon-mach': 'arrow',
}

def course_switcher_groups(items):
    strands = {strand['id']: strand['title'] for strand in course_program()['strands']}
    groups = {key: [] for key in ('D0', *strands)}
    for link in re.finditer(r'<a\b[^>]*\bdata-course-page="([a-z0-9_]+)"[^>]*>.*?</a>', items, re.S):
        key = link[1].split('_', 1)[0].upper()
        groups[key].append(re.sub(r'\sdata-course-code="[^"]*"', '', link[0], count=1))

    rows = []
    for key, title in strands.items():
        if groups[key]:
            heading = f'course-switcher-strand-{key.lower()}'
            rows.append(f'<section class="course-switcher-strand" aria-labelledby="{heading}">'
                        f'<h3 id="{heading}">{esc(title)}</h3>{"".join(groups[key])}</section>')
    return ''.join(rows)


def course_switcher_trigger(catalog_url):
    return (f'<a class="course-switcher-trigger" href="{esc(catalog_url)}" '
            f'aria-haspopup="dialog" aria-controls="course-switcher">{icon("course-panel")}<span>Chuyển chuyên đề</span></a>')


def course_switcher(items, catalog_url='chuyen-de.html'):
    return f'''{course_switcher_trigger(catalog_url)}
<dialog class="course-switcher" id="course-switcher" aria-labelledby="course-switcher-title">
<header class="course-switcher-header"><h2 id="course-switcher-title">Chuyển chuyên đề</h2><button type="button" class="icon-button" data-close-course-switcher aria-label="Đóng bảng chuyên đề">{icon('close')}</button></header>
<label class="course-switcher-search">{icon('search')}<input type="search" aria-label="Tìm theo mã hoặc tên chuyên đề" placeholder="Tìm theo mã hoặc tên" autocomplete="off"></label>
<nav class="course-switcher-list" aria-label="Các chuyên đề">{course_switcher_groups(items)}<p class="course-switcher-empty" role="status" hidden>Không tìm thấy chuyên đề.</p></nav>
</dialog>'''

def sidebar_identity(src, title):
    if not src:
        return f'<strong>{esc(title)}</strong>'
    return (f'<div class="nav-course-identity" role="img" tabindex="0" aria-label="{esc(title)}" title="{esc(title)}">'
            f'<img class="nav-course-cover" src="{esc(src)}" alt="" width="160" height="90" '
            'loading="lazy" decoding="async"></div>')


def side_nav(p,items):
    main = [('tong-quan', 'Tổng quan')]
    if p['id'] == 'd0':
        main += [('khai-bao-pham-vi', 'Chọn câu'),
                 ('doc-ket-qua', 'Đối chiếu'), ('chon-mach', 'Chọn mạch')]
    else:
        main += [(key, title) for key, title, _, _ in MODES]

    def links(rows):
        return ''.join(f'<a href="#{key}" data-view="{key}">{icon(READER_NAV_ICONS[key])}<span>{title}</span></a>'
                       for key, title in rows)

    support = ''
    if p['id'] != 'd0':
        support = ('<span class="nav-label">HỖ TRỢ</span>'
                   + links([('on-nen', 'Ôn nền'), ('sua-loi', 'Sửa lỗi'), ('loi-giai', 'Lời giải')])
                   + '<span class="nav-label">GHI CHÉP</span>' + links([('nhat-ky', 'Nhật kí')]))
    reference_links = [('toan-van', FULL_TEXT_LABEL)]
    if p['id'] != 'd0':
        if p['has_pdf']:
            reference_links.append(('tai-tai-lieu', 'Tải PDF'))
        reference_links.append(('nguon', 'Tài liệu'))
    reference_label = '' if p['id'] == 'd0' else '<span class="nav-label">TRA CỨU</span>'
    all_courses=''.join(f'<a href="{x["url"]}" data-course-page="{x["id"]}" {"aria-current=page" if x["id"]==p["id"] else ""}>{esc(x["title"])}</a>' for x in items)
    switcher = '' if p['id'] == 'd0' else course_switcher(all_courses)
    identity = sidebar_identity(p.get('sidebar_cover', p.get('cover')), p['title'])
    return f'<div class="nav-inner"><div class="nav-course">{identity}{switcher}</div><div class="nav-scroll" id="reader-nav-scroll"><nav class="lesson-nav" aria-label="Các phần của {"bài khảo sát" if p["id"]=="d0" else "chuyên đề"}"><span class="nav-label">{"KHẢO SÁT ĐẦU VÀO" if p["id"]=="d0" else "HỌC TẬP"}</span>{links(main)}{support}{reference_label}{links(reference_links)}</nav></div></div>'

def reader(p,items,section_ids=()):
    source=c.OUT/PAGES[p['id']];doc=c.fresh(p['id'])
    if p['id'] == 'd0':
        # The inline example already contains the revised prose. Its migration
        # directives belong to the QMD and must not restore the retired label.
        from bs4 import Comment
        example = doc.select_one('#vi-du-gia-lap')
        for marker in example.find_all(string=lambda node: isinstance(node, Comment)):
            if marker.strip().startswith(('zo-section vi-du-gia-lap ', 'zo-remove-local-link ',
                                          'zo-copy ', '/zo-section')):
                marker.extract()
    content=doc.select_one('.reader-content');before=snapshot_stats(content)
    for node in content.select('[src],[href],[poster],[data]'):
        for attr in ['src','href','poster','data']:
            if node.get(attr):node[attr]=resolved_ref(node[attr],source)
    # Only URL rebasing is allowed inside the published learning content.
    after=snapshot_stats(content)
    assert before==after,p['id']+' content changed'
    css=[]
    for n in doc.select('link[rel=stylesheet]'):
        name=Path(urlsplit(n['href']).path).name
        if name in {'reading-regions.css','production-figures.css','r1-consistency.css','g01-downloads.css','downloads.css'}:
            css.append(resolved_ref(n['href'],source))
    overview='' if 'tong-quan' in section_ids else overview_content(p,content,icon,btn)
    video_loader=''
    if p['id'] in {'r1_g03','r1_g04','r1_g05','r2_g01'} and content.select_one('.zo-learning-video'):
        # These native shells discard raw imports outside learning sections.
        # Restore the existing shared player only for this media-bearing page.
        video_base='../r1_g01/giao_dien/'
        css.append(video_base+'video.css')
        video_loader=f'<script src="{video_base}video.js" defer></script>'
    returnbar=f'<div class="context-return" id="context-return" hidden><button type="button" class="icon-button" id="return-to-task" aria-label="Quay lại">{icon("back")}</button></div>'
    close_label = 'Đóng nội dung khảo sát' if p['id']=='d0' else 'Đóng nội dung chuyên đề'
    body=header('diagnostic' if p['id']=='d0' else 'topics')+f'''<div class="reader-shell"><aside class="reader-sidebar" id="reader-sidebar"><button class="icon-button mobile-nav-close" aria-label="{close_label}">{icon('close')}</button>{side_nav(p,items)}</aside><div class="nav-scrim" hidden></div><main id="main-content" class="reader-main"><header class="lesson-heading"><div class="eyebrow red">{'KHẢO SÁT ĐẦU VÀO' if p['id']=='d0' else 'HÀM SỐ VÀ ĐỒ THỊ' if p['group']=='R1' else 'HÌNH HỌC, VECTƠ VÀ TỌA ĐỘ' if p['group']=='R3' else 'DÃY SỐ, MŨ VÀ LÔGARIT' if p['group']=='R5' else 'HÀM SỐ LƯỢNG GIÁC VÀ PHƯƠNG TRÌNH LƯỢNG GIÁC' if p['group']=='R6' else 'THỐNG KÊ VÀ DỮ LIỆU'}</div><h1>{esc(p['title'])}</h1><p>{esc(p['summary'])}</p></header><div class="reader-tools"><span id="current-view-label">Tổng quan</span><div>{returnbar}<button class="icon-button" id="save-position" aria-label="Lưu chỗ đang đọc" title="Lưu chỗ đang đọc">{icon('bookmark')}</button><button class="icon-button" id="text-size" aria-label="Tăng cỡ chữ" title="Cỡ chữ lớn">A<span class="small-a">A</span></button><button class="icon-button" id="focus-mode" aria-label="Bật chế độ tập trung" aria-pressed="false" title="Chế độ tập trung">{icon('focus')}</button></div></div><div class="reading-layout"><div class="reading-column"><section id="tong-quan" class="course-overview">{overview}</section>{str(content)}</div></div></main></div><div class="mobile-reader-bar"><button id="mobile-contents">{icon('menu')} Nội dung</button><span id="mobile-view">Tổng quan</span><button id="mobile-save" aria-label="Lưu chỗ đang đọc">{icon('bookmark')}</button></div><dialog id="support-gate"><form method="dialog"><button class="icon-button dialog-close" value="cancel" aria-label="Đóng">{icon('close')}</button><span class="eyebrow">GIỮ ĐÚNG LƯỢT TỰ LÀM</span><h2>Em đã kết thúc lượt kiểm tra?</h2><p>Hãy giữ nguyên bài làm ban đầu trước khi xem hỗ trợ. Phần làm sau khi xem không tính vào kết quả tự làm.</p><div class="dialog-actions"><button class="button primary" value="end">Đã kết thúc {icon('arrow')}</button><button class="button secondary" value="cancel">Tiếp tục tự làm</button></div></form></dialog>'''
    body=body.replace(str(content),'<div id="toan-van">'+str(content)+'</div>',1)
    body=body.replace('<dialog id="support-gate">','<dialog id="support-gate" aria-labelledby="support-gate-title">')
    body=body.replace('<h2>Em đã kết thúc lượt kiểm tra?</h2>','<h2 id="support-gate-title">Em đã kết thúc lượt kiểm tra?</h2>')
    data={'course':p,'catalog':items,'modes':[{'id':k,'title':t} for k,t,h,ic in MODES],
          'overviewAliases':overview_aliases(p['id'])}
    if p['id'] == 'd0':
        catalog_url = c.rel(c.HOME/'chuyen-de.html')
        program = course_program()
        active = set(program['local_topic_catalog'])
        groups = [item['group'] for item in items if item['id'] in active]
        if len(groups) != len(active):
            raise ValueError('D0 needs the current local topic catalog')
        data['diagnosticNavigation'] = {
            'catalog': catalog_url + '#chuyen-de',
            'strands': [
                {'title': strand['title'], 'url': catalog_url + '#strand-' + strand['id'].lower(),
                 'count': groups.count(strand['id']), 'anchor': 'mach-' + strand['id'].lower()}
                for strand in program['strands']
            ],
        }
    return document(p['title'],body+footer()+video_loader,'reader',data,css),{'id':p['id'],'math_count':len(before['math']),'ids':len(before['ids']),'images':before['images'],'tables':before['tables'],'content_unchanged':True,'text_sha256':before['text']}

def saved(items):
    body=header('saved')+f'''<main id="main-content" class="utility-main"><h1>Học liệu đã lưu</h1><p class="utility-intro">Chuyên đề và vị trí đọc em đã đánh dấu trên trình duyệt này.</p><div id="saved-list"></div><div id="saved-empty" class="empty-state">{icon('bookmark')}<h2>Chưa có học liệu được lưu</h2><p>Chọn biểu tượng đánh dấu trên chuyên đề hoặc ngay trong bài học.<br>Những chỗ em muốn quay lại sẽ ở đây.</p>{btn('chuyen-de.html#chuyen-de','Chọn chuyên đề')}</div><p class="local-note">Dấu lưu chỉ ở trình duyệt này, chưa đồng bộ giữa các thiết bị.</p></main>'''+footer()
    return document('Học liệu đã lưu',body,'saved',{'catalog':items})

def guide():
    source = (c.ROOT / c.HOME / '_data/cach_hoc.md').read_text('utf-8')
    style = (DESIGN / 'guide-hub.css').read_text('utf-8')
    body = header('guide') + guide_hub(source, GUIDES, icon, btn) + footer()
    return document('Cách học', body, 'guide').replace('</head>', f'<style id="guide-hub-style">{style}</style></head>', 1)

def detailed_guide(g,items):
    if g['key'] == 'tu-kiem-tra':
        source = (c.ROOT / c.HOME / '_data/cach_tu_cham.md').read_text('utf-8')
        return document('Cách tự chấm bài kiểm tra', header('guide')+self_check_article(source, icon)+footer(), 'guidance')
    destination = 'cach-hoc.html#' + g['key']
    body = f'<main id="main-content" class="guidance-main"><a href="{destination}">{esc(g["label"])}</a></main>'
    redirect = f'<meta http-equiv="refresh" content="0; url={destination}">'
    return document(g['label'], header('guide')+body+footer(), 'guidance').replace('</head>', redirect+'</head>', 1)

