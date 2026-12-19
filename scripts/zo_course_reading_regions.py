"""Semantic reading papers for independent R1 tasks; no output I/O."""
import re

from bs4 import BeautifulSoup, Tag

# Local foundation confirmations stay inside their complete resource. Guided
# prompts stay with the knowledge they introduce, rather than becoming a route.
FUNCTIONS = {"function.warmup", "function.self_check", "function.practice",
             "function.test", "function.review", "function.remediation",
             "function.transfer", "function.integration", "function.confirmation"}
ACTIVITY_TITLE = re.compile(r'(?:Nhiệm vụ|Ví dụ|Điểm dừng)\s+\d+\b')


def project_activity_titles(text):
    """Keep activity names and anchors while reserving heading tags for sections."""
    document = BeautifulSoup(text, 'html.parser')
    reader = document.select_one('.reader-content[data-r1-code]')
    counts = {'titles': 0, 'comparisons': 0}
    if reader is None or not re.match(r'R[1-8]-', reader['data-r1-code']):
        return text, counts
    offsets = [0, *(match.end() for match in re.finditer('\n', text))]
    edits = []
    for title in reader.select('h2, h3, h4, h5, h6'):
        if not ACTIVITY_TITLE.match(title.get_text(' ', strip=True)):
            continue
        start = offsets[title.sourceline - 1] + title.sourcepos
        opening = re.match(r'''<h[2-6]\b(?:[^>"']|"[^"]*"|'[^']*')*>''', text[start:])
        body_start = start + opening.end()
        close = f'</{title.name}>'
        end = text.index(close, body_start)
        contents = text[body_start:end]
        title.name = 'span' if title.find_parent('summary') else 'p'
        title.attrs.pop('role', None)
        title.attrs.pop('aria-level', None)
        title['class'] = list(dict.fromkeys([*title.get('class', []), 'zo-activity-title']))
        attrs = str(title).split('>', 1)[0] + '>'
        edits.append((start, end + len(close),
                      attrs + '<strong class="zo-activity-label">' + contents + f'</strong></{title.name}>'))
        counts['titles'] += 1
    for summary in reader.select('details:not(.zo-activity-comparison) > summary'):
        if not re.match(r'Đối chiếu\b', summary.get_text(' ', strip=True)):
            continue
        details = summary.parent
        start = offsets[details.sourceline - 1] + details.sourcepos
        opening = re.match(r'''<details\b(?:[^>"']|"[^"]*"|'[^']*')*>''', text[start:])
        details['class'] = [*details.get('class', []), 'zo-activity-comparison']
        edits.append((start, start + opening.end(), str(details).split('>', 1)[0] + '>'))
        counts['comparisons'] += 1
    for start, end, replacement in sorted(edits, reverse=True):
        text = text[:start] + replacement + text[end:]
    return text, counts

def owners(root, binding):
    result = []
    for unit in binding["units"]:
        if unit["function"] not in FUNCTIONS:
            continue
        for key in ("question", "answer"):
            node = root.find(id=unit.get(key)) if unit.get(key) else None
            if key == "answer" and node is not None and node.find_parent(id=unit["question"]) is not None:
                continue
            if node is not None and not node.find_parent(id="on-nen"):
                result.append(node)
    return list({id(n): n for n in result}.values())

def apply(document, binding):
    root = document.select_one(".reader-content")
    units = owners(root, binding)
    def count(node):
        return sum(n is node or any(node is p for p in n.parents) for n in units)
    def substantive(nodes):
        return any(n.name not in ("h2","h3","h4","h5","h6","span")
                   and (n.get_text(strip=True) or n.select("img,table")) for n in nodes)
    def paper(nodes):
        if not nodes:
            return None
        # A review round is itself a view target. Keep its paper on that
        # owner so hiding the round also hides the background and padding.
        if len(nodes) == 1 and nodes[0].get("data-zo-context", "").startswith("round:"):
            region = nodes[0]
            region["class"] = list(dict.fromkeys(region.get("class", []) + ["reading-region"]))
            region["data-reading-reason"] = "Complete review round; paper follows its view visibility."
            return region
        region = document.new_tag("div", attrs={"class":"reading-region",
            "data-reading-reason":"Một nhiệm vụ độc lập hoặc hướng dẫn chung trọn vẹn; giữ dữ kiện, hình, hỗ trợ và hành động cùng chủ sở hữu."})
        nodes[0].insert_before(region)
        for node in nodes:
            region.append(node.extract())
        return region
    def partition(container):
        pending = []
        first = None
        for node in list(container.find_all(recursive=False)):
            # A disclosure label belongs directly to details. It is a control,
            # not a separate reading paper before the independent tasks inside.
            if container.name == 'details' and node.name == 'summary':
                continue
            hits = count(node)
            if not hits:
                pending.append(node)
                continue
            # Shared guidance forms its own beat; heading-only context joins
            # the following task. Ancestor IDs remain on their original nodes.
            prefix = []
            if pending:
                if substantive(pending):
                    intro = paper(pending)
                    first = first or intro
                else:
                    prefix = pending
                pending = []
            if hits > 1:
                child_first = partition(node)
            else:
                child_first = paper([node])
            if prefix:
                for item in reversed(prefix):
                    child_first.insert(0,item.extract())
            first = first or child_first
        # Keep hidden compatibility anchors, but do not give them empty papers.
        if pending and not all(node.has_attr("hidden") and not node.get_text(strip=True)
                               and not node.select_one("a,button,img,table,input") for node in pending):
            tail = paper(pending)
            first = first or tail
        return first
    for old in list(root.select(".reading-region")):
        if count(old) < 2:
            continue
        old["class"] = [c for c in old.get("class",[]) if c != "reading-region"]
        old.attrs.pop("data-reading-reason",None)
        partition(old)
    require(document, binding)

def separate_practice_stage_headings(root, document):
    """Keep an opted-in group heading outside its first task frame."""
    aid = getattr(root, "attrs", {}).get("id")
    practice = root if aid == "phieu-luyen" else root.find(id="phieu-luyen")
    review = root if aid == "on-lai" else root.find(id="on-lai")
    views = [(practice, "stage:")]
    if review and review.select_one('[data-zo-review-layout="practice"]'):
        views.append((review, "round:"))
    for view, prefix in views:
        if view is None:
            continue
        for group in view.find_all("section", recursive=False):
            if not group.get("data-zo-context", "").startswith(prefix):
                continue
            # The practice-style review marker already opts in each round.
            # Legacy rounds can carry their semantic data-zo-context without
            # the extra opt-in used by Luyen tap stages.
            if prefix == "stage:" and group.get("data-zo-outline-group") != "true":
                continue
            misplaced = group.select(":scope > [data-zo-type=task] > .reading-region > h3")
            if not misplaced:
                continue
            if len(misplaced) != 1 or misplaced[0].get("data-anchor-id") not in (None, group.get("id")):
                raise ValueError("Activity group heading has an unexpected owner: " + str(group.get("id")))
            heading = misplaced[0]
            task = heading.parent.parent
            paper = document.new_tag("div", attrs={
                "class": "reading-region",
                "data-reading-reason": ("Practice stage heading separate from the first exercise."
                                        if prefix == "stage:" else "Review round heading separate from its task."),
            })
            task.insert_before(paper)
            paper.append(heading.extract())

def require(document, binding):
    root = document.select_one(".reader-content")
    if root.select(".reading-region .reading-region"):
        raise ValueError("Nested reading papers")
    occupied = {}
    for node in owners(root,binding):
        region = node if "reading-region" in node.get("class",[]) else node.find_parent(class_="reading-region")
        # G03/G04 mark a section task on its outer semantic owner, with a
        # paper inside it. It still must have exactly one complete paper.
        if region is None:
            papers = node.select(".reading-region")
            region = papers[0] if len(papers)==1 else None
        if region is None:
            raise ValueError("Independent task lacks one complete paper: "+node["id"])
        prior = occupied.setdefault(id(region),node["id"])
        if prior != node["id"]:
            raise ValueError("Independent tasks share a reading paper: "+prior+" / "+node["id"])


def source_checks(root):
    """Current source entry points; historical receipts are never rewritten."""
    import json
    from pathlib import Path
    root=Path(root)
    template=(root/"_design/web_2027_mau_dung_chung/templates/page.html.tpl").read_text(encoding="utf-8")
    checks={"shared current course breadcrumb":">Khóa 2027</a>" in template and "Nhà khóa 2027" not in template}
    base=root/"content/thpt/on_thi_toan_thpt/hoc_lieu"
    plan=json.loads((base/"r1_g01/giao_dien/web_2027_layout.json").read_text(encoding="utf-8"))
    current=json.dumps(plan["layout"],ensure_ascii=False)
    checks["G01 cover no redundant action"]="hero-action" not in current
    checks["G01 current breadcrumb"]="Nhà khóa 2027" not in current
    for name in ("g02","g03","g04"):
        source=(root/f"scripts/zo_web_2027_{name}.py").read_text(encoding="utf-8")
        checks[name+" cover no redundant action"]='class="hero-action"' not in source
        entry=source if name!="g02" else (root/"scripts/zo_web_2027_g02_production.py").read_text(encoding="utf-8")
        checks[name+" common editorial entry"]="apply_editorial_policy" in entry
    g02=json.loads((base/"r1_g02/giao_dien/web_2027_layout.json").read_text(encoding="utf-8"))
    checks["G02 no legacy grouped warmup"]=not g02["sections"]["ba-câu-khởi-động"].get("unit")
    return checks


def require_cover(document):
    breadcrumb=document.select_one(".breadcrumb > a")
    if breadcrumb is None or breadcrumb.get_text(strip=True)!="Khóa 2027":
        raise ValueError("Course breadcrumb must read Khóa 2027")
    if document.select(".hero .hero-action"):
        raise ValueError("Redundant lesson action in cover")
