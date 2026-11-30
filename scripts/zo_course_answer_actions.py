"""Bind the same solution actions to every current and future course reader."""
from html import escape
import json

from bs4 import BeautifulSoup

ASSETS = ('answer-actions.css', 'answer-actions.js')


def bind(text, page, context, assets):
    """Write one pair of versioned bindings before the reader's own scripts."""
    document = BeautifulSoup(text, 'html.parser')
    if document.select_one('.reader-content') is None:
        return text
    links = ''.join(
        f'<link rel="stylesheet" href="{escape(context.rel(assets[name], page), quote=True)}"/>'
        if name.endswith('.css') else
        f'<script defer="" src="{escape(context.rel(assets[name], page), quote=True)}"></script>'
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


def install(context):
    return {name: context.versioned_asset(name, (context.DESIGN / name).read_bytes().replace(b'\r\n', b'\n'))
            for name in ASSETS}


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
        assets = install(context)
        changes = {}
        for page, before in inputs.items():
            output = context.OUT / page
            after = bind(before.decode('utf-8'), page, context, assets).encode('utf-8')
            if b'<!-- zo-answer-actions -->' not in after:
                raise ValueError(f'Expected a course reader: {page}')
            if before != after:
                changes[output] = before, after
            record['outputs'][page.as_posix()] = digest(after)
            name = output.relative_to(root).as_posix()
            entries[name] = {'path': name, 'sha256': digest(after)}
        for name in assets.values():
            output = context.OUT / name
            hashed = site.sha(output)
            record['assets'][name.as_posix()] = hashed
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
              'assets': [name.as_posix() for name in assets.values()]}
    site.save(report, result)
    print(json.dumps(result, ensure_ascii=False))
