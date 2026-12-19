"""Materialize the single shared YouTube player and its course adapters."""
from pathlib import Path
import json


PLAYER = Path('assets/js/zo_course_video_player.mjs')
HOME_LOADER = Path('assets/js/zo_course_intro_youtube.js')
NAM_LOADER = Path('assets/course_site_2027/nam-videos.js')
LESSON_LOADER = Path('content/thpt/on_thi_toan_thpt/hoc_lieu/r1_g01/giao_dien/video.js')
NAM_SOURCE = Path('scripts/zo_course_site_sources/nam-videos.js')


def sources(root, output):
    """Map existing reader variants to the same source; no page is rendered."""
    result = {PLAYER: PLAYER, HOME_LOADER: HOME_LOADER, NAM_LOADER: NAM_SOURCE,
              LESSON_LOADER: LESSON_LOADER, LESSON_LOADER.with_name(PLAYER.name): PLAYER}
    for package in ('r1_g01_revision_r01', 'r1_g02_revision_r01'):
        reader = Path('assets/zo_web_2027') / package / 'reader'
        if (output / reader / 'video.js').is_file():
            result[reader / 'video.js'] = LESSON_LOADER
            result[reader / PLAYER.name] = PLAYER
    return {target: root / source for target, source in result.items()}


def install(root, output):
    for relative, source in sources(root, output).items():
        target = output / relative
        data = source.read_bytes()
        if not target.is_file() or target.read_bytes() != data:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)


def refresh(site, report):
    """Refresh only the known player files and their actual output receipts."""
    from zo_course_site_sections import build_lock, digest, publish_changes

    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Player reports belong under _audit')
    manifest = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'
    encode = lambda data: (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    with build_lock(root / '.quarto/course-site-sections.lock'):
        current_bytes = site.CURRENT.read_bytes()
        manifest_bytes = manifest.read_bytes()
        record = json.loads(current_bytes)
        protection = json.loads(manifest_bytes)
        entries = {entry['path']: entry for entry in protection['files']}
        changes = {}
        evidence = {}
        for relative, source in sources(root, context.OUT).items():
            target = context.OUT / relative
            name = target.relative_to(root).as_posix()
            before = target.read_bytes() if target.is_file() else None
            old = entries.get(name, {}).get('sha256')
            if old is not None and (before is None or digest(before) != old):
                raise ValueError(f'Protected player output changed: {name}')
            after = source.read_bytes()
            target.parent.mkdir(parents=True, exist_ok=True)
            changes[target] = before, after
            if relative.is_relative_to(context.ASSETS.relative_to(context.OUT)):
                record['assets'][relative.as_posix()] = digest(after)
            entries[name] = {'path': name, 'sha256': digest(after)}
            source_name = source.relative_to(root).as_posix()
            entries[source_name] = {'path': source_name, 'sha256': digest(after)}
            evidence[relative.as_posix()] = {'source': source_name, 'sha256': digest(after)}
        record['video_player_assets'] = evidence
        current_after = encode(record)
        name = site.CURRENT.relative_to(root).as_posix()
        entries[name] = {'path': name, 'sha256': digest(current_after)}
        protection['files'] = [entries[name] for name in sorted(entries)]
        publish_changes({**changes, site.CURRENT: (current_bytes, current_after),
                         manifest: (manifest_bytes, encode(protection))})
    result = {'assets': evidence, 'HTML_unchanged': True}
    site.save(report, result)
    return result
