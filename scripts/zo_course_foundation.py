"""Shared foundation hyperlinks: validate real canonical targets, no content duplication."""
from pathlib import Path
from urllib.parse import urlsplit,unquote
import json,re


def project_central_answers(text, fragment, output, source, owner):
    """Move the package's numbered foundation answers as one scoped HTML update."""
    from bs4 import BeautifulSoup
    from zo_course_labels import answer_action_labels, binding
    from zo_course_site_sections import Locations, project

    labels = binding(source)
    if labels.get('foundation_answer_owner') != owner:
        raise ValueError(f'Invalid foundation solution group: {owner}')
    units = [unit for unit in labels['units'] if unit['function'] == 'function.foundation_confirmation']
    offsets = Locations(text, ['on-nen', owner]).spans
    foundation, group = [BeautifulSoup(text[start:end], 'html.parser') for start, end in
                         (offsets['on-nen'], offsets[owner])]
    matches = BeautifulSoup(fragment, 'html.parser').find_all(class_='zo-learning-solution', recursive=False)
    if not units or [answer['id'] for answer in matches] != [unit['answer'] for unit in units]:
        raise ValueError(f'{owner}: solutions must follow the canonical task bindings')
    region = group.select_one(':scope > .reading-region') or group
    title = region.find('h3', recursive=False)
    if title is None:
        raise ValueError(f'{owner}: missing group heading')
    title['data-zo-solution-prompts'] = 'true'
    contexts = {node['id']: node.extract() for node in group.select('.zo-solution-context[id]')}
    for child in list(title.next_siblings):
        child.extract()
    moves = []
    action = answer_action_labels()['forward']
    for unit, answer in zip(units, matches, strict=True):
        question = foundation.find(id=unit['question'])
        old = foundation.find(id=unit['answer'])
        if question is None:
            raise ValueError(f'Missing foundation question: {unit["question"]}')
        if not question.css.match('.zo-learning-task'):
            question['class'] = question.get('class', []) + ['zo-learning-task']
        for anchor in question.select('span[data-zo-type="task"]:not([id])'):
            for attribute in ('data-zo-type', 'data-zo-function', 'data-zo-task', 'data-zo-number'):
                anchor.attrs.pop(attribute, None)
        for paragraph in question.select(':scope > h4 + p:has(> span:only-child:empty)'):
            span = paragraph.span
            if not paragraph.attrs and not span.attrs and not paragraph.get_text(strip=True):
                paragraph.decompose()
        if old is not None:
            moves.extend((anchor, 'on-nen', owner)
                         for anchor in [old['id'], *(node['id'] for node in old.select('[id]'))])
            old.decompose()
        if not question.select_one('.answer-link a[href]'):
            row = foundation.new_tag('div', attrs={'class': 'answer-link'})
            link = foundation.new_tag('a', href='#' + unit['answer'])
            link.string = action
            row.append(link)
            question.append(row)
        summary_source = answer.find(class_='zo-learning-summary', recursive=False)
        if summary_source is None or summary_source.get_text(' ', strip=True) != unit['title']:
            raise ValueError(f'{unit["answer"]}: solution needs the canonical task title')
        summary = group.new_tag('summary', attrs={'class': 'zo-block-title zo-learning-summary'})
        summary.string = unit['title']
        summary_source.decompose()
        body = group.new_tag('div', attrs={'class': 'zo-block-body'})
        context = contexts.get('ngu-canh-' + unit['answer'])
        if context is not None:
            body.append(context)
        body.extend(list(answer.contents))
        answer.name = 'details'
        answer['class'] += ['solution', 'zo-block', 'zo-block-gray']
        answer['data-zo-type'] = 'solution'
        answer['data-zo-task'] = unit['id']
        answer['data-zo-function'] = unit['function']
        answer['data-zo-number'] = str(unit['number'])
        answer.extend([summary, body])
        region.append(answer)
    updated, proof = project(text, {'on-nen': str(foundation), owner: str(group)}, output, anchor_moves=moves)
    validate_local_answers(BeautifulSoup(updated, 'html.parser'), units, action, answer_owner=owner)
    return updated, proof[owner]

def validate_local_answers(reader, units, action, *, answer_owner=None):
    """Validate authored foundation tasks and their solution routes."""
    for unit in units:
        if unit['function'] != 'function.foundation_confirmation':
            continue
        question = reader.find(id=unit['question'])
        answer = reader.find(id=unit['answer'])
        card = question.find_parent('details', class_='r1-foundation-unit') if question else None
        summary = answer.find('summary', recursive=False) if answer else None
        if answer_owner:
            forward = question.select_one('.answer-link a[href]') if question else None
            back = answer.select_one('.answer-link a[href]') if answer else None
            if (card is None or answer is None or answer.name != 'details'
                    or answer.find_parent(id=answer_owner) is None or answer.has_attr('open')
                    or summary is None or summary.get_text(' ', strip=True) != unit['title']
                    or forward is None or forward['href'] != '#' + unit['answer']
                    or forward.get_text(' ', strip=True) != action
                    or back is None or back['href'] != '#' + unit['question']):
                raise ValueError(f'Ôn nền: {unit["question"]} must link to and from its centralized solution')
            continue
        if (card is None or answer is None or answer.name != 'details'
                or answer.find_parent('details', class_='r1-foundation-unit') is not card
                or answer.has_attr('open') or summary is None
                or summary.get_text(' ', strip=True) != action):
            raise ValueError(f'Ôn nền: {unit["answer"]} must be a closed local solution labeled {action!r}')

    for activity in reader.select('#on-nen .r1-foundation-confirmation[data-zo-owner]'):
        card = activity.find_parent('details', class_='r1-foundation-unit')
        trailing_note = activity.find_next_sibling(class_='r1-foundation-return')
        if (activity.name != 'div' or card is None or card.get('id') != activity['data-zo-owner']
                or trailing_note is None):
            raise ValueError(f'Ôn nền: {activity["id"]} must appear before the return note in its own card')


def source_checks(source,data):
 if data.get('foundation_mode')!='linked-shared':return {}
 from zo_course_labels import expand
 source=Path(source);checks={};links=data.get('foundation_links',[])
 checks['nonempty unique linked foundation units']=bool(links) and len({v['unit_id'] for v in links})==len(links)
 text=source.read_text(encoding='utf-8')
 for item in links:
  split=urlsplit(item['href']);target=(source.parent/unquote(split.path)).with_suffix('.qmd').resolve()
  checks[item['unit_id']+' existing package QMD']=target.is_file() and target.parent.parent==source.parent.parent
  expanded=expand(target) if target.is_file() else ''
  checks[item['unit_id']+' real shared unit owner']=bool(re.search(r'\{#'+re.escape(unquote(split.fragment))+r'(?=[\s}])|\bid=[\"\']'+re.escape(unquote(split.fragment))+r'[\"\']',expanded))
  checks[item['unit_id']+' linked in source']=item['href'].replace('.html','.qmd') in text
 return checks

def html_checks(root,data):
 from urllib.parse import urlsplit,unquote
 checks={};links=data.get('foundation_links',[]);owner=root.find(id='on-nen')
 checks['linked foundation mode explicit']=data.get('foundation_mode')=='linked-shared' and bool(links) and owner is not None
 if owner is None:return checks
 actual=[(unquote(urlsplit(a['href']).path),urlsplit(a['href']).fragment) for a in owner.select('a[href]')]
 for item in links:
  url=urlsplit(item['href']);checks[item['unit_id']+' visible canonical link']=actual.count((unquote(url.path),url.fragment))==1
 checks['no duplicate authored foundation tasks']=not owner.select('[data-zo-task],details.r1-foundation-unit')
 return checks
