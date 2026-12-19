"""Reuse the rendered task prompt beside its matching worked solution."""
from copy import deepcopy
import re
from urllib.parse import quote, unquote

from bs4 import BeautifulSoup


def task_for_answer(answer, tasks, document):
    task = tasks.get(answer.get('data-zo-task'))
    source_anchor = answer.get('data-zo-prompt-anchor')
    if source_anchor:
        section = document.find(id=source_anchor)
        link = answer.select_one('.answer-link a[href^="#"]')
        if (task is None or section is None or task not in section.parents
                or link is None or unquote(link['href'][1:]) != source_anchor):
            raise ValueError(f'Invalid solution prompt anchor: {answer["id"]}')
        return section
    if task is not None:
        return task
    # A legacy solution uses the return anchor in place of a task key.
    backlink = answer.select_one('.answer-link a[href^="#"]')
    if backlink:
        task = document.find(id=unquote(backlink['href'][1:]))
        if task and task.get('data-zo-type') == 'task':
            return task
        # A precise return point may be inside a numbered task. Use its owner
        # only if the task also links forward to this exact worked solution.
        if task is not None:
            owner = task.find_parent(attrs={'data-zo-type': 'task'})
            target = answer.get('id')
            if (owner is not None and tasks.get(owner.get('data-zo-task')) is owner
                    and target and any(unquote(link['href'][1:]) == target
                                       for link in owner.select('a[href^="#"]'))):
                return owner
    raise ValueError(f'Solution has no source task: {answer["id"]}')


def copy_prompt(task, answer_id, document, *, include_remediation_parts=False):
    region = (task.find(class_='reading-region', recursive=False)
              or task.find('section', recursive=False) or task)
    prompt = document.new_tag('details', attrs={'class': 'zo-solution-prompt'})
    heading = document.new_tag('summary', attrs={'class': 'zo-solution-prompt-label'})
    for state, label in (('show', 'Hiện đề bài'), ('hide', 'Ẩn đề bài')):
        label_span = document.new_tag('span', attrs={'class': f'zo-solution-prompt-{state}'})
        label_span.string = label
        heading.append(label_span)
    prompt.append(heading)
    body = document.new_tag('div', attrs={'class': 'zo-solution-prompt-body'})
    support = '.answer-link, .r1-solution, .zo-learning-hint, .zo-learning-video, [data-zo-type="checkpoint"], .zo-learning-checkpoint, [id^="tieu-chi-"], [data-zo-prompt-part="independent"]'
    for part in region.find_all(recursive=False):
        classes = part.get('class', [])
        question_part = (include_remediation_parts and part.name == 'details'
                         and part.find(id=re.compile(r'^nv2[789][a-h]$')) is not None)
        if (part.name in {'h2', 'h3', 'h4', 'h5', 'h6', 'summary'} or part.has_attr('data-reading-label')
                or part.css.match('.zo-activity-title')
                or (part.css.match(support) and not question_part)
                or (part.name == 'p' and part.find('a', recursive=False)
                    and part.find('a', recursive=False).get_text(' ', strip=True) == 'Xem lời giải'
                    and part.get_text(' ', strip=True).startswith('Xem lời giải'))
                or part.select_one(':scope > .zo-task-title')):
            continue
        copy = deepcopy(part)
        if question_part:
            copy['class'] = ['zo-solution-prompt-part']
            copy.attrs.pop('open', None)
            copy.attrs.pop('name', None)
        for node in copy.select(support + ', .zo-answer-action-row'):
            node.decompose()
        if question_part:
            # Before final formatting, this link can still be plain Markdown
            # output without its generated answer-action class.
            for link in copy.select('a[href^="#lg"]'):
                if link.get_text(' ', strip=True) != 'Xem lời giải':
                    continue
                block = link.parent
                if block.name == 'p' and block.get_text(' ', strip=True) == 'Xem lời giải':
                    block.decompose()
                else:
                    link.decompose()
        if 'r1-transfer-conditional' in classes:
            copy['class'] = [name for name in classes if name not in {'zo-block', 'zo-block-gray'}]
        body.append(copy)
    if not body.contents:
        raise ValueError(f'Source task has no prompt content: {task.get("id")}')
    prompt.append(body)

    # Namespace copied IDs and local ID references. The source task remains the
    # owner of canonical table identifiers and of links to its original anchors.
    ids = {node['id']: f'de-{answer_id}-{node["id"]}' for node in prompt.select('[id]')}
    for node in prompt.find_all():
        if node.has_attr('id'):
            node['id'] = ids[node['id']]
        node.attrs.pop('data-bbt', None)
        for attr in ('aria-controls', 'aria-describedby', 'aria-labelledby', 'headers', 'for'):
            if node.has_attr(attr):
                value = node[attr]
                tokens = value if isinstance(value, list) else value.split()
                node[attr] = ' '.join(ids.get(token, token) for token in tokens)
        for attr in ('href', 'xlink:href'):
            dest = node.get(attr, '')
            if dest.startswith('#') and (anchor := unquote(dest[1:])) in ids:
                node[attr] = '#' + quote(ids[anchor])
    return str(prompt)


def project_solution_prompts(text, affected=None):
    if 'data-zo-solution-prompts="true"' not in text:
        return text
    from zo_course_site_sections import Locations

    document = BeautifulSoup(text, 'html.parser')
    solutions = document.find(id='loi-giai')
    if solutions is None:
        raise ValueError('Solution prompt projection needs the declared solution view')
    if (solutions.get('data-zo-solution-prompts') == 'true'
            or solutions.find('h2', attrs={'data-zo-solution-prompts': 'true'})):
        containers = [solutions]
    else:
        containers = solutions.select(
            'section[data-zo-solution-prompts="true"], section:has(> h3[data-zo-solution-prompts="true"])')
        if not containers:
            raise ValueError('Solution prompt projection needs a marked solution group')
    # A follow-up disclosure belongs to its enclosing answer. Only an
    # independent answer receives a copy of its corresponding task.
    part_containers = [container for container in containers if
                       container.get('data-zo-solution-parts') == 'true' or
                       container.find('h3', attrs={'data-zo-solution-parts': 'true'}, recursive=False)]
    part_groups = {id(container) for container in part_containers}
    def opted_part(answer):
        return any(id(parent) in part_groups for parent in answer.parents)
    answers = list({answer['id']: answer for container in containers
                    for answer in container.select('details.r1-solution[id]')
                    if not answer.find_parent('details', class_='r1-solution') or opted_part(answer)}.values())
    tasks = {task['data-zo-task']: task for task in document.select('[data-zo-type="task"][data-zo-task]')}
    def touches_scope(node):
        return (affected is None or node.get('id') in affected
                or any(parent.get('id') in affected for parent in node.parents)
                or node.find(id=list(affected)) is not None)

    # The locator rejects overlapping targets in one set. Parent and
    # independent nested answer offsets are located separately; edits only
    # insert prompt bodies or replace their existing, non-overlapping contexts.
    top_ids = {answer['id'] for answer in answers if not answer.find_parent('details', class_='r1-solution')}
    nested_ids = {answer['id'] for answer in answers} - top_ids
    answer_offsets = dict(Locations(text, top_ids).spans)
    if nested_ids:
        answer_offsets.update(Locations(text, nested_ids).spans)
    context_ids = {node['id'] for node in solutions.select('div.zo-solution-context[id]')}
    context_offsets = Locations(text, context_ids).spans if context_ids else {}
    changes = []
    for answer in answers:
        include_remediation_parts = opted_part(answer)
        parent_answer = answer.find_parent('details', class_='r1-solution')
        if include_remediation_parts and parent_answer is not None:
            owner = task_for_answer(parent_answer, tasks, document)
            backlink = answer.select_one('.answer-link a[href^="#"]')
            anchor = document.find(id=unquote(backlink['href'][1:])) if backlink else None
            panel = anchor.find_parent('details') if anchor else None
            if panel is None or owner not in panel.parents or panel.get('data-zo-type') == 'solution':
                raise ValueError(f'Nested solution has no original remediation prompt: {answer["id"]}')
            task = panel.find(class_='zo-block-body', recursive=False) or panel
        else:
            task = task_for_answer(answer, tasks, document)
        if not touches_scope(answer) and not touches_scope(task):
            continue
        answer_id = answer['id']
        context_id = f'ngu-canh-{answer_id}'
        prompt = copy_prompt(task, answer_id, document, include_remediation_parts=include_remediation_parts)
        if context_id in context_offsets:
            start, end = context_offsets[context_id]
            changes.append((start, end, prompt))
            continue
        start, end = answer_offsets[answer_id]
        body = re.search(r'</summary>\s*<div class="zo-block-body">', text[start:end])
        if body is None:
            raise ValueError(f'Solution body missing: {answer_id}')
        offset = start + body.end()
        changes.append((offset, offset, f'<div class="zo-solution-context" id="{context_id}">{prompt}</div>'))
    for start, end, value in sorted(changes, reverse=True):
        text = text[:start] + value + text[end:]
    return text
