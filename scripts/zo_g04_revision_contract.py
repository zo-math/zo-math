"""Explicitly select the independent G04 source review, preserving old receipts."""
from pathlib import Path
from collections import defaultdict, deque
import json
import re
from urllib.parse import unquote, urlsplit

def settings_for(path):
    path=Path(path)
    config=path.parent/'_quy_trinh/revision_r01.json'
    if path.parent.name!='r1_g04' or not config.is_file():return None
    data=json.loads(config.read_text(encoding='utf-8'))
    if data.get('adapter')!='g04-source-r01':return None
    if data.get('revision')!='R01-DOT04' or data.get('package')!='r1_g04' or data.get('runtime')!='g04_revision_r01':
        raise ValueError('G04 revision configuration mismatch')
    if data.get('pdf_build') is not False:raise ValueError('G04 R01 is HTML-only')
    return data

def review_for(path,root):
    settings = settings_for(path)
    if settings is None:
        return None
    package = Path(path).parent
    declared = settings.get('editorial_review')
    if declared:
        review_path = (package / declared).resolve()
        if not review_path.is_relative_to((package / '_quy_trinh/ho_so').resolve()) or not review_path.is_file():
            raise ValueError('Missing or out-of-scope G04 editorial review')
    else:
        review_path = package / '_quy_trinh/ho_so/video_titles_review.json'
    if not review_path.is_file():review_path=Path(path).parent/'_quy_trinh/ho_so/video_availability_review.json'
    if not review_path.is_file():review_path=Path(path).parent/'_quy_trinh/ho_so/video_editorial_review.json'
    if not review_path.is_file():review_path=Path(path).parent/'_quy_trinh/ho_so/lesson_titles_20261103_review.json'
    if not review_path.is_file():review_path=Path(path).parent/'_quy_trinh/ho_so/r01_editorial_review.json'
    review=json.loads(review_path.read_text(encoding='utf-8'))
    if review.get('revision')!='R01-DOT04' or review.get('package')!='r1_g04':raise ValueError('G04 source review mismatch')
    if review.get('owner_HTML_acceptance') is not False:raise ValueError('Source review is not owner acceptance')
    return review

def graph_inventory_matches(images,source,owned_names):
    """Allow only the exact source-declared occurrences of owned G04 images."""
    if settings_for(source) is None:return None
    import re
    from collections import Counter
    declared=Counter(Path(name).name for name in re.findall(r'!\[[^\]\n]*\]\(([^)]+\.svg)\)',Path(source).read_text(encoding='utf-8')))
    actual=Counter(Path(image['src']).name for image in images)
    return actual==declared and set(declared)==set(owned_names)


def graph_descriptions(source):
    """Read the authored alt for each placement of a G04 lesson SVG."""
    descriptions = defaultdict(deque)
    pattern = r'^!\[[^\]\n]*\]\(giao_dien/assets/figures_0_4/([^/\n]+\.svg)\)([^\n]*)'
    for name, attributes in re.findall(pattern, Path(source).read_text(encoding='utf-8'), re.M):
        match = re.search(r'(?<!\S)fig-alt="([^"]*)"', attributes.removeprefix('{'))
        if match is None or not match[1].strip():
            raise ValueError(f'G04 graph requires fig-alt: {name}')
        descriptions[name].append(match[1].strip())
    return dict(descriptions)


def apply_graph_description(image, descriptions):
    name = Path(unquote(urlsplit(image.get('src', '')).path)).name
    if name not in descriptions:
        return False
    if not descriptions[name]:
        raise ValueError(f'Extra G04 graph occurrence: {name}')
    image['alt'] = descriptions[name].popleft()
    return True


def require_graph_descriptions_used(descriptions):
    missing = [name for name, remaining in descriptions.items() if remaining]
    if missing:
        raise ValueError(f'G04 graph occurrences missing from HTML: {", ".join(missing)}')
