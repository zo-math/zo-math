"""Rebuild a course SVG whose editable math labels are recorded alongside it."""

from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from zo_graphics import graphics_root

ROOT = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"
ET.register_namespace("", SVG[1:-1])
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")


def math_glyphs(expressions):
    cache = ROOT / ".quarto"
    cache.mkdir(exist_ok=True)
    document = r"""\documentclass[multi=mathlabel,border=0pt]{standalone}
\usepackage{fontspec,unicode-math}
\setmainfont{STIXTwoText-Regular.otf}
\setmathfont{STIXTwoMath.otf}
\newenvironment{mathlabel}{}{}
\standaloneenv{mathlabel}
\begin{document}
"""
    for expression in expressions:
        document += (
            r"\begin{mathlabel}\hbox{\vrule width0pt height18pt depth8pt\fontsize{10}{12}\selectfont "
            + expression + "}\\end{mathlabel}\n"
        )
    document += "\\end{document}\n"
    with tempfile.TemporaryDirectory(prefix="svg-math-", dir=cache) as directory:
        scratch = Path(directory)
        tex = scratch / "labels.tex"
        tex.write_text(document, encoding="utf-8")
        env = {**os.environ, "OSFONTDIR": str(graphics_root(ROOT) / "assets/fonts")}
        result = subprocess.run(
            ["lualatex", "-interaction=nonstopmode", "-halt-on-error", tex.name],
            cwd=scratch, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        if result.returncode:
            raise ValueError(result.stdout.decode("utf-8", errors="replace")[-5000:])
        subprocess.run(
            ["pdf2svg", str(scratch / "labels.pdf"), str(scratch / "label-%d.svg"), "all"],
            check=True,
        )
        return {
            expression: ET.parse(scratch / f"label-{index}.svg").getroot()
            for index, expression in enumerate(expressions, 1)
        }


def property_value(node, parents, key, default):
    while node is not None:
        if key in node.attrib:
            return node.get(key)
        for declaration in node.get("style", "").split(";"):
            name, separator, value = declaration.partition(":")
            if separator and name.strip() == key:
                return value.strip()
        node = parents.get(node)
    return default


def render(source, output):
    stem = source.name.removesuffix(".math-source.svg")
    mapping = json.loads(source.with_name(stem + ".math-labels.json").read_bytes())
    tree = ET.parse(source)
    parents = {child: parent for parent in tree.iter() for child in parent}
    available = list(tree.iter(SVG + "text"))
    jobs = []
    for item in mapping:
        label = item["label"]
        matches = [
            node for node in available
            if "".join(node.itertext()).strip() == label
            and abs(float(node.get("x", "0")) - item["x"]) < 0.001
            and abs(float(node.get("y", "0")) - item["y"]) < 0.001
        ]
        if not matches:
            raise ValueError(f"Label {label!r} at ({item['x']}, {item['y']}) is absent")
        node = matches[0]
        available.remove(node)
        jobs.append((node, item))
    glyphs = math_glyphs(sorted({item["tex"] for _, item in jobs}))
    for index, (node, item) in enumerate(jobs):
        glyph = copy.deepcopy(glyphs[item["tex"]])
        _, _, width, height = map(float, glyph.get("viewBox").split())
        prefix = f"ml{index}-"
        ids = {part.get("id"): prefix + part.get("id") for part in glyph.iter() if part.get("id")}
        for part in glyph.iter():
            for key, value in tuple(part.attrib.items()):
                if key == "id":
                    value = ids[value]
                elif value.startswith("#") and value[1:] in ids:
                    value = "#" + ids[value[1:]]
                else:
                    value = re.sub(r"url\(#([^)]*)\)", lambda m: f"url(#{ids.get(m[1], m[1])})", value)
                part.set(key, value)
            style = part.get("style", "")
            if "fill:rgb(0%,0%,0%)" in style:
                style = style.replace("fill:rgb(0%,0%,0%)", "fill:currentColor")
            if part.tag == SVG + "path" and "stroke:none" in style and "fill:" not in style:
                style += "fill:currentColor;"
            if style:
                part.set("style", style)
        size = item["size"]
        width *= size / 10 * 72.27 / 72
        height *= size / 10 * 72.27 / 72
        anchor = property_value(node, parents, "text-anchor", "start")
        baseline = property_value(node, parents, "dominant-baseline", "auto")
        x = item["x"] - {"middle": width / 2, "end": width}.get(anchor, 0)
        y = item["y"] + size * {
            "central": 0.32, "middle": 0.32, "hanging": 0.75, "text-before-edge": 0.75,
        }.get(baseline, 0) - 1.8 * size
        wrapper = ET.Element(SVG + "g", {
            "aria-label": item["label"], "data-tex": item["tex"],
            "color": property_value(node, parents, "fill", "#3E3A35"),
        })
        for key in ("transform", "opacity", "clip-path"):
            if node.get(key):
                wrapper.set(key, node.get(key))
        for key, value in (("x", x), ("y", y), ("width", width), ("height", height)):
            glyph.set(key, f"{value:.4f}")
        glyph.set("overflow", "visible")
        glyph.attrib.pop("version", None)
        wrapper.append(glyph)
        wrapper.tail = node.tail
        parent = parents[node]
        position = list(parent).index(node)
        parent.remove(node)
        parent.insert(position, wrapper)
    tree.write(output, encoding="utf-8", xml_declaration=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--screen-svg", type=Path)
    parser.add_argument("--reading-width-css", type=float)
    parser.add_argument("--ink-family", choices=("graph", "levels", "solid", "box", "venn", "table", "explicit"))
    parser.add_argument("--legacy-ink", action="store_true")
    args = parser.parse_args()
    if not args.source.name.endswith(".math-source.svg"):
        parser.error("source must end in .math-source.svg")
    if args.legacy_ink and (args.screen_svg or args.reading_width_css):
        parser.error("--legacy-ink is only for reproducing a pinned output")
    output = args.output or args.source.with_name(args.source.name.replace(".math-source.svg", ".svg"))
    render(args.source, output)
    if args.legacy_ink:
        return 0
    if args.ink_family is None:
        root=ET.parse(args.source).getroot()
        circles=[n for n in root.iter(SVG+"circle") if float(n.get("r","0"))>=18]
        args.ink_family="venn" if len(circles)>=2 else "solid"
    from zo_graphics import main as run_graphics
    command=["ink-clearance",str(output),str(args.screen_svg or output),"--family",args.ink_family]
    if args.reading_width_css is not None:
        command.extend(["--reading-width-css",str(args.reading_width_css)])
    if args.screen_svg is None:
        command.append("--finish-generated")
    return run_graphics(command)



if __name__ == "__main__":
    raise SystemExit(main())
