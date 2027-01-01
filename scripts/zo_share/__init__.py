"""Static sharing cards. Selection precedes reading lesson titles and illustrations."""
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
import posixpath
import re
from pathlib import Path

import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
DIR = Path(__file__).resolve().parent
ART = ROOT/'images/share'
INDEX = DIR/'images.json'
BASE = 'content/thpt/on_thi_toan_thpt/'
COURSE = BASE+'tot_nghiep_thpt/2027/'
TOPIC = BASE+'hoc_lieu/'
ORIGIN = 'https://zomath.vn/'
ESSAYS = {'diu_dang_va_gai_goc': 'essay', 'tien_thoai_nhip_nhang': 'essay2'}


@lru_cache
def selection():
    policy = yaml.safe_load((ROOT/'publish_public.yml').read_bytes())
    legacy = set(json.loads((DIR/'legacy.json').read_bytes()))
    if any(name.startswith((TOPIC, COURSE)) for name in legacy):
        raise ValueError('A legacy entry cannot open a course page')
    return legacy | set(policy['course_release_pages']) | set(policy['course_release_gateways'])


def image_key(name):
    if name == 'index.html':
        return 'home'
    if name.startswith(TOPIC) and re.fullmatch(r'r\d+_g\d+/index.html', name[len(TOPIC):]):
        return Path(name).parent.name
    if name.startswith((COURSE, TOPIC)) or name == BASE+'index.html':
        return 'course'
    return ESSAYS.get(Path(name).stem, 'about')


@lru_cache
def images():
    result = json.loads(INDEX.read_bytes())
    for key, name in result.items():
        data = (ART/name).read_bytes()
        if name != key+'-'+sha256(data).hexdigest()[:10]+'.png':
            raise ValueError('Unexpected share image hash: '+name)
    return result

# Preserve article bodies and all unrelated head bytes on a metadata-only refresh.
BLOCK = re.compile(r'<!--zo-share-->.*?<!--/zo-share-->', re.S)
DESCRIPTIONS = {
    'index.html': 'Ôn thi tốt nghiệp THPT với các chuyên đề, bài học, bài luyện tập và bài kiểm tra của ZO Math.',
    'chuyen-de.html': 'Chọn chuyên đề và bắt đầu tự học trong Ôn toán 2027.',
    'hanh-trinh-cua-nam.html': 'Cùng Nam nhìn lại những vướng mắc trong hành trình tự học Toán.',
    'da-luu.html': 'Trở lại những phần em đã đánh dấu trong Ôn toán 2027.',
    'cach-hoc.html': 'Cách tổ chức việc tự học với Ôn toán 2027.',
}
ALTS = {
    'home': 'Người đeo ba lô đỏ đi trên đường cong hướng về mặt trời.',
    'about': 'Biểu tượng Thốt trác của ZO Math với gà mẹ và gà con trong trứng.',
    'course': 'Con đường đỏ dẫn đến cánh cổng của Ôn toán 2027.',
    'essay': 'Tam giác Pascal minh họa các hệ số nhị thức.',
    'essay2': 'Các mốc lũy thừa của 2 trong bài Tiến thoái nhịp nhàng.',
    'r1_g01': 'Hai nhánh đồ thị gợi hai khả năng sau một điểm có tiếp tuyến nằm ngang.',
    'r3_g01': 'Các vectơ nối tiếp nhau và vectơ màu đỏ nối điểm đầu với điểm cuối.',
}


def description(name, head, text, key):
    if key.startswith('essay'):
        subtitle = re.search(r'<p class="subtitle lead">(.*?)</p>', text, re.S)
        if subtitle:
            return BeautifulSoup(subtitle[1], 'html.parser').get_text(' ', strip=True).rstrip('.')+'.'
    if name.startswith(COURSE):
        return DESCRIPTIONS.get(name[len(COURSE):], 'Hướng dẫn tự học trong Ôn toán 2027 của ZO Math.')
    if name == TOPIC+'d0/index.html':
        return 'Khảo sát kiến thức ban đầu để chọn nội dung cần ôn.'
    if name.startswith(TOPIC):
        if key == 'r1_g01':
            return 'Nếu đạo hàm bằng 0 tại một điểm, làm sao biết hàm số vẫn tăng qua điểm đó hay đổi chiều biến thiên?'
        question = re.search(r'<em>([^<>]{20,200}\?)</em>', text)
        if question:
            return BeautifulSoup(question[1], 'html.parser').get_text(strip=True)
        return 'Ôn lại kiến thức nền và thực hành cùng Ôn toán 2027.'
    info = head.select_one('meta[name="description"]')
    if info and info.get('content', '').strip() and not re.search(r'[\\$^{}]', info['content']):
        return info['content'].strip()
    return 'Học trong kỉ nguyên trí tuệ nhân tạo, học để tìm lại chính mình.'


def project(text, page):
    """Return an idempotent static head. Never derive metadata for held pages."""
    name = Path(page).as_posix()
    head, sep, rest = text.partition('</head>')
    if not sep:
        return text
    head = BLOCK.sub('', head)
    clean = head + sep + rest
    if name not in selection() or 'Trang này chưa phát hành' in head:
        return clean
    doc = BeautifulSoup(head, 'html.parser')
    if doc.select_one('meta[property^="og:"],meta[name^="twitter:"],link[rel=image_src]'):
        raise ValueError('Conflicting sharing metadata: '+name)
    title = re.sub(r' (?:·|–) ZO Math$', '', doc.title.get_text(' ', strip=True))
    title = title.removesuffix(' · HTML thử nghiệm')
    key = image_key(name)
    image = 'images/share/'+images()[key]
    canonical = doc.select_one('link[rel=canonical][href]')
    url = ORIGIN + name
    if canonical:
        if canonical['href'] not in (url, ORIGIN+name.removesuffix('index.html')):
            raise ValueError('Unexpected canonical URL: '+name)
        url = canonical['href']
    desc = ' '.join(description(name, doc, clean, key).split())
    alt = ALTS.get(key, 'Hình minh họa chuyên đề '+title+'.')
    meta = {'og:site_name': 'ZO Math', 'og:locale': 'vi_VN',
            'og:type': 'website' if key in ('about','course','home') else 'article',
            'og:url': url, 'og:title': title, 'og:description': desc,
            'og:image': ORIGIN+image, 'og:image:width': '1200', 'og:image:height': '630',
            'og:image:type': 'image/png', 'og:image:alt': alt,
            'twitter:card': 'summary_large_image', 'twitter:title': title,
            'twitter:description': desc, 'twitter:image': ORIGIN+image, 'twitter:image:alt': alt}
    # The relative link lets the existing dependency collectors carry exactly this PNG.
    rel = posixpath.relpath(image, posixpath.dirname(name))
    tags = ['<!--zo-share-->', f'<link href="{rel}" rel="image_src"/>']
    for field, value in meta.items():
        attr = 'property' if field.startswith('og:') else 'name'
        tags.append(f'<meta {attr}="{field}" content="{escape(value)}"/>')
    tags.append('<!--/zo-share-->')
    return head+'\n'.join(tags)+sep+rest


def assets():
    return {Path('images/share')/name: (ART/name).read_bytes() for name in images().values()}
