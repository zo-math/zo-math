"""Project source-owned bold italic spans onto verified course reader HTML."""
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

from zo_course_editorial import closure
from zo_course_site_sections import Section, build_lock, digest, publish_changes, render


DUAL_MARKUP = re.compile(r'(?<!\*)\*\*\*[^\n]+?\*\*\*(?!\*)|\*\*_[^\n]+?_\*\*')
EMPHASIS_TAG = re.compile(r'</?(?:strong|em)>')
BLOCKS = ('p', 'li', 'td', 'th')
DUAL = 'strong > em:only-child, em > strong:only-child'


def normalized(value):
    return ' '.join(value.split())


def paragraphs(source_texts, page):
    candidates = {}
    for source, content in source_texts.items():
        for line_number, line in enumerate(content.splitlines(), 1):
            if DUAL_MARKUP.search(line) and not line.lstrip().startswith(('#', '|', '<')):
                candidates[len(candidates)] = (source, line_number, line)
    markdown = '\n\n'.join(
        f'::: {{data-emphasis-index="{index}"}}\n\n{line.strip()}\n\n:::'
        for index, (_, _, line) in candidates.items()
    )
    document = BeautifulSoup(render(Section(page, 'inline-emphasis', 'markdown', markdown)), 'html.parser')
    for wrapper in document.select('[data-emphasis-index]'):
        source, line_number, _ = candidates[int(wrapper['data-emphasis-index'])]
        for block in wrapper.find_all(BLOCKS):
            if not block.find(BLOCKS) and block.select_one(DUAL):
                yield source, line_number, block


def block_key(block):
    return normalized(EMPHASIS_TAG.sub('', block.decode_contents()))


def dual_spans(block):
    return [normalized(element.get_text()) for element in block.select(DUAL)]


def add_plain_emphasis(html, spans):
    for span in spans:
        text = re.escape(span)
        existing = rf'<(strong|em)>({text})</\1>'
        if len(re.findall(existing, html)) == 1:
            html = re.sub(existing, r'<strong><em>\2</em></strong>', html, count=1)
            continue
        pieces = re.split(r'(<[^>]+>)', html)
        pattern = rf'(?<!\w){text}(?!\w)'
        counts = [len(re.findall(pattern, piece)) for piece in pieces[::2]]
        if sum(counts) != 1:
            return None
        index = counts.index(1) * 2
        pieces[index] = re.sub(pattern, lambda match: f'<strong><em>{match[0]}</em></strong>',
                               pieces[index], count=1)
        html = ''.join(pieces)
    return html


def projection(raw, target_blocks):
    live = BeautifulSoup(raw, 'html.parser')
    by_markup = defaultdict(list)
    blocks = []
    for block in live.select(':is(.reader-content, #tong-quan) :is(p, li, td, th)'):
        if not block.find(BLOCKS) and block.sourceline is not None:
            by_markup[block_key(block)].append(block)
            blocks.append((normalized(block.get_text()), block))
    present = set(dual_spans(live))
    offsets = [0, *(match.end() for match in re.finditer('\n', raw))]
    edits = {}
    missing = []
    verified = 0
    for source, line, incoming in target_blocks:
        spans = dual_spans(incoming)
        targets = by_markup.get(block_key(incoming), [])
        exact_markup = len(targets) == 1
        if not targets:
            paragraph = normalized(incoming.get_text())
            if len(paragraph) >= 40:
                targets = [block for text, block in blocks if paragraph in text]
        if len(targets) != 1:
            if (targets and all(dual_spans(old) == spans for old in targets)
                    or (not targets and all(span in present for span in spans))):
                verified += len(spans)
            else:
                missing.append(dict(source=str(source), line=line, spans=spans, matches=len(targets)))
            continue
        old = targets[0]
        verified += len(spans)
        if dual_spans(old) == spans:
            continue
        offset = offsets[old.sourceline - 1] + old.sourcepos
        start_tag = re.match(r'<[^>]+>', raw[offset:])
        if not start_tag:
            raise ValueError(f'Invalid HTML start at {source}:{line}')
        start = offset + start_tag.end()
        end = raw.index(f'</{old.name}>', start)
        existing = raw[start:end]
        # Align the writer's emphasis tags with the existing inner HTML bytes.
        # Text, MathML, links, IDs and all other tags must stay byte-for-byte.
        desired = incoming.decode_contents()
        old_copy = EMPHASIS_TAG.sub('', existing)
        desired_copy = EMPHASIS_TAG.sub('', desired)
        if exact_markup and old_copy == desired_copy:
            replacement = desired
        else:
            old_spans = dual_spans(old)
            replacement = add_plain_emphasis(existing, [span for span in spans if span not in old_spans])
        if replacement is None or EMPHASIS_TAG.sub('', replacement) != old_copy:
            missing.append(dict(source=str(source), line=line, spans=spans, matches=1))
            verified -= len(spans)
            continue
        previous = edits.setdefault((start, end), replacement)
        if previous != replacement:
            raise ValueError(f'Conflicting emphasis for {source}:{line}')
    for (start, end), replacement in sorted(edits.items(), reverse=True):
        raw = raw[:start] + replacement + raw[end:]
    return raw, dict(updated_blocks=len(edits), verified_spans=verified, unresolved=missing)


def build_emphasis(site, pages, report, *, plan=False):
    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Emphasis reports belong under _audit')
    current = site.CURRENT
    manifest = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'
    results = {}
    changes = {}
    source_inputs = {}
    with build_lock(root / '.quarto/course-site-sections.lock'):
        current_bytes = current.read_bytes()
        manifest_bytes = manifest.read_bytes()
        record = json.loads(current_bytes)
        protection = json.loads(manifest_bytes)
        entries = {entry['path']: entry for entry in protection['files']}
        for page in pages:
            full_path = root / page
            sources = {path: path.read_bytes() for path in closure(full_path, root)}
            sources[full_path] = full_path.read_bytes()
            source_inputs.update(sources)
            name = page.with_suffix('.html').as_posix()
            path = context.OUT / name
            before = path.read_bytes()
            if digest(before) != record['outputs'].get(name):
                raise ValueError(f'HTML differs from its recorded output: {name}')
            targets = paragraphs({path: data.decode('utf-8') for path, data in sources.items()}, full_path)
            after, result = projection(before.decode('utf-8'), targets)
            results[name] = result
            after = after.encode('utf-8')
            if after != before:
                changes[path] = (before, after)
                record['outputs'][name] = digest(after)
                relative = path.relative_to(root).as_posix()
                entries[relative] = dict(path=relative, sha256=digest(after))
        if changes and not plan:
            for path, expected in source_inputs.items():
                if path.read_bytes() != expected:
                    raise ValueError(f'Source changed during the emphasis build: {path}')
            record['inline_emphasis_projection'] = {
                name: {key: data[key] for key in ('updated_blocks', 'verified_spans')}
                for name, data in results.items()
            }
            next_record = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
            relative = current.relative_to(root).as_posix()
            entries[relative] = dict(path=relative, sha256=digest(next_record))
            protection['files'] = [entries[name] for name in sorted(entries, key=Path)]
            protection.update(status='pending_owner_review', owner_acceptance=False,
                              updated_at=datetime.now(timezone.utc).isoformat())
            changes[current] = (current_bytes, next_record)
            changes[manifest] = (manifest_bytes, (json.dumps(protection, ensure_ascii=False, indent=2)
                                                   + '\n').encode('utf-8'))
            publish_changes(changes)
    site.save(report, results)
    return results
