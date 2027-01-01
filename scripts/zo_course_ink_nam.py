"""Project only the mathematical insets of the Nam series web posters."""
import io
import json
import subprocess
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageChops
from zo_course_ink_assets import COURSE, ROOT, digest
from zo_course_ink_covers import vector

ASSETS = Path('assets/course_site_2027')
SOURCE = COURSE/'assets/video/hanh_trinh_cua_nam/v2'


def inset(source):
    root = ET.fromstring(source)
    group = root[-1]
    if not (group.get('x') == '1220' or group.get('transform','').startswith('translate(1220 ')):
        raise ValueError('Unexpected illustration position')
    root[:] = [group]
    return ET.tostring(root)


def raster(data):
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=ROOT/'.quarto',prefix='nam-ink-') as tmp:
        src = Path(tmp)/'art.svg'
        src.write_bytes(data)
        cmd = [shutil.which('inkscape'), '--export-type=png',
               '--export-background=white', '--export-background-opacity=1', str(src)]
        subprocess.run(cmd, capture_output=True, check=True, timeout=35)
        return Image.open(src.with_suffix('.png')).convert('RGB')


def build(record):
    source = (ROOT/record['source']).read_bytes()
    original = (ROOT/record['poster']).read_bytes()
    if digest(source)!=record['source_sha256'] or digest(original)!=record['original_sha256']:
        raise ValueError(record['poster'])
    art = inset(source)
    before = raster(art)
    after = raster(vector(art,record['width_css']))
    cover = Image.open(io.BytesIO(original)).convert('RGB')
    area = (1190,210,1920,970)
    error = ImageChops.difference(cover.crop(area),before.crop(area))
    if error.getbbox():
        raise ValueError((record['source'],error.getbbox(),error.getextrema()))
    cover.paste(after.crop(area),area)
    buf = io.BytesIO()
    cover.save(buf,format='PNG')
    return buf.getvalue()


def plan(output, pages, records, check):
    pending = []
    manifest = output/ASSETS/'nam-episodes.json'
    episodes = {(ASSETS/ep['cover']).as_posix():ep for ep in json.loads(manifest.read_bytes())}
    for target, record in records.items():
        if pages is not None and not set(record['pages']).intersection(pages):
            continue
        dest = (output/target).resolve()
        if not dest.is_relative_to(output/ASSETS/'nam-covers/v2') or target not in episodes:
            raise ValueError(target)
        if not (ROOT/record['source']).resolve().is_relative_to(ROOT/COURSE):
            raise ValueError(record['source'])
        if not (ROOT/record['poster']).resolve().is_relative_to(ROOT/SOURCE):
            raise ValueError(record['poster'])
        if check:
            for page in record['pages']:
                html = (output/page).read_text(encoding='utf8')
                if 'data-nam-manifest=' not in html or 'nam-episodes.json' not in html:
                    raise ValueError(page)
                if page != record['pages'][0] and f'data-topic="{episodes[target]["topic"]}"' not in html:
                    raise ValueError(page)
            for key in ('source','poster'):
                expected = record['source_sha256' if key=='source' else 'original_sha256']
                if digest((ROOT/record[key]).read_bytes())!=expected:
                    raise ValueError(record[key])
        current = digest(dest.read_bytes())
        if current == record['display_sha256']:
            continue
        if check or current != record['original_sha256']:
            raise ValueError(target)
        data = build(record)
        if digest(data)!=record['display_sha256']:
            raise ValueError(target)
        pending.append((dest,current,data))
    return pending
