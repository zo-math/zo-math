"""Project approved course-level study materials through the 2027 site shell."""
from concurrent.futures import ThreadPoolExecutor
from html import escape
import json
import re
from pathlib import Path
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit

import yaml
from bs4 import BeautifulSoup

from . import context as c


DIRECTORY = c.HOME / 'hoc-lieu-cap-khoa'
ENTRY = DIRECTORY / 'index.html'
CATALOG = c.HOME / '_data/hoc_lieu_cap_khoa.yml'
PARTS = {
    'index': 'Bài đã làm',
    'loi-giai': 'Đáp án và lời giải',
    'chua-bai': 'Hướng dẫn chữa',
    'sau-chua': 'Câu mới sau khi sửa lỗi',
    'kiem-lai': 'Kiểm lại sau một tuần',
}
DETAILED_REVIEW_EXAMS = frozenset(
    [f'de-mo-phong-{number}' for number in range(1, 7)] + ['giua-lo-trinh', 'chuyen-chang']
)
B09 = 'b09-kiem-tra-lien-mach'
RESERVE = 'de-du-phong-tuan-35'
SINGLE_PRACTICE = frozenset({
    'b03-oxy-oxyz', 'b06-luong-giac-giai-tich', 'b08-hinh-tong-hop-oxyz',
    'luyen-phoi-hop', 'doi-bieu-dien', 'phan-tich-thoi-gian', 'chua-theo-loi',
    'checklist-thao-tac',
})
CORRECTION_COLUMNS = ('Câu trong bài gốc', 'Dấu hiệu em làm sai', 'Phần cần ôn',
                      'Câu mới làm ngay', 'Câu mới làm sau khoảng một tuần')
B08_PARTS = {'loi-giai': 'Đối chiếu và tự chấm', 'sau-chua': 'Câu mới sau khi sửa lỗi'}
B08_ROUTES = {'ray': 's1', 'nguong': 's1', 'ban-kinh': 's2', 'hai-vong': 's2'}
SHORT_CORRECTION_ROUTES = {
    'b08-kiem-tra': B08_ROUTES,
    B09: {'mau': 's1', 'ghep-nhom': 's1', 'trong-so': 's2', 'mau-sau-tin': 's2',
          'hai-gio': 's3', 'nhip-quay': 's4'},
    RESERVE: {'phuong-sai': 's1', 'mat-cau': 's2', 'do-doi': 's3',
              'mau-so': 's4', 'vi-tri': 's5', 'chu-ki': 's6'},
}
SHORT_CORRECTION_COLUMNS = ('Dấu hiệu trên bài gốc', 'Câu tự hỏi', 'Mục cần ôn', 'Câu mới')


def journey_entry(icon):
    if not (c.ROOT / CATALOG).is_file() or not (c.OUT / ENTRY).is_file():
        return ''
    directory = c.rel(ENTRY.parent)
    return f'''<p id="hoc-lieu-cap-khoa" hidden>
<a class="text-link" data-preview-directory="{escape(directory)}" data-course-page="hoc-lieu-cap-khoa">{escape(c.PRACTICE_TITLE)}{icon('arrow')}</a>
</p><script>
if (['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname)) {{
  const preview = document.getElementById('hoc-lieu-cap-khoa');
  const link = preview.querySelector('[data-preview-directory]');
  link.href = link.dataset.previewDirectory + '/index.html';
  preview.hidden = false;
}}
</script>'''


def format_fragment(source):
    """Use native MathML so the learner copy works offline."""
    from zo_build_boundary import require_source

    require_source(source, c.ROOT)
    command = [
        sys.executable, '-B', 'scripts/zo_python.py', '-B', 'scripts/zo_quarto.py',
        'pandoc', '--from=markdown-smart', '--to=html5', '--mathml',
        '--fail-if-warnings', str(source.relative_to(c.ROOT)),
    ]
    result = subprocess.run(command, cwd=c.ROOT, capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise ValueError(f'{source.name} in {source.parent.name}: {result.stderr.strip()}')
    return result.stdout


def short_correction_cards(rows, routes):
    cards = []
    seen = set()
    for row in rows:
        cells = row.find_all('td', recursive=False)
        if len(cells) != len(SHORT_CORRECTION_COLUMNS):
            raise ValueError('Bảng hướng dẫn chữa cần đủ bốn cột')
        action = cells[-1].find('a', href=True)
        url = urlsplit(action['href']) if action else None
        code = parse_qs(url.query).get('loi', [''])[0] if url else ''
        question = routes.get(code)
        if code in seen or not question or action['href'] != f'sau-chua.html?loi={code}#{question}':
            raise ValueError('Mỗi dấu hiệu cần một mã lỗi riêng và đúng câu mới')
        seen.add(code)
        row['id'] = f'loi-{code}'
        row['tabindex'] = '-1'
        action['class'] = ['button', 'secondary']
        # Reading links occupy separate lines in both layouts.
        for separator in cells[2].find_all(string=lambda text: text.strip() == '·', recursive=False):
            separator.replace_with(' ')
        error, prompt, reading, exercise = (cell.decode_contents().strip() for cell in cells)
        cards.append(f'''<li id="the-loi-{code}" tabindex="-1">
  <p>{error}</p>
  <dl><div><dt>{SHORT_CORRECTION_COLUMNS[1]}</dt><dd>{prompt}</dd></div>
      <div><dt>{SHORT_CORRECTION_COLUMNS[2]}</dt><dd>{reading}</dd></div></dl>
  <p>{exercise}</p>
</li>''')
    if seen != routes.keys():
        raise ValueError('Bảng hướng dẫn chữa thiếu dấu hiệu đã khai báo')
    return cards


def render_correction_map(fragment, *, focus_errors=False, short_routes=None):
    """Render the phone layout from the same rows as the desktop table."""
    doc = BeautifulSoup(fragment, 'html.parser')
    for wrapper in doc.select('.exam-correction-table'):
        rows = wrapper.select('table > tbody > tr')
        headers = [cell.get_text(strip=True) for cell in wrapper.select('table > thead th')]
        if 'exam-correction-short' in wrapper.get('class', ()):
            if tuple(headers) != SHORT_CORRECTION_COLUMNS or not short_routes:
                raise ValueError('Sai đề mục hoặc thiếu tuyến của bảng hướng dẫn chữa')
            cards = short_correction_cards(rows, short_routes)
            mobile = '<ul class="exam-correction-compact exam-correction-short" role="list">' + ''.join(cards) + '</ul>'
            wrapper.insert_after(BeautifulSoup(mobile, 'html.parser'))
            continue
        if not rows or tuple(headers) != CORRECTION_COLUMNS:
            raise ValueError('Bảng đối chiếu lỗi và câu luyện cần đủ năm cột')
        cards = []
        question_anchors = set()
        for row in rows:
            cells = row.find_all('td', recursive=False)
            if len(cells) != len(headers):
                raise ValueError('Bảng đối chiếu lỗi và câu luyện cần đủ năm cột')
            immediate_link = cells[3].find('a', href=True)
            later_link = cells[4].find('a', href=True)
            immediate_path, _, question_anchor = (immediate_link['href'] if immediate_link else '').partition('#')
            if (question_anchor not in {'cau-1', 'cau-2'} or question_anchor in question_anchors
                    or immediate_path != 'sau-chua.html'
                    or not later_link or later_link['href'] != f'kiem-lai.html#{question_anchor}'):
                raise ValueError('Mỗi dòng đối chiếu cần dẫn đến cùng một câu Sau chữa và Kiểm lại')
            question_anchors.add(question_anchor)
            row['id'] = f'dong-loi-{question_anchor}'
            focus = ' tabindex="-1"' if focus_errors else ''
            if focus_errors:
                row['tabindex'] = '-1'
            original, error, reading, immediate, later = (cell.decode_contents().strip() for cell in cells)
            cards.append(f'''<li id="the-loi-{question_anchor}"{focus}>
  <p><strong>Câu {original}</strong> · {error}</p>
  <dl><div><dt>{CORRECTION_COLUMNS[3]}</dt><dd>{immediate}</dd></div>
      <div><dt>{CORRECTION_COLUMNS[4]}</dt><dd>{later}</dd></div></dl>
  <p>{reading}</p>
</li>''')
        mobile = '<ul class="exam-correction-compact" role="list">' + ''.join(cards) + '</ul>'
        wrapper.insert_after(BeautifulSoup(mobile, 'html.parser'))
    return str(doc)


def render_exam_disclosures(fragment):
    doc = BeautifulSoup(fragment, 'html.parser')
    for answer in doc.select('.exam-solution-group > .exam-answer, .exam-answer:not(.exam-solution-group *)'):
        heading = answer.find('h3', recursive=False)
        if not heading:
            raise ValueError('Lời giải từng câu cần tiêu đề')
        details = doc.new_tag('details', attrs={**answer.attrs, 'name': 'exam-answer'})
        summary = doc.new_tag('summary')
        # Some worksheets already keep the old heading anchor inside the answer.
        if heading.get('id') and len(doc.find_all(id=heading['id'])) == 1:
            summary['id'] = heading['id']
        summary.extend(list(heading.contents))
        heading.decompose()
        details.append(summary)
        details.extend(list(answer.contents))
        answer.replace_with(details)
    return str(doc)


def shell(page, title, heading, content, actions='', model=None):
    from . import build as b

    previous = c.PAGE
    c.PAGE = page
    try:
        index = page.parent == DIRECTORY
        crumbs = [f'<a href="{escape(c.rel(c.PAGES["home"], page))}" title="Về trang chính của khóa ôn thi Toán.">{escape(b.course_program()["title"])}</a>']
        if page != ENTRY:
            entry = './index.html' if index else '../index.html'
            crumbs.append(f'<a href="{entry}" title="Chọn luyện tập, thi thử hoặc ôn trước ngày thi.">{escape(c.PRACTICE_TITLE)}</a>')
        if not index:
            package = page.parent.name
            branch = model['cards'][package]['branch']
            branch_title = model['branches'][branch]['title']
            crumbs.append(f'<a href="../{branch}.html#{package}" title="Tìm lại bài này trong mục {escape(branch_title)}.">{escape(branch_title)}</a>')
        trail = b.icon('chevron').join(crumbs)
        layout = 'exam-hub' if index else 'exam-reader'
        display_heading = escape(heading)
        if not index and page.stem != 'index':
            material, _, step = heading.rpartition(' · ')
            display_heading = f'<span class="exam-origin">{escape(material)}</span> {escape(step)}'
        body = f'''{b.header(active=None)}
<main id="main-content" class="learning-hub {layout}">
<nav class="guidance-breadcrumb" aria-label="Đường dẫn" id="dau-trang">{trail}</nav>
<header class="learning-heading"><h1>{display_heading}</h1></header>
{content}{actions}</main>{b.footer()}'''
        document = b.document(title, body, 'guidance')
        document = document.replace('content="index,follow"', 'content="noindex,nofollow"', 1)
        # Page-specific styles reuse the guidance palette and keep wide tables/formulas scrollable.
        styles = '''<style>
.course-material{max-width:52rem;margin:auto;overflow-wrap:anywhere;line-height:1.75}
.course-material img{max-width:100%;height:auto}
.course-material math[display=block]{display:block;overflow:auto;max-width:100%}
@media screen and (max-width:760px){
  .course-material math[display=inline]{display:inline math;max-inline-size:100%;overflow-x:auto;overflow-y:hidden;overscroll-behavior-inline:contain;vertical-align:baseline}
}
.learning-hub:has(.course-material) .guidance-breadcrumb a{padding:4px 7px;border-radius:6px}
.exam-reader .guidance-breadcrumb{flex-wrap:wrap;gap:5px;margin-bottom:18px}
#main-content.exam-reader{width:min(calc(100% - 32px),52rem);padding:0;margin:24px auto 48px}
.exam-reader .learning-heading{max-width:none;margin-bottom:20px}
.exam-reader .learning-heading h1{font-size:clamp(25px,4vw,36px);letter-spacing:-.03em;margin:0;overflow-wrap:anywhere}
.exam-reader .course-material{max-width:100%;min-width:0;box-sizing:border-box;padding:clamp(14px,3vw,32px)}
.exam-reader .course-material :is(a.button,summary),.exam-reader .course-material-actions a{white-space:normal;height:auto;max-width:100%;box-sizing:border-box;line-height:1.45}
.exam-reader .course-material .button{margin-block:4px}
.exam-reader :is(.exam-next,.course-material-actions){display:flex;gap:8px 12px;flex-wrap:wrap;align-items:center}
.exam-reader .course-material-actions{margin:18px 0}
.exam-reader .course-material-actions p{margin:0;flex:1 0 100%}
.exam-reader .course-material-actions>a:not(.button){display:inline-flex;align-items:center;min-height:44px;padding:4px 6px;border-radius:6px}
.exam-reader .exam-back{margin-inline-start:auto;color:var(--zo-gray-8)}
.exam-reader .exam-timing{margin-top:0;font-size:14px}
.course-material .exam-correction-table a:not(.button){display:block;min-height:44px;padding:4px;border-radius:6px}
.course-material .exam-error-guide details{scroll-margin-top:128px}
.course-material .exam-error-guide summary{cursor:pointer;line-height:1.6;padding:10px 12px}
.course-material .exam-error-guide details:target{outline:2px solid var(--zo-gray-6);outline-offset:-2px}
.exam-reader .course-material :is(.exam-correction-table,.exam-correction-compact) a[href^="sau-chua"]{font-weight:650}
.exam-reader .course-material .exam-question a[href^="loi-giai"]{display:inline-flex}
.course-material .exam-correction-table:not(.exam-correction-short) col:first-child{width:12%!important}
.course-material .exam-correction-table:not(.exam-correction-short) col:nth-child(2){width:28%!important}
.exam-reader .course-material :is(h2,h3,.exam-question,.exam-answer,.exam-solution-group,tr[id],li[id]){scroll-margin-top:112px}
.course-material .exam-solution-group:not(.exam-original-solution):has(.exam-answer:target,.exam-answer :target) > :not(.exam-answer:is(:target,:has(:target))){display:none}
@media(max-width:600px){
  .exam-reader .course-material table{display:block;overflow-x:auto;max-width:100%}
  .exam-reader .course-material table:has(th:nth-child(3)) :is(th,td){min-width:6em}
  .exam-reader .course-material-actions .exam-back{margin-inline-start:0}
  .exam-reader .course-material :is(h2,h3,.exam-question,.exam-answer,.exam-solution-group,tr[id],li[id]){scroll-margin-top:124px}
}
.course-material .exam-correction-compact{display:none}
.course-material .exam-context-action{display:none}
.course-material :is(.exam-question:target,.exam-answer:is(:target,:has(:target))) .exam-context-action{display:inline-flex}
.course-material .exam-question:target .exam-return-mobile{display:none}
.course-material :is(.exam-correction-table tr,.exam-correction-compact>li):target{outline:2px solid var(--zo-gray-6);outline-offset:-2px}
.course-material :is(.exam-correction-table tr,.exam-correction-compact>li,.exam-answer,.exam-solution-group,[id^="de-ii-"]){scroll-margin-top:6rem}
.course-material .exam-solution-group[data-follow-up]{display:none}
.course-material .exam-solution-group[data-follow-up]:is(:target,:has(:target)){display:block}
.course-material:has(>.exam-solution-group[data-follow-up]:target,>.exam-solution-group[data-follow-up] :target) .exam-original-solution{display:none}
.course-material .b08-follow-up:target > .exam-answer{display:none}
.course-material .b08-question{scroll-margin-top:6rem}
.course-material:has(>.b08-question:target) > :is(.b08-question:not(:target),.b08-question-menu){display:none}
.course-material .exam-focused-question, .course-material .exam-answer [id]{scroll-margin-top:6rem}
.course-material :is([id^="de-iii-"],[id^="phan-"],span[id^="cau-"]){scroll-margin-top:6rem}
.course-material:has(>.exam-focused-question:target) > .exam-focused-question:not(:target){display:none}
.course-material details.exam-answer > summary{min-height:44px;padding:8px 10px;border-radius:8px;font-weight:600;cursor:pointer}
.course-material details.exam-answer[open] > summary{border-radius:0}
.course-material .exam-solution-group:has(>details.exam-answer[open]) .exam-section-return{display:none}
.course-material .exam-correction-short .selected-error{outline:2px solid var(--zo-gray-6);outline-offset:-2px}
.course-material .exam-correction-short li{scroll-margin-top:6rem}
.course-material:has(.exam-answer:target) .exam-section-return{display:none}
.course-material .exam-weekly-question,
.course-material:has(.exam-question:target) .exam-weekly-all{display:none}
.course-material:has(.exam-question#cau-1:target) .exam-weekly-question[href$="#cau-1"],
.course-material:has(.exam-question#cau-2:target) .exam-weekly-question[href$="#cau-2"]{display:inline-flex}
@media screen and (max-width:600px){
  .course-material .exam-question:target .exam-return-mobile{display:inline-flex}
  .course-material .exam-question:target .exam-return-desktop{display:none}
  .course-material .exam-correction-table{display:none}
  .course-material .exam-correction-compact{display:grid;gap:12px;margin:0 0 20px;padding:0;list-style:none}
  .exam-correction-compact>li{min-width:0;margin:0;padding:12px;border:1px solid var(--line);border-radius:10px;background:var(--zo-gray-1)}
  .exam-correction-compact>li p{margin:0;line-height:1.5}
  .exam-correction-compact dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:10px 0}
  .exam-correction-compact dt{font-weight:650;line-height:1.4}
  .exam-correction-compact dd{margin:4px 0 0;line-height:1.45}
  .exam-correction-compact dd a{display:block;min-height:44px;padding:3px 4px;border-radius:4px;color:inherit}
  .exam-correction-compact.exam-correction-short dl{grid-template-columns:minmax(0,1fr)}
}
</style>'''
        if page.parent.name in DETAILED_REVIEW_EXAMS and page.stem == 'loi-giai':
            styles += '''<style>
.exam-reader .exam-original-solution table :is(th,td):first-child{min-width:5em;white-space:nowrap}
#main-content.exam-reader .course-material .exam-key td .button{min-height:44px;min-width:44px;padding:6px 8px;margin:0;font-weight:650}
.exam-reader .exam-answer[open] .exam-context-action{display:inline-flex}
</style>'''
        if page.parent.name == 'phieu-on-cuoi':
            styles += '''<style>
.review-sheet-choices ul{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem;list-style:none;padding:0}
.review-sheet-choices li{margin:0}
.review-sheet-choices a{display:block;min-height:44px;padding:.55rem .7rem;border:1px solid var(--line);border-radius:8px}
.course-material :is(#chon-cau,h3[id^="cau-"],.exam-answer [id^="iii."]){scroll-margin-top:6rem}
@media(max-width:600px){.review-sheet-choices ul{grid-template-columns:1fr}}
</style>'''
        if index:
            styles = '<style>' + (c.DESIGN / 'course-materials-index.css').read_text('utf-8') + '</style>'
            if page == ENTRY:
                script = (c.DESIGN / 'course-materials-index.js').read_text('utf-8')
                document = document.replace('</body>', '<script>' + script + '</script></body>', 1)
        elif package in {'phan-tich-thoi-gian', 'chua-theo-loi'}:
            origins = {
                key: {'title': card['title'], 'branch': card['branch'],
                      'hasQuestionLinks': key in DETAILED_REVIEW_EXAMS,
                      'branchTitle': model['branches'][card['branch']]['title']}
                for key, card in model['cards'].items() if 'sau-chua' in card['parts']
            }
            script = (c.DESIGN / 'course-material-return.js').read_text('utf-8')
            script = script.replace('/* origins */ {}', json.dumps(origins).replace('</', '<\\/'))
            document = document.replace('</body>', '<script>' + script + '</script></body>', 1)
            if package == 'phan-tich-thoi-gian' and page.stem == 'index':
                styles += '<style>' + (c.DESIGN / 'exam-time-notes.css').read_text('utf-8') + '</style>'
                script = (c.DESIGN / 'exam-time-notes.js').read_text('utf-8')
                document = document.replace('</body>', '<script>' + script + '</script></body>', 1)
        elif page.parent.name in SHORT_CORRECTION_ROUTES and page.stem != 'index':
            script = (c.DESIGN / 'b08-correction.js').read_text('utf-8')
            document = document.replace('</body>', '<script>' + script.replace(
                '/* B08 routes */ {}', json.dumps(SHORT_CORRECTION_ROUTES[page.parent.name]), 1) + '</script></body>', 1)
        if page.parent.name in DETAILED_REVIEW_EXAMS | SINGLE_PRACTICE | {B09} and page.stem == 'loi-giai':
            script = (c.DESIGN / 'exam-solution-disclosures.js').read_text('utf-8')
            document = document.replace('</body>', '<script>' + script + '</script></body>', 1)
        if page.stem == 'chua-bai' and 'class="exam-correction-compact"' in content:
            script = '''<script>
const compactCorrection = matchMedia('(max-width: 600px)');
function showVisibleCorrectionAnchor() {
  const match = location.hash.match(/^#(?:dong|the)-loi-(cau-[12])$/);
  if (!match) return;
  const layout = compactCorrection.matches ? 'the' : 'dong';
  const target = '#' + layout + '-loi-' + match[1];
  const row = document.getElementById(target.slice(1));
  if (target !== location.hash && row) {
    location.replace(target);
  }
  if (row?.hasAttribute('tabindex')) {
    row.scrollIntoView({block: 'start'});
    row.focus({preventScroll: true});
  }
}
addEventListener('hashchange', showVisibleCorrectionAnchor);
if (document.querySelector('.exam-correction-table tr[tabindex]')) {
  addEventListener('pageshow', () => requestAnimationFrame(showVisibleCorrectionAnchor));
}
compactCorrection.addEventListener('change', showVisibleCorrectionAnchor);
showVisibleCorrectionAnchor();
</script>'''
            document = document.replace('</body>', script + '</body>', 1)
        styles += '<style>' + (c.DESIGN / 'course-material-links.css').read_text('utf-8') + '</style>'
        script = (c.DESIGN / 'course-material-hints.js').read_text('utf-8')
        document = document.replace('</body>', '<script>' + script + '</script></body>', 1)
        return c.finish(document.replace('</head>', styles + '</head>', 1), page)
    finally:
        c.PAGE = previous


def write_pages(site, outputs):
    from zo_course_site_sections import build_lock, publish_changes

    with build_lock(c.ROOT / '.quarto/course-site-sections.lock'):
        checks = site.local_check([path for path in outputs if path.suffix == '.html'], outputs)
        if checks['failures']:
            raise ValueError('Liên kết học liệu cấp khóa: ' + str(checks['failures']))
        for path in outputs:
            path.parent.mkdir(parents=True, exist_ok=True)
        changes = {path: (path.read_bytes() if path.exists() else None, content)
                   for path, content in outputs.items()}
        publish_changes(changes)
    return checks


def build_index(site, report):
    from .course_materials_index import material_map, render_indexes

    items = yaml.safe_load((c.ROOT / CATALOG).read_text('utf-8'))['materials']
    outputs = render_indexes(material_map(items, ()))
    checks = write_pages(site, outputs)
    record = {'materials': len(items), 'output': ENTRY.as_posix(), 'sha256': site.sha(c.OUT / ENTRY),
              'outputs': {path.relative_to(c.OUT).as_posix(): site.sha(path) for path in outputs},
              'local_links': checks}
    site.save(report, record)
    return record


def part_actions(source, card, branch):
    from .build import btn
    from .course_materials_index import REPAIR, TIMER

    part = source.stem
    key = source.parent.name
    parts = card['parts']
    actions = []
    if part == 'index' and key == RESERVE:
        actions.append('<p>Hết giờ, đưa bài và nháp cho người chữa. Khi đã biết bước sai, em làm câu được giao.</p>')
        actions.append(btn('chua-bai.html', 'Sửa lỗi được giao', 'secondary'))
    elif part == 'index' and 'loi-giai' in parts and key not in {'phieu-on-cuoi', 'checklist-thao-tac', REPAIR}:
        if 'sau-chua' in parts:
            label = 'Đối chiếu và tự chấm' if key in SHORT_CORRECTION_ROUTES else 'Đối chiếu bài làm'
        else:
            label = 'Xem cách tính thời gian' if key == TIMER else 'Đối chiếu bài làm'
        url = 'loi-giai.html#cach-doi-chieu' if key == TIMER else 'loi-giai.html'
        if key == 'b06-luong-giac-giai-tich':
            label, url = 'Đối chiếu phần II', 'loi-giai.html#doi-chieu-2'
        actions.append(btn(url, label, 'secondary'))
    elif part == 'chua-bai' and key != REPAIR:
        if key != RESERVE:
            actions.append(btn(f'../{REPAIR}/chua-bai.html?tu={key}', 'Chữa theo bước sai đầu tiên', 'secondary'))
        if 'kiem-lai' in parts or key == RESERVE:
            actions.append(btn(f'../{TIMER}/index.html?tu={key}&buoc=chua-bai#sau-khi-làm-bài',
                               'Xem lại thời gian', 'secondary'))
        if key != RESERVE:
            actions.append(btn('loi-giai.html', 'Về phần đối chiếu', 'text', 'back'))
    if key == REPAIR and part != 'chua-bai':
        actions.append(btn('chua-bai.html', 'Về bảng tra lỗi', 'secondary', 'back', 'data-error-table'))
    if part != 'index' and key not in {REPAIR, 'phieu-on-cuoi', 'checklist-thao-tac'}:
        label = 'Về đề gốc' if key.startswith('de-') else 'Về bài gốc'
        if key == TIMER:
            label = 'Về bảng ghi thời gian'
        actions.append(btn('./index.html', label, 'text', 'back'))
    actions.append(f'<a class="exam-back" href="../{card["branch"]}.html#{key}" title="Tìm lại bài này trong mục {escape(branch["title"])}.">Về {escape(branch["title"])}</a>')
    return f'<nav class="course-material-actions" aria-label="Bước tiếp theo">{"".join(actions)}</nav>'


def mark_paper_questions(fragment):
    """Keep the paper clean until a learner returns from one particular solution."""
    doc = BeautifulSoup(fragment, 'html.parser')
    part = ''
    for node in doc.find_all(['h2', 'p'], recursive=False):
        if node.name == 'h2':
            section = re.match(r'Phần (I{1,3})\b', node.get_text(' ', strip=True))
            part = section[1] if section else ''
            continue
        if not part or not node.strong:
            continue
        question = re.fullmatch(r'Câu (\d+)\.', node.strong.get_text(strip=True))
        if not question:
            continue
        key = f'de-{part.lower()}-{question[1]}'
        if not node.find(id=key):
            node['id'] = key
        back = doc.new_tag('a', href=f'loi-giai.html#loi-giai-{key}', attrs={
            'class': 'exam-revisit', 'title': 'Trở lại lời giải em vừa xem.'})
        back.string = f'Về lời giải {part}.{question[1]}'
        node.insert_after(back)
    return str(doc)


def link_paper_answers(doc, original, key):
    """Link every answer to its own working, including questions without a remedial exercise."""
    from .build import btn
    from .course_materials_index import REPAIR

    table = original.table
    if not table:
        raise ValueError(f'{key}: thiếu bảng đáp án')
    table['class'] = ['exam-key']
    # Retain source headings and IDs. Two solutions already carry specific correction links.
    for heading in original.find_all('h3', recursive=False):
        label = re.match(r'^(I{1,3})\.(\d+)\b', heading.get_text(' ', strip=True))
        if not label:
            continue
        code = f'{label[1].lower()}-{label[2]}'
        block = doc.new_tag('div', id='loi-giai-de-' + code, attrs={'class': ['exam-answer']})
        heading.insert_before(block)
        block.append(heading.extract())
        while block.next_sibling and getattr(block.next_sibling, 'name', None) not in ('h2', 'h3', 'div'):
            block.append(block.next_sibling.extract())

    cells = table.select('tbody tr > td:first-child')
    if len(cells) != len(original.select('.exam-answer')):
        raise ValueError(f'{key}: số câu và lời giải không khớp')
    for cell in cells:
        label = cell.get_text(strip=True)
        code = label.lower().replace('.', '-')
        target = 'loi-giai-de-' + code
        answer = original.find(id=target)
        if not answer:
            raise ValueError(f'{key}: thiếu lời giải {label}')
        cell.parent['id'] = 'dap-an-' + code
        cell.clear()
        link = doc.new_tag('a', href='#' + target, title=f'Xem cách giải câu {label}.',
                           attrs={'class': ['button', 'secondary']})
        link.string = label
        cell.append(link)
        actions = ''
        if not answer.find('a', href=f'./index.html#de-{code}'):
            actions += btn(f'../{REPAIR}/chua-bai.html?tu={key}&cau={code}', 'Tra lỗi theo bước sai', 'secondary',
                           extra='title="So bước đầu tiên em làm khác với các lỗi thường gặp."')
            actions += btn(f'./index.html#de-{code}', f'Về câu {label} trong đề', 'text', 'back')
        actions += btn(f'#dap-an-{code}', 'Về bảng đáp án', 'text', 'back',
                       'title="Tiếp tục tự chấm từ dòng vừa xem."')
        answer.append(BeautifulSoup(f'<p class="exam-next">{actions}</p>', 'html.parser'))
    lead = doc.new_tag('p', attrs={'class': ['exam-key-help']})
    lead.string = 'Chọn số câu trong bảng để xem cách giải.'
    table.insert_before(lead)
    return table


def study_links(fragment, source, card):
    """Keep answer navigation local to the completed question and its error."""
    from .build import btn
    from .course_materials_index import TIMER

    key = source.parent.name
    part = source.stem
    if part == 'index' and key in DETAILED_REVIEW_EXAMS:
        fragment = mark_paper_questions(fragment)
    if part == 'index' and (key.startswith('de-') or 'kiem-lai' in card['parts']):
        timer = btn(f'../{TIMER}/index.html?tu={key}', 'Ghi thời gian từng phần', 'secondary',
                    extra='title="Chuẩn bị bảng ghi giờ bắt đầu, giờ dừng và thời điểm chuyển phần."')
        return f'<p class="exam-timing">{timer}</p>' + fragment
    if key == 'checklist-thao-tac' and part == 'index':
        doc = BeautifulSoup(fragment, 'html.parser')
        tasks = doc.select('.exam-checklist li')
        if len(tasks) != 6:
            raise ValueError('Cần đủ sáu bước soát phiếu')
        for task in tasks:
            box = task.find('input', type='checkbox')
            if not box:
                raise ValueError('Thiếu ô đánh dấu khi soát phiếu')
            box.attrs.pop('disabled', None)
            if not box.find_parent('label'):
                label = doc.new_tag('label')
                label.extend(list(task.contents))
                task.append(label)
            label = box.find_parent('label')
            text = doc.new_tag('span')
            box.extract()
            text.extend(list(label.contents))
            label.extend([box, text])
        return str(doc)
    if key == 'phieu-on-cuoi' and part == 'loi-giai':
        doc = BeautifulSoup(fragment, 'html.parser')
        for answer in doc.select('[data-follow-up] .exam-answer'):
            link = doc.new_tag('a', href='./index.html#chon-cau', attrs={'class': 'button text'})
            link.string = 'Chọn câu khác'
            answer.find('a', href=True).insert_after(link)
        return str(doc)
    if part == 'chua-bai' and key == 'chua-theo-loi':
        doc = BeautifulSoup(fragment, 'html.parser')
        guide = doc.new_tag('div', attrs={'class': 'exam-error-guide'})
        for row in doc.select('tbody tr'):
            task, symptom, fix, topic = row.find_all('td')
            link = task.find('a', href=True)
            if not link or not link['href'].startswith('./index.html#cau-'):
                raise ValueError('Thiếu câu mới trong bảng tra lỗi')
            section = doc.new_tag('details', id='loi-' + link['href'].partition('#')[2])
            summary = doc.new_tag('summary', title='Mở cách sửa và câu luyện cùng dạng.')
            summary.extend(list(symptom.contents))
            advice = doc.new_tag('p')
            advice.extend(list(fix.contents))
            review = doc.new_tag('p')
            review.append('Ôn lại ')
            review.extend(list(topic.contents))
            link['class'] = ['button', 'secondary']
            section.extend([summary, advice, review, link.extract()])
            guide.append(section)
        doc.table.replace_with(guide)
        return str(doc)
    if part != 'loi-giai' or 'sau-chua' not in card['parts'] or key == RESERVE:
        return fragment

    doc = BeautifulSoup(fragment, 'html.parser')
    original = doc.find(id='loi-giai-de-goc')
    if original:
        for number, error in enumerate(card.get('review_errors', ()), 1):
            link = original.find('a', href=f'chua-bai.html#dong-loi-cau-{number}')
            if not link:
                raise ValueError(f'{key}: thiếu liên kết chữa lỗi {number}')
            link['title'] = error
        # Offer the next step by the answer key, before the long worked solutions.
        table = link_paper_answers(doc, original, key) if key in DETAILED_REVIEW_EXAMS else original.table
        if not table:
            raise ValueError(f'{key}: thiếu bảng đáp án')
        next_step = btn('chua-bai.html', 'Chọn lỗi và sửa', 'secondary')
        table.insert_after(BeautifulSoup(f'<p class="exam-next">{next_step}</p>', 'html.parser'))

    for answer in doc.select('[data-follow-up] > .exam-answer'):
        question = answer['id'].removeprefix('loi-giai-')
        if key in SHORT_CORRECTION_ROUTES:
            back = doc.new_tag('a', href='chua-bai.html', attrs={
                'data-b08-return': question, 'class': 'button secondary'})
            back.string = 'Về danh sách lỗi'
            answer.append(back)
            continue
        stage, number = question.rsplit('-cau-', 1)
        answer.h3.insert(0, 'Sau khi sửa lỗi · ' if stage == 'sau-chua' else 'Kiểm lại · ')
        links = ''
        if stage == 'sau-chua':
            links += btn(f'kiem-lai.html#cau-{number}', f'Kiểm lại câu {number} sau một tuần', 'secondary')
        else:
            note = doc.new_tag('p')
            note.string = 'Nếu em tự giải đúng, đánh dấu lỗi đã sửa. Nếu còn vướng, quay lại bước sai để làm lại.'
            answer.append(note)
        links += btn(f'chua-bai.html#dong-loi-cau-{number}', 'Về đúng lỗi vừa sửa', 'text', 'back')
        answer.append(BeautifulSoup(f'<p class="exam-next">{links}</p>', 'html.parser'))
    return str(doc)


def build_materials(site, report, requested=()):
    """Build every part before exposing the new entry in Chuyên đề."""
    items = yaml.safe_load((c.ROOT / CATALOG).read_text('utf-8'))['materials']
    if len({item['id'] for item in items}) != len(items):
        raise ValueError('Trùng mã học liệu cấp khóa')
    packages = {(c.ROOT / DIRECTORY / item['id'] / 'index.qmd').resolve(): item for item in items}
    if requested:
        selected = {Path(page).resolve() for page in requested}
        if set(selected) - packages.keys():
            raise ValueError('Hãy chỉ định index.qmd của học liệu đã khai báo trong danh mục')
        selected_items = [item for path, item in packages.items() if path in selected]
    else:
        selected_items = items
    sources = []
    available = {}
    for item in selected_items:
        package = c.ROOT / DIRECTORY / item['id']
        pages = [package / (part + '.qmd') for part in PARTS if (package / (part + '.qmd')).is_file()]
        available[package] = {path.stem for path in pages}
        required = {'index'} if item.get('kind') == 'guide' else {'index', 'loi-giai'}
        if not required <= available[package]:
            raise ValueError(f'{package.name}: thiếu bản học sinh hoặc lời giải')
        sources.extend(pages)

    original = {path: site.sha(path) for path in sources}
    with ThreadPoolExecutor(max_workers=4) as pool:
        learner_sources = [path for path in sources if not (path.parent.name == RESERVE and path.stem == 'loi-giai')]
        native = dict(zip(learner_sources, pool.map(format_fragment, learner_sources), strict=True))
    for path in sources:
        if path not in native:
            native[path] = (
                '<p>Người chữa giữ lời giải của đề này. Em có thể mở '
                '<a href="chua-bai.html">hướng dẫn sửa lỗi</a> để chọn việc cần làm tiếp.</p>'
            )
    if any(site.sha(path) != checksum for path, checksum in original.items()):
        raise ValueError('Nguồn học liệu đổi trong khi dựng')
    pending = {source.relative_to(c.ROOT).with_suffix('.html') for source in native}
    from .course_materials_index import material_map, render_indexes
    model = material_map(items, pending)
    outputs = render_indexes(model)
    items_by_id = {item['id']: item for item in selected_items}
    for source, fragment in native.items():
        rel = source.relative_to(c.ROOT).with_suffix('.html')
        item = items_by_id[source.parent.name]
        card = model['cards'][item['id']]
        fragment = study_links(fragment, source, card)
        heading = card['title']
        if source.stem != 'index':
            label = B08_PARTS.get(source.stem, PARTS[source.stem]) if item['id'] == 'b08-kiem-tra' else PARTS[source.stem]
            if item['id'] == 'phieu-on-cuoi' and source.stem == 'loi-giai':
                label = 'Đối chiếu lời giải'
            if item['id'] == RESERVE and source.stem == 'loi-giai':
                label = 'Lời giải dành cho người chữa'
            if item['id'] == 'chua-theo-loi' and source.stem == 'chua-bai':
                label = 'Bảng tra lỗi'
            heading = f'{card["title"]} · {label}'
        if source.stem == 'chua-bai':
            fragment = render_correction_map(
                fragment, focus_errors=item['id'] in DETAILED_REVIEW_EXAMS,
                short_routes=SHORT_CORRECTION_ROUTES.get(item['id']),
            )
        if source.stem == 'loi-giai' and item['id'] in DETAILED_REVIEW_EXAMS | SINGLE_PRACTICE | {B09}:
            fragment = render_exam_disclosures(fragment)
        content = f'<article class="guidance-body course-material">{fragment}</article>'
        actions = part_actions(source, card, model['branches'][card['branch']])
        output = shell(rel, heading, heading, content, actions, model)
        outputs[c.OUT / rel] = output.encode('utf-8')
    for package in available:
        for figure in sorted((package / 'hinh').glob('*.png')):
            outputs[c.OUT / figure.relative_to(c.ROOT)] = figure.read_bytes()

    checks = write_pages(site, outputs)
    evidence = {
        'materials': len(selected_items),
        'sources': {path.relative_to(c.ROOT).as_posix(): digest for path, digest in original.items()},
        'outputs': {path.relative_to(c.OUT).as_posix(): site.sha(path) for path in outputs},
        'local_links': checks,
    }
    site.save(report, evidence)
    return evidence
