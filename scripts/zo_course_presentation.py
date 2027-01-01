"""Check the source and DOM conventions of newly integrated course readers."""
from pathlib import Path
import hashlib
import json
import re
import xml.etree.ElementTree as ET

import yaml
from bs4 import BeautifulSoup

CONTRACT = 'course-reading-v1'
LEGACY_PACKAGES = {'d0', 'r1_g01', 'r1_g02', 'r1_g03', 'r1_g04', 'r1_g05', 'r2_g01', 'r2_g02'}
REVIEW_DAYS = (2, 7, 28)

# Same unit basis as the owner-selected lesson-g03 graphics profile.
GRAPH_READING_BP_PER_EM = 16.5
CONTEXT_DISPLAY_RECEIPTS = Path('content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/_data/context_display_exceptions.json')
GRAPH_READING_WIDTH = re.compile(r'(?:^|;)\s*width:\s*(\d+\.\d{5})em\s*(?=;|$)')


def owned_graph_reading_width(svg_path, svg, image, wrapper_em):
    """Recognize an explicit reading width, not the surrounding scroll frame."""
    width = re.fullmatch(r'(\d+(?:\.\d+)?)pt', svg.attrib.get('width', ''))
    view_box = svg.attrib.get('viewBox', '').split()
    style = image.get('style', '')
    inline = GRAPH_READING_WIDTH.findall(style)
    if len(re.findall(r'(?:^|;)\s*width\s*:', style)) != 1:
        return None
    tex = svg_path.with_suffix('.tex')
    if not (width and len(view_box) == 4 and len(inline) == 1 and tex.is_file()):
        return None
    intrinsic = float(width[1])
    if intrinsic <= 0 or abs(float(view_box[2]) - intrinsic) >= 0.001:
        return None
    expected = f'{intrinsic / GRAPH_READING_BP_PER_EM:.5f}'
    if not (inline[0] == expected and float(expected) <= wrapper_em <= 2 * float(expected)
            and re.search(r'(?:^|;)\s*max-width:\s*none\s*(?=;|$)', image.get('style', ''))
            and re.search(r'\\input\{zo_graph_v0[24]\.tex\}', tex.read_text(encoding='utf-8'))):
        return None
    return expected



def retained_figure_reading_width(root, source, figure, svg_path, image, wrapper_em):
    """Accept only an already visually checked, byte-pinned display variant."""
    path = Path(root) / CONTEXT_DISPLAY_RECEIPTS
    if not path.is_file():
        return False
    receipt = json.loads(path.read_text(encoding='utf-8'))
    if receipt.get('schema_version') != 1:
        return False
    style = image.get('style', '')
    widths = GRAPH_READING_WIDTH.findall(style)
    if len(re.findall(r'(?:^|;)\s*width\s*:', style)) != 1:
        return False
    if len(widths) != 1 or not 0 < float(widths[0]) <= wrapper_em:
        return False
    if not re.search(r'(?:^|;)\s*max-width:\s*none\s*(?=;|$)', image.get('style', '')):
        return False
    if svg_path.suffix != '.svg' or svg_path != (source.parent / image['src']).resolve():
        return False
    sha = hashlib.sha256(svg_path.read_bytes()).hexdigest()
    return any(row['package'] == source.parent.name
               and row['figure_id'] == figure.get('id', '')
               and row['svg'] == image['src']
               and row['sha256'] == sha
               and float(row['wrapper_em']) == wrapper_em
               and row['image_em'] == widths[0] for row in receipt['figures'])


def normalized_geometry_width(root, source, svg_path, image, wrapper_em):
    """Match the approved solid figure at the course's 17px reading size."""
    from zo_course_ink_assets import BINDINGS
    manifest = Path(root) / BINDINGS
    if not manifest.is_file() or not svg_path.is_relative_to(Path(root).resolve()):
        return False
    width = round(17 * wrapper_em)
    if width <= 0 or image.get('width') != str(width):
        return False
    widths = re.findall(r'(?:^|;)\s*width\s*:\s*([^;]*)', image.get('style', ''), re.I)
    if widths and [w.strip() for w in widths] != ['var(--figure-width)']:
        return False
    relative = svg_path.relative_to(Path(root).resolve()).as_posix()
    page = source.resolve().relative_to(Path(root).resolve()).with_suffix('.html').as_posix()
    sha = hashlib.sha256(svg_path.read_bytes()).hexdigest()
    return any(row.get('family') == 'solid' and row.get('source') == relative
               and page in row.get('pages', []) and row.get('source_sha256') == sha
               and row.get('width_css') == width
               for row in json.loads(manifest.read_bytes())['assets'].values())


def enabled(source):
    binding = Path(source).parent / 'giao_dien/html.json'
    return binding.is_file() and json.loads(binding.read_text('utf-8')).get('presentation_contract') == CONTRACT


def review_calendar_source_checks(text):
    review = re.search(r'^## Ôn lại\s+\{#on-lai\b[^\n]*\}\s*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    rounds = re.findall(r'^### (Ôn lần [^\n{]+)', review[1], re.M) if review else []
    expected = [f'Ôn lần {number} — Sau {days} ngày' for number, days in enumerate(REVIEW_DAYS, 1)]
    return {'review calendar headings use 2, 7 and 28 days': [title.strip() for title in rounds] == expected}


def practice_uses_direct_introduction(lines):
    return not any(re.match(r'^\s*(?:\*\*)?Mục tiêu\s*(?:\*\*)?\s*:', line) for line in lines)


def remediation_uses_short_actions(labels):
    return all(not label.startswith('Mở đề ') or label == 'Mở đề tự kiểm' for label in labels)


def section_presentation_source_checks(text):
    checks = {}
    practice = re.search(r'(?ms)^## Luyện tập \{#phieu-luyen\b.*?$(.*?)(?=^## |\Z)', text)
    if practice:
        checks['practice introduces stages directly'] = practice_uses_direct_introduction(practice[1].splitlines())
    remediation = re.search(r'(?ms)^## Sửa lỗi \{#sua-loi\b.*?$(.*?)(?=^## |\Z)', text)
    if remediation:
        labels = re.findall(r'(?m)^Mở đề [^\n]+$', remediation[1])
        labels.extend(re.findall(r'<summary\b[^>]*>\s*(Mở đề [^<]+)</summary>', remediation[1]))
        checks['remediation uses the short prompt label'] = remediation_uses_short_actions(map(str.strip, labels))
        checks['remediation keeps return instructions in the introduction'] = not re.search(
            r'(?m)^### Sau khi tự kiểm tra(?:\s*\{|\s*$)', remediation[1])
    return checks


def section_presentation_html_checks(reader):
    checks = {}
    practice = reader.find(id='phieu-luyen')
    if practice:
        checks['practice introduces stages directly'] = practice_uses_direct_introduction(
            paragraph.get_text(' ', strip=True) for paragraph in practice.select('p'))
    remediation = reader.find(id='sua-loi')
    if remediation:
        checks['remediation uses the short prompt label'] = remediation_uses_short_actions(
            summary.get_text(' ', strip=True) for summary in remediation.select('.zo-learning-task summary'))
        checks['remediation keeps return instructions in the introduction'] = all(
            h.get_text(' ', strip=True) != 'Sau khi tự kiểm tra' for h in remediation.select('h3'))
    return checks


def source_checks(source, root, text=None):
    source = Path(source)
    checks = {}
    if source.parent.parent.name == 'hoc_lieu' and source.parent.name != 'd0':
        text = source.read_text('utf-8') if text is None else text
        checks.update(review_calendar_source_checks(text))
        checks.update(section_presentation_source_checks(text))
    if not enabled(source):
        if source.parent.parent.name == 'hoc_lieu' and source.parent.name not in LEGACY_PACKAGES:
            checks['presentation contract required for new package'] = False
        return checks
    text = source.read_text('utf-8') if text is None else text
    metadata = yaml.safe_load(text.split('---', 2)[1])
    title = metadata['title']
    data = yaml.safe_load((Path(root) / 'content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/_data/chuong_trinh.yml').read_text('utf-8'))
    package = next(p for p in data['packages'] if p['id'] == source.parent.name)
    lesson = text.split('## Bài học', 1)[1].split('## Luyện tập', 1)[0]
    activities = re.findall(r'^:::.*\.(?:zo-learning-task|zo-learning-example)[^\n]*', lesson, re.M)
    returns = re.findall(r'[^\n]*\[Xem đề bài\]\(#[^)]+\)[^\n]*', text)
    figures = BeautifulSoup(text, 'html.parser').select('figure[data-zo-role="context-illustration"]')
    def geometry_scale_matches(figure):
        scale = re.fullmatch(r'--figure-width: (\d+\.\d+)em', figure.get('style', ''))
        image = figure.find('img')
        if scale is None or image is None:
            return False
        svg_path = (source.parent / image['src']).resolve()
        if not svg_path.is_relative_to((source.parent / 'hinh').resolve()):
            return False
        svg = ET.parse(svg_path).getroot()
        width = svg.attrib['width'].removesuffix('pt')
        return (abs(float(scale[1]) - float(width) / 10) < 0.001
                or owned_graph_reading_width(svg_path, svg, image, float(scale[1])) is not None
                or retained_figure_reading_width(root, source, figure, svg_path, image, float(scale[1]))
                or normalized_geometry_width(root, source, svg_path, image, float(scale[1])))
    return {
        **checks,
        'presentation title has no dash': not re.search(r'[-–—]', title),
        'presentation has one title without subtitle': 'subtitle' not in metadata,
        'presentation summary explains content': package['summary'].strip(' .') != title.strip(' .'),
        'presentation activities use shared prose style': bool(activities) and all('.zo-lesson-activity' in a for a in activities),
        'presentation return actions are separate paragraphs': bool(returns) and all(re.fullmatch(r'\[Xem đề bài\]\(#[^)]+\)\.', line.strip()) for line in returns),
        'presentation geometry uses explicit reading scale': all('zo-geometry-figure' in f.get('class', []) and geometry_scale_matches(f) and f.find('figcaption') for f in figures),
    }


def html_checks(document, source):
    if not enabled(source):
        return {}
    reader = document.select_one('.reader-content')
    if reader is None:
        return {'presentation reader exists': False}
    activities = reader.select('#bai-hoc .zo-learning-task, #bai-hoc .zo-learning-example')
    returns = [a for a in reader.select('a[href]') if a.get_text(' ', strip=True) == 'Xem đề bài']
    figures = reader.select('figure[data-zo-role="context-illustration"]')
    return {
        'presentation HTML activities use shared prose style': all('zo-lesson-activity' in a.get('class', []) for a in activities),
        'presentation HTML return actions occupy own paragraph': all(a.parent.name == 'p' and a.parent.get_text(' ', strip=True).strip(' .') == 'Xem đề bài' for a in returns),
        'presentation HTML geometry captions and scale survive': all('zo-geometry-figure' in f.get('class', []) and f.find('figcaption') and '--figure-width:' in f.get('style', '') for f in figures),
    }


def require(checks):
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise ValueError('Course presentation: ' + ', '.join(failed))
