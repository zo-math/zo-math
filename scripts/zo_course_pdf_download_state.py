"""Shared titles and freshness labels for course PDF download cards."""
import json
import re
from pathlib import Path
from unicodedata import normalize
import yaml
from zo_pdf_print_state import inspect_print_states


def apply_download_title(card, variant, editions=None, package=None):
    if editions is None and variant != 'student':
        return

    title = editions[variant] if editions is not None else 'Bản học sinh'
    card.select_one('.zo-pdf-title').string = title
    link = card.select_one('a[download]')
    link['aria-label'] = 'Tải PDF: ' + title
    if package is None:
        link['download'] = link['download'].replace('_hoc_va_bai_tap_', '_hoc_sinh_')
        return

    ascii_title = normalize('NFD', title.lower().replace('đ', 'd')).encode('ascii', 'ignore').decode('ascii')
    slug = re.sub(r'[^a-z0-9]+', '_', ascii_title).strip('_')
    link['download'] = f"{package['id']}_{slug}_v{package['candidate_version']}.pdf"


def apply(doc,root,package):
    for generated_note in doc.select('.prototype-note'):generated_note.decompose()
    package=Path(package);source=root/package/'index.qmd'
    config=yaml.safe_load((source.parent/'_quy_trinh/cau_hinh_san_xuat_qmd.yml').read_text(encoding='utf-8'))
    extensions = config['extensions']
    by_output = {definition['output']: variant for variant, definition in extensions['pdf_variants'].items()}
    editions = print_package = None
    if extensions.get('course_pdf_shell', {}).get('standard_edition_labels'):
        from zo_course_pdf_layout import PROFILE

        editions = json.loads((root / PROFILE).read_text('utf-8'))['edition_labels']
        print_package = yaml.safe_load((source.parent / '_quy_trinh/ho_so/index.yml').read_text('utf-8'))['package']
    cards=doc.select('#tai-tai-lieu .zo-pdf-card')
    names=[Path(card.select_one('a[download]')['href']).name for card in cards]
    if len(names)!=len(by_output) or set(names)!=set(by_output):
        raise ValueError('PDF cards must match every registered variant exactly once.')
    states=inspect_print_states(root,source)
    current=[]
    for card in cards:
        link=card.select_one('a[download]');name=Path(link['href']).name
        variant=by_output[name]
        apply_download_title(card, variant, editions, print_package)
        for role in card.select('.role'):
            if role.get_text(' ', strip=True) == 'TIỆN ÍCH · TẢI PDF':
                role.decompose()
        fresh=not states[variant]['errors']
        card['data-pdf-current']=str(fresh).lower()
        card['data-pdf-basis']=states[variant]['status']
        label=card.select_one('.zo-pdf-version-note')
        label.string='PDF đã cập nhật.' if fresh else 'PDF đang chờ cập nhật.'
        current.append(fresh)
    note=doc.select_one('#tai-tai-lieu .zo-pdf-current-note')
    if doc.select_one('#tai-tai-lieu #huong-dan-tai-pdf') is not None:
        if note is not None:
            note.decompose()
        return current
    if note is None:
        note=doc.new_tag('p',attrs={'class':'zo-pdf-current-note'})
        heading=doc.select_one('#tai-tai-lieu h2');heading.insert_after(note)
    note.string='Các bản PDF đã cập nhật từ cùng nguồn học liệu.' if all(current) else 'Bản có nhãn “đang chờ cập nhật” chưa dùng để xuất bản. Số trang được đọc từ từng tệp PDF.'
    old='Số trang được đọc từ các tệp PDF đang có; các bản PDF này chưa được đồng bộ với HTML mới.'
    for node in doc.select_one('#tai-tai-lieu').find_all(string=True):
        if old in str(node):
            node.replace_with(str(node).replace(old,'Số trang được đọc trực tiếp từ từng tệp PDF.'))
    return current
