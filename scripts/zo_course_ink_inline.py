"""Final HTML ink pass. Only registered mathematical illustrations are selected."""
import re
from pathlib import Path

TITLES = (
    'r2g01-overview-dots', 'r2g02-overview-dots', 'r5g01-nguong',
    'r5g02-cap', 'r5g03-tile', 'r5g04-band', 'r5g06-nguoc', 'r8g06-overview-time',
)


def project_html(data, profile):
    text = data.decode('utf8')
    radius = profile.radius_pt * profile.css_px_per_pt
    white = profile.white

    def illustration(match):
        svg = match[0]
        top = svg.partition('>')[0]
        if 'data-zo-outline=' in top:
            return svg
        rotation = 'class="discovery-rotation"' in top
        if not rotation and not any(title+'-title' in top for title in TITLES):
            return svg
        # Preserve the original paths and transforms, including the moving group.
        def underlay(m):
            shape = m[0]
            if 'style=' in shape or 'stroke-dasharray=' in shape or 'var(--line)' in shape:
                return shape
            if not rotation and ('var(--muted)' in shape and 'm-6' not in shape):
                return shape
            if 'stroke="' not in shape or 'marker-' in shape:
                return shape
            width = re.search('stroke-width="([.0-9]+)"', shape)
            value = float(width[1]) if width else 1.
            copy = re.sub(' stroke(-width)?="[^"]*"', '', shape)
            copy = copy.replace('>', f' aria-hidden="true" stroke="{white}" stroke-width="{value+2*radius:.8g}">', 1)
            return copy+shape

        svg = re.sub(r'<(path|circle)\b[^>]*></\1>', underlay, svg)
        return svg.replace('<svg ', '<svg data-zo-outline="vector-2" ', 1)

    text = re.sub(r'<svg\b[^>]*>.*?</svg>', illustration, text, flags=re.S)
    key = 'zo-math-ink-v2'
    if 'data-zo-outline="vector-2"' in text and f'id="{key}"' not in text:
        # A non-scaling contour keeps the label outline independent of glyph scale.
        css = f'''<style id="{key}">
svg[data-zo-outline="vector-2"] :is(circle:not([stroke]),text,symbol path) {{
  paint-order: stroke fill;
  stroke: {white} !important;
  stroke-width: {2*radius:.9g}px !important;
  stroke-linejoin: round;
  vector-effect: non-scaling-stroke;
}}
.tangent-plot .tangent-point {{ box-shadow: 0 0 0 {profile.radius_pt:g}pt {white}; }}
</style>'''
        text = text.replace('</head>', css+'</head>', 1)
    return text.encode('utf8')


def plan(output, pages, records, profile):
    pending = []
    from zo_course_ink_assets import ROOT, digest
    for page in records['inline_pages']:
        if pages is not None and page not in pages:
            continue
        path = (output/page).resolve()
        if not path.is_relative_to(output) or path.suffix != '.html':
            raise ValueError(page)
        old = path.read_bytes()
        data = project_html(old, profile)
        if b'data-zo-outline="vector-2"' not in data:
            raise ValueError(f'Missing inline illustration in {page}')
        if old != data:
            pending.append((path, digest(old), data))
    for target, item in records['rasters'].items():
        page = item['page']
        if pages is not None and page not in pages:
            continue
        path = (output/target).resolve()
        html = (output/page).resolve()
        source = (ROOT/item['source']).resolve()
        if (not path.is_relative_to(output) or not html.is_relative_to(output)
                or not source.is_relative_to(ROOT/'content') or path.suffix != '.png'
                or html.suffix != '.html'):
            raise ValueError(target)
        for dependency, sha in item['dependencies'].items():
            if digest((ROOT/dependency).read_bytes()) != sha:
                raise ValueError(f'Changed PNG input {dependency}')
        new = source.read_bytes()
        current = digest(path.read_bytes())
        if digest(new) != item['display_sha256'] or current not in (
                item['original_sha256'],item['display_sha256']):
            raise ValueError(target)
        old = html.read_bytes()
        src = f'src="hinh/{path.name}"'.encode()
        tag = f'width="{item["width"]}" data-zo-density="8" '.encode()+src
        if old.count(src) != 1:
            raise ValueError(page)
        if tag not in old:
            pending.append((html,digest(old),old.replace(src,tag)))
        if current != item['display_sha256']:
            pending.append((path,current,new))
    return pending
