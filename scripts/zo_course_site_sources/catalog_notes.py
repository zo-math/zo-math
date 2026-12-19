"""The learner-facing entry points and help on the 2027 topic catalog."""

import json
from html import escape
from pathlib import Path

from bs4 import BeautifulSoup
from .context import PRACTICE_TITLE


SOURCE = Path(__file__).parent
SEARCH_ALIASES = {
    "r1_g02": "GTLN GTNN",
    "r2_g01": "mốt số trung bình trung vị",
    "r7_g04": "khối tròn xoay",
    **{f"r3_g{number:02}": "Oxyz" for number in range(16, 20)},
}


def add_catalog_notes(html):
    data = json.loads((SOURCE / "catalog_notes.json").read_text(encoding="utf-8"))
    doc = BeautifulSoup(html, "html.parser")
    notes = data["notes"]

    def note(number, label):
        panel = f"catalog-note-{number}"
        return BeautifulSoup(
            f'<div class="catalog-note-help">'
            f'<button type="button" aria-label="{escape(label)}" aria-controls="{panel}" aria-expanded="false">?</button>'
            f'<div id="{panel}" class="catalog-note-help-panel"><p>{notes[number - 1]}</p></div></div>',
            "html.parser",
        ).div

    def place_heading_note(heading, help_box):
        row = doc.new_tag("div", attrs={"class": "catalog-note-heading"})
        heading.wrap(row)
        row.append(help_box)

    main = doc.select_one(".catalog-page")
    header = main.select_one(".catalog-heading")
    start = doc.new_tag("div", attrs={"class": "catalog-note-start", "aria-label": "Chọn cách bắt đầu"})
    actions = (
        ("Khảo sát đầu vào", "../../hoc_lieu/d0/index.html#khai-bao-pham-vi", "Khảo sát đầu vào dùng để làm gì?"),
        (PRACTICE_TITLE, "hoc-lieu-cap-khoa/index.html", f"Có thể làm gì trong mục {PRACTICE_TITLE}?"),
    )
    for number, (title, href, label) in enumerate(actions, 1):
        entry = doc.new_tag("div", attrs={"class": "catalog-note-action"})
        link = doc.new_tag("a", href=href)
        link.append(title + " ")
        arrow = doc.new_tag("span", attrs={"aria-hidden": "true"})
        arrow.string = "→"
        link.append(arrow)
        entry.append(link)
        entry.append(note(number, label))
        start.append(entry)
    header.insert_after(start)

    count_title = main.select_one("#catalog-title")
    count_title["class"] = ["catalog-note-title"]
    count_title.string = f'{len(main.select(".topic-card"))} chuyên đề'
    place_heading_note(count_title, note(3, "Cách mở và lưu chuyên đề"))
    main.select_one("#course-search")["placeholder"] = "Tìm theo tên bài hoặc từ khóa…"
    main.select_one("#clear-search").string = "Xem tất cả chuyên đề"
    main.select_one("#no-courses p")["id"] = "catalog-empty-help"

    for number, strand in enumerate(main.select(".topic-strand"), 4):
        heading = strand.h2
        title = heading.get_text(strip=True)
        place_heading_note(heading, note(number, f"Gợi ý chọn bài trong mạch {title}"))
        cards = {card["data-course"]: card for card in strand.select(".topic-card")}
        for code, card in cards.items():
            card["data-search-extra"] = f"{title} {SEARCH_ALIASES.get(code, '')}".strip()
        if heading["id"] != "strand-r3":
            continue
        grid = strand.select_one(".topic-grid")
        groups = data["geometry_groups"]
        if [key for group in groups for key in group["topics"]] != list(cards):
            raise ValueError("Geometry groups must match the catalog order and include every geometry topic")
        for group in groups:
            section = doc.new_tag("section", attrs={"class": "catalog-note-geometry"})
            label = doc.new_tag("h3")
            label.string = group["title"]
            section.append(label)
            subgroup = doc.new_tag("div", attrs={"class": "topic-grid"})
            for key in group["topics"]:
                subgroup.append(cards[key].extract())
            section.append(subgroup)
            grid.insert_before(section)
        grid.decompose()

    style = doc.new_tag("style", id="catalog-notes-style")
    style.string = (SOURCE / "catalog-notes.css").read_text(encoding="utf-8")
    doc.head.append(style)
    script = doc.new_tag("script", id="catalog-notes-script")
    script.string = "(function () {\n" + (SOURCE / "catalog-notes.js").read_text(encoding="utf-8") + "\n})();"
    main.insert_after(script)
    return str(doc)
