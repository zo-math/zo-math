"""No-render release scopes. Trial builds only a disposable public file tree."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import time

import zo_publish as p
from zo_publish_pages import allowed


MEDIA = {'.webm', '.mp4', '.mp3', '.ogg', '.wav', '.m4a', '.png', '.jpg',
         '.jpeg', '.gif', '.webp', '.avif', '.svg', '.ico', '.css', '.js',
         '.woff', '.woff2', '.otf', '.ttf'}


def inputs(root, hashes):
    docs = root / 'docs'
    for name, expected in hashes.items():
        path = docs / name
        if (p.safe_relative(name, 'input') != name or ':' in name
                or path.resolve() != path.absolute() or not path.is_file()
                or p.sha256(path) != expected):
            raise p.ConfigError('Missing, redirected or stale input: ' + name)


def asset_hashes(root, config, before, names):
    if not names or len(set(names)) != len(names):
        raise p.ConfigError('Select distinct assets.')
    hashes = {}
    for name in sorted(names):
        if (p.safe_relative(name, 'asset') != name or ':' in name
                or name not in before['files'] or not allowed(name, config)
                or Path(name).suffix.lower() not in MEDIA):
            raise p.ConfigError('Only existing public media, styles, scripts and fonts: ' + name)
        path = root / 'docs' / name
        if not path.is_file() or path.resolve() != path.absolute() or not path.stat().st_size:
            raise p.ConfigError('Invalid existing asset: ' + name)
        hashes[name] = p.sha256(path)
        source = root / name
        if source.is_file() and p.sha256(source) != hashes[name]:
            raise p.ConfigError('Source and docs disagree: ' + name)
    return hashes



# Exact public baseline and approved outputs for the reader link correction.
READER_LINKS = {
    'content/thpt/on_thi_toan_thpt/hoc_lieu/r2_g01/index.html': (
        'd0d602ff13222e38e9f894cafa5c88505f700cb7697f1879eeef6bd5cb221bea',
        '3185e3852ff395c9b2de5ca5b1d3d877ccbd945696691998424dbf98b225ae7e'),
    'content/thpt/on_thi_toan_thpt/hoc_lieu/r2_g02/index.html': (
        '3ec4fd17be9abb1ac9936f83061ce9603a46678e4f2a53e629462136f529e690',
        '373daab6f56c9e7ffa29f095709a41ff9e43ee669813f022aa5af843305b3dfc'),
    'content/thpt/on_thi_toan_thpt/hoc_lieu/_dung_chung/nen/so_gan_dung_sai_so.html': (
        '53ac49367a0c19dbcd50230fff72cbc4e0a2b97dc231673a57c199ea140269be',
        '73f0ed7f05b76561cd63de07b43e29a3ecb06ccf4cc7b548612a5c9c341b9bbb'),
    'assets/course_site_2027/app.js': (
        '193ca68e1ad51dc0cefb02e37de400f6cbb694d530c15c52f8021eda7f11daae',
        'b06a53d8aafba6b293c2e24838c55631034ee9752394c870b2468a77bb26d3a5'),
}


def verify_scope(root, config, payload):
    scope = payload['release_scope']
    before, manifest = payload['target_before_manifest'], payload['manifest']
    hashes = scope['inputs']
    if scope['kind'] == 'asset':
        if asset_hashes(root, config, before, hashes) != hashes:
            raise p.ConfigError('Asset changed after selection.')
        diff = p.exact_diff(before, manifest)
        if (diff['add'] or diff['delete'] or set(diff['update']) - set(hashes)
                or any(manifest['files'][k]['sha256'] != v for k, v in hashes.items())):
            raise p.ConfigError('Asset release exceeds the exact replacement list.')
    elif scope['kind'] == 'site':
        from zo_publish_course_wave import selected_pages
        if not selected_pages(config) <= set(hashes):
            raise p.ConfigError('Incomplete site selection.')
        inputs(root, hashes)
        if scope.get('overlay') == 'reader-links':
            diff = p.exact_diff(before, manifest)
            if diff['add'] or diff['delete'] or set(diff['update']) != set(READER_LINKS):
                raise p.ConfigError('Unexpected changes outside the four reader files.')
            for name, (old, new) in READER_LINKS.items():
                if (before['files'][name]['sha256'] != old or hashes.get(name) != new
                        or manifest['files'][name]['sha256'] != new):
                    raise p.ConfigError('Unverified reader input or output: ' + name)
    else:
        raise p.ConfigError('Unknown release scope.')


def favicon_story(root, public, config, before):
    """Patch only the public head and accessible story, never copy a local lesson body."""
    import re
    from zo_publish_course_wave import selected_pages, icon_link
    docs = root / 'docs'
    names = selected_pages(config) | {'favicon.ico', 'images/favicon.ico', 'index.html'}
    hashes = {name: p.sha256(docs/name) for name in names}
    inputs(root, hashes)
    if not (hashes['favicon.ico'] == hashes['images/favicon.ico']
            == p.sha256(root/'images/favicon.ico') == before['files']['images/favicon.ico']['sha256']):
        raise p.ConfigError('Favicon must match approved public image.')
    (public/'favicon.ico').write_bytes((docs/'favicon.ico').read_bytes())
    story = re.compile(rb'<p hidden="" id="story">[^<>]+</p>')
    home = (docs/'index.html').read_bytes()
    lines = story.findall(home)
    if len(lines) != 1 or lines[0] not in (root/'index.qmd').read_bytes():
        raise p.ConfigError('Missing or inconsistent film description.')
    for name in before['files']:
        if not name.endswith(('.html', '.htm')):
            continue
        path = public/name
        old = path.read_bytes()
        if name == 'index.html':
            if story.subn(lambda _: lines[0], old) != (home, 1):
                raise p.ConfigError('Unexpected homepage changes.')
            path.write_bytes(home)
        elif b'</head>' in old and b'rel="icon"' not in old:
            if old.count(b'</head>') != 1:
                raise p.ConfigError('Ambiguous head: ' + name)
            path.write_bytes(old.replace(b'</head>', icon_link(name).encode() + b'</head>'))
    return hashes


def share_cards(root, public, config, before):
    """Transfer only pre-existing approved tags into the public head."""
    from bs4 import BeautifulSoup
    from zo_share import BLOCK, assets, selection
    from zo_share_check import check
    docs = root / 'docs'
    check(docs)
    pages = selection()
    images = {file.as_posix() for file in assets()}
    hashes = {name: p.sha256(docs/name) for name in pages | images}
    inputs(root, hashes)
    for name in sorted(pages):
        if name not in before['files']:
            raise p.ConfigError('Not public: ' + name)
        path = public/name
        old = path.read_bytes()
        head, sep, body = old.partition(b'</head>')
        tags = BLOCK.findall((docs/name).read_bytes().decode().partition('</head>')[0])
        if (not sep or sep in body or len(tags) != 1
                or 'Trang này chưa phát hành'.encode() in old[:650]):
            raise p.ConfigError('Invalid sharing target: ' + name)
        clean = BLOCK.sub('', head.decode())
        if BeautifulSoup(clean, 'html.parser').select_one(
                'meta[property^="og:"],meta[name^="twitter:"],link[rel=image_src]'):
            raise p.ConfigError('Foreign card metadata: ' + name)
        path.write_bytes(clean.encode() + tags[0].encode() + sep + body)
    for name in sorted(images):
        path = public/name
        if not allowed(name, config) or (path.exists() and p.sha256(path) != hashes[name]):
            raise p.ConfigError('Invalid sharing asset: ' + name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((docs/name).read_bytes())
    return hashes


def candidate(root, target, config, args, stage, before):
    public, render = stage / 'public', stage / 'render'
    if args.page:
        from zo_publish_course_html import snapshot
        from zo_publish_course import candidate as page_candidate
        seal = snapshot(root, target, args.page, config=config)
        result = page_candidate(target, root/'docs', render, public, seal['pages'],
                                seal['pdfs'], config, seal['canonical_files'],
                                preserved_pdfs=seal['preserved_pdfs'])
        result['release_scope'] = {'kind': 'page', 'pages': seal['pages']}
        return result
    if args.asset:
        hashes = asset_hashes(root, config, before, args.asset)
        render.mkdir()
        p.copy_manifest(target, public, before)
        p.copy_manifest(root/'docs', public, {'files': hashes})
        manifest = p.tree_manifest(public)
        scope = {'kind': 'asset', 'inputs': hashes}
        missing = []
        p.asset_dependencies(public, manifest, list(hashes), missing)
        if missing:
            raise p.ConfigError('Missing asset dependencies: ' + str(sorted(set(missing))))
    elif getattr(args, 'reader_links', False):
        from zo_publish_course_wave import selected_pages
        render.mkdir()
        p.copy_manifest(target, public, before)
        names = selected_pages(config) | set(READER_LINKS)
        hashes = {name: p.sha256(root/'docs'/name) for name in names}
        inputs(root, hashes)
        for name in names:
            old = before['files'][name]['sha256']
            if name not in READER_LINKS and hashes[name] != old:
                raise p.ConfigError('Unexpected page drift: ' + name)
        p.copy_manifest(root/'docs', public, {'files': {n: hashes[n] for n in READER_LINKS}})
        manifest = p.tree_manifest(public)
        scope = {'kind': 'site', 'inputs': hashes, 'overlay': 'reader-links'}
    elif getattr(args, 'share_cards', False):
        render.mkdir()
        p.copy_manifest(target, public, before)
        hashes = share_cards(root, public, config, before)
        manifest = p.tree_manifest(public)
        scope = {'kind': 'site', 'inputs': hashes, 'overlay': 'share-cards'}
    elif getattr(args, 'favicon_story', False):
        render.mkdir()
        p.copy_manifest(target, public, before)
        hashes = favicon_story(root, public, config, before)
        manifest = p.tree_manifest(public)
        scope = {'kind': 'site', 'inputs': hashes, 'overlay': 'favicon-story'}
    else:
        from zo_publish_course_wave import build, assemble
        wave = build(root, render, config)
        if wave['issues']:
            raise p.ConfigError(str(wave['issues'][:5]))
        p.write_text_lf(stage/'render.json', json.dumps(wave))
        assembled = assemble(render, target, public, config)
        if assembled['issues']:
            raise p.ConfigError(str(assembled['issues'][:5]))
        manifest = assembled['manifest']
        scope = {'kind': 'site', 'inputs': wave['source_hashes']}
    policy = p.build_manifest(public, config)
    if policy['issues'] or set(policy['files']) != set(manifest['files']):
        raise p.ConfigError('Public policy mismatch: ' + str(policy['issues'][:5]))
    validation = p.validate_public(public, manifest, config)
    result = dict(release_scope=scope, target_before_manifest=before, manifest=manifest,
                  manifest_sha256=p.manifest_digest(manifest), diff=p.exact_diff(before, manifest),
                  validation=validation, issues=validation['issues'])
    verify_scope(root, config, result)
    return result


def baseline(target):
    if p.status_porcelain(target, target) or p.scan_symlinks(target, True):
        raise p.ConfigError('Public baseline must be clean and free of symlinks.')
    return p.tree_manifest(target, True)


def asset_plan(root, config, before, names):
    """Compute the exact overlay without copying or parsing unrelated pages."""
    hashes = asset_hashes(root, config, before, names)
    files = before['files'].copy()
    for name, digest in hashes.items():
        size = (root/'docs'/name).stat().st_size
        if size > config['size_exceptions'].get(name, config['default_max_file_size']):
            raise p.ConfigError('Oversize asset: ' + name)
        files[name] = dict(size=size, sha256=digest)
    manifest = dict(files=files, count=len(files), bytes=sum(x['size'] for x in files.values()))
    return dict(release_scope=dict(kind='asset', inputs=hashes), manifest=manifest,
                target_before_manifest=before, diff=p.exact_diff(before, manifest),
                manifest_sha256=p.manifest_digest(manifest), issues=[])


def trial(root, target, config, args):
    before = baseline(target)
    if args.asset and args.command == 'plan':
        result = asset_plan(root, config, before, args.asset)
    else:
        # A Windows sandbox TEMP prefix plus nested course paths can exceed MAX_PATH.
        scratch = root / '_audit'
        if scratch.resolve() != scratch.absolute():
            raise p.ConfigError('Redirected trial directory.')
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='release-', dir=scratch) as tmp:
            result = candidate(root, target, config, args, Path(tmp), before)
    if p.tree_manifest(target, True) != before or p.status_porcelain(target, target):
        raise p.ConfigError('Public baseline changed during trial.')
    diff = result['diff']
    summary = dict(mode=args.command, scope=result['release_scope']['kind'],
                   target=p.git_text(target, 'rev-parse', 'HEAD', safe=target),
                   rendered_pages=0, pushed=False, issues=result['issues'],
                   unchanged=len(diff['unchanged']), add=diff['add'], update=diff['update'],
                   delete=diff['delete'], manifest_sha256=result['manifest_sha256'])
    if args.report:
        report = p.report_target(root, args.report)
        if report.exists() or report == root/config['prepare']['report_file']:
            raise p.ConfigError('Use a new trial report path.')
        report.parent.mkdir(parents=True, exist_ok=True)
        with report.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(dict(summary, result=result), stream, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return p.EXIT_UNSAFE if result['issues'] else p.EXIT_OK


def prepare(root, target, config_path, config, args, source_state, target_state):
    if source_state['issues'] or target_state['issues']:
        raise p.ConfigError(str(source_state['issues'] + target_state['issues']))
    folder = config['prepare']['staging_dir']
    stage = root / folder
    report = root / config['prepare']['report_file']
    if (stage.exists() or report.exists() or stage.resolve() != stage.absolute()
            or report.resolve() != report.absolute() or report.is_relative_to(stage)):
        raise p.ConfigError('Existing or redirected prepare area. Preserve the previous receipt.')
    before = baseline(target)
    stage.mkdir(parents=True)
    keep = False
    try:
        result = candidate(root, target, config, args, stage, before)
        if result['issues']:
            raise p.ConfigError(str(result['issues'][:5]))
        paths = {key+'_dir': folder+'/'+key for key in ('render', 'public', 'backup')}
        paths.update(staging_dir=folder, report_file=config['prepare']['report_file'])
        payload = dict(result, schema_version=p.REPORT_SCHEMA_VERSION, mode='prepare',
                       config_version=config['version'], config_sha256=p.sha256(config_path),
                       timestamp_utc=datetime.now(timezone.utc).isoformat(), prepare_paths=paths,
                       source=source_state, target=target_state, exit_code=p.EXIT_OK)
        p.copy_manifest(target, stage/'backup', before)
        if p.tree_manifest(stage/'backup') != before or baseline(target) != before:
            raise p.ConfigError('Backup or public baseline changed.')
        verify_scope(root, config, payload)
        try:
            p.sync_exact(stage/'public', target, result['manifest'], result['diff'])
            # copy2 preserves source mtimes. On Windows, Git can miss a same-size
            # replacement within the same timestamp tick. Refresh just those files.
            status = p.status_porcelain(target, target)
            missed = set(result['diff']['update']) - status.keys()
            if missed:
                time.sleep(1.01)
                for name in missed:
                    (target/name).touch(exist_ok=True)
                status = p.status_porcelain(target, target)
            if (p.tree_manifest(target, True) != result['manifest']
                    or status != p.expected_worktree_status(result['diff'])
                    or p.git_text(target, 'diff', '--cached', '--name-only', safe=target)):
                raise p.RestoreError('Prepared files or index differ from plan.')
            p.write_text_lf(stage/'receipt.json', json.dumps(payload, ensure_ascii=False, indent=2))
            (stage/'receipt.json').rename(report)
            keep = True
        except Exception:
            p.restore_from_backup(target, stage/'backup', before)
            raise
        p.print_summary(payload, p.EXIT_OK)
        return p.EXIT_OK
    finally:
        if not keep and p.tree_manifest(target, True) == before:
            p.safe_remove_tree(stage, root/'_audit')
