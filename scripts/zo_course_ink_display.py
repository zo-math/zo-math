"""Choose the display ink for a new SVG illustration without altering its source."""
import csv
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
LEDGER=Path('content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/_quy_trinh/ho_so/chuan_hoa_hinh_2027/hinh.csv')

@lru_cache(maxsize=1)
def legacy_hashes():
    with (ROOT/LEDGER).open(encoding='utf-8-sig',newline='') as source:
        return {
            (name,signature) for row in csv.DictReader(source)
            for name,signature in json.loads(row['SHA256 nguồn và đầu ra'] or '{}').items()
        }

def materialize_figure(builder, source, figure, image):
    if source.suffix.lower()!='.svg':
        return builder.materialize(source,'illustrations/'+source.name)
    data=source.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    relative=source.relative_to(ROOT).as_posix()
    svg=ET.fromstring(data)
    pin=source.parent.parent/'_quy_trinh/ban_dang_duyet.json'
    manifest=json.loads(pin.read_bytes()) if pin.is_file() else {}
    exact_pin=any(item.get('path')==relative and item.get('sha256')==digest for item in manifest.get('files',[]))
    if svg.get('data-zo-ink-clearance') or exact_pin or (relative,digest) in legacy_hashes():
        return builder.materialize(source,'illustrations/'+source.name)
    declared=figure.get('data-zo-ink-family')
    classes=set(figure.get('class',[]))
    if declared:
        family=declared
    elif b'Matplotlib' in data:
        family='box'
    elif figure.get('data-zo-role')=='lesson-graph' or 'zo-graph-asset' in classes:
        family='graph'
    elif 'zo-geometry-figure' in classes:
        family='solid'
    else:
        raise ValueError(f'New SVG needs a declared family or graph/geometry figure class: {relative}')
    value=figure.get('data-zo-reading-width-css', image['width'])
    if not re.fullmatch(r'[1-9]\d*(?:\.\d+)?',value):
        raise ValueError(f'New SVG needs a numeric reading width: {relative}')
    name='illustrations/'+source.stem+'.screen.svg'
    target=(builder.runtime/name).resolve()
    if not target.is_relative_to(builder.runtime.resolve()):
        raise ValueError('Screen illustration target escapes the runtime')
    from zo_graphics import graphics_root
    renderer=graphics_root()/'zo_ink_screen.py'
    command=[sys.executable,'-B',str(renderer),str(source),name,'--family',family,
             '--reading-width-css',value,'--stdout']
    result=subprocess.run(command,capture_output=True,check=True)
    if not result.stdout.startswith(b'<?xml'):
        raise ValueError(f'Screen illustration produced no SVG: {relative}')
    if not target.exists() or target.read_bytes()!=result.stdout:
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(result.stdout)
    builder.resources[name]={'source':relative,'sha256':digest,
                             'display_sha256':hashlib.sha256(result.stdout).hexdigest()}
    href=builder.href(target)
    builder.runtime_hrefs[name]=href
    return href
