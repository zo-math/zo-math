"""Verify an existing HTML edition against a separate Git source checkpoint.

This verifier never writes build evidence or marks native renders current.
"""
import hashlib
import json
from pathlib import Path
import subprocess

from zo_course_geometry_archive import verified
from zo_course_ink_assets import project_assets
from zo_course_presentation import source_checks
from zo_qmd_geometry import _assets_for_paths
from zo_publish_course_html import course_pages, require_current_course_pages


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def check(site, revision):
    root, c = site.ROOT, site.c

    def git(*args):
        return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=root)

    rev = git('rev-parse', '--verify', '--end-of-options', revision + '^{commit}').decode().strip()
    tree = {}
    for row in git('ls-tree', '-rz', rev).rstrip(b'\0').split(b'\0'):
        meta, name = row.split(b'\t', 1)
        tree[name.decode()] = meta.split()[2].decode()
    record = json.loads(git('show', rev + ':' + site.CURRENT.relative_to(root).as_posix()))
    protected = root / c.HOME / '_quy_trinh/ban_dang_duyet.json'
    pins = json.loads(git('show', rev + ':' + protected.relative_to(root).as_posix()))
    references = {r['path']: r['sha256'] for r in pins['files']}
    errors = []
    for path, saved in [(site.CURRENT, record), (protected, pins)]:
        if json.loads(path.read_bytes()) != saved:
            errors.append('Changed evidence: ' + str(path))
    live = site.live_inputs()
    for key in sorted(set(live) | set(record['inputs'])):
        if key not in live:
            errors.append('Missing dependency: ' + key)
            continue
        if key.endswith('.qmd') and live[key] != record['inputs'].get(key):
            errors.append('Changed manuscript: ' + key)
        if key not in tree:
            if live[key] != record['inputs'].get(key) or live[key] != references.get(key):
                errors.append('Unpinned dependency: ' + key)
            continue
        data = (root / key).read_bytes()
        if blob(data) != tree[key] and (b'\0' in data or blob(data.replace(b'\r\n', b'\n')) != tree[key]):
            errors.append('Source differs from Git: ' + key)
    pages = set(course_pages())
    if not record['complete'] or set(record['outputs']) != pages:
        errors.append('Incomplete edition')
    for name, sha in record['outputs'].items():
        if references.get('docs/' + name) != sha or site.sha(c.OUT / name) != sha:
            errors.append('HTML differs from protected edition: ' + name)
    for name, sha in record['assets'].items():
        if site.sha(c.OUT / name) != sha:
            errors.append('Changed published asset: ' + name)
    for name, sha in references.items():
        if name.startswith('docs/') and (not (root / name).is_file() or site.sha(root / name) != sha):
            errors.append('Changed protected resource: ' + name)
    if errors:
        return dict(revision=rev, failures=errors)
    require_current_course_pages(root, sorted(pages), pages)
    project_assets(c.OUT, check=True)
    paths = [c.PAGES[k].with_suffix('.qmd') for k in c.KEYS]
    for path in paths:
        for label, passed in source_checks(root / path, root).items():
            if not passed:
                errors.append(str(path) + ': ' + label)
    figures = _assets_for_paths(root, [str(p) for p in paths])
    for source, output, dpi in figures:
        if not verified(root, source, output, dpi):
            errors.append('Unverified geometry: ' + str(output))
    result = site.local_check([c.OUT / name for name in sorted(pages)])
    result['failures'].extend(errors)
    result.update(revision=rev, mode='preserved-html', inputs=len(live),
                  manuscripts=sum(k.endswith('.qmd') for k in live), topics=len(set(c.KEYS) - {'d0'}),
                  geometry=len(figures), native_render_verified=False, published=False)
    return result
