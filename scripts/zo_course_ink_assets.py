"""Replay the approved SVG display projection at existing course image URLs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]
COURSE = Path('content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027')
BINDINGS = COURSE/'_quy_trinh/ho_so/chuan_hoa_hinh_2027/dem-trang-025.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def displayed_cover(output, target, original, bindings, *, build=False):
    """Compare and install the approved display copy, never a raw replacement."""
    key = target.relative_to(output).as_posix()
    item = bindings.get('covers', {}).get(key) or bindings.get('nam', {}).get(key)
    if not item:
        return original
    if (digest(original) != item['original_sha256']
            or digest((ROOT/item['source']).read_bytes()) != item['source_sha256']):
        raise ValueError(f'Changed source for projected cover: {key}')
    display = target.read_bytes() if target.is_file() else None
    if build and display in (None, original):
        if key in bindings.get('nam', {}):
            from zo_course_ink_nam import build as poster
            display = poster(item)
        elif target.suffix == '.svg':
            from zo_course_ink_covers import vector
            display = vector(original, item['width_css'])
        else:
            from zo_course_ink_covers import raster_batch
            display = raster_batch({key:item})[key]
    if not display or digest(display) != item['display_sha256']:
        raise ValueError(f'Expected normalized display cover: {key}')
    return display


@lru_cache(maxsize=1)
def engine():
    from zo_graphics import graphics_root

    sys.path.insert(0, str(graphics_root()))
    from ink.zo_ink_svg import PROFILE, render_screen_svg
    return PROFILE, render_screen_svg


def _place_labels(data, placements):
    """Move complete label runs and their outlines together, in SVG user units."""
    root = ET.fromstring(data)

    def parts(group):
        for child in group:
            if child.tag.endswith('}g') and 'aria-label' not in child.attrib:
                yield from parts(child)
            else:
                yield child

    layers = [[part for group in root if group.get(key) == 'labels'
               for part in parts(group)] for key in ('data-role', 'data-outline')]
    if not layers[0] or len(layers[0]) != len(layers[1]):
        raise ValueError('Label and outline runs differ')
    seen = set()
    for indices, dx, dy in placements:
        for index in indices:
            if index in seen or not 0 <= index < len(layers[0]):
                raise ValueError('Invalid or repeated label index')
            seen.add(index)
            for layer in layers:
                part = layer[index]
                part.set('transform', f'translate({dx} {dy}) ' + part.get('transform', ''))
    return ET.tostring(root, encoding='utf-8')


def figure_bytes(source, record):
    profile, render = engine()
    if digest(source) != record['source_sha256']:
        raise ValueError(f"Approved figure source changed: {record['source']}")
    data = render(source, record['family'], record['width_css'],
                  preserve_order=record.get('preserve_order',False), angles=[*record.get('angles', ()), *record.get('native_angles', ())])
    return _place_labels(data, record['label_offsets']) if record.get('label_offsets') else data


def write_asset(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        stream.write(data)
    try:
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def bind_displays(output, results):
    """Resolve native SVG aliases against the approved page-specific bindings."""
    manifest = ROOT / BINDINGS
    if not manifest.is_file():
        return
    for target, item in json.loads(manifest.read_bytes())['assets'].items():
        path = (output / target).resolve()
        if not path.is_relative_to(output) or path.suffix != '.svg':
            raise ValueError(f'Unsafe display path: {target}')
        if 'model' in item:
            prefix = item['source_sha256'][:12] + '_'
            if not path.name.startswith(prefix):
                continue
            alias = path.with_name(item['model_sha256'][:12] + '_' + path.name[len(prefix):])
        else:
            alias = path.with_suffix('.screen.svg')
        for name in item['pages']:
            page = Path(name)
            if page not in results:
                continue
            base = (output / page).parent
            before = 'src="' + Path(os.path.relpath(alias, base)).as_posix() + '"'
            if before not in results[page]:
                continue
            # A new illustration at the same address is not an archived input.
            model = ROOT / (item.get('model') or (page.parent / 'hinh' / path.name))
            if not model.is_file() or digest(model.read_bytes()) != item.get('model_sha256', item['source_sha256']):
                continue
            source = (ROOT / item['source']).resolve()
            if not source.is_relative_to(ROOT / 'content'):
                raise ValueError(f'Unsafe figure source: {source}')
            data = figure_bytes(source.read_bytes(), item)
            if digest(data) != item['display_sha256']:
                raise ValueError(f'Unreproducible display: {target}')
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                write_asset(path, data)
            after = 'src="' + Path(os.path.relpath(path, base)).as_posix() + '"'
            results[page] = results[page].replace(before, after)


def project_assets(output, pages=None, *, check=False):
    """Update selected existing SVG files, keeping page bytes and hrefs intact."""
    manifest = ROOT/BINDINGS
    if not manifest.is_file():
        return []
    records = json.loads(manifest.read_bytes())
    profile, _ = engine()
    if records['profile'] != profile.version:
        raise ValueError('Course SVG projection uses a different clearance profile')
    output = output.resolve()
    if check:
        cache = {}
        for group in ('assets', 'covers', 'rasters'):
            for target, record in records.get(group, {}).items():
                for page in record.get('pages') or [record['page']]:
                    if pages is not None and page not in pages:
                        continue
                    html = (output/page).resolve()
                    if not html.is_relative_to(output):
                        raise ValueError(page)
                    if html not in cache:
                        cache[html] = html.read_text(encoding='utf8')
                    href = Path(os.path.relpath(output/target, html.parent)).as_posix()
                    if f'"{href}"' not in cache[html]:
                        raise ValueError(f'Unbound asset {target} in {page}')
    changed = []
    pending = []
    for target, record in records['assets'].items():
        if pages is not None and not set(record['pages']).intersection(pages):
            continue
        path = (output/target).resolve()
        source = (ROOT/record['source']).resolve()
        if (not path.is_relative_to(output) or not source.is_relative_to(ROOT/'content')
                or path.suffix != '.svg'):
            raise ValueError(f'Unsafe course SVG projection: {target}')
        content = source.read_bytes()
        old = path.read_bytes()
        expected = digest(old)
        if digest(content) != record['source_sha256'] and pages is not None:
            continue  # A new source is built by its normal producer.
        if digest(content) != record['source_sha256']:
            raise ValueError(f"Approved figure source changed: {record['source']}")
        if 'model' in record and digest((ROOT/record['model']).read_bytes()) != record['model_sha256']:
            raise ValueError(f'Changed underlying illustration: {target}')
        if expected == record['display_sha256']:
            if check and digest(figure_bytes(content,record)) != expected:
                raise ValueError(f'Non-reproducible display: {target}')
            continue
        if check or expected not in (record['source_sha256'],record.get('previous_sha256'),record.get('model_sha256')):
            raise ValueError(f'Course SVG does not match its source or display checkpoint: {target}')
        data = figure_bytes(content, record)
        if digest(data) != record['display_sha256']:
            raise ValueError(f'Course SVG renderer no longer reproduces the checkpoint: {target}')
        pending.append((path,expected,data))
    if 'inline_pages' in records:
        from zo_course_ink_inline import plan
        additions = plan(output, pages, records, profile)
        if check and additions:
            raise ValueError(f'Unprojected HTML or PNG: {additions[0][0]}')
        pending.extend(additions)
    if 'covers' in records:
        from zo_course_ink_covers import plan as cover_plan
        pending.extend(cover_plan(output, pages, records['covers'], check))
    if records.get('nam'):
        from zo_course_ink_nam import plan as nam_plan
        pending.extend(nam_plan(output, pages, records['nam'], check))
    for path, expected, data in pending:
        if digest(path.read_bytes()) != expected:
            raise ValueError(f'Course SVG changed while projecting: {path}')
        write_asset(path, data)
        changed.append(path.relative_to(output).as_posix())
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('apply','check'))
    args = parser.parse_args()
    from zo_course_site_sections import build_lock
    with build_lock(ROOT/'.quarto/course-site-sections.lock'):
        changed = project_assets(ROOT/'docs', check=args.command == 'check')
    print(json.dumps({'changed':changed, 'count':len(changed)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
