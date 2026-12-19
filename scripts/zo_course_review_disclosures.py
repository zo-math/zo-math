"""Project explicitly declared review rounds into native, exclusive disclosures."""
import json
from pathlib import Path
import os

ASSETS=Path(__file__).resolve().parent/'assets'

def project(root,document):
    from zo_web_2027_g02 import inv
    before=inv(root)
    originals=list(root.select("details"))
    rounds=root.select('#on-lai > section[data-zo-review-disclosure="closed"]')
    if not rounds:return False
    for section in rounds:
        heading=section.find(['h3','h4'],recursive=False)
        if heading is None:raise ValueError('Review round lacks its source heading')
        panel=document.new_tag('details',attrs={'name':'r01-review-rounds','class':'zo-learning-guidance r01-review-round'})
        summary=document.new_tag('summary')
        summary.append(heading.extract());panel.append(summary)
        for child in list(section.contents):panel.append(child.extract())
        section.append(panel)
    after=inv(root)
    assert all(before[k]==after[k] for k in before if k!="disclosures"), "Review disclosure changed content, formula, link or ID"
    assert all(node in root.descendants for node in originals), "Existing disclosure lost"
    return True

def install(document,page,runtime):
    if not document.select('details.r01-review-round'):return
    for filename,kind in [('revision-review-rounds.js','script'),('revision-review-rounds.css','style')]:
        dest=Path(runtime)/filename;dest.write_bytes((ASSETS/filename).read_bytes())
        url=os.path.relpath(dest,Path(page).parent).replace('\\','/')
        node=document.new_tag('script',src=url) if kind=='script' else document.new_tag('link',rel='stylesheet',href=url)
        (document.body if kind=='script' else document.head).append(node)


def remediation_outline(root):
    scope = root.find(id='sua-loi')
    if scope is None:
        return None, []
    chooser = scope.select_one(':scope > section[data-zo-remediation-chooser]')
    nested = chooser is not None and chooser.select_one(':scope > section[data-zo-review-disclosure="closed"]') is not None
    parent = chooser if nested else scope
    groups = parent.select(':scope > section[data-zo-review-disclosure="closed"]')
    if not groups:
        return None, []
    entries = []
    for section in parent.select(':scope > section[id]'):
        heading = section.find('h4' if nested else 'h3')
        if heading is None:
            raise ValueError('Remediation section lacks its source heading: ' + section['id'])
        entry = {'target': section['id'], 'label': heading.get_text(' ', strip=True)}
        entries.append(entry)
        if section not in groups:
            continue
        children = section.select('[data-zo-type="task"][id]')
        entry['children'] = [
            {'target': task['id'], 'label': (
                task.select_one('.zo-activity-label') or task.find(['h4', 'h5'])
                or (task.select_one(':scope > p:first-child > strong')
                    if root.get('data-r1-code') in {'R5-G01', 'R5-G02', 'R5-G03', 'R5-G04', 'R5-G05', 'R5-G06', 'R5-G07', 'R5-G08', 'R5-G09', 'R6-G01', 'R6-G02', 'R6-G03'} else None)
            ).get_text(' ', strip=True)}
            for task in children
        ]
    if nested:
        entries = [{'target': chooser['id'], 'label': chooser.find('h3').get_text(' ', strip=True),
                    'children': entries}]
    return {'view': 'sua-loi', 'items': entries}, groups


def project_remediation(root, document):
    outline, groups = remediation_outline(root)
    if outline is None:
        return
    for section in groups:
        wrap_group(section, section.find(['h3', 'h4']), document, 'r01-remediation-groups')
    add_outline(root, outline['view'], outline['items'])


def wrap_group(section, heading, document, name):
    panel = document.new_tag('details', attrs={
        'class': 'zo-learning-guidance r01-review-round',
        'name': name,
    })
    summary = document.new_tag('summary')
    label = heading.find_previous_sibling(attrs={'data-reading-label': True})
    if label:
        label['hidden'] = ''
        summary.append(label.extract())
    summary.append(heading.extract())
    panel.append(summary)
    for child in list(section.contents):
        panel.append(child.extract())
    section.append(panel)


def add_outline(root, view, entries):
    contents = json.loads(root.get('data-zo-contents', '[]'))
    if not any(entry['view'] == view for entry in contents):
        contents.append({'view': view, 'items': entries})
        root['data-zo-contents'] = json.dumps(contents, ensure_ascii=False, separators=(',', ':'))


def project_solutions(root):
    groups = root.select('#loi-giai > section:is([data-zo-solution-group="true"], :has(h3[data-zo-solution-group="true"]))')
    if not groups:
        return

    entries = []
    for section in groups:
        heading = section.find('h3')
        if heading is None:
            raise ValueError('Solution group lacks its source heading: ' + section['id'])
        section['data-zo-solution-group'] = 'true'
        entry = {'target': section['id'], 'label': heading.get_text(' ', strip=True)}
        lookup_count = {
            ('R1-G02', 'loi-giai-on-nen'): 12,
            ('R1-G03', 'lg-on-nen'): 4,
            ('R1-G04', 'lg-on-nen'): 4,
        }.get((root.get('data-r1-code'), section['id']))
        answers = section.select('details.r1-solution[id]')
        if lookup_count is not None and answers:
            if len(answers) != lookup_count:
                raise ValueError(f'{root["data-r1-code"]} requires {lookup_count} foundation solutions')
            entry['children'] = [{'target': answer['id'],
                                  'label': answer.find('summary').get_text(' ', strip=True)} for answer in answers]
        elif lookup_count is not None:
            children = []
            for row in section.select('li'):
                anchor = row.find('a', href=True)
                if anchor is None:
                    raise ValueError('Foundation solution lookup lacks a link')
                target = anchor['href'].removeprefix('#')
                answer = root.find(id=target)
                label = row.get_text(' ', strip=True).partition(':')[0].strip()
                if not anchor['href'].startswith('#') or not answer or not answer.find_parent(id='on-nen') or not label:
                    raise ValueError('Foundation solution lookup has an invalid target or label: ' + target)
                children.append({'target': target, 'label': label})
            if len(children) != lookup_count or len({item['target'] for item in children}) != lookup_count:
                raise ValueError(f'{root["data-r1-code"]} requires {lookup_count} distinct foundation solution lookups')
            entry['children'] = children
        entries.append(entry)
        label = heading.find_previous_sibling(attrs={'data-reading-label': True})
        section.insert(0, heading.extract())
        if label:
            label['hidden'] = ''
            section.insert(0, label.extract())
    add_outline(root, 'loi-giai', entries)
