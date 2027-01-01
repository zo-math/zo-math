"""Render the informational pages from their Markdown sources."""
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

import yaml
from bs4 import BeautifulSoup as Soup

FOOTER = {
    "about": Path("content/about.html"),
    "philosophy": Path("content/triet_li_va_dinh_huong.html"),
    "contact": Path("content/contact.html"),
    "support": Path("content/support/donate.html"),
    "thanks": Path("content/support/thanks.html"),
    "shop": Path("content/shop/index.html"),
}


def copy_button(label):
    button = Soup('''<button type="button" class="copy-value">
<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M15 5V4a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2"/></svg></button>''', 'html.parser').button
    button["data-copy"] = label
    button["aria-label"] = button["data-tip"] = "Sao chép " + label
    return button


def support(page, root, files):
    box = page.select_one(".support-box")
    section = box.find_parent("section")
    section.h2.wrap(page.new_tag("div", attrs={"class": "qr-label"}))
    section.select_one(".qr-label").append(box.select_one(".support-qr"))
    img = section.img
    path = FOOTER["support"].parent / img["src"]
    files[path] = (root / path).read_bytes()
    img["alt"] = img.attrs.pop("data-fig-alt", img["alt"])
    img["width"], img["height"] = "338", "343"
    for row in box.select("tbody tr"):
        label, value = row.find_all("td")
        label.name, label["scope"] = "th", "row"
        if label.text in ("Số tài khoản", "Nội dung gợi ý"):
            span = page.new_tag("span")
            for node in list(value.contents):
                span.append(node)
            value.append(span)
            value.append(copy_button(label.text.lower()))
    box.table.insert_after(Soup('<div class="support-status" role="status"></div>', 'html.parser'))


def footer_page(root, shell, key, files):
    path = FOOTER[key]
    source = (root / path.with_suffix(".qmd")).read_text(encoding="utf-8")
    _, metadata, markdown = source.split("---", 2)
    title = yaml.safe_load(metadata)["title"]
    fragment = subprocess.run(
        ["pandoc", "--from=markdown", "--to=html5", "--section-divs", "--wrap=none"],
        input=markdown, encoding="utf-8", stdout=subprocess.PIPE, check=True).stdout
    content = Soup(fragment, "html.parser")
    for link in content.select('a[href$=".qmd"]'):
        link["href"] = link["href"][:-4] + ".html"

    page = Soup(shell, "html.parser")
    page.title.string = title if title.endswith("ZO Math") else title + " · ZO Math"
    page.select_one('meta[name="description"]')["content"] = content.p.text
    page.select_one('link[rel="canonical"]')["href"] += path.as_posix()
    # Thanks is reached through the support page, not a separate footer item.
    if key != "thanks":
        current = page.select_one(f'footer a[href="{path.as_posix()}"]')
        current["href"] = "#top"
    page.head.append(page.new_tag("link", rel="stylesheet", href="assets/zo_site/about.css"))
    if key != "shop":
        page.head.append(page.new_tag("script", src="assets/zo_site/about.js", defer=""))
    prefix = "../" * len(path.parent.parts)
    for tag in page.select("[href],[src]"):
        attr = "href" if tag.has_attr("href") else "src"
        url = tag[attr]
        if not url.startswith(("#", "/")) and not urlsplit(url).scheme:
            tag[attr] = prefix + url
    links = {a.text: a["href"] for a in page.select("#nav a")}
    mark = page.new_tag("img", attrs=page.select_one(".thot-trac").attrs)
    main = page.main
    main.clear()
    main["class"] = ["wrap", "about", key]
    main.append(Soup('''<div id="quarto-document-content"><div class="opening-note">
<div class="intro-label" id="title-block-header"><h1></h1></div>
<div class="copy"></div></div></div>''', 'html.parser'))
    main.h1.insert_before(mark)
    suffix = {"about": "ZO Math", "support": "ZO Math", "philosophy": "định hướng"}.get(key)
    if suffix and title.endswith(suffix):
        main.h1.append(title.removesuffix(suffix))
        span = page.new_tag("span")
        span.string = suffix
        main.h1.append(span)
    else:
        main.h1.string = title
    intro = main.select_one(".opening-note")
    if key == "shop":
        intro.unwrap()
    sections = content.find_all("section", recursive=False)
    if sections:
        toc = Soup('''<details open><summary>Nội dung</summary>
<nav id="TOC" aria-label="Nội dung"><ul></ul></nav></details>''', 'html.parser').details
        if len(sections) > 4:
            main["class"].append("long-read")
            del toc["open"]
        main.h1.insert_after(toc)
    for node in list(content.contents):
        if node.name != "section":
            main.select_one(".copy").append(node)
            continue
        item = page.new_tag("li")
        link = page.new_tag("a", href="#" + node["id"], id="toc-" + node["id"])
        link.string = node.h2.text
        item.append(link)
        toc.ul.append(item)
        node["class"] = "topic"
        copy = page.new_tag("div", attrs={"class": "copy"})
        for child in list(node.contents):
            if child is not node.h2:
                copy.append(child)
        node.append(copy)
        main.div.append(node)
    for strong in main.select(".topic p > strong"):
        if strong.parent.text.strip() == strong.text:
            strong.parent["class"] = "emphasis"
        if strong.text in links:
            strong.wrap(page.new_tag("a", href=links[strong.text]))
    if key == "about":
        main.select_one('a[href="triet_li_va_dinh_huong.html"]').parent["class"] = "next"
    if key == "philosophy":
        lead = main.select_one(".copy p")
        if lead.string and "triết lí" in lead.string:
            left, right = lead.string.split("triết lí", 1)
            lead.clear()
            phrase = page.new_tag("span", style="white-space:nowrap")
            phrase.string = "triết lí"
            lead.extend([left, phrase, right])
    if key == "contact":
        email = main.select_one('a[href^="mailto:"]')
        email.parent["class"] = "mail"
        email.parent.find_previous_sibling("p")["class"] = "mail-intro"
        button = copy_button("email")
        button["id"] = "copy-mail"
        email.insert_after(button)
        email.parent.insert_after(Soup('<div class="mail-status" role="status"></div>', 'html.parser'))
    if key == "support":
        support(page, root, files)
    return str(page).replace("viewbox=", "viewBox=").encode()
