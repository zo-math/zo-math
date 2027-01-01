"""Fit the two existing Quarto essays into the public site shell."""
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from .footer import copy_button
from .interactions import remove_heading_anchor

TITLES = {"diu_dang_va_gai_goc": "Dịu dàng và gai góc",
          "tien_thoai_nhip_nhang": "Tiến thoái nhịp nhàng"}
ARTICLES = {slug: Path("content/kien_tao") / slug / (slug + ".html") for slug in TITLES}


def article_page(source, shell, key):
    old = BeautifulSoup(source, "html.parser")
    page = BeautifulSoup(shell, "html.parser")
    path = ARTICLES[key]
    page.main.clear()
    page.main["class"] = "wrap reading"
    page.title.string = TITLES[key] + " · ZO Math"
    page.select_one('[rel="canonical"]')["href"] += path.as_posix()
    page.select_one('meta[name="description"]').replace_with(old.select_one('meta[name="description"]'))
    for tag in old.select('meta[name="author"], meta[name="quarto:offset"]'):
        page.head.append(tag)
    page.select_one('#nav a[href="content/kien_tao/index.html"]')["aria-current"] = "location"
    for tag in page.select("[href], [src]"):
        attr = "href" if tag.has_attr("href") else "src"
        url = tag[attr]
        if not url.startswith(("#", "/")) and not urlsplit(url).scheme:
            tag[attr] = "../" * len(path.parent.parts) + url

    # Preserve Quarto's typesetting, copy controls and citation/cross-reference previews.
    for tag in old.head.select("script, link[rel=stylesheet]"):
        url = tag.get("src", tag.get("href", ""))
        if any(s in url for s in ("mathjax@", "clipboard.min", "anchor.min", "tippy.",
                                  "popper.min", "bootstrap-icons.css")) or any(
                s in tag.get_text() for s in ("MathJax =", "const typesetMath")):
            page.head.append(tag)
    page.head.append(page.new_tag("link", rel="stylesheet", href="../../../assets/zo_site/article.css"))
    page.head.append(page.new_tag("script", src="../../../assets/zo_site/article.js", defer=""))
    runtime = old.select_one("#quarto-html-after-body")
    # Keep Quarto's clipboard integration while using only the site's own tooltip.
    runtime.string = (remove_heading_anchor(runtime.string)
                      .replace('button.getAttribute("title")', 'button.getAttribute("data-tip")')
                      .replace('button.setAttribute("title",', 'button.setAttribute("data-tip",')
                      .replace('"Copied!"', '"Đã sao chép"'))
    page.body.append(runtime)
    title = old.select_one("#title-block-header")
    title.name = "div"
    if not title.select_one("details"):
        abstract = title.select_one(".abstract")
        abstract.name = "details"
        abstract.select_one(".block-title").name = "summary"
        title.select_one(".quarto-title-meta").append(old.select_one(".zo-pdf-download"))
    toc = old.select_one("#TOC")
    if not toc.select_one('[href="#quarto-appendix"]'):
        item = page.new_tag("li")
        link = page.new_tag("a", href="#quarto-appendix")
        link.string = "Tài liệu và trích dẫn"
        item.append(link)
        toc.ul.append(item)
    other = next(k for k in TITLES if k != key)
    siblings = "".join(
        f'<a href="../{slug}/{slug}.html"' + (' aria-current="page"' if slug == key else '')
        + f'>{title_text}</a>' for slug, title_text in TITLES.items())
    aside = BeautifulSoup(f"""
<aside class="reading-guide" aria-label="Điều hướng bài viết">
<div class="guide-bar wrap">
<div class="guide-section">
<button type="button" aria-label="Điều hướng Kiến tạo" data-tip="Điều hướng Kiến tạo"
 aria-expanded="false" aria-controls="quarto-sidebar">
<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24">
<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4V20M5.5 8H6.5M5.5 12H6.5"/></svg>
</button>
<a href="../index.html">Kiến tạo</a>
</div>
<a href="#title-block-header"></a>
<button type="button" aria-label="Mục lục" data-tip="Mục lục" aria-expanded="false" aria-controls="TOC">
<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24">
<path d="M4 6H5M4 12H5M4 18H5M9 6H21M9 12H21M9 18H21"/></svg>
</button>
<nav id="quarto-sidebar" aria-label="Kiến tạo" hidden>{siblings}</nav>
</div>
</aside>
""", "html.parser").aside
    aside.select_one(".guide-bar > a").string = title.h1.get_text(strip=True)
    toc["hidden"] = ""
    toc["aria-label"] = "Mục lục"
    aside.div.append(toc)
    article = old.select_one("#quarto-document-content")
    if title.h1.get_text(strip=True) != TITLES[key] or not article.select(".math") or not title.select(".zo-pdf-download"):
        raise ValueError(f"Incomplete Quarto article: {path}")
    pdf = title.select_one(".zo-pdf-download a")
    icon = pdf.i.extract()
    pdf.clear()
    pdf.append(icon)
    pdf.attrs.pop("title", None)
    pdf["data-tip"] = pdf["aria-label"] = "Tải PDF"
    page.main.append(aside)
    column = page.new_tag("div", attrs={"class": "prose"})
    page.main.append(column)
    column.append(title)
    article.name = "article"
    for button in article.select("button.code-copy-button"):
        button.attrs.pop("title", None)
        button["type"] = "button"
        button["aria-label"] = button["data-tip"] = "Sao chép"
        button.clear()
        button.append(copy_button("trích dẫn").svg)
        button.append(BeautifulSoup('<svg class="done" aria-hidden="true" viewBox="0 0 24 24">'
                                    '<path d="m5 12 4 4 10-10"/></svg>', 'html.parser').svg)
    column.append(BeautifulSoup(str(article), "html.parser"))
    column.append(BeautifulSoup(f"""
<div class="related"><a href="../index.html">Kiến tạo</a>
<a href="../{other}/{other}.html">{TITLES[other]} →</a></div>
""", "html.parser"))
    return str(page).replace("viewbox=", "viewBox=").encode()
