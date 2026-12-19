"""Build the local catalog and editorial profiles for Ôn toán 2027 discovery cards."""

from html import escape
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote

from bs4 import BeautifulSoup
import yaml


ROOT = Path(__file__).resolve().parents[1]
COURSE = Path('content/thpt/on_thi_toan_thpt')
LIBRARY = COURSE / 'tot_nghiep_thpt/2027/_quy_trinh/the_kham_pha'
PUBLIC_IMAGES = Path('assets/course_site_2027/discovery-cards')
CARD_ID = re.compile(r'kp-[0-9]{3,}')
TOPIC_ID = re.compile(r'r[1-8]_g[0-9]{2}')
TANGENT_TEXTS = ('lead', 'observe', 'curve_f', 'curve_p', 'conclusion')
STORY_TEXTS = ('lead', 'observe', 'first', 'second', 'conclusion')


def story_texts(story):
    return TANGENT_TEXTS if story['type'] == 'tangent-pair' else STORY_TEXTS


def load_card(root, card_id):
    if not isinstance(card_id, str) or not CARD_ID.fullmatch(card_id):
        raise ValueError(f'Mã Thẻ khám phá không hợp lệ: {card_id}')
    folder = root / LIBRARY / card_id
    with (folder / 'the.yml').open(encoding='utf-8') as file:
        card = yaml.safe_load(file)
    source = card.get('source', {})
    required = ('focus', 'question')
    if not all(isinstance(card.get(key), str) and card[key].strip() for key in required):
        raise ValueError(f'{card_id} thiếu ý toán học hoặc câu hỏi')
    if 'exploration' not in card:
        raise ValueError(f'{card_id}: thiếu bài khám phá đầy đủ')
    story = card['exploration']
    if (not isinstance(story, dict) or story.get('type') not in ('tangent-pair', 'investigation')
            or (story['type'] == 'tangent-pair' and not card.get('image'))
            or any(k in card for k in ('hint', 'solution'))
            or not all(isinstance(story.get(k), str) and story[k].strip() for k in story_texts(story))):
        raise ValueError(f'{card_id}: kiểm tra các phần của bài khám phá')
    if 'preview' in card and (not isinstance(card['preview'], dict) or not card['preview'].get('prompt')
                              or not card['preview'].get('trials')):
        raise ValueError(f'{card_id}: bản ngắn cần chỉ dẫn và các phép thử')
    for panel in (story, card.get('preview', {})):
        if 'trials' not in panel:
            continue
        trials = panel['trials']
        if (not isinstance(trials, dict) or not 2 <= len(trials) <= 4
                or not all(isinstance(s, str) and s.strip() for pair in trials.items() for s in pair)):
            raise ValueError(f'{card_id}: mỗi phép thử cần tên và kết quả')
    topic = card.get('topic', '')
    if not TOPIC_ID.fullmatch(topic) or not source.get('anchor') or not source.get('label'):
        raise ValueError(f'{card_id} thiếu chuyên đề hoặc vị trí trong bài gốc')
    if not str(source.get('problem') or '').strip():
        raise ValueError(f'{card_id} thiếu bài đầy đủ')
    activity = card.get('activity')
    if activity and (activity.get('type') not in ('dice', 'rotation') or not activity.get('instruction')):
        raise ValueError(f'{card_id}: Thiếu hướng dẫn hoặc sai loại tương tác')
    if activity and activity['type'] == 'rotation':
        labels = card.get('exploration', {}).get('trials', {})
        if not labels or not all(re.fullmatch('[−-]?[0-9]+°', label) for label in labels):
            raise ValueError(f'{card_id}: cần các góc quay tính theo độ')
    if card.get('image') and (card.get('full_image') or card.get('short_image')):
        raise ValueError(f'{card_id}: chọn hình dùng chung hoặc hình riêng từng bản')
    if card.get('short_image'):
        resource_file(folder, card['short_image'])
        if not card.get('short_alt') or not 8 <= card.get('short_width_em', 0) <= 24:
            raise ValueError(f'{card_id}: kiểm tra mô tả và cỡ hình bản ngắn')
        if card.get('full_image') and Path(card['short_image']).name == Path(card['full_image']).name:
            raise ValueError(f'{card_id}: tên hai tệp hình phải khác nhau')
    if card.get('image') or card.get('full_image'):
        resource_file(folder, card.get('image') or card['full_image'])
        if not card.get('alt'):
            raise ValueError(f'{card_id} thiếu mô tả hình minh họa')
    if not card.get('image') and not card.get('scenario', '').strip():
        raise ValueError(f'{card_id} thiếu dữ kiện')
    return card


def load_home_cards(root, ids):
    if not isinstance(ids, list) or not ids or len(ids) != len(set(ids)):
        raise ValueError('Thứ tự Thẻ khám phá trên trang giới thiệu phải gồm các mã khác nhau')
    return {card_id: load_card(root, card_id) for card_id in ids}


def resource_file(folder, value):
    path = Path(value)
    if path.is_absolute() or '..' in path.parts or not path.is_relative_to('tai_nguyen'):
        raise ValueError(f'Tài nguyên phải thuộc thư mục hồ sơ: {value}')
    target = (folder / path).resolve()
    if not target.is_relative_to(folder.resolve() / 'tai_nguyen') or not target.is_file():
        raise ValueError(f'Không tìm thấy tài nguyên của hồ sơ: {target}')
    return target


def public_image(card_id, path):
    return PUBLIC_IMAGES / card_id / Path(path).name


def image_sources(root, cards):
    return {
        public_image(card_id, card[field]): resource_file(root / LIBRARY / card_id, card[field])
        for card_id, card in cards.items()
        for field in ('image', 'full_image', 'short_image') if card.get(field)
    }


def topic_source(topic):
    return COURSE / 'hoc_lieu' / topic / 'index.qmd'


def page(title, body, stylesheet, script=None):
    script_tag = f'\n<script src="{script}" defer></script>' if script else ''
    return f'''<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · ZO Math</title>
<link rel="stylesheet" href="{stylesheet}">{script_tag}
</head><body><main>{body}</main></body></html>
'''


def render_original_problems(cards):
    return render_markup({i: card['source'].get('problem') for i, card in cards.items()})


def render_markup(fields):
    """Convert authored Markdown and formulae together, without a web math dependency."""
    blocks = []
    for card_id, statement in fields.items():
        if not isinstance(statement, str) or not statement.strip():
            raise ValueError(f'{card_id}: thiếu phát biểu của vấn đề gốc')
        blocks.append(f'::: {{#{card_id}}}\n\n{statement.strip()}\n\n:::')
    command = [
        sys.executable, '-B', str(ROOT / 'scripts/zo_python.py'), '-B',
        str(ROOT / 'scripts/zo_quarto.py'), 'pandoc',
        '-f', 'markdown-smart-raw_html-raw_tex', '-t', 'html5', '--mathml', '--wrap=none',
    ]
    with TemporaryDirectory() as folder:
        output = Path(folder) / 'problems.html'
        subprocess.run(
            [*command, '-o', str(output)], input='\n\n'.join(blocks), encoding='utf-8',
            cwd=ROOT, check=True,
        )
        document = BeautifulSoup(output.read_text(encoding='utf-8'), 'html.parser')
    containers = {tag['id']: tag for tag in document.select('div[id]')}
    problems = {}
    for card_id in fields:
        fragment = containers.get(card_id)
        if fragment is None or not fragment.find(['p', 'table', 'ol', 'ul']):
            raise ValueError(f'{card_id}: không dựng được phát biểu của vấn đề gốc')
        if fragment.find(['script', 'iframe', 'object', 'style', 'img', 'a']) or any(
                key.startswith('on') for tag in fragment.find_all(True) for key in tag.attrs):
            raise ValueError(f'{card_id}: Nội dung thẻ chỉ chứa văn bản và công thức')
        for table in fragment.find_all('table'):
            table['class'] = ['discovery-data']
            for cell in table.select('thead th'):
                cell['scope'] = 'col'
            for row in table.select('tbody tr'):
                label = row.find(['td', 'th'])
                label.name = 'th'
                label['scope'] = 'row'
        problems[card_id] = fragment.decode_contents().strip()
    return problems


def card_texts(cards):
    fields = {}
    for key, card in cards.items():
        fields[key] = card['source']['problem']
        for name in ('scenario', 'question'):
            value = card.get(name)
            if value:
                fields[f'{key}-{name}'] = value.replace('\n', '  \n')
        story = card['exploration']
        for name in story_texts(story):
            fields[f'{key}-{name}'] = story[name]
        for i, value in enumerate(story.get('trials', {}).values()):
            fields[f'{key}-trial-{i}'] = value
        if 'preview' in card:
            fields[f'{key}-prompt'] = card['preview']['prompt']
            for i, value in enumerate(card['preview']['trials'].values()):
                fields[f'{key}-sample-{i}'] = value
    parts = render_markup(fields)

    def inline(key, name):
        fragment = parts.get(f'{key}-{name}', '')
        if not fragment:
            return ''
        if not fragment.startswith('<p>') or fragment.count('<p>') != 1:
            raise ValueError(f'{key}: {name} phải là một đoạn')
        return fragment[3:-4]

    result = {}
    for key, card in cards.items():
        table = ''
        if card.get('show_table'):
            tables = BeautifulSoup(parts[key], 'html.parser').find_all('table')
            if len(tables) != 1:
                raise ValueError(f'{key}: Bản ngắn cần một bảng dữ kiện trong bài gốc')
            table = str(tables[0])
        result[key] = dict(problem=parts[key])
        result[key].update(table=table, scenario=inline(key, 'scenario'), question=inline(key, 'question'))
        story = card['exploration']
        rendered = {name: parts[f'{key}-{name}'] for name in story_texts(story)}
        if 'trials' in story:
            rendered['trials'] = {label: parts[f'{key}-trial-{i}']
                                  for i, label in enumerate(story['trials'])}
        result[key]['exploration'] = rendered
        if 'preview' in card:
            preview = card['preview']
            diagrams = preview.get('diagrams', {})
            if 'diagrams' in preview and diagrams.keys() != preview['trials'].keys():
                raise ValueError(f'{key}: hình cần khớp từng lựa chọn ở bản ngắn')
            trial_values = {label: sample_figure(**diagrams[label]) + parts[f'{key}-sample-{i}']
                            if diagrams else parts[f'{key}-sample-{i}']
                            for i, label in enumerate(preview['trials'])}
            result[key]['preview'] = trial_panel(f'{key}-short', parts[f'{key}-prompt'], trial_values)
    return result


def sample_figure(kind, values, alt):
    """Render the short experiments at their actual scale, without background labels."""
    red, ink = '#EF5350', '#554F48'
    if kind == 'dice':
        # Each group is one outcome. Preserve die order and the same scale across trials.
        pips = {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8],
                5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]}
        x = 150 - (sum(map(len, values)) * 40 + (len(values) - 1) * 10) / 2
        if x < 0:
            raise ValueError('Quá nhiều mặt xúc xắc trong một hàng')
        body = ''
        for group in values:
            for index, face in enumerate(group):
                color = ink if index else red
                body += f'<rect x="{x+3}" y="7" width="34" height="34" rx="6" stroke="{color}" stroke-width="1.8" fill="white"/>'
                for dot in pips[face]:
                    body += f'<circle cx="{x+11+9*(dot%3)}" cy="{15+9*(dot//3)}" r="2.6" fill="{color}"/>'
                x += 40
            x += 10
        height = 48
    elif kind == 'tenths':
        total, = values
        unit = 26 * total / 220
        height = 44
        body = ''.join(f'<rect x="{20+i*unit:.2f}" y="9" width="{unit-2:.2f}" height="26" rx="2" '
                       f'fill="{red if i == 0 else "#DED6CC"}"/>' for i in range(10))
    elif kind == 'travel':
        # Position in metres along a five-metre course, starting at 0.
        end, = values
        if not 0 <= end <= 5:
            raise ValueError('Vị trí ngoài chặng đường')
        x = 30 + 48 * end
        height = 74
        body = (f'<path d="M30 37H270" stroke="{ink}" stroke-width="1.5"/>'
                + ''.join(f'<path d="M{30+i*48} 32v10" stroke="{ink}"/>' for i in range(6))
                + f'<path d="M30 10H270l-7-5m7 5-7 5" stroke="{ink}" stroke-width="2" fill="none"/>')
        if end < 5:
            body += f'<path d="M270 23H{x}l7-5m-7 5 7 5" fill="none" stroke="{red}" stroke-width="2.5"/>'
        body += (f'<circle cx="{x}" cy="37" r="5" fill="{red}"/>'
                 f'<g text-anchor="middle" fill="{ink}" font-size="15"><text x="30" y="62">0 m</text>'
                 '<text x="270" y="62">5 m</text></g>')
    else:
        raise ValueError(f'Kiểu hình thử chưa có: {kind}')
    return (f'<svg role="img" aria-label="{escape(alt)}" viewBox="0 0 300 {height}" '
            f'style="width:min(100%,18em);display:block;margin:0 auto 6px">{body}</svg>')


def trial_panel(key, prompt, trials):
    """Give each experiment its own controls, including when both views have trials."""
    buttons, outcomes = [], []
    for i, (label, value) in enumerate(trials.items()):
        target = f'{key}-result-{i}'
        buttons.append(f'<button type="button" aria-pressed="{str(i == 0).lower()}" '
                       f'aria-controls="{target}">{escape(label)}</button>')
        hidden = ' hidden' if i else ''
        outcomes.append(f'<div id="{target}"{hidden}>{value}</div>')
    caption = f'<div id="{key}-observe">{prompt}</div>' if prompt else ''
    return (f'{caption}<div class="discovery-trials" role="group" aria-labelledby="{key}-observe">'
            f'{"".join(buttons)}</div><div class="discovery-outcomes" aria-live="polite" '
            f'aria-atomic="true">{"".join(outcomes)}</div>')


def resource_panel(panel_id, title, path, preview=''):
    href = quote(path)
    heading_id = f'{panel_id}-heading'
    return f'''<section class="resources" id="{panel_id}" aria-labelledby="{heading_id}">
<h2 id="{heading_id}">{escape(title)}</h2>{preview}
<p class="resource-links"><a href="{href}">Mở tệp</a> <a href="{href}" download>Tải xuống</a></p>
</section>'''


def profile(card_id, card, topic_title, texts):
    folder = ROOT / LIBRARY / card_id
    source = topic_source(card['topic'])
    anchor = card['source']['anchor']
    href = '/' + quote((Path('docs') / source.with_suffix('.html')).as_posix()) + '#' + quote(anchor)
    question = texts['question']
    image = ''
    tabs = [('van-de-goc', 'Vấn đề gốc')]
    resources = []
    short_image = ''
    if card.get('short_image'):
        short_image = (f'<figure><img src="{quote(card["short_image"])}" alt="{escape(card["short_alt"])}" '
                       f'style="width:min(100%, {card["short_width_em"]}em)"></figure>')
        tabs.append(('hinh-de', 'Hình bản ngắn'))
        resources.append(resource_panel('hinh-de', 'Hình bản ngắn', card['short_image'], short_image))
    illustration = card.get('image') or card.get('full_image')
    if illustration:
        image_href = quote(illustration)
        image = f'<figure><img src="{image_href}" alt="{escape(card["alt"])}"></figure>'
        tabs.append(('hinh-minh-hoa', 'Hình minh họa'))
        resources.append(resource_panel('hinh-minh-hoa', 'Hình minh họa', illustration, image))
    for index, item in enumerate(card.get('resources', []), start=1):
        resource_file(folder, item['path'])
        panel_id = f'tai-nguyen-{index}'
        tabs.append((panel_id, item['title']))
        resources.append(resource_panel(panel_id, item['title'], item['path']))
    tabs.append(('du-lieu-ho-so', 'Dữ liệu hồ sơ'))
    resources.append(resource_panel('du-lieu-ho-so', 'Dữ liệu hồ sơ · YAML', 'the.yml'))
    tabs.append(('thanh-pham', 'Thành phẩm'))
    tab_buttons = '\n'.join(
        f'<button id="tab-{panel_id}" type="button" aria-controls="{panel_id}">{escape(label)}</button>'
        for panel_id, label in tabs
    )
    scenario = f'<p class="scenario">{texts["scenario"]}</p>' if texts['scenario'] else ''
    story = texts['exploration']
    url = f'/docs/{LIBRARY.parents[1].as_posix()}/index.html#{card_id}'
    trials = ''.join(f'<p><strong>{escape(label)}</strong></p>{result}'
                     for label, result in story.get('trials', {}).items())
    steps = ''.join(story[name] for name in story_texts(card['exploration'])[2:4])
    full_image = ''
    if card.get('full_image'):
        full_image, image = image, ''
    action = 'Mở bài khám phá tương tác' if 'curve_f' in story else 'Mở bài khám phá trên trang giới thiệu'
    answer = (f'{story["lead"]}<p><a href="{url}">{action} →</a></p>'
              f'{story["observe"]}{full_image}{trials}{steps}{story["conclusion"]}')
    lesson = href.split('#')[0] + '#' + quote(card.get('reading', anchor))
    topic_code = card['topic'].replace('_', '-').upper()
    focus = re.sub(r'^\[(.+)\]\{#[^}]+\}$', r'\1', card['focus'])
    presentation = (
        'Trích từ bài gốc' if card['source'].get('presentation') == 'excerpt'
        else 'Phát biểu từ bài gốc'
    )
    return page(f'{card_id.upper()} · {focus}', f'''
<nav><a href="../index.html">← Danh mục Thẻ khám phá</a><span>{card_id.upper()}</span></nav>
<header class="profile-head"><p class="series">{topic_code}</p><h1>{escape(topic_title)}</h1></header>
<div class="profile-tabs" role="tablist" aria-label="Các phần của hồ sơ" hidden>{tab_buttons}</div>
<section class="provenance" id="van-de-goc" aria-labelledby="original-heading">
<h2 id="original-heading">Vấn đề gốc</h2>
<p class="source-method">{presentation}</p>
<div class="original-problem">{texts['problem']}</div>
<dl><div><dt>Vị trí trong chuyên đề</dt><dd><a href="{href}">{escape(card['source']['label'])} →</a></dd></div></dl>
<p class="source-path"><code>{escape(source.as_posix())}#{escape(anchor)}</code></p></section>
{''.join(resources)}
<section class="finished-card" id="thanh-pham" aria-labelledby="finished-heading">
<h2 id="finished-heading">Thành phẩm · Thẻ khám phá</h2>
<article class="study-card">
<div class="study-problem">{short_image}{image}{scenario}{texts['table']}{texts.get('preview', '')}<p class="question">{question}</p></div>
<div class="study-answer">{answer}
<a href="{lesson}">Vào bài học →</a></div>
</article>
</section>
''', '../ho-so.css', '../ho-so.js')


def catalog_page(cards, config, titles, on_home, texts):
    groups = {strand['id']: [] for strand in config['program']['strands']}
    topic_groups = {topic['id']: topic['id'].split('_')[0].upper() for topic in config['packages']}
    for card_id, card in cards.items():
        groups[topic_groups[card['topic']]].append((card_id, card))
    sections = []
    jumps = []
    for strand in config['program']['strands']:
        key = strand['id']
        entries = groups[key]
        if not entries:
            continue
        title = escape(strand['title'])
        jumps.append(f'<a href="#{key}">{title}</a>')
        cards_html = []
        for card_id, card in entries:
            topic = card['topic']
            cards_html.append(f'''<li><a class="catalog-tile" href="{card_id}/index.html">
<span class="card-id">{card_id.upper()}</span><strong>{texts[card_id]['question']}</strong>
<span class="card-topic">{escape(titles[topic])}</span></a></li>''')
        sections.append(f'''<section class="strand" id="{key}"><h2>{title}</h2>
<ul class="catalog-grid">{''.join(cards_html)}</ul></section>''')
    return page('Danh mục Thẻ khám phá', f'''
<header class="catalog-head"><p class="series">ZO Math · Ôn toán 2027</p>
<h1>Thẻ khám phá</h1>
<p>{len(cards)} hồ sơ · {len(on_home)} thẻ đang dùng ở trang giới thiệu</p></header>
<nav class="strand-jumps" aria-label="Các mạch kiến thức">{''.join(jumps)}</nav>
{''.join(sections)}
''', 'ho-so.css')


def write_page(path, html):
    if not path.is_file() or path.read_text(encoding='utf-8') != html:
        path.write_text(html, encoding='utf-8', newline='\n')


def build_profiles():
    from zo_course_site_sources.context import DATA, HOME

    library = ROOT / LIBRARY
    config = yaml.safe_load(DATA.read_text(encoding='utf-8'))
    opening = yaml.safe_load((ROOT / HOME / '_data/trang_gioi_thieu.yml').read_text(encoding='utf-8'))
    on_home = load_home_cards(ROOT, opening['discovery_cards'])
    card_ids = sorted(path.parent.name for path in library.glob('*/the.yml'))
    cards = {card_id: load_card(ROOT, card_id) for card_id in card_ids}
    problems = card_texts(cards)
    titles = {}
    checked_documents = {}
    pages = {}
    for card_id, card in cards.items():
        topic = card['topic']
        source = topic_source(topic)
        if topic not in checked_documents:
            qmd = (ROOT / source).read_text(encoding='utf-8')
            metadata = yaml.safe_load(qmd.split('---', 2)[1])
            titles[topic] = metadata['title']
            html = (ROOT / 'docs' / source.with_suffix('.html')).read_text(encoding='utf-8')
            checked_documents[topic] = BeautifulSoup(html, 'html.parser')
        if not checked_documents[topic].find(id=card['source']['anchor']):
            raise ValueError(f'{card_id}: Mất vị trí trong chuyên đề {topic}: {card["source"]["anchor"]}')
        if card.get('reading') and not checked_documents[topic].find(id=card['reading']):
            raise ValueError(f'{card_id}: Không có điểm đọc tiếp {card["reading"]}')
        pages[library / card_id / 'index.html'] = profile(card_id, card, titles[topic], problems[card_id])
    pages[library / 'index.html'] = catalog_page(cards, config, titles, on_home, problems)
    for path, html in pages.items():
        write_page(path, html)
    return len(cards)


if __name__ == '__main__':
    print(f'Đã dựng danh mục và {build_profiles()} hồ sơ Thẻ khám phá.')
