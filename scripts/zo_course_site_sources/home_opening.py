"""Project the approved opening and study cards onto the course Home only."""

import json
import re
from html import escape
from pathlib import Path

from bs4 import BeautifulSoup
import yaml

from zo_discovery_cards import LIBRARY, card_texts, image_sources, load_home_cards, public_image, trial_panel
from zo_home_qmd import read_support_copy
from . import context as course


PAGE = course.PAGES['home']
HOME_SOURCE = course.ROOT / PAGE.with_suffix('.qmd')
DATA = course.ROOT / course.HOME / '_data/trang_gioi_thieu.yml'
IMAGES = course.HOME / 'assets/illustrations/home-opening'
SUPPORT_LOGO = course.HEADER_LOGO.parent.parent.parent / 'trang-tren-do/avatar_bo.svg'


def settings():
    return yaml.safe_load(DATA.read_text('utf-8'))


def asset_sources(data, cards):
    opening = IMAGES / data['opening_image']
    return {opening: course.ROOT / opening, **image_sources(course.ROOT, cards)}


def opening_examples(program, cards, catalog):
    titles = {topic['id']: topic['title'] for topic in catalog}
    slides = []
    texts = card_texts(cards)
    for card_id, item in cards.items():
        key = item['topic']
        if key not in program['local_topic_catalog']:
            raise ValueError(f'Thẻ khám phá {card_id} trỏ tới chuyên đề ngoài khóa hiện hành')
        slide = dict(id=card_id, title=titles[key],
                     href=course.rel(course.PAGES[key], PAGE) + '#' + item.get('reading', item['source']['anchor']),
                     **texts[card_id])
        if item.get('image') or item.get('full_image'):
            image = item.get('image') or item['full_image']
            slide.update(src=course.rel(public_image(card_id, image), PAGE), alt=item['alt'])
            if item.get('full_image'):
                slide['fullOnly'] = True
            if 'image_width_em' in item:
                width = float(item['image_width_em'])
                if not 8 <= width <= 24:
                    raise ValueError(f'{card_id}: kiểm tra chiều rộng hình trong thẻ')
                slide['imageWidth'] = width
        if item.get('activity'):
            slide['activity'] = item['activity']
        slides.append(slide)
    return slides


def tangent_lab(slide, story):
    key = slide['id']
    return f'''<figure class="tangent-lab">
<figcaption id="{key}-observe">{story['observe']}</figcaption>
<div class="tangent-plot">
<img src="{escape(slide['src'])}" alt="{escape(slide['alt'])}" width="358" height="246">
<span class="tangent-point" aria-hidden="true"></span>
<span class="tangent-point" aria-hidden="true"></span>
</div>
<div class="tangent-control">
<div class="tangent-values" aria-hidden="true">
<span><var>x</var> = <span>1</span></span>
<span><var>f(x)</var> = <span>2</span></span>
<span><var>p(x)</var> = <span>−1</span></span>
</div>
<input type="range" min="0.4" max="1.6" step="0.1" value="1"
 aria-label="Hoành độ chung của hai điểm" aria-describedby="{key}-observe">
</div>
</figure>'''


def observation_lab(slide, story):
    key = slide['id']
    visual = slide['table']
    if 'src' in slide:
        scale = f' style="max-width:{slide["imageWidth"]}em"' if 'imageWidth' in slide else ''
        visual += f'<img src="{escape(slide["src"])}" alt="{escape(slide["alt"])}" loading="lazy"{scale}>'
    if slide.get('activity', {}).get('type') == 'rotation':
        description = escape(slide['activity']['instruction'])
        visual += f'''<svg class="discovery-rotation" viewBox="0 0 200 186" role="img" aria-label="{description}">
<circle cx="100" cy="93" r="76" fill="none" stroke="#B7ACA2" stroke-width="1.5"/>
<path d="M100 93h90m-6-4 6 4-6 4" fill="none" stroke="#625950" stroke-width="2"/>
<g fill="#EF5350"><path d="M100 93h89m-7-5 7 5-7 5" fill="none" stroke="#EF5350" stroke-width="2.6"/>
<circle cx="176" cy="93" r="3.4"/></g><circle cx="100" cy="93" r="2.5" fill="#625950"/>
</svg>'''
    elif slide.get('activity'):
        visual += '<div class="home-card-activity"></div>'
    if 'trials' in story:
        visual += trial_panel(key, '', story['trials'])
    return f'''<figure class="discovery-lab">
<figcaption id="{key}-observe">{story['observe']}</figcaption>
{visual}
</figure>'''


def investigation(slide, story):
    """Keep a single reading order and frame, regardless of the type of experiment."""
    from .build import btn, icon

    key = slide['id']
    if 'curve_f' in story:
        lab = tangent_lab(slide, story)
        first, second = story['curve_f'], story['curve_p']
    else:
        lab = observation_lab(slide, story)
        first, second = story['first'], story['second']
    return f'''<article class="home-solution-sheet discovery-story" id="{key}" hidden
    aria-labelledby="{key}-question" tabindex="0">
<div class="discovery-intro">
<h3 id="{key}-question">{slide['question']}</h3>
{story['lead']}
</div>
<div class="discovery-comparison">
{lab}
<div class="discovery-reasoning">
<div>{first}</div>
<div>{second}</div>
</div>
</div>
<footer class="discovery-conclusion">
{icon('bulb')}{story['conclusion']}
{btn(slide['href'], 'Vào bài học')}
</footer>
</article>'''


def strand_rows(program, catalog, previews):
    from .build import icon

    available = {topic['id']: topic for topic in catalog}
    groups = {strand['id']: [] for strand in program['strands']}
    if set(previews) != set(program['local_topic_catalog']):
        raise ValueError('Chú thích trên trang giới thiệu phải khớp danh mục chuyên đề')
    for key in program['local_topic_catalog']:
        topic = available[key]
        href = escape(course.rel(course.PAGES[key], PAGE))
        title = escape(topic['title'])
        note_id = f'home-topic-note-{key}'
        groups[topic['group']].append(f'''<li class="home-topic">
<a href="{href}" aria-describedby="{note_id}">{title}</a>
<button type="button" class="home-topic-info icon-button" aria-label="Xem nội dung học: {title}"
        aria-expanded="false" aria-controls="{note_id}" hidden>{icon('help')}</button>
<p class="home-topic-note" id="{note_id}" role="tooltip" hidden>{escape(previews[key])}</p>
</li>''')

    rows = []
    for strand in program['strands']:
        key = strand['id']
        heading = escape(strand['title'])
        rows.append(f'''<li class="home-strand">
<details name="home-knowledge-strands">
<summary>{icon('chevron')}<span>{heading}</span></summary>
<ul class="home-strand-topics">{''.join(groups[key])}</ul>
</details>
<a class="home-strand-jump icon-button" href="chuyen-de.html#strand-{key.lower()}"
   aria-label="Xem mạch {heading} trên trang Chuyên đề" title="Xem trên trang Chuyên đề">{icon('arrow')}</a>
</li>''')
    return ''.join(rows)


def style_home_support(doc, guide_label):
    support = doc.select_one('#ung-ho.course-support')
    if support is None:
        raise ValueError('Không tìm thấy thẻ bảo trợ ở cuối trang giới thiệu')

    brand = support.select_one('.support-brand')
    logo = BeautifulSoup(SUPPORT_LOGO.read_text('utf-8'), 'html.parser').svg
    logo['aria-label'] = 'ZO Math'
    brand.clear()
    brand.append(logo)
    visual = support.select_one('.home-support-visual')
    if visual is None:
        content = support.select_one('.support-content')
        details = content.select_one('.r1-support-details')
        guide = content.select_one('.r1-support-link')
        qr = details.select_one('.r1-support-qr')
        content.insert(0, brand.extract())
        visual = doc.new_tag('div', attrs={'class': 'home-support-visual'})
        visual.append(qr.extract())
        support.append(visual)
        support.append(details.extract())
        support.append(guide.extract())

    support.select_one('.r1-support-link a').string = guide_label
    old_icon = visual.select_one('.home-support-tea')
    if old_icon is not None:
        old_icon.decompose()
    artwork = doc.new_tag('span', attrs={'class': 'home-support-tea', 'aria-hidden': 'true'})
    artwork.append(BeautifulSoup(course.TEA_ICON.read_text('utf-8'), 'html.parser').svg)
    visual.insert(0, artwork)


def project(html, program, *, data, cards):
    from .build import btn, icon
    from .course_materials import ENTRY

    doc = BeautifulSoup(html, 'html.parser')
    old = doc.select_one('.home-opening, .exam-hero')
    clock = doc.select_one('#exam-hero-clock')
    recent = doc.select_one('#recent-reading')
    if not all((old, clock, recent)):
        raise ValueError('Không tìm thấy đầu trang, đồng hồ hoặc chỗ đọc tiếp của trang giới thiệu')
    course_name = program['title']
    course_title, year = course_name.rsplit(' ', 1)
    qmd = HOME_SOURCE.read_text('utf-8')
    lead = re.search(r'^\[([^\n]*)\]\{\.home-lead \.home-paragraph\}$', qmd, re.M)
    parts = lead[1].split('**') if lead else []
    if len(parts) != 3:
        raise ValueError('Trang giới thiệu cần câu mở đầu với một cụm in đậm')
    before, emphasis, after = map(escape, parts)

    catalog = json.loads(doc.select_one('#page-data').string)['catalog']
    slides = opening_examples(program, cards, catalog)
    stories = []
    for slide in slides:
        stories.append(investigation(slide, slide.pop('exploration')))
        slide.pop('problem')
        if slide.pop('fullOnly', False):
            for field in ('src', 'alt', 'imageWidth'):
                slide.pop(field, None)
        card = cards[slide['id']]
        if card.get('short_image'):
            slide.update(src=course.rel(public_image(slide['id'], card['short_image']), PAGE),
                         alt=card['short_alt'], imageWidth=card['short_width_em'])
    choices = []
    for index in range(len(slides)):
        current = ' aria-current="true"' if index == 0 else ' tabindex="-1"'
        choices.append(f'<button type="button" data-example-index="{index}"{current}>{index + 1}</button>')

    def number_picker(panel_id, noun):
        return f'''<button type="button" class="home-example-picker" aria-label="Chọn số {noun}" aria-expanded="false" aria-controls="{panel_id}">
<span aria-hidden="true">1 / {len(slides)}</span>{icon('chevron')}</button>
<div class="home-example-numbers" id="{panel_id}" role="group" aria-label="Số {noun}" hidden>{''.join(choices)}</div>'''

    first = slides[0]
    first_image = ''
    if 'src' in first:
        width = f' style="max-width:{first["imageWidth"]}em"' if first.get('imageWidth') else ''
        first_image = f'<img src="{escape(first["src"])}" alt="{escape(first["alt"])}" decoding="async"{width}>'
    figure_hidden = '' if first_image else ' hidden'
    scenario_hidden = '' if first['scenario'] else ' hidden'
    examples_json = json.dumps(slides, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    strands = strand_rows(program, catalog, data['topic_previews'])
    release_pages = set(yaml.safe_load((course.ROOT / 'publish_public.yml').read_text('utf-8'))['course_release_pages'])
    opened = sum(course.PAGES[key].as_posix() in release_pages for key in program['local_topic_catalog'])
    d0 = course.rel(course.PAGES['d0'], PAGE)
    practice = course.rel(ENTRY, PAGE)
    paths = (
        (d0, 'Khảo sát đầu vào',
         'Chưa biết nên ôn gì trước? Làm vài câu trong phần đã học để tìm chỗ còn vướng.'),
        (practice, course.PRACTICE_TITLE,
         'Luyện bài kết hợp nhiều chuyên đề, thi thử và chữa đề. Đang chờ phát hành.'),
    )
    entries = ''.join(
        f'<li><a class="home-study-entry" href="{escape(href)}">'
        f'<span class="home-study-copy"><strong>{escape(label)}</strong>'
        f'<span>{escape(description)}</span></span>{icon("arrow")}</a></li>'
        for href, label, description in paths
    )
    opening_image = escape(course.rel(IMAGES / data['opening_image'], PAGE))
    opening = BeautifulSoup(f'''<div class="home-opening">
<div class="home-opening-grid"><div class="home-opening-left">
<section class="home-opening-copy" aria-labelledby="home-title">
<div class="home-opening-intro">
<h1 id="home-title">{escape(course_title)}&nbsp;<span>{escape(year)}</span></h1>
<p class="home-opening-lead" id="dành-cho-ai">{before}<strong>{emphasis}</strong>{after}</p></div>
<div data-opening-video></div>
</section><span data-home-clock></span></div>
<section class="home-example" aria-label="Thẻ khám phá">
<article class="home-example-slide">
<div class="home-example-problem"><div class="home-example-material">
<figure{figure_hidden}>{first_image}</figure>
<p class="home-example-scenario"{scenario_hidden}>{first['scenario']}</p>
<div class="home-example-table" {'' if first['table'] else 'hidden'}>{first['table']}</div>
<div class="home-example-preview"{'' if first.get('preview') else ' hidden'}>{first.get('preview', '')}</div>
</div></div>
<div class="home-example-question"><h2>{first['question']}</h2></div>
<div class="home-example-actions">
<button class="button" type="button" aria-haspopup="dialog" aria-controls="home-solution-dialog" hidden>Xem đầy đủ</button>
{btn(first['href'], 'Vào bài học', extra='data-course-page')}</div></article>
<div class="home-example-controls" hidden>
<button class="icon-button" type="button" data-step="-1" aria-label="Bài trước">{icon('back')}</button>
{number_picker('home-example-numbers', 'bài')}
<button class="icon-button" type="button" data-step="1" aria-label="Bài tiếp theo">{icon('arrow')}</button>
<span id="home-example-status" class="visually-hidden" role="status"></span>
</div><script type="application/json" id="home-example-data">{examples_json}</script></section>
<span data-home-resume></span>
<nav class="home-study-choices" aria-labelledby="home-study-title">
<h2 id="home-study-title">Khảo sát và luyện tổng hợp</h2>
<ol>{entries}</ol></nav></div>
<nav class="home-opening-strands" aria-labelledby="home-strands-summary"><div><h2 id="home-strands-summary">{len(program['strands'])} mạch kiến thức</h2>
<a href="chuyen-de.html">Danh mục {len(program['local_topic_catalog'])} chuyên đề · {opened} mở đợt đầu →</a></div>
<ul class="home-strand-list">{strands}</ul></nav></div>''', 'html.parser').div
    opening.select_one('[data-home-resume]').replace_with(recent.extract())
    opening.select_one('[data-home-clock]').replace_with(clock.extract())
    # Reuse the player; the embedded YouTube response determines playback.
    media = doc.select_one('.home-video-media').extract()
    media['class'] = ['home-video-media', 'home-opening-art']
    media['id'] = 'gioi-thieu-khoa'
    host = media.select_one('.home-youtube')
    host['id'] = 'home-purpose'
    launch = host.select_one('button')
    launch['title'] = launch['aria-label']
    launch.select_one('img').attrs.update(src=opening_image, width='960', height='540',
                                          alt=data['opening_image_alt'])
    opening.select_one('[data-opening-video]').replace_with(media)
    old.replace_with(opening)
    notice = doc.select_one('.home-service-notice')
    if notice.name != 'dialog':
        notice.name = 'dialog'
        notice['aria-labelledby'] = 'home-service-notice-title'
        notice['aria-describedby'] = 'home-service-notice-text'
        notice.select_one('p')['id'] = 'home-service-notice-text'
        notice.append(BeautifulSoup('<form method="dialog"><button class="button secondary" autofocus>Đóng</button></form>', 'html.parser').form)

    style_home_support(doc, read_support_copy(qmd)[2])
    brand = escape(doc.select_one('.site-header .brand img')['src'])
    reader = BeautifulSoup(f'''<dialog class="home-solution-dialog has-story" id="home-solution-dialog"
  aria-labelledby="home-solution-title">
<header class="home-solution-masthead">
<div>
<img class="home-solution-brand" src="{brand}" alt="ZO Math" width="104" height="28">
<h2 id="home-solution-title"></h2>
</div>
<nav class="discovery-nav" aria-label="Chuyển thẻ khám phá"{' hidden' if len(slides) < 2 else ''}>
<button class="icon-button" type="button" data-step="-1" aria-label="Thẻ trước" title="Thẻ trước">{icon('back')}</button>
{number_picker('discovery-numbers', 'thẻ')}
<span class="visually-hidden" role="status"></span>
<button class="icon-button" type="button" data-step="1" aria-label="Thẻ tiếp theo" title="Thẻ tiếp theo">{icon('arrow')}</button>
</nav>
<form method="dialog"><button class="icon-button" aria-label="Đóng bài toán" autofocus>{icon('close')}</button></form>
</header>
{''.join(stories)}
<dialog class="discovery-zoom" aria-labelledby="discovery-zoom-title">
<header>
<h2 id="discovery-zoom-title">Hình minh họa</h2>
<button type="button" class="icon-button" aria-label="Thu nhỏ" data-zoom="-1">
<svg viewBox="0 0 24 24" class="icon" aria-hidden="true"><path d="M5 12h14"/></svg></button>
<button type="button" class="icon-button" aria-label="Phóng to thêm" data-zoom="1">
<svg viewBox="0 0 24 24" class="icon" aria-hidden="true"><path d="M5 12h14M12 5v14"/></svg></button>
<form method="dialog"><button class="icon-button" aria-label="Đóng hình" autofocus>{icon('close')}</button></form>
</header>
<div class="discovery-zoom-stage" tabindex="0" role="region" aria-label="Hình phóng to"></div>
</dialog>
</dialog>''', 'html.parser').dialog
    old_reader = doc.find(id='home-solution-dialog')
    if old_reader is not None:
        old_reader.decompose()
    script = doc.find(id='script-home-opening')
    if script is not None:
        script.insert_before(reader)
    else:
        doc.body.append(reader)
    # Keep the old strand overview reachable by its deep links only.
    scope = doc.find(id='tám-mạch')
    if scope is not None:
        scope['hidden'] = ''
        scope['data-home-detail'] = ''
    doc.title.string = course_name + ' · ZO Math'
    doc.body['data-home-opening'] = 'true'
    for filename, tagname, target in (
        ('home-opening.css', 'style', doc.head), ('home-opening.js', 'script', doc.body),
    ):
        node = doc.find(id=tagname + '-home-opening')
        if node is None:
            node = doc.new_tag(tagname, id=tagname + '-home-opening')
            target.append(node)
        node.string = (course.DESIGN / filename).read_text('utf-8')
    if ' '.join(doc.select_one('#home-title').text.split()) != course_name:
        raise ValueError('Tên khóa ở đầu trang không khớp tên chương trình')
    return str(doc)


def rebuild(site, report):
    """Update the Home shell and its own resources without revalidating unrelated QMD."""
    from zo_course_site_sections import build_lock, digest, publish_changes
    from .build import course_program

    path = course.OUT / PAGE
    protection = course.ROOT / course.HOME / '_quy_trinh/ban_dang_duyet.json'
    report = (site.ROOT / report).resolve()
    if not report.is_relative_to(site.ROOT / '_audit'):
        raise ValueError('Home layout reports belong under _audit')

    def encode(data):
        return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    with build_lock(site.ROOT / '.quarto/course-site-sections.lock'):
        before = path.read_bytes()
        old_record = site.CURRENT.read_bytes()
        record = json.loads(old_record)
        if b'data-zo-course-site=' not in before or record['outputs'].get(PAGE.as_posix()) != digest(before):
            raise ValueError('Trang giới thiệu hiện hành không khớp biên nhận đầu ra')
        data = settings()
        cards = load_home_cards(course.ROOT, data['discovery_cards'])
        # The partial renderer applies the module and its two inline assets in
        # full. It does not render the rest of the QMD or any other course page.
        interface = [Path(__file__), course.DESIGN / 'home-opening.css',
                     course.DESIGN / 'home-opening.js', SUPPORT_LOGO]
        initial = {file: site.sha(file) for file in interface}
        after = course.finish(project(before.decode('utf-8'), course_program(), data=data, cards=cards), PAGE).encode()
        for file, checksum in initial.items():
            if site.sha(file) != checksum:
                raise ValueError(f'Home interface changed during projection: {file}')
            name = file.relative_to(site.ROOT).as_posix()
            page_inputs = record.get('page_inputs', {}).get(PAGE.as_posix(), {})
            if name in page_inputs:
                page_inputs[name] = checksum
                record['inputs'][name] = checksum
        changes = {path: (before, after)}
        images = asset_sources(data, cards)
        for resource, source in images.items():
            target = course.OUT / resource
            target.parent.mkdir(parents=True, exist_ok=True)
            changes[target] = target.read_bytes() if target.exists() else None, source.read_bytes()
        record['outputs'][PAGE.as_posix()] = digest(after)
        inputs = [DATA, HOME_SOURCE, *interface, site.ROOT / 'scripts/zo_discovery_cards.py',
                  course.TEA_ICON,
                  *(site.ROOT / LIBRARY / card_id / 'the.yml' for card_id in cards), *images.values()]
        record['home_opening'] = {file.relative_to(site.ROOT).as_posix(): site.sha(file) for file in inputs}
        changes[site.CURRENT] = old_record, encode(record)
        prior = protection.read_bytes()
        manifest = json.loads(prior)
        entries = {entry['path']: entry for entry in manifest['files']}
        for file, (_, payload) in changes.items():
            name = file.relative_to(site.ROOT).as_posix()
            entries[name] = {'path': name, 'sha256': digest(payload)}
        for file in inputs:
            name = file.relative_to(site.ROOT).as_posix()
            entries[name] = {'path': name, 'sha256': site.sha(file)}
        manifest['files'] = [entries[name] for name in sorted(entries, key=Path)]
        changes[protection] = prior, encode(manifest)
        publish_changes(changes)
    result = {'page': PAGE.as_posix(), 'images': len(images), 'sha256': digest(after)}
    site.save(report, result)
    return result
