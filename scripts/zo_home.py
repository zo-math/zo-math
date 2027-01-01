"""Build the home, gateways and article layouts, or finish their Quarto render."""
import argparse
import json
import os
from html import escape
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from bs4 import BeautifulSoup

from zo_course_site_sources.course_palette import stylesheet
from zo_home_sources.articles import ARTICLES, article_page
from zo_home_sources.footer import FOOTER, footer_page
from zo_home_sources.interactions import legacy_pages
import zo_share

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "scripts/zo_home_sources"
DESIGN = ROOT / "_design/ngon_ngu_thiet_ke_zo_math_0_4/07_mau_thi_giac"
SITE = Path("assets/zo_site")


def read(path):
    return path.read_text(encoding="utf-8")


def local_page(output, href):
    url = urlsplit(href)
    path = (output / unquote(url.path)).resolve()
    return (not url.scheme and not url.netloc and path.is_relative_to(output)
            and path.suffix == ".html" and path.is_file())


def page_titles(output, document):
    """Project the current Quarto search index to existing HTML pages only."""
    titles = {"index.html": "Trang chủ"}
    for link in document.select(".course-strip a, #nav a, footer nav > a, .legacy a"):
        href = link["href"]
        if local_page(output, href):
            label = link.get_text(strip=True) or link["aria-label"]
            titles.setdefault(href, label)
    titles[document.select_one(".enter-course")["href"]] = "Ôn toán 2027"
    titles[document.select_one(".list-topics")["href"]] = "Danh sách chuyên đề Ôn toán 2027"
    index = output / "search.json"
    if index.exists():
        for entry in json.loads(read(index)):
            href = entry["href"].split("#")[0].removeprefix("./")
            if entry.get("title") and href not in titles and local_page(output, href):
                titles[href] = entry["title"]
    return json.dumps(titles, ensure_ascii=False, indent=1).encode()


PAGES = {"home": Path("index.html"), "thpt": Path("content/thpt/index.html"),
         "courses": Path("content/khoa_hoc/index.html"),
         "di_tim": Path("content/di_tim/index.html"),
         "cong_cu": Path("content/cong_cu/index.html"),
         "kien_tao": Path("content/kien_tao/index.html")}


def gateway_page(home, path):
    _, metadata, source = read(ROOT / path.with_suffix(".qmd")).split("---", 2)
    info = yaml.safe_load(metadata)
    body = BeautifulSoup("\n".join(source.strip().splitlines()[1:-1]), "html.parser")
    if path == PAGES["thpt"]:
        slot, = body.find_all(string=lambda text: text and text.strip() == "course-strip")
        strip = home.select_one(".course-strip")
        strip["id"] = "ôn-thi-toán-thpt"
        slot.replace_with(strip)
    home.main.clear()
    home.main["class"] = "wrap gateway"
    home.main.append(body)
    home.title.string = info["title"] + " · ZO Math"
    home.select_one('meta[name="description"]')["content"] = info["description"]
    home.select_one('link[rel="canonical"]')["href"] += path.parent.as_posix() + "/"
    current = home.select_one(f'#nav a[href="{path.as_posix()}"]')
    current["href"] = "#top"
    current["aria-current"] = "page"
    for attr in ("href", "src"):
        for tag in home.select(f"[{attr}]"):
            url = tag[attr]
            if not url.startswith(("#", "/")) and not urlsplit(url).scheme:
                tag[attr] = "../" * len(path.parent.parts) + url
    if len(home.select("h1")) != 1 or (path == PAGES["thpt"] and len(home.select(".course-strip a")) != 2):
        raise ValueError("Invalid gateway page")
    return str(home).replace("viewbox=", "viewBox=").encode()


def build(output, check, pages):
    website = yaml.safe_load(read(ROOT / "_quarto.yml"))["website"]
    social = BeautifulSoup(website["page-footer"]["center"], "html.parser")
    links = "".join(f'<a href="{escape(a["href"])}">{escape(a["title"])}</a>'
                    for a in social.select('a[title][href^="https://"]'))
    _, metadata, source = read(ROOT / "index.qmd").split("---", 2)
    block = source.strip().splitlines()
    if block[0] != "```{=html}" or block[-1] != "```":
        raise ValueError("Expected one HTML block in index.qmd")
    body = "\n".join(block[1:-1]) + "\n" + read(TEMPLATES / "anchors.html.in")
    html = (read(TEMPLATES / "shell.html.in")
            .replace("{{description}}", escape(yaml.safe_load(metadata)["description"]))
            .replace("{{social}}", links).replace("{{body}}", body)
            .replace("{{analytics}}", read(ROOT / "assets/html/web-analytics.html")))
    doc = BeautifulSoup(html, "html.parser")
    if len(doc.select("h1")) != 1 or not links or "_audit/" in html:
        raise ValueError("Invalid home page")
    files = {SITE / name: (ROOT / SITE / name).read_bytes() for name in
             ("site.js", "search-worker.js", "site.css", "thot-trac.webp", "thot-trac.webm")}
    files[SITE / "zo-colors.css"] = stylesheet(ROOT)
    files[SITE / "ZO-Math.svg"] = (ROOT / "_design/bieu-tuong-thot-trac/ZO-Math.svg").read_bytes()
    files[SITE / "logo.svg"] = (DESIGN / "logos_thu_nghiem/trong-suot/do/horizontal.svg").read_bytes()
    for weight in ("Regular", "SemiBold"):
        name = f"BeVietnamPro_{weight}.ttf"
        files[SITE / name] = (DESIGN / "assets" / name).read_bytes()
    favicon = Path(website["favicon"])
    files[favicon] = (ROOT / favicon).read_bytes()
    # Also serve the conventional root URL from the same approved bytes.
    files[Path("favicon.ico")] = files[favicon]
    # Keep the case-sensitive public URL shared with the existing site.
    files[Path("assets/fonts/STIXTwoText-Semibold.woff2")] = (
        ROOT / "assets/fonts/STIXTwoText-SemiBold.woff2"
    ).read_bytes()
    # This illustration belongs to the course. Reuse its existing public URL.
    image = Path(doc.select_one(".course-strip img")["src"])
    files[image] = (ROOT / image).read_bytes()
    files[SITE / "pages.json"] = page_titles(output, doc)
    if FOOTER.keys() & set(pages):
        for name in ("about.css", "about.js"):
            files[SITE / name] = (ROOT / SITE / name).read_bytes()
        for key, path in FOOTER.items():
            if key in pages:
                files[path] = footer_page(ROOT, html, key, files)
    for key, path in ARTICLES.items():
        if key in pages:
            files[path] = article_page(read(output / path), html, key)
            for name in ("article.css", "article.js"):
                files[SITE / name] = (ROOT / SITE / name).read_bytes()
    if "home" in pages:
        files[PAGES["home"]] = html.encode()
    records = {}
    for key in pages:
        if key == "home" or key in ARTICLES or key in FOOTER:
            continue
        path = PAGES[key]
        gateway = BeautifulSoup(html, "html.parser")
        files[path] = gateway_page(gateway, path)
        href = path.as_posix()
        records[href] = dict(objectID=href, href=href, title=gateway.h1.get_text(strip=True),
                             section="", text=gateway.main.get_text(" ", strip=True))
    # Keep the order of unrelated Quarto records stable across single-page builds.
    index = output / "search.json"
    if records and index.exists():
        entries = json.loads(read(index))
        updated = []
        for entry in entries:
            href = entry["href"].split("#")[0].removeprefix("./")
            if href not in records:
                updated.append(entry)
            elif records[href] is not None:
                updated.append(records[href])
                records[href] = None
        updated.extend(record for record in records.values() if record is not None)
        if entries != updated:
            files[Path("search.json")] = json.dumps(updated, ensure_ascii=False, indent=2).encode()
    files.update(zo_share.assets())
    stale = []
    for path, data in files.items():
        if path.suffix == '.html':
            data = zo_share.project(data.decode('utf8'), path).encode()
        dest = output / path
        if dest.is_file() and dest.read_bytes() == data:
            continue
        if check:
            stale.append(str(path))
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(dest)
    if stale:
        raise ValueError(f"Stale site outputs: {stale}")
    print("Updated or verified:", *pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--post-render", action="store_true")
    groups = {"articles": list(ARTICLES), "footer": list(FOOTER)}
    parser.add_argument("--page", choices=[*PAGES, *ARTICLES, *FOOTER, *groups, "legacy"], default="home")
    args = parser.parse_args()
    pages = groups.get(args.page, [args.page])
    output = ROOT / "docs"
    if args.page == "legacy" and not args.post_render:
        legacy_pages(ROOT, output, output.rglob("*.html"), args.check)
        return
    if args.post_render:
        output = Path(os.getenv("QUARTO_PROJECT_OUTPUT_DIR") or output).resolve()
        listing = os.getenv("QUARTO_USE_FILE_FOR_PROJECT_OUTPUT_FILES")
        paths = read(Path(listing)) if listing else os.getenv("QUARTO_PROJECT_OUTPUT_FILES", "")
        rendered = {(ROOT / p).resolve() for p in paths.splitlines()}
        pages = [key for key, path in (PAGES | ARTICLES | FOOTER).items() if output / path in rendered]
    if pages:
        build(output, args.check, pages)
    if args.post_render:
        legacy_pages(ROOT, output, rendered, False)


if __name__ == "__main__":
    main()
