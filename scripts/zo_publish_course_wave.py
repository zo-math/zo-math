"""Build and validate an isolated course release from existing canonical HTML."""
from __future__ import annotations

import argparse
import html
import json
import posixpath
import re
import shutil
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup

import zo_publish as p
from zo_html_dependencies import preview_files
from zo_publish_course import selected_indexes
from zo_publish_pages import merge_indexes


BASE = "content/thpt/on_thi_toan_thpt/"
HOME = BASE + "tot_nghiep_thpt/2027/"
LESSONS = BASE + "hoc_lieu/"
CATALOG = HOME + "chuyen-de.html"
NOTICE = (
    '<!doctype html><html lang="vi"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    '<meta name="robots" content="noindex, nofollow"><title>Trang này chưa phát hành</title>'
    '</head><body><main><h1>Trang này chưa phát hành</h1>'
    f'<p><a href="/{HOME}index.html">Về Ôn toán 2027</a></p>'
    '</main></body></html>\n'
)


def icon_link(name):
    href = posixpath.relpath("images/favicon.ico", posixpath.dirname(name))
    return f'<link href="{href}" rel="icon"/>'


def notice_for(name):
    notice = NOTICE.replace("</head>", icon_link(name) + "</head>")
    if name == "404.html":
        return notice
    # Keep notices usable under a nested local preview as well as at the domain root.
    back = posixpath.relpath(HOME + "index.html", posixpath.dirname(name))
    return notice.replace("/" + HOME + "index.html", back)


def selected_pages(config):
    pages = config.get("course_release_pages")
    if not isinstance(pages, list) or not pages or len(set(pages)) != len(pages):
        raise p.ConfigError("course_release_pages must contain unique HTML paths.")
    for name in pages:
        if (p.safe_relative(name, "course_release_pages") != name
                or not name.startswith((HOME, LESSONS)) or not name.endswith(".html")):
            raise p.ConfigError("Invalid course release page: " + name)
    if CATALOG not in pages or HOME + "index.html" not in pages:
        raise p.ConfigError("Course release requires Home and the catalog.")
    gateways = config.get("course_release_gateways", [])
    if not isinstance(gateways, list) or len(set(gateways)) != len(gateways):
        raise p.ConfigError("Invalid gateway list")
    for name in gateways:
        if (p.safe_relative(name, "gateway") != name or course_path(name)
                or not name.endswith(".html")):
            raise p.ConfigError("Invalid gateway: " + name)
    return set(pages) | set(gateways)


def course_path(name):
    return name.startswith((HOME, LESSONS))


def destination(value, origin):
    url = urlsplit(value)
    if url.scheme or url.netloc or not url.path:
        return None
    path = unquote(url.path)
    return posixpath.normpath(path.lstrip("/") if path.startswith("/")
                              else posixpath.join(posixpath.dirname(origin), path))


def catalog_groups(docs):
    soup = BeautifulSoup((docs / CATALOG).read_text("utf-8"), "html.parser")
    data = json.loads(soup.select_one("#page-data").get_text())["catalog"]
    items = {item["id"]: item for item in data}
    groups = []
    for section in soup.select(".topic-strands > .topic-strand"):
        title = section.select_one("h2").get_text(" ", strip=True)
        links = []
        for card in section.select(".topic-card-entry[data-course-page][href]"):
            key = card["data-course-page"]
            target = destination(card["href"], CATALOG)
            if target != destination(items[key]["url"], CATALOG):
                raise p.ConfigError("Catalog href differs from catalog data: " + key)
            links.append((key, items[key]["title"], target))
        groups.append((section["aria-labelledby"], title, links))
    if not groups or not all(links for _, _, links in groups):
        raise p.ConfigError("Catalog groups missing.")
    return groups


def update_switcher(text, name, groups):
    """Replace just the switcher list. Keep the existing interface and all learning HTML."""
    pattern = r'(<nav\b[^>]*class="course-switcher-list"[^>]*>).*?(</nav>)'
    if not re.search(pattern, text, re.S):
        return text
    sections = []
    for group, title, links in groups:
        heading = "course-switcher-" + group
        rows = []
        for key, label, target in links:
            href = posixpath.relpath(target, posixpath.dirname(name))
            current = ' aria-current="page"' if target == name else ""
            rows.append(f'<a data-course-page="{html.escape(key)}" '
                        f'href="{html.escape(href)}"{current}>{html.escape(label)}</a>')
        sections.append(f'<section class="course-switcher-strand" aria-labelledby="{heading}">'
                        f'<h3 id="{heading}">{html.escape(title)}</h3>{"".join(rows)}</section>')
    sections.append('<p class="course-switcher-empty" role="status" hidden>'
                    'Không tìm thấy chuyên đề.</p>')
    return re.sub(pattern, lambda match: match[1] + "".join(sections) + match[2],
                  text, count=1, flags=re.S)


def prepare_page(text, name, groups):
    text = update_switcher(text, name, groups)
    if name == LESSONS + "d0/index.html":
        # The editorial provenance is a QMD URL; the public destination is the
        # catalog. Preserve link text and classes and avoid exposing QMD paths.
        old = '../../tot_nghiep_thpt/2027/index.qmd#hoc-lieu-hien-co'
        old_html = '../../tot_nghiep_thpt/2027/index.html#hoc-lieu-hien-co'
        new = '../../tot_nghiep_thpt/2027/chuyen-de.html#chuyen-de'
        text = text.replace(f'data-canonical-href="{old}"', f'data-canonical-href="{new}"')
        text = text.replace(f'href="{old_html}"', f'href="{new}"')
    return text


def held_asset(name, pages):
    """No assets from a withheld lesson directory, except public card art in shared assets."""
    if name.startswith(LESSONS):
        folder = name[len(LESSONS):].split("/", 1)[0]
        return not any(page.startswith(LESSONS + folder + "/") for page in pages)
    if name.startswith(HOME + "hoc-lieu-cap-khoa/"):
        material_base = HOME + "hoc-lieu-cap-khoa/"
        folder = name[len(material_base):].split("/", 1)[0]
        return not any(page.startswith(material_base + folder + "/") for page in pages)
    return False


def held_path(name, config, pages):
    """Only the named withheld topics and branches affect the whole public site."""
    if name.startswith(LESSONS):
        folder = name[len(LESSONS):].split("/", 1)[0]
        if re.fullmatch(r"r[1-8]_g\d{2}", folder):
            return not any(page.startswith(LESSONS + folder + "/") for page in pages)
    owned_assets = re.match(r"assets/zo_web_2027/(r[1-8]_g\d{2})(?:_revision_[^/]+)?/", name)
    if owned_assets:
        folder = owned_assets[1]
        return not any(page.startswith(LESSONS + folder + "/") for page in pages)
    material_base = HOME + "hoc-lieu-cap-khoa/"
    if name.startswith(material_base):
        relative = name[len(material_base):]
        for entry in config.get("course_release_held_materials", []):
            if relative == entry or (entry.endswith("/") and relative.startswith(entry)):
                if name in pages:
                    return False
                if not name.endswith((".html", ".htm", ".pdf")) and entry.endswith("/"):
                    return not any(page.startswith(material_base + entry) for page in pages)
                return True
    return False


TITLE_INDEX = 'assets/zo_site/pages.json'


def held_titles(tree, config, pages):
    titles = json.loads((tree / TITLE_INDEX).read_bytes())
    if not isinstance(titles, dict) or not all(isinstance(v, str) for v in titles.values()):
        raise ValueError('Invalid site title index')
    hidden = {key for key in titles if held_path(destination(key, 'index.html') or '', config, pages)}
    return titles, hidden


def release_issues(tree, files, config):
    """Also used by the normal publication validator to prevent a full-tree release."""
    if not config.get("course_release_pages"):
        return []
    pages = selected_pages(config)
    issues = []
    if TITLE_INDEX in files:
        try:
            _, hidden = held_titles(tree, config, pages)
            issues.extend({'type':'course-wave-unreleased-index','path':TITLE_INDEX,'target':name}
                          for name in sorted(hidden))
        except (OSError, ValueError):
            issues.append({'type':'course-wave-invalid-index','path':TITLE_INDEX})
    for name in sorted(files):
        if not held_path(name, config, pages):
            continue
        if name.endswith(".html") and name not in pages:
            if (tree / name).read_bytes() not in (NOTICE.encode("utf-8"), notice_for(name).encode("utf-8")):
                issues.append({"type": "course-wave-unreleased-html", "path": name})
        elif name not in pages:
            issues.append({"type": "course-wave-unreleased-asset", "path": name})
        if name.lower().endswith(".pdf") and config.get("course_pdfs_paused"):
            issues.append({"type": "course-wave-paused-pdf", "path": name})
    for name in ("search.json", "sitemap.xml"):
        if name not in files:
            continue
        try:
            if name.endswith(".json"):
                values = [value for record in json.loads((tree / name).read_text("utf-8"))
                          for _, value in p.search_navigation_targets(record)]
            else:
                values = [node.text for node in ElementTree.parse(tree / name).iter()
                          if node.tag.split("}")[-1] == "loc"]
            for value in values:
                target = unquote(urlsplit(value).path).lstrip("/")
                if target.endswith("/"):
                    target += "index.html"
                if held_path(target, config, pages):
                    issues.append({"type": "course-wave-unreleased-index", "path": name, "target": target})
        except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError):
            issues.append({"type": "course-wave-invalid-index", "path": name})
    return issues


def visible_titles(docs, pages):
    titles = json.loads((docs / TITLE_INDEX).read_bytes())
    return json.dumps({name: titles[name] for name in sorted(pages)}, ensure_ascii=False, indent=1)


def build(root, output, config):
    docs = (root / "docs").resolve()
    pages = selected_pages(config)
    if output.exists():
        raise p.ConfigError("Use a new candidate directory: " + str(output))
    groups = catalog_groups(docs)
    dependencies = preview_files(docs, [docs / name for name in pages], follow_html_links=False)
    for path in list(dependencies):
        if path.suffix.lower() in {".ttf", ".otf", ".woff", ".woff2"}:
            dependencies.update(path.parent.glob("OFL*.txt"))
    paths = {path.relative_to(docs).as_posix() for path in dependencies}
    if config.get('course_release_gateways'):
        paths.update({'favicon.ico', 'images/favicon.ico', 'assets/zo_site/search-worker.js', 'site_libs/quarto-search/fuse.min.js',
                      'assets/zo_site/thot-trac.webm'})
        # Existing public PDF downloads stay in the baseline. Never package a PDF.
        paths = {n for n in paths if not (n.endswith('.pdf') and not course_path(n))}
    for name in paths - pages:
        if (name.endswith((".html", ".htm", ".pdf")) or held_asset(name, pages)
                or p.path_denied(name, config["denylist"]["paths"], config["denylist"]["globs"])):
            raise p.ConfigError("Unapproved dependency: " + name)
    source_hashes = {name: p.sha256(docs / name) for name in paths}
    output.mkdir(parents=True)
    for name in sorted(paths):
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(docs / name, target)
    notices = {target for _, _, links in groups for _, _, target in links if target not in pages}
    # Keep withheld course URLs, including direct links to exercise/solution pages.
    # Other existing public utilities are outside this release payload.
    for folder in (docs / HOME, docs / LESSONS):
        for path in folder.rglob("*.html"):
            name = path.relative_to(docs).as_posix()
            if held_path(name, config, pages) and not p.path_denied(name, config["denylist"]["paths"], config["denylist"]["globs"]):
                notices.add(name)
    fallback_notices = set()
    for name in sorted(pages):
        original = (docs / name).read_text("utf-8")
        updated = prepare_page(original, name, groups)
        if updated != original:
            # Only switcher markup changes, and all link destinations stay canonical.
            p.write_text_lf(output / name, updated)
        soup = BeautifulSoup(updated, "html.parser")
        for link in soup.select("a[href]"):
            target = destination(link["href"], name)
            if target and target.endswith(".html") and held_path(target, config, pages):
                notices.add(target)
            elif (target and target.endswith(".html") and course_path(target)
                  and target not in pages and not p.path_denied(
                      target, config["denylist"]["paths"], config["denylist"]["globs"])):
                fallback_notices.add(target)
    notices.update(fallback_notices)
    for name in sorted(notices | {"404.html"}):
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        p.write_text_lf(target, notice_for(name))
    if TITLE_INDEX in paths:
        p.write_text_lf(output / TITLE_INDEX, visible_titles(docs, pages))
    selected_indexes(output, sorted(pages), config, allow_body=True)
    # Preserve exact canonical assets and detect concurrent edits during packaging.
    if any(p.sha256(docs / name) != digest for name, digest in source_hashes.items()):
        raise p.ConfigError("Canonical files changed while preparing the candidate.")
    manifest = p.tree_manifest(output)
    issues = validate(output, config, source_hashes, notices)
    return {"pages": sorted(pages), "notices": sorted(notices), "fallback_notices": sorted(fallback_notices),
            "source_hashes": source_hashes,
            "manifest": manifest, "issues": issues}


def validate(tree, config, source_hashes, notices):
    pages = selected_pages(config)
    files = set(p.tree_manifest(tree)["files"])
    expected = set(source_hashes) | set(notices) | {"404.html", "search.json", "sitemap.xml"}
    issues = release_issues(tree, files, config)
    # The standalone course has its own required-page inventory. The ordinary
    # whole-site policy remains applicable to every file and dependency.
    policy = dict(config, required_files=sorted(pages | {"404.html", "search.json", "sitemap.xml"}))
    public_manifest = p.build_manifest(tree, policy)
    issues.extend(public_manifest["issues"])
    if set(public_manifest["files"]) != files:
        issues.append({"type": "not-public-allowlisted", "paths": sorted(files - set(public_manifest["files"]))})
    if files != expected:
        issues.append({"type": "inventory", "missing": sorted(expected - files), "extra": sorted(files - expected)})
    for name in sorted(set(source_hashes) - pages):
        if name == TITLE_INDEX:
            if (tree / name).read_text('utf-8').strip() != visible_titles(Path(__file__).resolve().parents[1] / "docs", pages):
                issues.append({"type": "title-index-scope"})
            continue
        if name in files and p.sha256(tree / name) != source_hashes[name]:
            issues.append({"type": "asset-hash", "path": name})
    for name in sorted(set(notices) | {"404.html"}):
        if name in files and (tree / name).read_bytes() != notice_for(name).encode("utf-8"):
            issues.append({"type": "notice-hash", "path": name})
    indexed = {record["href"].split("#", 1)[0] for record in json.loads((tree / "search.json").read_text("utf-8"))}
    mapped = {urlsplit(node.text).path.lstrip("/") for node in ElementTree.parse(tree / "sitemap.xml").iter()
              if node.tag.split("}")[-1] == "loc"}
    if indexed != pages or mapped != pages:
        issues.append({"type": "index-scope"})
    if any(name.lower().endswith(".pdf") for name in files):
        issues.append({"type": "pdf-in-html-wave"})
    return issues


def assemble(tree, baseline, output, config):
    """Overlay the checked release onto an existing public tree in a new directory."""
    if output.exists() or output == tree or output == baseline:
        raise p.ConfigError("Use a new assembled-candidate directory.")
    pages = selected_pages(config)
    before = p.tree_manifest(baseline, True)
    payload = p.tree_manifest(tree)
    # Drop old bytes at held routes even if the incoming payload has no such file.
    removed = {name for name in before["files"] if held_path(name, config, pages)}
    removed |= {name for name in before["files"] if p.paused_course_pdf(name, config)}
    output.mkdir(parents=True)
    p.copy_manifest(baseline, output, {"files": {name: item for name, item in before["files"].items()
                                                if name not in removed}})
    # Keep the whole site's established 404 and global indexes.
    receipt = json.loads(tree.with_name(tree.name + ".json").read_text("utf-8"))
    preserve = set(receipt.get("fallback_notices", [])) & set(before["files"])
    overlay = {name: item for name, item in payload["files"].items()
               if name not in {"404.html", "search.json", "sitemap.xml"} | preserve}
    p.copy_manifest(tree, output, {"files": overlay})
    # Retain old public search results, replacing only the selected pages.
    merge_indexes(baseline, tree, output, sorted(pages), config)
    search = json.loads((output / "search.json").read_text("utf-8"))
    def kept(value):
        name = unquote(urlsplit(value).path).lstrip("/")
        if name.endswith("/"):
            name += "index.html"
        return not held_path(name, config, pages) and name not in removed
    search = [item for item in search if all(kept(value) for _, value in p.search_navigation_targets(item))]
    p.write_text_lf(output / "search.json", json.dumps(search, ensure_ascii=False, indent=2) + "\n")
    if (output / TITLE_INDEX).is_file():
        titles, hidden = held_titles(output, config, pages)
        visible = {name:title for name,title in titles.items() if name not in hidden}
        if config.get("course_release_gateways"):
            # The worker scopes body hits to this index. Include real baseline HTML,
            # excluding draft content, fallback notices and withheld lessons.
            for name, title in json.loads((Path(__file__).resolve().parents[1] / 'docs' / TITLE_INDEX).read_bytes()).items():
                if (name in before['files'] and name.endswith('.html') and kept(name)
                        and name not in receipt['notices'] and name not in visible
                        and (output/name).read_bytes() not in (NOTICE.encode(), notice_for(name).encode())):
                    visible[name] = title
        p.write_text_lf(output / TITLE_INDEX, json.dumps(visible, ensure_ascii=False, indent=1))
    sitemap = ElementTree.parse(output / "sitemap.xml").getroot()
    for entry in list(sitemap):
        locations = [node.text for node in entry if node.tag.split("}")[-1] == "loc"]
        if any(not kept(value) for value in locations):
            sitemap.remove(entry)
    p.write_text_lf(output / "sitemap.xml", ElementTree.tostring(sitemap, encoding="unicode") + "\n")
    merged = p.tree_manifest(output)
    index_result = p.normalize_public_indexes(output, merged, config)
    merged = p.tree_manifest(output)
    issues = list(index_result["issues"])
    issues.extend(release_issues(output, set(merged["files"]), config))
    policy = p.build_manifest(output, config)
    issues.extend(policy["issues"])
    issues.extend(p.validate_public(output, merged, config)["issues"])
    if set(policy["files"]) != set(merged["files"]):
        issues.append({"type": "not-public-allowlisted", "paths": sorted(set(merged["files"]) - set(policy["files"]))})
    if p.tree_manifest(baseline, True) != before:
        issues.append({"type": "baseline-changed"})
    return {"baseline": str(baseline), "payload": str(tree), "manifest": merged,
            "diff": p.exact_diff(before, merged), "issues": issues}


def serve(tree, port):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(tree), **kwargs)

        def send_error(self, code, message=None, explain=None):
            if code == 404:
                body = (tree / "404.html").read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
            else:
                super().send_error(code, message, explain)

        def list_directory(self, path):
            self.send_error(404)
            return None

    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


def run(root, config_path, config, command, candidate_dir, port=8894):
    tree = (root / candidate_dir).resolve()
    if not tree.is_relative_to(root / "_audit") or tree == root / "_audit":
        raise p.ConfigError("Candidate must be a separate directory under _audit/.")
    receipt = tree.with_name(tree.name + ".json")
    if command == "serve":
        serve(tree, port)
        return 0
    if command == "prepare":
        result = build(root, tree, config)
        result["config_sha256"] = p.sha256(config_path)
        p.write_text_lf(receipt, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    else:
        result = json.loads(receipt.read_text("utf-8"))
        result["issues"] = validate(tree, config, result["source_hashes"], result["notices"])
        if p.tree_manifest(tree) != result["manifest"]:
            result["issues"].append({"type": "candidate-changed"})
        if result.get("config_sha256") != p.sha256(config_path):
            result["issues"].append({"type": "release-config-changed"})
        for name, digest in result["source_hashes"].items():
            canonical = root / "docs" / name
            if not canonical.is_file() or p.sha256(canonical) != digest:
                result["issues"].append({"type": "canonical-changed", "path": name})
    print(json.dumps({"pages": len(result["pages"]), "notices": len(result["notices"]),
                      "files": len(result["manifest"]["files"]), "issues": result["issues"],
                      "candidate": str(tree), "receipt": str(receipt)}, ensure_ascii=False, indent=2))
    return int(bool(result["issues"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "validate", "assemble", "serve"])
    parser.add_argument("--candidate-dir", required=True)
    parser.add_argument("--config", default="publish_public.yml")
    parser.add_argument("--port", type=int, default=8894)
    parser.add_argument("--baseline")
    parser.add_argument("--assembled-dir")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    config_path, config = p.load_config(root, args.config)
    if args.command == "assemble":
        if not args.baseline or not args.assembled_dir:
            parser.error("assemble requires --baseline and --assembled-dir")
        if run(root, config_path, config, "validate", args.candidate_dir):
            return 1
        output = (root / args.assembled_dir).resolve()
        if not output.is_relative_to(root / "_audit") or output == root / "_audit":
            raise p.ConfigError("Assembled candidate must be a separate directory under _audit/.")
        result = assemble((root / args.candidate_dir).resolve(), Path(args.baseline).resolve(), output, config)
        p.write_text_lf(output.with_name(output.name + ".json"),
                        json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps({"files": len(result["manifest"]["files"]), "issues": result["issues"],
                          "candidate": str(output)}, ensure_ascii=False, indent=2))
        return int(bool(result["issues"]))
    return run(root, config_path, config, args.command, args.candidate_dir, args.port)


if __name__ == "__main__":
    raise SystemExit(main())
