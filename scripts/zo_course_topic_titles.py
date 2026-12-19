"""Project reader titles and source-backed references without regenerating lessons."""
import html
import json
import re

from zo_course_site_sections import build_lock, digest, publish_changes


PAGE_DATA = re.compile(r'(<script\b[^>]*\bid="page-data"[^>]*>)(.*?)(</script>)', re.S)
HTML_TOKEN = re.compile(r'<script\b[^>]*>.*?</script>|<!--.*?-->|<[^>]+>|[^<]+', re.S)


def words(text):
    return ' '.join(re.findall(r'\w+', html.unescape(text).casefold()))


def refresh(site, report, previous=()):
    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Topic title reports belong under _audit')
    with build_lock(root / '.quarto/course-site-sections.lock'):
        metadata = site.catalog_metadata()
        authority = root / context.HOME / '_quy_trinh/bang_ten_chinh_thuc_chuyen_de.md'
        approved = re.findall(r'^\| (R\d-G\d\d) \| ([^|\n]+) \|$', authority.read_text('utf-8'), re.M)
        expected = [(key.replace('_', '-').upper(), metadata[key]['title'])
                    for key in context.KEYS if key != 'd0']
        if approved != expected:
            raise ValueError('QMD topic names differ from the official table')
        before_record = site.CURRENT.read_bytes()
        record = json.loads(before_record)
        aliases = {}
        previous_names = {}
        for key in context.KEYS:
            source = (context.OUT / context.PAGES[key]).read_text('utf-8')
            course = json.loads(PAGE_DATA.search(source)[2])['course']
            if course['id'] != key:
                raise ValueError(f'Unexpected reader identity for {key}')
            old, new = course['title'], metadata[key]['title']
            previous_names[key] = old
            if new != old:
                if old in aliases or new in aliases.values():
                    raise ValueError(f'Ambiguous topic title: {old}')
                aliases[old] = new
        for value in previous:
            key, separator, old = value.partition('=')
            if key not in context.KEYS or not separator or not old.strip():
                raise ValueError('Expected a catalog ID and its previous title')
            new = metadata[key]['title']
            if old != new:
                if old in aliases and aliases[old] != new:
                    raise ValueError(f'Ambiguous previous title: {old}')
                aliases[old] = new
        if not aliases:
            site.save(report, {'renamed': {}, 'updated': []})
            return

        # A term can also be a mathematical sentence or an external book title.
        # Qualify an embedded reference by its neighbouring words in current sources.
        sources = list((root / context.BASE / 'hoc_lieu').glob('*/index.qmd'))
        sources.extend((root / context.BASE / 'hoc_lieu/_dung_chung').glob('*.qmd'))
        sources.extend((root / context.BASE / 'hoc_lieu').glob('*/noi_dung/*.qmd'))
        sources.extend((root / context.HOME / '_data').glob('*.yml'))
        sources.extend((root / 'scripts/zo_course_site_sources').glob('*content.py'))
        corpus = '\n'.join(words(path.read_text('utf-8')) for path in sources)
        pattern = re.compile('|'.join(map(re.escape, sorted(
            set(aliases) | set(aliases.values()), key=len, reverse=True))))

        def visible(text):
            def replace(match):
                old = match[0]
                if old not in aliases:
                    return old
                new = aliases[old]
                left, right = text[:match.start()], text[match.end():]
                if not left.strip() and right.strip() in {'', '· ZO Math', '— Bài học'}:
                    return html.escape(new, quote=False)
                def adjacent(value):
                    return words(pattern.sub(lambda m: aliases.get(m[0], m[0]), value)).split()
                prefix = adjacent(left)[-4:]
                suffix = adjacent(right)[:4]
                if prefix or suffix:
                    evidence = ' '.join([*prefix, words(new), *suffix])
                    if evidence in corpus:
                        return html.escape(new, quote=False)
                return old
            return pattern.sub(replace, text)

        def token(match):
            text = match[0]
            data = PAGE_DATA.fullmatch(text)
            if data:
                model = json.loads(data[2])
                items = list(model.get('catalog', []))
                if model.get('course'):
                    items.append(model['course'])
                for item in items:
                    key = item['id']
                    if key not in metadata:
                        raise ValueError(f'Unknown topic {key}')
                    if item['title'] not in {metadata[key]['title'], previous_names[key]}:
                        raise ValueError(f'Unexpected catalog title for {key}')
                    if item.get('coverAlt') == item['title'] and item['title'] != metadata[key]['title']:
                        cover = root / context.PAGES[key].parent / 'giao_dien/anh_bia.json'
                        item['coverAlt'] = json.loads(cover.read_text('utf-8')).get('alt', metadata[key]['title'])
                    item['title'] = metadata[key]['title']
                if model == json.loads(data[2]):
                    return text
                payload = json.dumps(model, ensure_ascii=False).replace('</', r'<\/')
                return data[1] + payload + data[3]
            if text.startswith('<script') or text.startswith('<!--'):
                return text
            if text.startswith('<'):
                def attr(found):
                    value = html.unescape(found[2])
                    for prefix in ('', 'Lưu chuyên đề ', 'Các phần của '):
                        if value.startswith(prefix) and value[len(prefix):] in aliases:
                            return found[1] + html.escape(prefix + aliases[value[len(prefix):]], quote=True) + '"'
                    return found[0]
                return re.sub(r'(\b(?:alt|aria-label|data-r1-title)=")([^"]*)"', attr, text)
            return visible(text)

        writes = {}
        updated = []
        for name in record['outputs']:
            path = context.OUT / name
            before = path.read_bytes()
            after = HTML_TOKEN.sub(token, before.decode('utf-8')).encode()
            if before != after:
                writes[path] = before, after
                record['outputs'][name] = digest(after)
                updated.append(name)
        from zo_course_site_scope import catalog_view, digest as input_digest
        new_view = catalog_view(metadata)
        old_view = {key: dict(item, title=previous_names[key]) for key, item in new_view.items()}
        old_hash, new_hash = input_digest(old_view), input_digest(new_view)
        for inputs in record['page_inputs'].values():
            if inputs.get('@catalog') == old_hash:
                inputs['@catalog'] = new_hash
        record['catalog_metadata'] = metadata
        if old_hash != new_hash:
            record['pending_pages'] = site.scope_state(record)[2]
        writes[site.CURRENT] = before_record, (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
        publish_changes(writes)
        from zo_course_site_protection import refresh as protect
        protect(root, context, record)
        site.save(report, {'renamed': aliases, 'updated': updated})
        print(f'Updated {len(aliases)} topic titles across {len(updated)} pages')
