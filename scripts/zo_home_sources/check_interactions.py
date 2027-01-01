"""Inventory rendered website pages, including generated Quarto controls."""
from collections import Counter
from pathlib import Path
import re
from urllib.parse import urlsplit

import yaml


ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"


def check():
    counts = Counter()
    errors = []
    config = yaml.safe_load((ROOT / "_quarto.yml").read_text("utf8"))
    if config["format"]["html"].get("anchor-sections") is not False:
        errors.append("Quarto anchor-sections must be false")
    for path in DOCS.rglob("*.html"):
        html = path.read_text("utf8")
        if re.search(r"anchorJS\.add\s*\(|<a\b[^>]*\banchorjs-link\b|title=\"Copy to Clipboard\"", html):
            errors.append(f"{path}: generated anchor or English copy tooltip")
        if path.is_relative_to(DOCS / "assets"):
            counts["assets"] += 1
            continue
        styles = [urlsplit(x).path for x in re.findall(r'<link\b[^>]*href="([^"]+)"', html)]
        matches = [(name, url) for name, suffix in (
            ("site", "assets/zo_site/site.css"),
            ("course", "learning-format.css"),
            ("legacy", "assets/zo_site/legacy.css"),
        ) for url in styles if url.endswith(suffix)]
        if len(matches) != 1:
            errors.append(f"{path}: expected one interaction layer, found {matches}")
            continue
        name, url = matches[0]
        counts[name] += 1
        if not ((DOCS if url.startswith("/") else path.parent) / url.lstrip("/")).is_file():
            errors.append(f"{path}: missing {url}")
        if name == "site" and "assets/zo_site/article.css" in html:
            for marker in ('data-tip="Tải PDF"', 'data-tip="Sao chép"', 'data-tip="Mục lục"'):
                if marker not in html:
                    errors.append(f"{path}: missing {marker}")
    print(dict(counts))
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    check()
