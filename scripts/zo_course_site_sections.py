"""Render named QMD fragments and replace only the corresponding HTML interiors."""
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import errno
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.parse import unquote, urlsplit, urlunsplit

from bs4 import BeautifulSoup, Comment
from zo_course_editorial import closure
from zo_course_site_sources import context as c


# Only the validated native pages of this invocation may satisfy forward
# references. The finished HTML and every anchor are checked by local_check.
_BATCH_TARGETS = ContextVar('course_batch_targets', default=frozenset())


@contextmanager
def batch_targets(native):
    targets = frozenset((c.OUT / page).resolve() for page, body in native.items() if body.strip())
    token = _BATCH_TARGETS.set(targets)
    try:
        yield
    finally:
        _BATCH_TARGETS.reset(token)


SECTION_ASSETS = {
    'practice-task-layout': ('learning-format.css',),
    'test-layout': ('learning-format.css',),
    'checkpoint-task-labels': ('app.js',),
    'activity-outline': ('app.js',),
    'reader-lesson-entry': ('app.js',),
    'reader-recent-position': ('app.js',),
    'reader-page-navigation': ('app.js',),
    'reader-plain-solution-returns': ('app.js',),
    'reader-page-jumps': ('app.js',),
    'reader-page-jump-layout': ('learning-format.css',),
    'journal-detail-disclosure': ('app.js',),
    'reader-label-spacing': ('learning-format.css',),
    'inline-links': ('learning-format.css',),
    'lesson-labels': ('site.css',),
    'full-text': ('learning-format.css',),
    'overview': ('learning-format.css', 'app.js'),
    'lesson-intro': ('learning-format.css', 'app.js'),
    'solution-guide': ('learning-format.css',),
    'lesson-activity': ('learning-format.css',),
    'compact-foundation-activities': ('learning-format.css',),
    'compact-review-activities': ('learning-format.css',),
    'compact-remediation-activities': ('learning-format.css',),
    'compact-solution-activities': ('learning-format.css',),
    'compact-journal-activities': ('learning-format.css',),
    'compact-reference-list': ('learning-format.css',),
    'compact-pdf-downloads': ('learning-format.css',),
    'course-icon-states': ('learning-format.css',),
    'course-hover': ('learning-format.css',),
    'course-tooltip-colors': ('learning-format.css',),
    'course-tooltip-behavior': ('app.js',),
    'comparison-disclosures': ('app.js',),
    'reader-mobile-interaction': ('learning-format.css',),
    'course-table-appearance': ('learning-format.css',),
    'inline-solution-actions': ('learning-format.css',),
    'reader-column-alignment': ('learning-format.css',),
    'checkpoint-single-frame': ('learning-format.css',),
    'checkpoint-title-size': ('learning-format.css',),
    'knowledge-note-frame': ('learning-format.css',),
    'reader-frame-rows': ('learning-format.css',),
    'sidebar-row-clearance': ('learning-redesign.css',),
    'reader-sidebar-position': ('learning-redesign.css',),
    'reader-sidebar-covers': ('learning-redesign.css',),
    'reader-sidebar-cover-fit': ('learning-redesign.css',),
    'reader-cover-preview': ('app.js',),
    'course-image-preview': ('learning-redesign.css',),
    'reader-topic-neighbors': ('app.js',),
    'reader-scroll-hints': ('app.js',),
    'reader-topic-heading': ('learning-redesign.css',),
    'countdown-dock-layout': ('course-redesign.css',),
    'support-dialog': ('course-redesign.css',),
    'catalog-opening-layout': ('learning-redesign.css',),
    'appearance-canvas-options': ('course-redesign.css',),
    'dark-canvas-layout': ('course-redesign.css',),
    'reading-structured': ('learning-format.css',),
    'remediation-hierarchy': ('learning-format.css',),
    'block-solution-prefix': ('app.js',),
    'diagnostic-study-link': ('learning-format.css',),
    'course-checklist-link': ('learning-format.css',),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def block_table_inputs():
    from zo_course_tables import CONTRACT

    return (CONTRACT, c.ROOT/'scripts/zo_course_tables.py', c.ROOT/'scripts/zo_course_table_roles.py')


def section_style(css, layout):
    start = f'/* zo-section-style {layout} */'.encode()
    end = b'/* /zo-section-style */'
    if start not in css:
        return b''
    body, marker, _ = css.split(start, 1)[1].partition(end)
    if css.count(start) != 1 or not marker or b'/* zo-section-style ' in body:
        raise ValueError('Ambiguous CSS section: ' + layout)
    return start + body + end


def validate_section_asset_bindings(html, output, layouts, changes):
    """Check the assets the candidate page will actually load after this write."""
    required = {}
    for layout in sorted(layouts):
        for name in SECTION_ASSETS.get(layout, ()):
            required.setdefault(name, []).append(layout)
    if not required:
        return []

    doc = BeautifulSoup(html, 'html.parser')
    tags = doc.select('link[rel="stylesheet"][href], script[src]')
    checked = []
    for name, uses in required.items():
        source = c.shared_interface_asset(name) if name == 'app.js' else (c.DESIGN / name).read_bytes().replace(b'\r\n', b'\n')
        file = Path(name)
        version = re.compile(rf'{re.escape(file.stem)}(?:\.([0-9a-f]{{16}}))?{re.escape(file.suffix)}')
        bindings = []
        for tag in tags:
            if (file.suffix == '.css') != (tag.name == 'link'):
                continue
            url = urlsplit(tag['href'] if tag.name == 'link' else tag['src'])
            path = unquote(url.path)
            match = version.fullmatch(Path(path).name)
            if match:
                bindings.append((url, path, match[1]))
        if len(bindings) != 1:
            raise ValueError(f'{output.name}: expected one binding for {name} ({", ".join(uses)})')
        url, path, version_hash = bindings[0]
        target = (c.OUT / path.lstrip('/') if path.startswith('/') else output.parent / path).resolve()
        if url.scheme or url.netloc or target.parent != c.ASSETS.resolve():
            raise ValueError(f'{output.name}: unexpected binding for {name}: {url.geturl()}')
        planned = changes.get(target)
        bound = planned[1] if planned else target.read_bytes()
        if version_hash and not digest(bound).startswith(version_hash):
            raise ValueError(f'{output.name}: stylesheet or script digest mismatch: {target.name}')
        normal = bound.replace(b'\r\n', b'\n')
        for layout in uses:
            if file.suffix == '.css':
                expected = section_style(source, layout)
                matches = bool(expected) and section_style(normal, layout) == expected
            else:
                matches = normal == source
            if not matches:
                raise ValueError(f'{output.name}: stale {name} binding for {layout}: {target.name}. '
                                 'Refresh the bound asset for this section before building.')
        checked.append(target.relative_to(c.OUT).as_posix())
    return checked


@dataclass(frozen=True)
class Section:
    owner: Path
    target: str
    layout: str
    markdown: str
    includes: tuple = ()
    reading_title: str = ''

    def signature(self):
        renderer = Path(__file__).read_bytes()
        if self.layout == 'overview':
            from zo_course_site_sources.build import ICONS, icon
            renderer += ''.join(icon(key) for key in sorted(ICONS)).encode()
        if self.layout in {'block-table', 'lesson-lead', 'reading-body', 'reading-structured'}:
            renderer += b'\0'.join(path.read_bytes() for path in block_table_inputs())
        if self.target == 'nhat-ky' and self.layout == 'reading-structured':
            renderer += (c.DESIGN / 'app.js').read_bytes()
        if self.layout in {'block-variation-labels', 'block-variation-data'}:
            from zo_graphics import graphics_root
            variation = graphics_root(c.ROOT) / 'variation' / 'zo_variation_html.py'
            renderer += variation.read_bytes()
            renderer += self.includes[0].read_bytes()
        for name in SECTION_ASSETS.get(self.layout, ()):
            data = (c.DESIGN/name).read_bytes()
            renderer += section_style(data, self.layout) if name.endswith('.css') else data
        return digest(b'\0'.join((self.markdown.encode(), self.layout.encode(), self.reading_title.encode(), renderer)))


def declarations(source, root=None, *, output=None, override=None):
    """Follow actual course includes, so one shared source has all its consumers."""
    found = {}
    sources = closure(source, root or c.ROOT, override=override)
    include_line = re.compile(r'(?m)^ *\{\{<\s*include\s+([^>]+?)\s*>\}\} *$')
    def expand(markdown, owner, chain, used):
        def substitute(match):
            path = (owner.parent / match[1].strip().strip('"')).resolve()
            if path in chain or path not in sources:
                raise ValueError('Invalid or cyclic fragment include: ' + str(path))
            used.add(path)
            return expand(sources[path], path, chain | {path}, used)
        return include_line.sub(substitute, markdown)
    for owner, text in sources.items():
        active = None
        fence = None
        lines = text.splitlines(keepends=True)
        for index, line in enumerate(lines):
            stripped = line.strip()
            code = re.match(r'^ {0,3}(\x60{3,}|~{3,})', line)
            if fence:
                if stripped == fence or (stripped.startswith(fence) and set(stripped) == {fence[0]}):
                    fence = None
                continue
            if code:
                fence = code[1]
                continue
            if stripped == '<!-- /zo-section -->' and active:
                start, target, layout, reading_target, destination = active
                if destination != output:
                    active = None
                    continue
                markdown = ''.join(lines[start:index]).strip()
                if target in found or (not markdown and layout != 'reading-prefix'):
                    raise ValueError(f'Duplicate or empty section {target} in {source}')
                used = set()
                markdown = expand(markdown, owner, {owner}, used)
                if layout == 'block-variation-labels':
                    call = f'::: {{#{target} .zo-native-bbt data-bbt="{target}"}}'
                    if markdown.splitlines() != [call, ':::']:
                        raise ValueError(f'{target}: declare the canonical native table call')
                    used.add(owner.parent / 'du_lieu/bang_bien_thien.json')
                if layout == 'block-variation-data':
                    call = rf'::: \{{\.r1-bbt bbt="{re.escape(target)}" caption="[^"\n]+"\}}\nZO BBT placeholder\n:::'
                    native = f'::: {{#{target} .zo-native-bbt data-bbt="{target}"}}'
                    if not re.fullmatch(call, markdown) and markdown.splitlines() != [native, ':::']:
                        raise ValueError(f'{target}: declare the canonical native table call')
                    used.add(owner.parent / 'du_lieu/bang_bien_thien.json')
                found[target] = Section(owner, target, layout, markdown, tuple(sorted(used)))
                if reading_target:
                    if reading_target in found:
                        raise ValueError(f'Duplicate section {reading_target} in {source}')
                    reading_title = ''
                    if 'data-zo-full-text-overview="true"' in markdown:
                        title = next(line.strip() for line in reversed(lines[:start - 1]) if line.strip())
                        match = re.fullmatch(r'## (.+) \{#' + re.escape(reading_target) + r'\}', title)
                        if not match:
                            raise ValueError(f'{reading_target}: expected the source heading before the overview')
                        reading_title = match[1]
                    found[reading_target] = Section(owner, reading_target, 'reading-body',
                                                    markdown, tuple(sorted(used)), reading_title)
                active = None
            elif re.match(r'<!--\s*/?zo-section\b', stripped):
                marker = re.fullmatch(
                    r'<!-- zo-section ([\w.-]+)(?: (markdown|overview|lesson-intro|solution-guide|lesson-activity|'
                    r'lesson-lead|video-card|reading-body|reading-prefix|reading-structured|reading-heading|'
                    r'reading-disclosure|group-heading|task-heading|block-prefix|block-task-questions|block-solution-prefix|'
                    r'block-solution-rubric|block-video-bridge|block-variation-labels|block-variation-data|block-figure-caption|block-image-alt|'
                    r'block-reading-copy|block-red-copy|block-prose-excerpts|block-table|block-warmup-actions|foundation-solutions))?(?: reading-body=([\w.-]+))?(?: output=([\w-]+\.html))? -->',
                    stripped,
                )
                if not marker or active or (marker[3] and marker[2] != 'overview'):
                    raise ValueError(f'Invalid or nested section at {owner}:{index + 1}')
                active = (index + 1, marker[1], marker[2] or 'markdown', marker[3], marker[4])
        if active:
            raise ValueError(f'Unclosed section {active[1]} in {owner}')
    return found


def overview(doc):
    """Project the QMD introduction, linked choices, goals and prerequisite."""
    from zo_course_site_sources.build import icon, MODES
    from html import escape
    nodes = doc.find_all(recursive=False)
    # The prerequisite paragraph may precede the choices or follow the goals.
    prior_label = nodes[-5].find('strong') if len(nodes) >= 6 else None
    prior_first = prior_label is not None and prior_label.get_text(strip=True) == 'Kiến thức cần dùng.'
    if prior_first:
        *intro, prior, choose, choices, goals, goal_content = nodes
    else:
        *intro, choose, choices, goals, goal_content, prior = nodes
    opening = intro[0] if len(intro) == 1 and 'zo-overview-opening' in intro[0].get('class', []) else None
    opening_title = opening.get('data-zo-overview-opening-title') if opening is not None else None
    if (not intro or (opening is None and any(p.name != 'p' for p in intro))
            or (choose.name, choices.name, goals.name, prior.name) != ('p','ul','p','p')):
        raise ValueError('Overview needs an introduction, choices, goals and prerequisites')
    rows = goal_content.select('tbody > tr')
    goal_list = goal_content.find_all('li', recursive=False) if goal_content.name == 'ul' else []
    symbols = {target: symbol for target, _, _, symbol in MODES}
    # Align the drawn left edges to the book at x=2 in the 24-unit icon grid.
    left_offsets = {'check': 3, 'repeat': 1}
    actions = []
    help_heading = choose.select_one('[data-choice-help]')
    choice_intro = choose.select_one('.zo-overview-choice-intro')
    if choice_intro is not None:
        choice_intro.extract()
    definitions = []
    seen = set()
    for row in choices.find_all('li', recursive=False):
        link = row.find('a', href=True)
        if link is None or link['href'][1:] not in symbols or not link['href'].startswith('#'):
            raise ValueError('Unknown overview navigation link')
        href = link['href']
        if href in seen:
            raise ValueError('Duplicate overview navigation link: ' + href)
        seen.add(href)
        label = link.decode_contents()
        link.extract()
        if not help_heading:
            # The card itself navigates to the learning part.
            for inline_link in row.find_all('a'):
                inline_link.unwrap()
        description = row.decode_contents().strip().removeprefix('—').strip()
        symbol = symbols[href[1:]]
        leading_icon = icon(symbol, size=17, viewbox_x=left_offsets.get(symbol, 0))
        caption = f'<br>{description}'
        if help_heading:
            definitions.append(f'<div><dt>{label}</dt><dd>{description}</dd></div>')
            caption = ''
        actions.append(f'<li><a href="{href}"><span><strong style="display:inline-flex;align-items:center;gap:11px">'
                       f'{leading_icon}<span>{label}</span></strong>'
                       f'{caption}</span>{icon("arrow")}</a></li>')
    if len(actions) != len(symbols) or not (rows or goal_list) or prior.find('strong') is None:
        raise ValueError('Incomplete overview')
    items = []
    # Reuse the course guidance link colors for running text only. Navigation
    # cards already expose their own pointer and keyboard states.
    for node in [*intro, goal_content, prior]:
        for link in node.select('a[href]'):
            link.wrap(doc.new_tag('span', attrs={'class': 'guidance-section', 'style': 'display:contents'}))
    for row in rows:
        cells = row.find_all(['td', 'th'], recursive=False)
        if len(cells) != 2:
            raise ValueError('Each overview goal needs a label and a self-check')
        items.append('<li>' + cells[1].decode_contents() + '</li>')
    items.extend(str(item) for item in goal_list)
    prior_title = prior.strong.extract().get_text(strip=True).rstrip('.')
    def group(anchor, title, body):
        if opening is not None:
            label = f'<h3>{escape(title)}</h3>' if opening_title else escape(title)
            return (f'<details class="topic-overview-section" id="{anchor}" '
                    'style="margin: var(--zo-overview-disclosure-margin, .85rem 0); '
                    'padding: var(--zo-overview-disclosure-padding, .75rem 1rem); '
                    'border: var(--zo-overview-disclosure-border, 1px solid var(--line)); border-radius: 6px">'
                    f'<summary style="cursor: pointer; font-weight: 600">{label}</summary>'
                    f'<div style="margin-top: .7rem">{body}</div></details>')
        return (f'<section class="topic-overview-section" id="{anchor}">'
                f'<h2>{escape(title)}</h2>{body}</section>')
    navigation = (f'<p>{choice_intro.decode_contents()}</p>' if choice_intro is not None else '')
    navigation += '<nav aria-label="Chọn phần học"><ul class="topic-outline">' + ''.join(actions) + '</ul></nav>'
    if help_heading:
        question = escape(help_heading['data-choice-help'])
        navigation += (f'<details class="overview-choice-help"><summary>{question}</summary>'
                       + '<dl>' + ''.join(definitions) + '</dl></details>')
    groups = [
        ('overview-start', choose.get_text(strip=True), navigation),
        ('overview-goals', goals.get_text(strip=True),
         '<ul class="overview-goals" style="row-gap:.65em">' + ''.join(items) + '</ul>'),
    ]
    prerequisite = ('overview-prerequisites', prior_title, '<p>' + prior.decode_contents().strip() + '</p>')
    groups.insert(0 if prior_first else len(groups), prerequisite)
    outline_attrs = (f' data-zo-overview-outline="{escape(opening_title or "Mở đầu")}" style="scroll-margin-top: 155px"'
                     if opening is not None else '')
    tab_only = opening is not None and 'zo-overview-tab-only' in opening.get('class', [])
    if tab_only:
        # Keep typography without opting this overview into the full-text reader.
        opening['data-reading-scale'] = ''
        introduction = str(opening)
    else:
        introduction = opening.decode_contents() if opening is not None else ''.join(map(str, intro))
    reading_scale = '' if tab_only else ' data-reading-scale'
    full_text = (' data-zo-full-text-overview="true"'
                 if opening is not None and opening.get('data-zo-full-text-overview') == 'true' else '')
    print_heading = '<h2 class="zo-overview-print-heading">Tổng quan</h2>' if opening_title else ''
    intro_heading = f'<h3 class="zo-overview-opening-heading">{escape(opening_title)}</h3>' if opening_title else ''
    return (print_heading + '<section class="overview-introduction" id="overview-introduction"' + reading_scale + full_text + ' '
            'aria-label="Giới thiệu chuyên đề"' + outline_attrs + '>' + intro_heading + introduction + '</section>'
            + ''.join(group(*entry) for entry in groups))


def video_card(section):
    # A complete HTML-only QMD block is the source for both full and scoped builds.
    pattern = r'::: \{\.content-visible when-format="html"\}\n\n```\{=html\}\n(.+?)\n```\n\n:::'
    match = re.fullmatch(pattern, section.markdown, re.S)
    doc = BeautifulSoup(match[1] if match else '', 'html.parser')
    nodes = doc.find_all(recursive=False)
    card = nodes[0] if len(nodes) == 1 else None
    if not (card and video_card_valid(card, section.target)):
        raise ValueError(f'{section.target}: use the shared video title, play icon and player format')
    return card


def video_card_valid(card, target):
    if (card.name != 'details' or card.get('id') != target or card.has_attr('open')
            or 'zo-learning-video' not in card.get('class', [])
            or not re.fullmatch(r'[A-Za-z0-9_-]{11}', card.get('data-youtube-id', ''))):
        return False
    children = card.find_all(recursive=False)
    if len(children) != 2:
        return False
    summary, body = children
    title = summary.get_text(' ', strip=True)
    icons = summary.find_all(recursive=False)
    if (summary.name != 'summary' or 'zo-video-card-title' not in summary.get('class', [])
            or 'zo-block-title' not in summary.get('class', [])
            or not title or re.match(r'^Video\s*:', title, re.I) or len(icons) != 1
            or icons[0].name != 'span' or 'zo-video-play-icon' not in icons[0].get('class', [])
            or icons[0].get('aria-hidden') != 'true' or icons[0].contents):
        return False
    players = body.find_all(recursive=False)
    return (body.name == 'div' and 'zo-block-body' in body.get('class', [])
            and not body.get_text(strip=True) and len(players) == 1
            and players[0].name == 'div' and 'zo-video-player' in players[0].get('class', [])
            and not players[0].contents)


def render(section):
    if section.layout in {'block-variation-labels', 'block-variation-data'}:
        from zo_graphics import load_variation_html
        renderer = load_variation_html('course_scoped_variation', c.ROOT)
        records = renderer.load_data(section.includes[0])
        matches = [record for record in records if record['id'] == section.target]
        if len(matches) != 1:
            raise ValueError(f'{section.target}: expected a unique canonical native table')
        return renderer.render_record(matches[0], renderer.math_fragments(matches))
    if section.layout == 'video-card':
        return video_card(section).decode_contents()
    if '{{<' in section.markdown or re.search(r'(?m)^\s*(?:\x60{3,}|~{3,})\s*\{[a-zA-Z]', section.markdown):
        raise ValueError(f'{section.target}: executable cells and Quarto shortcodes require native processing')
    command = [sys.executable, '-B', str(c.ROOT/'scripts/zo_python.py'), '-B',
               str(c.ROOT/'scripts/zo_quarto.py'), 'pandoc', '-f', 'markdown',
               '-t', 'html5', '--mathml', '--wrap=none']
    # Read the output file to avoid truncating long MathML lines in Quarto's stdout relay.
    scratch = c.ROOT / '.quarto'
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch) as folder:
        output = Path(folder) / 'fragment.html'
        result = subprocess.run([*command, '-o', str(output)], input=section.markdown, text=True,
                                encoding='utf-8', cwd=c.ROOT, capture_output=True, check=False)
        if result.returncode:
            raise ValueError(f'{section.target}: {result.stderr.strip()}')
        doc = BeautifulSoup(output.read_text(encoding='utf-8'), 'html.parser')
    # Keep local QMD references in the source for print. Scoped HTML
    # fragments use the same .html routes as the native web adapter.
    for link in doc.select('a[href]'):
        url = urlsplit(link['href'])
        if not url.scheme and not url.netloc and url.path.endswith('.qmd'):
            target = (section.owner.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(c.ROOT) or not target.is_file():
                raise ValueError(f'Missing local reference: {link["href"]}')
            link['href'] = urlunsplit(('', '', url.path[:-4] + '.html', url.query, url.fragment))
    if section.layout == 'reading-structured':
        for pair in doc.select('.zo-graph-pair'):
            from zo_graphics import set_lesson_graph_size

            caption = pair.select_one(':scope > figcaption, :scope > .r1-figcaption')
            images = pair.select('img')
            if len(images) != 2 or caption is None:
                raise ValueError('A graph pair needs two images and one caption')
            figure = doc.new_tag('figure', attrs={'id': pair['id'], 'class': 'math-figure zo-graph-pair'})
            for image in images:
                svg = (section.owner.parent/image['src']).resolve()
                if not svg.is_relative_to(section.owner.parent) or svg.suffix != '.svg':
                    raise ValueError('The graph must be a package-owned SVG')
                image['class'] = ['zo-graph-04']
                set_lesson_graph_size(image, svg, c.ROOT)
                viewport = doc.new_tag('div', attrs={'class': 'figure-viewport'})
                viewport.append(image.extract())
                figure.append(viewport)
            caption.name = 'figcaption'
            caption.attrs.clear()
            figure.append(caption.extract())
            pair.replace_with(figure)
    if section.layout == 'lesson-lead':
        if (doc.find('p', recursive=False) is None or doc.select_one('h1,h2,h3,h4,h5,h6,.zo-task-title')
                or any(re.match(r'^Gợi mở\s+\d+', p.get_text(' ', strip=True))
                       for p in doc.find_all('p', recursive=False))):
            raise ValueError(f'{section.target}: expected prose without an activity title')
    if section.layout == 'lesson-activity':
        title = doc.select_one('p:first-child > strong:only-child')
        if title is None:
            raise ValueError(f'{section.target}: expected a bold activity title')
        title['class'] = ['zo-task-title']
    if section.layout == 'block-table':
        from zo_course_tables import bind

        frame = doc.select_one('.table-scroll[id]')
        if frame is None or len(doc.select('table')) != 1:
            raise ValueError(f'{section.target}: expected one named table')
        root = doc.new_tag('main', attrs={'class': 'reader-content'})
        root.extend(list(doc.contents))
        doc.append(root)
        bind(doc, section.owner.parent.name, only=f'#{frame["id"]} table')
        raw = root.decode_contents()
    elif section.layout in {'reading-body', 'reading-disclosure', 'reading-structured', 'lesson-lead'} and doc.find('table'):
        from zo_course_tables import bind

        root = doc.new_tag('main', attrs={'class': 'reader-content'})
        root.extend(list(doc.contents))
        doc.append(root)
        for table in root.select('table'):
            owner = table.find_parent(id=True)
            if owner is None:
                raise ValueError(f'{section.target}: expected a named table')
            bind(doc, section.owner.parent.name, only=f'#{owner["id"]} table')
        raw = root.decode_contents()
    else:
        raw = overview(doc) if section.layout == 'overview' else str(doc).strip()
    if section.layout == 'lesson-intro':
        raw += '<span hidden data-lesson-intro-end></span>'
    if section.reading_title:
        raw = f'<h2 data-zo-full-text-title>{escape(section.reading_title)}</h2>' + raw
    return str(BeautifulSoup(raw, 'html.parser'))


class Locations(HTMLParser):
    """Find exact source offsets without reserializing the surrounding page."""
    def __init__(self, text, targets, variation_data=()):
        super().__init__(convert_charrefs=False)
        self.lines = [0] + [m.end() for m in re.finditer('\n', text)]
        self.targets = targets
        self.variation_data = variation_data
        self.ids = Counter()
        self.spans = {}
        self.openings = {}
        self.active = None
        self.feed(text)
        self.close()
        if self.active or set(targets) != self.spans.keys():
            raise ValueError('Missing or unclosed section: ' + str(set(targets) - self.spans.keys()))

    def source_position(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        key = attributes.get('id')
        if key:
            self.ids[key] += 1
        variation = tag == 'figure' and attributes.get('data-bbt') in self.variation_data
        if variation:
            key = attributes['data-bbt']
        if key in self.targets:
            source_note = tag == 'p' and 'zo-source-note' in attributes.get('class', '').split()
            if self.active or key in self.spans or (not variation and not source_note and tag not in {'section','article','div','main','aside','nav','details'}):
                raise ValueError(f'Ambiguous, nested or invalid HTML target: {key}')
            self.openings[key] = self.source_position()
            self.active = (key, tag, self.openings[key] + len(self.get_starttag_text()))
            self.depth = 1
        elif self.active and tag == self.active[1]:
            self.depth += 1

    def handle_endtag(self, tag):
        if self.active and self.active[1] == tag:
            self.depth -= 1
            if not self.depth:
                key, _, start = self.active
                self.spans[key] = (start, self.source_position())
                self.active = None


def same_numbered_task(before, after):
    previous = re.fullmatch(r'Nhiệm vụ (\d+)\s+—\s+.+', before)
    current = re.fullmatch(r'Nhiệm vụ (\d+)\s+—\s+.+', after)
    return previous is not None and current is not None and previous[1] == current[1]


def replace_block(old, new, layout, key):
    if layout == 'block-prose-excerpts':
        changes = []
        removals = []
        used = set()
        for marker in new.find_all(string=lambda item: isinstance(item, Comment)):
            if marker.strip().startswith('zo-remove-local-link '):
                href, _, label = marker.strip().removeprefix('zo-remove-local-link ').partition(' ')
                links = old.find_all('a', href=href)
                if not href.startswith('#') or not label or len(links) > 1:
                    raise ValueError(f'{key}: ambiguous local link {href}')
                if links:
                    link = links[0]
                    row = link.parent
                    if (row.name != 'p' or row.has_attr('id') or row.select_one('[id]')
                            or row.find_all(True) != [link] or link.get_text(strip=True) != label
                            or row.get_text(strip=True) != label):
                        raise ValueError(f'{key}: expected one standalone local link {href}')
                    used.add(id(row))
                    removals.append(row)
                continue
            if marker.strip().startswith('zo-remove-copy '):
                prefix = marker.strip().removeprefix('zo-remove-copy ').strip()
                candidates = [p for p in old.find_all('p')
                              if p.get_text(' ', strip=True).startswith(prefix)]
                if (not prefix or len(candidates) > 1 or (candidates and
                        (id(candidates[0]) in used or candidates[0].has_attr('id')
                         or candidates[0].select_one('[id],a,button')))):
                    raise ValueError(f'{key}: cannot remove anchored or ambiguous paragraph for {prefix}')
                if candidates:
                    used.add(id(candidates[0]))
                    removals.append(candidates[0])
                continue
            if not marker.strip().startswith('zo-copy '):
                continue
            prefix = marker.strip().removeprefix('zo-copy ')
            paragraph = marker.find_next_sibling()
            candidates = [p for p in old.find_all('p')
                          if p.get_text(' ', strip=True).startswith(prefix)]
            if (not prefix or len(candidates) != 1 or paragraph is None or paragraph.name != 'p'
                    or not paragraph.get_text(' ', strip=True).startswith(prefix)
                    or id(candidates[0]) in used):
                raise ValueError(f'{key}: expected a unique matching paragraph for {prefix}')
            used.add(id(candidates[0]))
            note = None
            note_marker = paragraph.next_sibling
            while isinstance(note_marker, str) and not note_marker.strip():
                note_marker = note_marker.next_sibling
            if isinstance(note_marker, Comment) and note_marker.strip() == 'zo-copy-note':
                note = note_marker.find_next_sibling()
                if (note is None or note.name != 'details' or not note.get('id')
                        or 'zo-learning-context-note' not in note.get('class', [])
                        or note.has_attr('open')
                        or [item.name for item in note.find_all(recursive=False)] != ['summary', 'div']):
                    raise ValueError(f'{key}: expected one named closed reading note after {prefix}')
                existing = old.find_all(id=note['id'])
                following = candidates[0].find_next_sibling()
                while following is not None and any(following is item for item in removals):
                    following = following.find_next_sibling()
                if existing and (len(existing) != 1 or existing[0] is not following
                                 or existing[0].name != 'details'):
                    raise ValueError(f'{key}: reading note is not next to {prefix}')
            changes.append((candidates[0], paragraph, note))
        if not changes:
            raise ValueError(f'{key}: missing prose edit declarations')
        for paragraph in removals:
            paragraph.decompose()
        for previous, replacement, note in changes:
            previous.clear()
            previous.extend(list(replacement.contents))
            if note is not None:
                following = previous.find_next_sibling()
                if following is not None and following.get('id') == note['id']:
                    following.replace_with(note.extract())
                else:
                    previous.insert_after(note.extract())
        return

    if layout in {'block-reading-copy', 'block-red-copy'}:
        region = old.find('div', class_='reading-region', recursive=False)
        if region is None:
            raise ValueError(f'{key}: expected the existing reading region')
        incoming = new.find_all(recursive=False)
        if layout == 'block-red-copy':
            selector = 'div.zo-block.zo-block-red'
            def red_title(block):
                heading = block.select_one(':scope > .zo-block-title')
                return heading.get_text(' ', strip=True) if heading else ''
            if len(incoming) != 1 or not incoming[0].select_one(':scope > .zo-block-title'):
                raise ValueError(f'{key}: expected one source knowledge block')
            matches = [block for block in region.select(':scope > ' + selector)
                       if red_title(block) == red_title(incoming[0])]
            if len(matches) != 1:
                raise ValueError(f'{key}: expected one displayed knowledge block with the matching title')
            holder = matches[0]
            incoming = incoming[0].find_all(['p', 'ol', 'ul'], recursive=False)
            existing = holder.find_all(['p', 'ol', 'ul'], recursive=False)
        else:
            heading = region.select_one(f':scope > [data-anchor-id="{key}"]')
            if heading is None:
                raise ValueError(f'{key}: expected the existing task title')
            existing = heading.find_next_siblings()
            # The last task of a review round may carry the separately sourced
            # checkpoint as a trailing block in the native reading region.
            while existing and existing[-1].get('id') and existing[-1].css.match('.zo-learning-checkpoint'):
                existing.pop()
        if (not incoming or [node.name for node in incoming] != [node.name for node in existing]
                or any(node.name not in {'p', 'ol', 'ul'} for node in incoming)):
            raise ValueError(f'{key}: expected the same reading block structure')
        for previous, replacement in zip(existing, incoming):
            previous.clear()
            previous.extend(list(replacement.contents))
        return

    if layout == 'block-task-questions':
        existing = old.select('details.zo-learning-guidance ol[type="a"]')
        if not existing:
            # A standalone assessment item holds its lettered list directly
            # under its numbered section, without a guidance disclosure.
            sections = old.find_all('section', recursive=False)
            if len(sections) == 1:
                existing = [item for item in sections[0].find_all('ol', recursive=False)
                            if item.get('type') == 'a' or 'a' in item.get('class', [])]
        incoming = new.find_all(recursive=False)
        if (len(existing) != 1 or len(incoming) != 1
                or incoming[0].name != 'ol' or incoming[0].get('type') != 'a'
                or len(existing[0].find_all('li', recursive=False)) != len(incoming[0].find_all('li', recursive=False))):
            raise ValueError(f'{key}: expected one matching list of lettered questions')
        existing[0].replace_with(incoming[0].extract())
        return

    if layout == 'block-solution-rubric':
        def rubric_nodes(container):
            headings = [paragraph for paragraph in container.find_all('p')
                        if (paragraph.get_text(strip=True).startswith('Căn cứ cho điểm (')
                            and paragraph.find('strong', recursive=False))]
            if (len(headings) != 1 or not headings[0].find_next_sibling() or
                    headings[0].find_next_sibling().name != 'ul'):
                raise ValueError(f'{key}: expected one grading heading followed by a list')
            return headings[0], headings[0].find_next_sibling()

        old_heading, old_list = rubric_nodes(old)
        new_heading, new_list = rubric_nodes(new)
        if old_heading.get_text(strip=True) != new_heading.get_text(strip=True):
            raise ValueError(f'{key}: the scoped rubric must retain its heading and total')
        old_list.replace_with(new_list.extract())
        return

    if layout == 'block-video-bridge':
        source = new.find_all(recursive=False)
        videos = old.find_all('details', class_='zo-learning-video', recursive=False)
        if len(source) != 1 or source[0].name != 'p' or len(videos) != 2:
            raise ValueError(f'{key}: expected one paragraph and two adjacent video cards')
        matches = [paragraph for paragraph in old.find_all('p', recursive=False)
                   if paragraph.get_text(' ', strip=True) == source[0].get_text(' ', strip=True)]
        if len(matches) != 1:
            raise ValueError(f'{key}: expected the same paragraph once in the current HTML')
        paragraph, = matches
        first, second = videos
        if paragraph in first.next_siblings and paragraph in second.previous_siblings:
            return
        opening = next((node for node in second.previous_siblings if isinstance(node, Comment)
                        and node.strip() == f'zo-section {second["id"]} video-card'), second)
        opening.insert_before(paragraph.extract())
        opening.insert_before('\n')
        return

    if layout == 'block-variation-data':
        selector = f'table.zo-variation-native[data-bbt="{key}"]'
        existing, incoming = old.select_one(selector), new.select_one(selector)
        if existing is None or incoming is None:
            raise ValueError(f'{key}: expected matching native tables')
        for group in ('thead', 'tbody'):
            existing.find(group, recursive=False).replace_with(incoming.find(group, recursive=False).extract())
        existing['data-intentional-error'] = incoming['data-intentional-error']
        return

    if layout == 'block-variation-labels':
        selector = f'table.zo-variation-native[data-bbt="{key}"]'
        existing, incoming = old.select_one(selector), new.select_one(selector)
        if existing is None or incoming is None:
            raise ValueError(f'{key}: expected matching native tables')
        old_rows, new_rows = existing.select('tr'), incoming.select('tr')
        if len(old_rows) != len(new_rows):
            raise ValueError(f'{key}: scoped label build cannot change the number of rows')
        for old_row, new_row in zip(old_rows, new_rows):
            old_cells = old_row.find_all(['th', 'td'], recursive=False)
            new_cells = new_row.find_all(['th', 'td'], recursive=False)
            if ([cell['data-source-value'] for cell in old_cells[1:]]
                    != [cell['data-source-value'] for cell in new_cells[1:]]
                    or old_cells[0].name != 'th' or new_cells[0].name != 'th'):
                raise ValueError(f'{key}: scoped label build cannot change table data')
            if old_cells[0]['data-source-value'] != new_cells[0]['data-source-value']:
                old_cells[0].replace_with(new_cells[0].extract())
        return

    if layout == 'block-figure-caption':
        source = new.find('figure', recursive=False)
        source_image = source.find('img') if source else None
        caption = source.find('figcaption', recursive=False) if source else None
        if source_image is None or caption is None:
            raise ValueError(f'{key}: expected one source image with caption')
        filename = Path(urlsplit(source_image.get('src', '')).path).name
        matches = [img for img in old.select('figure img[src]')
                   if Path(urlsplit(img['src']).path).name == filename]
        if len(matches) != 1:
            raise ValueError(f'{key}: expected a unique rendered figure for {filename}')
        image = matches[0]
        previous = image.find_parent('figure').find('figcaption', recursive=False)
        if previous is None:
            raise ValueError(f'{key}: the rendered figure has no caption')
        alt = source_image.get('data-fig-alt') or source_image.get('fig-alt') or source_image.get('alt')
        if alt:
            image['alt'] = alt
        previous.replace_with(caption.extract())
        return

    if layout == 'block-warmup-actions':
        from zo_course_labels import WARMUP_GROUP_IDS

        selector = '[data-zo-type="task"][data-zo-function="function.warmup"][id]'
        tasks = {task['id']: task for task in old.select(selector)}
        incoming = {task['id']: task for task in new.select(selector)}
        if not tasks or tasks.keys() != incoming.keys():
            raise ValueError(f'{key}: expected matching warmup tasks in HTML and source')
        for task_id, task in tasks.items():
            actions = [p for p in incoming[task_id].find_all('p', recursive=False)
                       if p.get_text(' ', strip=True) == 'Xem lời giải']
            if len(actions) != 1 or not actions[0].select_one('a[href^="#"]'):
                raise ValueError(f'{task_id}: expected one solution action in source')
            for previous in task.find_all('p', recursive=False):
                if previous.get_text(' ', strip=True) == 'Xem lời giải':
                    previous.decompose()
            task.append(actions[0].extract())
        for guide in WARMUP_GROUP_IDS:
            for link in old.select(f'a[href="#{guide}"]'):
                row = link.find_parent('p')
                if row is None or row.get_text(' ', strip=True) != 'Xem lời giải':
                    continue
                region = row.parent
                if 'reading-region' in region.get('class', []) and len(region.find_all(recursive=False)) == 1:
                    region.decompose()
                else:
                    row.decompose()
        return

    body = old.find('div', class_='zo-block-body', recursive=False)
    if layout in {'block-prefix', 'block-solution-prefix'}:
        first = new.find(recursive=False)
        label = first if layout == 'block-prefix' and first and first.name == 'p' and first.select_one('.zo-activity-label') else None
        if label is not None:
            title = old.find(['p', 'h4'], recursive=False)
            if title is None or title.get_text(' ', strip=True) != label.get_text(' ', strip=True):
                raise ValueError(f'{key}: expected the same task title in the current HTML and QMD')
            title.replace_with(label.extract())
        if body is not None and layout == 'block-solution-prefix':
            body = body.find('div', class_='zo-block-body', recursive=False) or body
        if body is None and layout == 'block-prefix' and old.find('summary', recursive=False):
            body = old.find('div', class_='reading-region', recursive=False)
        if body is not None:
            prefix_tags = ['p', 'ol'] if layout == 'block-solution-prefix' else ['p']
            start = body.find(prefix_tags, recursive=False)
        elif label is not None:
            start = label.find_next_sibling()
        else:
            title = next((p for p in old.find_all('p', recursive=False)
                          if p.find(class_='zo-task-title', recursive=False)), None)
            if title is None and layout == 'block-prefix':
                first = old.find(recursive=False)
                if first is not None and first.name == 'p':
                    bold = first.find('strong', recursive=False)
                    if bold is not None and bold.get_text(strip=True) == first.get_text(strip=True):
                        title = first
                elif first is not None and first.name == 'section':
                    # A fresh Quarto task can retain its generated heading
                    # section, whereas the current reader uses a flat title.
                    title = first.find(['h3', 'h4'], recursive=False)
            start = title.find_next_sibling() if title else None
        prefix_nodes = new.find_all(recursive=False)
        summary = old.find('summary', recursive=False)
        foundation_heading = summary and summary.find('h3', attrs={'data-zo-foundation': True}, recursive=False)
        figure_ids = {
            node['id'] for node in new.find_all('figure', recursive=layout == 'block-solution-prefix')
            if node.get('id')
            and node.get('data-zo-role') == 'context-illustration'
            and body is not None
            and (layout == 'block-solution-prefix' or foundation_heading is not None)
        }
        def is_prefix_node(node):
            return (node.name == 'p'
                    or (layout == 'block-solution-prefix' and node.name == 'ol' and node.get('type') == 'a')
                    or (node.name == 'figure' and node.get('id') in figure_ids))

        if start is not None and layout == 'block-solution-prefix':
            for previous in start.find_previous_siblings():
                if previous.name != 'figure' or previous.get('id') not in figure_ids:
                    break
                start = previous

        if start is None or not is_prefix_node(start) or not prefix_nodes or not all(map(is_prefix_node, prefix_nodes)):
            raise ValueError(f'{key}: expected a prose introduction with supported content')
        for p in list(new.contents):
            start.insert_before(p.extract())
        for first in [start, *start.next_siblings]:
            if getattr(first, 'name', None) and (
                    not is_prefix_node(first) or (first.has_attr('id') and first.name != 'figure')):
                break
            first.extract()
        return

    frame = new.select_one('.table-scroll[id]')
    if layout == 'block-table' and frame is not None and frame['id'] == key:
        existing = old.find('table', recursive=False)
        incoming = frame.find('table', recursive=False)
        if existing is None or incoming is None:
            raise ValueError(f'{key}: expected matching table frames')
        # Preserve the classes applied to the same grid by Quarto's native HTML path.
        if 'table' not in incoming.get('class', []):
            incoming['class'] = ['table', *incoming.get('class', [])]
        for row in incoming.select('thead > tr'):
            row['class'] = ['header', *row.get('class', [])]
        for index, row in enumerate(incoming.select('tbody > tr')):
            row['class'] = ['odd' if index % 2 == 0 else 'even', *row.get('class', [])]
        old.clear()
        old.extend(list(frame.contents))
        return
    previous = body.find(id=frame['id'], recursive=False) if body and frame else None
    if previous is None:
        raise ValueError(f'{key}: missing matching table frame')
    hint = body.find(id=previous.get('aria-describedby'), recursive=False) if previous.has_attr('aria-describedby') else None
    if hint:
        hint['hidden'] = ''
    for tail in list(previous.next_siblings):
        if getattr(tail, 'name', None) and (tail.name != 'p' or tail.has_attr('id')):
            break
        tail.extract()
    for node in list(new.contents):
        previous.insert_before(node.extract())
    previous.decompose()


def preserve_reading_blocks(region, new, key):
    for block in region.find_all(recursive=False):
        ident = block.get('id')
        if not ident or 'zo-graph-pair' in block.get('class', []):
            continue
        candidate = new.find(id=ident)
        if candidate is None:
            raise ValueError(f'{key}: no source for existing content block {ident}')
        if block.name == candidate.name == 'figure':
            old_images, new_images = block.find_all('img'), candidate.find_all('img')
            if len(old_images) == len(new_images) == 1:
                old_image, new_image = old_images[0], new_images[0]
                old_name = Path(urlsplit(old_image.get('src', '')).path).name
                new_name = Path(urlsplit(new_image.get('src', '')).path).name
                if old_name and old_name == new_name:
                    if new_image.has_attr('alt'):
                        old_image['alt'] = new_image['alt']
                    if (candidate.get('data-zo-role') == 'context-illustration'
                            and block.get('data-zo-role') == 'context-illustration'):
                        if candidate.has_attr('style'):
                            block['style'] = candidate['style']
                        for dimension in ('width', 'height'):
                            if new_image.has_attr(dimension):
                                old_image[dimension] = new_image[dimension]
                    old_caption, new_caption = block.figcaption, candidate.figcaption
                    if old_caption is not None and new_caption is not None:
                        old_caption.clear()
                        old_caption.extend(list(new_caption.contents))
        if candidate.parent.get('class') == ['content-visible'] and len(candidate.parent.find_all(recursive=False)) == 1:
            candidate = candidate.parent
        candidate.replace_with(block.extract())


def replace_view_outline(text, entry):
    """Update one view's outline while preserving the rest of the reader shell."""
    reader = BeautifulSoup(text, 'html.parser').select_one('.reader-content')
    if reader is None:
        raise ValueError('Missing reader for outline update')
    current = json.loads(reader.get('data-zo-contents', '[]'))
    updated = [entry if item['view'] == entry['view'] else item for item in current]
    if not any(item['view'] == entry['view'] for item in current):
        updated.append(entry)
    if current == updated:
        return text
    return replace_reader_attribute(text, reader, 'data-zo-contents',
                                    json.dumps(updated, ensure_ascii=False, separators=(',', ':')))


def replace_reader_attribute(text, reader, name, value):
    """Replace a reader binding without reserializing its contents."""
    if reader.get(name) == value:
        return text
    start = sum(map(len, text.splitlines(keepends=True)[:reader.sourceline - 1])) + reader.sourcepos
    tag = re.compile(r'''<div\b(?:[^>"']|"[^"]*"|'[^']*')*>''').match(text, start)
    if tag is None:
        raise ValueError('Missing source tag for reader binding update')
    attribute = f' {name}="{escape(value, quote=True)}"'
    opening, count = re.subn(rf''' {re.escape(name)}=(?:"[^"]*"|'[^']*')''', lambda _: attribute,
                             tag[0], count=1)
    if count == 0:
        opening = opening[:-1] + attribute + '>'
    return text[:start] + opening + text[tag.end():]


def solution_guide_region(text, key):
    """Give both legacy and current readers the same source-owned intro target."""
    start, end = Locations(text, ['loi-giai']).spans['loi-giai']
    prefix = re.match(
        r'\s*(<div\b[^>]*\bclass="reading-region"[^>]*)(>\s*<h2\b[^>]*>[^<]+</h2>)',
        text[start:end],
    )
    if prefix is None:
        raise ValueError('Expected the Lời giải title in its opening reading region')
    region_id = 'zo-solution-intro-projection'
    tagged = prefix[1] + f' id="{region_id}"' + text[start + prefix.end(1):end]
    _, stop = Locations(tagged, [region_id]).spans[region_id]
    boundary = end - (len(tagged) - stop)
    begin = start + prefix.end()
    intro = BeautifulSoup(text[begin:boundary], 'html.parser')
    if intro.find(['section', 'details', 'h2', 'h3', 'h4']):
        raise ValueError('The Lời giải intro overlaps the solution content')
    if any(node['id'] != key for node in intro.select('[id]')):
        raise ValueError('The Lời giải intro contains another named target')
    previous = intro.find(id=key)
    required = ' data-zo-instructions="required"' if previous and previous.get('data-zo-instructions') == 'required' else ''
    return text[:begin] + f'<div id="{key}"{required}></div>' + text[boundary:]


def project(text, fragments, output, *, reading_bodies=(), reading_prefixes=(), reading_structured=(),
            reading_headings=(), reading_disclosures=(), group_headings=(), task_headings=(), block_layouts=None,
            anchor_moves=(), solution_guides=()):
    if not fragments:
        return text, {}
    for key in solution_guides:
        text = solution_guide_region(text, key)
    variation_data = {key for key, layout in (block_layouts or {}).items() if layout == 'block-variation-data'}
    index = Locations(text, fragments, variation_data)
    ids = index.ids.copy()
    movable = {}
    for anchor, start_region, end_region in anchor_moves:
        if (anchor in movable or start_region == end_region
                or {start_region, end_region} - index.spans.keys() or ids[anchor] != 1):
            raise ValueError('Anchor migration must name two selected regions and one existing anchor')
        def owns(fragment):
            return len(BeautifulSoup(fragment, 'html.parser').find_all(id=anchor))
        start_begin, start_end = index.spans[start_region]
        end_begin, end_end = index.spans[end_region]
        old_owners = (owns(text[start_begin:start_end]), owns(text[end_begin:end_end]))
        new_owners = (owns(fragments[start_region]), owns(fragments[end_region]))
        if old_owners not in {(1, 0), (0, 1)} or new_owners != (0, 1):
            raise ValueError('Anchor migration destination was not preserved: ' + anchor)
        movable[anchor] = start_region
    evidence = {}
    links = []
    replacements = {}
    opening_updates = {}
    checkpoint_labels = {}
    for key, (start, end) in index.spans.items():
        before = text[start:end]
        if (block_layouts or {}).get(key) == 'block-image-alt':
            new = BeautifulSoup(fragments[key], 'html.parser')
            desired = {}
            for img in new.select('img'):
                url = urlsplit(img.get('src', ''))
                name = Path(url.path).name
                alt = img.get('data-fig-alt', '').strip()
                if (url.scheme or url.netloc or url.query or url.fragment
                        or not name or name in desired or not alt):
                    raise ValueError(f'{key}: expected unique local images with explicit fig-alt')
                desired[name] = alt
            if not desired:
                raise ValueError(f'{key}: expected at least one image description')
            used = Counter()
            def update_image(match):
                tag = BeautifulSoup(match[0], 'html.parser').img
                name = Path(urlsplit(tag.get('src', '')).path).name
                if name not in desired:
                    return match[0]
                used[name] += 1
                if not tag.has_attr('alt'):
                    raise ValueError(f'{key}: expected an existing alt attribute for {name}')
                updated, count = re.subn(r'(?<![\w-])alt="[^"]*"', lambda _: 'alt="' + escape(desired[name], quote=True) + '"', match[0])
                if count != 1:
                    raise ValueError(f'{key}: expected one canonical alt attribute for {name}')
                return updated
            after = re.sub(r'<img\b[^>]*>', update_image, before)
            if used != Counter(desired.keys()):
                raise ValueError(f'{key}: image descriptions did not match unique shown figures')
            replacements[key] = after
            evidence[key] = {'previous': digest(before.encode()), 'html': digest(after.encode()), 'ids': []}
            continue
        old = BeautifulSoup(before, 'html.parser')
        old_ids = Counter(n['id'] for n in old.select('[id]'))
        incoming_html = fragments[key]
        new = BeautifulSoup(incoming_html, 'html.parser')
        opening = text[index.openings[key]:start]
        opening_tag = BeautifulSoup(opening, 'html.parser').find() if opening.startswith('<p') else None
        if opening_tag is not None and opening_tag.css.match('p.zo-source-note'):
            paragraphs = new.find_all(recursive=False)
            if (len(paragraphs) != 1 or paragraphs[0].name != 'p'
                    or new.get_text(' ', strip=True) != paragraphs[0].get_text(' ', strip=True)):
                raise ValueError(f'{key}: expected one source-note paragraph')
            incoming_html = paragraphs[0].decode_contents()
            new = BeautifulSoup(incoming_html, 'html.parser')
        if key == 'nhat-ky':
            # Standalone structured rendering does not run the native table
            # filter. Retain its scroll hint with the same table owner only.
            carried_hint = False
            for hint in old.select('.r1-table-scroll-hint[id$="-hint"]'):
                ident = hint['id']
                owner_id = ident.removesuffix('-hint')
                old_table = old.find(id=owner_id)
                new_table = new.find(id=owner_id)
                if (old_table is not None and new_table is not None
                        and ident in old_table.get('aria-describedby', '').split()
                        and new.find(id=ident) is None):
                    new_table.insert_before(BeautifulSoup(str(hint), 'html.parser').find())
                    describedby = new_table.get('aria-describedby', '').split()
                    new_table['aria-describedby'] = ' '.join(dict.fromkeys([*describedby, ident]))
                    carried_hint = True
            if carried_hint:
                incoming_html = new.decode_contents()
        retired = set()
        if (key in reading_bodies or key in reading_prefixes or key in reading_structured
                or key in reading_headings or key in reading_disclosures):
            region = old.find('div', class_='reading-region', recursive=False)
            owner = old
            if (region is None and key in reading_bodies
                    and any(p.select_one('.zo-activity-label') for p in old.find_all('p', recursive=False))):
                # Native activity blocks may already own their prose directly.
                region = old.new_tag('div', attrs={'class': 'reading-region',
                                                  'data-reading-reason': 'Source-owned complete reading unit'})
                region.extend(list(old.contents))
                old.append(region)
            if region is None and key in reading_prefixes:
                wrapper = old.find('div', recursive=False)
                if wrapper is not None and not wrapper.has_attr('id'):
                    owner = wrapper
                    region = owner.find('div', class_='reading-region', recursive=False)
            heading = region.find(['h2', 'h3', 'h4'], recursive=False) if region else None
            if heading is None and region is not None and key in reading_bodies:
                heading = region.select_one(':scope > p[data-anchor-id]:has(.zo-activity-label)')
            if heading is None and key in reading_prefixes:
                round_disclosure = old.find('details', class_='r01-review-round', recursive=False)
                if round_disclosure is not None:
                    owner = round_disclosure
                    region = owner.find('div', class_='reading-region', recursive=False)
                    heading = owner.select_one(':scope > summary > h3') if region is not None else None
            if (key in reading_bodies or key in reading_structured) and region is not None:
                incoming = next((p for p in new.find_all('p', recursive=False)
                                 if p.select_one('.zo-activity-label')), None)
                if incoming is not None:
                    previous = heading or region.select_one(':scope > p:has(.zo-activity-label)')
                    old_label = previous.get_text(' ', strip=True) if previous is not None else ''
                    label = incoming.get_text(' ', strip=True)
                    if re.fullmatch(r'Điểm dừng \d{2}', label):
                        opening = text[index.openings[key]:start]
                        wrapper = BeautifulSoup(opening, 'html.parser').find()
                        if wrapper.get('data-zo-type') == 'checkpoint':
                            checkpoint_labels[key] = label
                            return_label = wrapper.get('data-r1-return-label', '')
                            if return_label.startswith(label + ' — '):
                                wrapper['data-r1-return-label'] = label
                                opening_updates[key] = str(wrapper).removesuffix(f'</{wrapper.name}>')
                    if old_label != label and not (key in checkpoint_labels and old_label.startswith(label + ' — ')):
                        raise ValueError(f'{key}: expected the same activity label in QMD and HTML')
                    heading = incoming.extract()
                    heading['data-anchor-id'] = key
                    previous.replace_with(heading)
            if key in reading_disclosures and region is not None and heading is None:
                existing = region.select_one(':scope > details > summary > :is(h2, h3, h4)')
                if existing is not None:
                    disclosure = existing.parent.parent
                    disclosure.insert_before(existing.extract())
                    disclosure.decompose()
                    heading = existing
            tail = region.find_next_siblings() if region is not None else []
            trailing_subsections = (key in reading_prefixes or key in reading_bodies) and all(
                node.name == 'section' or (owner is not old and 'reading-region' in node.get('class', []))
                for node in tail
            ) and all(node.name == 'section' for node in owner.find_next_siblings())
            if heading is None or heading.get('data-anchor-id') != key or (tail and not trailing_subsections):
                raise ValueError(f'{key}: expected one reading region with its own heading')
            overview_title = new.find('h2', attrs={'data-zo-full-text-title': True}, recursive=False)
            if overview_title is not None:
                heading.string = overview_title.get_text(strip=True)
                overview_title.decompose()
                legacy = old.find('section', id='cach-hoc-r3g01', recursive=False)
                if legacy is not None:
                    retired = {legacy['id'], *(node['id'] for node in legacy.select('[id]'))}
                    legacy.decompose()
            if key in reading_headings:
                incoming = new.find_all(recursive=False)
                if len(incoming) != 1 or incoming[0].name != heading.name or incoming[0].get('id') != key:
                    raise ValueError(f'{key}: expected one heading with the declared title and ID')
                heading.clear()
                heading.extend(list(incoming[0].contents))
            elif key in reading_prefixes:
                flow_tags = {'p', 'ol', 'ul'}
                incoming = new.find_all(recursive=False)
                owned_blocks = {(node.name, node['id']) for node in incoming
                                if node.get('id') and (node.name in {'figure', 'details'}
                                    or (node.name == 'div' and
                                        {'zo-block', 'zo-block-red'} <= set(node.get('class', []))))}
                if any(node.name not in flow_tags and (node.name, node.get('id')) not in owned_blocks
                       for node in incoming):
                    raise ValueError(f'{key}: expected paragraphs, lists, or named figures, disclosures and red knowledge blocks')
                heading_in_region = heading.parent is region
                previous = heading.next_siblings if heading_in_region else region.contents
                for node in list(previous):
                    if (getattr(node, 'name', None) and (node.name not in flow_tags or node.has_attr('id'))
                            and (node.name, node.get('id')) not in owned_blocks):
                        break
                    node.extract()
                for node in reversed(list(new.contents)):
                    if heading_in_region:
                        heading.insert_after(node.extract())
                    else:
                        region.insert(0, node.extract())
            else:
                if key in reading_structured and key != 'nhat-ky':
                    preserve_reading_blocks(region, new, key)
                for node in list(heading.next_siblings):
                    node.extract()
                if key in reading_disclosures:
                    disclosure = old.new_tag('details', attrs={'class': 'zo-learning-guidance r1-details zo-block zo-block-gray'})
                    summary = old.new_tag('summary', attrs={'class': 'zo-block-title'})
                    body = old.new_tag('div', attrs={'class': 'zo-block-body'})
                    heading['style'] = 'font:inherit;margin:0'
                    summary.append(heading.extract())
                    body.extend(list(new.contents))
                    disclosure.extend([summary, body])
                    region.append(disclosure)
                else:
                    region.extend(list(new.contents))
            new = old
        if key in group_headings:
            title = new.find('h3', recursive=False)
            matches = old.find_all('h3', attrs={'data-anchor-id': key})
            if (title is None or title.get('id') != key or len(matches) != 1
                    or matches[0].get_text(' ', strip=True) != title.get_text(' ', strip=True)):
                raise ValueError(f'{key}: expected one matching group title in QMD and HTML')
            heading, = matches
            region = heading.parent
            if region.parent is not old:
                if 'reading-region' not in region.get('class', []):
                    raise ValueError(f'{key}: expected a group title in a reading region')
                owner = region.find_parent(id=True)
                if owner is None or owner.parent is not old or owner.get('data-zo-type') != 'task':
                    raise ValueError(f'{key}: expected the misplaced title in a direct child task')
                group_region = old.new_tag('div', attrs={
                    'class': 'reading-region', 'data-reading-reason': 'Source-owned complete reading unit',
                })
                group_region.append(heading.extract())
                owner.insert_before(group_region)
            new = old
        if key in task_headings:
            title = new.find(['h4', 'p'], recursive=False)
            if title is not None and title.name == 'p' and not title.select_one('.zo-activity-label'):
                title = None
            first = old.find(recursive=False)
            existing = first
            if first and first.name in {'div', 'section'}:
                existing = first.find(['h4', 'p'], recursive=False)
            if title is None or existing is None:
                raise ValueError(f'{key}: expected one task title in the current HTML and QMD')
            previous_title = existing.get_text(' ', strip=True)
            source_title = title.get_text(' ', strip=True)
            if (previous_title != source_title
                    and not (title.name == 'p' and same_numbered_task(previous_title, source_title))):
                raise ValueError(f'{key}: expected the same task title in the current HTML and QMD')
            if title.name == 'p':
                existing.replace_with(title.extract())
            elif existing.name == 'p':
                existing.name = 'h4'
                existing.clear()
                existing.extend(list(title.contents))
            if 'zo-learning-task--item' in title.get('class', []):
                opening = text[index.openings[key]:start]
                wrapper = BeautifulSoup(opening, 'html.parser').find()
                classes = wrapper.get('class', [])
                if 'zo-learning-task--item' not in classes:
                    wrapper['class'] = classes + ['zo-learning-task--item']
                    opening_updates[key] = str(wrapper).removesuffix(f'</{wrapper.name}>')
            new = old
        if block_layouts and block_layouts.get(key, '').startswith('block-'):
            layout = block_layouts[key]
            if layout == 'block-table':
                frame = new.select_one('.table-scroll[id]')
                if frame is not None and frame['id'] == key:
                    opening = text[index.openings[key]:start]
                    wrapper = BeautifulSoup(opening, 'html.parser').find()
                    wrapper['class'] = list(dict.fromkeys(wrapper.get('class', []) + frame.get('class', [])))
                    for attr in ('aria-label', 'role', 'tabindex'):
                        if attr in frame.attrs:
                            wrapper[attr] = frame[attr]
                    opening_updates[key] = str(wrapper).removesuffix(f'</{wrapper.name}>')
            replace_block(old, new, layout, key)
            new = old
        if block_layouts and block_layouts.get(key) == 'lesson-lead':
            opening = text[index.openings[key]:start]
            wrapper = BeautifulSoup(opening, 'html.parser').find()
            wrapper['data-zo-lead'] = 'true'
            opening_updates[key] = str(wrapper).removesuffix(f'</{wrapper.name}>')
        replacements[key] = str(new) if new is old else incoming_html
        new_ids = Counter(n['id'] for n in new.select('[id]'))
        moved_from_here = {anchor for anchor, source in movable.items() if source == key}
        missing = old_ids.keys() - new_ids.keys() - moved_from_here - retired
        if missing:
            raise ValueError(f'{key}: removing existing anchors needs migration: {missing}')
        ids.subtract(old_ids)
        ids.update(new_ids)
        links.extend(n[attr] for attr in ('href','src','poster') for n in new.select(f'[{attr}]'))
        evidence[key] = {'previous': digest(before.encode()), 'html': digest(replacements[key].encode())}
        evidence[key]['ids'] = list(new_ids)
    for key, data in evidence.items():
        if any(ids[i] != 1 for i in data.pop('ids')):
            raise ValueError(f'{key}: duplicate HTML anchor')
    for value in links:
        url = urlsplit(value)
        if url.scheme or url.netloc:
            continue
        if not url.path and url.fragment and ids[unquote(url.fragment)] != 1:
            raise ValueError('Missing or ambiguous target: ' + value)
        if url.path:
            path = (c.OUT / unquote(url.path).lstrip('/') if url.path.startswith('/')
                    else output.parent / unquote(url.path)).resolve()
            if not path.is_relative_to(c.OUT) or (not path.is_file() and path not in _BATCH_TARGETS.get()):
                raise ValueError('Missing local section resource: ' + value)
    for key, (start, end) in sorted(index.spans.items(), key=lambda pair: pair[1][0], reverse=True):
        opening = opening_updates.get(key)
        if opening is not None:
            start = index.openings[key]
        text = text[:start] + (opening or '') + replacements[key] + text[end:]
    if checkpoint_labels:
        reader = BeautifulSoup(text, 'html.parser').select_one('.reader-content[data-zo-contents]')
        if reader is not None:
            outline = json.loads(reader['data-zo-contents'])
            pending = [item for view in outline if view['view'] == 'on-lai' for item in view['items']]
            changed = False
            while pending:
                item = pending.pop()
                pending.extend(item.get('children', []))
                label = checkpoint_labels.get(item.get('target'))
                if label and item.get('label', '').startswith(label + ' — '):
                    item['label'] = label
                    changed = True
            if changed:
                text = replace_reader_attribute(text, reader, 'data-zo-contents',
                                                json.dumps(outline, ensure_ascii=False, separators=(',', ':')))
    return text, evidence


@contextmanager
def build_lock(path):
    """An OS lock is released even if a concurrent builder is interrupted."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as stream:
        if not stream.tell():
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        deadline = monotonic() + 3
        while True:
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                    raise
                if monotonic() >= deadline:
                    raise ValueError(
                        f'Đang có lượt dựng vùng khác giữ khóa ghi {path.name}. '
                        'Chưa ghi HTML. Hãy thử lại sau khi lượt kia hoàn tất.'
                    ) from exc
                sleep(0.15)
        yield


def publish_changes(changes):
    """Stage all writes first, compare original bytes and roll back a failed batch."""
    from tempfile import NamedTemporaryFile
    staged = {}
    applied = []
    def stage(path, data):
        with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
            temporary.write(data)
            return Path(temporary.name)
    try:
        for path, (before, after) in changes.items():
            if before != after:
                staged[path] = stage(path, after)
        for path, temp in staged.items():
            current = path.read_bytes() if path.exists() else None
            if current != changes[path][0]:
                raise ValueError(f'File changed during section build: {path}')
            os.replace(temp, path)
            applied.append(path)
    except BaseException:
        for path in reversed(applied):
            before, after = changes[path]
            if path.read_bytes() == after:
                if before is None:
                    path.unlink()
                else:
                    os.replace(stage(path, before), path)
        raise
    finally:
        for temp in staged.values():
            temp.unlink(missing_ok=True)


def sync_lesson_graphs(html, output, qmd, changes, protected):
    from zo_graphics import set_lesson_graph_size
    from zo_g04_revision_contract import (apply_graph_description, graph_descriptions,
                                          require_graph_descriptions_used)

    package = qmd.parent.resolve()
    descriptions = graph_descriptions(qmd) if package.name == 'r1_g04' else {}
    manifest = package/'giao_dien/hinh_manifest.json'
    figures = json.loads(manifest.read_text(encoding='utf-8'))['figures']
    by_name = {Path(figure['svg']).name: figure for figure in figures if figure['role'] == 'lesson'}
    used = set()
    runtime_assets = (c.OUT/'assets/zo_web_2027').resolve()

    def sync(match):
        tag = BeautifulSoup(match[0], 'html.parser').img
        described = apply_graph_description(tag, descriptions)
        if tag.get('data-zo-graph-role') != 'lesson':
            return str(tag) if described else match[0]
        url = urlsplit(tag['src'])
        destination = (output.parent/unquote(url.path)).resolve()
        spec = by_name.get(destination.name)
        if (url.scheme or url.netloc or not destination.is_relative_to(runtime_assets)
                or spec is None or destination.parent.name != 'content'
                or not destination.is_file()):
            raise ValueError('Unexpected current lesson graph: '+tag['src'])
        source = (package/spec['svg']).resolve()
        if not source.is_relative_to(package):
            raise ValueError('Lesson graph escapes its package: '+source.name)
        approved = source.read_bytes()
        if digest(approved) != spec['svg_sha256']:
            raise ValueError('Lesson graph source failed SHA-256: '+source.name)
        if destination not in changes:
            previous = destination.read_bytes()
            changes[destination] = previous, approved
        protected.update((source, destination))
        used.add(destination.name)
        set_lesson_graph_size(tag, source, c.ROOT)
        return str(tag)

    if descriptions:
        # The separate overview also reuses these SVGs and has its own prose.
        start, end = Locations(html, ['toan-van']).spans['toan-van']
    else:
        start, end = 0, len(html)
    result = html[:start] + re.sub(r'<img\b[^>]*>', sync, html[start:end]) + html[end:]
    require_graph_descriptions_used(descriptions)
    if used != by_name.keys():
        raise ValueError('Current HTML and lesson graph manifest inventory differ')
    protected.add(manifest)
    return result, len(used)


def build_sections(pages, targets, current, report, plan=False, *, prepare=None, native_view=None,
                   preserved_baseline=None, sync_graphs=False):
    import json
    from datetime import datetime, timezone
    from zo_course_solution_prompts import project_solution_prompts
    current_bytes = current.read_bytes()
    record = json.loads(current_bytes)
    manifest_path = c.ROOT/c.HOME/'_quy_trinh/ban_dang_duyet.json'
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    owners = {page: page.with_suffix('.qmd') for page in [*c.PAGES.values(), c.FOUNDATION]}
    if 'home' in c.PAGES:
        for name in record['outputs']:
            page = Path(name)
            if page.parent == c.HOME and page not in owners:
                owners[page] = c.PAGES['home'].with_suffix('.qmd')
    def page_sections(page):
        source = owners[page]
        destination = page.name if page != source.with_suffix('.html') else None
        return declarations(c.ROOT/source, output=destination)
    catalog = {page: page_sections(page) for page in owners}
    selected_pages = {page for page, source in owners.items() if not pages or source in pages}
    selections = {(s.owner, s.target) for page in selected_pages for s in catalog[page].values()
                  if not targets or s.target in targets}
    missing = set(targets) - {key for _, key in selections}
    if missing:
        raise ValueError(f'No QMD section binding for {sorted(missing)} in the requested scope')
    if not selections and pages:
        raise ValueError('These QMD sources have no independently renderable sections')
    history = record.setdefault('section_builds', {})
    for page in selected_pages:
        removed = history.get(page.as_posix(), {}).keys() - catalog[page].keys()
        if removed and not targets:
            raise ValueError(f'{page}: removed section bindings require an explicit migration: {sorted(removed)}')
    history_changed = False
    changed_includes = set()
    for page in selected_pages:
        for key, section in catalog[page].items():
            if (section.owner, key) in selections and section.layout not in {'block-variation-labels', 'block-variation-data'}:
                prior = history.get(page.as_posix(), {}).get(key, {}).get('includes', {})
                for path in section.includes:
                    name = path.relative_to(c.ROOT).as_posix()
                    observed = digest(path.read_bytes())
                    previous = prior.get(name)
                    if previous == observed:
                        continue
                    if previous is None:
                        # First use of an unchanged include belongs to the
                        # selected section, not to the existing consumers.
                        recorded = {
                            item['includes'][name]
                            for sections in history.values()
                            for item in sections.values()
                            if name in item.get('includes', {})
                        }
                        if recorded == {observed}:
                            continue
                    changed_includes.add(path)
    pending = {}
    for page, sections in catalog.items():
        for key, section in sections.items():
            if (section.owner, key) not in selections and changed_includes.isdisjoint(section.includes):
                continue
            previous = history.get(page.as_posix(), {}).get(key, {})
            signature = section.signature()
            if previous.get('input') != signature or targets:
                pending.setdefault(page, {})[key] = (section, signature)
    result = {'sections': {p.as_posix(): list(s) for p,s in pending.items()}, 'built': {},
              'full_pages_built': 0}
    if plan:
        return result
    changes = {}
    cache = {}
    protected = set()
    asset_checks = {}
    recovered_assets = {}

    def check_asset(before, key, name):
        if digest(before) == record['assets'].get(key):
            return
        # A Windows file lock can interrupt a batch after replacing app.js
        # but before recording it. Recover only the exact canonical output.
        if name != 'app.js' or before != c.shared_interface_asset(name):
            raise ValueError('Asset differs from its recorded output: ' + key)
        recovered_assets[c.OUT / key] = before

    layouts = {section.layout for values in pending.values() for section, _ in values.values()}
    if {'block-table', 'lesson-lead', 'reading-body', 'reading-structured'} & layouts:
        protected.update(block_table_inputs())
    runtime = (getattr(prepare, 'requires_runtime', False)
               or any('nhat-ky' in values and values['nhat-ky'][0].layout == 'reading-structured'
                      for values in pending.values())
               or any(page.parent.name in {'r3_g01', 'r1_g01', 'r1_g02', 'r6_g04'} and 'tai-lieu-doi-chieu' in values
                      for page, values in pending.items())
               or any(page.parent.name == 'r2_g01' and 'danh-muc-nguon' in values
                      for page, values in pending.items())
               or any(page.parent.name in {'r1_g03', 'r1_g05', 'r2_g02', 'r3_g02', 'r3_g03', 'r3_g04', 'r3_g05', 'r3_g06', 'r3_g07'} and 'nguon' in values
                      for page, values in pending.items()))
    for layout in sorted(layouts):
        for name in SECTION_ASSETS.get(layout, ()):
            source = c.DESIGN/name
            output = c.ASSETS/name
            key = output.relative_to(c.OUT).as_posix()
            before, after = changes.get(output, (output.read_bytes(), output.read_bytes()))
            check_asset(before, key, name)
            data = source.read_bytes().replace(b'\r\n', b'\n')
            if name.endswith('.css'):
                old = section_style(after, layout)
                new = section_style(data, layout)
                if old:
                    after = after.replace(old, new, 1)
                elif new:
                    after += b'\n' + new + b'\n'
            else:
                after = c.shared_interface_asset(name) if name == 'app.js' else data
            changes[output] = before, after
            protected.update((source, output))
    if runtime:
        source = c.DESIGN / 'app.js'
        output = c.ASSETS / source.name
        before = output.read_bytes()
        check_asset(before, output.relative_to(c.OUT).as_posix(), source.name)
        changes[output] = before, c.shared_interface_asset(source.name)
        protected.update((source, output))
    for output, (before, after) in changes.items():
        key = output.relative_to(c.OUT).as_posix()
        record['assets'][key] = digest(after)
        if after != before:
            result.setdefault('updated_assets', []).append(key)
            if output.suffix == '.css':
                result['updated_stylesheet'] = key
    for page, candidates in pending.items():
        output = c.OUT/page
        before = output.read_bytes()
        name = page.as_posix()
        observed = digest(before)
        recorded = record['outputs'].get(name)
        preserve = preserved_baseline is not None and preserved_baseline[0] == page
        if preserve and observed != preserved_baseline[1]:
            raise ValueError('HTML changed after the baseline was inspected: ' + name)
        if observed != recorded and not preserve:
            raise ValueError('HTML differs from its recorded output: ' + name)
        if preserve:
            result['preserved_html_baseline'] = {'page': name, 'recorded': recorded, 'observed': observed}
        fragments = {}
        for key, (section, signature) in candidates.items():
            if signature not in cache:
                cache[signature] = render(section)
            fragments[key] = cache[signature]
            protected.update([section.owner, *section.includes])
        baseline = before.decode('utf-8')
        if prepare is not None:
            baseline = prepare(page, baseline)
        foundation_proof = {}
        for key, (section, _) in candidates.items():
            if section.layout == 'foundation-solutions':
                from zo_course_foundation import project_central_answers
                baseline, evidence = project_central_answers(baseline, fragments.pop(key), output, section.owner, key)
                foundation_proof[key] = evidence
        if native_view and page in selected_pages:
            start, end = Locations(baseline, [native_view]).spans[native_view]
            lesson = BeautifulSoup(baseline[start:end], 'html.parser')
            if any(key != native_view and lesson.find(id=key) is None for key in candidates):
                raise ValueError('A selected fragment falls outside the native lesson')
            for key in list(history.get(name, {})):
                if key not in catalog[page] and lesson.find(id=key):
                    del history[name][key]
                    history_changed = True
        reading_bodies = {key for key, (section, _) in candidates.items() if section.layout == 'reading-body'}
        reading_prefixes = {key for key, (section, _) in candidates.items() if section.layout == 'reading-prefix'}
        structured = {key for key, (section, _) in candidates.items() if section.layout == 'reading-structured'}
        headings = {key for key, (section, _) in candidates.items() if section.layout == 'reading-heading'}
        disclosures = {key for key, (section, _) in candidates.items() if section.layout == 'reading-disclosure'}
        group_headings = {key for key, (section, _) in candidates.items() if section.layout == 'group-heading'}
        task_headings = {key for key, (section, _) in candidates.items() if section.layout == 'task-heading'}
        blocks = {key: section.layout for key, (section, _) in candidates.items() if section.layout.startswith('block-') or section.layout == 'lesson-lead'}
        bridges = {key: fragments.pop(key) for key in blocks
                   if blocks[key] == 'block-video-bridge'}
        baseline, bridge_proof = project(baseline, bridges, output, block_layouts=blocks)
        group_fragments = {key: fragments.pop(key) for key in group_headings}
        baseline, group_proof = project(baseline, group_fragments, output, group_headings=group_headings)
        after, proof = project(baseline, fragments, output, reading_bodies=reading_bodies,
                               reading_prefixes=reading_prefixes, reading_structured=structured,
                               reading_headings=headings, reading_disclosures=disclosures,
                               task_headings=task_headings, block_layouts=blocks,
                               solution_guides={key for key, (section, _) in candidates.items()
                                                if section.layout == 'solution-guide'})
        proof.update(bridge_proof)
        proof.update(group_proof)
        proof.update(foundation_proof)
        allowed_practice_solutions = {'r3_g02': 'lg12', 'r3_g03': 'lg08'}
        if preserve and native_view == 'phieu-luyen' and page.parent.name in allowed_practice_solutions:
            # A practice-content edit keeps the verified outside bytes rather
            # than requiring the *selected* practice copy to stay identical.
            def unscoped_practice(value):
                spans = Locations(value, ['phieu-luyen', allowed_practice_solutions[page.parent.name]]).spans.values()
                for start, end in sorted(spans, reverse=True):
                    value = value[:start] + '[selected region]' + value[end:]
                reader = BeautifulSoup(value, 'html.parser').select_one('.reader-content')
                outside = [entry for entry in json.loads(reader['data-zo-contents'])
                           if entry.get('view') != 'luyen-tap']
                value = replace_reader_attribute(value, reader, 'data-zo-contents',
                                                 json.dumps(outside, ensure_ascii=False, separators=(',', ':')))
                return re.sub(r'(<script\b[^>]*\bsrc=")[^"]*/app(?:\.[0-9a-f]{16})?\.js(")',
                              r'\g<1>scoped-reader-app.js\g<2>', value)
            original = before.decode('utf-8')
            if unscoped_practice(original) != unscoped_practice(after):
                raise ValueError('Edit changed HTML outside selected practice, its outline and its directly related answer')
            old_view, new_view = (BeautifulSoup(value, 'html.parser').find(id=native_view)
                                  for value in (original, after))
            old_ids = {tag['id'] for tag in old_view.select('[id]')}
            new_ids = {tag['id'] for tag in new_view.select('[id]')}
            if not old_ids <= new_ids:
                raise ValueError('Practice removed existing anchors: ' + ', '.join(sorted(old_ids - new_ids)))
        elif preserve:
            old_view, new_view = (BeautifulSoup(value, 'html.parser').find(id=native_view)
                                  for value in (before.decode('utf-8'), after))
            if (' '.join(old_view.stripped_strings).split() != ' '.join(new_view.stripped_strings).split()
                    or {tag['id'] for tag in old_view.select('[id]')} != {tag['id'] for tag in new_view.select('[id]')}):
                raise ValueError('Preserving an external HTML baseline requires unchanged view content and anchors: ' + name)
        elif native_view is None:
            after = project_solution_prompts(after, affected=candidates.keys())
        page_layouts = {section.layout for section, _ in candidates.values()}
        if 'data-zo-remediation-chooser=' in after:
            remediation = BeautifulSoup(after, 'html.parser').find(id='sua-loi')
            if remediation is not None and (native_view == 'sua-loi' or
                                            remediation.find(id=list(candidates)) is not None):
                page_layouts.add('remediation-hierarchy')
                if remediation.find(id=list(task_headings)) is not None:
                    from zo_course_review_disclosures import remediation_outline
                    outline, _ = remediation_outline(BeautifulSoup(after, 'html.parser'))
                    if outline:
                        after = replace_view_outline(after, outline)
        if any(layout in SECTION_ASSETS for layout in page_layouts):
            asset_checks[output] = (after, page_layouts)
        if sync_graphs and page in selected_pages:
            after, count = sync_lesson_graphs(after, output, c.ROOT/owners[page], changes, protected)
            result.setdefault('synced_graphs', {})[name] = count
        from zo_course_reading_regions import project_activity_titles
        from zo_course_answer_actions import solution_titles
        after, _ = project_activity_titles(after)
        encoded = solution_titles(after).encode('utf-8')
        changes[output] = before, encoded
        record['outputs'][name] = digest(encoded)
        retired_bindings = history.get(name, {}).keys() - catalog[page].keys()
        if retired_bindings and structured:
            owned_ids = {node['id'] for key in structured
                         for node in BeautifulSoup(fragments[key], 'html.parser').select('[id]')}
            for retired in retired_bindings & owned_ids:
                # A former fragment is now owned by the selected enclosing region.
                del history[name][retired]
                history_changed = True
        for key, (section, signature) in candidates.items():
            entry = section_evidence(section, signature, proof[key]['html'])
            history_changed |= history.setdefault(name, {}).get(key) != entry
            history[name][key] = entry
        result['built'][name] = proof
        protected.add(output)
    def encoded_json(data, before):
        value = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
        return (value.replace('\n','\r\n') if b'\r\n' in before else value).encode()
    if recovered_assets:
        result['recovered_canonical_assets'] = [path.relative_to(c.OUT).as_posix()
                                                for path in recovered_assets]
    needs_write = bool(recovered_assets) or history_changed or any(before != after for before, after in changes.values())
    if needs_write:
        for page, candidates in pending.items():
            latest = page_sections(page)
            if any(latest.get(key) != section or section.signature() != signature
                   for key, (section, signature) in candidates.items()):
                raise ValueError('QMD changed during section build: ' + page.as_posix())
        next_record = encoded_json(record, current_bytes)
        changes[current] = current_bytes, next_record
        protected.add(current)
        protected.update(p for p in (c.ROOT/'scripts/zo_course_site_sections.py',
                         c.ROOT/'scripts/zo_course_site.py', c.DESIGN/'build.py',
                         c.ROOT/'scripts/zo_course_solution_prompts.py',
                         c.DESIGN/'overview_content.py', c.DESIGN/'README.md') if p.is_file())
        entries = {entry['path']: entry for entry in manifest['files']}
        for path in sorted(protected):
            name = path.relative_to(c.ROOT).as_posix()
            data = changes[path][1] if path in changes else path.read_bytes()
            entries[name] = dict(path=name, sha256=digest(data))
        manifest['files'] = [entries[name] for name in sorted(entries, key=Path)]
        manifest.update(status='pending_owner_review', owner_acceptance=False,
                        updated_at=datetime.now(timezone.utc).isoformat())
        changes[manifest_path] = manifest_bytes, encoded_json(manifest, manifest_bytes)
    if asset_checks or needs_write:
        with build_lock(c.ROOT/'.quarto/course-site-sections.lock'):
            for path, content in recovered_assets.items():
                if path.read_bytes() != content or content != c.shared_interface_asset(path.name):
                    raise ValueError(f'Canonical asset changed before recovery: {path}')
            if asset_checks:
                result['checked_assets'] = {
                    output.relative_to(c.OUT).as_posix():
                        validate_section_asset_bindings(html, output, layouts, changes)
                    for output, (html, layouts) in asset_checks.items()
                }
            if needs_write:
                publish_changes(changes)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result


def section_evidence(section, signature, html_digest):
    return {'input': signature, 'html': html_digest,
            'source': section.owner.relative_to(c.ROOT).as_posix(),
            'includes': {p.relative_to(c.ROOT).as_posix(): digest(p.read_bytes()) for p in section.includes}}


def separate_full_text_overview_anchors(fragments):
    # The live overview moves into Toan van as one node. Keep its canonical
    # anchors; give only the hidden fallback's shared IDs their own namespace.
    if not {'tong-quan', 'bat-dau'} <= fragments.keys():
        return ()
    tab = BeautifulSoup(fragments['tong-quan'], 'html.parser')
    fallback = BeautifulSoup(fragments['bat-dau'], 'html.parser')
    if not tab.select_one('[data-zo-full-text-overview="true"]'):
        return ()
    tab_ids = Counter(node['id'] for node in tab.select('[id]'))
    fallback_ids = Counter(node['id'] for node in fallback.select('[id]'))
    shared = tab_ids.keys() & fallback_ids.keys()
    if not shared:
        return ()
    if any(tab_ids[anchor] != 1 or fallback_ids[anchor] != 1 for anchor in shared):
        raise ValueError('Overview fragment contains duplicate anchors')
    mapping = {anchor: 'toan-van-du-phong-' + anchor for anchor in shared}
    for node in fallback.find_all():
        if node.get('id') in mapping:
            node['id'] = mapping[node['id']]
        for attr in ('aria-controls', 'aria-describedby', 'aria-labelledby', 'headers', 'for'):
            value = node.get(attr)
            if value:
                tokens = value if isinstance(value, list) else value.split()
                node[attr] = ' '.join(mapping.get(token, token) for token in tokens)
        for attr in ('href', 'xlink:href'):
            ref = node.get(attr, '')
            if ref.startswith('#') and unquote(ref[1:]) in mapping:
                node[attr] = '#' + mapping[unquote(ref[1:])]
        for attr in ('style', 'clip-path', 'fill', 'stroke', 'filter', 'mask',
                     'marker-start', 'marker-mid', 'marker-end'):
            value = node.get(attr)
            if value and 'url(#' in value:
                node[attr] = re.sub(r'url\(#([^)]*)\)', lambda match:
                                    'url(#' + mapping.get(match[1], match[1]) + ')', value)
    fragments['bat-dau'] = fallback.decode_contents()
    return tuple((anchor, 'bat-dau', 'tong-quan') for anchor in sorted(shared))


def full_projection(text, sections, output):
    # A full native render has all page bodies available before the first write.
    # Local links between them are verified on disk after the projection.
    if not _BATCH_TARGETS.get() and set(c.FRESH) == set(c.PAGES):
        with batch_targets({c.PAGES[k]: body for k, body in c.FRESH.items()}):
            return _project_complete_page(text, sections, output)
    return _project_complete_page(text, sections, output)


def _project_complete_page(text, sections, output):
    from zo_course_solution_prompts import project_solution_prompts
    marker = sections.get('huong-dan-tai-pdf')
    if (marker and c.pdf_downloads_paused()
            and re.fullmatch(r'<!--[^<>]*-->', marker.markdown.strip())
            and not BeautifulSoup(text, 'html.parser').find(id=marker.target)):
        # The paused-download view intentionally removes this empty layout marker.
        # It has no learner content or live HTML span to project or attest.
        sections = {key: section for key, section in sections.items() if key != marker.target}
    native_foundation = {key for key, section in sections.items() if section.layout == 'foundation-solutions'}
    jobs = {k: v for k, v in sections.items() if k not in native_foundation}
    if len(jobs) > 4 and _BATCH_TARGETS.get():
        from concurrent.futures import ThreadPoolExecutor
        # Independent Pandoc calls use private directories. Preserve declaration order.
        # Graphics adapters temporarily modify Python import paths. Run those
        # and the video renderer on the main thread, outside the worker pool.
        serial = {'block-variation-labels', 'block-variation-data', 'reading-structured', 'video-card'}
        safe = {k: v for k, v in jobs.items() if v.layout not in serial}
        with ThreadPoolExecutor(max_workers=4) as pool:
            converted = dict(zip(safe, pool.map(render, safe.values())))
        fragments = {k: converted[k] if k in converted else render(v) for k, v in jobs.items()}
    else:
        fragments = {k: render(v) for k, v in jobs.items()}
    reading_bodies = {key for key, section in sections.items() if section.layout == 'reading-body'}
    reading_prefixes = {key for key, section in sections.items() if section.layout == 'reading-prefix'}
    structured = {key for key, section in sections.items() if section.layout == 'reading-structured'}
    headings = {key for key, section in sections.items() if section.layout == 'reading-heading'}
    disclosures = {key for key, section in sections.items() if section.layout == 'reading-disclosure'}
    group_headings = {key for key, section in sections.items() if section.layout == 'group-heading'}
    task_headings = {key for key, section in sections.items() if section.layout == 'task-heading'}
    blocks = {key: section.layout for key, section in sections.items() if section.layout.startswith('block-') or section.layout == 'lesson-lead'}
    # A reading prefix can contain separately declared blocks after its prose.
    # Project those prefixes first so the main pass sees disjoint regions.
    prefixes = {key: fragments.pop(key) for key in reading_prefixes}
    prefix_proof = {}
    prefix_levels = {}
    nested_owners = set()
    prefix_doc = BeautifulSoup(text, 'html.parser')
    for key in prefixes:
        targets = prefix_doc.find_all(id=key)
        if len(targets) != 1:
            raise ValueError('Expected one reading prefix target: ' + key)
        ancestors = [parent['id'] for parent in targets[0].parents if parent.get('id') in prefixes]
        nested_owners.update(ancestors)
        depth = len(ancestors)
        prefix_levels.setdefault(depth, {})[key] = prefixes[key]
    # Parent prefixes preserve trailing child sections; project each nesting
    # level separately so the strict span locator never sees overlapping IDs.
    for depth in sorted(prefix_levels):
        group = prefix_levels[depth]
        text, proof = project(text, group, output, reading_prefixes=set(group))
        prefix_proof.update(proof)
    # Small prose excerpts may share a parent with independently bound blocks.
    excerpts = {key: fragments.pop(key) for key in blocks if blocks[key] == 'block-prose-excerpts'}
    excerpt_doc = BeautifulSoup(text, 'html.parser')
    excerpt_levels = {}
    for key, fragment in excerpts.items():
        target = excerpt_doc.find(id=key)
        ancestors = [parent['id'] for parent in target.parents if parent.get('id') in excerpts] if target else []
        nested_owners.update(ancestors)
        excerpt_levels.setdefault(len(ancestors), {})[key] = fragment
    excerpt_proof = {}
    for depth in sorted(excerpt_levels):
        text, proof = project(text, excerpt_levels[depth], output, block_layouts=blocks)
        excerpt_proof.update(proof)
    # Reposition the paragraph before projecting the video cards inside its example.
    bridges = {key: fragments.pop(key) for key in blocks
               if blocks[key] == 'block-video-bridge'}
    text, bridge_proof = project(text, bridges, output, block_layouts=blocks)
    # Group title ownership is resolved before projecting its child tasks.
    group_fragments = {key: fragments.pop(key) for key in group_headings}
    text, group_proof = project(text, group_fragments, output, group_headings=group_headings)
    # Establish the enclosing structured region before projecting its included fragments.
    structured_fragments = {key: fragments.pop(key) for key in structured}
    text, structured_proof = project(text, structured_fragments, output, reading_structured=structured)
    foundation_prefixes = {
        card['id']: fragments.pop(card['id'])
        for card in BeautifulSoup(text, 'html.parser').select('#on-nen details.r1-foundation-unit[id]')
        if blocks.get(card['id']) == 'block-prefix'
    }
    text, foundation_proof = project(text, foundation_prefixes, output, block_layouts=blocks)
    # A separately editable learning map can be nested in the full-text opening.
    # Project that child first; all per-pass target checks remain in force.
    map_proof = {}
    if {'bat-dau', 'ban-do-hoc'} <= reading_bodies:
        maps = BeautifulSoup(text, 'html.parser').find_all(id='ban-do-hoc')
        if len(maps) == 1 and maps[0].find_parent(id='bat-dau') is not None:
            text, map_proof = project(
                text, {'ban-do-hoc': fragments.pop('ban-do-hoc')}, output,
                reading_bodies={'ban-do-hoc'})
    overview_moves = separate_full_text_overview_anchors(fragments)
    # A caption may share a parent with a separately managed activity prefix.
    figure_captions = {key: fragments.pop(key) for key, layout in blocks.items()
                       if layout == 'block-figure-caption'}
    text, _ = project(text, figure_captions, output, block_layouts=blocks)
    # Several current source-owned blocks have separately bound child tasks,
    # guidance or variation tables. Apply parent fragments before child fragments
    # while keeping the strict non-overlapping span check within each pass.
    main_doc = BeautifulSoup(text, 'html.parser')
    levels = {}
    for key in fragments:
        target = main_doc.find(id=key)
        if target is None and blocks.get(key) == 'block-variation-data':
            target = main_doc.find('figure', attrs={'data-bbt': key})
        ancestors = ([parent['id'] for parent in target.parents if parent.get('id') in fragments]
                     if target is not None else [])
        nested_owners.update(ancestors)
        depth = len(ancestors)
        levels.setdefault(depth, {})[key] = fragments[key]
    for _, origin, destination in overview_moves:
        if not any({origin, destination} <= group.keys() for group in levels.values()):
            raise ValueError('Overview anchor migration crosses nested projection levels')
    result, proof = text, {}
    guide_keys = {key for key, section in sections.items() if section.layout == 'solution-guide'}
    for depth in sorted(levels):
        group = levels[depth]
        result, part = project(result, group, output, reading_bodies=reading_bodies,
                               reading_headings=headings, reading_disclosures=disclosures,
                               task_headings=task_headings, block_layouts=blocks,
                               anchor_moves=[move for move in overview_moves if move[1] in group],
                               solution_guides=guide_keys & group.keys())
        proof.update(part)
    proof.update(prefix_proof)
    proof.update(excerpt_proof)
    proof.update(bridge_proof)
    proof.update(group_proof)
    proof.update(structured_proof)
    proof.update(foundation_proof)
    proof.update(map_proof)
    for key, (start, end) in Locations(result, native_foundation).spans.items():
        proof[key] = {'html': digest(result[start:end].encode())}
    from zo_course_reading_regions import project_activity_titles
    from zo_course_answer_actions import solution_titles
    result, _ = project_activity_titles(project_solution_prompts(result))
    result = solution_titles(result)
    for key, (start, end) in Locations(result, figure_captions).spans.items():
        proof[key] = {'html': digest(result[start:end].encode())}
    for key in nested_owners:
        start, end = Locations(result, [key]).spans[key]
        proof[key]['html'] = digest(result[start:end].encode())
    return result, {key: section_evidence(section, section.signature(), proof[key]['html'])
                    for key, section in sections.items()}
