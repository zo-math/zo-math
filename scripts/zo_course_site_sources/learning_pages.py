"""Canonical editorial learning guidance for the 2027 course."""
from html import escape as esc
from bs4 import BeautifulSoup
import mistune


def guide_hub(markdown, guides, icon, btn):
    visible = markdown.split('<!--', 1)[0]
    doc = BeautifulSoup(mistune.html(visible), 'html.parser')
    headings = doc.find_all('h2', recursive=False)
    if len(headings) != len(guides) + 1 or not doc.h1 or not doc.p:
        raise ValueError('Bản Cách học cần đoạn mở, bốn phần học và mục ghi chép')

    icons = ('book', 'pen', 'check', 'repeat')
    links, cards = [], []
    for heading, guide, glyph in zip(headings[:-1], guides, icons, strict=True):
        situation, label = heading.get_text().split(' → ', 1)
        key = esc(guide['key'])
        paragraphs = []
        for node in heading.find_next_siblings():
            if node.name == 'h2':
                break
            paragraphs.append(node)
        action = ''
        link = paragraphs[-1].find('a')
        if link is not None and link['href'] == guide['file']:
            paragraphs.pop()
            action = btn(link['href'], link.get_text(), 'text')
        for paragraph in paragraphs:
            if paragraph.find('a'):
                paragraph['class'] = 'method-example'
        links.append(f'<a href="#{key}">{icon(glyph)}{esc(label)}</a>')
        cards.append(f'''<article class="method-card" id="{key}">
        <span class="method-icon">{icon(glyph)}</span>
        <h2>{esc(label)}</h2><p class="method-situation">{esc(situation)}</p>
        <div class="method-copy">{''.join(map(str, paragraphs))}</div>
        {action}</article>''')

    notes = headings[-1].find_next_siblings('p')
    for note, anchor in zip(notes, ('ghi-chu-va-lich-on', 'danh-dau-vi-tri'), strict=True):
        note['id'] = anchor
    return f'''<main id="main-content" class="learning-hub method-hub">
      <header class="method-hero"><div>{doc.h1}{doc.p}</div>
        <nav aria-label="Chọn phần học">{''.join(links)}</nav></header>
      <section class="method-cards" aria-label="Bốn phần học">{''.join(cards)}</section>
      <section class="method-notes" aria-labelledby="utilities-title">
        <h2 id="utilities-title">{esc(headings[-1].get_text())}</h2>
        <div>{''.join(map(str, notes))}</div></section>
    </main>'''


def self_check_article(markdown, icon):
    doc = BeautifulSoup(mistune.html(markdown), 'html.parser')
    summary = doc.h1.find_next_sibling('p')
    headings = doc.find_all('h2', recursive=False)
    anchors = ('truoc-khi-lam', 'mo-loi-giai', 'doi-chieu-muc-tieu', 'sua-loi', 'sau-kiem-tra')
    sections, toc = [], []
    for index, (heading, anchor) in enumerate(zip(headings, anchors, strict=True), 1):
        title = esc(heading.get_text())
        toc.append(f'<a href="#{anchor}"><span aria-hidden="true">{index}</span>{title}</a>')
        body = []
        for node in heading.find_next_siblings():
            if node.name == 'h2':
                break
            body.append(str(node))
        sections.append(f'<section class="guidance-section" id="{anchor}">{heading}{"".join(body)}</section>')
    contents = ''.join(toc)
    return f'''<main id="main-content" class="guidance-main">
      <nav class="guidance-breadcrumb" aria-label="Đường dẫn"><a href="cach-hoc.html">Cách học</a>{icon('chevron')}<span>Kiểm tra</span></nav>
      <header class="guidance-heading">{doc.h1}{summary}</header>
      <details class="guidance-mobile-toc"><summary>Mục lục</summary><nav aria-label="Mục lục trên điện thoại">{contents}</nav></details>
      <div class="guidance-layout"><aside class="guidance-toc"><nav aria-label="Mục lục hướng dẫn">{contents}</nav></aside>
      <article class="guidance-body">{''.join(sections)}</article></div>
    </main>'''


def guide_article(g, guides, items, icon, btn):
    contents = ''.join(f'<a href="#{s["id"]}"><span aria-hidden="true">{i}</span>{esc(s["title"])}</a>' for i,s in enumerate(g['sections'],1))
    sections = ''.join(f'<section id="{s["id"]}" class="guidance-section"><h2><span class="guide-step-number" aria-hidden="true">{i}</span>{esc(s["title"])}</h2>{s["html"]}</section>' for i,s in enumerate(g['sections'],1))
    examples = ''.join(btn(href,label,'text') for label,href in g['trylinks'])
    return f'''<main id="main-content" class="guidance-main"><nav class="guidance-breadcrumb" aria-label="Đường dẫn"><a href="cach-hoc.html">Cách học</a>{icon('chevron')}<span>{esc(g['label'])}</span></nav>
      <header class="guidance-heading"><h1>{esc(g['title'])}</h1><p>{esc(g['summary'])}</p></header>
      <details class="guidance-mobile-toc"><summary>Các bước thực hiện</summary><nav aria-label="Mục lục trên điện thoại">{contents}<a href="#thu-trong-hoc-lieu">Ví dụ trong học liệu</a></nav></details><div class="guidance-layout"><aside class="guidance-toc"><strong>Các bước thực hiện</strong><nav aria-label="Mục lục hướng dẫn">{contents}<a href="#thu-trong-hoc-lieu">Ví dụ trong học liệu</a></nav></aside><article class="guidance-body">{sections}
      <section class="guidance-example" id="thu-trong-hoc-lieu"><h2>{esc(g['example']['title'])}</h2>{g['example']['html']}<div class="guidance-examples">{examples}</div></section>
      </article></div></main>'''
