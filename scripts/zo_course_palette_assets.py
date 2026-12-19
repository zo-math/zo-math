"""Project the course palette onto the current HTML without rebuilding its content."""

import json
import re
from urllib.parse import urlsplit

from zo_course_site_sections import build_lock, digest, publish_changes

STYLES = (
    'zo-colors.css', 'site.css', 'course-redesign.css', 'learning-redesign.css',
    'learning-format.css', 'nam-videos.css',
)
INLINE = {
    'index.html': ('style-home-opening', 'home-opening.css'),
    'chuyen-de.html': ('catalog-notes-style', 'catalog-notes.css'),
    'cach-hoc.html': ('guide-hub-style', 'guide-hub.css'),
}
LINK = re.compile(rb'(<link\b[^>]*\bhref=")([^"]+)("[^>]*>)')


def refresh(site, report):
    c, root = site.c, site.ROOT
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Course palette reports belong under _audit')
    manifest_path = root / c.HOME / '_quy_trinh/ban_dang_duyet.json'
    legacy = c.course_palette.LEGACY

    def encode(data):
        return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    def project_page(page, html):
        def link(match):
            url = urlsplit(match[2].decode('utf-8'))
            name = c.course_palette.legacy_name(url.path)
            if url.scheme or url.netloc or name is None:
                return match[0]
            original = (c.OUT / url.path.lstrip('/') if url.path.startswith('/')
                        else page.parent / url.path).resolve()
            if original.read_bytes() != (root / legacy[name]).read_bytes():
                raise ValueError(f'Legacy CSS differs from its canonical source: {original}')
            output = c.rel(c.ASSETS.relative_to(c.OUT) / name, page.relative_to(c.OUT))
            return match[1] + url._replace(path=output).geturl().encode('utf-8') + match[3]

        result = LINK.sub(link, html)
        if page.parent == c.OUT / c.HOME and page.name in INLINE:
            identifier, name = INLINE[page.name]
            expression = rb'(<style id="' + identifier.encode() + rb'">)(.*?)(</style>)'
            source = c.DESIGN / name
            raw = source.read_text('utf-8') if source.is_file() else None

            def inline(match):
                text = match[2].decode('utf-8') if raw is None else raw
                return match[1] + c.course_palette.page_style(name, text).encode('utf-8') + match[3]

            result, count = re.subn(expression, inline, result, flags=re.S)
            if count > 1 or (count == 0 and name == 'home-opening.css'):
                raise ValueError(f'Expected one embedded Home stylesheet: {page}')
        return result

    with build_lock(root / '.quarto/course-site-sections.lock'):
        prior = site.CURRENT.read_bytes()
        record = json.loads(prior)
        manifest_prior = manifest_path.read_bytes()
        manifest = json.loads(manifest_prior)
        entries = {entry['path']: entry for entry in manifest['files']}
        changes = {}
        assets_updated = []
        pages_updated = []
        pages_checked = []

        for name in (*STYLES, *legacy):
            path = c.ASSETS / name
            key = path.relative_to(c.OUT).as_posix()
            before = path.read_bytes() if path.is_file() else None
            if name == 'nam-videos.css':
                source = c.DESIGN / name
                if before is None and not source.is_file():
                    continue
                raw = source.read_text('utf-8') if source.is_file() else before.decode('utf-8')
                after = c.course_palette.page_style(name, raw).encode('utf-8')
            else:
                after = c.shared_interface_asset(name)
            if before != after:
                allowed = {record['assets'].get(key), entries.get(path.relative_to(root).as_posix(), {}).get('sha256')}
                if before is not None and digest(before) not in allowed:
                    raise ValueError(f'Course asset has unrecorded changes: {key}')
                changes[path] = before, after
                assets_updated.append(key)
            record['assets'][key] = digest(after)

        for page in sorted((c.OUT / c.BASE).rglob('*.html')):
            before = page.read_bytes()
            if b'course_site_2027/zo-colors.css' not in before:
                continue
            key = page.relative_to(c.OUT).as_posix()
            pages_checked.append(key)
            after = project_page(page, before)
            if before == after:
                continue
            allowed = {record['outputs'].get(key), entries.get(page.relative_to(root).as_posix(), {}).get('sha256')}
            if digest(before) not in allowed:
                raise ValueError(f'Course page has unrecorded changes: {key}')
            changes[page] = before, after
            pages_updated.append(key)
            if key in record['outputs']:
                record['outputs'][key] = digest(after)

        if not pages_checked:
            raise ValueError('No current Ôn toán 2027 pages found')
        palette_inputs = {c.course_palette.PALETTE_SOURCE, *legacy.values(),
                          c.course_palette.KIT / 'course-tables.css'}
        palette_inputs.update((c.DESIGN / name).relative_to(root) for _, name in INLINE.values()
                              if (c.DESIGN / name).is_file())
        palette_inputs.update((c.DESIGN / name).relative_to(root) for name in STYLES if (c.DESIGN / name).is_file())
        palette_inputs.add((c.DESIGN / 'course_palette.py').relative_to(root))
        record['course_palette'] = {path.as_posix(): site.sha(root / path) for path in sorted(palette_inputs)}
        changes[site.CURRENT] = prior, encode(record)
        authority = root / manifest['authority']
        entries[authority.relative_to(root).as_posix()] = {
            'path': authority.relative_to(root).as_posix(), 'sha256': site.sha(authority),
        }
        for path, checksum in record['course_palette'].items():
            entries[path] = {'path': path, 'sha256': checksum}
        for path, (_, after) in changes.items():
            name = path.relative_to(root).as_posix()
            entries[name] = {'path': name, 'sha256': digest(after)}
        manifest['files'] = [entries[name] for name in sorted(entries)]
        changes[manifest_path] = manifest_prior, encode(manifest)
        publish_changes(changes)

    result = {'pages_checked': len(pages_checked), 'pages_updated': pages_updated,
              'assets_updated': assets_updated, 'palette_source': c.course_palette.PALETTE_SOURCE.as_posix()}
    site.save(report, result)
    return result
