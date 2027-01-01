"""Project the mathematical artwork in web thumbnails, keeping the library intact."""
from pathlib import Path
from xml.etree import ElementTree as ET
from tempfile import TemporaryDirectory

from zo_course_ink_assets import ROOT, COURSE, engine

LIBRARY = COURSE/'_quy_trinh/anh_bia'


def vector(source, width):
    _, render = engine()
    from ink.zo_ink_svg import name, PAINT
    root = ET.fromstring(source)
    sidebar = False
    for group in root.findall('.//{*}g'):
        if group.get('filter') == 'url(#zo-sidebar-export-halo)':
            sidebar = True
            del group.attrib['filter']
    def classify(el):
        tag = name(el)
        if tag == 'defs':
            return
        if tag in PAINT:
            if tag == 'text':
                role = 'labels'
            elif tag == 'ellipse' and el.get('rx') == el.get('ry') and el.get('rx') in ('8','24'):
                role = 'points'
            elif tag == 'rect':
                role = 'faces'
            elif tag=='path' and el.get('stroke')=='none' and el.get('fill','').upper() in ('#EFEBE6','#D8D2CA','#C7BEB2'):
                role = 'faces'
            elif el.get('stroke')=='#C7BEB2' or (el.get('stroke')=='#8A8177' and el.get('stroke-dasharray')):
                role = 'auxiliary'
            elif '#EF5350' in (el.get('stroke'),el.get('fill')):
                role = 'emphasis'
            else:
                # Arrowheads are filled paths belonging to the same stroke.
                role = 'visible'
            el.set('data-zo-ink-role', role)
        for child in el:
            classify(child)
    classify(root)
    output = render(ET.tostring(root), 'explicit', width, preserve_order=True)
    if not sidebar:
        return output
    # Keep the contrast effect behind the composite.
    # Filtering individual layers would blur the interior separations.
    result = ET.fromstring(output)
    # The web reader supplies the canvas. Remove only the full-frame
    # export backdrop, preserving the graphic's own faces and white clearance.
    viewport = result.get('viewBox', '').split()
    for layer in result:
        if layer.get('data-role') == 'faces':
            for shape in list(layer):
                if (name(shape) == 'rect' and shape.get('fill') == '#3E3A35'
                        and [shape.get(k) for k in ('x', 'y', 'width', 'height')] == viewport):
                    layer.remove(shape)
    art = ET.Element('{http://www.w3.org/2000/svg}g', filter='url(#zo-sidebar-export-halo)')
    for el in list(result):
        if name(el) == 'g' and el.get('data-role') != 'faces':
            result.remove(el)
            art.append(el)
    result.append(art)
    return ET.tostring(result, encoding='utf-8')


def raster_batch(records):
    from zo_course_covers import render_png, variants
    from zo_course_ink_assets import digest
    if not records:
        return {}
    with TemporaryDirectory(dir=ROOT/'.quarto',prefix='ink-covers-') as folder:
        paths = {}
        for target,item in records.items():
            master = ROOT/item['source']
            data = master.read_bytes()
            if digest(data) != item['source_sha256']:
                raise ValueError(master)
            path = Path(folder)/master.parent.name/'master.svg'
            path.parent.mkdir()
            path.write_bytes(vector(data,item['width_css']))
            paths[target] = path
        render_png(list(paths.values()))
        result = {}
        for target,path in paths.items():
            variants(path, {'1x1': (1200,1200)})
            result[target] = path.with_name('1x1.png').read_bytes()
        return result


def plan(output, pages, records, check):
    from zo_course_ink_assets import digest
    pending, batch = [], {}
    for target,item in records.items():
        if pages is not None and item['page'] not in pages:
            continue
        path = (output/target).resolve()
        source = (ROOT/item['source']).resolve()
        if not path.is_relative_to(output/'assets/course_site_2027') or not source.is_relative_to(ROOT/LIBRARY):
            raise ValueError(target)
        current = digest(path.read_bytes())
        if digest(source.read_bytes()) != item['source_sha256']:
            raise ValueError(f'Changed cover source: {source}')
        if current == item['display_sha256']:
            continue
        if check or current != item['original_sha256']:
            raise ValueError(f'Unexpected cover: {target}')
        if path.suffix == '.png':
            batch[target] = item
        else:
            data = vector(source.read_bytes(),item['width_css'])
            if digest(data) != item['display_sha256']:
                raise ValueError(target)
            pending.append((path,current,data))
    for target,data in raster_batch(batch).items():
        item = batch[target]
        if digest(data) != item['display_sha256']:
            raise ValueError(f'Unexpected raster export: {target}')
        pending.append((output/target,item['original_sha256'],data))
    return pending
