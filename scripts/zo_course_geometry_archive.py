"""Read-only verification of archived course geometry. Never issue a new receipt."""
from functools import lru_cache
import hashlib
import os
import json
from pathlib import Path
import subprocess

from zo_graphics import geometry_paths, graphics_root
from zo_geometry_presentation import dependencies

# The original tool versions live in zo_math_graphics, not the website repository.
STYLE = ('1a4dea62015847dbf07040514038fc35e835345c',)
COURSE = ('05bb085a7fa08dc7b00b4776fc1b813dce90a2f6',)
REVISIONS = {
    'compiler': ('49491d83a42449fb73e8b43034c5214340a1fd2e',
                 '763686d6af278e0fe149c326e3d61e9d839c6202'),
    'style': STYLE, 'geometry_style': STYLE, 'course_style': COURSE, 'legacy_style': COURSE,
}
ORIGINAL = 'dd0198c220ea1657bcdbafb1417d9aaab31d3f18'
BASE = Path('content/thpt/on_thi_toan_thpt/hoc_lieu')


def digest(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=32)
def git_digest(repo, rev, path):
    return digest(subprocess.check_output(
        ['git', '--no-replace-objects', '-C', str(repo), 'show', rev + ':' + path.as_posix()],
        env={k: v for k, v in os.environ.items() if k not in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE')}))


def projected_svg(root, path, original):
    from zo_course_ink_assets import BINDINGS, figure_bytes
    rel = path.relative_to(root)
    if rel.relative_to(BASE).as_posix() not in (
            'r3_g12/hinh/03_chan_ngoai.svg', 'r3_g16/hinh/03_mat_cat_mai.svg'):
        return False
    if git_digest(root, ORIGINAL, rel) != original:
        return False
    assets = json.loads((root / BINDINGS).read_bytes())['assets']
    entries = [(k, v) for k, v in assets.items() if v['source'] == rel.as_posix()]
    data = path.read_bytes()
    for target, item in entries:
        dest = (root / 'docs' / target).resolve()
        if not dest.is_relative_to(root / 'docs') or digest(data) != item['source_sha256']:
            return False
        if digest(figure_bytes(data, item)) != item['display_sha256'] or digest(dest.read_bytes()) != item['display_sha256']:
            return False
    return bool(entries)


def verified(root, source, output, dpi):
    """Accept only unchanged inputs, exact historical tool blobs and verified products."""
    if not output.is_relative_to(root / BASE):
        return False
    try:
        record = json.loads(output.with_suffix('.geometry.json').read_bytes())
        presentation = output.with_suffix('.presentation.tex')
        if presentation.is_file():
            paths = dependencies(root, source, presentation)
            saved = record['dependencies']
            if record['schema_version'] != 2 or set(paths) != set(saved):
                return False
        else:
            tools = geometry_paths(root)
            paths = dict(source=source, compiler=tools['compiler'], style=tools['style'])
            saved = {key: record[key + '_sha256'] for key in paths}
            if record['schema_version'] != 1:
                return False
        if record['dpi'] != dpi or set(record['outputs']) != {'.svg', '.tex', '.png', '.pdf'}:
            return False
        repo = graphics_root(root)
        for key, path in paths.items():
            if digest(path.read_bytes()) == saved[key]:
                continue
            if key not in REVISIONS or not any(
                    git_digest(repo, rev, path.relative_to(repo)) == saved[key] for rev in REVISIONS[key]):
                return False
        for suffix, expected in record['outputs'].items():
            path = output.with_suffix(suffix)
            if digest(path.read_bytes()) != expected:
                if suffix != '.svg' or not projected_svg(root, path, expected):
                    return False
        return True
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError):
        return False


# Exact migrations to the screen-clearance wrappers. Other inputs and every
# generated product remain subject to the original per-figure checks.
def archived_inputs(root, package, saved, current):
    if saved == current:
        return True
    if not isinstance(saved, dict) or saved.keys() != current.keys():
        return False
    graphics = graphics_root(root)
    graph = (graphics, '763686d6af278e0fe149c326e3d61e9d839c6202', 'zo_graph.py',
             'a5ade2ed659c03b648cddda2fa890d35cc9e6e914391e2d897125086c47c57f1')
    if package == 'r1_g03':
        pins = {'zo_graph.py': graph}
    elif package in {'r1_g04', 'r5_g07', 'r5_g08', 'r5_g09'}:
        pins = {'graphics/zo_graph.py': graph,
                'scripts/zo_graphics.py': (root, '525cb5682f0f05669ddeeeacf592e5a55a2a4285',
                    'scripts/zo_graphics.py', 'b792e92030c1f1f09d6487b3def540b32d22dd6c93df71beca6077b58f321b35')}
    elif package == 'r1_g05':
        pins = {'style': (graphics, STYLE[0], 'assets/tex/zo-geometry-styles.tex',
                          '4d6aac269afbebbc7b399cbd34dc1c29cd15e4dc79855cf26d71c9cfd9803759')}
    else:
        return False
    try:
        for key in saved:
            if saved[key] != current[key]:
                repo, rev, name, latest = pins[key]
                if current[key] != latest or saved[key] != git_digest(repo, rev, Path(name)):
                    return False
        return True
    except (OSError, KeyError, subprocess.CalledProcessError):
        return False
