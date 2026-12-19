"""Keep course figures descriptive and unnumbered in the reader."""

import json
import re


# Existing editions use these numbers as both captions and prose references.
LEGACY_LABELS = {
    'r1_g02': (
        ('Dựa vào Hình 01', 'Dựa vào đồ thị bên dưới'),
        ('Hình 01 — Đồ thị', 'Đồ thị'),
        ('Hình 02 chỉ biểu diễn', 'Hình bên dưới chỉ biểu diễn'),
        ('Hình 02 — Đồ thị', 'Đồ thị'),
    ),
    'r1_g05': tuple((f'Hình {number} — ', '') for number in ('03', '04', '05')),
    'r5_g07': (
        ('Hình 5. Dữ kiện', 'Dữ kiện'),
        ('Hình 6 thuộc họ', 'Đồ thị bên dưới là của hàm thuộc họ'),
        ('Hình 7 thuộc họ', 'Đồ thị bên dưới là của hàm thuộc họ'),
        ('Hình 6, cuộn', 'Đồ thị hàm mũ, cuộn'),
        ('Hình 7, cuộn', 'Đồ thị hàm lôgarit, cuộn'),
        ('Hình 6. Hai điểm', 'Hai điểm'),
        ('Hình 7. Hai điểm', 'Hai điểm'),
        ('Hình 8 thuộc họ', 'Đồ thị bên dưới là của hàm thuộc họ'),
        ('Hình 8. Dữ kiện', 'Dữ kiện'),
        ('Hình 9 thuộc họ', 'Đồ thị hàm mũ là của hàm thuộc họ'),
        ('Hình 10 thuộc họ', 'Đồ thị hàm lôgarit là của hàm thuộc họ'),
        ('Với Hình 9,', 'Với đồ thị hàm mũ,'),
        ('Với Hình 10,', 'Với đồ thị hàm lôgarit,'),
        ('Hình 9. Dữ kiện', 'Dữ kiện'),
        ('Hình 10. Dữ kiện', 'Dữ kiện'),
    ),
    'r8_g01': (('vùng tứ giác của Hình 03', 'vùng tứ giác khả thi'),),
}

FIGURE_PREFIX = re.compile(
    r'(<figcaption\b[^>]*>\s*)(?:Hình|Figure)(?:\s|&nbsp;|&#160;)+'
    r'\d+(?:[.\-–]\d+)*\s*[:.\-–—]\s*', re.IGNORECASE,
)


def replace_legacy_labels(text, topic):
    for old, descriptive in LEGACY_LABELS.get(topic, ()):
        text = text.replace(old, descriptive)
    return text


def unnumber(html, topic):
    return FIGURE_PREFIX.sub(r'\1', replace_legacy_labels(html, topic))


def refresh(site, report):
    """Apply the same reader rule to existing HTML without rendering lessons."""
    from zo_course_site_sections import build_lock, digest, publish_changes

    root, context = site.ROOT, site.c
    report = (root / report).resolve()
    if not report.is_relative_to(root / '_audit'):
        raise ValueError('Figure label reports belong under _audit')
    manifest = root / context.HOME / '_quy_trinh/ban_dang_duyet.json'
    pages = {**context.PAGES, 'foundation': context.FOUNDATION}

    def updated_json(value, previous):
        text = json.dumps(value, ensure_ascii=False, indent=2) + '\n'
        return (text.replace('\n', '\r\n') if b'\r\n' in previous else text).encode('utf-8')

    with build_lock(root / '.quarto/course-site-sections.lock'):
        current_bytes = site.CURRENT.read_bytes()
        manifest_bytes = manifest.read_bytes()
        record = json.loads(current_bytes)
        protection = json.loads(manifest_bytes)
        entries = {entry['path']: entry for entry in protection['files']}
        changes = {}
        for topic, page in pages.items():
            target = context.OUT / page
            before = target.read_bytes()
            after = unnumber(before.decode('utf-8'), topic).encode('utf-8')
            if after == before:
                continue
            if digest(before) != record['outputs'].get(page.as_posix()):
                raise ValueError(f'Page differs from its current build record: {page}')
            record['outputs'][page.as_posix()] = digest(after)
            name = target.relative_to(root).as_posix()
            entries[name] = {'path': name, 'sha256': digest(after)}
            changes[target] = (before, after)
        if changes:
            checks = site.local_check(list(changes), {page: after for page, (_, after) in changes.items()})
            if checks['failures']:
                raise ValueError(f'Figure-label refresh has invalid links: {checks["failures"]}')
            current_after = updated_json(record, current_bytes)
            name = site.CURRENT.relative_to(root).as_posix()
            entries[name] = {'path': name, 'sha256': digest(current_after)}
            protection['files'] = [entries[path] for path in sorted(entries)]
            publish_changes({**changes, site.CURRENT: (current_bytes, current_after),
                             manifest: (manifest_bytes, updated_json(protection, manifest_bytes))})
    result = {'pages_checked': len(pages), 'updated': [p.relative_to(root).as_posix() for p in changes]}
    site.save(report, result)
    print(json.dumps(result, ensure_ascii=False))
