"""Rebuild the two raster figures whose maintained sources are vector."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from PIL import Image

from zo_course_ink_assets import ROOT, COURSE, write_asset
from zo_graphics import graphics_root

FIGURES = {
    "mat_phang_sac": ("b08-hinh-tong-hop-oxyz", "geometry", ".yaml", "solid", 494, 5),
    "dao_ham": ("de-mo-phong-3", "graph", ".tex", "graph", 460, 2),
}


def render(stem, staging):
    topic, command, suffix, family, reading_width, expected = FIGURES[stem]
    home = COURSE / "hoc-lieu-cap-khoa" / topic / "hinh"
    original = ROOT / home / f"{stem}.png"
    web = ROOT / "docs" / home / original.name
    source = ROOT / home / (stem + suffix)
    projected = staging / "display.svg"
    if command == "geometry":
        subprocess.run([sys.executable, "scripts/zo_python.py", "scripts/zo_graphics.py",
                        command, "build", str(source), str(staging / stem), "--legacy-ink"],
                       cwd=ROOT, check=True)
        raw = staging / f"{stem}.svg"
    else:
        # This exact export retains the approved tick labels and crop.
        raw = source.with_suffix(".svg")
    sys.path.insert(0, str(graphics_root()))
    from ink.zo_ink_svg import render_screen_svg, compact_round_marker
    data = render_screen_svg(raw.read_bytes(), family, reading_width, preserve_order=True)
    count = sum(compact_round_marker(marker) for layer in ET.fromstring(data)
                if layer.get("data-outline") == "points" for marker in layer.iter())
    if count != expected:
        raise ValueError(f"Expected {expected} markers, found {count}")
    projected.write_bytes(data)
    with Image.open(original) as image:
        pixels = image.width
    sample = staging / "sample.png"
    subprocess.run(["rsvg-convert", "-b", "white", "-w", str(8*pixels), "-o", str(sample), str(projected)], check=True)
    raster = staging / "display.png"
    with Image.open(sample) as image:
        image.save(raster, optimize=True)
    return (original, web), raster.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figure", choices=FIGURES)
    parser.add_argument("output", type=Path, help="Write the exact PNG to compare before integration")
    args = parser.parse_args()
    base = ROOT / ".quarto"
    base.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=base, prefix="ink-raster-") as folder:
        _, data = render(args.figure, Path(folder))
    write_asset(args.output, data)


if __name__ == "__main__":
    main()
