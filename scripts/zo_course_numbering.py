"""Package-wide visible type numbering, independent of pedagogical function.

Stable IDs own references; answers reuse their question number. Shared sources
remain neutral and receive package-local numbers only in the projection.
"""
from collections import defaultdict
from pathlib import Path
import re

MODE = 'package-type-v1'
REFERENCE_FUNCTIONS={
    'Luyện tập':{'function.practice','function.confirmation','function.integration','function.transfer'},
    'Kiểm tra':{'function.test'},'Ôn lại':{'function.review'},
    'Sửa lỗi':{'function.remediation'},'Khởi động':{'function.warmup'},
    'Chuyển giao':{'function.transfer'},'Phối hợp':{'function.integration'},
    'Ôn nền':{'function.foundation_confirmation'},
}


def reference_checks(text,data):
    checks={}
    for i,m in enumerate(re.finditer(r'[Nn]hiệm vụ\s+(\d+)\s+của\s+('+'|'.join(REFERENCE_FUNCTIONS)+')',text),1):
        allowed={u['number'] for u in data['units'] if u['function'] in REFERENCE_FUNCTIONS[m[2]]}
        checks[f'contextual reference {i}: {m[0]}']=int(m[1]) in allowed
    return checks


def source_reference_checks(path, data, root):
    from zo_course_editorial import COURSE, closure
    from zo_course_labels import ROOT, binding

    root = Path(root or ROOT).resolve()
    materials = root / COURSE / 'hoc_lieu'
    journal = materials / '_dung_chung/nhat_ki_hoc_tap.qmd'
    results = {}
    for source, text in closure(path, root).items():
        if source == journal:
            # This particular table illustrates two R1-G01 exercises in every host.
            # A package-local table with the same ID still uses its own numbering.
            blocks = list(re.finditer(r'(?ms)^::: \{#r1-table-t18(?=[\s}])[^\n]*\}\n.*?^:::[ \t]*$', text))
            if len(blocks) != 1:
                raise ValueError('Expected one worked example in the shared learning journal')
            block, = blocks
            owner = binding(materials / 'r1_g01/index.qmd')
            results.update({'R1-G01 journal '+k: v for k, v in reference_checks(block[0], owner).items()})
            text = text[:block.start()] + '\n' + text[block.end():]
        label = source.relative_to(root).as_posix()
        results.update({label+' '+k: v for k, v in reference_checks(text, data).items()})
    return results


def group(unit):
    return 'Gợi mở' if unit['function'] == 'function.guided_thinking' else 'Nhiệm vụ'


def anchor_position(text, ident):
    match = re.search(r'\{#'+re.escape(ident)+r'(?=[\s}])|\bid=["\']'+re.escape(ident)+r'["\']', text)
    if match is None:
        raise ValueError('Numbering owner missing: '+ident)
    return match.start()


def source_checks(text, data, *, path=None, root=None):
    if data.get('numbering_scope') != MODE:
        return {'package-wide visible type numbering required': False}
    from zo_course_labels import is_guided_lead

    checks = {}; groups = defaultdict(list)
    for unit in sorted(data['units'], key=lambda u: anchor_position(text, u['question'])):
        groups[group(unit)].append(unit)
    for name, units in groups.items():
        checks[name+' follows source order without reset'] = [u.get('number') for u in units] == list(range(1, len(units)+1))
        for u in units:
            prefix = name+f' {u["number"]:02d}'
            if is_guided_lead(u):continue
            checks[u['id']+' visible title agrees with package number'] = bool(re.match(r'^(?:\d+(?:\.\d+)*\.\s*)?'+re.escape(prefix)+r'(?:\s|$)', u['title']))
            if u.get('answer'):
                checks[u['id']+' answer reuses question number'] = prefix in u.get('answer_title', u['title'])
    positions = sorted(data.get('checkpoint_numbers', {}), key=lambda a: anchor_position(text, a))
    checks['all checkpoints numbered once'] = set(positions) == set(data['checkpoints'])
    checks['checkpoints follow package source order'] = [data['checkpoint_numbers'][a] for a in positions] == list(range(1,len(positions)+1))
    for a in positions:
        position = anchor_position(text, a)
        line = text[:position].splitlines()[-1]
        if line.lstrip().startswith(':::'):
            opening, *body = text[position:].splitlines()
            if '.zo-learning-checkpoint' in opening:
                label = next((part.strip() for part in body
                              if part.strip() and not part.lstrip().startswith('<!--')), '')
                match = re.fullmatch(r'\*\*\[([^\]]+)\]\{\.zo-activity-label\}\*\*', label)
                line = match[1] if match else ''
        checks[a+' source checkpoint title numbered'] = bool(re.search(r'Điểm dừng '+f'{data["checkpoint_numbers"][a]:02d}'+r'(?:\s|$)', line))
    targets={u[k]:(group(u),u['number']) for u in data['units'] for k in ['question','answer'] if u.get(k)}
    targets.update({a:('Điểm dừng',n) for a,n in data['checkpoint_numbers'].items()})
    for i,m in enumerate(re.finditer(r'\[([^\]\n]+)\]\(#([^\s)]+)\)',text),1):
        if m[2] not in targets:continue
        name,number=targets[m[2]]
        match=re.search(r'(?:Nhiệm vụ|nhiệm vụ|Gợi mở|Điểm dừng) (\d+)',m[1])
        if match:checks[f'reference {i}/{m[2]} follows stable target']=int(match[1])==number
    checks.update(source_reference_checks(path,data,root) if path is not None else reference_checks(text,data))
    return checks


def routing_self_check_header(reader, binding):
    """Identify the fourth column of the single table owned by this binding."""
    from zo_course_remediation import CONTRACT, LAYOUTS
    if binding.get('contract') != CONTRACT or not binding.get('table'):
        return None
    frames = reader.find_all(id=binding['table'])
    if len(frames) != 1 or frames[0].get('data-zo-remediation') != CONTRACT:
        return None
    frame = frames[0]
    layout = binding.get('layout', 'combined-question-remedy-v1')
    if frame.get('data-zo-remediation-layout', 'combined-question-remedy-v1') != layout:
        return None
    tables = frame.find_all('table')
    if len(tables) != 1:
        return None
    rows = tables[0].select(':scope > thead > tr')
    if len(rows) != 1:
        return None
    cells = rows[0].find_all(recursive=False)
    headings = [cell.get_text(' ', strip=True) for cell in cells]
    if headings != LAYOUTS.get(layout) or any(cell.name != 'th' for cell in cells):
        return None
    return cells[3]


def retired_self_check_absent(reader, data):
    """Check learner-visible labels and references, including ordinary prose."""
    allowed = routing_self_check_header(reader, data.get('remediation', {}))
    # A reference can be embedded in prose. An ordinary quantity in an
    # instruction ("tự kiểm tra 12 kết quả") is not an activity number.
    numbered = re.compile(
        r'\btự kiểm tra (?:0[0-9]+\b|[0-9]+\b(?=\s*(?:$|[^\w\s]|của\b|ở\b|trong\b)))', re.I)
    named_reference = re.compile(r'(?<=\w) Tự kiểm tra [0-9]+\b')
    first_word = re.compile(r'\btự\b', re.I)
    prefix = re.compile(r'^Tự kiểm tra(?:\s|$)')
    labels = reader.select('h1,h2,h3,h4,h5,h6,summary,[data-reading-label],.r1-task-label')
    if any(node is not allowed and prefix.match(node.get_text(' ', strip=True)) for node in labels):
        return False
    formatting = {'b', 'em', 'i', 'mark', 'small', 'span', 'strong', 'u'}
    for text in reader.strings:
        if not first_word.search(text):
            continue
        node = text.parent
        while node is not reader and node.name in formatting:
            node = node.parent
        if node is allowed:
            continue
        label = ' '.join(node.get_text(' ', strip=True).split())
        if label.casefold() == 'tự kiểm tra' or numbered.search(label) or named_reference.search(label):
            return False
    return True


def html_checks(doc, data):
    reader=doc.select_one('.reader-content'); checks={}; groups=defaultdict(list)
    for u in data['units']:
        node=reader.find(id=u['question'])
        if node is not None: groups[group(u)].append((node,u))
    order={id(n):i for i,n in enumerate(reader.find_all(True))}
    for name, pairs in groups.items():
        pairs.sort(key=lambda p:order[id(p[0])])
        checks[name+' HTML order and package numbers']=[u['number'] for _,u in pairs]==list(range(1,len(pairs)+1))
    for a,n in data['checkpoint_numbers'].items():
        node=reader.find(id=a); title=node.select_one('.zo-activity-label,h2,h3,h4,h5,h6') if node else None
        checks[a+' HTML checkpoint number']=bool(title and re.search(r'Điểm dừng '+f'{n:02d}'+r'(?:\s|$)',title.get_text(' ',strip=True)))
    checks['retired self-check name absent outside approved routing column']=retired_self_check_absent(reader,data)
    examples=data.get('editorial_examples') or [u for u in data.get('knowledge_units',[]) if u['type']=='type.example'] or data.get('examples',[])
    for number,example in enumerate(examples,1):
        if not isinstance(example,dict):continue
        node=reader.find(id=example['anchor'])
        match=re.search(r'Ví dụ\s+(\d+)',node.get_text(' ',strip=True)) if node else None
        checks[example['anchor']+' example package number']=bool(match and int(match[1])==number)
    targets={u[k]:u['number'] for u in data['units'] for k in ['question','answer'] if u.get(k)}
    targets.update(data['checkpoint_numbers'])
    for i,link in enumerate(reader.select('a[href^="#"]'),1):
        target=link['href'][1:]
        match=re.search(r'(?:[Nn]hiệm vụ|Gợi mở|Điểm dừng) (\d+)',link.get_text(' ',strip=True))
        if target in targets and match:checks[f'HTML reference {i}/{target} follows stable target']=int(match[1])==targets[target]
    accessible='\n'.join(str(n.get(a,'')) for n in reader.find_all(True) for a in ['aria-label','title'])
    checks.update({'accessible '+k:v for k,v in reference_checks(accessible,data).items()})
    return checks


def restore_g01_for_comparison(source, plan, qmd):
    """Reuse the bounded block inverse; the accepted receipt stays immutable."""
    from zo_course_editorial import restore_g01_for_comparison as restore, RULE
    import copy
    change=plan.get('numbering_transition')
    if not change:return source
    if change.get('id')!='NUMBERING-20261018':raise ValueError('Unknown numbering transition')
    # source_qmd_sha256 already binds the complete current QMD.  Older
    # transitions also copied that same QMD into `sources`; retaining its
    # historical digest there would reject every later, separately reviewed
    # bounded transition before its own inverse can run.  Keep independent
    # includes protected, and let the complete current-source binding guard
    # the QMD exactly once.
    qmd_path=Path(qmd).resolve()
    sources={path:digest for path,digest in change.get('sources',{}).items()
             if (Path(__file__).resolve().parents[1]/path).resolve()!=qmd_path}
    proxy=copy.deepcopy(plan);proxy['editorial_transition']=dict(change,id=RULE,sources=sources)
    return restore(source,proxy,qmd)
