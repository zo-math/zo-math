"""Required package-owned, approved cover binding; no default image."""
from pathlib import Path
import hashlib
from io import BytesIO
import json
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
from bs4 import BeautifulSoup

BASE = Path("content/thpt/on_thi_toan_thpt/hoc_lieu")
WEBSITE_LIBRARY = BASE.parent / 'tot_nghiep_thpt/2027/_quy_trinh/anh_bia'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def website_library(root):
    path = root / WEBSITE_LIBRARY / 'manifest.json'
    if not path.is_file():
        return {}
    manifest = json.loads(path.read_text(encoding='utf-8'))
    return manifest['covers'] if manifest.get('website', {}).get('active') else {}


def website_cover_file(root, package, ratio, suffix, library):
    """Resolve a checked export from the course's selected website cover library."""
    kind = suffix.removeprefix('.')
    record = library[package]
    variant = record['sidebar_export'] if ratio == 'sidebar' else record['formats'][ratio]
    folder = (root / WEBSITE_LIBRARY / package).resolve()
    path = (folder / variant[kind]).resolve()
    if not folder.is_relative_to(root.resolve() / WEBSITE_LIBRARY) or path.parent != folder:
        raise ValueError('Website cover must belong to its library folder: ' + package)
    if path.suffix != suffix or digest(path) != variant[f'{kind}_sha256']:
        raise ValueError('Website cover differs from its verified export: ' + package)
    return path


def square_catalog_cover(root, package, source, art_registry, library=None):
    """Use the selected square export or center the current cover without cropping."""
    from PIL import Image
    from zo_topic_art import load_master

    if library and package in library:
        suffix = '.png' if package in art_registry['packages'] else source.suffix
        image = website_cover_file(root, package, '1x1', suffix, library)
        return suffix, image.read_bytes()

    if package in art_registry['packages']:
        manifest_path, manifest, _ = load_master(root, package, art_registry)
        variant = manifest['variants']['1x1']
        image = (manifest_path.parent / variant['file']).resolve()
        if not image.is_relative_to(manifest_path.parent) or digest(image) != variant['sha256']:
            raise ValueError('Invalid square cover: ' + package)
        with Image.open(image) as opened:
            if opened.width != opened.height or list(opened.size) != variant['dimensions']:
                raise ValueError('Wrong square cover dimensions: ' + package)
        return '.png', image.read_bytes()

    if source.suffix == '.svg':
        svg = ElementTree.fromstring(source.read_bytes())
        width, height = (float(v) for v in svg.attrib['viewBox'].replace(',', ' ').split()[2:])
        if width <= 0 or height <= 0:
            raise ValueError('Invalid cover viewBox: ' + package)
        size = f'{max(width, height):g}'
        svg.set('width', size)
        svg.set('height', size)
        svg.set('preserveAspectRatio', 'xMidYMid meet')
        return '.svg', ElementTree.tostring(svg, encoding='utf-8', default_namespace=None)

    with Image.open(source) as opened:
        image = opened.convert('RGBA')
    size = max(image.size)
    square = Image.new('RGBA', (size, size))
    square.paste(image, ((size - image.width) // 2, (size - image.height) // 2))
    result = BytesIO()
    square.save(result, format='PNG', optimize=True)
    return '.png', result.getvalue()

def load_cover(root, package, *, allow_direction_approved=False):
    root = Path(root).resolve()
    if Path(package).name != package or package in {".", ".."}:
        raise ValueError("Invalid package identity")
    folder = root / BASE / package
    record = json.loads((folder / "giao_dien/anh_bia.json").read_text(encoding="utf-8"))
    if record.get("schema_version") != 1 or record.get("package") != package:
        raise ValueError("Cover declaration belongs to another package")
    allowed = record.get("approval") == "approved" or (allow_direction_approved and record.get("approval") == "direction_approved" and record.get("image_acceptance") == "pending_owner_review")
    if not allowed or not all(str(record.get(k, "")).strip() for k in ["selection_reason", "approval_evidence"]):
        raise ValueError("Cover needs selection rationale and explicit approval evidence")
    image = (folder / record["image"]).resolve()
    if not image.is_relative_to(folder.resolve()) or not image.is_file():
        raise ValueError("Cover must be an existing source asset owned by this package")
    if digest(image) != record.get("sha256"):
        raise ValueError("Cover differs from the approved image; review before rendering")
    # Renaming or copying another package's picture must not evade ownership.
    for other in (root / BASE).glob("*/giao_dien/anh_bia.json"):
        if other.parent.parent.name == package:
            continue
        data = json.loads(other.read_text(encoding="utf-8"))
        if data.get("sha256") == record["sha256"]:
            raise ValueError("Cover duplicates another package's declared image")
    return image

def check_html(root, package, html_path, *, allow_direction_approved=False):
    expected = load_cover(root, package, allow_direction_approved=allow_direction_approved)
    html_path = Path(html_path)
    doc = BeautifulSoup(html_path.read_text(encoding="utf-8"), "html.parser")
    images = doc.select(".hero-art img")
    if len(images) != 1:
        raise ValueError("Package HTML must display exactly one declared cover")
    url = urlsplit(images[0].get("src", ""))
    if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
        raise ValueError("Package cover must use a local generated asset")
    actual = (html_path.parent / unquote(url.path)).resolve()
    if not actual.is_file() or digest(actual) != digest(expected):
        raise ValueError("Rendered HTML does not display this package's approved cover")
    return True


def print_cover(root, package, destination, *, allow_direction_approved=False):
    """Vector format conversion of the declared cover; no artwork regeneration."""
    import shutil, subprocess
    source=load_cover(root,package,allow_direction_approved=allow_direction_approved)
    binary=shutil.which('inkscape')
    if not binary:raise ValueError('Inkscape required for approved vector cover conversion')
    subprocess.run([binary,str(source),'--export-type=pdf','--export-filename='+str(destination)],check=True,capture_output=True)
    from pypdf import PdfReader
    reader=PdfReader(destination)
    if len(reader.pages)!=1:raise ValueError('Cover must be a single vector page')
    # LuaTeX adds its own Form transparency group when importing a PDF page.
    # Remove the converter's page group in this intermediate conversion to
    # prevent two /Group keys in the resulting book's Form dictionary.
    from pypdf import PdfWriter
    from pypdf.generic import NameObject
    import io
    writer=PdfWriter();page=reader.pages[0];page.pop(NameObject('/Group'),None);writer.add_page(page)
    stream=io.BytesIO();writer.write(stream);Path(destination).write_bytes(stream.getvalue())
    return source
