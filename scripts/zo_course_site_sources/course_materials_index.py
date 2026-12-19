"""Three study paths and the stable entry point for course materials."""
from html import escape
import json

import yaml

from . import context as c
from .build import btn, icon
from .course_materials import DIRECTORY, ENTRY, PARTS, RESERVE, SHORT_CORRECTION_ROUTES, shell

COPY = c.HOME / '_data/luyen_de_va_on_cuoi.yml'
TIMER = 'phan-tich-thoi-gian'
REPAIR = 'chua-theo-loi'


def material_map(items, pending):
    model = yaml.safe_load((c.ROOT / COPY).read_text('utf-8'))
    cards = model['cards']
    branches = model['branches']
    assigned = {TIMER: 'thi-thu', REPAIR: 'luyen-tong-hop'}
    for branch, info in branches.items():
        for group in info['groups'].values():
            for key in group['items']:
                if key in assigned:
                    raise ValueError(f'Học liệu có nhiều vị trí: {key}')
                assigned[key] = branch
    if len(items) != len(cards) or {i['id'] for i in items} != cards.keys() or assigned.keys() != cards.keys():
        raise ValueError('Danh mục, nội dung thẻ và ba nhánh chưa khớp')
    guides = {item['id'] for item in items if item.get('kind') == 'guide'}
    for key, branch in assigned.items():
        path = DIRECTORY / key
        parts = {part for part in PARTS if (c.ROOT / path / f'{part}.qmd').is_file()}
        for part in parts:
            page = path / f'{part}.html'
            if page not in pending and not (c.OUT / page).is_file():
                raise ValueError(f'Thiếu trang {page}')
        required = {'index', cards[key].get('part', 'index')}
        if key not in guides:
            required.add('loi-giai')
        if cards[key].get('review_errors'):
            required.update({'chua-bai', 'sau-chua', 'kiem-lai'})
        if key in SHORT_CORRECTION_ROUTES:
            required.update({'chua-bai', 'sau-chua'})
        if not required <= parts:
            raise ValueError(f'Thiếu điểm vào cho {key}')
        cards[key].update(branch=branch, parts=parts)
    return model


def shortcut(url, card, *, key=None):
    anchor = f' id="{key}"' if key else ''
    description = card['description'] if key else card['summary']
    return f'''<a class="exam-shortcut" href="{url}"{anchor} title="{escape(card['hint'])}">
<span><strong>{escape(card['title'])}</strong><small>{escape(description)}</small></span>
{icon('arrow')}</a>'''


def row(key, card):
    title = card['title']
    parts = card['parts']
    paper = key.startswith('de-')
    hint = card.get('hint', f'{title} gồm ba phần. Chuẩn bị giấy nháp và dành trọn 90 phút.')
    actions = []

    def action(part, label, tip):
        actions.append(f'<a class="exam-link secondary" href="{key}/{part}.html" '
                       f'aria-label="{escape(label + " · " + title)}" title="{escape(tip)}">{label}</a>')

    if key == RESERVE:
        action('chua-bai', 'Sửa lỗi được giao', 'Dựa vào nhận xét của người chữa để tìm và làm câu được giao.')
    elif 'loi-giai' in parts:
        action('loi-giai', 'Đối chiếu', f'So bài làm với lời giải của “{title}” sau khi tự làm xong.')
        if 'sau-chua' in parts:
            repair = 'Sửa lỗi và làm lại' if key in SHORT_CORRECTION_ROUTES else 'Sửa lỗi'
            action('chua-bai', repair, 'Tìm dòng giống lỗi của em để xem phần cần ôn và câu cần làm lại.')
        if 'kiem-lai' in parts:
            action('sau-chua', 'Câu mới', 'Làm ngay câu ứng với lỗi vừa sửa rồi xem lời giải của câu đó.')
            action('kiem-lai', 'Kiểm lại', 'Sau khoảng một tuần, làm câu cùng số để xem em còn mắc lỗi cũ không.')
    duration = f'<span class="exam-meta">{escape(card["duration"])}</span>' if card.get('duration') else ''
    description = f'<p>{escape(card["description"])}</p>' if card.get('description') else ''
    label = 'Làm đề' if paper else 'Làm bài'
    return f'''<article class="exam-item" id="{key}" tabindex="-1">
<div class="exam-topic"><h3><span title="{escape(hint)}">{escape(title)}</span>{duration}</h3>{description}</div>
<a class="exam-link primary" href="{key}/index.html" title="{escape(hint)}"
 aria-label="{escape(label + ' · ' + title)}">{label}</a>
<div class="exam-actions" role="group" aria-label="{escape(title)}">{''.join(actions)}</div></article>'''


def branch_body(branch, info, cards):
    groups = info['groups']
    body = ''
    if branch == 'luyen-tong-hop':
        links = ''.join(f'<a href="#{key}" title="{escape(group["hint"])}">{escape(group["title"])}</a>'
                        for key, group in groups.items())
        body = f'<nav class="exam-jumps" aria-label="Tìm bài luyện">{links}</nav>'
    elif branch == 'thi-thu':
        timer = btn(f'{TIMER}/index.html', 'Ghi thời gian từng phần', 'secondary',
                    extra=f'id="{TIMER}" title="{escape(cards[TIMER]["hint"])}"')
        body = f'''<div class="exam-lead"><p>Chọn một đề chưa xem và làm trong 90 phút.
Sau khi sửa lỗi, làm câu mới rồi kiểm lại sau một tuần.</p>{timer}</div>'''
    if branch == 'on-truoc-ngay-thi':
        choices = ''.join(shortcut(f'{item}/index.html', cards[item], key=item)
                          for item in groups['on-cuoi']['items'])
        body = f'<nav class="exam-list" id="on-cuoi" aria-label="Việc cần làm">{choices}</nav>'
    else:
        for key, group in groups.items():
            if group.get('title'):
                body += f'<h2 id="{key}"><span title="{escape(group["hint"])}">{escape(group["title"])}</span></h2>'
            anchor = '' if group.get('title') else f' id="{key}"'
            rows = ''.join(row(item, cards[item]) for item in group['items'])
            body += f'<div class="exam-list"{anchor}>{rows}</div>'
    if branch == 'luyen-tong-hop':
        guide = cards[REPAIR]
        body += btn(f'{REPAIR}/{guide["part"]}.html', guide['title'], 'secondary',
                    extra=f'id="{REPAIR}" title="{escape(guide["hint"])}"')
    return body + '<nav class="exam-back"><a href="./index.html" title="Trở về trang chọn luyện tập, thi thử hoặc ôn trước ngày thi.">← Chọn việc khác</a></nav>'


def landing(model):
    routes = []
    legacy = {}
    for branch, info in model['branches'].items():
        url = branch + '.html'
        for group in info['groups']:
            legacy[group] = url + '#' + group
        routes.append(shortcut(url, info))
    legacy['luyen-phoi-hop'] = 'luyen-tong-hop.html'
    destinations = {key: card['branch'] + '.html#' + key for key, card in model['cards'].items()}
    mapping = escape(json.dumps({'anchors': legacy, 'items': destinations}))
    return f'''<div id="chang-a"><div id="chua-bai">
<nav class="exam-list" id="bo-chon-de" data-routes="{mapping}" aria-label="Chọn việc cần làm">
{''.join(routes)}</nav></div></div>'''


def render_indexes(model):
    title = c.PRACTICE_TITLE
    pages = {c.OUT / ENTRY: shell(ENTRY, title, title, landing(model)).encode('utf-8')}
    for branch, info in model['branches'].items():
        path = DIRECTORY / (branch + '.html')
        body = branch_body(branch, info, model['cards'])
        pages[c.OUT / path] = shell(path, info['title'], info['title'], body).encode('utf-8')
    return pages
