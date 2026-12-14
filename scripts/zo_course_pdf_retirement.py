"""Build only the unavailable-PDF panels on an already published course."""

import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

import zo_publish as publication

PAUSED_PDF_BODY = ('<div class="reading-region"><h2 data-anchor-id="tai-tai-lieu">Tải PDF</h2>'
                   '<p>Chuyên đề này chưa có PDF để tải.</p></div>')


def render_unavailable(source):
    document = BeautifulSoup(source, 'html.parser')
    panel = document.select_one('#tai-tai-lieu')
    if panel is None or panel.name != 'section' or not panel.select('a[href$=".pdf"]'):
        raise ValueError('Expected a published PDF download panel.')
    line_starts = [0, *(match.end() for match in re.finditer('\n', source))]
    opening = line_starts[panel.sourceline - 1] + panel.sourcepos
    start = source.index('>', opening) + 1
    end = start
    for _ in range(len(panel.find_all('section')) + 1):
        end = source.index('</section>', end + 1)
    source = source[:start] + PAUSED_PDF_BODY + source[end:]

    def annotate(match):
        link = match[0]
        return link.replace('>', ' aria-label="Tải PDF — Chưa có PDF">', 1).replace(
            '<span>Tải PDF</span>',
            '<span>Tải PDF<small style="display:block;font-weight:400">Chưa có PDF</small></span>',
        )

    updated, count = re.subn(r'<a\b[^>]*\bdata-view="tai-tai-lieu"[^>]*>.*?</a>', annotate, source, flags=re.S)
    if count != 1 or 'Chưa có PDF</small>' not in updated:
        raise ValueError('Expected one published Tải PDF navigation label.')
    return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public-tree', required=True, type=Path)
    parser.add_argument('--destination', required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    target = args.public_tree.resolve()
    destination = args.destination.resolve()
    if destination == target or target.is_relative_to(destination) or destination.is_relative_to(target):
        raise ValueError('The source public tree and the release checkout must be separate.')
    _, config = publication.load_config(root, 'publish_public.yml')
    if not config.get('course_pdfs_paused'):
        raise ValueError('Enable the PDF pause before building the unavailable panels.')
    before = publication.tree_manifest(target, True)
    retired = {name for name in before['files'] if publication.paused_course_pdf(name, config)}
    pages = {}
    assets = set()
    for name in sorted(path for path in before['files'] if path.endswith('.html')):
        links = publication.asset_dependencies(target, before, [name])
        if links & retired:
            pages[name] = render_unavailable((target/name).read_bytes().decode('utf-8'))
            assets |= links - retired
    if not pages:
        raise ValueError('No published reader pages link to retired PDFs.')
    docs = destination/'docs'
    publication.copy_manifest(target, docs, {'files': {name: before['files'][name] for name in assets}})
    for name, text in pages.items():
        output = docs/name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(text.encode('utf-8'))
    home = 'content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/_quy_trinh/ho_so'
    record = {'outputs': {name: publication.sha256(docs/name) for name in pages},
              'source_mode': 'PDF panel projection from the published HTML tree',
              'retired_course_pdfs': sorted(retired)}
    build_path = destination/home/'current_site_build.json'
    state = json.loads(build_path.read_bytes()) if build_path.is_file() else {}
    state.setdefault('outputs', {}).update(record['outputs'])
    state['pdf_retirement'] = record
    build_path.parent.mkdir(parents=True, exist_ok=True)
    publication.write_text_lf(build_path, json.dumps(state, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(record, ensure_ascii=False))


if __name__ == '__main__':
    main()
