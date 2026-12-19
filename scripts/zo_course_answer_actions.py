"""Bind the same solution actions to every current and future course reader."""
from html import escape
import json
import re

from bs4 import BeautifulSoup

ASSETS = ('answer-actions.css', 'answer-actions.js')
TASK_PREFIX = r'Lời\s+giải\s+(?=Nhiệm\s+vụ\b)'
TASK_HEADING = re.compile(r'(<(?:summary|h[2-6])\b[^>]*>\s*)' + TASK_PREFIX, re.IGNORECASE)
OUTLINE_PREFIX = re.compile(r'^(\s*)' + TASK_PREFIX, re.IGNORECASE)


def solution_titles(text, reader=None):
    """Keep the task name in the solution heading and its own outline entry."""
    from zo_course_site_sections import Locations, replace_reader_attribute

    if reader is None:
        reader = BeautifulSoup(text, 'html.parser').select_one('.reader-content')
    if reader is None or reader.find(id='loi-giai') is None:
        return text
    outline = json.loads(reader.get('data-zo-contents', '[]'))

    def trim(items):
        for item in items:
            item['label'] = OUTLINE_PREFIX.sub(r'\1', item['label'])
            trim(item.get('children', ()))

    original = json.dumps(outline, ensure_ascii=False, separators=(',', ':'))
    for group in outline:
        if group['view'] == 'loi-giai':
            trim(group['items'])
    updated = json.dumps(outline, ensure_ascii=False, separators=(',', ':'))
    if updated != original:
        text = replace_reader_attribute(text, reader, 'data-zo-contents', updated)
    if not TASK_HEADING.search(text):
        return text
    start, end = Locations(text, ('loi-giai',)).spans['loi-giai']
    return text[:start] + TASK_HEADING.sub(r'\1', text[start:end]) + text[end:]


def inline_g02_formula(text):
    """Bring the old standalone formula into its question in existing reader HTML."""
    from zo_course_site_sections import Locations

    anchor = 'loi-giai-l06-cong-thuc'
    doc = BeautifulSoup(text, 'html.parser')
    formula = doc.find(id=anchor)
    if formula is None or formula.find_parent(id='l06') is not None:
        return text
    task = doc.find(id='l06')
    action = task.select_one(f'.answer-link a[href="#{anchor}"]') if task else None
    wrapper = formula.parent
    body = formula.select_one(':scope > .zo-block-body > p')
    if (action is None or body is None or formula.find_parent(id='loi-giai') is None
            or not wrapper.css.match('div.reading-region')
            or wrapper.find_all(recursive=False) != [formula]):
        raise ValueError('Unexpected R1-G02 formula or task layout')
    index = Locations(text, (anchor,))

    def offset(node):
        return index.lines[node.sourceline - 1] + node.sourcepos

    paragraph = re.compile(r'<p\b[^>]*>.*?</p>', re.S).match(text, offset(body))
    action_start = offset(action.find_parent(class_='answer-link'))
    action_end = text.index('</div>', action_start) + len('</div>')
    wrapper_end = re.compile(r'</details>\s*</div>').match(text, index.spans[anchor][1])
    if paragraph is None or wrapper_end is None or action_end >= offset(wrapper):
        raise ValueError('Could not locate the R1-G02 formula boundaries')
    disclosure = (f'<details id="{anchor}" class="zo-block zo-block-gray zo-learning-guidance" '
                  'data-zo-prompt-part="independent">\n'
                  f'<summary class="zo-block-title">{escape(action.get_text(strip=True))}</summary>\n'
                  f'{paragraph[0]}\n</details>')
    return (text[:action_start] + disclosure + text[action_end:offset(wrapper)] + text[wrapper_end.end():])


def bind(text, page, context):
    """Write the shared bindings before the reader's own scripts."""
    document = BeautifulSoup(text, 'html.parser')
    reader = document.select_one('.reader-content')
    if reader is None:
        return text
    text = solution_titles(text, reader)
    if page.parent.name == 'r1_g02':
        text = inline_g02_formula(text)
    links = ''.join(
        f'<link rel="stylesheet" href="{escape(context.rel(context.ASSETS / name, page), quote=True)}"/>'
        if name.endswith('.css') else
        f'<script defer="" src="{escape(context.rel(context.ASSETS / name, page), quote=True)}"></script>'
        for name in ASSETS
    )
    # Existing scoped refreshes use the same boundary as future full builds.
    start = '<!-- zo-answer-actions -->'
    end = '<!-- /zo-answer-actions -->'
    block = start + links + end
    if start in text:
        left, right = text.index(start), text.index(end) + len(end)
        return text[:left] + block + text[right:]
    if text.count('</head>') != 1:
        raise ValueError(f'Expected one reader head: {page}')
    return text.replace('</head>', block + '</head>', 1)


def refresh(site, report):
    """Project only the shared bindings onto the current canonical HTML."""
    from zo_course_site_sections import build_lock, digest, publish_changes

    context, root = site.c, site.ROOT
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Reader reports belong under _audit')
    protection_path = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'
    pages = [*(context.PAGES[key] for key in context.KEYS), context.FOUNDATION]

    def encode(value, before):
        text = json.dumps(value, ensure_ascii=False, indent=2) + '\n'
        return (text.replace('\n', '\r\n') if b'\r\n' in before else text).encode()

    with build_lock(root / '.quarto/course-site-sections.lock'):
        current_bytes = site.CURRENT.read_bytes()
        protection_bytes = protection_path.read_bytes()
        record = json.loads(current_bytes)
        protection = json.loads(protection_bytes)
        entries = {entry['path']: entry for entry in protection['files']}
        inputs = {}
        for page in pages:
            output = context.OUT / page
            before = output.read_bytes()
            if digest(before) != record['outputs'].get(page.as_posix()):
                raise ValueError(f'Reader differs from its current build record: {page}')
            inputs[page] = before
        changes = {}
        for page, before in inputs.items():
            output = context.OUT / page
            after = bind(before.decode('utf-8'), page, context).encode('utf-8')
            if b'<!-- zo-answer-actions -->' not in after:
                raise ValueError(f'Expected a course reader: {page}')
            if before != after:
                changes[output] = before, after
            record['outputs'][page.as_posix()] = digest(after)
            name = output.relative_to(root).as_posix()
            entries[name] = {'path': name, 'sha256': digest(after)}
        for name in ASSETS:
            output = context.ASSETS / name
            previous = output.read_bytes() if output.is_file() else None
            asset = output.relative_to(context.OUT).as_posix()
            if previous is not None and digest(previous) != record['assets'].get(asset):
                raise ValueError(f'Asset differs from its recorded output: {asset}')
            data = context.shared_interface_asset(name)
            changes[output] = previous, data
            hashed = digest(data)
            record['assets'][asset] = hashed
            relative = output.relative_to(root).as_posix()
            entries[relative] = {'path': relative, 'sha256': hashed}
        next_record = encode(record, current_bytes)
        relative = site.CURRENT.relative_to(root).as_posix()
        entries[relative] = {'path': relative, 'sha256': digest(next_record)}
        for source in (site.ROOT / 'scripts/zo_course_answer_actions.py', *(context.DESIGN / name for name in ASSETS)):
            relative = source.relative_to(root).as_posix()
            entries[relative] = {'path': relative, 'sha256': site.sha(source)}
        protection['files'] = [entries[name] for name in sorted(entries)]
        changes[site.CURRENT] = current_bytes, next_record
        changes[protection_path] = protection_bytes, encode(protection, protection_bytes)
        publish_changes(changes)
    result = {'readers_checked': len(pages), 'pages_updated': sum(path.suffix == '.html' for path in changes),
              'assets': list(ASSETS)}
    site.save(report, result)
    print(json.dumps(result, ensure_ascii=False))
