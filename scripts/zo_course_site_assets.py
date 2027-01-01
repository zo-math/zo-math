"""Refresh shared non-content assets; refuse any other source or HTML drift."""
import json
import posixpath
import re
from datetime import datetime, timezone
from html import unescape
from pathlib import Path

ALLOWED = {
    'scripts/zo_course_site.py', 'scripts/zo_course_site_assets.py',
    'scripts/zo_html_preview.py', 'scripts/zo_site_views_dev.py',
    'scripts/zo_course_site_sources/app.js',
    'scripts/zo_course_site_sources/presence.js',
    'scripts/zo_course_site_sources/learning-format.css',
}


PAUSED_PDF_BODY = ('<div class="reading-region"><h2 data-anchor-id="tai-tai-lieu">Tải PDF</h2>'
                   '<p>Chuyên đề này chưa có PDF để tải.</p></div>')


def refresh_course_search(site, report):
    """Refresh local course records using the same extraction as publication."""
    from zo_course_site_sections import build_lock, publish_changes
    from zo_publish import load_config
    from zo_publish_course import course_search_records
    from zo_publish_course_html import course_pages
    from zo_publish_pages import merge_search_records

    root = site.ROOT
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Search index reports belong under _audit')
    _, config = load_config(root, 'publish_public.yml')
    docs = site.c.OUT
    index = docs / 'search.json'
    pages = course_pages()
    with build_lock(root / '.quarto/course-site-sections.lock'):
        before = index.read_bytes()
        old = json.loads(before)
        if not isinstance(old, list):
            raise ValueError('Expected a list in the local search index.')
        records = course_search_records(docs, pages, allow_body=True)
        merged = merge_search_records(old, records, pages, config)
        removed = {r['href'] for r in old} - {r['href'] for r in merged}
        if removed:
            raise ValueError('Search refresh would remove existing links: '+str(sorted(removed)[:5]))
        after = (json.dumps(merged, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        limit = config['size_exceptions'].get('search.json', config['default_max_file_size'])
        if len(after) > limit:
            raise ValueError(f'Local search index is {len(after)} bytes, exceeding {limit}.')
        if before != after:
            publish_changes({index: (before, after)})
    result = {'pages': len(pages), 'records': len(merged), 'previous_bytes': len(before),
              'bytes': len(after), 'limit_bytes': limit}
    site.save(report, result)
    print(json.dumps(result, ensure_ascii=False))


def pause_course_pdfs(site, report):
    """Retire only the static download panels and refresh the reader's policy."""
    from bs4 import BeautifulSoup
    from zo_course_site_sections import Locations, build_lock, digest, publish_changes

    root, context = site.ROOT, site.c
    if not context.pdf_downloads_paused():
        raise ValueError('Set course_pdfs_paused before refreshing the readers.')
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Asset reports belong under _audit')
    protection_path = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'
    policy_line = re.compile(rb'^  const pdfDownloadsPaused = [^\r\n]+;', re.M)

    def encode(value):
        return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    with build_lock(root / '.quarto/course-site-sections.lock'):
        record_bytes = site.CURRENT.read_bytes()
        record = json.loads(record_bytes)
        protection_bytes = protection_path.read_bytes()
        protection = json.loads(protection_bytes)
        changes = {}
        pages = []
        for key in context.KEYS:
            page = context.PAGES[key]
            output = context.OUT / page
            before = output.read_bytes()
            if b'zo-pdf-card' not in before:
                continue
            raw = before.decode('utf-8')
            start, end = Locations(raw, ['tai-tai-lieu']).spans['tai-tai-lieu']
            section = BeautifulSoup(raw[start:end], 'html.parser')
            if not section.select('.zo-pdf-card'):
                continue
            if record['outputs'][page.as_posix()] != digest(before):
                raise ValueError(f'HTML changed outside its recorded build: {page}')
            after = (raw[:start] + PAUSED_PDF_BODY + raw[end:]).encode('utf-8')
            changes[output] = before, after
            record['outputs'][page.as_posix()] = digest(after)
            pages.append(page.as_posix())

        script = context.ASSETS / 'app.js'
        key = script.relative_to(context.OUT).as_posix()
        before = script.read_bytes()
        if record['assets'][key] != digest(before):
            raise ValueError(f'Asset differs from its recorded output: {key}')
        replacement = policy_line.search(context.shared_interface_asset('app.js'))
        after, count = policy_line.subn(lambda _: replacement[0], before)
        if count != 1:
            raise ValueError('Expected one PDF policy in the current reader script.')
        record['assets'][key] = digest(after)
        changes[script] = before, after
        changes[site.CURRENT] = record_bytes, encode(record)
        hashes = {p.relative_to(root).as_posix(): digest(updated)
                  for p, (_, updated) in changes.items()}
        for entry in protection['files']:
            if entry['path'] in hashes:
                entry['sha256'] = hashes[entry['path']]
        changes[protection_path] = protection_bytes, encode(protection)
        publish_changes(changes)
    result = {'pages_updated': pages, 'asset': key, 'course_pdfs_paused': True}
    site.save(report, result)
    print(json.dumps(result, ensure_ascii=False))


def refresh_presence_copy(site, report):
    """Regenerate the canonical QR dialog script without touching page HTML."""
    return refresh_asset(site, report, 'presence.js', lambda _: site.c.presence_script())


def refresh_topic_cover_images(site, report):
    """Replace the bytes behind the current website cover URLs."""
    from html import escape
    from urllib.parse import unquote, urlsplit
    from bs4 import BeautifulSoup
    import yaml
    from zo_course_cover import WEBSITE_LIBRARY, website_cover_file
    from zo_course_site_sections import build_lock, digest, publish_changes

    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Asset reports belong under _audit')
    selection = root / WEBSITE_LIBRARY / 'manifest.json'
    protection = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'
    topics = context.OUT / context.HOME / 'chuyen-de.html'
    keys = set(yaml.safe_load(context.DATA.read_text('utf-8'))['program']['local_topic_catalog'])

    def encode(value):
        return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    def image_path(page, value):
        url = urlsplit(value)
        if url.scheme or url.netloc or not url.path:
            raise ValueError(f'Unexpected cover URL in {page.name}: {value}')
        return (page.parent / unquote(url.path)).resolve()

    with build_lock(root / '.quarto/course-site-sections.lock'):
        before = selection.read_bytes()
        bundle = json.loads(before)
        library = bundle['covers']
        if set(library) != keys or len(keys) != 59:
            raise ValueError('Website cover library must match all 59 topics')

        topics_before = topics.read_bytes()
        catalog = BeautifulSoup(topics_before.decode('utf-8'), 'html.parser')
        cards = catalog.select('.topic-card[data-course] .topic-art img')
        if len(cards) != len(keys) or {img.find_parent('article')['data-course'] for img in cards} != keys:
            raise ValueError('Current Chuyên đề must link to all 59 covers')

        routes, descriptions = {}, {}
        for img in cards:
            key = img.find_parent('article')['data-course']
            path = image_path(topics, img['src'])
            if path.parent != context.ASSETS / 'catalog-covers' or path.stem != key:
                raise ValueError(f'Topic card does not match the cover library: {key}')
            routes[path] = (key, '1x1')
            descriptions[img['src']] = library[key]['alt']

        sidebar_tag = re.compile(rb'(<img class="nav-course-cover"[^>]*\bsrc=")([^"]+)(")')
        reader_updates = {}
        sidebar_dir = context.ASSETS / 'sidebar-covers'
        # The sidebar has its own export. Other cover references retain the transparent variant.
        for key in sorted(keys):
            page = context.OUT / context.PAGES[key]
            html = page.read_bytes()
            matches = list(sidebar_tag.finditer(html))
            if len(matches) != 1:
                raise ValueError(f'Current reader is missing its cover: {key}')
            match = matches[0]
            path = image_path(page, match[2].decode('utf-8'))
            if path.parent not in {context.ASSETS / 'covers', sidebar_dir} or path.stem != key:
                raise ValueError(f'Current reader has an unexpected cover: {key}')
            if library[key].get('sidebar_export'):
                destination = sidebar_dir / f'{key}.svg'
                href = context.rel(destination.relative_to(context.OUT), context.PAGES[key]).encode('utf-8')
                reader_updates[page] = html, html[:match.start(2)] + href + html[match.end(2):]
                routes[destination] = (key, 'sidebar')
            else:
                routes[path] = (key, '16x9')
        for page in context.OUT.rglob('*.html'):
            for key, suffix in re.findall(r'course_site_2027/covers/([a-z0-9_]+)(\.(?:png|svg))\b', page.read_text('utf-8')):
                if key in keys:
                    routes[context.ASSETS / 'covers' / (key + suffix)] = (key, '16x9')

        bundle['website'] = {'active': True}
        total, previous_bytes, new_bytes = 0, 0, 0
        changes = {selection: (before, encode(bundle))}
        current_bytes = site.CURRENT.read_bytes()
        protection_bytes = protection.read_bytes()
        current = json.loads(current_bytes)
        protected = json.loads(protection_bytes)
        protections = {entry['path']: entry for entry in protected['files']}
        updated_hashes = {}

        def update_description(match):
            tag = match[0]
            src = re.search(r'\bsrc="([^"]+)"', tag)
            if not src or src[1] not in descriptions:
                return tag
            alt = escape(descriptions[src[1]], quote=True)
            tag, count = re.subn(r'\balt="[^"]*"', lambda _: f'alt="{alt}"', tag)
            if count != 1:
                raise ValueError(f'Topic card requires one image description: {src[1]}')
            return tag

        topics_after = re.sub(r'<img\s[^>]*>', update_description, topics_before.decode('utf-8')).encode('utf-8')
        if topics_after != topics_before:
            changes[topics] = (topics_before, topics_after)
            current['outputs'][topics.relative_to(context.OUT).as_posix()] = digest(topics_after)
            updated_hashes[topics.relative_to(root).as_posix()] = digest(topics_after)
        for page, (old, new) in reader_updates.items():
            if old != new:
                name = page.relative_to(context.OUT).as_posix()
                if current['outputs'].get(name) != digest(old):
                    raise ValueError(f'HTML differs from its recorded output: {name}')
                changes[page] = old, new
                current['outputs'][name] = digest(new)
                updated_hashes[page.relative_to(root).as_posix()] = digest(new)
        for path, (key, ratio) in sorted(routes.items()):
            source = website_cover_file(root, key, ratio, path.suffix, library)
            old = path.read_bytes() if path.exists() else None
            new = source.read_bytes()
            path.parent.mkdir(parents=True, exist_ok=True)
            changes[path] = (old, new)
            current['assets'][path.relative_to(context.OUT).as_posix()] = digest(new)
            updated_hashes[path.relative_to(root).as_posix()] = digest(new)
            updated_hashes[source.relative_to(root).as_posix()] = digest(new)
            total += old != new
            previous_bytes += len(old or b'')
            new_bytes += len(new)
        after = encode(current)
        changes[site.CURRENT] = (current_bytes, after)
        updated_hashes[site.CURRENT.relative_to(root).as_posix()] = digest(after)
        updated_hashes[selection.relative_to(root).as_posix()] = digest(changes[selection][1])
        authority = root / protected['authority']
        updated_hashes[authority.relative_to(root).as_posix()] = digest(authority.read_bytes())
        for name, sha in updated_hashes.items():
            if name not in protections:
                protections[name] = {'path': name, 'sha256': sha}
                protected['files'].append(protections[name])
            else:
                protections[name]['sha256'] = sha
        changes[protection] = (protection_bytes, encode(protected))
        publish_changes(changes)

    result = {'topics': len(keys), 'website_images': len(routes), 'files_replaced': total,
              'previous_bytes': previous_bytes, 'new_bytes': new_bytes,
              'reader_pages_updated': sum(old != new for old, new in reader_updates.values()),
              'HTML_unchanged': topics_after == topics_before and not any(old != new for old, new in reader_updates.values())}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_bytes(encode(result))
    print(json.dumps(result, ensure_ascii=False))


def refresh_shared_interface(site, report, *, sidebar_covers_only=False, appearance_only=False):
    """Update the shared assets and retire old HTML bindings without rendering content."""
    from zo_course_site_sections import build_lock, digest, publish_changes
    from zo_publish_course_html import course_pages
    from zo_course_site_sources.build import (
        APPEARANCE_ICON, READER_NAV_ICONS, course_switcher, course_switcher_groups, course_switcher_trigger, icon,
        sidebar_identity,
    )

    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Asset reports belong under _audit')
    names = ('learning-redesign.css',) if sidebar_covers_only else context.SHARED_INTERFACE_ASSETS
    if appearance_only:
        names = ('course-redesign.css', 'presence.js')
    stems = '|'.join(re.escape(Path(name).stem) for name in names if name.endswith(('.css', '.js')))
    old_binding = re.compile(
        rb'(<(?:link|script)\b[^<>]*?\b(?:href|src)="[^"<>]*?/assets/course_site_2027/)'
        + rb'(' + stems.encode() + rb')\.[0-9a-f]{16}(\.(?:css|js))(")'
    )
    appearance_icon = re.compile(
        rb'(<button\b[^<>]*\bdata-open-presence="appearance"[^<>]*>\s*)'
        rb'<svg\b[^<>]*>.*?</svg>(\s*</button>)', re.DOTALL
    )
    appearance_markup = icon(APPEARANCE_ICON).encode('utf-8')
    reader_nav = re.compile(rb'<nav\b[^<>]*\bclass="lesson-nav"[^<>]*>.*?</nav>', re.DOTALL)
    reader_scroll_content = re.compile(
        rb'(<nav\b[^<>]*\bclass="lesson-nav"[^<>]*>.*?</nav>\s*'
        rb'<details\b[^<>]*\bclass="course-switcher"[^<>]*>.*?</details>)'
        rb'(?=\s*</div>\s*</aside>)', re.DOTALL
    )
    old_switcher = re.compile(
        rb'<details\b[^<>]*\bclass="course-switcher"[^<>]*>\s*<summary>.*?</summary>\s*'
        rb'<nav\b[^<>]*>(.*?)</nav>\s*</details>', re.DOTALL
    )
    switcher_list = re.compile(
        rb'(<nav\b[^<>]*\bclass="course-switcher-list"[^<>]*>)(.*?)'
        rb'(<p\b[^<>]*\bclass="course-switcher-empty"[^<>]*>.*?</p>\s*</nav>)', re.DOTALL
    )
    switcher_trigger = re.compile(
        rb'<a\b(?=[^<>]*\bclass="[^"]*\bcourse-switcher-trigger\b[^"]*")'
        rb'[^<>]*\bhref="([^"]+)"[^<>]*>.*?</a>', re.DOTALL
    )
    cover_tag = rb'(?:<img class="nav-course-cover"[^>]*>\s*)?'
    sidebar_title = rb'<strong>(?P<visible_title>[^<]*)</strong>'
    identity_block = (rb'(?:<div class="nav-course-identity"\s+[^>]*?aria-label="(?P<cover_title>[^"]*)"[^>]*>\s*'
                      + cover_tag + rb'</div>|<div class="nav-course-identity">\s*' + cover_tag
                      + rb'<strong>(?P<old_title>[^<]*)</strong>\s*</div>|' + cover_tag + sidebar_title + rb')')
    reader_title = re.compile(rb'(<div class="nav-course">\s*' + identity_block + rb')(?P<tail>\s*</div>)', re.DOTALL)
    reader_icon = re.compile(
        rb'(<a\b[^<>]*\bdata-view="([^"]+)"[^<>]*>\s*)<svg\b[^<>]*>.*?</svg>', re.DOTALL
    )
    reader_markup = {view.encode(): icon(name).encode('utf-8') for view, name in READER_NAV_ICONS.items()}
    manifest_path = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'
    pages = [context.PAGES[key].as_posix() for key in context.KEYS] if sidebar_covers_only else course_pages()

    material_pages = set()
    if appearance_only:
        from bs4 import BeautifulSoup
        from zo_course_site_sources.build import appearance_panel
        from zo_course_site_sources.course_materials import DIRECTORY

        # Match the final shell's markup, retaining all bytes outside the picker.
        palette = BeautifulSoup(appearance_panel(), 'html.parser').fieldset.encode()
        fieldset = re.compile(rb'<fieldset class="theme-options">.*?</fieldset>', re.DOTALL)
        material_pages = {p.relative_to(context.OUT).as_posix()
                          for p in (context.OUT / DIRECTORY).rglob('*.html')}
        pages = sorted(set(pages) | material_pages)

    def update_sidebar_header(before, page, record):
        from bs4 import BeautifulSoup

        data = BeautifulSoup(before, 'html.parser', parse_only=page_data_tag).select_one('#page-data')
        if data is None:
            raise ValueError(f'Missing reader data: {page}')
        course = json.loads(data.get_text())['course']
        cover = course['cover']
        destination = context.ASSETS / 'sidebar-covers' / f"{course['id']}.svg"
        if destination.relative_to(context.OUT).as_posix() in record['assets']:
            cover = context.rel(destination.relative_to(context.OUT), page.relative_to(context.OUT))
        image = (page.parent / cover).resolve()
        if image.parent not in {context.ASSETS / 'covers', context.ASSETS / 'sidebar-covers'} or not image.is_file():
            raise ValueError(f'Expected an existing cover for {page.name}: {cover}')
        asset = image.relative_to(context.OUT).as_posix()
        if record['assets'].get(asset) != digest(image.read_bytes()):
            raise ValueError(f'Cover differs from its recorded output: {asset}')
        head = rb'(<div class="nav-course">\s*)' + identity_block
        after, count = re.subn(
            head, lambda match: match[1] + sidebar_identity(cover, unescape(next(
                title for title in match.groupdict().values() if title is not None
            ).decode())).encode(),
            before, flags=re.DOTALL,
        )
        if count != 1:
            raise ValueError(f'Expected one reader sidebar title: {page}')
        if course['id'] == 'd0':
            return after
        after, count = switcher_trigger.subn(
            lambda trigger: course_switcher_trigger(unescape(trigger[1].decode('utf-8'))).encode('utf-8'), after,
        )
        if count != 1:
            raise ValueError(f'Expected one reader topic switcher: {page}')
        return after

    if sidebar_covers_only:
        from bs4 import SoupStrainer
        from zo_course_site_sections import section_style

        page_data_tag = SoupStrainer('script', id='page-data')

    def encoded_json(data, before):
        value = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        return (value.replace('\n', '\r\n') if b'\r\n' in before else value).encode('utf-8')

    def update_reader_icons(match):
        nav = match[0]
        result, count = reader_icon.subn(lambda link: link[1] + reader_markup[link[2]], nav)
        if count != nav.count(b'data-view="'):
            raise ValueError('Expected an SVG for each sidebar link')
        return result

    with build_lock(root / '.quarto/course-site-sections.lock'):
        record_bytes = site.CURRENT.read_bytes()
        record = json.loads(record_bytes)
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
        changes = {}
        entries = {entry['path']: entry for entry in manifest['files']}
        assets = []
        updated = []
        protected_baselines = []
        for name in names:
            output = context.ASSETS / name
            asset = output.relative_to(context.OUT).as_posix()
            before = output.read_bytes() if output.is_file() else None
            if (digest(before) if before is not None else None) != record['assets'].get(asset):
                raise ValueError(f'Asset differs from its recorded output: {asset}')
            after = context.shared_interface_asset(name)
            if sidebar_covers_only:
                style = section_style(after, 'reader-sidebar-covers')
                if not style:
                    raise ValueError('Missing reader sidebar cover styles')
                old_style = section_style(before, 'reader-sidebar-covers')
                after = before.replace(old_style, style, 1) if old_style else before + b'\n' + style + b'\n'
            if after != before:
                changes[output] = before, after
                assets.append(asset)
            record['assets'][asset] = digest(after)
        for name in pages:
            output = context.OUT / name
            before = output.read_bytes()
            if name not in material_pages and digest(before) != record['outputs'].get(name):
                # A protected partial render can be newer than its last full-page
                # receipt. Only a picker refresh may use those exact protected bytes.
                entry = entries.get(output.relative_to(root).as_posix(), {})
                if not (appearance_only and name in record.get('pending_pages', {})
                        and digest(before) == entry.get('sha256')):
                    raise ValueError(f'HTML differs from its recorded output: {name}')
                protected_baselines.append(name)
            if appearance_only or sidebar_covers_only:
                if appearance_only:
                    after, count = fieldset.subn(lambda _: palette, before)
                    if count != 1 or b'/presence.js' not in before or b'/course-redesign.css' not in before:
                        raise ValueError(f'Expected one shared appearance picker: {name}')
                else:
                    after = update_sidebar_header(before, output, record)
                if after != before:
                    changes[output] = before, after
                    if name not in material_pages:
                        record['outputs'][name] = digest(after)
                    updated.append(name)
                continue
            after = old_binding.sub(rb'\g<1>\g<2>\g<3>\g<4>', before)
            # The first paint must show the canonical icon before the shared script loads.
            after, icon_count = appearance_icon.subn(lambda match: match[1] + appearance_markup + match[2], after)
            if icon_count != 1:
                raise ValueError(f'Expected one appearance button with an SVG: {name}')
            after = reader_nav.sub(update_reader_icons, after)
            if reader_nav.search(after) and b'id="reader-nav-scroll"' not in after:
                after, nav_count = reader_scroll_content.subn(
                    rb'<div class="nav-scroll" id="reader-nav-scroll">\g<1></div>', after
                )
                if nav_count != 1:
                    raise ValueError(f'Expected one reader sidebar to wrap: {name}')
            # D0 is a diagnostic tool, with no lesson switcher to migrate.
            topic_reader = reader_nav.search(after) and name != context.PAGES['d0'].as_posix()
            if topic_reader and b'id="course-switcher"' not in after:
                old_menus = list(old_switcher.finditer(after))
                if len(old_menus) != 1:
                    raise ValueError(f'Expected one existing course list: {name}')
                menu = old_menus[0]
                target = posixpath.relpath((context.HOME / 'chuyen-de.html').as_posix(), Path(name).parent.as_posix())
                switcher = course_switcher(menu[1].decode('utf-8'), target).encode('utf-8')
                after = after[:menu.start()] + after[menu.end():]
                after, title_count = reader_title.subn(lambda match: match[1] + switcher + match['tail'], after)
                if title_count != 1:
                    raise ValueError(f'Expected one reader title for the course switcher: {name}')
            if topic_reader:
                after, count = switcher_list.subn(
                    lambda menu: menu[1] + course_switcher_groups(menu[2].decode('utf-8')).encode('utf-8') + menu[3],
                    after,
                )
                if count != 1:
                    raise ValueError(f'Expected one course selector list: {name}')
                after, count = switcher_trigger.subn(
                    lambda trigger: course_switcher_trigger(unescape(trigger[1].decode('utf-8'))).encode('utf-8'),
                    after,
                )
                if count != 1:
                    raise ValueError(f'Expected one course selector trigger: {name}')
            if after != before:
                changes[output] = before, after
                record['outputs'][name] = digest(after)
                updated.append(name)
        if changes:
            for path, (_, after) in changes.items():
                name = path.relative_to(root).as_posix()
                entries[name] = {'path': name, 'sha256': digest(after)}
            # Preserve the per-page source baselines. Asset refresh cannot verify pending QMD.
            next_record = encoded_json(record, record_bytes)
            name = site.CURRENT.relative_to(root).as_posix()
            entries[name] = {'path': name, 'sha256': digest(next_record)}
            manifest['files'] = [entries[name] for name in sorted(entries)]
            manifest['updated_at'] = datetime.now(timezone.utc).isoformat()
            changes[site.CURRENT] = record_bytes, next_record
            changes[manifest_path] = manifest_bytes, encoded_json(manifest, manifest_bytes)
            publish_changes(changes)
    result = {'pages_checked': len(pages), 'pages_updated': updated, 'assets_updated': assets}
    if appearance_only:
        result.update(material_pages=len(material_pages), protected_baselines=protected_baselines)
    site.save(report, result)
    print(json.dumps(result, ensure_ascii=False))


def refresh_interface_section(site, report, layout):
    """Apply one declared style or script section without adopting other changes."""
    from zo_course_site_sections import SECTION_ASSETS, section_style

    if layout == 'appearance-canvas-options':
        # The same options are present before JavaScript loads and after it runs.
        return refresh_shared_interface(site, report, appearance_only=True)
    names = SECTION_ASSETS.get(layout, ())
    if len(names) != 1 or not names[0].endswith(('.css', '.js')):
        raise ValueError(f'Expected one interface asset for the selected section: {layout}')
    name = names[0]

    def render(before):
        source = site.c.shared_interface_asset(name)
        current = section_style(source, layout)
        if not current:
            raise ValueError(f'Missing interface section: {layout}')
        old = section_style(before, layout)
        if not old and layout == 'course-tooltip-behavior':
            start = before.index(b'  const iconControls =')
            end = before.index(b'  const clean =', start)
            return before[:start] + current + b'\n\n' + before[end:]
        if not old and layout == 'activity-outline':
            start = before.index(b'  function rebuildOutline(')
            end = before.index(b'  let disclosureReloadGuard;', start)
            return before[:start] + current + b'\n' + before[end:]
        if not old and layout == 'reader-recent-position':
            start = before.index(b"  window.addEventListener('scroll', () => {\n    fitOutline();")
            end = before.index(b"  origin = history.state?.zoOrigin || null;", start)
            return before[:start] + current + b'\n' + before[end:]
        if not old and layout == 'reader-lesson-entry':
            start = before.index(b'    const warmupAnswer =')
            end = before.index(b'    requestAnimationFrame(', start)
            return before[:start] + current + b'\n' + before[end:]
        if not old and layout == 'reader-page-navigation':
            start = before.index(b'  const pageNavigation = document.createElement(')
            end = before.index(b'/* zo-section-style activity-outline */', start)
            return before[:start] + current + b'\n' + before[end:]
        if not old and layout == 'journal-detail-disclosure':
            start = before.index(b"  if (assembleLegacyOverview && root.dataset.r1Code === 'R7-G04') {")
            return before[:start] + current + b'\n' + before[start:]
        if not old and layout == 'reader-plain-solution-returns':
            start = before.index(b'  if (solutionsWithInlineReturn) {')
            return before[:start] + current + b'\n' + before[start:]
        return before.replace(old, current, 1) if old else before + b'\n' + current + b'\n'

    return refresh_asset(site, report, name, render)


def refresh_asset(site, report, name, render):
    from zo_course_site_sections import build_lock, digest, publish_changes

    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Asset reports belong under _audit')
    target = context.ASSETS / name
    asset = target.relative_to(context.OUT).as_posix()
    manifest = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'

    def encode(data):
        return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

    with build_lock(root / '.quarto/course-site-sections.lock'):
        before = target.read_bytes()
        current_bytes = site.CURRENT.read_bytes()
        record = json.loads(current_bytes)
        if digest(before) != record['assets'].get(asset):
            raise ValueError(f'Asset differs from its recorded output: {asset}')
        after = render(before)
        record['assets'][asset] = digest(after)
        manifest_bytes = manifest.read_bytes()
        protection = json.loads(manifest_bytes)
        paths = {target.relative_to(root).as_posix(): digest(after),
                 site.CURRENT.relative_to(root).as_posix(): digest(encode(record))}
        for entry in protection['files']:
            if entry['path'] in paths:
                entry['sha256'] = paths.pop(entry['path'])
        if paths:
            raise ValueError('Missing asset or current build in the protection manifest')
        publish_changes({target: (before, after),
                         site.CURRENT: (current_bytes, encode(record)),
                         manifest: (manifest_bytes, encode(protection))})
    report.parent.mkdir(parents=True, exist_ok=True)
    result = {'asset': asset, 'sha256': digest(after), 'updated': before != after, 'HTML_unchanged': True}
    report.write_bytes(encode(result))
    print(json.dumps(result, ensure_ascii=False))


def refresh_reader_catalog(site, source):
    """Update navigation and its data without rendering content."""
    from zo_course_site_sections import build_lock
    from zo_course_site_protection import refresh

    root, context = site.ROOT, site.c
    page = source.with_suffix('.html')
    name = page.as_posix()
    config = source.parent / 'giao_dien/html.json'
    allowed = {'scripts/zo_course_site.py', 'scripts/zo_course_site_assets.py',
               'scripts/zo_course_site_sources/context.py',
               'scripts/zo_course_site_sources/README.md', config.as_posix()}
    with build_lock(root/'.quarto/course-site-sections.lock'):
        prior = json.loads(site.CURRENT.read_text('utf-8'))
        _, current, pending, _ = site.scope_state(prior)
        if set(pending.get(name, [])) - allowed:
            raise ValueError(f'Other reader inputs changed: {pending[name]}')
        target = context.OUT / page
        if site.sha(target) != prior['outputs'].get(name):
            raise ValueError(f'Expected the verified current HTML: {name}')
        before = target.read_bytes()
        after = context.limit_reader_catalog(before.decode('utf-8'), page).encode('utf-8')
        target.write_bytes(after)
        try:
            result = site.local_check([target])
            if result['failures']:
                raise ValueError(str(result['failures']))
        except Exception:
            target.write_bytes(before)
            raise
        prior['inputs'] = site.live_inputs()
        prior['outputs'][name] = site.sha(target)
        prior['page_inputs'][name] = current[name]
        prior['pending_pages'] = {key: reasons for key, reasons in pending.items() if key != name}
        site.save(site.CURRENT, prior)
        refresh(root, context, prior)
        return result


def refresh_reader_nav_labels(site, report):
    """Project shared navigation and reader labels into the current course."""
    from zo_course_site_sections import build_lock, digest, publish_changes
    from zo_course_site_sources import build

    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Reader label reports belong under _audit')
    nav = re.compile(rb'<nav\b[^>]*\bclass="lesson-nav"[^>]*>.*?</nav>', re.DOTALL)
    label = re.compile(rb'<span class="nav-label">([^<]*)</span>')
    full_text = re.compile(rb'(<a\b[^>]*data-view="toan-van"[^>]*>.*?<span>)[^<]*(</span>\s*</a>)', re.DOTALL)
    app_binding = re.compile(rb'(<script\b[^>]*\bsrc=")([^"]*/app(?:\.[0-9a-f]{16})?\.js)(")')
    app_label = re.compile(rb"'toan-van':'[^']*'")
    title = build.FULL_TEXT_LABEL.encode()
    runtime_source = context.DESIGN / 'app.js'
    runtime_name = runtime_source.relative_to(root).as_posix()
    manifest_path = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'
    source = Path(build.__file__).resolve()
    source_name = source.relative_to(root).as_posix()

    def encode(record, previous):
        value = json.dumps(record, ensure_ascii=False, indent=2) + '\n'
        return (value.replace('\n', '\r\n') if b'\r\n' in previous else value).encode()

    with build_lock(root / '.quarto/course-site-sections.lock'):
        record_bytes = site.CURRENT.read_bytes()
        record = json.loads(record_bytes)
        old_source = record['inputs'][source_name]
        new_source = site.sha(source)
        old_runtime_source = record['inputs'][runtime_name]
        new_runtime_source = site.sha(runtime_source)
        changes = {}
        bindings = {}
        updated = []
        unverified = {}
        for key in context.KEYS:
            name = context.PAGES[key].as_posix()
            file = context.OUT / name
            before = file.read_bytes()
            recorded = record['outputs'].get(name)
            if not recorded or b'data-zo-course-site=' not in before:
                raise ValueError(f'Expected current course HTML: {name}')
            actual = digest(before)
            if actual != recorded:
                unverified[name] = {'recorded': recorded, 'before': actual}
            current = list(nav.finditer(before))
            if len(current) != 1:
                raise ValueError(f'Expected one lesson navigation: {name}')
            expected = nav.search(build.side_nav({'id': key, 'title': '', 'has_pdf': False}, []).encode())
            labels = label.findall(expected[0])
            spans = list(label.finditer(current[0].group()))
            if len(spans) != len(labels):
                raise ValueError(f'Reader group structure differs: {name}')
            after_nav = current[0].group()
            for item, text in reversed(list(zip(spans, labels))):
                start, end = item.span(1)
                after_nav = after_nav[:start] + text + after_nav[end:]
            after_nav, count = full_text.subn(lambda match: match[1] + title + match[2], after_nav)
            if count != 1:
                raise ValueError(f'Expected one full-text navigation link: {name}')
            after = before[:current[0].start()] + after_nav + before[current[0].end():]

            scripts = list(app_binding.finditer(after))
            if len(scripts) != 1:
                raise ValueError(f'Expected one reader script: {name}')
            script, = scripts
            previous = (file.parent / script[2].decode()).resolve()
            if previous.parent != context.ASSETS.resolve():
                raise ValueError(f'Unexpected reader script: {previous}')
            if previous not in bindings:
                prior = previous.read_bytes()
                asset = previous.relative_to(context.OUT).as_posix()
                if digest(prior) != record['assets'].get(asset):
                    raise ValueError(f'Reader script differs from its recorded output: {asset}')
                payload, count = app_label.subn(b"'toan-van':'" + title + b"'", prior)
                if count != 1:
                    raise ValueError(f'Expected one full-text runtime label: {asset}')
                if previous.name != 'app.js':
                    raise ValueError('Refresh the shared interface before updating reader labels')
                if payload != prior:
                    changes[previous] = prior, payload
                record['assets'][asset] = digest(payload)
                bindings[previous] = True
            if after != before:
                changes[file] = before, after
                record['outputs'][name] = digest(after)
                updated.append(name)
        if changes:
            record['inputs'][source_name] = new_source
            record['inputs'][runtime_name] = new_runtime_source
            for page, inputs in record['page_inputs'].items():
                if page not in unverified:
                    if inputs.get(source_name) == old_source:
                        inputs[source_name] = new_source
                    if inputs.get(runtime_name) == old_runtime_source:
                        inputs[runtime_name] = new_runtime_source
            record['pending_pages'] = site.scope_state(record)[2]
            record['reader_nav_labels'] = {'pages_updated': updated, 'prior_html_mismatches': unverified}
            changes[site.CURRENT] = record_bytes, encode(record, record_bytes)
            manifest_bytes = manifest_path.read_bytes()
            manifest = json.loads(manifest_bytes)
            entries = {item['path']: item for item in manifest['files']}
            protected = {file: after for file, (_, after) in changes.items()}
            protected.update({source: source.read_bytes(), runtime_source: runtime_source.read_bytes()})
            for file, content in protected.items():
                name = file.relative_to(root).as_posix()
                entries[name] = {'path': name, 'sha256': digest(content)}
            manifest['files'] = [entries[name] for name in sorted(entries, key=Path)]
            manifest['updated_at'] = datetime.now(timezone.utc).isoformat()
            changes[manifest_path] = manifest_bytes, encode(manifest, manifest_bytes)
            publish_changes(changes)
    result = {'readers_checked': len(context.KEYS), 'pages_updated': updated, 'prior_html_mismatches': unverified}
    report.parent.mkdir(parents=True, exist_ok=True)
    site.save(report, result)
    print(f"Reader navigation labels: {len(updated)} updated, {len(context.KEYS)} checked")

def apply(site, report):
    root, context = site.ROOT, site.c
    prior = json.loads(site.CURRENT.read_text('utf-8'))
    current = site.live_inputs()
    changed = {p for p in set(current) | set(prior['inputs']) if current.get(p) != prior['inputs'].get(p)}
    if not changed <= ALLOWED:
        raise ValueError('Non-asset source changes require normal render: '+str(sorted(changed-ALLOWED)))
    pending = site.scope_state(prior)[2]
    unrendered = {name for causes in pending.values() for name in causes} - ALLOWED
    if unrendered:
        raise ValueError('Previously pending content requires normal render: '+str(sorted(unrendered)))
    for name, digest in prior['outputs'].items():
        if site.sha(context.OUT/name) != digest:
            raise ValueError('HTML changed: '+name)
    for name, digest in prior['assets'].items():
        if site.sha(context.OUT/name) != digest:
            raise ValueError('Previous asset changed outside builder: '+name)
    # No HTML is parsed, rewritten or adopted as native render input.
    site.install_assets()
    from zo_course_site_output import normalize_lines
    normalized=normalize_lines(root,context.OUT,[p for p in context.ASSETS.rglob('*') if p.is_file()])
    from zo_course_site_scope import page_inputs
    record = dict(prior, inputs=current)
    record['page_inputs'] = page_inputs(root, context, current, site.catalog_metadata(), prior['table_profiles'])
    record['pending_pages'] = {}
    record['assets'] = {p.relative_to(context.OUT).as_posix():site.sha(p) for p in context.ASSETS.rglob('*') if p.is_file()}
    record['shared_asset_refresh'] = {'at':datetime.now(timezone.utc).isoformat(),'changed':sorted(changed),'HTML_unchanged':True,'normalized_asset_line_endings':normalized}
    site.save(site.CURRENT, record)
    from zo_course_site_protection import refresh
    refresh(root, context, record)
    site.save(root/report, record['shared_asset_refresh'])
    print('Shared assets refreshed; all existing HTML preserved')
    return 0


def refresh_practice_stage_headings(site, pages, report, *, activity_titles=False, table_accessibility=False):
    """Repair a verified local reader baseline without replacing task content."""
    from bs4 import BeautifulSoup
    from zo_course_reading_regions import ACTIVITY_TITLE, project_activity_titles, separate_practice_stage_headings
    from zo_course_site_sections import Locations, build_lock, digest, publish_changes

    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Reports belong under _audit')
    manifest_path = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'

    def encode(value, before):
        data = json.dumps(value, ensure_ascii=False, indent=2) + '\n'
        return (data.replace('\n', '\r\n') if b'\r\n' in before else data).encode('utf-8')

    with build_lock(root / '.quarto/course-site-sections.lock'):
        record_before, manifest_before = site.CURRENT.read_bytes(), manifest_path.read_bytes()
        record, manifest = json.loads(record_before), json.loads(manifest_before)
        entries = {entry['path']: entry for entry in manifest['files']}
        changes, updated = {}, {}
        for page in pages:
            name = page.as_posix()
            output = context.OUT / page
            previous = output.read_bytes()
            if digest(previous) != record['outputs'].get(name):
                raise ValueError('Current HTML differs from its recorded output: ' + name)
            text = previous.decode('utf-8')
            if table_accessibility:
                from zo_course_site_sources.table_accessibility import project
                after = project(text).encode('utf-8')
                if after != previous:
                    label = re.compile(rb' aria-label="[^"]*"')
                    if label.sub(b'', previous) != label.sub(b'', after):
                        raise ValueError('Unexpected change outside aria-label: ' + name)
                    changes[output] = previous, after
                    updated[name] = sum(a != b for a,b in zip(label.findall(previous), label.findall(after)))
                    record['outputs'][name] = digest(after)
                continue
            if activity_titles:
                after_text, converted = project_activity_titles(text)
                if any(converted.values()):
                    old = site.fingerprint(BeautifulSoup(text, 'html.parser').select_one('.reader-content'))
                    new = site.fingerprint(BeautifulSoup(after_text, 'html.parser').select_one('.reader-content'))
                    old['headings'] = [heading for heading in old['headings'] if not (
                        heading[0] in ('h2', 'h3', 'h4', 'h5', 'h6') and ACTIVITY_TITLE.match(heading[1].strip()))]
                    if old != new:
                        raise ValueError('Activity titles changed reader content or anchors: ' + name)
                    after = after_text.encode('utf-8')
                    changes[output] = previous, after
                    updated[name] = converted
                    record['outputs'][name] = digest(after)
                continue
            start, end = Locations(text, ['phieu-luyen']).spans['phieu-luyen']
            doc = BeautifulSoup('<section id="phieu-luyen">'+text[start:end]+'</section>', 'html.parser')
            view = doc.find(id='phieu-luyen')
            original = str(view)
            proof = site.fingerprint(view)
            old = len(view.select('section[data-zo-outline-group="true"] > [data-zo-type=task] > .reading-region > h3'))
            separate_practice_stage_headings(view, doc)
            if site.fingerprint(view) != proof or view.select('section[data-zo-outline-group="true"] > [data-zo-type=task] > .reading-region > h3'):
                raise ValueError('Repair did not preserve task text, math or anchors: ' + name)
            if str(view) == original:
                continue
            after = (text[:start] + view.decode_contents() + text[end:]).encode('utf-8')
            changes[output] = previous, after
            updated[name] = old
            record['outputs'][name] = digest(after)
        if changes:
            # The QMD closure has not been rendered by this repair. Keep its
            # separately tracked baselines and section evidence unchanged.
            for path, (_, after) in changes.items():
                key = path.relative_to(root).as_posix()
                entries[key] = {'path': key, 'sha256': digest(after)}
            next_record = encode(record, record_before)
            key = site.CURRENT.relative_to(root).as_posix()
            entries[key] = {'path': key, 'sha256': digest(next_record)}
            manifest['files'] = [entries[key] for key in sorted(entries, key=Path)]
            manifest.update(status='pending_owner_review', owner_acceptance=False,
                            updated_at=datetime.now(timezone.utc).isoformat())
            changes[site.CURRENT] = record_before, next_record
            changes[manifest_path] = manifest_before, encode(manifest, manifest_before)
            publish_changes(changes)
    result = ({'table_labels_by_page': updated, 'content_unchanged': True} if table_accessibility else
              {'activity_titles_by_page': updated, 'content_unchanged': True} if activity_titles else
              {'repaired_stages_by_page': updated, 'scope': 'phieu-luyen', 'content_unchanged': True})
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result
