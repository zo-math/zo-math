"""Check the local static share cards without publishing or crawling external URLs."""
from collections import Counter
from pathlib import Path
import json
import struct
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from zo_share import ROOT, ORIGIN, BLOCK, selection, project, assets


def check(output):
    eligible = selection()
    seen, used = set(), set()
    counts = Counter()
    for path in output.rglob('*.html'):
        name = path.relative_to(output).as_posix()
        text = path.read_bytes().decode()
        head = text.partition('</head>')[0]
        if '</head>' not in text:
            continue
        if project(text, name) != text:
            raise ValueError('Outdated sharing metadata: '+name)
        if name not in eligible:
            if 'og:image' in head or 'twitter:image' in head or BLOCK.search(head):
                raise ValueError('Unexpected sharing card: '+name)
            counts['excluded'] += 1
            continue
        doc = BeautifulSoup(head, 'html.parser')
        nodes = doc.select('meta[property^="og:"],meta[name^="twitter:"]')
        fields = {n.get('property',n.get('name')):n['content'] for n in nodes}
        if len(fields) != 16 or len(nodes) != 16 or not all(fields.values()):
            raise ValueError('Missing or duplicate field: '+name)
        for key in ('title','description','image','image:alt'):
            if fields['og:'+key] != fields['twitter:'+key]:
                raise ValueError('Card mismatch: '+name)
        href = fields['og:image']
        if not href.startswith(ORIGIN+'images/share/'):
            raise ValueError(href)
        image = Path(urlsplit(href).path.lstrip('/'))
        local = path.parent/doc.select_one('link[rel=image_src]')['href']
        if local.resolve() != (output/image).resolve():
            raise ValueError('Inconsistent local image: '+name)
        used.add(image)
        seen.add(name)
        counts['cards'] += 1
    files = assets()
    if seen != eligible or used != set(files):
        raise ValueError((eligible-seen, used ^ set(files)))
    for file, data in files.items():
        if (not data.startswith(b'\x89PNG\r\n\x1a\n') or struct.unpack('>II',data[16:24]) != (1200,630)
                or (output/file).read_bytes() != data):
            raise ValueError(str(file))
    counts['images'] = len(files)
    return counts


if __name__ == '__main__':
    print(json.dumps(check(ROOT/'docs')))
