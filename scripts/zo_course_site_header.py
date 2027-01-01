"""Scoped, byte-preserving migration of the course header and verified projections."""
import json
import re
from pathlib import Path

from zo_course_ink_assets import BINDINGS, engine, project_assets
from zo_course_ink_inline import project_html
from zo_course_site_sections import (build_lock, declarations, digest, project, publish_changes,
                                     render, section_evidence)
from zo_course_site_sources import context as c

BRAND = re.compile(rb'<a aria-label="[^"]+" class="brand" href="([^"]+)">')
ANALYTICS = re.compile(rb'<script id="zo-web-analytics" type="module">.*?</script>', re.S)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()


def verify_previous(blob, expected, key, bindings):
    if digest(blob) == expected:
        return
    if key in bindings['inline_pages']:
        previous = original(blob)
        if digest(previous) == expected and project_html(previous, engine()[0]) == blob:
            return
    for path, item in bindings['rasters'].items():
        if item['page'] == key:
            tag = f'width="{item["width"]}" data-zo-density="8" src="hinh/{Path(path).name}"'.encode()
            if blob.count(tag) == 1 and digest(blob.replace(tag, tag[tag.index(b'src='):])) == expected:
                return
    raise ValueError('Unverified HTML changes: '+key)


def original(blob):
    blob = re.sub(rb'<style id="zo-math-ink-v2">.*?</style>',b'',blob,flags=re.S)
    blob = re.sub(rb'<(path|circle)\b[^>]* aria-hidden="true" stroke="[^"]+" stroke-width="[^"]+"></\1>(?=<(?:path|circle)\b)',b'',blob)
    return blob.replace(b'<svg data-zo-outline="vector-2" ',b'<svg ')


def replay_sections(record, entries):
    # Reconcile only the two known partial builds. A future edit needs its own build.
    from zo_course_editorial import closure
    owners = {
        'r3_g01': {'index.qmd': '2229babcbe34eee5c5cb3344053be4f53048048a305e6b5f05a245eb7b83c902',
                   '_video/_y44.qmd': '30cb492ea29407d9d6a2d289a87430fe402313249aa32bc372d592304eaef3a0'},
        'r4_g04': {'index.qmd': 'a5bd95328df26f2fe91be75c0a7016e5163ce3b73832d984085e321e8c9e6407'},
    }
    proof = {}
    for key, allowed in owners.items():
        page = c.PAGES[key]
        name = page.as_posix()
        source = c.ROOT/page.with_suffix('.qmd')
        inputs = record['page_inputs'][name]
        diff = {p.relative_to(c.ROOT).as_posix(): c.sha(p) for p in closure(source, c.ROOT)
                if c.sha(p) != inputs.get(p.relative_to(c.ROOT).as_posix())}
        if not diff:
            continue
        if diff != {(page.parent/p).as_posix(): h for p,h in allowed.items()}:
            raise ValueError('Unexpected change in '+key)
        for path, h in diff.items():
            if entries[path]['sha256'] != h or record['inputs'][path] != h:
                raise ValueError('Not the protected section source: '+path)
        body = (c.OUT/page).read_bytes()
        if digest(body) != record['outputs'][name] or digest(body) != entries['docs/'+name]['sha256']:
            raise ValueError('Unexpected reader changes: '+key)
        sections = declarations(source)
        ids = ['nhat-ky'] if key=='r4_g04' else [n for n in sections if n.startswith('video-y')]
        if key=='r3_g01' and (len(ids)!=51 or 'video-y44' not in ids):
            raise ValueError('Missing video sections')
        fragments = {n:render(sections[n]) for n in ids}
        projected, evidence = project(body.decode(), fragments, c.OUT/page,
                                      reading_structured={'nhat-ky'} if key=='r4_g04' else set())
        if projected.encode()!=body:
            raise ValueError('Section replay would alter '+key)
        for n in ids:
            section = sections[n]
            record['section_builds'][name][n] = section_evidence(section, section.signature(), evidence[n]['html'])
        proof[name] = dict(sections=ids, previous={p:inputs[p] for p in diff}, verified=diff,
                           reader_sha256=digest(body))
        inputs.update(diff)
    return proof


def sync(site, apply, report):
    from zo_course_site_sources import build, nam_videos
    manifest = c.ROOT/c.HOME/'_quy_trinh/ban_dang_duyet.json'
    with build_lock(c.ROOT/'.quarto/course-site-sections.lock'):
        before = site.CURRENT.read_bytes()
        old_manifest = manifest.read_bytes()
        record = json.loads(before)
        protected = json.loads(old_manifest)
        entries = {i['path']:i for i in protected['files']}
        bindings = json.loads((c.ROOT/BINDINGS).read_bytes())
        project_assets(c.OUT, check=True)
        proof = replay_sections(record, entries)
        replacements = {}
        for name, h in record['assets'].items():
            actual = site.sha(c.OUT/name)
            if h == actual:
                continue
            item = next((bindings[g][name] for g in ('assets','covers','nam') if name in bindings[g]), {})
            if actual != item.get('display_sha256') or h not in (item.get('source_sha256'),item.get('original_sha256')):
                raise ValueError('Unverified asset: '+name)
            replacements[name] = actual
        record['assets'].update(replacements)
        # Images reached through page-relative paths are outside the shared asset list.
        for group in ('assets','rasters','covers','nam'):
            for name,item in bindings[group].items():
                entry = entries.get('docs/'+name)
                if entry and entry['sha256'] != item['display_sha256']:
                    actual = site.sha(c.OUT/name)
                    if actual != item['display_sha256']:
                        raise ValueError('Unexpected image: '+name)
                    replacements[name] = actual
        catalog = c.HOME/'chuyen-de.html'
        previous = c.PAGE
        try:
            c.PAGE = catalog
            expected = c.finish(build.topics(c.catalog(write_assets=False),square_assets={}), catalog).encode()
        finally:
            c.PAGE = previous
        series = c.HOME/'hanh-trinh-cua-nam.html'
        changes = {}
        checked = 0
        for path in sorted((c.OUT/c.BASE).rglob('*.html')):
            raw = path.read_bytes()
            if b'course_site_2027/zo-colors.css' not in raw:
                continue
            page = path.relative_to(c.OUT)
            key = page.as_posix()
            matches = list(BRAND.finditer(raw))
            if len(matches)!=1:
                raise ValueError(key)
            link = matches[0]
            if (path.parent/link[1].decode()).resolve() not in (c.OUT/'index.html',c.OUT/c.PAGES['home']):
                raise ValueError('Unexpected logo destination: '+key)
            checked += 1
            for h in {record['outputs'].get(key), entries.get('docs/'+key,{}).get('sha256')} - {None}:
                verify_previous(raw,h,key,bindings)
            tag = f'<a aria-label="Trang chủ ZO Math" class="brand" href="{c.rel(Path("index.html"), page)}">'.encode()
            new = raw[:link.start()]+tag+raw[link.end():]
            if page == c.PAGES['d0']:
                new = new.replace(b'data-canonical-href="../../tot_nghiep_thpt/2027/index.qmd#hoc-lieu-hien-co"',
                                  b'data-canonical-href="../../tot_nghiep_thpt/2027/index.html#hoc-lieu-hien-co"')
            if page.is_relative_to(c.HOME/'hoc-lieu-cap-khoa'):
                new = new.replace(b'// The correction and return scripts can resolve relative links and add a query.',
                                  b'// A return link may carry a query string.')
            if page == catalog:
                script = ANALYTICS.search(expected)[0]
                new = ANALYTICS.sub(lambda _:script, new)
                if new.replace(b'\r\n',b'\n') != expected:
                    raise ValueError('Unexpected differences outside catalog header')
            if page == series and new.replace(b'\r\n',b'\n') != nam_videos.series_page().encode():
                raise ValueError('Unexpected differences outside series header')
            if key in record['outputs']:
                record['outputs'][key] = digest(new)
            if raw!=new:
                changes[path] = raw,new
        if not checked:
            raise ValueError('Missing course pages')
        result = dict(checked=checked, changed=len(changes), assets=len(replacements), sections=proof, applied=apply)
        if apply and (changes or replacements or proof):
            changes[site.CURRENT] = before,encode(record)
            for path, (_, data) in changes.items():
                key = path.relative_to(c.ROOT).as_posix()
                entries[key] = dict(path=key,sha256=digest(data))
            for key,h in replacements.items():
                entries['docs/'+key] = dict(path='docs/'+key,sha256=h)
            protected['files'] = [entries[n] for n in sorted(entries)]
            changes[manifest] = old_manifest,encode(protected)
            publish_changes(changes)
        print('Header:', checked, 'changes:',result['changed'],'display assets:',len(replacements))
        if report:
            site.save(c.ROOT/report,result)
